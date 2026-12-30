#!/usr/bin/env python3

"""逆アセンブルの出力（組み直せるソース）。

命令（walk の結果か、頭から読んだもの）とバイト列から、p68k.assemble で組み直せるソースを作る。

* 命令は、字をアセンブラの核で組み立てて元のワードに戻り（`Assembler.round_trip`）、逆アセンブル出力の
  行としてオペランドを読めるものだけを命令として出す。そうでないものは `dc.w` でワードのとおりに出し、
  命令の字をコメントに付ける（たとえば、レジスターのマスクが 0 の並びは、核では読めても、行としては
  オペランドが無い）
* 命令でないワード（呼び出し側が渡した代わりの読み方。A-line のワードなど）は `dc.w` で出し、名前を
  コメントに付ける
* 命令の無い所はデータとして `dc.w`（ワードにならない端は `dc.b`）で出し、バイトを文字にしたもの
  （`[...]`）をコメントに付ける。文字の表は呼び出し側が渡せる（config の `chr`）
* 命令の飛び先やアドレスの欄の値が、行の頭（命令かデータの行）なら、その行にラベル `L_xxxxxxxx` を
  付け、数の代わりにラベルを書く。行の途中を指すものは、数のまま書く
* 呼び出し側が渡したラベルの名前（config の `labels`）とコメント（`comments`）を付ける
* データの書式（config の `data` の `fmt`）の範囲は、書式の型の並びを範囲の先頭から繰り返して、
  型ごとに 1 行で出す。32 ビットの型の値が、ラベルか `equ` のアドレスなら名前で書く
* `equ`（バイト列の外のアドレスと名前）は、ソースの頭に `名前 equ 値` で並べ、命令のアドレスの欄と
  32 ビットの型の値で、そのアドレスを名前で書く
* 出す範囲（`span`）を渡すと、範囲の中の行だけを出す。範囲の中で使う外の名前（ラベルと `equ`）を
  ソースの頭に `equ` で並べるので、範囲だけの出力も組み直せる
* ダンプ（`dump`）では、行のアドレスと命令のワードをコメントに付ける

コメントは、どれも `;` の後ろに置くので、組み直しには響かない。

`dc` のサイズ指定は、サイズの表から幅で引く（`size_letters`。実際の表では 8 ビットが b、16 ビットが
w。ソースのアセンブラも同じ表で読む）。数は、config と同じ Python の書き方（0x）で
書く。
"""

import re
from bisect import bisect_right

from p68k._assembler import Assembler
from p68k._decoder import Displacement, Instruction, Mode, Number
from p68k._errors import LineError
from p68k._format import MOTOROLA, text
from p68k._instructions import InstructionSet
from p68k._lines import BOM, header_line
from p68k._symbols import reserved_words
from p68k._tokenizer import DOT, tokenize

_INDENT = "    "
_BYTE_BITS = 8
_WORD_BYTES = 2
# データの dc.w を 1 行に並べるワードの数
_PER_LINE = 8
_ADDRESS_MASK = (1 << 32) - 1
# コメントを始める桁（行の字がこれより短ければ、空白で埋める）
_COLUMN = 40
_BYTE_VALUES = 1 << _BYTE_BITS
# ラベルの名前に使える字（ソースのアセンブラの読み方と同じ）
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_@]*$")
_WORD = re.compile(r"[a-z_][a-z0-9_@]*", re.IGNORECASE)
# ソースの疑似命令の名前。ラベルの名前には使えない
_DIRECTIVES = frozenset({"org", "dc", "equ"})
# データの書式で、値を名前で書く型の幅（アドレスの幅）
_ADDRESS_BITS = 32
# 出力に BOM を書くと、組み立てるときにエラーになる（チャンクの頭のほかはエラー）
_BOM_MESSAGE = "{what} must not contain a byte order mark (U+FEFF)"

# 既定の文字の表: ASCII の印字できる字はその字、ほかは「.」
DEFAULT_CHARACTERS = tuple(
    c if c.isascii() and c.isprintable() else "." for c in map(chr, range(_BYTE_VALUES))
)


def label_name(address):
    """アドレスのラベルの名前。

    Args:
        address (int): アドレス。

    Returns:
        str: 名前（`L_` と 8 桁の 16 進）。
    """
    return f"L_{address:08X}"


def size_letters(tables):
    """幅から、サイズ指定を引く表を作る。

    サイズの表（sizes.yaml）で、その幅に当たる字が 1 つだけの幅だけを入れる。

    Args:
        tables (dict): 表。

    Returns:
        dict[int, str]: 幅と字。
            例: `{8: "b", 16: "w", 64: "d"}`（32 ビットと 96 ビットは字が 2 つあるので入れない）
    """
    widths = {}
    for letter, (bits, _) in tables["sizes"].items():
        widths.setdefault(bits, []).append(letter)
    return {bits: letters[0] for bits, letters in widths.items() if len(letters) == 1}


def _addresses(instruction):
    """命令が指すアドレス（飛び先と、アドレスの欄の値）。

    Args:
        instruction (Instruction): 命令。

    Returns:
        set[int]: アドレス。
    """
    found = set(instruction.targets)
    for value in instruction.values.values():
        inner = value.values.values() if isinstance(value, Mode) else [value]
        for v in inner:
            if isinstance(v, Displacement) and v.target is not None:
                found |= {v.target}
            elif isinstance(v, Number) and v.address:
                found |= {v.value & _ADDRESS_MASK}
    return found


def check_characters(characters):
    """文字の表を確かめる。

    Args:
        characters (Sequence[str]): バイトの値ごとの字（256 個）。

    Returns:
        tuple[str, ...]: 文字の表。

    Raises:
        ValueError: 256 個の字の並びでないか、改行か BOM を含む字がある。
    """
    characters = tuple(characters)
    if len(characters) != _BYTE_VALUES or not all(
        isinstance(c, str) for c in characters
    ):
        raise ValueError(f"chr must be a sequence of {_BYTE_VALUES} strings")
    if any("\n" in c or "\r" in c for c in characters):
        raise ValueError("chr strings must contain no line breaks")
    if any(BOM in c for c in characters):
        raise ValueError(_BOM_MESSAGE.format(what="chr strings"))
    return characters


def _check_note(value, what):
    """コメントの字を確かめる。

    Args:
        value (object): コメント。
        what (str): エラーメッセージに使う名前。

    Raises:
        ValueError: 字でない。
    """
    if not isinstance(value, str):
        raise ValueError(f"{what} must be a string: {value!r}")


def _normalize_labels(labels):
    """`labels` のアドレスを確かめる（名前は `Listing._check_names` で確かめる）。

    Args:
        labels (dict[int, str] | None): アドレスとラベルの名前。

    Returns:
        dict[int, str]: 写し。

    Raises:
        ValueError: アドレスが整数でない。
    """
    labels = dict(labels or {})
    for address in labels:
        if not isinstance(address, int):
            raise ValueError(f"invalid labels address: {address!r}")
    return labels


def _normalize_equ(equ):
    """`equ` の書き方をそろえる（字なら名前だけ）。

    Args:
        equ (dict[int, str | dict] | None): アドレスと名前。dict なら `name` と `comment`。
            例: `{16777216: "xyz_port", 16777218: {"name": "xyz_flag", "comment": "架空"}}`

    Returns:
        dict[int, dict[str, str]]: アドレスと、`name` と `comment`。
            例: `{16777216: {"name": "xyz_port"}, 16777218: {"name": "xyz_flag", "comment": "架空"}}`

    Raises:
        ValueError: 書き方が違う。
    """
    found = {}
    for address, value in (equ or {}).items():
        if not isinstance(address, int) or not 0 <= address <= _ADDRESS_MASK:
            raise ValueError(f"invalid equ address: {address!r}")
        if isinstance(value, str):
            value = {"name": value}
        if (
            not isinstance(value, dict)
            or "name" not in value
            or set(value) - {"name", "comment"}
        ):
            raise ValueError(
                f"equ at {address:#x} must be a name, or a dict with name and comment"
            )
        _check_note(value.get("comment", ""), f"equ comment at {address:#x}")
        if any(c in value.get("comment", "") for c in "\n\r"):
            raise ValueError(f"equ comment at {address:#x} must contain no line breaks")
        if BOM in value.get("comment", ""):
            raise ValueError(_BOM_MESSAGE.format(what=f"equ comment at {address:#x}"))
        found[address] = value
    return found


def normalize_comments(comments):
    """コメントの書き方をそろえる（字なら行のコメント）。

    Args:
        comments (dict[int, str | dict] | None): アドレスとコメント。dict なら `line`（行の後ろ）と
            `block`（行の前に置く行。改行で何行にも分けられる）。
            例: `{4096: "入口", 4352: {"line": "数える", "block": "下ごしらえ"}}`

    Returns:
        dict[int, dict[str, str]]: アドレスと、`line` と `block`。
            例: `{4096: {"line": "入口"}, 4352: {"line": "数える", "block": "下ごしらえ"}}`

    Raises:
        ValueError: 書き方が違う。
    """
    found = {}
    for address, value in (comments or {}).items():
        if not isinstance(address, int):
            raise ValueError(f"invalid comments address: {address!r}")
        if isinstance(value, str):
            value = {"line": value}
        if not isinstance(value, dict) or set(value) - {"line", "block"}:
            raise ValueError(
                f"comment at {address:#x} must be a string, or a dict with line and block"
            )
        for key, note in value.items():
            _check_note(note, f"{key} comment at {address:#x}")
        if "\n" in value.get("line", "") or "\r" in value.get("line", ""):
            raise ValueError(
                f"line comment at {address:#x} must contain no line breaks"
            )
        if any(BOM in value.get(k, "") for k in ("line", "block")):
            raise ValueError(_BOM_MESSAGE.format(what=f"comment at {address:#x}"))
        found[address] = value
    return found


class Listing:
    """命令とバイト列から、組み直せるソースを作る。

    Attributes:
        assembler (Assembler): 往復を確かめるアセンブラの核。
    """

    def __init__(self, core):
        """コアを決める。

        Args:
            core (Core): コア。
        """
        self.assembler = Assembler(core)
        self._core = core.name
        # 名前にできない語と、dc の字は、アセンブラと同じ（組み直せる出力だけを出すため）
        instructions = InstructionSet(core)
        self._instructions = instructions
        self._reserved = reserved_words(
            instructions.names,
            instructions.registers,
            instructions.instruction_aliases,
        )
        self._data_sizes = tuple(core.tables["assembler"]["data_sizes"])
        # 浮動小数点の数のデータの形の即値は、`#bits(0x…)` で出す（逆アセンブル出力の形。仕様 4 章）
        self._real_sizes = frozenset(core.tables["assembler"]["float_sizes"])
        letters = size_letters(core.tables)
        self._letters = letters[_WORD_BYTES * _BYTE_BITS], letters[_BYTE_BITS]
        self._widths = {
            letter: bits for letter, (bits, _) in core.tables["sizes"].items() if bits
        }

    def check_format(self, fmt):
        """データの書式（型の字を空白で区切った並び）を読む。

        型の字は、アセンブラの `dc` が受ける字（コアのファイルの `assembler` の `data_sizes`。
        実際の表では b、w、l）。

        Args:
            fmt (str): 書式。

        Returns:
            list[tuple[str, int]]: 型の字と、そのバイトの数。
                例: `"w w l"` なら `[("w", 2), ("w", 2), ("l", 4)]`

        Raises:
            ValueError: 書式が使えない。
        """
        if not isinstance(fmt, str) or not fmt.split():
            raise ValueError(f"fmt must be type letters separated by spaces: {fmt!r}")
        fields = []
        for letter in fmt.split():
            bits = self._widths.get(letter)
            if letter not in self._data_sizes or bits is None or bits % _BYTE_BITS:
                usable = " ".join(self._data_sizes)
                raise ValueError(f"unknown fmt type letter: {letter!r} ({usable})")
            fields.append((letter, bits // _BYTE_BITS))
        return fields

    def source(
        self,
        data,
        base,
        code,
        entries=(),
        labels=None,
        comments=None,
        characters=DEFAULT_CHARACTERS,
        dump=False,
        formats=(),
        equ=None,
        span=None,
    ):
        """ソースを作る。

        Args:
            data (bytes): バイト列。
            base (int): 先頭のアドレス。
            code (dict[int, object]): 命令（アドレス → 命令か、代わりの読み方）。
            entries (Iterable[int]): ラベルを付ける入口のアドレス。
            labels (dict[int, str] | None): アドレスとラベルの名前（`L_xxxxxxxx` の代わり）。
            comments (dict[int, str | dict] | None): アドレスとコメント（`normalize_comments`）。
            characters (Sequence[str]): データの行のコメントに使う、バイトの値ごとの字。
            dump (bool): 行のアドレスと命令のワードをコメントに付けるなら True。
            formats (Iterable[tuple[int, int, str]]): データの書式の範囲（開始、終了（含む）、書式）。
                命令の無い所にだけ効く。
                例: `[(8192, 8207, "w w l")]`
            equ (dict[int, str | dict] | None): バイト列の外のアドレスと名前（dict なら `name` と
                `comment`）。
            span (tuple[int, int] | None): 出す範囲（開始、終わりの次）。None なら全体。範囲に
                かかる命令は、全体を出す。

        Returns:
            tuple[str, dict[str, int]]: ソースと、数（instructions: 命令の行、words: 命令として出せず
            dc.w にした命令、other: 命令でないワード）。
                例: `(<ソース>, {"instructions": 120, "words": 2, "other": 3})`

        Raises:
            ValueError: ラベルやコメントの所が、バイト列の外か命令の途中にある。ラベルや `equ` の
                名前が使えない。`equ` のアドレスがバイト列の中にある。書式が使えない。
        """
        characters = check_characters(characters)
        comments = normalize_comments(comments)
        equ = _normalize_equ(equ)
        labels = _normalize_labels(labels)
        end = base + len(data)
        formats = [
            (max(low, base), min(high + 1, end), low, self.check_format(fmt))
            for low, high, fmt in formats
            if low < end and high >= base
        ]
        starts = {a for a in code if base <= a < end}
        inside = set()
        for a in starts:
            inside |= set(range(a + 1, a + code[a].length))
        low, high = span or (base, end)
        while low in inside:
            low -= 1
        while high in inside:
            high += 1

        def check(address, what):
            """ラベルやコメントの所が、行の頭になれるかを確かめる。"""
            if not base <= address < end:
                raise ValueError(f"{what} {address:#x} is outside the input bytes")
            if address in inside:
                raise ValueError(
                    f"{what} {address:#x} is in the middle of a decoded instruction"
                )

        for a in labels:
            check(a, "labels")
        for a in comments:
            check(a, "comments")
        for a in entries:
            check(a, "entry")
        for a in equ:
            if base <= a < end:
                raise ValueError(
                    f"equ {a:#x} is inside the input bytes (name addresses inside with labels)"
                )
        used = self._references(data, base, code, formats, base, end)
        wanted = set(entries) | set(labels) | {a for a in used if base <= a < end}
        names = {
            a: labels.get(a, label_name(a))
            for a in wanted
            if a in starts or a not in inside
        }
        equ_names = {a: e["name"] for a, e in equ.items()}
        self._check_names({**names, **equ_names}, {**labels, **equ_names}, code)
        known = {**names, **equ_names}
        if span:
            # 範囲だけのソースも組み直せるように、範囲の中で使う外の名前を equ で並べる
            equ = {
                a: equ.get(a, {"name": known[a]})
                for a in self._references(data, base, code, formats, low, high)
                if a in known and not low <= a < high
            }
        # 1 行目はヘッダー行（逆アセンブル出力の印と、コアの名前）
        lines = [header_line(self._core)]
        lines += [
            _join(
                f"{e['name']} equ {MOTOROLA.number(a)}",
                [e["comment"]] if "comment" in e else [],
            )
            for a, e in sorted(equ.items())
        ]
        lines.append(f"{_INDENT}org {MOTOROLA.number(low)}")
        counts = {"instructions": 0, "words": 0, "other": 0}
        address = low
        breaks = set(names) | starts | set(comments) | {high}
        for start, finish, _, _ in formats:
            breaks |= {start, finish}
        breaks = sorted(breaks)
        while address < high:
            comment = comments.get(address, {})
            lines += [f"; {b}" for b in comment.get("block", "").splitlines()]
            if address in names:
                lines.append(f"{names[address]}:")
            if address in starts:
                instruction = code[address]
                piece = data[address - base : address - base + instruction.length]
                rows = self._line(instruction, piece, address, known, counts, dump)
                address += instruction.length
            else:
                limit = breaks[bisect_right(breaks, address)]
                found = next((f for f in formats if f[0] <= address < f[1]), None)
                if found is None:
                    pieces = self._words(data[address - base : limit - base], address)
                else:
                    pieces = self._formatted(data, base, address, limit, found, known)
                rows = [
                    (body, [f"{a:08X}"] * dump + [self._characters(chunk, characters)])
                    for a, body, chunk in pieces
                ]
                address = limit
            if "line" in comment:
                rows[0][1].append(comment["line"])
            lines += [_join(body, notes) for body, notes in rows]
        return "\n".join(lines) + "\n", counts

    def _references(self, data, base, code, formats, low, high):
        """範囲の中の命令とデータの書式の値が指すアドレスを集める。

        Args:
            data (bytes): バイト列。
            base (int): 先頭のアドレス。
            code (dict[int, object]): 命令。
            formats (list[tuple[int, int, int, list]]): データの書式の範囲（開始、終わりの次、型の
                並びの起点、型）。
            low (int): 範囲の開始のアドレス。
            high (int): 範囲の終わりの次のアドレス。

        Returns:
            set[int]: アドレス。
        """
        found = set()
        for address, instruction in code.items():
            if low <= address < high and isinstance(instruction, Instruction):
                found |= _addresses(instruction)
        for start, finish, origin, fields in formats:
            for _, _, value, size in self._fields(
                data, base, max(start, low), min(finish, high), origin, fields
            ):
                if size * _BYTE_BITS == _ADDRESS_BITS:
                    found |= {value}
        return found

    def _check_names(self, names, labels, code):
        """ラベルの名前が使えるかを確かめる。

        アセンブラで名前にできない語（疑似命令、演算子、命令の名前と別名、レジスター）と、命令の字に
        出るワードは使えない。

        Args:
            names (dict[int, str]): 付けるラベル。
            labels (dict[int, str]): 呼び出し側が渡した名前。
            code (dict[int, object]): 命令。

        Raises:
            ValueError: 名前が使えないか、同じ名前が 2 つある。
        """
        used = set(_DIRECTIVES)
        for instruction in code.values():
            if isinstance(instruction, Instruction):
                used |= {w.lower() for w in _WORD.findall(text(instruction))}
        for address, name in labels.items():
            if not isinstance(name, str) or not _NAME.match(name):
                raise ValueError(f"invalid label name at {address:#x}: {name!r}")
            if name.lower() in self._reserved:
                raise ValueError(
                    f"label name at {address:#x} is reserved"
                    f" ({self._reserved[name.lower()]}): {name!r}"
                )
            if name.lower() in used:
                raise ValueError(
                    f"label name at {address:#x} is a word of the instruction syntax: {name!r}"
                )
        seen = {}
        for address, name in names.items():
            key = name.lower()
            if key in seen:
                raise ValueError(
                    f"same label name at two addresses: {name!r}"
                    f" ({seen[key]:#x} and {address:#x})"
                )
            seen[key] = address

    def _line(self, instruction, piece, address, names, counts, dump):
        """命令の行を作る。

        Args:
            instruction (object): 命令か、代わりの読み方。
            piece (bytes): そのワード。
            address (int): 命令のアドレス。
            names (dict[int, str]): ラベル。
            counts (dict[str, int]): 数（足していく）。
            dump (bool): アドレスとワードをコメントに付けるなら True。

        Returns:
            list[tuple[str, list[str]]]: 行の字と、コメントの並び（dc.w にしたワードが多ければ 2 行以上）。
        """
        if not isinstance(instruction, Instruction):
            counts["other"] += 1
            return self._commented(piece, address, instruction.mnemonic, dump)
        real = self._real_sizes
        if self.assembler.round_trip(instruction, piece) and self._reads_as_line(
            text(instruction, real_sizes=real)
        ):
            counts["instructions"] += 1
            notes = [f"{address:08X} {_hex_words(piece)}"] * dump
            return [(_INDENT + text(instruction, labels=names, real_sizes=real), notes)]
        counts["words"] += 1
        return self._commented(piece, address, text(instruction, real_sizes=real), dump)

    def _reads_as_line(self, line):
        """命令の字を、逆アセンブル出力の行としてオペランドまで読めるか。

        核の往復（`Assembler.round_trip`）は、行のトークンとオペランドの読み方を通らない。
        核が読めても行として読めない字（空のレジスターリスト `,-(a7)` など）を、ここで外す。
        読み方は、組み立ての行の段と同じもの（逆アセンブル出力の読み方）を呼ぶ。

        確かめるのは、オペランドの形が逆アセンブル出力の決まりに合うかまで。ラベルの置き場所、
        名前の定義、アドレスに依る長さなど、行全体を組み直せるかは、出力を組み直す検査が見る。

        Args:
            line (str): 命令の字（名前とオペランド）。

        Returns:
            bool: 読めれば True。
        """
        try:
            tokens = tokenize(line)
            start = 2 if len(tokens) > 1 and tokens[1].kind == DOT else 1
            mnemonic = "".join(token.text for token in tokens[:start]).lower()
            self._instructions.read_operands(mnemonic, tokens, start, recovery=True)
        except LineError:
            return False
        return True

    def _commented(self, piece, address, comment, dump):
        """ワードを dc.w の行にし、最後の行にコメントを付ける。

        Args:
            piece (bytes): ワード。
            address (int): ワードのアドレス。
            comment (str): コメント。
            dump (bool): アドレスをコメントに付けるなら True。

        Returns:
            list[tuple[str, list[str]]]: 行の字と、コメントの並び。
        """
        rows = [
            (body, [f"{a:08X}"] * dump) for a, body, _ in self._words(piece, address)
        ]
        rows[-1][1].append(comment)
        return rows

    def _words(self, data, address):
        """バイト列を dc.w と dc.b の行にする。

        Args:
            data (bytes): バイト列。
            address (int): 先頭のアドレス。

        Returns:
            list[tuple[int, str, bytes]]: 行のアドレス、行の字、行のバイト列。
        """
        word, byte = self._letters
        rows = []
        whole = len(data) - len(data) % _WORD_BYTES
        for i in range(0, whole, _WORD_BYTES * _PER_LINE):
            chunk = data[i : min(i + _WORD_BYTES * _PER_LINE, whole)]
            words = [
                int.from_bytes(chunk[j : j + _WORD_BYTES], "big")
                for j in range(0, len(chunk), _WORD_BYTES)
            ]
            body = f"{_INDENT}dc.{word} " + ",".join(f"0x{w:04X}" for w in words)
            rows.append((address + i, body, chunk))
        if whole < len(data):
            tail = data[whole:]
            body = f"{_INDENT}dc.{byte} " + ",".join(f"0x{b:02X}" for b in tail)
            rows.append((address + whole, body, tail))
        return rows

    @staticmethod
    def _fields(data, base, start, finish, low, fields):
        """データの書式の範囲の、型の並びの欄を、範囲の先頭から順に並べる。

        Args:
            data (bytes): バイト列。
            base (int): 先頭のアドレス。
            start (int): 並べる所の開始のアドレス。
            finish (int): 並べる所の終わりの次のアドレス。
            low (int): 書式の範囲の開始のアドレス（型の並びの起点）。
            fields (list[tuple[str, int]]): 型の字とバイトの数。
                例: `[("w", 2), ("l", 4)]`

        Yields:
            tuple[int, str | None, int, int]: 欄のアドレス、型の字（欄の途中から始まるか、範囲の
            終わりで欠けたバイトなら None）、値、バイトの数。
                例: `(8192, "w", 1000, 2)`、`(8198, None, 7, 1)`
        """
        record = sum(size for _, size in fields)
        offsets, at = [], 0
        for letter, size in fields:
            offsets.append((at, letter, size))
            at += size
        address = start
        while address < finish:
            phase = (address - low) % record
            letter, size = None, 0
            for at, field_letter, field_size in offsets:
                if at == phase:
                    letter, size = field_letter, field_size
                    break
            if letter is None or address + size > finish:
                ahead = [at for at, _, _ in offsets if at > phase] + [record]
                size = min(ahead[0] - phase, finish - address)
                letter = None
            value = int.from_bytes(data[address - base : address - base + size], "big")
            yield address, letter, value, size
            address += size

    def _formatted(self, data, base, address, limit, found, known):
        """データの書式の範囲を、型ごとに 1 行にする。

        Args:
            data (bytes): バイト列。
            base (int): 先頭のアドレス。
            address (int): 開始のアドレス。
            limit (int): 終わりの次のアドレス。
            found (tuple[int, int, int, list]): 書式の範囲（開始、終わりの次、型の並びの起点、型）。
                例: `(8192, 8208, 8192, [("w", 2), ("l", 4)])`
            known (dict[int, str]): アドレスと名前（ラベルと equ）。

        Returns:
            list[tuple[int, str, bytes]]: 行のアドレス、行の字、行のバイト列。
        """
        _, finish, low, fields = found
        rows = []
        for at, letter, value, size in self._fields(
            data, base, address, min(limit, finish), low, fields
        ):
            chunk = data[at - base : at - base + size]
            if letter is None:
                rows += self._words(chunk, at)
                continue
            if size * _BYTE_BITS == _ADDRESS_BITS and value in known:
                written = known[value]
            else:
                written = f"0x{value:0{2 * size}X}"
            rows.append((at, f"{_INDENT}dc.{letter} {written}", chunk))
        return rows

    @staticmethod
    def _characters(chunk, characters):
        """バイト列を文字にしたコメント。

        Args:
            chunk (bytes): バイト列。
            characters (tuple[str, ...]): バイトの値ごとの字。

        Returns:
            str: `[` と `]` で囲んだ字。
        """
        return "[" + "".join(characters[b] for b in chunk) + "]"


def _hex_words(piece):
    """ワードを、1 ワードずつ空白で区切った 16 進の字にする（ダンプのコメント）。

    Args:
        piece (bytes): ワード。

    Returns:
        str: 字。
    """
    return " ".join(
        piece[i : i + _WORD_BYTES].hex().upper()
        for i in range(0, len(piece), _WORD_BYTES)
    )


def _join(body, notes):
    """行の字とコメントをつなぐ。

    Args:
        body (str): 行の字。
        notes (list[str]): コメントの並び。

    Returns:
        str: 行。
    """
    if not notes:
        return body
    return body.ljust(_COLUMN) + " ; " + " ; ".join(notes)
