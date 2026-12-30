#!/usr/bin/env python3

"""命令の表（YAML）を検査して、解釈器が読む Python のモジュールを生成する。

    uv run python tools/generate_tables.py          # src/p68k/_tables.py を書く
    uv run python tools/generate_tables.py --check  # 書いてあるものが最新かを確かめる

* 読むのは、表のフォルダー（src/p68k/tables）の書式のバージョン 2 の表と、コアのファイル（src/p68k/cores.yaml）。
  書式は docs/table-format.md。知らないキーや値、書式のエラーがあれば、すべて並べて止まる。
* 本体は実行時に YAML を読まない（pyproject.toml の「実行時の依存を持たない」）。そのため、表を、
  読み解きやすい形（ワードごとのマスクと値、欄の位置）に直して Python のモジュールに書き出す。
* ここも解釈器の一部なので、68k の事実を持たない。事実は表に書く。
"""

import argparse
import pprint
import re
import string
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "src" / "p68k" / "tables"
_CORES = ROOT / "src" / "p68k" / "cores.yaml"
OUTPUT = ROOT / "src" / "p68k" / "_tables.py"

FORMAT = 2
WORD_BITS = 16
FIELD = re.compile(r"^([a-z_][a-z0-9_]*):([1-9][0-9]*)$")
FIXED = re.compile(r"^[01]+$")
NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
_FALSY_NAMES = {"yes", "no", "on", "off", "true", "false"}

_FLOWS = {
    "next",
    "jump",
    "branch",
    "call",
    "jump_indirect",
    "call_indirect",
    "return",
    "trap",
}
ACCESS = {"r", "w", "rw", "addr"}
_ORDERS = {"mode_register", "register_mode"}
READERS = {"immediate", "displacement", "signed", "unsigned"}  # 続くワードを読める種類
_KIND_KEYS = {
    "register": {
        "kind",
        "file",
        "file_from",
        "as_mode",
        "indirect",
        "access",
        "size_from",
    },
    "ea": {"kind", "modes", "access", "order", "size_from"},
    "encoding": {"kind", "encoding"},
    "unsigned": {"kind", "zero_means", "bits", "words", "address"},
    "signed": {"kind", "bits", "words", "size_from", "address"},
    "immediate": {"kind", "size_from", "bits", "words"},
    "displacement": {"kind", "base", "rule", "bits", "words", "size_from", "address"},
    "register_list": {"kind", "files", "reverse_when"},
    "reserved": {"kind", "value"},
}
_ROW_REQUIRED = {"name", "block", "source", "words", "asm", "flow"}
_ROW_KEYS = _ROW_REQUIRED | {
    "fields",
    "size",
    "reads",
    "equal_fields",
    "unequal_fields",
    "special_case_of",
    "note",
}
MODE_KEYS = {"source", "mode", "register", "forms"}
_FORM_KEYS = {"block", "words", "fields", "reads", "syntax"}
MODE_ENTRY_KEYS = {"mode", "when", "block", "size"}
OPERAND = "operand"  # モードの形の欄の size_from: 命令の側のオペランドのサイズ
EXTENSION = "extension"  # モードの形の displacement の base: モードの最初の拡張ワード
VECTORS = "vectors"  # 例外ベクターの表のファイルの名前（拡張子を除く）
# 例外ベクターの中身の種類（docs/table-format.md「例外ベクターの表」）
VECTOR_HOLDS = {"code", "stack", "reserved"}
_BYTE_BITS = 8
# コアのアドレスの幅の上限（アドレスは 32 ビットの整数で扱う）
_ADDRESS_BITS_LIMIT = 32
# コアのファイルの、アセンブラの通常のソースだけの決まりの節
ASSEMBLER = "assembler"
_ASSEMBLER_KEYS = {
    "register_aliases",
    "bit_numbers",
    "data_sizes",
    "float_sizes",
    "float_formats",
    "instruction_aliases",
    "exchanged_operands",
    "rewrites",
    "data_format_fields",
    "default_size",
    "default_index_size",
    "short_branch_letters",
}
_BIT_NUMBER_KEYS = {"field", "operand"}
# 浮動小数点の形式の項目（`integer_bit` は真偽、ほかは整数）
_FLOAT_FORMAT_KEYS = {
    "exponent_bits",
    "bias",
    "fraction_bits",
    "integer_bit",
    "reserved_bits",
    "denormal_exponent",
}
_NAME = re.compile(r"^[a-z][a-z0-9]*$")


class TableError(Exception):
    """表のエラー。

    Attributes:
        problems (list[str]): 見つかったエラー（どこで、何が）。
    """

    def __init__(self, problems):
        """エラーの並びを持たせる。

        Args:
            problems (list[str]): 見つかったエラー（どこで、何が）。
        """
        super().__init__("\n".join(problems))
        self.problems = problems


# ---- ビットの並び ----------------------------------------------------------------


def word_fields(word):
    """ワードのビットの並びの欄（名前と幅）を返す。

    Args:
        word (str): ワードのビットの並び（例: `"1010 reg:3 0 ea:6 00"`。値は架空）。

    Returns:
        dict[str, int]: 欄の名前と幅。

    Raises:
        TableError: 読めないワード、同じ欄が 2 回ある、幅の合計が 16 でない。
    """
    width, found = 0, {}
    for token in word.split():
        if FIXED.match(token):
            width += len(token)
        elif m := FIELD.match(token):
            if m.group(1) in found:
                raise TableError([f"同じ欄が 2 回ある: {m.group(1)}（{word!r}）"])
            found[m.group(1)] = int(m.group(2))
            width += int(m.group(2))
        else:
            raise TableError(
                [f"ビットの並びのワードとして読めない: {token!r}（{word!r}）"]
            )
    if width != WORD_BITS:
        raise TableError([f"幅の合計が {WORD_BITS} でない: {word!r}（{width}）"])
    return found


def compile_word(word):
    """ワードを、固定のビットのマスクと値、欄の位置（右からのずれと幅）にする。

    Args:
        word (str): ワードのビットの並び。

    Returns:
        dict: `mask`、`value`（固定のビット）と `fields`（欄の名前と（ずれ、幅））。

    Raises:
        TableError: ワードが読めない。
    """
    word_fields(word)
    mask = value = 0
    fields = {}
    pos = WORD_BITS
    for token in word.split():
        if FIXED.match(token):
            pos -= len(token)
            mask |= ((1 << len(token)) - 1) << pos
            value |= int(token, 2) << pos
        else:
            name, width = FIELD.match(token).groups()
            pos -= int(width)
            fields[name] = (pos, int(width))
    return {"mask": mask, "value": value, "fields": fields}


def renamed(spec, rename):
    """欄の設定の中で、ほかの欄を指している所の名前を変える。

    Args:
        spec (dict): 欄の設定。
        rename (dict[str, str]): 元の名前と新しい名前。

    Returns:
        dict: 名前を変えた設定（元の設定は変えない）。
    """
    out = dict(spec)
    for key in ("file_from", "size_from"):
        if key in out:
            out[key] = rename.get(out[key], out[key])
    if "reverse_when" in out:
        out["reverse_when"] = {
            rename.get(k, k): v for k, v in out["reverse_when"].items()
        }
    if "modes" in out:
        out["modes"] = [
            {**m, "when": {rename.get(k, k): v for k, v in m["when"].items()}}
            if isinstance(m, dict) and "when" in m
            else m
            for m in out["modes"]
        ]
    return out


def expand(word, types):
    """ワード（文字列か、ワードの型の引用）を、ビットの並びの文字列と、型から足される欄にする。

    Args:
        word (str | dict): ワードのビットの並びか、`{type, fix, rename}` の引用。
        types (dict[str, dict]): ワードの型の表。

    Returns:
        tuple[str, dict]: ビットの並びと、型の欄の設定（fix した欄は除き、名前は変えたもの）。

    Raises:
        TableError: 無い型、型に無い欄の fix・rename、欄と幅の違う fix。
    """
    if isinstance(word, str):
        return word, {}
    if not isinstance(word, dict) or set(word) - {"type", "fix", "rename"}:
        raise TableError([f"ワードとして読めない: {word!r}"])
    if word.get("type") not in types:
        raise TableError([f"無いワードの型: {word.get('type')!r}"])
    wtype = types[word["type"]]
    fix, rename = word.get("fix") or {}, word.get("rename") or {}
    widths = word_fields(wtype["word"])
    problems = []
    if set(fix) - set(widths):
        problems.append(f"型に無い欄の fix: {sorted(set(fix) - set(widths))}")
    if set(rename) - set(widths) - set(wtype.get("fields") or {}):
        problems.append(f"型に無い欄の rename: {sorted(rename)}")
    tokens = []
    for token in wtype["word"].split():
        m = FIELD.match(token)
        if m and m.group(1) in fix:
            value = fix[m.group(1)]
            if not (
                isinstance(value, str)
                and FIXED.match(value)
                and len(value) == int(m.group(2))
            ):
                problems.append(f"fix の値の幅が欄と違う: {token} {value!r}")
                value = "0" * int(m.group(2))
            tokens.append(value)
        elif m:
            tokens.append(f"{rename.get(m.group(1), m.group(1))}:{m.group(2)}")
        else:
            tokens.append(token)
    if problems:
        raise TableError(problems)
    fields = {
        rename.get(k, k): renamed(v, rename)
        for k, v in (wtype.get("fields") or {}).items()
        if k not in fix
    }
    return " ".join(tokens), fields


def placeholders(template):
    """str.format の書式の差し込み口の名前を、出てくる順に返す。

    Args:
        template (str): 書式。

    Returns:
        list[str]: 差し込み口の名前。

    Raises:
        ValueError: 書式として読めない。
    """
    return [name for _, name, _, _ in string.Formatter().parse(template) if name]


# ---- 読み込み ----------------------------------------------------------------------


def _read_yaml(path, problems):
    """表のファイルを読み、書式のバージョンを確かめる。

    Args:
        path (Path): ファイル。
        problems (list[str]): エラーを足していく並び。

    Returns:
        dict: 中身。読めないかバージョンが違えば、エラーを足して空の辞書。
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        problems.append(f"{path.name}: YAML として読めない: {e}")
        return {}
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        problems.append(f"{path.name}: format: {FORMAT} のファイルではない")
        return {}
    return data


def load(tables=TABLES, cores=_CORES):
    """表を読んで検査し、解釈器が読む形にする。

    Args:
        tables (Path): 表のフォルダー。
        cores (Path): コアのファイル。

    Returns:
        dict: 解釈器が読む形の表（`rows`、`modes`、`encodings`、`sizes`、`rules`、`cores` など）。

    Raises:
        TableError: エラーがある（すべてのエラーを並べる）。
    """
    problems = []
    raw = {
        name: _read_yaml(tables / f"{name}.yaml", problems)
        for name in ("modes", "encodings", "sizes", "word_types", "rules")
    }
    # 例外ベクターの表は、書いてあるときだけ読む（書き方を足したもので、無い表もそのまま読める）
    vectors = tables / f"{VECTORS}.yaml"
    raw[VECTORS] = _read_yaml(vectors, problems) if vectors.exists() else None
    instructions = {
        p.name: _read_yaml(p, problems)
        for p in sorted((tables / "instructions").glob("*.yaml"))
    }
    core_data = _read_yaml(cores, problems)
    if problems:
        raise TableError(problems)
    out = Compiler(raw, instructions, core_data).run()
    return out


class Compiler:
    """表を検査しながら、解釈器が読む形に直す。

    エラーは見つけるたびに `problems` に足し、最後にまとめて TableError にする。

    Attributes:
        problems (list[str]): 見つかったエラー。
        raw (dict): 共通の表（modes、encodings、sizes、word_types、rules）の中身。
        instructions (dict): 命令の表のファイル名と中身。
        cores_data (dict): コアのファイルの中身。
        types (dict): 検査したワードの型。
        encodings (dict): 直した値の表（`width` と `values`）。
        sizes (dict): サイズの字と（幅、ワードの数）。
        pending_sizes (set[str]): ワードの数を決めていないサイズの字（sizes.yaml の pending）。
        rules (dict): 直した規則の表（`width` と `versions`）。
        modes (dict): 直したモードの表。
    """

    def __init__(self, raw, instructions, cores):
        """読んだ表を受け取る。

        Args:
            raw (dict): 共通の表の名前と中身。
            instructions (dict): 命令の表のファイル名と中身。
            cores (dict): コアのファイルの中身。
        """
        self.problems = []
        self.raw = raw
        self.instructions = instructions
        self.cores_data = cores
        self.types = {}
        self.encodings = {}
        self.sizes = {}
        self.pending_sizes = set()
        self.rules = {}
        self.modes = {}

    def bad(self, where, message):
        """エラーを 1 つ足す。

        Args:
            where (str): どこで（ファイル、行、欄）。
            message (str): 何が。
        """
        self.problems.append(f"{where}: {message}")

    def run(self):
        """すべての表を直す。

        Returns:
            dict: 解釈器が読む形の表。

        Raises:
            TableError: エラーがある。
        """
        self.compile_sizes()
        self.compile_encodings()
        self.compile_rules()
        self.compile_word_types()
        self.compile_modes()
        vectors = self.compile_vectors()
        rows = []
        for file, data in self.instructions.items():
            if set(data) != {"format", "rows"} or not isinstance(data["rows"], list):
                self.bad(file, "キーが format と rows でない")
                continue
            for i, row in enumerate(data["rows"]):
                where = f"{file}#{i}"
                compiled = self.compile_row(row, where)
                if compiled is not None:
                    rows.append(compiled)
        self.check_special_cases(rows)
        cores = self.compile_cores(rows)
        assembler = self.compile_assembler(rows)
        if self.problems:
            raise TableError(self.problems)
        return {
            "rows": rows,
            "modes": self.modes,
            "encodings": {k: v["values"] for k, v in self.encodings.items()},
            "encoding_widths": {k: v["width"] for k, v in self.encodings.items()},
            "sizes": self.sizes,
            "pending_sizes": sorted(self.pending_sizes),
            "rules": self.rules,
            "vectors": vectors,
            "cores": cores,
            ASSEMBLER: assembler,
        }

    # ---- 共通の表 ----

    def compile_sizes(self):
        """サイズの表を直す。"""
        data = self.raw["sizes"]
        if (
            set(data) != {"format", "sizes"}
            or not isinstance(data["sizes"], dict)
            or {"source", "values"} - set(data["sizes"])
            or set(data["sizes"]) - {"source", "values", "pending"}
        ):
            self.bad(
                "sizes.yaml",
                "キーが format と sizes（source と values。pending は書いてもよい）でない",
            )
            return
        for letter, spec in data["sizes"]["values"].items():
            ok = (
                isinstance(letter, str)
                and isinstance(spec, dict)
                and set(spec) == {"bits", "words"}
                and all(isinstance(spec[k], int) and spec[k] >= 0 for k in spec)
                and spec["bits"] <= spec["words"] * WORD_BITS
            )
            if not ok:
                self.bad(
                    "sizes.yaml", f"サイズの字 {letter!r} の値が読めない: {spec!r}"
                )
                continue
            self.sizes[letter] = (spec["bits"], spec["words"])
        pending = data["sizes"].get("pending", [])
        if (
            not isinstance(pending, list)
            or not all(isinstance(letter, str) for letter in pending)
            or len(set(pending)) != len(pending)
        ):
            self.bad("sizes.yaml", f"pending が字の並びでない: {pending!r}")
            return
        if set(pending) & set(data["sizes"]["values"]):
            self.bad(
                "sizes.yaml",
                f"pending の字が values にもある: {sorted(set(pending) & set(data['sizes']['values']))}",
            )
        self.pending_sizes = set(pending)

    def known_size(self, letter):
        """サイズの表に書いてある字か（長さを決めていない字も含む）。

        Args:
            letter (str): サイズの字。

        Returns:
            bool: values か pending にある。
        """
        return letter in self.sizes or letter in self.pending_sizes

    def compile_encodings(self):
        """値の表を直す（キーを数に）。"""
        for name, spec in self.raw["encodings"].items():
            if name == "format":
                continue
            where = f"encodings.yaml {name}"
            if not NAME.match(str(name)) or name in _FALSY_NAMES:
                self.bad(where, "値の表の名前に使えない")
            if not isinstance(spec, dict) or set(spec) != {"source", "values"}:
                self.bad(where, "キーが source と values でない")
                continue
            self.check_source(where, spec["source"])
            values, widths = {}, set()
            for bits, letter in spec["values"].items():
                if not (isinstance(bits, str) and FIXED.match(bits)):
                    self.bad(where, f"キーが 0 と 1 の文字列でない: {bits!r}")
                    continue
                if not isinstance(letter, str) or not letter:
                    self.bad(where, f"値が字でない: {bits} {letter!r}")
                    continue
                widths |= {len(bits)}
                values[int(bits, 2)] = letter
            if len(widths) != 1:
                self.bad(where, f"キーの幅がそろっていない: {sorted(widths)}")
                continue
            self.encodings[name] = {"width": widths.pop(), "values": values}

    def compile_rules(self):
        """規則の表を直す（キーを数に。読み方は `extension` と `size`（無ければ None））。"""
        for name, spec in self.raw["rules"].items():
            if name == "format":
                continue
            where = f"rules.yaml {name}"
            if not isinstance(spec, dict) or set(spec) != {"source", "versions"}:
                self.bad(where, "キーが source と versions でない")
                continue
            self.check_source(where, spec["source"])
            versions, widths = {}, set()
            for version, values in spec["versions"].items():
                table = {}
                for bits, how in values.items():
                    if not (isinstance(bits, str) and FIXED.match(bits)):
                        self.bad(
                            where, f"{version}: キーが 0 と 1 の文字列でない: {bits!r}"
                        )
                        continue
                    if not (
                        isinstance(how, dict)
                        and set(how) in ({"extension"}, {"extension", "size"})
                        and isinstance(how["extension"], int)
                        and how["extension"] > 0
                    ):
                        self.bad(
                            where,
                            f"{version}: 読み方が {{extension: N}} か "
                            f"{{extension: N, size: 字}} でない: {how!r}",
                        )
                        continue
                    size, extension = how.get("size"), how["extension"]
                    words = -(-extension // WORD_BITS)
                    if size is not None and self.sizes.get(size) != (extension, words):
                        self.bad(
                            where,
                            f"{version}: size {size!r} が、サイズの表で "
                            f"{extension} ビット（{words} ワード）の字でない",
                        )
                        continue
                    widths |= {len(bits)}
                    table[int(bits, 2)] = {"extension": extension, "size": size}
                versions[version] = table
            if len(widths) > 1:
                self.bad(where, f"キーの幅がそろっていない: {sorted(widths)}")
            self.rules[name] = {
                "width": widths.pop() if widths else None,
                "versions": versions,
            }

    def compile_vectors(self):
        """例外ベクターの表を直す（番号ごとに、オフセット、中身の種類、割り当て）。

        Returns:
            dict | None: `size`（サイズの字）、`bytes`（1 つのベクターのバイト数）、`entries`
            （番号から `offset`、`holds`、`assignment`）。表が無ければ None。
        """
        data = self.raw.get(VECTORS)
        if data is None:
            return None
        where = f"{VECTORS}.yaml"
        spec = data.get(VECTORS) if isinstance(data, dict) else None
        if (
            set(data) != {"format", VECTORS}
            or not isinstance(spec, dict)
            or set(spec) != {"source", "size", "rows"}
            or not isinstance(spec["rows"], list)
        ):
            self.bad(where, "キーが format と vectors（source、size、rows）でない")
            return None
        self.check_source(where, spec["source"])
        letter = spec["size"]
        bits = self.sizes.get(letter, (0, 0))[0] if isinstance(letter, str) else 0
        if not bits or bits % _BYTE_BITS:
            self.bad(
                where, f"size がバイトの数で割り切れるサイズの字でない: {letter!r}"
            )
            return None
        size = bits // _BYTE_BITS
        entries, shift = {}, None
        for i, row in enumerate(spec["rows"]):
            at = f"{where} rows#{i}"
            if not isinstance(row, dict) or set(row) != {
                "numbers",
                "offsets",
                "holds",
                "assignment",
            }:
                self.bad(at, "キーが numbers、offsets、holds、assignment でない")
                continue
            pairs = [row["numbers"], row["offsets"]]
            if not all(
                isinstance(v, list)
                and len(v) == 2
                and all(isinstance(n, int) and not isinstance(n, bool) for n in v)
                and 0 <= v[0] <= v[1]
                for v in pairs
            ):
                self.bad(at, "numbers と offsets は [最初, 最後] の 0 以上の数にする")
                continue
            (first, last), (start, end) = pairs
            if end - start != (last - first) * size:
                self.bad(
                    at,
                    f"offsets の差が、番号の差 × {size} バイトでない: "
                    f"{row['numbers']} {row['offsets']}",
                )
                continue
            if shift is None:
                shift = start - first * size
            elif start - first * size != shift:
                self.bad(
                    at, "オフセットが、ほかの行と同じ並び（番号 × バイト数 + 差）にない"
                )
                continue
            if row["holds"] not in VECTOR_HOLDS:
                self.bad(
                    at,
                    f"holds が {sorted(VECTOR_HOLDS)} のどれでもない: {row['holds']!r}",
                )
                continue
            if not isinstance(row["assignment"], str) or not row["assignment"].strip():
                self.bad(at, "assignment が字でない")
                continue
            for number in range(first, last + 1):
                if number in entries:
                    self.bad(at, f"番号 {number} が 2 つの行にある")
                    continue
                entries[number] = {
                    "offset": start + (number - first) * size,
                    "holds": row["holds"],
                    "assignment": row["assignment"],
                }
        return {"size": letter, "bytes": size, "entries": entries}

    def compile_word_types(self):
        """ワードの型を検査する。"""
        data = self.raw["word_types"]
        if set(data) != {"format", "word_types"}:
            self.bad("word_types.yaml", "キーが format と word_types でない")
            return
        for name, spec in data["word_types"].items():
            where = f"word_types.yaml {name}"
            if not isinstance(spec, dict) or not set(spec) <= {
                "source",
                "word",
                "fields",
            }:
                self.bad(where, "キーが source、word、fields でない")
                continue
            self.check_source(where, spec.get("source"))
            try:
                widths = word_fields(spec.get("word", ""))
            except TableError as e:
                self.problems += [f"{where}: {p}" for p in e.problems]
                continue
            if set(spec.get("fields") or {}) - set(widths):
                self.bad(where, "ワードに無い欄の設定がある")
            self.types[name] = spec

    def compile_modes(self):
        """モードの表を直す。Mode と Register の重なりも見る。"""
        seen = []
        for name, spec in self.raw["modes"].items():
            if name == "format":
                continue
            where = f"modes.yaml {name}"
            if not isinstance(spec, dict) or set(spec) != MODE_KEYS:
                self.bad(where, f"キーが {sorted(MODE_KEYS)} でない")
                continue
            self.check_source(where, spec["source"])
            mode, register = spec["mode"], spec["register"]
            if not (isinstance(mode, str) and FIXED.match(mode) and len(mode) == 3):
                self.bad(where, f"mode が 3 ビットの文字列でない: {mode!r}")
                continue
            if register != "reg" and not (
                isinstance(register, str)
                and FIXED.match(register)
                and len(register) == 3
            ):
                self.bad(
                    where,
                    f"register が reg でも 3 ビットの文字列でもない: {register!r}",
                )
                continue
            key = (int(mode, 2), None if register == "reg" else int(register, 2))
            for other_name, other in seen:
                if other[0] == key[0] and None in (other[1], key[1]) or other == key:
                    self.bad(where, f"{other_name} と Mode・Register が重なる")
            seen.append((name, key))
            self.modes[name] = {"mode": key[0], "register": key[1], "forms": []}
        # 形は、すべてのモードの名前が分かってから（as_mode が別のモードを指せるように）
        for name in list(self.modes):
            spec = self.raw["modes"][name]
            for i, form in enumerate(spec["forms"] or []):
                compiled = self.compile_form(form, f"modes.yaml {name} の形 {i}", name)
                if compiled is not None:
                    self.modes[name]["forms"].append(compiled)
            if not self.modes[name]["forms"]:
                self.bad(f"modes.yaml {name}", "形が無い")

    def compile_form(self, form, where, mode):
        """モードの形を 1 つ直す。

        Args:
            form (dict): モードの形。
            where (str): 文面に出す場所。
            mode (str): モードの名前。

        Returns:
            dict | None: 直した形。エラーがあれば None。
        """
        if (
            not isinstance(form, dict)
            or not {"block", "syntax"} <= set(form) <= _FORM_KEYS
        ):
            self.bad(
                where,
                f"キーが {sorted(_FORM_KEYS)} の中でない、または block と syntax が無い",
            )
            return None
        extra = {"reg"} if self.modes[mode]["register"] is None else set()
        unit = self.compile_unit(
            where,
            form.get("words") or [],
            form.get("fields") or {},
            form.get("reads"),
            [form["syntax"]],
            extra,
            size=None,
            in_form=True,
        )
        if unit is None:
            return None
        self.check_name(where, form["block"], "block")
        return {"block": form["block"], "syntax": form["syntax"], **unit}

    # ---- 命令の行 ----

    def compile_row(self, row, where):
        """命令の行を 1 つ直す。

        Args:
            row (dict): 命令の行。
            where (str): 文面に出す場所（ファイルと番号）。

        Returns:
            dict | None: 直した行。エラーがあれば None。
        """
        if not isinstance(row, dict):
            self.bad(where, "行が辞書でない")
            return None
        where = f"{where} {row.get('name')}"
        if set(row) - _ROW_KEYS or _ROW_REQUIRED - set(row):
            self.bad(
                where,
                f"知らないキー {sorted(set(row) - _ROW_KEYS)}、無いキー {sorted(_ROW_REQUIRED - set(row))}",
            )
            return None
        self.check_name(where, row["block"], "block")
        self.check_source(where, row["source"])
        if row["flow"] not in _FLOWS:
            self.bad(where, f"知らない flow: {row['flow']!r}")
        size = row.get("size")
        if size is not None and not self.known_size(size):
            self.bad(where, f"サイズの表に無い size: {size!r}")
        name, asm = row["name"], row["asm"]
        if not isinstance(name, str) or not isinstance(asm, str):
            self.bad(where, "name と asm が文字列でない")
            return None
        first = asm.split(" ", 1)[0]
        if not (first == name or first.startswith(name + ".")):
            self.bad(where, f"asm の最初の語が name で始まらない: {asm!r}")
        if not isinstance(row["words"], list) or not row["words"]:
            self.bad(where, "words が空")
            return None
        unit = self.compile_unit(
            where,
            row["words"],
            row.get("fields") or {},
            row.get("reads"),
            [name, asm],
            set(),
            size=size,
            in_form=False,
        )
        if unit is None:
            return None
        compare = None
        keys = [k for k in ("equal_fields", "unequal_fields") if k in row]
        if len(keys) > 1:
            self.bad(where, "equal_fields と unequal_fields の両方がある")
        elif keys:
            pair = row[keys[0]]
            widths = {
                n: w for word in unit["words"] for n, (_, w) in word["fields"].items()
            }
            if not (
                isinstance(pair, list)
                and len(pair) == 2
                and pair[0] != pair[1]
                and all(p in widths for p in pair)
                and widths[pair[0]] == widths[pair[1]]
            ):
                self.bad(
                    where,
                    f"{keys[0]} が、ワードの中の同じ幅の 2 つの欄でない: {pair!r}",
                )
            else:
                compare = (keys[0] == "equal_fields", pair[0], pair[1])
        return {
            "id": where,
            "name": name,
            "block": row["block"],
            "asm": asm,
            "flow": row["flow"],
            "size": size,
            "compare": compare,
            **(
                {"special_case_of": row["special_case_of"]}
                if "special_case_of" in row
                else {}
            ),
            **unit,
        }

    def check_special_cases(self, rows):
        """special_case_of を書いた行が、名指しした行の特別な場合になっているかを確かめる。

        名指しした名前の行が同じブロックにあり、そのどれかについて、次がすべて成り立たなければならない
        （この行に当たるワードは、その行にも当たる）。

        * この行のワードの数は、その行の `words` の数より少なくない。
        * 両方が `words` に持つワードでは、この行の固定のビットが、その行の固定のビットをすべて含み、値も同じ。
        * この行だけが持つワード（その行では続くワードに当たるワード）があるなら、その行は続くワードを読む欄を持つ。

        特別な場合の特別な場合は作らない: 名指しした行が special_case_of を持つことも、この行がほかの行に
        名指しされることも許さない（両方に当たるワードを、どちらの行として読むかが決まらなくなるため）。

        Args:
            rows (list[dict]): 直した命令の行。
        """
        specials = {r["name"] for r in rows if r.get("special_case_of")}
        for row in rows:
            general = row.get("special_case_of")
            if general is None:
                continue
            where = f"{row['id']} {row['name']}"
            if not isinstance(general, str) or general == row["name"]:
                self.bad(
                    where, f"special_case_of が、ほかの行の名前でない: {general!r}"
                )
                continue
            if general in specials:
                self.bad(
                    where,
                    f"special_case_of の行 {general!r} も特別な場合の行（重ねられない）",
                )
                continue
            candidates = [
                r for r in rows if r["name"] == general and r["block"] == row["block"]
            ]
            if not candidates:
                self.bad(
                    where, f"special_case_of の行が、同じブロックに無い: {general!r}"
                )
                continue
            if not any(self.covered(row, r) for r in candidates):
                self.bad(
                    where,
                    f"ワードが、{general!r} の行のワードの特別な場合になっていない",
                )

    @staticmethod
    def covered(special, general):
        """special の行に当たるワードが、general の行にも当たる形か（check_special_cases の決まり）。

        Args:
            special (dict): 特別な場合の行。
            general (dict): 名指しした行。

        Returns:
            bool: 決まりを満たせば True。
        """
        mine, theirs = special["words"], general["words"]
        if len(mine) < len(theirs):
            return False
        for a, b in zip(mine, theirs, strict=False):
            if (
                a["mask"] & b["mask"] != b["mask"]
                or a["value"] & b["mask"] != b["value"]
            ):
                return False
        return len(mine) == len(theirs) or bool(general["readers"])

    def compile_unit(
        self,
        where,
        words,
        fields,
        reads,
        templates,
        extra,
        size,
        in_form,
    ):
        """命令の行とモードの形に共通の所（ワード、欄、読む順、差し込み口）を直す。

        Args:
            where (str): 文面に出す場所。
            words (list): ワードの並び。
            fields (dict): 欄の設定。
            reads (list[str] | None): 続くワードを読む順。
            templates (list[str]): 差し込み口を確かめる書式（name と asm、または syntax）。
            extra (set[str]): 欄のほかに使ってよい差し込み口（モードの形の `reg`）。
            size (str | None): 行の `size` キー。
            in_form (bool): モードの形なら True（`operand` と `extension` を書ける）。

        Returns:
            dict | None: `words`、`fields`、`readers`。エラーがあれば None。
        """
        before = len(self.problems)
        compiled_words, from_types = [], {}
        try:
            for word in words:
                text, added = expand(word, self.types)
                compiled_words.append(compile_word(text))
                from_types |= added
        except TableError as e:
            self.problems += [f"{where}: {p}" for p in e.problems]
            return None
        if not isinstance(fields, dict):
            self.bad(where, "fields が辞書でない")
            return None
        fields = from_types | fields
        in_words = {}
        for word in compiled_words:
            for n, (_, w) in word["fields"].items():
                if n in in_words:
                    self.bad(where, f"同じ欄が 2 つのワードにある: {n}")
                in_words[n] = w
        missing = set(in_words) - set(fields)
        if missing:
            self.bad(where, f"fields に無い欄: {sorted(missing)}")
            return None
        names = set(fields) | extra
        out_fields = {}
        for fname, spec in fields.items():
            checked = self.check_field(
                f"{where} の欄 {fname}", fname, spec, fields, in_words, size, in_form
            )
            if checked is not None:
                out_fields[fname] = checked
        for template in templates:
            try:
                used = set(placeholders(template))
            except ValueError as e:
                self.bad(where, f"書式として読めない: {template!r}（{e}）")
                continue
            if used - names:
                self.bad(where, f"欄に無い差し込み口: {sorted(used - names)}")
        readers = [
            n
            for n, spec in fields.items()
            if (n not in in_words and spec.get("kind") in READERS)
            or spec.get("kind") == "ea"
            or (spec.get("kind") == "register" and self.as_mode_reads(spec))
        ]
        if reads is not None:
            if not isinstance(reads, list) or sorted(reads) != sorted(readers):
                self.bad(
                    where,
                    f"reads が続くワードを読む欄 {sorted(readers)} と合わない: {reads!r}",
                )
            else:
                readers = list(reads)
        elif len(readers) >= 2:
            self.bad(
                where,
                f"続くワードを読む欄が 2 つ以上あるのに reads が無い: {sorted(readers)}",
            )
        rule_fields = [
            n for n, s in fields.items() if isinstance(s, dict) and "rule" in s
        ]
        if rule_fields and readers:
            self.bad(
                where,
                "規則で続くワードを読む欄と、ほかの続くワードを読む欄の両方がある（読む順が決まらない）",
            )
        addresses = [
            n
            for n, s in fields.items()
            if isinstance(s, dict) and s.get("address") is True
        ]
        if len(addresses) > 1:
            self.bad(
                where,
                f"アドレスを決める欄（address: true）が 2 つ以上ある: {sorted(addresses)}",
            )
        if len(self.problems) > before:
            return None
        return {"words": compiled_words, "fields": out_fields, "readers": readers}

    def as_mode_reads(self, spec):
        """as_mode の欄が、続くワードを読むかを見る。

        Args:
            spec (dict): register の欄の設定。

        Returns:
            bool: 指すモードの形のどれかが続くワードを読めば True。
        """
        mode = self.raw["modes"].get(spec.get("as_mode"))
        if not isinstance(mode, dict):
            return False
        return any(
            isinstance(f, dict) and ("words" in f or "fields" in f)
            for f in mode.get("forms") or []
        )

    def check_field(self, where, fname, spec, fields, in_words, size, in_form):
        """欄の設定を 1 つ検査する。

        Args:
            where (str): 文面に出す場所。
            fname (str): 欄の名前。
            spec (dict): 欄の設定。
            fields (dict): 同じ行（形）の欄の設定（ほかの欄を指す所を確かめる）。
            in_words (dict[str, int]): ワードの中の欄の名前と幅。
            size (str | None): 行の `size` キー。
            in_form (bool): モードの形なら True。

        Returns:
            dict | None: 直した設定。読めなければ None。
        """
        if not isinstance(fname, str) or not NAME.match(fname) or fname in _FALSY_NAMES:
            self.bad(where, f"欄の名前に使えない: {fname!r}")
            return None
        if not isinstance(spec, dict) or spec.get("kind") not in _KIND_KEYS:
            self.bad(where, f"知らない欄の種類: {spec!r}")
            return None
        kind = spec["kind"]
        if set(spec) - _KIND_KEYS[kind]:
            self.bad(
                where,
                f"{kind} の欄に知らないキー: {sorted(set(spec) - _KIND_KEYS[kind])}",
            )
            return None
        out = dict(spec)
        width = in_words.get(fname)

        def field_kind(name):
            """同じ行の欄の種類を返す。

            Args:
                name (str): 欄の名前。

            Returns:
                str | None: 種類。無い欄なら None。
            """
            other = fields.get(name)
            return other.get("kind") if isinstance(other, dict) else None

        def check_size_from():
            """size_from が encoding の欄を指し、その字がサイズの表にあることを確かめる。"""
            value = spec.get("size_from")
            if value is None:
                return
            if value == OPERAND and in_form:
                return
            if field_kind(value) != "encoding":
                self.bad(where, f"size_from が encoding の欄を指していない: {value!r}")
                return
            letters = set(
                self.encodings.get(fields[value]["encoding"], {})
                .get("values", {})
                .values()
            )
            unknown = {letter for letter in letters if not self.known_size(letter)}
            if unknown:
                self.bad(
                    where,
                    f"size_from の値の表に、サイズの表に無い字がある: {sorted(unknown)}",
                )

        if kind in ("register", "ea") and spec.get("access") not in ACCESS:
            self.bad(where, f"知らない access: {spec.get('access')!r}")
        if kind == "register":
            ways = [k for k in ("file", "file_from", "as_mode") if k in spec]
            if len(ways) != 1:
                self.bad(where, f"file、file_from、as_mode のどれか 1 つが要る: {ways}")
            if "file" in spec and not (
                isinstance(spec["file"], str) and NAME.match(spec["file"])
            ):
                self.bad(where, f"file が名前でない: {spec['file']!r}")
            if "file_from" in spec and field_kind(spec["file_from"]) != "encoding":
                self.bad(
                    where,
                    f"file_from が encoding の欄を指していない: {spec['file_from']!r}",
                )
            if "as_mode" in spec:
                mode = self.modes.get(spec["as_mode"])
                if mode is None or mode["register"] is not None:
                    self.bad(
                        where,
                        f"as_mode が Register の番号のモードを指していない: {spec['as_mode']!r}",
                    )
            elif spec.get("access") == "addr":
                self.bad(where, "access: addr は ea の欄と as_mode の欄だけ")
            if "size_from" in spec and "as_mode" not in spec:
                self.bad(where, "register の size_from は as_mode の欄だけ")
            if "indirect" in spec and (
                spec["indirect"] is not True
                or "as_mode" in spec
                or spec.get("access") == "addr"
            ):
                self.bad(
                    where, "indirect は true だけで、as_mode と addr とは一緒に書かない"
                )
            if width is None:
                self.bad(where, "register の欄がワードに無い")
            check_size_from()
        elif kind == "ea":
            if width != 6:
                self.bad(where, "ea の欄がワードの中の幅 6 の欄でない")
            if spec.get("order", "mode_register") not in _ORDERS:
                self.bad(where, f"知らない order: {spec['order']!r}")
            modes = spec.get("modes")
            if not isinstance(modes, list) or not modes:
                self.bad(where, "modes が空")
                return None
            entries = []
            for m in modes:
                entry = {"mode": m} if isinstance(m, str) else m
                if (
                    not isinstance(entry, dict)
                    or set(entry) - MODE_ENTRY_KEYS
                    or "mode" not in entry
                ):
                    self.bad(where, f"modes の項目として読めない: {m!r}")
                    continue
                if entry["mode"] not in self.modes:
                    self.bad(where, f"モードの表に無いモード: {entry['mode']!r}")
                if "size" in entry and not self.known_size(entry["size"]):
                    self.bad(where, f"サイズの表に無い size: {entry['size']!r}")
                if "block" in entry:
                    self.check_name(where, entry["block"], "block")
                if "when" in entry:
                    self.check_condition(where, entry["when"], fields)
                entries.append(dict(entry))
                needs_operand = self.mode_needs_operand_size(entry["mode"])
                if (
                    needs_operand
                    and "size" not in entry
                    and "size_from" not in spec
                    and size is None
                ):
                    self.bad(
                        where,
                        f"モード {entry['mode']} は長さがオペランドのサイズで決まるのに、size_from も行の size も無い",
                    )
            out["modes"] = entries
            check_size_from()
        elif kind == "encoding":
            table = self.encodings.get(spec.get("encoding"))
            if table is None:
                self.bad(where, f"値の表に無い: {spec.get('encoding')!r}")
            elif width is None:
                self.bad(where, "encoding の欄がワードに無い")
            elif table["width"] != width:
                self.bad(
                    where, f"値の表のキーの幅 {table['width']} が欄の幅 {width} と違う"
                )
        elif kind == "reserved":
            value = spec.get("value")
            if width is None or not (
                isinstance(value, str) and FIXED.match(value) and len(value) == width
            ):
                self.bad(
                    where,
                    f"reserved の value が欄と同じ幅の 0 と 1 の文字列でない: {value!r}",
                )
            else:
                out["value"] = int(value, 2)
        elif kind == "register_list":
            files = spec.get("files")
            if width is None or not (
                isinstance(files, list)
                and len(files) == width
                and all(isinstance(f, str) and f for f in files)
            ):
                self.bad(where, "files が欄の幅と同じ数の名前でない")
            if "reverse_when" in spec:
                self.check_condition(where, spec["reverse_when"], fields)
        else:  # 数の種類（続くワードから読めるもの）
            if "zero_means" in spec and not isinstance(spec["zero_means"], int):
                self.bad(where, "zero_means が数でない")
            if "address" in spec and (spec["address"] is not True or not in_form):
                self.bad(where, "address は true だけで、モードの形の欄にだけ書ける")
            if kind == "displacement":
                base = spec.get("base")
                if spec.get("address") is True and base is None:
                    self.bad(where, "address を書いた displacement に base が無い")
                if (
                    base is not None
                    and not (isinstance(base, int) and not isinstance(base, bool))
                    and not (in_form and base == EXTENSION)
                ):
                    self.bad(
                        where,
                        f"base が数でも（モードの形の）extension でもない: {base!r}",
                    )
                if "rule" in spec:
                    rule = self.rules.get(spec["rule"])
                    if rule is None:
                        self.bad(where, f"規則の表に無い: {spec['rule']!r}")
                    elif width is None or rule["width"] not in (None, width):
                        self.bad(
                            where,
                            "規則は、ワードの中の、規則のキーと同じ幅の欄にだけ書ける",
                        )
            if width is None:  # 続くワードの欄
                has_bits = "bits" in spec or "words" in spec
                if has_bits:
                    ok = (
                        isinstance(spec.get("bits"), int)
                        and isinstance(spec.get("words"), int)
                        and 0 < spec["bits"] <= spec["words"] * WORD_BITS
                    )
                    if not ok or "size_from" in spec:
                        self.bad(
                            where,
                            "bits と words（words の幅に収まる数）か、size_from のどちらかを書く",
                        )
                elif "size_from" not in spec and size is None:
                    self.bad(
                        where,
                        "続くワードの欄に bits と words も size_from も無く、行に size も無い",
                    )
                check_size_from()
            elif "bits" in spec or "words" in spec or "size_from" in spec:
                self.bad(where, "ワードの中の欄に bits、words、size_from は書かない")
        return out

    def mode_needs_operand_size(self, mode):
        """モードの形の長さが、オペランドのサイズで決まるかを見る。

        Args:
            mode (str): モードの名前。

        Returns:
            bool: 形の欄に `size_from: operand` があれば True。
        """
        spec = self.raw["modes"].get(mode)
        if not isinstance(spec, dict):
            return False
        return any(
            isinstance(f, dict)
            and any(
                isinstance(s, dict) and s.get("size_from") == OPERAND
                for s in (f.get("fields") or {}).values()
            )
            for f in spec.get("forms") or []
        )

    def check_condition(self, where, cond, fields):
        """when と reverse_when の条件を検査する。

        Args:
            where (str): 文面に出す場所。
            cond (dict): 欄の名前と字の並び。
            fields (dict): 同じ行の欄の設定。
        """
        if not isinstance(cond, dict) or not cond:
            self.bad(where, f"条件として読めない: {cond!r}")
            return
        for name, values in cond.items():
            kind = (
                fields.get(name, {}).get("kind")
                if isinstance(fields.get(name), dict)
                else None
            )
            if kind not in ("encoding", "ea"):
                self.bad(where, f"条件が encoding か ea の欄を指していない: {name!r}")
            if not (
                isinstance(values, list)
                and values
                and all(isinstance(v, str) for v in values)
            ):
                self.bad(where, f"条件の値が字の並びでない: {name} {values!r}")

    def check_name(self, where, value, what):
        """名前として使える字かを確かめる。

        Args:
            where (str): 文面に出す場所。
            value (str): 名前。
            what (str): 文面に出す種類（block など）。
        """
        if not (isinstance(value, str) and NAME.match(value)):
            self.bad(where, f"{what} が名前でない: {value!r}")

    def check_source(self, where, value):
        """source がページの番号の並びかを確かめる。

        Args:
            where (str): 文面に出す場所。
            value (list[int]): source の値。
        """
        if not (
            isinstance(value, list)
            and value
            and all(
                isinstance(p, int) and not isinstance(p, bool) and p > 0 for p in value
            )
        ):
            self.bad(where, f"source がページの番号の並びでない: {value!r}")

    # ---- コア ----

    def compile_cores(self, rows):
        """コアのファイルを検査して直す。

        Args:
            rows (list[dict]): 直した命令の行（使われているブロックと規則を知るため）。

        Returns:
            dict: コアの名前と（`blocks`、`address_bits`、`rules`、`pending_rules`、
                `fixed_fields`）。
        """
        data = self.cores_data
        if set(data) != {"format", "cores", ASSEMBLER} or not isinstance(
            data["cores"], dict
        ):
            self.bad("cores.yaml", f"キーが format と cores と {ASSEMBLER} でない")
            return {}
        blocks = {r["block"] for r in rows}
        blocks |= {f["block"] for m in self.modes.values() for f in m["forms"]}
        blocks |= {
            e["block"]
            for r in rows
            for s in r["fields"].values()
            for e in s.get("modes", [])
            if "block" in e
        }
        out = {}
        for name, spec in data["cores"].items():
            where = f"cores.yaml {name}"
            keys = {"blocks", "address_bits", "rules", "pending_rules", "fixed_fields"}
            if (
                not isinstance(spec, dict)
                or set(spec) - keys
                or not {"blocks", "address_bits"} <= set(spec)
            ):
                self.bad(
                    where,
                    f"キーが {sorted(keys)} の中でない、または blocks か address_bits が無い",
                )
                continue
            bits = spec["address_bits"]
            if type(bits) is not int or not 1 <= bits <= _ADDRESS_BITS_LIMIT:
                self.bad(
                    where, f"address_bits が 1〜{_ADDRESS_BITS_LIMIT} の整数でない"
                )
            core_blocks = spec["blocks"]
            if not isinstance(core_blocks, list) or set(core_blocks) - blocks:
                self.bad(
                    where,
                    f"表に無いブロック: {sorted(set(core_blocks or []) - blocks)}",
                )
            rules = spec.get("rules") or {}
            pending = spec.get("pending_rules") or []
            for rule, version in rules.items():
                if version not in self.rules.get(rule, {}).get("versions", {}):
                    self.bad(where, f"規則 {rule} にバージョン {version!r} が無い")
            if set(rules) & set(pending):
                self.bad(where, "同じ規則が rules と pending_rules の両方にある")
            used = {
                s["rule"]
                for r in rows
                if r["block"] in core_blocks
                for s in r["fields"].values()
                if "rule" in s
            }
            if used - set(rules) - set(pending):
                self.bad(
                    where,
                    f"バージョンを選んでいない規則: {sorted(used - set(rules) - set(pending))}",
                )
            fixed = self.compile_fixed_fields(where, spec, core_blocks, rows)
            out[name] = {
                "blocks": list(core_blocks),
                "address_bits": bits,
                "rules": dict(rules),
                "pending_rules": list(pending),
                "fixed_fields": fixed,
            }
        return out

    def compile_assembler(self, rows):
        """コアのファイルの `assembler` の節（通常のソースだけの決まり）を検査して直す。

        `register_aliases` はレジスターの別名から、逆アセンブラの出す名前。`bit_numbers` は、
        値を相手のオペランドのサイズのビットの数より小さく絞る欄（`field`）と、その相手の
        ea の欄（`operand`）の組の並び。どの組も、2 つの欄を持つ行が表になければならない。
        `data_sizes` は、`dc`・`dcb` が値を整数として置くサイズの字の並び（サイズの表にある字）。
        `float_sizes` は、FPU のデータの形が浮動小数点の数になるサイズの字の並び（サイズの表にある字で、
        `data_sizes` と重ならない）。`float_formats` は、`float_sizes` の字から形式の項目（指数と仮数の
        ビットの数、指数の偏り、整数のビットを持つか、0 の所のビットの数、非正規化数の 2 の指数）。
        符号の 1 ビットと合わせて、サイズの表のビットの数になる。
        `instruction_aliases` は、命令の別名から命令の名前（どちらも小文字の名前で、別の名前）。
        別名の先の命令がどのコアにあるかは、アセンブラが組み立てるときにコアごとに引く。
        `exchanged_operands` は、2 つのオペランドを入れ替えて読める命令の名前の並び（表の行の
        名前。重ならない）。`rewrites` は、命令の名前から、オペランドの形で決まる別の命令の名前の
        並び（どれも表の行の名前で、重ならず、元の名前を含まない）。`data_format_fields` は、
        asm の名前の後ろのサイズの字の所（`名前.{欄}`）に出てくる欄の名前の並び。
        `default_size` と `default_index_size` は、サイズの表の字。`short_branch_letters` は、
        分岐のバイトの変位を表す字（小文字 1 字。重ならない）の並び。

        Args:
            rows (list[dict]): 直した命令の行。

        Returns:
            dict: `register_aliases`（dict[str, str]）、`bit_numbers`（list[dict[str, str]]）、
                `data_sizes`（list[str]）、`float_sizes`（list[str]）、`float_formats`
                （dict[str, dict]）、`instruction_aliases`（dict[str, str]）、
                `exchanged_operands`（list[str]）、`rewrites`（dict[str, list[str]]）、
                `data_format_fields`（list[str]）、`default_size`・`default_index_size`（str）、
                `short_branch_letters`（list[str]）。
        """
        where = f"cores.yaml {ASSEMBLER}"
        data = (
            self.cores_data.get(ASSEMBLER)
            if isinstance(self.cores_data, dict)
            else None
        )
        if not isinstance(data, dict) or set(data) != _ASSEMBLER_KEYS:
            self.bad(where, f"キーが {sorted(_ASSEMBLER_KEYS)} でない")
            return {
                "register_aliases": {},
                "bit_numbers": [],
                "data_sizes": [],
                "float_sizes": [],
                "float_formats": {},
                "instruction_aliases": {},
                "exchanged_operands": [],
                "rewrites": {},
                "data_format_fields": [],
                "default_size": "",
                "default_index_size": "",
                "short_branch_letters": [],
            }
        aliases = data["register_aliases"]
        if not isinstance(aliases, dict) or not all(
            isinstance(k, str)
            and isinstance(v, str)
            and _NAME.match(k)
            and _NAME.match(v)
            for k, v in aliases.items()
        ):
            self.bad(
                where, "register_aliases が、小文字の名前から小文字の名前の表でない"
            )
            aliases = {}
        pairs = data["bit_numbers"]
        if not isinstance(pairs, list) or not all(
            isinstance(p, dict)
            and set(p) == _BIT_NUMBER_KEYS
            and all(isinstance(v, str) for v in p.values())
            for p in pairs
        ):
            self.bad(where, "bit_numbers が、field と operand の組の並びでない")
            pairs = []
        for pair in pairs:
            if not any(
                r["fields"].get(pair["field"], {}).get("kind") == "unsigned"
                and r["fields"].get(pair["operand"], {}).get("kind") == "ea"
                for r in rows
            ):
                self.bad(
                    where,
                    f"bit_numbers の {pair['field']} と {pair['operand']} を、"
                    "unsigned と ea の欄として持つ行が無い",
                )
        letters = data["data_sizes"]
        if (
            not isinstance(letters, list)
            or not letters
            or len(set(letters)) != len(letters)
            or not all(isinstance(x, str) and x in self.sizes for x in letters)
        ):
            self.bad(where, "data_sizes が、サイズの表の字の重ならない並びでない")
            letters = []
        reals = data["float_sizes"]
        if (
            not isinstance(reals, list)
            or len(set(map(str, reals))) != len(reals)
            or not all(
                isinstance(x, str) and x in self.sizes and x not in letters
                for x in reals
            )
        ):
            self.bad(
                where,
                "float_sizes が、サイズの表の字（data_sizes の外）の重ならない並びでない",
            )
            reals = []
        formats_of = self.compile_float_formats(where, data["float_formats"], reals)
        renames = data["instruction_aliases"]
        if not isinstance(renames, dict) or not all(
            isinstance(k, str)
            and isinstance(v, str)
            and _NAME.match(k)
            and _NAME.match(v)
            and k != v
            for k, v in renames.items()
        ):
            self.bad(
                where,
                "instruction_aliases が、小文字の名前から別の小文字の名前の表でない",
            )
            renames = {}
        exchanged = data["exchanged_operands"]
        row_names = {r["name"] for r in rows}
        if (
            not isinstance(exchanged, list)
            or len(set(map(str, exchanged))) != len(exchanged)
            or not all(isinstance(x, str) and x in row_names for x in exchanged)
        ):
            self.bad(where, "exchanged_operands が、表の行の名前の重ならない並びでない")
            exchanged = []
        rewrites = data["rewrites"]
        if not isinstance(rewrites, dict) or not all(
            k in row_names
            and isinstance(v, list)
            and v
            and len(set(map(str, v))) == len(v)
            and all(isinstance(x, str) and x in row_names and x != k for x in v)
            for k, v in rewrites.items()
        ):
            self.bad(
                where,
                "rewrites が、表の行の名前から、ほかの行の名前の重ならない並びの表でない",
            )
            rewrites = {}
        placed = {
            m.group(1)
            for r in rows
            for m in [re.match(r"^[^ .]+\.\{(\w+)\}", r["asm"])]
            if m
        }
        formats = data["data_format_fields"]
        if (
            not isinstance(formats, list)
            or len(set(map(str, formats))) != len(formats)
            or not all(isinstance(x, str) and x in placed for x in formats)
        ):
            self.bad(
                where,
                "data_format_fields が、asm のサイズの字の所の欄の名前の重ならない並びでない",
            )
            formats = []
        defaults = {}
        for key in ("default_size", "default_index_size"):
            value = data[key]
            if not isinstance(value, str) or value not in self.sizes:
                self.bad(where, f"{key} が、サイズの表の字でない")
                value = ""
            defaults[key] = value
        short = data["short_branch_letters"]
        if (
            not isinstance(short, list)
            or len(set(map(str, short))) != len(short)
            or not all(isinstance(x, str) and re.fullmatch(r"[a-z]", x) for x in short)
        ):
            self.bad(
                where, "short_branch_letters が、小文字 1 字の重ならない並びでない"
            )
            short = []
        return {
            "register_aliases": dict(aliases),
            "bit_numbers": [dict(p) for p in pairs],
            "data_sizes": list(letters),
            "float_sizes": list(reals),
            "float_formats": formats_of,
            "instruction_aliases": dict(renames),
            "exchanged_operands": list(exchanged),
            "rewrites": {k: list(v) for k, v in rewrites.items()},
            "data_format_fields": list(formats),
            **defaults,
            "short_branch_letters": list(short),
        }

    def compile_float_formats(self, where, formats, reals):
        """`assembler` の節の `float_formats` を検査する。

        字は `float_sizes` の字。項目は `_FLOAT_FORMAT_KEYS` で、`integer_bit` は真偽、ほかは整数
        （`denormal_exponent` は負、ほかは 0 以上で、指数と仮数のビットは 1 以上）。符号の 1 ビットと、
        指数、0 の所、整数のビット、仮数のビットを足すと、サイズの表のビットの数になる。

        Args:
            where (str): エラーの所。
            formats: `float_formats` の中身。
            reals (list[str]): 検査した `float_sizes`。

        Returns:
            dict[str, dict]: 字から形式の項目。エラーがあれば空。
        """
        if not isinstance(formats, dict) or not all(
            isinstance(k, str) and k in reals for k in formats
        ):
            self.bad(where, "float_formats が、float_sizes の字からの表でない")
            return {}
        out = {}
        for letter, spec in formats.items():
            if (
                not isinstance(spec, dict)
                or set(spec) != _FLOAT_FORMAT_KEYS
                or not isinstance(spec["integer_bit"], bool)
                or not all(
                    isinstance(spec[k], int) and not isinstance(spec[k], bool)
                    for k in _FLOAT_FORMAT_KEYS - {"integer_bit"}
                )
                or spec["denormal_exponent"] >= 0
                or min(spec["exponent_bits"], spec["fraction_bits"]) < 1
                or min(spec["bias"], spec["reserved_bits"]) < 0
            ):
                self.bad(
                    where, f"float_formats の {letter!r} の項目が読めない: {spec!r}"
                )
                return {}
            total = (
                1
                + spec["exponent_bits"]
                + spec["reserved_bits"]
                + int(spec["integer_bit"])
                + spec["fraction_bits"]
            )
            if total != self.sizes[letter][0]:
                self.bad(
                    where,
                    f"float_formats の {letter!r} のビットの数 {total} が、"
                    f"サイズの表の {self.sizes[letter][0]} でない",
                )
                return {}
            out[letter] = dict(spec)
        return out

    def compile_fixed_fields(self, where, spec, core_blocks, rows):
        """コアが、ブロックの行のワードの中の欄に決めた値（`fixed_fields`）を検査する。

        `{ブロック: {欄の名前: "0101"}}`。そのブロックの行のうち、その欄をワードの中に持つ行は、
        このコアではその値のときだけ当たる。欄は unsigned で、どの行でも同じ幅でなければならない。

        Args:
            where (str): エラーの場所。
            spec (dict): コアの設定。
            core_blocks (list[str]): コアのブロック。
            rows (list[dict]): 直した命令の行。

        Returns:
            dict[str, dict[str, int]]: ブロックと（欄の名前と値）。
                例: `{"xyz_block": {"cpid": 1}}`
        """
        data = spec.get("fixed_fields") or {}
        out = {}
        if not isinstance(data, dict):
            self.bad(where, f"fixed_fields が読めない: {data!r}")
            return out
        for block, fields in data.items():
            if block not in (core_blocks or []):
                self.bad(where, f"fixed_fields のブロックがコアに無い: {block!r}")
                continue
            if not isinstance(fields, dict):
                self.bad(where, f"fixed_fields の {block} が読めない: {fields!r}")
                continue
            for fname, bits in fields.items():
                widths = {
                    w["fields"][fname][1]
                    for r in rows
                    if r["block"] == block
                    for w in r["words"]
                    if fname in w["fields"]
                }
                kinds = {
                    r["fields"][fname]["kind"]
                    for r in rows
                    if r["block"] == block
                    and any(fname in w["fields"] for w in r["words"])
                }
                ok = (
                    isinstance(bits, str)
                    and FIXED.match(bits)
                    and widths == {len(bits)}
                    and kinds == {"unsigned"}
                )
                if not ok:
                    self.bad(
                        where,
                        f"fixed_fields の {block}.{fname} が、そのブロックの行のワードの中の"
                        f" unsigned の欄（同じ幅）に当たらない: {bits!r}",
                    )
                    continue
                out.setdefault(block, {})[fname] = int(bits, 2)
        return out


# ---- 書き出し ----------------------------------------------------------------------

HEADER = '''"""生成したファイル。手で直さない（tools/generate_tables.py で作り直す）。

src/p68k/tables の表と src/p68k/cores.yaml を、解釈器が読む形に直したもの。
"""

# fmt: off
TABLES = '''


def render(data):
    """直した表を、Python のモジュールの文字にする。

    Args:
        data (dict): 直した表。

    Returns:
        str: モジュールの中身。
    """
    return HEADER + pprint.pformat(data, width=100, sort_dicts=False) + "\n"


def main(argv=None):
    """コマンドとして走らせる。

    Args:
        argv (list[str] | None): 引数。None ならコマンドの引数。

    Returns:
        int: 終わりのコード（0 なら成功）。
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="書いてあるものが最新かを確かめる"
    )
    args = parser.parse_args(argv)
    try:
        text = render(load())
    except TableError as e:
        print("表にエラーがある:", file=sys.stderr)
        for p in e.problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print(f"{OUTPUT.name} が表と合っていない（生成し直す）", file=sys.stderr)
            return 1
        return 0
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTPUT.relative_to(ROOT).as_posix()} を書いた（行 {text.count(chr(10))}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
