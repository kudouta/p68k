#!/usr/bin/env python3

"""表の解釈器（表の書式は docs/table-format.md）。

命令の表（tools/generate_tables.py が src/p68k/_tables.py に書き出したもの）を、コアが並べる
ブロックと規則のバージョンで読み、命令を構造で返す。68k の事実（命令の名前、ビットパターン、レジスターの
名前など）は持たない。それはすべて表にある。

    core = Core("68000")
    instruction = core.decode(memory, address)   # 読めなければ None

`memory` は、`memory.word(address)` で 16 ビットのワードを返すもの（読めなければ None）。
"""

import string
from dataclasses import dataclass, field
from typing import Any

from p68k._tables import TABLES

WORD_BITS = 16
_WORD_BYTES = 2

# アドレスは、コアによらず 32 ビットの整数で扱う（24 ビットの形などは、呼び出し側が決める）。
_ADDRESS_MASK = (1 << 32) - 1

# ea の欄は、3 ビットの Mode と 3 ビットの Register（docs/table-format.md）。
_MODE_BITS = 3

# 飛び先の分からない流れの行でも、アドレスを計算するだけのオペランドのアドレスが決まれば（形の
# displacement で計算できれば）、そのアドレスを targets に入れ、飛び先の分かる流れに直す。
_INDIRECT_FLOWS = {"jump_indirect": "jump", "call_indirect": "call"}

# モードの形の欄の size_from に書く字と、displacement の base に書く字（docs/table-format.md）。
OPERAND = "operand"
EXTENSION = "extension"


class BytesMemory:
    """バイト列を、決まったアドレスから置いたメモリー。ワードは上位のバイトが先。

    Attributes:
        data (bytes): 置いたバイト列。
        base (int): `data` の先頭のアドレス。
    """

    def __init__(self, data, base=0):
        """バイト列をアドレス `base` から置く。

        Args:
            data (bytes): 置くバイト列。
            base (int): 先頭のアドレス。
        """
        self.data = bytes(data)
        self.base = base

    def word(self, address):
        """アドレスのワードを読む。

        Args:
            address (int): ワードのアドレス。

        Returns:
            int | None: 16 ビットのワード。奇数のアドレスや、範囲の外なら None。
        """
        offset = address - self.base
        if address % _WORD_BYTES or offset < 0 or offset + _WORD_BYTES > len(self.data):
            return None
        return int.from_bytes(self.data[offset : offset + _WORD_BYTES], "big")


class TableConflict(Exception):
    """1 つのビット列に、2 つ以上の行（またはモードの形）が当たった。表のエラー（重なり）。"""


# ---- 欄の値 --------------------------------------------------------------------------


@dataclass(frozen=True)
class Register:
    """レジスターの欄の値。

    Attributes:
        file (str): レジスターの種類（表の `file`、または `file_from` で引いた字）。
        number (int): レジスターの番号。
        access (str | None): オペランドの使い方（`r`、`w`、`rw`）。
        indirect (bool): レジスターが指すメモリーのオペランドなら True。
    """

    file: str
    number: int
    access: str | None = None
    indirect: bool = False


@dataclass(frozen=True)
class Code:
    """値の表を引いた字。

    Attributes:
        letter (str): 値の表の値。
    """

    letter: str


@dataclass(frozen=True)
class Number:
    """数の欄の値。

    Attributes:
        kind (str): 欄の種類（`unsigned`、`signed`、`immediate`）。
        value (int): 値。`signed` は符号を付けた値、`immediate` は符号の無い値。
        bits (int): 値の幅。
        address (bool): モードの形の `address: true` の欄（値そのものがオペランドのアドレス）なら True。
    """

    kind: str
    value: int
    bits: int
    address: bool = False


@dataclass(frozen=True)
class Displacement:
    """変位の欄の値。

    Attributes:
        value (int): 符号を付けた変位。
        bits (int): 変位の幅（規則で続くワードから読んだときは、その幅）。
        target (int | None): `base` があれば、計算したアドレス。
    """

    value: int
    bits: int
    target: int | None


@dataclass(frozen=True)
class RegisterList:
    """レジスターリストの欄の値。

    Attributes:
        registers (tuple[str, ...]): 選ばれたレジスター。`files` を右（下位のビット）から
            左へたどった順に並べる（`reverse_when` で逆に当てたときも同じ順）。
    """

    registers: tuple[str, ...]


@dataclass(frozen=True)
class Mode:
    """アドレッシングモードのオペランド（ea の欄と、as_mode の register の欄）。

    Attributes:
        mode (str): モードの名前。
        register (int | None): Register の欄が番号のモードなら、その番号。
        syntax (str): 選んだ形の `syntax`。
        values (dict[str, Any]): 形の欄の値（`syntax` の差し込み口）。
            例: `{"disp": 16, "reg": 2}`（欄の名前は表による）
        access (str | None): オペランドの使い方。
        size (str | None): オペランドのサイズ指定。
        address (int | None): 形の displacement で計算したアドレス。
    """

    mode: str
    register: int | None
    syntax: str
    values: dict[str, Any]
    access: str | None
    size: str | None
    address: int | None


@dataclass(frozen=True)
class Operand:
    """命令のオペランド。

    Attributes:
        template (str): `asm` のオペランドの部分を、括弧の外のコンマで区切った 1 つ。
        names (tuple[str, ...]): その中の差し込み口の名前。
    """

    template: str
    names: tuple[str, ...]


@dataclass(frozen=True)
class Instruction:
    """読み解いた命令。

    Attributes:
        address (int): 命令のアドレス。
        length (int): バイト数。
        mnemonic (str): サイズ指定を除いた名前。
        size (str | None): `asm` の名前の後ろの字。`asm` の名前に字が無く、規則で続くワードを読んだ
            変位（分岐の 16 ビットや 32 ビットの変位）があれば、規則の表の読み方の `size`。
            無ければ None。
        operands (tuple[Operand, ...]): オペランドの並び。
        flow (str): 流れの種類。
        targets (tuple[int, ...]): 分かっている飛び先。
            例: `(4112,)`
        block (str): 読んだ行のブロック。
        values (dict[str, Any]): 欄の名前と値。
            例: `{"reg": 3, "disp": 16}`
        asm (str): 行の出力の型。
        row (str): 表の行（ファイルと番号と名前）。
            例: `"xyz.yaml#12 xyz"`
    """

    address: int
    length: int
    mnemonic: str
    size: str | None
    operands: tuple[Operand, ...]
    flow: str
    targets: tuple[int, ...]
    block: str
    values: dict[str, Any] = field(repr=False)
    asm: str = field(repr=False)
    row: str = field(repr=False)


# ---- 道具 ----------------------------------------------------------------------------


def _mode_address(fields, values):
    """モードの形の欄の値から、オペランドのアドレスを決める。

    `address: true` の欄だけを見る。`displacement` なら計算したアドレス、数の欄なら
    その値をアドレスの幅で見たもの（負の値は 2 の補数）。無ければ None。`base` のある
    `displacement` でも、`address` が無ければ、計算したアドレスはオペランドのアドレスではない
    （ほかの欄を足すなど。docs/table-format.md「アドレッシングモードの表」）。

    Args:
        fields (dict): 形の欄の設定。
        values (dict): 形の欄の値。

    Returns:
        int | None: アドレス。
    """
    for name, value in values.items():
        if not fields.get(name, {}).get("address"):
            continue
        if isinstance(value, Displacement) and value.target is not None:
            return value.target
        if isinstance(value, Number):
            return value.value & _ADDRESS_MASK
    return None


def fix_fields(row, values):
    """コアが決めた欄の値（cores.yaml の fixed_fields）を、行のワードの固定のビットにする。

    Args:
        row (dict): 表の行。
        values (dict[str, int]): 欄の名前と、このコアで決めた値。
            例: `{"cpid": 1}`

    Returns:
        dict: 値を固定のビットにした行（欄が無ければ、もとの行）。
    """
    if not any(name in w["fields"] for w in row["words"] for name in values):
        return row
    words = []
    for w in row["words"]:
        mask, value = w["mask"], w["value"]
        for name, (shift, width) in w["fields"].items():
            if name in values:
                field = ((1 << width) - 1) << shift
                mask |= field
                value = value & ~field | values[name] << shift
        words.append({**w, "mask": mask, "value": value})
    return {**row, "words": words}


class _Mismatch(Exception):
    """その行（形）には当たらない。"""


class _PendingSize(_Mismatch):
    """続くワードの長さを、ワードの数を決めていないサイズ指定（sizes.yaml の pending）で決める。

    規則のバージョンが決まっていない行と同じく、そのワードは読まない。
    """


class _Reader:
    """命令のワードを、頭から順に読む。

    Attributes:
        memory: `word(address)` でワードを返すもの。
        position (int): 次に読むワードのアドレス。
    """

    def __init__(self, memory, position):
        """読み始めるアドレスを決める。

        Args:
            memory: `word(address)` でワードを返すもの。
            position (int): 最初に読むワードのアドレス。
        """
        self.memory = memory
        self.position = position

    def word(self):
        """ワードを 1 つ読んで進む。

        Returns:
            int: 16 ビットのワード。

        Raises:
            _Mismatch: 読めない（範囲の外）。
        """
        value = self.memory.word(self.position)
        if value is None:
            raise _Mismatch
        self.position += _WORD_BYTES
        return value

    def words(self, count):
        """ワードを `count` 個読み、上のワードから順につないだ数にする。

        Args:
            count (int): 読むワードの数。

        Returns:
            int: つないだ数。

        Raises:
            _Mismatch: 読めない（範囲の外）。
        """
        value = 0
        for _ in range(count):
            value = (value << WORD_BITS) | self.word()
        return value


def _signed(value, bits):
    """`bits` 幅の 2 の補数として読む。

    Args:
        value (int): 符号の無い値。
        bits (int): 幅。

    Returns:
        int: 符号を付けた値。
    """
    return value - (1 << bits) if bits and value >> (bits - 1) & 1 else value


def _low(value, bits):
    """下位の `bits` ビットを取り出す。

    Args:
        value (int): 値。
        bits (int): 幅。

    Returns:
        int: 下位のビット。
    """
    return value & ((1 << bits) - 1)


def split_operands(text):
    """`asm` のオペランドの部分を、括弧の外のコンマで区切る。

    Args:
        text (str): オペランドの部分（名前の後ろ）。

    Returns:
        list[str]: 区切った型。空なら空の並び。
    """
    parts, depth, current = [], 0, ""
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    if current:
        parts.append(current)
    return parts


def placeholders(template):
    """str.format の書式の差し込み口の名前を、出てくる順に返す。

    Args:
        template (str): 書式。

    Returns:
        list[str]: 差し込み口の名前。
    """
    return [name for _, name, _, _ in string.Formatter().parse(template) if name]


def plain(value):
    """名前とサイズ指定に差し込む字にする（値の表の字や数）。

    Args:
        value: 欄の値。

    Returns:
        str: 差し込む字。
    """
    if isinstance(value, Code):
        return value.letter
    if isinstance(value, (Number, Displacement)):
        return str(value.value)
    if isinstance(value, Register):
        return f"{value.file}{value.number}"
    return str(value)


@dataclass
class _Unit:
    """行かモードの形を読むときの、そのときの状態。

    Attributes:
        fields (dict): 欄の設定。
        values (dict): 読んだ欄の値。
        reader (_Reader): ワードを読む位置。
        address (int): 命令のアドレス。
        size (str | None): 行の `size` キー。
        operand (str | None): モードの形: 命令の側のオペランドのサイズ。
        extension (int | None): モードの形: モードの最初の拡張ワードのアドレス。
        length (str | None): 規則で続くワードを読んだ変位の、サイズ指定。
    """

    fields: dict
    values: dict
    reader: _Reader
    address: int
    size: str | None
    operand: str | None = None
    extension: int | None = None
    length: str | None = None


# ---- 解釈器 ----------------------------------------------------------------------------


class Core:
    """1 つのコア（使うブロックと規則のバージョン）で読む解釈器。

    Attributes:
        tables (dict): 読み解きやすい形に直した表。
        name (str): コアの名前。
        blocks (frozenset[str]): 使うブロック。
        address_bits (int): アドレスの幅（ビット）。
        rules (dict[str, dict[int, dict]]): 規則の名前と、選んだバージョン（欄の値と読み方。読み方は
            `extension` と `size`）。
            例: `{"xyz_rule": {0: {"extension": 16, "size": "w"}, 255: {"extension": 32, "size": "l"}}}`
        rows (list[dict]): 読む行。
        pending (list[dict]): バージョンが決まっていない規則（cores.yaml の pending_rules）を使う行（読まない）。
        modes_by_bits (dict[tuple[int, int | None], str]): Mode と Register（番号なら None）から
            モードの名前を引く表。
            例: `{(0, None): "mode_a", (7, 2): "mode_b"}`
    """

    def __init__(self, name, tables=None):
        """コアの使うブロックと規則のバージョンで、読む行を選ぶ。

        Args:
            name (str): コアの名前（cores.yaml）。
            tables (dict | None): 表。None なら生成した `_tables.py` の表。
        """
        self.tables = TABLES if tables is None else tables
        spec = self.tables["cores"][name]
        self.name = name
        self.blocks = frozenset(spec["blocks"])
        self.address_bits = spec["address_bits"]
        self.rules = {
            rule: self.tables["rules"][rule]["versions"][version]
            for rule, version in spec["rules"].items()
        }
        pending = set(spec["pending_rules"])
        fixed = spec.get("fixed_fields", {})
        self.rows = []
        self.pending = []
        for row in self.tables["rows"]:
            if row["block"] not in self.blocks:
                continue
            row = fix_fields(row, fixed.get(row["block"], {}))
            if any(s.get("rule") in pending for s in row["fields"].values()):
                self.pending.append(row)
            else:
                self.rows.append(row)
        self.modes_by_bits = {
            (mode["mode"], mode["register"]): mode_name
            for mode_name, mode in self.tables["modes"].items()
        }
        self._candidates = {}

    # ---- 入口 ----

    def candidates(self, first):
        """1 ワード目の固定のビットが合う行を返す。

        Args:
            first (int): 命令の 1 ワード目。

        Returns:
            list[dict]: 候補の行。
        """
        if first not in self._candidates:
            self._candidates[first] = [
                r
                for r in self.rows
                if first & r["words"][0]["mask"] == r["words"][0]["value"]
            ]
        return self._candidates[first]

    def matches(self, memory, address):
        """当たる行すべてで読んだ命令を返す（重なりの検査に使う）。

        特別な場合の行（表の `special_case_of`）が当たったときは、それが名指しした行の命令は返さない。

        Args:
            memory: `word(address)` でワードを返すもの。
            address (int): 命令のアドレス。

        Returns:
            list[Instruction]: 当たった行ごとの命令。
        """
        first = memory.word(address)
        if first is None:
            return []
        found = []
        for row in self.candidates(first):
            try:
                found.append((row, self._decode_row(row, memory, address)))
            except _Mismatch:
                continue
        # 特別な場合の行（special_case_of）が当たったら、名指しされた行は外す
        special = {r["special_case_of"] for r, _ in found if r.get("special_case_of")}
        return [i for r, i in found if r["name"] not in special]

    def decode(self, memory, address):
        """命令を 1 つ読み解く。

        Args:
            memory: `word(address)` でワードを返すもの。
            address (int): 命令のアドレス。

        Returns:
            Instruction | None: 命令。未定義のビット列や、命令が範囲の外にはみ出すとき、表が保留にして
            いるワード（規則のバージョンが決まっていないワードや、続くワードの長さを決めるサイズ指定で、ワードの数が決まっていないもの）は None。

        Raises:
            TableConflict: 2 つ以上の行が当たった（表の重なり）。
        """
        found = self.matches(memory, address)
        if len(found) > 1:
            rows = ", ".join(i.row for i in found)
            raise TableConflict(
                f"more than one table row matches the word at {address:#x}: {rows}"
            )
        return found[0] if found else None

    # ---- 行 ----

    def _decode_row(self, row, memory, address):
        """1 つの行で命令を読む。

        Args:
            row (dict): 表の行。
            memory: `word(address)` でワードを返すもの。
            address (int): 命令のアドレス。

        Returns:
            Instruction: 命令。

        Raises:
            _Mismatch: この行には当たらない。
        """
        reader = _Reader(memory, address)
        raw = self._words(row["words"], reader)
        if row["compare"] is not None:
            equal, a, b = row["compare"]
            if (raw[a][0] == raw[b][0]) != equal:
                raise _Mismatch
        unit = _Unit(row["fields"], {}, reader, address, row["size"])
        self._codes(unit, raw)
        # モードを決める。when が ea の欄のモードを指すこともあるので、先にすべて決める。
        # 条件のため、モードの名前をいったん Code で入れておき、あとで Mode に置き換える。
        modes = {}
        for name, spec in unit.fields.items():
            if spec["kind"] == "ea":
                modes[name] = self._mode_of(raw[name][0], spec)
                unit.values[name] = Code(modes[name][0])
            elif spec["kind"] == "register" and "as_mode" in spec:
                modes[name] = (spec["as_mode"], raw[name][0])
        sizes = {}
        for name, (mode, _) in modes.items():
            spec = unit.fields[name]
            entry = {}
            if spec["kind"] == "ea":
                entry = self._entry(name, spec, mode, unit.values)
            sizes[name] = self._operand_size(entry, spec, unit)
        self._in_words(unit, raw, skip=set(modes))
        for name in row["readers"]:
            if name in modes:
                unit.values[name] = self._read_mode(
                    name, modes[name], sizes[name], unit
                )
            else:
                unit.values[name] = self._continuation(name, unit)
        for name in modes:
            if name not in row["readers"]:
                unit.values[name] = self._read_mode(
                    name, modes[name], sizes[name], unit
                )
        return self._build(row, unit)

    def _words(self, patterns, reader):
        """固定のビットを確かめ、ワードの中の欄の値と幅を取る。

        Args:
            patterns (list[dict]): ワードごとのマスクと値と欄の位置。
            reader (_Reader): ワードを読む位置。

        Returns:
            dict[str, tuple[int, int]]: 欄の名前と（値、幅）。
                例: `{"reg": (3, 3), "disp": (16, 8)}`

        Raises:
            _Mismatch: 固定のビットが合わない、または読めない。
        """
        raw = {}
        for pattern in patterns:
            word = reader.word()
            if word & pattern["mask"] != pattern["value"]:
                raise _Mismatch
            for name, (shift, width) in pattern["fields"].items():
                raw[name] = (_low(word >> shift, width), width)
        return raw

    def _codes(self, unit, raw):
        """値の表の欄と reserved の欄を読む。

        Args:
            unit (_Unit): 読んでいる行か形。
            raw (dict[str, tuple[int, int]]): ワードの中の欄の（値、幅）。

        Raises:
            _Mismatch: 値の表に無い値か、reserved の決まった値と違う。
        """
        for name, (value, _) in raw.items():
            spec = unit.fields[name]
            if spec["kind"] == "encoding":
                letter = self.tables["encodings"][spec["encoding"]].get(value)
                if letter is None:
                    raise _Mismatch
                unit.values[name] = Code(letter)
            elif spec["kind"] == "reserved" and value != spec["value"]:
                raise _Mismatch

    def _mode_of(self, value, spec):
        """ea の欄の値から、モードの名前と Register の欄の値を決める。

        Args:
            value (int): ea の欄の 6 ビットの値。
            spec (dict): ea の欄の設定（`order`）。

        Returns:
            tuple[str, int]: モードの名前と、Register の欄の値。
                例: `("mode_a", 3)`

        Raises:
            _Mismatch: モードの表に無い組。
        """
        high, low = value >> _MODE_BITS, _low(value, _MODE_BITS)
        mode_bits, reg_bits = (high, low)
        if spec.get("order") == "register_mode":
            mode_bits, reg_bits = (low, high)
        mode = self.modes_by_bits.get((mode_bits, None)) or self.modes_by_bits.get(
            (mode_bits, reg_bits)
        )
        if mode is None:
            raise _Mismatch
        return mode, reg_bits

    def _entry(self, name, spec, mode, values):
        """ea の欄の modes の項目のうち、このモードで使えるものを選ぶ（when と block を見る）。

        Args:
            name (str): 欄の名前（エラーメッセージに使う）。
            spec (dict): ea の欄の設定。
            mode (str): モードの名前。
            values (dict): ここまでに読んだ欄の値（when の条件に使う）。

        Returns:
            dict: 選んだ項目。

        Raises:
            _Mismatch: 使える項目が無い。
            TableConflict: 2 つ以上の項目が当たる。
        """
        entries = [
            e
            for e in spec["modes"]
            if e["mode"] == mode
            and ("block" not in e or e["block"] in self.blocks)
            and ("when" not in e or self._holds(e["when"], values))
        ]
        if not entries:
            raise _Mismatch
        if len(entries) > 1:
            raise TableConflict(f"more than one modes entry matches: {name} {mode}")
        return entries[0]

    @staticmethod
    def _holds(condition, values):
        """条件（欄の名前と値の並び）に当たるかを見る。

        Args:
            condition (dict): 欄の名前と、当たる字の並び。
            values (dict): 欄の値。

        Returns:
            bool: すべての組に当たれば True。
        """
        return all(
            isinstance(values.get(name), Code) and values[name].letter in allowed
            for name, allowed in condition.items()
        )

    @staticmethod
    def _operand_size(entry, spec, unit):
        """オペランドのサイズ指定を決める（modes の項目、size_from、行の size の順）。

        Args:
            entry (dict): 選んだ modes の項目（as_mode の欄なら空）。
            spec (dict): 欄の設定。
            unit (_Unit): 読んでいる行。

        Returns:
            str | None: サイズ指定。決まらなければ None。
        """
        if "size" in entry:
            return entry["size"]
        if "size_from" in spec:
            return unit.values[spec["size_from"]].letter
        return unit.size

    def _in_words(self, unit, raw, skip):
        """ワードの中の欄（値の表と reserved とモードのほか）を読む。

        Args:
            unit (_Unit): 読んでいる行か形。
            raw (dict[str, tuple[int, int]]): ワードの中の欄の（値、幅）。
            skip (set[str]): 読まない欄（モードの欄）。

        Raises:
            _Mismatch: 規則で読む続くワードが読めない。
        """
        for name, (value, width) in raw.items():
            spec = unit.fields[name]
            kind = spec["kind"]
            if name in skip or kind in ("encoding", "reserved"):
                continue
            if kind == "register":
                if "file" in spec:
                    file = spec["file"]
                else:
                    file = unit.values[spec["file_from"]].letter
                access, indirect = spec.get("access"), spec.get("indirect", False)
                unit.values[name] = Register(file, value, access, indirect)
            elif kind == "unsigned":
                if value == 0 and "zero_means" in spec:
                    value = spec["zero_means"]
                unit.values[name] = Number(
                    kind, value, width, bool(spec.get("address"))
                )
            elif kind in ("signed", "immediate"):
                if kind == "signed":
                    value = _signed(value, width)
                unit.values[name] = Number(
                    kind, value, width, bool(spec.get("address"))
                )
            elif kind == "displacement":
                bits = width
                how = self.rules.get(spec.get("rule"), {}).get(value)
                if how is not None:
                    extension = how["extension"]
                    count = -(-extension // WORD_BITS)
                    value, bits = _low(unit.reader.words(count), extension), extension
                    unit.length = how["size"]
                unit.values[name] = self._displacement(spec, value, bits, unit)
            elif kind == "register_list":
                unit.values[name] = self._register_list(spec, value, width, unit)

    def _register_list(self, spec, value, width, unit):
        """マスクから、選ばれたレジスターを並べる。

        Args:
            spec (dict): register_list の欄の設定（`files`、`reverse_when`）。
            value (int): マスクの値。
            width (int): マスクの幅。
            unit (_Unit): 読んでいる行（reverse_when の条件に使う）。

        Returns:
            RegisterList: 選ばれたレジスター。
        """
        files = spec["files"]
        reverse = "reverse_when" in spec and self._holds(
            spec["reverse_when"], unit.values
        )
        order = list(reversed(files)) if reverse else files
        chosen = {order[i] for i in range(width) if value >> (width - 1 - i) & 1}
        return RegisterList(tuple(f for f in reversed(files) if f in chosen))

    def _displacement(self, spec, value, bits, unit):
        """変位を読み、`base` があれば飛び先のアドレスを計算する。

        Args:
            spec (dict): displacement の欄の設定。
            value (int): 符号の無い値。
            bits (int): 幅。
            unit (_Unit): 読んでいる行か形（命令のアドレスと、最初の拡張ワードのアドレス）。

        Returns:
            Displacement: 変位。
        """
        disp = _signed(value, bits)
        base = spec.get("base")
        if base is None:
            target = None
        elif base == EXTENSION:
            target = (unit.extension + disp) & _ADDRESS_MASK
        else:
            target = (unit.address + base + disp) & _ADDRESS_MASK
        return Displacement(disp, bits, target)

    def _continuation(self, name, unit):
        """続くワードの欄を読む。

        Args:
            name (str): 欄の名前。
            unit (_Unit): 読んでいる行か形。

        Returns:
            Number | Displacement | None: 欄の値。サイズの表でワードの数が 0 なら None（欄が無い）。

        Raises:
            _Mismatch: 続くワードが読めない。長さを決めるサイズ指定のワードの数を決めていない（読まない）。
            TableConflict: 長さを決めるサイズが無い。
        """
        spec = unit.fields[name]
        if "bits" in spec:
            bits, count = spec["bits"], spec["words"]
        else:
            source = spec.get("size_from")
            if source == OPERAND:
                letter = unit.operand
            elif source is not None:
                letter = unit.values[source].letter
            else:
                letter = unit.size
            if letter is None:
                raise TableConflict(
                    f"no size to decide the length of the extension words: {name}"
                )
            if letter in self.tables["pending_sizes"]:
                raise _PendingSize
            bits, count = self.tables["sizes"][letter]
        if count == 0:
            return None
        value = _low(unit.reader.words(count), bits)
        kind = spec["kind"]
        if kind == "displacement":
            return self._displacement(spec, value, bits, unit)
        if kind == "unsigned" and value == 0 and "zero_means" in spec:
            value = spec["zero_means"]
        if kind == "signed":
            value = _signed(value, bits)
        return Number(kind, value, bits, bool(spec.get("address")))

    # ---- モードの形 ----

    def _read_mode(self, name, mode, size, unit):
        """モードの形を選び、形の続くワードを読む。当たる形はちょうど 1 つでなければならない。

        Args:
            name (str): 欄の名前。
            mode (tuple[str, int]): モードの名前と、Register の欄の値。
                例: `("mode_a", 3)`
            size (str | None): オペランドのサイズ指定。
            unit (_Unit): 読んでいる行。

        Returns:
            Mode: モードのオペランド。

        Raises:
            _Mismatch: 当たる形が無い。
            TableConflict: 2 つ以上の形が当たる。
        """
        mode_name, register = mode
        table = self.tables["modes"][mode_name]
        start = unit.reader.position
        found = []
        for form in table["forms"]:
            if form["block"] not in self.blocks:
                continue
            reader = _Reader(unit.reader.memory, start)
            inner = _Unit(form["fields"], {}, reader, unit.address, None, size, start)
            try:
                raw = self._words(form["words"], reader)
                self._codes(inner, raw)
                self._in_words(inner, raw, skip=set())
                for field_name in form["readers"]:
                    inner.values[field_name] = self._continuation(field_name, inner)
            except _Mismatch:
                continue
            found.append((form, inner.values, reader.position))
        if not found:
            raise _Mismatch
        if len(found) > 1:
            raise TableConflict(
                f"more than one form of mode {mode_name} matches: {name}"
            )
        form, values, end = found[0]
        unit.reader.position = end
        number = register if table["register"] is None else None
        address = _mode_address(form["fields"], values)
        access = unit.fields[name].get("access")
        return Mode(mode_name, number, form["syntax"], values, access, size, address)

    # ---- 命令 ----

    def _build(self, row, unit):
        """読んだ欄の値から、命令の構造を作る。

        Args:
            row (dict): 表の行。
            unit (_Unit): 読み終えた行。

        Returns:
            Instruction: 命令。
        """
        values = unit.values
        texts = {k: plain(v) for k, v in values.items()}
        head, _, rest = row["asm"].partition(" ")
        mnemonic = row["name"].format_map(texts)
        suffix = head[len(row["name"]) :]
        size = suffix[1:].format_map(texts) if suffix else unit.length
        operands = tuple(
            Operand(t, tuple(placeholders(t))) for t in split_operands(rest)
        )
        targets = [
            v.target
            for v in values.values()
            if isinstance(v, Displacement) and v.target is not None
        ]
        flow = row["flow"]
        if flow in _INDIRECT_FLOWS:
            known = [
                v.address
                for v in values.values()
                if isinstance(v, Mode) and v.access == "addr" and v.address is not None
            ]
            if known:
                flow, targets = _INDIRECT_FLOWS[flow], targets + known
        return Instruction(
            address=unit.address,
            length=unit.reader.position - unit.address,
            mnemonic=mnemonic,
            size=size,
            operands=operands,
            flow=flow,
            targets=tuple(targets),
            block=row["block"],
            values=values,
            asm=row["asm"],
            row=row["id"],
        )
