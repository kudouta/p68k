#!/usr/bin/env python3

"""Python から使う、公開する関数（フロントエンド。config の形は docs/config.md）。

    import p68k

    result = p68k.walk(data, base, entries)              # たどる
    text = p68k.disassemble(data, base, data_ranges)     # 組み直せるソース
    start, image = p68k.assemble(text)                   # ソースを組み立てる

流れ: walk で入口からたどってデータの範囲を出し、その範囲を disassemble に渡す。
disassemble は、データの範囲のほかを頭から順に命令として読み、読めないワードはデータとして出す。

* `cpu` はコアの名前（src/p68k/cores.yaml）。ROM 全体で 1 つ
* `next_words` は、コアでは読めないワードを、1 ワードの「次へ続く」ワードとして読む範囲
  （`{種類: (いちばん小さいワード, いちばん大きいワード)}`）。A-line のワードのように、コアでは未定義でも
  ROM の中で命令の代わりに使われるワードのため。どの範囲を渡すかは呼び出し側が決める（68k の事実を
  持たない）。範囲の代わりに `{"range": 範囲, "mask": マスク, "names": {値: 名前}}` と書けば、
  ワードにマスクをかけた値で名前を引く（A-trap の名前など。表も印のビットの意味も呼び出し側が渡す）。
  名前の代わりに `{"name": 名前, "flow": "noreturn", "words": ワードの数}` と書けば、戻らないワード
  （walk はそこで止まる）と、後ろに続く語の数（そのワードも一緒に読む）を決められる。
  出力では `dc.w` にし、`種類->名前()`（名前が無ければ `種類->値()`）をコメントに付ける
* アドレスの範囲は、どれも両端を含む（`[開始, 終了]`）

walk の入口の足し方と飛び先の直し方（どれも 68k の事実を持たず、呼び出し側が決める）:

* `address_bits` は、飛び先を見るときのアドレスの幅。32 より小さければ、下位のビットが
  バイト列に当たる飛び先も、バイト列の中とみなす（24 ビットの形のアドレスなど）
* `call_seeds` は、頭から順に読んだときに、その数以上の所から呼ばれている所を入口に足す
  （0 なら足さない）
* `follow` は、`(命令の名前, レジスター)` の並び。その名前の命令が、そのレジスターを
  オペランドに持てば、命令のオペランドのアドレスもたどる（戻り先をレジスターに入れて飛ぶ書き方など）

例外ベクター（表の vectors.yaml。PRM の事実なので表に書き、コードには持たない）:

* `vectors` は、バイト列に並んでいる例外ベクターの数（バイト列の先頭から）か、
  `{"base": 表の先頭のアドレス, "count": 数}`。walk は、中身が実行を始めるアドレスのベクターの
  中身を入口に足し、disassemble は、ベクターの所をデータとして出して、割り当てをコメントに付ける
"""

from dataclasses import dataclass

from p68k._assembly import assemble_lines
from p68k._decoder import TABLES, BytesMemory, Core, Instruction, Mode, Register, plain

# SourceError は、使う人が捕まえるエラーなので、ここから出す（p68k.SourceError）
from p68k._errors import SourceError as SourceError
from p68k._lines import BOM, split_text
from p68k._lines import read as read_lines
from p68k._listing import DEFAULT_CHARACTERS, Listing, normalize_comments
from p68k._walk import walk as walk_flow

# 逆アセンブラの既定のコア（読めないワードは dc.w で出すだけで、読み違えないため）
DEFAULT_CPU = "68030"
# アセンブラの既定のコア。68000 のワードはどのコアでも同じ意味なので、ほかのコアの命令はエラーになり、
# 黙って通らない。既定は、一度決めたら変えない
ASSEMBLER_CPU = "68000"
ADDRESS_BITS = 32
_WORD_BYTES = 2
_WORD_VALUES = 1 << 16
_BYTE_VALUES = 1 << 8
# アセンブラの出力の大きさの上限（仕様 3.7）。逆アセンブラも、これを超える入力を断る
_OUTPUT_LIMIT = 1 << 24
# 代わりの読み方の流れ（次のワードへ続く）
_NEXT = "next"
# 名前の表に書く、戻らないワードの印。walk には、止まる流れ（_STOP）として渡す
NO_RETURN = "noreturn"
_STOP = "return"
# 呼び出しの流れ（call_seeds が数える）
_CALL = "call"


@dataclass(frozen=True)
class NextWord:
    """コアでは読めないワードの、代わりの読み方（ふつうは 1 ワードで、次のワードへ続く）。

    walk と出力が使う属性（`address`、`length`、`flow`、`targets`、`mnemonic`）を持つ。
    名前の表で、後ろに続く語の数（長さ）と、戻らないワード（walk の止まる流れ）を決められる。

    Attributes:
        address (int): ワードのアドレス。
        kind (str): 範囲の種類（`next_words` のキー）。
        key (int): ワードにマスクをかけた値（名前を引く値）。
        name (str | None): 名前の表で引いた名前。無ければ None。
        length (int): バイト数（後ろに続く語を含む）。
        flow (str): walk の流れ（次へ続くか、止まる）。
        targets (tuple[int, ...]): 飛び先（無い）。
    """

    address: int
    kind: str
    key: int
    name: str | None = None
    length: int = _WORD_BYTES
    flow: str = _NEXT
    targets: tuple = ()

    @property
    def mnemonic(self):
        """出力のコメントに付ける字（`種類->名前()`、名前が無ければ `種類->値()`）。

        Returns:
            str: 字。
        """
        return f"{self.kind}->{self.name or f'0x{self.key:04X}'}()"


@dataclass(frozen=True)
class WordRange:
    """代わりの読み方をするワードの範囲（`check_next_words` が作る）。

    Attributes:
        kind (str): 種類。
        low (int): いちばん小さいワード。
        high (int): いちばん大きいワード。
        mask (int): 名前を引く前に、ワードとの論理積を取る値。
        names (dict[int, tuple[str, str, int]]): マスクをかけた値と、名前、walk の流れ、後ろに続く
            ワードの数。
            例: `{16: ("xyz_open", "next", 0), 17: ("xyz_exit", "return", 1)}`
    """

    kind: str
    low: int
    high: int
    mask: int
    names: dict

    def read(self, address, word):
        """範囲の中のワードなら、代わりの読み方にする。

        Args:
            address (int): ワードのアドレス。
            word (int): ワード。

        Returns:
            NextWord | None: 範囲の外なら None。
        """
        if not self.low <= word <= self.high:
            return None
        key = word & self.mask
        name, flow, words = self.names.get(key, (None, _NEXT, 0))
        length = _WORD_BYTES * (1 + words)
        return NextWord(address, self.kind, key, name, length, flow)


def cpu_names(tables=None):
    """コアの名前の並び。

    Args:
        tables (dict | None): 表。None なら生成した表。

    Returns:
        list[str]: 名前。
    """
    return sorted((tables or TABLES)["cores"])


def make_core(cpu, tables=None):
    """コアを作る。

    Args:
        cpu (str): コアの名前。
        tables (dict | None): 表。None なら生成した表（検査で架空の表を使うため）。

    Returns:
        Core: コア。

    Raises:
        ValueError: コアの名前が無い。
    """
    if cpu not in (tables or TABLES)["cores"]:
        raise ValueError(f"unknown cpu {cpu!r} ({', '.join(cpu_names(tables))})")
    return Core(cpu, tables)


def _word(value):
    """1 ワードに入る、符号の無い数か。

    Args:
        value (object): 値。

    Returns:
        bool: 入れば True。
    """
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and (0 <= value < _WORD_VALUES)
    )


def _text(value):
    """コメントに使える字（空でなく、改行と BOM を含まない）か。

    Args:
        value (object): 値。

    Returns:
        bool: 使えれば True。
    """
    return isinstance(value, str) and bool(value) and not set(value) & {"\n", "\r", BOM}


def check_next_words(next_words):
    """代わりの読み方の範囲を確かめる。

    Args:
        next_words (dict[str, Sequence[int] | dict] | None): 種類と、ワードの範囲（両端を含む）。
            範囲の代わりに `{"range": 範囲, "mask": マスク, "names": {値: 名前}}` とも書ける
            （`mask` と `names` は書かなくてもよい）。
            例: `{"xyz": (40960, 45055)}`、`{"xyz": {"range": (40960, 45055), "mask": 4095, "names": {16: "xyz_open"}}}`

    Returns:
        list[WordRange]: 範囲。

    Raises:
        ValueError: 書き方が違う。
    """
    found = []
    for kind, spec in (next_words or {}).items():
        if not _text(kind):
            raise ValueError(f"invalid next_words kind: {kind!r}")
        if isinstance(spec, dict):
            if "range" not in spec or set(spec) - {"range", "mask", "names"}:
                raise ValueError(
                    f"next_words {kind!r} must be a dict with range (and mask, names)"
                )
            span = spec["range"]
            mask = spec.get("mask", _WORD_VALUES - 1)
            names = spec.get("names", {})
        else:
            span, mask, names = spec, _WORD_VALUES - 1, {}
        try:
            low, high = span
        except (TypeError, ValueError):
            raise ValueError(
                f"next_words {kind!r} range must be (low word, high word)"
            ) from None
        if not (_word(low) and _word(high) and low <= high):
            raise ValueError(f"invalid next_words {kind!r} range: {span!r}")
        if not _word(mask):
            raise ValueError(f"invalid next_words {kind!r} mask: {mask!r}")
        if not isinstance(names, dict) or not all(_word(k) for k in names):
            raise ValueError(f"next_words {kind!r} names must be {{value: name}}")
        table = {k: _name_entry(kind, k, v) for k, v in names.items()}
        found.append(WordRange(kind, low, high, mask, table))
    return found


def _name_entry(kind, key, value):
    """名前の表の 1 つを読む。

    Args:
        kind (str): 範囲の種類（エラーメッセージに使う）。
        key (int): マスクをかけた値。
        value (str | dict): 名前か、`name`、`flow`、`words` の dict。
            例: `"xyz_open"`、`{"name": "xyz_exit", "flow": "noreturn", "words": 1}`

    Returns:
        tuple[str, str, int]: 名前、walk の流れ、後ろに続く語の数。
            例: `("xyz_exit", "return", 1)`（`noreturn` は walk の止まる流れにする）

    Raises:
        ValueError: 書き方が違う。
    """
    where = f"next_words {kind!r} {key:#x}"
    if isinstance(value, str):
        value = {"name": value}
    if (
        not isinstance(value, dict)
        or "name" not in value
        or set(value)
        - {
            "name",
            "flow",
            "words",
        }
    ):
        raise ValueError(
            f"{where} must be a name, or a dict with name (and flow, words)"
        )
    if not _text(value["name"]):
        raise ValueError(f"{where}: invalid name: {value['name']!r}")
    flow = value.get("flow", _NEXT)
    if flow not in (_NEXT, NO_RETURN):
        raise ValueError(f"{where}: flow must be {_NEXT} or {NO_RETURN}: {flow!r}")
    words = value.get("words", 0)
    if not isinstance(words, int) or isinstance(words, bool) or words < 0:
        raise ValueError(f"{where}: words must be a number of 0 or more: {words!r}")
    return value["name"], _STOP if flow == NO_RETURN else _NEXT, words


def check_ranges(ranges, what):
    """アドレスの範囲の並びを確かめる。

    Args:
        ranges (Iterable[Sequence[int]] | None): 範囲（両端を含む）。
        what (str): エラーメッセージに使う名前。

    Returns:
        list[tuple[int, int]]: 範囲。

    Raises:
        ValueError: 書き方が違う。
    """
    found = []
    for span in ranges or []:
        try:
            low, high = span
        except (TypeError, ValueError):
            raise ValueError(f"{what} range must be [start, end]: {span!r}") from None
        if not (isinstance(low, int) and isinstance(high, int) and 0 <= low <= high):
            raise ValueError(f"invalid {what} range: {span!r}")
        found.append((low, high))
    return found


def _vector_comments(found, comments):
    """例外ベクターの割り当てを、行のコメントに足す（呼び出し側のコメントの前に置く）。

    Args:
        found (list[Vector]): ベクター。
        comments (dict | None): 呼び出し側のコメント。

    Returns:
        dict[int, dict[str, str]]: コメント（`normalize_comments` の形）。

    Raises:
        ValueError: 呼び出し側のコメントの書き方が違う。
    """
    merged = normalize_comments(comments)
    for vector in found:
        note = f"vector {vector.number}: {vector.assignment}"
        value = merged.get(vector.address, {})
        if "line" in value:
            note += f" ; {value['line']}"
        merged[vector.address] = {**value, "line": note}
    return merged


def _without(ranges, span):
    """範囲の並びから、1 つの範囲の中を除く。

    Args:
        ranges (Iterable[tuple[int, int]]): 範囲（両端を含む）。
        span (tuple[int, int]): 除く範囲（両端を含む）。

    Returns:
        list[tuple[int, int]]: 残った範囲。
            例: `[(0, 9)]` から `(3, 5)` を除くと `[(0, 2), (6, 9)]`
    """
    first, last = span
    pieces = []
    for low, high in ranges:
        pieces += [(low, min(high, first - 1)), (max(low, last + 1), high)]
    return [(low, high) for low, high in pieces if low <= high]


def split_data(data_ranges):
    """`data` の要素を、範囲と、書式の付いた範囲に分ける。

    Args:
        data_ranges (Iterable[Sequence[int] | dict]): 範囲か、`{"range": 範囲, "fmt": 書式}`。
            例: `[(4096, 4351), {"range": (8192, 8207), "fmt": "w w l"}]`

    Returns:
        tuple[list[tuple[int, int]], list[tuple[int, int, str]]]: 範囲と、書式の付いた範囲
        （開始、終了、書式）。書式の付いた範囲も、範囲に入る。
            例: `([(4096, 4351), (8192, 8207)], [(8192, 8207, "w w l")])`

    Raises:
        ValueError: 書き方が違う。
    """
    spans, formats = [], []
    for item in data_ranges or []:
        if isinstance(item, dict):
            if "range" not in item or set(item) - {"range", "fmt"}:
                raise ValueError(
                    f"data items must be a dict with range (and fmt): {item!r}"
                )
            (low, high), *_ = check_ranges([item["range"]], "data")
            spans.append((low, high))
            if "fmt" in item:
                formats.append((low, high, item["fmt"]))
        else:
            spans.append(item)
    return check_ranges(spans, "data"), formats


def follow_rules(rules):
    """`follow` の並びから、walk の `follow`（命令から、足す入口を返す）を作る。

    Args:
        rules (Iterable[Sequence[str]]): `(命令の名前, レジスター)` の並び。

    Returns:
        Callable[[object], tuple[int, ...]]: 命令から、足す入口を返すもの。

    Raises:
        ValueError: 書き方が違う。
    """
    found = set()
    for rule in rules or []:
        try:
            name, register = rule
        except (TypeError, ValueError):
            raise ValueError(
                f"follow must be (instruction name, register): {rule!r}"
            ) from None
        if not (isinstance(name, str) and isinstance(register, str)):
            raise ValueError(f"follow must be (instruction name, register): {rule!r}")
        found |= {(name.lower(), register.lower())}

    def follow(instruction):
        """命令が当たれば、オペランドのアドレスを返す。"""
        if not isinstance(instruction, Instruction):
            return ()
        values = instruction.values.values()
        registers = {plain(v).lower() for v in values if isinstance(v, Register)}
        if not any(
            instruction.mnemonic == name and register in registers
            for name, register in found
        ):
            return ()
        return tuple(
            v.address for v in values if isinstance(v, Mode) and v.address is not None
        )

    return follow


@dataclass(frozen=True)
class Vector:
    """バイト列の中の、1 つの例外ベクター。

    Attributes:
        number (int): ベクターの番号。
        address (int): ベクターのアドレス。
        value (int): ベクターの中身。
        holds (str): 中身の種類（`code`、`stack`、`reserved`）。
        assignment (str): 割り当て（PRM の表の字）。
    """

    number: int
    address: int
    value: int
    holds: str
    assignment: str


# 例外ベクターの中身のうち、実行を始めるアドレスの種類（docs/table-format.md「例外ベクターの表」）
_CODE = "code"


class Image:
    """決まったアドレスに置いたバイト列を、1 つのコアで読む。

    Attributes:
        data (bytes): バイト列。
        base (int): 先頭のアドレス。
        end (int): 終わりの次のアドレス。
        core (Core): コア。
        memory (BytesMemory): `base` から置いたバイト列。
    """

    def __init__(
        self,
        data,
        base=0,
        cpu=DEFAULT_CPU,
        next_words=None,
        tables=None,
        address_bits=ADDRESS_BITS,
    ):
        """バイト列とコアを決める。

        Args:
            data (bytes): バイト列。
            base (int): 先頭のアドレス。
            cpu (str): コアの名前。
            next_words (dict[str, Sequence[int]] | None): 代わりの読み方の範囲。
            tables (dict | None): 表。None なら生成した表。
            address_bits (int): 飛び先を見るときのアドレスの幅。

        Raises:
            ValueError: コアの名前か、代わりの読み方の範囲か、アドレスの幅が使えない。または、置く所か
                大きさが使えない（`_check_placement`）。
        """
        if not isinstance(base, int) or base < 0:
            raise ValueError(f"invalid base address: {base!r}")
        if not isinstance(address_bits, int) or not 0 < address_bits <= ADDRESS_BITS:
            raise ValueError(f"invalid address_bits: {address_bits!r}")
        self._mask = (1 << address_bits) - 1
        self._cache = {}
        self.data, self.base = bytes(data), base
        self.end = base + len(self.data)
        self.core = make_core(cpu, tables)
        self.memory = BytesMemory(self.data, base)
        self._next_words = check_next_words(next_words)
        _check_placement(self)

    def inside(self, address):
        """バイト列の中のアドレスか。

        Args:
            address (int): アドレス。

        Returns:
            bool: 中なら True。
        """
        return self.base <= address < self.end

    def output_range(self, span):
        """逆アセンブルの出す範囲を確かめる。

        Args:
            span (Sequence[int] | None): 範囲（両端を含む）。None なら全体。

        Returns:
            tuple[int, int]: 範囲（両端を含む）。

        Raises:
            ValueError: 書き方が違うか、バイト列からはみ出す。
        """
        if span is None:
            return self.base, self.end - 1
        ((first, last),) = check_ranges([span], "output")
        if not (self.inside(first) and self.inside(last)):
            raise ValueError(
                f"output range {first:#x} to {last:#x} is outside the input bytes"
                f" ({self.base:#x} to {self.end - 1:#x})"
            )
        return first, last

    def decode(self, address):
        """アドレスの命令か、代わりの読み方を返す。

        Args:
            address (int): アドレス。

        Returns:
            Instruction | NextWord | None: 読めなければ None。
        """
        if address not in self._cache:
            self._cache[address] = self._decode(address)
        return self._cache[address]

    def _decode(self, address):
        """アドレスの命令か、代わりの読み方を読む。

        Args:
            address (int): アドレス。

        Returns:
            Instruction | NextWord | None: 読めなければ None。
        """
        word = self.memory.word(address)
        if word is None:
            return None
        for span in self._next_words:
            found = span.read(address, word)
            if found is not None:
                # 後ろに続く語がバイト列からはみ出すなら、読めないワードにする
                return found if address + found.length <= self.end else None
        return self.core.decode(self.memory, address)

    def place(self, address):
        """飛び先を、バイト列の中のアドレスにする（walk の `place`）。

        `address_bits` が 32 より小さければ、下位のビットがバイト列に当たる飛び先も、バイト列の
        中のアドレスにする。

        Args:
            address (int): 飛び先。

        Returns:
            int | None: バイト列の中のアドレス。外なら None。
        """
        if self.inside(address):
            return address
        low, start = address & self._mask, self.base & self._mask
        if start <= low < start + len(self.data):
            return self.base + (low - start)
        return None

    def vectors(self, spec):
        """バイト列の中の例外ベクターを読む。

        Args:
            spec (int | dict | None): ベクターの数（バイト列の先頭から）か、`{"base": アドレス,
                "count": 数}`。0 か None なら読まない。

        Returns:
            list[Vector]: ベクター（番号の順）。

        Raises:
            ValueError: 書き方が違う、表に例外ベクターの表が無い、ベクターが表に無いか
                バイト列からはみ出す。
        """
        if not spec:
            return []
        if isinstance(spec, dict):
            if set(spec) != {"base", "count"}:
                raise ValueError(
                    f"vectors must be a number, or a dict with base and count: {spec!r}"
                )
            base, count = spec["base"], spec["count"]
        else:
            base, count = self.base, spec
        if not all(
            isinstance(v, int) and not isinstance(v, bool) for v in (base, count)
        ):
            raise ValueError(f"vectors base and count must be numbers: {spec!r}")
        if base < 0 or count < 0:
            raise ValueError(f"vectors base and count must not be negative: {spec!r}")
        table = self.core.tables.get("vectors")
        if table is None:
            raise ValueError("the tables have no exception vector table (vectors.yaml)")
        found = []
        for number in range(count):
            entry = table["entries"].get(number)
            if entry is None:
                raise ValueError(
                    f"exception vector {number} is missing from the vector table"
                )
            address = base + entry["offset"]
            if not (self.inside(address) and address + table["bytes"] <= self.end):
                raise ValueError(
                    f"exception vector {number} at {address:#x} is outside the input bytes"
                )
            piece = self.data[
                address - self.base : address - self.base + table["bytes"]
            ]
            found.append(
                Vector(
                    number,
                    address,
                    int.from_bytes(piece, "big"),
                    entry["holds"],
                    entry["assignment"],
                )
            )
        return found

    def vector_entries(self, spec):
        """例外ベクターのうち、実行を始めるアドレスの中身で、バイト列の中にあるもの。

        Args:
            spec (int | dict | None): `vectors` の書き方。

        Returns:
            list[int]: 入口のアドレス。
        """
        found = []
        for vector in self.vectors(spec):
            if vector.holds == _CODE:
                placed = self.place(vector.value)
                if placed is not None and placed not in found:
                    found.append(placed)
        return found

    def call_seeds(self, callers):
        """頭から順に読んだとき、`callers` か所以上から呼ばれている所。

        Args:
            callers (int): 呼ばれる数の下限。0 なら探さない。

        Returns:
            list[int]: アドレス。
        """
        if not callers:
            return []
        count = {}
        for instruction in self.linear().values():
            if instruction.flow == _CALL:
                for target in instruction.targets:
                    placed = self.place(target)
                    if placed is not None:
                        count[placed] = count.get(placed, 0) + 1
        return sorted(a for a, n in count.items() if n >= callers)

    def walk(self, entries, call_seeds=0, follow=(), vectors=0):
        """入口からたどる。

        Args:
            entries (Iterable[int]): 入口のアドレス。
            call_seeds (int): 呼ばれる数がこれ以上の所を、入口に足す（0 なら足さない）。
            follow (Iterable[Sequence[str]]): `(命令の名前, レジスター)` の並び（`follow_rules`）。
            vectors (int | dict | None): 例外ベクター（`vectors`）。実行を始めるアドレスの
                ベクターの中身を、入口に足す。

        Returns:
            WalkResult: たどった結果。

        Raises:
            ValueError: 入口がバイト列の外にあるか、設定が使えない。
        """
        entries = list(entries)
        for entry in entries:
            if not self.inside(entry):
                raise ValueError(f"entry point {entry:#x} is outside the input bytes")
        if not isinstance(call_seeds, int) or call_seeds < 0:
            raise ValueError(f"invalid call_seeds: {call_seeds!r}")
        rule = follow_rules(follow)
        entries += [a for a in self.vector_entries(vectors) if a not in entries]
        entries += [a for a in self.call_seeds(call_seeds) if a not in entries]
        return walk_flow(self.decode, entries, self.place, rule)

    def linear(self, data_ranges=()):
        """データの範囲のほかを、頭から順に命令として読む。

        命令はワードの境目（先頭から偶数バイト目）からだけ読む。読めないワード、データの範囲に
        かかる命令は読まず、データとして残す。

        Args:
            data_ranges (Iterable[Sequence[int]]): データの範囲（両端を含む）。

        Returns:
            dict[int, object]: アドレスと、命令か代わりの読み方。
                例: `{4096: <命令>, 4098: <NextWord>}`
        """
        ranges = check_ranges(data_ranges, "data")
        data = set()
        for low, high in ranges:
            data |= set(range(max(low, self.base), min(high + 1, self.end)))
        code = {}
        address = self.base
        while address < self.end:
            if address in data or (address - self.base) % _WORD_BYTES:
                address += 1
                continue
            instruction = self.decode(address)
            if instruction is None or any(
                a in data for a in range(address, address + instruction.length)
            ):
                address += _WORD_BYTES
                continue
            code[address] = instruction
            address += instruction.length
        return code

    def data_ranges(self, result):
        """たどった結果の命令の無い所を、データの範囲にする（walk の出力）。

        Args:
            result (WalkResult): たどった結果。

        Returns:
            list[tuple[int, int]]: データの範囲（両端を含む）。
                例: `[(0, 255), (4352, 4607)]`
        """
        covered = set()
        for address, instruction in result.instructions.items():
            covered |= set(range(address, address + instruction.length))
        found, start = [], None
        for address in range(self.base, self.end):
            if address in covered:
                if start is not None:
                    found.append((start, address - 1))
                    start = None
            elif start is None:
                start = address
        if start is not None:
            found.append((start, self.end - 1))
        return found


def walk(
    data,
    base=0,
    entries=(),
    cpu=DEFAULT_CPU,
    next_words=None,
    tables=None,
    address_bits=ADDRESS_BITS,
    call_seeds=0,
    follow=(),
    vectors=0,
):
    """入口から命令の流れをたどる。

    Args:
        data (bytes): バイト列。
        base (int): 先頭のアドレス。
        entries (Iterable[int]): 入口のアドレス。
        cpu (str): コアの名前。
        next_words (dict[str, Sequence[int]] | None): 代わりの読み方の範囲。
        tables (dict | None): 表。None なら生成した表。
        address_bits (int): 飛び先を見るときのアドレスの幅。
        call_seeds (int): 呼ばれる数がこれ以上の所を、入口に足す（0 なら足さない）。
        follow (Iterable[Sequence[str]]): `(命令の名前, レジスター)` の並び。
        vectors (int | dict | None): 例外ベクター（数か、`base` と `count`）。

    Returns:
        WalkResult: たどった結果（`instructions`、`unreadable`、`unresolved`、`outside`、`overlaps`）。

    Raises:
        ValueError: 設定が使えない。
    """
    image = Image(data, base, cpu, next_words, tables, address_bits)
    return image.walk(entries, call_seeds, follow, vectors)


def disassemble(
    data,
    base=0,
    data_ranges=(),
    cpu=DEFAULT_CPU,
    next_words=None,
    entries=(),
    labels=None,
    comments=None,
    characters=DEFAULT_CHARACTERS,
    dump=False,
    tables=None,
    equ=None,
    vectors=0,
    output_range=None,
    as_code=False,
):
    """組み直せるソースにする。

    Args:
        data (bytes): バイト列。
        base (int): 先頭のアドレス。
        data_ranges (Iterable[Sequence[int] | dict]): データの範囲（両端を含む）。要素を
            `{"range": 範囲, "fmt": 書式}` と書けば、書式（型の字を空白で区切った並び）で出す。
        cpu (str): コアの名前。
        next_words (dict[str, Sequence[int]] | None): 代わりの読み方の範囲。
        entries (Iterable[int]): ラベルを付ける入口のアドレス。
        labels (dict[int, str] | None): アドレスとラベルの名前。
        comments (dict[int, str | dict] | None): アドレスとコメント（字なら行の後ろ。dict なら
            `line` と `block`）。
        characters (Sequence[str]): データの行のコメントに使う、バイトの値ごとの字（256 個）。
        dump (bool): 行のアドレスと命令のワードをコメントに付けるなら True。
        tables (dict | None): 表。None なら生成した表。
        equ (dict[int, str | dict] | None): バイト列の外のアドレスと名前（dict なら `name` と
            `comment`）。
        vectors (int | dict | None): 例外ベクター（数か、`base` と `count`）。ベクターの所を
            データとして出し、割り当てをコメントに付け、実行を始めるアドレスの中身にラベルを付ける
            （中身が命令の途中なら付けない）。
        output_range (Sequence[int] | None): 出す範囲（両端を含む）。None なら全体。範囲にかかる
            命令は全体を出し、範囲の中で使う外の名前は、ソースの頭に `equ` で並べる。
        as_code (bool): 出す範囲の中を、データの範囲を無視して命令として読むなら True。命令の途中に
            当たったラベルとコメントは付けない。

    Returns:
        str: ソース。

    Raises:
        ValueError: 設定が使えない。
    """
    image = Image(data, base, cpu, next_words, tables)
    found = image.vectors(vectors)
    letter = image.core.tables["vectors"]["size"] if found else None
    size = image.core.tables["vectors"]["bytes"] if found else 0
    spans = [{"range": (v.address, v.address + size - 1), "fmt": letter} for v in found]
    ranges, formats = split_data(spans + list(data_ranges or []))
    comments = _vector_comments(found, comments)
    first, last = image.output_range(output_range)
    if as_code:
        ranges = _without(ranges, (first, last))
    code = image.linear(ranges)
    # ベクターの中身が、並べた命令の途中を指すときは、そこは行の頭ではないので、ラベルを付けない
    middles = {a for s, i in code.items() for a in range(s + 1, s + i.length)}
    if as_code:
        # データの行に付けたラベルとコメントも、命令の途中になることがある
        entries = [a for a in entries if a not in middles]
        labels = {a: v for a, v in (labels or {}).items() if a not in middles}
        comments = {a: v for a, v in comments.items() if a not in middles}
    entries = list(entries) + [
        a
        for a in image.vector_entries(vectors)
        if a not in entries and a not in middles
    ]
    text, _ = Listing(image.core).source(
        image.data,
        image.base,
        code,
        entries=entries,
        labels=labels,
        comments=comments,
        characters=characters,
        dump=dump,
        formats=formats,
        equ=equ,
        span=(first, last + 1) if output_range is not None else None,
    )
    return text


def assemble(text, cpu=None, fill=0, *, tables=None):
    """ソースを組み立てる。

    `org` で分かれた所の隙間は `fill` で埋めて、1 つのバイト列にする。

    呼び方のエラーは、ソースを読む前に、`text` の型、`cpu` の型、`cpu` の値、`fill` の型、
    `fill` の値の順に確かめる（ソースのエラーではないので、SourceError にしない）。

    Args:
        text (str): ソース。1 行目がヘッダー行（`;!p68k 68030` など。逆アセンブラが書く）なら
            逆アセンブル出力で、コアはヘッダー行で決まる。
        cpu (str | None): コアの名前。None は渡さないのと同じ。ヘッダー行があれば、ヘッダー行と同じ名前
            でなければエラー（確かめになる）。ヘッダー行が無ければ、ソースの `cpu` の行（`cpu 68030`）
            のコアで、`cpu` の行と同じ名前でなければエラー。どちらも無ければ `ASSEMBLER_CPU`。
        fill (int): 隙間を埋めるバイトの値（0〜255）。
        tables (dict | None): 表。テストのため（架空の表で試す）。None なら生成した表。

    Returns:
        tuple[int, bytes]: 先頭のアドレスとバイト列。
            例: `(4096, <6 バイト>)`。バイトを 1 つも置かなければ `(0, b"")`。

    Raises:
        TypeError: `text` が str でない、`cpu` が str でも None でもない、`fill` が int でない
            （bool と、str・int のサブクラスも）。
        ValueError: コアの名前が無い、`fill` が 0〜255 の外。
        SourceError: 組み立てられない行がある（ヘッダー行の書き損じ、ヘッダー行と `cpu` の食い違い、
            置いた所の重なりも）。
    """
    _check_text(text)
    _check_cpu(cpu, tables)
    _check_fill(fill)
    return _assemble([(None, split_text(text))], cpu, tables).image(fill)


def assemble_chunks(chunks, cpu=None, *, tables=None):
    """いくつかのチャンクをつないで 1 本のソースとして組み立て、行ごとの結果を返す。

    チャンクは並べた順につなぐ（`org` のアドレス、名前、条件の枝は、チャンクをまたいで続く）。
    行番号はチャンクごとに 1 から数え、識別子が重なれば 2 つ目から `#2`、`#3` を付ける。

    行ごとの結果は、どの行もちょうど 1 つの辞書で、書いた行の順に並ぶ。どの辞書にも
    `source`（`#2` を付けた識別子）、`line`（チャンクの中の行番号）、`text`（書いた字）、
    `kind`（行の種類）が入り、ほかは種類で決まる（値が無ければ None）:

        kind            ほかの項目
        header          core（ヘッダー行のコア）
        cpu             core（cpu の行のコア）
        instruction     label、address、data
        data            label、address、data（dc・dcb）
        area            label、address、data（ds。置いたバイト列）
        align           label、address（埋める前）、data（埋めたバイト列）
        label           label、address（ラベルだけの行）
        org             address（新しいアドレス）
        definition      name、value（equ の名前と、最後のパスの値）
        reg             name、registers（レジスターの名前の tuple）
        assert          ―
        condition       taken（その行の後ろをアセンブルするか。endif では None）
        false_branch    ―（読み飛ばす部分の、条件の疑似命令でない行）
        end             ―
        after_end       ―
        blank           ―（空行とコメントの行）

    置いたバイト列（`data`）を、それぞれの行の `address` に並べると、`assemble` の出力と
    （隙間を除いて）同じになる。

    呼び方のエラーは、ソースを読む前に、`chunks` の型、識別子の `#`、`cpu` の型、`cpu` の値の
    順に確かめる。

    Args:
        chunks (list | tuple): (識別子, 行の並び) の組の並び。並び、組、行の並びは list か
            tuple。識別子と行は str。行は 1 行で、最後の行の終わりの字は 1 つだけ外して読む
            （`readlines()` の結果を渡せる）。
            例: `[("main.asm", [" org 0x1000", "start: dc.w 1"])]`
        cpu (str | None): コアの名前（`assemble` と同じ）。
        tables (dict | None): 表。テストのため。None なら生成した表。

    Returns:
        list[dict]: 行ごとの結果。
            例: `[{"source": "main.asm", "line": 1, "text": " org 0x1000", "kind": "org",
            "address": 4096}, {"source": "main.asm", "line": 2, "text": "start: dc.w 1",
            "kind": "data", "label": "start", "address": 4096, "data": b"\\x00\\x01"}]`

    Raises:
        TypeError: `chunks` の形が違う、`cpu` が str でも None でもない。
        ValueError: 識別子に `#` を含む、コアの名前が無い。
        SourceError: 組み立てられない行がある。
    """
    _check_chunks(chunks)
    _check_cpu(cpu, tables)
    program = _assemble(chunks, cpu, tables)
    return [result.as_dict() for result in program.results]


def _assemble(chunks, cpu, tables):
    """チャンクを行に分けて組み立てる。

    Args:
        chunks (Iterable[tuple[str | None, Sequence[str]]]): (識別子, 行の並び) の並び。
        cpu (str | None): コアの名前。
        tables (dict | None): 表。

    Returns:
        Program: 組み立てた結果（p68k._assembly）。

    Raises:
        SourceError: ソースのエラー。
    """
    # 行に分ける段。1 行目がヘッダー行なら逆アセンブル出力で、コアはヘッダー行で決まる。
    # 通常のソースでは、cpu の行があれば、その行の後ろはそのコア（仕様 10 章）
    lines = read_lines(chunks, cpu, cpu_names(tables))
    core = make_core(lines.core or cpu or ASSEMBLER_CPU, tables)
    return assemble_lines(lines, core, cpu, lambda name: make_core(name, tables))


def _check_chunks(chunks):
    """チャンクの並びの形を確かめる（呼び方のエラー。仕様 3.7）。

    並び、組、行の並びは list か tuple だけ（ジェネレーターや、行の並びの代わりの 1 本の
    文字列は断る）。組の要素は 2 つ。識別子と行は str（サブクラスも断る）。形を全部見てから、
    識別子の `#` を見る。

    Args:
        chunks (object): 渡されたチャンクの並び。

    Raises:
        TypeError: 形が違う。
        ValueError: 識別子に `#` を含む（付けた `#2` が、いつも 1 つのチャンクに決まるため）。
    """
    if not _is_sequence(chunks):
        raise TypeError(f"chunks must be a list or tuple, got {type(chunks).__name__}")
    for chunk in chunks:
        if not _is_sequence(chunk) or len(chunk) != 2:
            raise TypeError("each chunk must be a (source, lines) list or tuple")
        source, lines = chunk
        if type(source) is not str:
            raise TypeError(f"chunk source must be str, got {type(source).__name__}")
        if not _is_sequence(lines):
            raise TypeError(
                f"chunk lines must be a list or tuple, got {type(lines).__name__}"
            )
        for line in lines:
            if type(line) is not str:
                raise TypeError(f"each line must be str, got {type(line).__name__}")
    for source, _ in chunks:
        if "#" in source:
            raise ValueError(f"chunk source {source!r} must not contain '#'")


def _is_sequence(value):
    """list か tuple か（サブクラスは含めない）。

    Args:
        value (object): 値。

    Returns:
        bool: list か tuple なら True。
    """
    return type(value) is list or type(value) is tuple


def _check_placement(image):
    """逆アセンブラと `walk` の入力が、組み直せる所と大きさかを確かめる（仕様 3.7）。

    ソースのエラーではなく、引数の `base` とデータの長さのエラーなので、呼び方のエラーにする。

    Args:
        image (Image): バイト列とコア。

    Raises:
        ValueError: コアのアドレスの幅を外れる、または 16 MiB を超える。
    """
    top = (1 << image.core.address_bits) - 1
    last = max(image.base, image.end - 1)
    if last > top:
        raise ValueError(
            f"the input from {image.base:#x} to {last:#x} is outside the address range"
            f" of {image.core.name} (0 to {top:#x})"
        )
    if len(image.data) > _OUTPUT_LIMIT:
        raise ValueError(
            f"the input is {len(image.data)} bytes, larger than 16 MiB"
            " (the assembler would refuse it)"
        )


def _check_text(text):
    """ソースが str かを確かめる（呼び方のエラー）。

    Args:
        text (object): 渡されたソース。

    Raises:
        TypeError: str でない（str のサブクラスも）。
    """
    if type(text) is not str:
        raise TypeError(f"text must be str, got {type(text).__name__}")


def _check_cpu(cpu, tables):
    """コアの名前を確かめる（呼び方のエラー）。

    Args:
        cpu (object): 渡されたコアの名前。None は渡さないのと同じ。
        tables (dict | None): 表。

    Raises:
        TypeError: str でも None でもない（str のサブクラスも）。
        ValueError: 知らないコアの名前。
    """
    if cpu is None:
        return
    if type(cpu) is not str:
        raise TypeError(f"cpu must be str or None, got {type(cpu).__name__}")
    if cpu not in cpu_names(tables):
        raise ValueError(f"unknown cpu {cpu!r} ({', '.join(cpu_names(tables))})")


def _check_fill(fill):
    """隙間を埋めるバイトの値を確かめる（呼び方のエラー）。

    Python では True も整数なので、bool もはっきり断る。

    Args:
        fill (object): 渡された値。

    Raises:
        TypeError: int でない（bool と int のサブクラスも）。
        ValueError: 0〜255 の外。
    """
    if type(fill) is not int:
        raise TypeError(f"fill must be int, got {type(fill).__name__}")
    if not 0 <= fill < _BYTE_VALUES:
        raise ValueError(f"fill must be 0 to {_BYTE_VALUES - 1}, got {fill}")
