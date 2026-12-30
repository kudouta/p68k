#!/usr/bin/env python3

"""命令の行（通常のソース。仕様 3.8、5.2、8.1〜8.6）。

    命令の名前とオペランドのトークン ──→ 欄の式（Slot）と、字の型（Operands）
    欄の値 ──→ 逆アセンブラの出す形の字 ──→ 命令をワードにする核（p68k._assembler）──→ ワード

オペランドを構造に分け、式の所（欄）を取り出す。欄の値を計算した後で、逆アセンブラの出す形の
字（レジスターは小文字、別名は直し、式は数）にして、核に渡す。

オペランドの形と、欄の種類:

    形                                   欄の種類
    #式                                  IMMEDIATE
    式                                   TARGET（分岐の行き先）
    (式).w・(式).l                       ABSOLUTE
    (式,a0…)・([式,a0…],式)              DISPLACEMENT（変位と bd・od）
    プログラムカウンター相対の形         RELATIVE（アドレスの数が 1 でなければエラー）
    {式:式}・{#式}                       FIELD（前で定義した定数だけ）
    d0・d0-d7/a0・fpcr/fpsr・d2:d1       レジスター
    -(a0)・(a0)+・(a0)・(d0.w*2)          レジスター

    (式)・(式,zpc)                       ADDRESS（アドレスそのものの bd。`(式)` は逆アセンブル出力だけ）

レジスターリストの欄（命令の表で並びの欄になっている所）では、順を問わず、1 つずつ `/` で並べた
形も読み、逆アセンブラの出す形にそろえる（仕様 4 章、8.5）。逆向きの範囲、両端が同じ範囲、
種類をまたぐ範囲、同じレジスターを 2 回書くことはエラー。

逆アセンブル出力（仕様 4 章）では、`(式)` は bd だけの形、インデックスの `*1` は長い形として読む。

ここで見る形のエラー（仕様 8.4。通常のソース）:

* 式だけを括弧で包んだアドレスのオペランド（`(label)`、`(0x6)`、分岐の `(lab)`）
* インデックスのスケールの `*1` と、数でないスケール（`*SCALE`）
* サイズ指定の前の空白（`d0 .w`、`(x) .l`）
* 文字定数だけの分岐の行き先（`'AB'`）

通常のソースでは、手書きの形も読み、逆アセンブラの出す形にそろえる（仕様 8.4）:

    手書きの形                     そろえた形
    式(a0)・式(a0,d0.w)            (式,a0)・(式,a0,d0.w)（プログラムカウンター相対も同じ）
    (a0,d0.w)                      (0,a0,d0.w)（変位 0 の短い形。プログラムカウンター相対はエラー）
    (a0,d0)・(8,a0,d0*2)           (a0,d0.w)・(8,a0,d0.w*2)（インデックスの字は default_index_size）
    式.w・式.l                     (式).w・(式).l（絶対アドレスのオペランドだけ）

長さを選ぶ所（仕様 8.1。通常のソース）は、短い順の字の候補（Widths）として持ち、パスごとに
欄ごとに選ぶ（`fit`）。候補の並びの中の位置を段と呼び、段は伸ばすだけで戻さない:

    書いた形                       候補（短い順）
    字の無い分岐の名前             字の無い形・.w・.l（コアにあって、形の当たる字）
    分岐でない命令の、字の無い式    (式).w・(式).l
    字の無いスケールのインデックス d0.w        d0.w・d0.w*1（*1 は逆アセンブラの長い形）

段の組と、核の中で決まる長さ（bd・od のワードかロングワードなど）の下限を、長さの組（Form）として持つ。

通常のソースでは、命令の名前とサイズ指定を、次の順に決める（`resolve`。仕様 8.2、8.3、8.6）:

    書いた名前で、字の決め方（下）で決まる ──→ その名前とサイズ指定
      │ 決まらない
      ▼
    書き換え先（rewrites）のうち、形の当たるものが 1 つ ──→ その名前で、字の決め方
      │ 当たらない                         2 つ以上 ──→ エラー（値によらず）
      ▼
    入れ替えて読む命令（exchanged_operands）なら、オペランドを入れ替えて同じことをする

字の決め方（字を書いたとき）: 書いた字の形が当たればそれ。字の無い形が当たり、その形のサイズが
書いた字と同じなら、字の無い形（その形のサイズがロングワードだけなら `.l` を書いてよい）。違えばエラー。

字の決め方（字を省いたとき）: 字の無い形が当たればそれ。当たる字が 1 つならその字（1 段目）。
2 つ以上で、データの形の字（data_format_fields）を持つ名前ならエラー（3 段目）。既定の字
（default_size）が当たる字にあればその字（2 段目）。分岐の行き先のある命令は、ここでは決めない。

命令の名前とレジスターの名前は、選んだコアの命令の表から集める（名前にできない語。仕様 5.2）。
通常のソースだけの決まり（レジスターの別名、ビット番号の範囲、命令の別名、書き換え先など）は、
表の `assembler`。
"""

import itertools
import re
import string
from dataclasses import dataclass, replace

from p68k._assembler import Assembler
from p68k._decoder import BytesMemory, Mode, split_operands
from p68k._errors import LineError
from p68k._evaluator import Value, evaluate_prefix
from p68k._floats import field_end
from p68k._format import register_list
from p68k._tokenizer import DOT, NAME, NUMBER, OP, STRING

# --------------------------------------------------------------------------
# 欄の種類
# --------------------------------------------------------------------------

IMMEDIATE = "immediate"
TARGET = "target"
ABSOLUTE = "absolute"
DISPLACEMENT = "displacement"
RELATIVE = "relative"
FIELD = "field"
ADDRESS = "address"

# 行き先とプログラムカウンター相対（値が自分のアドレスに依る欄）
ADDRESSED = (TARGET, RELATIVE)
# 逆アセンブル出力でラベルを書ける欄（逆アセンブラがラベルを出す欄。仕様 4 章）
LABELED = (TARGET, ABSOLUTE, RELATIVE, ADDRESS)

# 流れを変える命令の流れの種類（docs/table-format.md の「命令の表」の flow）。奇数の行き先を
# 確かめる（仕様 11 章）
_DESTINATION_FLOWS = frozenset(
    {"branch", "jump", "call", "jump_indirect", "call_indirect"}
)
# 流れを変える命令で、行き先を書く欄（行き先、プログラムカウンター相対、絶対アドレス）
_DESTINATION_SLOTS = (TARGET, RELATIVE, ABSOLUTE)

# 絶対アドレスのモードの形（`({addr}).w` のように、欄 1 つを括弧で包み、サイズ指定を続ける）
_ABSOLUTE_FORM = re.compile(r"^\(\{(\w+)\}\)(\.[a-z])$")
# アドレスそのものの bd の形（`({bd})`、`({bd},名前)`）
_ADDRESS_FORM = re.compile(r"^\(\{(\w+)\}(?:,([a-z]+))?\)$")
# 命令の表の、オペランドが欄 1 つの型（`{mask}`）
_WHOLE_FIELD = re.compile(r"^\{(\w+)\}$")
# 番号の付いたレジスターの名前（種類の字と番号）
_NUMBERED = re.compile(r"^([a-z]+)(\d+)$")
# 自分の位置からの変位の欄の種類（その欄を持つ形のレジスターの名前が、相対のベース）
_DISPLACEMENT = "displacement"
# 逆アセンブル出力で長い形の意味になるスケール
_LONG_SCALE = 1
# 字の型の中の名前（差し込み口のすぐ外の字は、名前の一部なので外す）
_WORD = re.compile(r"(?<![{}\w.])[a-z][a-z0-9]*(?![{}\w])")
_NAME = re.compile(r"^[a-z][a-z0-9]*$")
# 括弧で包んだ式の後ろで、式を続けない字
_CLOSERS = (",", ":", "{", "}", ")", "]")
_MOD = "MOD"
# 範囲を読むときに、値の代わりに渡すもの（構文だけを確かめる）
_ANY_VALUE = Value(1, unsettled=True)


# --------------------------------------------------------------------------
# オペランドの型
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Slot:
    """オペランドの中の、式の所（欄）。

    Attributes:
        kind (str): 欄の種類（IMMEDIATE など）。
        tokens (tuple[Token, ...]): 式のトークン。
        column (int): 行の中の始まりの位置。
        size (str | None): 絶対アドレスのサイズ指定（`.w` など。小文字）。ほかは None。
        real (str | None): 浮動小数点の即値の欄（仕様 9 章）なら、命令のサイズ指定。tokens は
            欄のトークン全体（`bits(…)` の包みも含む）で、値はビットパターン。ほかは None。
    """

    kind: str
    tokens: tuple
    column: int
    size: str | None = None
    real: str | None = None


@dataclass(frozen=True)
class Choice:
    """レジスターリストの、逆アセンブラの出す形の候補（行の形で順が違うため）。

    Attributes:
        texts (tuple[str, ...]): 候補の字。
    """

    texts: tuple


@dataclass(frozen=True)
class Widths:
    """長さを選ぶ所の、短い順の字の候補（仕様 8.1。通常のソース）。

    Attributes:
        texts (tuple[str, ...]): 候補の字（短い形から）。
    """

    texts: tuple


@dataclass(frozen=True)
class Form:
    """命令の長さの組（仕様 6.5、6.8）。パスごとに伸ばし、戻さない。

    Attributes:
        levels (tuple[int, ...]): 長さを選ぶ所ごとの段（名前の字の候補、Widths の順）。
        length (int): 命令のバイト数（核の中で決まる長さの下限も兼ねる）。
    """

    levels: tuple
    length: int


@dataclass(frozen=True)
class Operands:
    """オペランドの並びの型。字と欄を、書いた順に並べる。

    例: `(8,a0),d1` は `("(", Slot(DISPLACEMENT, …), ",", "a0", ")", ",", "d1")`。

    Attributes:
        parts (tuple[str | Slot | Choice | Widths, ...]): 字と欄と、並びの候補と、長さの候補。
        commas (tuple[int, ...]): オペランドを区切るコンマの、`parts` の中の位置。
        letters (tuple[str, ...]): 命令の名前に付ける字の、短い順の候補（字の無い分岐の
            変位の長さ。`("", ".w", ".l")`）。選ばない命令は空。
    """

    parts: tuple
    commas: tuple = ()
    letters: tuple = ()

    @property
    def slots(self):
        """欄の並び（書いた順）。

        Returns:
            tuple[Slot, ...]: 欄。
        """
        return tuple(p for p in self.parts if isinstance(p, Slot))

    def exchanged(self):
        """2 つのオペランドを入れ替えた型（`a1,d0` から `d0,a1`）。

        Returns:
            Operands | None: 入れ替えた型。オペランドが 2 つでなければ None。
        """
        if len(self.commas) != 1:
            return None
        comma = self.commas[0]
        first, second = self.parts[:comma], self.parts[comma + 1 :]
        return Operands(second + (",",) + first, (len(second),), self.letters)

    @property
    def points(self):
        """長さを選ぶ所の数（名前の字の候補と、Widths）。

        Returns:
            int: 数。
        """
        widths = sum(isinstance(p, Widths) for p in self.parts)
        return widths + (1 if self.letters else 0)

    def texts(self, numbers):
        """欄に数を入れた字にする。

        Args:
            numbers (Sequence[int]): 欄の値（`slots` の順）。

        Returns:
            list[tuple[tuple[int, ...], str]]: (Widths の段の組, 逆アセンブラの出す形の字) の並び
                （数は 10 進。核が書き方をそろえる）。並びの候補と長さの候補の組み合わせごとに 1 つ。
        """
        values = iter(numbers)
        pieces = []
        for part in self.parts:
            if isinstance(part, Slot):
                pieces.append(((None, str(next(values))),))
            elif isinstance(part, Choice):
                pieces.append(tuple((None, text) for text in part.texts))
            elif isinstance(part, Widths):
                pieces.append(tuple(enumerate(part.texts)))
            else:
                pieces.append(((None, part),))
        out = []
        for combination in itertools.product(*pieces):
            levels = tuple(level for level, _ in combination if level is not None)
            out.append((levels, "".join(text for _, text in combination)))
        return out


# --------------------------------------------------------------------------
# 命令の表から集めるもの
# --------------------------------------------------------------------------


class InstructionSet:
    """1 つのコアの、通常のソースの命令。

    Attributes:
        core (Core): コア。
        assembler (Assembler): 命令をワードにする核。
        names (frozenset[str]): 命令の名前（小文字。`b{cc}` などは条件の字で広げる）。
        registers (frozenset[str]): レジスターの名前（小文字。別名も含む）。
        relative_bases (frozenset[str]): プログラムカウンター相対の形のベースのレジスターの名前。
        absolute (dict[str, tuple[int, int]]): 絶対アドレスのサイズ指定（`.w` など）から、
            アドレスの欄に書ける値の範囲。
        top (int): 絶対アドレスのいちばん大きい値（行き先の範囲の上）。
        address_bases (frozenset[str]): アドレスそのものの bd の形の、ベースの名前（`zpc`）。
        lists (dict[str, dict[int, list]]): 命令の名前から、並びの欄のオペランドの位置と、
            その欄の並べ方（番号のレジスターの順の並び、または制御レジスターの組の字）。
        aliases (dict[str, str]): レジスターの別名から、逆アセンブラの出す名前。
        instruction_aliases (dict[str, str]): 命令の別名から命令の名前（先の命令がこのコアに
            あるものだけ）。
        exchanged (frozenset[str]): 2 つのオペランドを入れ替えて読める命令の名前。
        rewrites (dict[str, tuple[str, ...]]): 命令の名前から、オペランドの形で決まる別の命令の
            名前（このコアにあるものだけ）。
        data_formats (frozenset[str]): サイズ指定がデータの形を表す命令の名前。
        default_size (str): サイズ指定がオペランドの長さを表す命令で、字を省いたときの字。
        bit_numbers (list[dict[str, str]]): ビット番号の欄と、その相手の ea の欄の組。
        default_index_size (str): インデックスレジスターのサイズ指定を省いたときの字。
        short_branch_letters (frozenset[str]): 分岐のバイトの変位を表す字（`.s`・`.b` の字）。
        absolute_order (tuple[str, ...]): 絶対アドレスのサイズ指定（`.w` など）の、短い順。
    """

    def __init__(self, core):
        """コアの命令の表から、名前を集める。

        Args:
            core (Core): コア。
        """
        self.core = core
        self.assembler = Assembler(core)
        rules = core.tables["assembler"]
        self.aliases = dict(rules["register_aliases"])
        self.bit_numbers = list(rules["bit_numbers"])
        self.names = frozenset(_instruction_names(core))
        # 流れを変える命令の名前（奇数の行き先を確かめる。仕様 11 章）
        self.flow_names = frozenset(
            name
            for row in core.rows
            if row["flow"] in _DESTINATION_FLOWS
            for name in _row_names(row, core.tables["encodings"])
        )
        # 命令の別名のうち、先の命令がこのコアにあるもの（仕様 8.6）
        self.instruction_aliases = {
            alias: name
            for alias, name in rules["instruction_aliases"].items()
            if name in self.names
        }
        self.exchanged = frozenset(rules["exchanged_operands"])
        self.rewrites = {
            name: tuple(t for t in targets if t in self.names)
            for name, targets in rules["rewrites"].items()
        }
        self.data_formats = frozenset(
            _data_format_names(core, rules["data_format_fields"])
        )
        # データの形が浮動小数点の数になるサイズ指定（その即値は浮動小数点の欄。仕様 9 章）
        self.float_sizes = frozenset(rules["float_sizes"])
        self.default_size = rules["default_size"]
        self.default_index_size = rules["default_index_size"]
        self.short_branch_letters = frozenset(rules["short_branch_letters"])
        self._rows = {row["id"]: row for row in core.rows}
        self.registers = frozenset(_register_names(core) | set(self.aliases))
        self.relative_bases = frozenset(_relative_bases(core))
        self.absolute = _absolute_ranges(core)
        # 行き先の範囲の上。絶対アドレスの形の無い表（架空の表）では、コアのアドレスの幅
        self.top = max(
            (high for _, high in self.absolute.values()),
            default=(1 << core.address_bits) - 1,
        )
        self.address_bases = frozenset(_address_bases(core))
        self.lists = _list_positions(core)
        self.list_kinds = _list_kinds(self.lists)
        # 範囲の狭い字から（`.w`・`.l`）
        self.absolute_order = tuple(
            sorted(
                self.absolute, key=lambda s: self.absolute[s][1] - self.absolute[s][0]
            )
        )

    # ----------------------------------------------------------------------
    # 読む
    # ----------------------------------------------------------------------

    def read_operands(self, mnemonic, tokens, start, recovery=False, lists_of=None):
        """オペランドの並びを読む。

        Args:
            mnemonic (str): 命令の名前（並びの欄の位置を決める）。
            tokens (list[Token]): 行のトークン。
            start (int): オペランドの始まり（行の終わりならオペランドは無い）。
            recovery (bool): 逆アセンブル出力なら True。
            lists_of (Callable[[str], tuple[str, ...] | None] | None): `reg` の名前から、その組の
                レジスター。`reg` の名前でなければ None。None なら、並びの欄に組の名前を書けない。

        Returns:
            Operands: オペランドの型。

        Raises:
            LineError: オペランドの形のエラー。
        """
        name, _, letter = mnemonic.partition(".")
        lists = self.lists.get(name, {})
        real = self.real_letter(name, letter)
        reader = _OperandReader(self, tokens, start, lists, recovery, lists_of, real)
        return reader.read()

    def real_letter(self, name, letter):
        """即値が浮動小数点の欄になる命令なら、そのサイズ指定（仕様 9 章）。

        サイズ指定がデータの形を表す命令で、字が浮動小数点の数の形のとき（`.s`・`.d`・`.x`・`.p`）。
        字を省いた形は空の字を返す: 即値の範囲だけを読み、字が要るエラー（8.2 の 3 段目）は、サイズの
        字を決めるときに出す（字の無い `#1.5` を、浮動小数点の数のエラーにしない）。

        Args:
            name (str): 命令の名前（サイズ指定を除く。小文字）。
            letter (str): サイズ指定（小文字）。無ければ空。

        Returns:
            str | None: サイズ指定（字を省いたデータの形の命令は空）。浮動小数点の欄でなければ None。
        """
        if name in self.data_formats and (letter in self.float_sizes or not letter):
            return letter
        return None

    def register_set(self, tokens, start, lists_of):
        """`reg` の並びを読み、組のレジスターを決める（仕様 7 章、8.5）。

        並びの書き方は、命令の並びの欄と同じ（範囲、`/`、前で定義した組の名前）。組に入れられるのは、
        並びの欄に並べられるレジスターの、1 つの種類だけ（`list_kinds`）。

        Args:
            tokens (list[Token]): 行のトークン。
            start (int): 並びの始まり。
            lists_of (Callable[[str], tuple[str, ...]]): 組の名前から、前で定義した組のレジスター。
                前で定義した組の名前でなければ、エラー（LineError）を出す。

        Returns:
            tuple[str, ...]: 組のレジスター（逆アセンブラの出す名前。種類の並びの順）。

        Raises:
            LineError: 並びの形のエラー、並べられないレジスター、種類をまたぐ並び。
        """
        members = _OperandReader(self, tokens, start, {}, False, lists_of).read_set()
        kinds = {r: kind for kind in self.list_kinds for r in kind}
        for name in members:
            if name not in kinds:
                raise LineError(f"{name!r} cannot be put in a register list")
        kind = kinds[members[0]]
        for name in members:
            if kinds[name] != kind:
                raise LineError(
                    "a register list holds one kind of register;"
                    f" {members[0]!r} and {name!r} are of different kinds"
                )
        return tuple(r for r in kind if r in members)

    # ----------------------------------------------------------------------
    # 名前とサイズ指定（通常のソース）
    # ----------------------------------------------------------------------

    def resolve(self, name, letter, operands, source):
        """通常のソースの命令の名前とサイズ指定を決める（仕様 8.2、8.3、8.6）。

        Args:
            name (str): 書いた命令の名前（小文字。別名は先の名前にしたもの）。
            letter (str): 書いた `.` とサイズ指定（小文字）。無ければ空。
            operands (Operands): オペランドの型。
            source (str): 書いた命令の字（エラーメッセージ）。

        Returns:
            tuple[str, Operands]: 核に渡す命令の名前（サイズ指定を含む）と、オペランドの型。
                決まらなければ、書いたままの名前と型（組み立てるときにエラーになる）。

        Raises:
            LineError: 書き換え先が 2 つ以上、データの形の字を省いた、字が形のサイズと違う、など。
        """
        if any(s.kind == TARGET for s in operands.slots) and not self._takes_target(
            name, letter, operands
        ):
            # 分岐でない命令の、かっこも字も無い式は、字の無い絶対アドレス（仕様 8.1）
            operands = self._absolute_targets(operands)
        mnemonic, operands = self._resolve_order(name, letter, operands, source)
        if letter:
            # 書いた字（`.s`・`.b` も）は、長さを決める（伸ばさない。仕様 8.1）
            return mnemonic, operands
        return self._branch_letters(mnemonic, operands)

    def _takes_target(self, name, letter, operands):
        """名前に、行き先の欄（字の無い式）を取る形があるか（分岐の命令か）。

        Args:
            name (str): 命令の名前。
            letter (str): `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。

        Returns:
            bool: あれば True。
        """
        return (
            self._fits(name + letter, operands)
            or self._fits(name, operands)
            or bool(self._letters(name, operands))
        )

    def _absolute_targets(self, operands):
        """行き先の欄を、字の無い絶対アドレス（`(式)` と、字の候補 `.w`・`.l`）にする。

        Args:
            operands (Operands): オペランドの型。

        Returns:
            Operands: 直した型。
        """
        parts, commas = [], []
        for i, part in enumerate(operands.parts):
            if i in operands.commas:
                commas.append(len(parts))
            if isinstance(part, Slot) and part.kind == TARGET:
                closes = tuple(")" + size for size in self.absolute_order)
                parts += ["(", Slot(ABSOLUTE, part.tokens, part.column), Widths(closes)]
            else:
                parts.append(part)
        return Operands(tuple(parts), tuple(commas), operands.letters)

    def _branch_letters(self, mnemonic, operands):
        """字の無い分岐に、変位の長さの字の候補を付ける（仕様 8.1）。

        Args:
            mnemonic (str): 決めた命令の名前。
            operands (Operands): オペランドの型。

        Returns:
            tuple[str, Operands]: 命令の名前と、オペランドの型（候補が 2 つ以上なら letters に
                付ける。1 つなら名前に付ける）。
        """
        if "." in mnemonic or not any(s.kind == TARGET for s in operands.slots):
            return mnemonic, operands
        letters = self._length_letters(mnemonic, operands)
        if len(letters) == 1:
            return mnemonic + letters[0], operands
        if len(letters) > 1:
            return mnemonic, replace(operands, letters=tuple(letters))
        return mnemonic, operands

    def _length_letters(self, name, operands):
        """分岐の名前に付けて形の当たる字（字の無い形を先に、サイズの表の順）。

        Args:
            name (str): 命令の名前。
            operands (Operands): オペランドの型。

        Returns:
            list[str]: `.` を付けた字（字の無い形は空の字）。
        """
        found = [""] if self._fits(name, operands) else []
        return found + [f".{x}" for x in self._letters(name, operands)]

    def _resolve_order(self, name, letter, operands, source):
        """書いた順で決め、決まらなければ入れ替えて決める（仕様 8.2、8.3、8.6、8.8）。

        Args:
            name (str): 書いた命令の名前。
            letter (str): 書いた `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。
            source (str): 書いた命令の字。

        Returns:
            tuple[str, Operands]: 命令の名前と、オペランドの型。

        Raises:
            LineError: 字の決め方のエラーと、リテラルの形。
        """
        found = self._resolve(name, letter, operands, source)
        if found is not None:
            return found, operands
        # 書いた順で決まらなければ、2 つのオペランドを入れ替えて読む（仕様 8.6）
        exchanged = operands.exchanged() if name in self.exchanged else None
        if exchanged is not None:
            found = self._resolve(name, letter, exchanged, source)
            if found is not None:
                return found, exchanged
        if self._address_wanted(name, letter, operands):
            bases = sorted(self.relative_bases)
            relative = f"'(label,{bases[0]})'" if bases else "a label"
            raise LineError(
                f"{source!r}: '#' gives a value, not a memory address; put the data"
                f" under a label and write {relative}"
            )
        return name + letter, operands

    def _address_wanted(self, name, letter, operands):
        """即値の所にアドレスのオペランドを書けば当たるか（MPW のリテラルの形。仕様 8.8）。

        Args:
            name (str): 命令の名前。
            letter (str): `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。

        Returns:
            bool: 即値を絶対アドレスにした形が当たれば True。
        """
        parts = list(operands.parts)
        places = [
            i
            for i, part in enumerate(parts)
            if isinstance(part, Slot)
            and part.kind == IMMEDIATE
            and i
            and parts[i - 1] == "#"
        ]
        if not places:
            return False
        for size in self.absolute:
            changed = list(parts)
            for i in reversed(places):
                slot = Slot(ABSOLUTE, parts[i].tokens, parts[i].column, size)
                changed[i - 1 : i + 1] = ["(", slot, ")" + size]
            commas = tuple(i for i, part in enumerate(changed) if part == ",")
            if self._any_form(name, letter, Operands(tuple(changed), commas)):
                return True
        return False

    def _resolve(self, name, letter, operands, source):
        """書いた名前で決め、決まらなければ書き換え先で決める（仕様 8.3）。

        Args:
            name (str): 命令の名前。
            letter (str): `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。
            source (str): 書いた命令の字。

        Returns:
            str | None: 命令の名前（サイズ指定を含む）。決まらなければ None。

        Raises:
            LineError: 書き換え先が 2 つ以上と、字の決め方のエラー。
        """
        found = self._sized(name, letter, operands, source)
        if found is not None:
            return found
        # 値によらず、形の当たる書き換え先が 1 つだけなら、それにする
        targets = [
            t
            for t in self.rewrites.get(name, ())
            if self._any_form(t, letter, operands)
        ]
        if len(targets) > 1:
            names = ", ".join(f"'{t}'" for t in targets)
            raise LineError(
                f"{source!r} fits more than one instruction ({names}); write one of them"
            )
        if targets:
            return self._sized(targets[0], letter, operands, source)
        return None

    def _sized(self, name, letter, operands, source):
        """1 つの名前で、サイズ指定を決める（仕様 8.2）。

        Args:
            name (str): 命令の名前。
            letter (str): `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。
            source (str): 書いた命令の字。

        Returns:
            str | None: 命令の名前（サイズ指定を含む）。この名前で形が当たらなければ None。

        Raises:
            LineError: 字が形のサイズと違う、データの形の字を省いた、選べる字が 2 つ以上で
                既定の字が無い。
        """
        if letter:
            if self._fits(name + letter, operands):
                return name + letter
            if not self._fits(name, operands):
                return None
            if letter[1:] in self.short_branch_letters and self._letters(
                name, operands
            ):
                # 変位の長さを字で選ぶ分岐の、バイトの変位（字の無い形。仕様 3.8、8.1）
                if any(s.kind == TARGET for s in operands.slots):
                    return name
            # 字の無い形で、形のサイズと同じ字なら受け付ける（仕様 8.2）
            size = self._form_size(name, operands)
            if size == letter[1:]:
                return name
            if size is None:
                raise LineError(f"{source!r}: this form takes no size letter")
            raise LineError(f"{source!r}: the only size of this form is .{size}")
        if self._fits(name, operands):
            return name
        if any(slot.kind == TARGET for slot in operands.slots):
            # 分岐の字は変位の長さ（仕様 8.1）。字の候補は resolve の最後で付ける
            return name if self._letters(name, operands) else None
        letters = self._letters(name, operands)
        if len(letters) == 1:
            return f"{name}.{letters[0]}"
        if not letters:
            return None
        shown = ", ".join(f".{x}" for x in letters)
        if name in self.data_formats:
            raise LineError(
                f"{source!r} needs a size letter ({shown}); here it tells the data format"
            )
        if self.default_size in letters:
            return f"{name}.{self.default_size}"
        raise LineError(f"{source!r} needs a size letter ({shown})")

    def _any_form(self, name, letter, operands):
        """名前に、オペランドの形の当たる形があるか（書いた字があれば、その字の形）。

        Args:
            name (str): 命令の名前。
            letter (str): `.` とサイズ指定。無ければ空。
            operands (Operands): オペランドの型。

        Returns:
            bool: 当たる形があれば True。
        """
        if letter:
            if self._fits(name + letter, operands):
                return True
            return self._fits(name, operands) and (
                self._form_size(name, operands) == letter[1:]
            )
        return self._fits(name, operands) or bool(self._letters(name, operands))

    def _letters(self, name, operands):
        """名前に付けて形の当たるサイズ指定（サイズの表の順）。

        Args:
            name (str): 命令の名前。
            operands (Operands): オペランドの型。

        Returns:
            list[str]: サイズ指定。
        """
        return [
            x for x in self.core.tables["sizes"] if self._fits(f"{name}.{x}", operands)
        ]

    def _form_size(self, name, operands):
        """字の無い形のサイズ（表の行の size か、オペランドのモードのサイズ）。

        ワードにして読み直し、当たった行で引く。欄の値は仮の 0 で、ワードにならなければ 1 で試す。

        Args:
            name (str): 命令の名前。
            operands (Operands): オペランドの型。

        Returns:
            str | None: サイズ指定。決まらなければ None。
        """
        for value in (0, 1):
            numbers = [value] * len(operands.slots)
            found = self._assemble(_texts(name, operands, numbers), 0)
            if not found:
                continue
            sizes = set()
            for data in found:
                for hit in self.core.matches(BytesMemory(data, 0), 0):
                    size = self._rows[hit.row].get("size")
                    if size is None:
                        size = _mode_size(hit)
                    sizes |= {size}
            return sizes.pop() if len(sizes) == 1 else None
        return None

    def _fits(self, mnemonic, operands):
        """オペランドの型に当たる形があるか（欄の値は仮の 0）。

        Args:
            mnemonic (str): 命令の名前（サイズ指定を含む）。
            operands (Operands): オペランドの型。

        Returns:
            bool: 当たる形があれば True。
        """
        return bool(self.lengths(mnemonic, operands, [0] * len(operands.slots)))

    def register(self, token):
        """トークンがレジスターの名前なら、逆アセンブラの出す名前（小文字、別名を直す）。

        Args:
            token (Token | None): トークン。

        Returns:
            str | None: レジスターの名前。レジスターでなければ None。
        """
        if token is None or token.kind != NAME:
            return None
        name = token.text.lower()
        if name not in self.registers:
            return None
        return self.aliases.get(name, name)

    # ----------------------------------------------------------------------
    # ワードにする
    # ----------------------------------------------------------------------

    def lengths(self, mnemonic, operands, numbers):
        """ありうる長さ（値が届くかと、読み直しは見ない）。行の段で、長さを見積もる。

        Args:
            mnemonic (str): 命令の名前（サイズ指定を含む。小文字）。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値（決まらない値は仮の 0）。

        Returns:
            set[int]: バイト数。形が当たらなければ空。
        """
        found = set()
        for _, text in _texts(mnemonic, operands, numbers):
            found |= self.assembler.lengths(text, 0)
        return found

    def start(self, operands):
        """長さの組のはじめ（どの所も、いちばん短い段）。

        Args:
            operands (Operands): オペランドの型。

        Returns:
            Form: 長さの組（長さの下限は 0）。
        """
        return Form((0,) * operands.points, 0)

    def reachable(self, mnemonic, operands, numbers, address, form, marked=None):
        """今の長さの組から伸ばして届く、段の組ごとのワードの並び（仕様 6.5、8.1）。

        段がどれも `form` の段以上で、長さが `form` の長さ以上のワードだけを集める。サイズ指定で
        長さの決まる即値は、符号付きでも符号なしでも入る範囲を受け付ける（仕様 3.8）。負の即値で
        組み立てられなければ、サイズの幅の符号なしの値にして試し直す。

        行き先の欄の印の付いた値は、32 ビットで回さず、値そのものから引いた変位で見る
        （仕様 6.5）。その変位が 32 ビットの符号付きに入らなければ、届かない。

        Args:
            mnemonic (str): 命令の名前。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値。
            address (int): 命令のアドレス。
            form (Form): 今の長さの組。
            marked (Sequence[bool] | None): 欄の値に印が付いているか（`slots` の順）。

        Returns:
            dict[tuple[int, ...], set[bytes]]: 段の組から、ワードの並び（どれも、読み直すと同じ字に
                なる）。
        """
        if marked is not None and self._too_far(operands, numbers, address, marked):
            return {}
        plain = _texts(mnemonic, operands, numbers)
        unsigned = self._unsigned_immediates(mnemonic, operands, numbers)
        retry = None if unsigned is None else _texts(mnemonic, operands, unsigned)
        found = {}
        for i, (levels, text) in enumerate(plain):
            if any(
                level < least for level, least in zip(levels, form.levels, strict=True)
            ):
                continue
            data = self.assembler.assemble(text, address)
            if not data and retry is not None:
                data = self.assembler.assemble(retry[i][1], address)
            data = {d for d in data if len(d) >= form.length}
            if data:
                found.setdefault(levels, set()).update(data)
        return found

    def _too_far(self, operands, numbers, address, marked):
        """行き先の欄の印の付いた値が、32 ビットの符号付きの変位に入らないか。

        Args:
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値。
            address (int): 命令のアドレス。
            marked (Sequence[bool]): 欄の値に印が付いているか。

        Returns:
            bool: 入らない欄があれば True。
        """
        half = (self.top + 1) // 2
        for slot, number, mark in zip(operands.slots, numbers, marked, strict=True):
            if mark and slot.kind in ADDRESSED and not -half <= number - address < half:
                return True
        return False

    @staticmethod
    def _choose(found):
        """届く段の組から、所ごとにいちばん低い段の組を選ぶ。

        所ごとの低い段の組が届かなければ（所どうしが長さで関わる形）、辞書の順で最初の組。

        Args:
            found (dict[tuple[int, ...], set[bytes]]): 段の組から、ワードの並び（空でない）。

        Returns:
            tuple[int, ...]: 段の組。
        """
        lowest = tuple(min(levels) for levels in zip(*found, strict=True))
        return lowest if lowest in found else min(found)

    def _assemble(self, texts, address):
        """字の候補を核で組み立てる。

        Args:
            texts (list[tuple[tuple[int, ...], str]]): (段の組, 字) の候補。
            address (int): 命令のアドレス。

        Returns:
            set[bytes]: ワードの並び。
        """
        found = set()
        for _, text in texts:
            found |= self.assembler.assemble(text, address)
        return found

    def _unsigned_immediates(self, mnemonic, operands, numbers):
        """負の即値を、命令のサイズ指定の幅の符号なしの値にする。

        Args:
            mnemonic (str): 命令の名前。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値。

        Returns:
            list[int] | None: 直した値。直す即値が無ければ None。
        """
        _, _, letter = mnemonic.partition(".")
        sizes = self.core.tables["sizes"]
        if letter not in sizes:
            return None
        bits = sizes[letter][0]
        changed, out = False, []
        for slot, number in zip(operands.slots, numbers, strict=True):
            if slot.kind == IMMEDIATE and -(1 << (bits - 1)) <= number < 0:
                number += 1 << bits
                changed = True
            out.append(number)
        return out if changed else None

    def encode(
        self,
        mnemonic,
        operands,
        numbers,
        address,
        form,
        source,
        writer=True,
        marked=None,
    ):
        """ワードにする。`form` から伸ばして届く、いちばん短いもの（仕様 6.5、6.8）。

        Args:
            mnemonic (str): 命令の名前。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値。
            address (int): 命令のアドレス。
            form (Form): 今の長さの組（これより短い段と長さは選ばない）。
            source (str): 書いた命令の字（エラーメッセージ）。
            writer (bool): 通常のソースなら True（ビット番号の範囲を確かめる。仕様 3.8）。
            marked (Sequence[bool] | None): 欄の値に印が付いているか。

        Returns:
            bytes: ワード。

        Raises:
            LineError: 組み立てられない、いちばん短いものが 2 つ以上ある、範囲の外のビット番号。
        """
        reached = self.reachable(mnemonic, operands, numbers, address, form, marked)
        canonical = _texts(mnemonic, operands, numbers)[0][1]
        if not reached:
            raise LineError(cannot_assemble(source, canonical))
        found = reached[self._choose(reached)]
        shortest = min(len(d) for d in found)
        best = sorted(d for d in found if len(d) == shortest)
        if len(best) > 1:
            raise LineError(
                f"{_shown(source, canonical)} has more than one shortest encoding"
            )
        if writer:
            self.check_bit_numbers(best[0], address)
            self.check_characters(
                mnemonic, operands, numbers, address, form, marked, best[0]
            )
        return best[0]

    def check_characters(
        self, mnemonic, operands, numbers, address, form, marked, data
    ):
        """欄より字の少ない文字定数を、そのまま欄に書いていないか（通常のソース。仕様 6.7）。

        短い文字定数を、欄の左に詰めるアセンブラも右に詰めるアセンブラもあるので、黙って違う値に
        ならないようにエラーにする。欄の大きさは、命令の表の欄のビット数で見る: 1 バイト上の値を
        入れても、同じ長さのワードに組み立つなら、欄は字より大きい。

        Args:
            mnemonic (str): 命令の名前。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): 欄の値。
            address (int): 命令のアドレス。
            form (Form): 今の長さの組。
            marked (Sequence[bool] | None): 欄の値に印が付いているか。
            data (bytes): 組み立てたワード。

        Raises:
            LineError: 欄より字の少ない文字定数。
        """
        for i, slot in enumerate(operands.slots):
            if slot.kind in (TARGET, ABSOLUTE) or slot.real is not None:
                continue
            if len(slot.tokens) != 1 or slot.tokens[0].kind != STRING:
                continue
            count = len(slot.tokens[0].value)
            width = count
            for more in range(count + 1, 5):
                probe = list(numbers)
                probe[i] = numbers[i] | 1 << (8 * more - 8)
                reached = self.reachable(
                    mnemonic, operands, probe, address, form, marked
                )
                if any(
                    len(d) == len(data) for found in reached.values() for d in found
                ):
                    width = more
            if width > count:
                text = slot.tokens[0].text
                padded = f"0x{numbers[i]:0{2 * width}X}"
                raise LineError(
                    f"the character constant {text} is shorter than its field;"
                    " other assemblers may place it on the left"
                    f" (write {padded}, or {text}<<{8 * (width - count)})"
                )

    def fit(self, mnemonic, operands, numbers, address, form, marked=None):
        """途中のパスで、伸ばした長さの組（仕様 6.5、6.8）。

        所ごとに、そのパスの値で届くいちばん低い段（今の段以上）にし、長さはその段の組で届く
        いちばん短い語の長さ（今の長さ以上）にする。

        Args:
            mnemonic (str): 命令の名前。
            operands (Operands): オペランドの型。
            numbers (Sequence[int]): そのパスの欄の値。
            address (int): そのパスの命令のアドレス。
            form (Form): 今の長さの組。
            marked (Sequence[bool] | None): 欄の値に印が付いているか。

        Returns:
            Form | None: 長さの組。届く形が無ければ None（そのパスでは伸ばさない）。
        """
        reached = self.reachable(mnemonic, operands, numbers, address, form, marked)
        if not reached:
            return None
        levels = self._choose(reached)
        return Form(levels, min(len(d) for d in reached[levels]))

    def check_range(self, slot, number):
        """行き先と絶対アドレスの、値そのものの範囲（仕様 8.1）。

        * 行き先（分岐とプログラムカウンター相対）: 0〜絶対アドレスのいちばん大きい値。回さない
        * 絶対アドレス（`(式).w` など）: 表のモードの形の、アドレスの欄の範囲

        Args:
            slot (Slot): 欄。
            number (int): 値。

        Raises:
            LineError: 範囲の外。
        """
        if slot.kind in ADDRESSED:
            low, high, what = 0, self.top, "target"
        elif slot.kind == ABSOLUTE and slot.size is None:
            # 字の無い絶対アドレス: どれかの字で書ける値（仕様 8.1）
            low = min(low for low, _ in self.absolute.values())
            high = max(high for _, high in self.absolute.values())
            what = "absolute address"
        elif slot.kind == ABSOLUTE:
            low, high = self.absolute[slot.size]
            what = f"absolute address ({slot.size})"
        else:
            return
        if not low <= number <= high:
            raise LineError(
                f"the {what} {_hex(number)} is outside {_hex(low)} to {_hex(high)}"
            )

    def check_destination(self, mnemonic, slot, number):
        """流れを変える命令の行き先が奇数でないか（通常のソース。仕様 11 章）。

        流れを変える命令（命令の表の flow が分岐、飛び越し、呼び出しの行）の、行き先、
        プログラムカウンター相対、絶対アドレスの欄を見る。インデックス付きとメモリー間接の
        プログラムカウンター相対も、欄に書いたアドレス（インデックスを足す前）で見る（仕様 15.1 の
        決まるまでの扱い）。ほかの命令の欄は見ない。

        Args:
            mnemonic (str): 命令の名前（サイズ指定を含んでよい）。
            slot (Slot): 欄。
            number (int): 値。

        Raises:
            LineError: 奇数の行き先。
        """
        name = mnemonic.partition(".")[0]
        if name in self.flow_names and slot.kind in _DESTINATION_SLOTS and number % 2:
            address = number & self.top
            raise LineError(
                f"the destination {address:#x} is odd;"
                " instructions must be at even addresses"
            )

    def check_bit_numbers(self, data, address):
        """ビット番号が、相手のオペランドのサイズのビットの数より小さいか（仕様 3.8）。

        CPU は余りで使うので、余りに頼る番号（メモリーが相手の `#8`）を、通常のソースではエラーにする。

        Args:
            data (bytes): 組み立てたワード。
            address (int): 命令のアドレス。

        Raises:
            LineError: 範囲の外のビット番号。
        """
        if not self.bit_numbers:
            return
        hit = self.core.matches(BytesMemory(data, address), address)[0]
        sizes = self.core.tables["sizes"]
        for pair in self.bit_numbers:
            number = hit.values.get(pair["field"])
            mode = hit.values.get(pair["operand"])
            if number is None or mode is None or mode.size not in sizes:
                continue
            bits = sizes[mode.size][0]
            if number.value >= bits:
                raise LineError(
                    f"the bit number {number.value} is outside 0 to {bits - 1}"
                    " for this operand"
                )


def cannot_assemble(source, canonical=None):
    """組み立てられないエラーメッセージ。

    Args:
        source (str): 書いた命令の字。
        canonical (str | None): 値を入れた字（核に渡した字）。書いた字と同じか None なら出さない。

    Returns:
        str: エラーメッセージ。
    """
    return f"cannot assemble {_shown(source, canonical)}"


def _shown(source, canonical):
    """エラーメッセージに出す命令の字。

    Args:
        source (str): 書いた命令の字。
        canonical (str | None): 値を入れた字。

    Returns:
        str: `'zz.l #X,d0' (as 'zz.l #5,d0')` のような字。
    """
    if canonical is None or canonical == source:
        return repr(source)
    return f"{source!r} (as {canonical!r})"


def _hex(number):
    """エラーメッセージの数（16 進。負の数は符号を前に）。

    Args:
        number (int): 数。

    Returns:
        str: 字。
    """
    return f"-{-number:#x}" if number < 0 else f"{number:#x}"


def _texts(mnemonic, operands, numbers):
    """命令の字（並びの候補と長さの候補があれば、組み合わせごとに 1 つ）。

    Args:
        mnemonic (str): 命令の名前。
        operands (Operands): オペランドの型。
        numbers (Sequence[int]): 欄の値。

    Returns:
        list[tuple[tuple[int, ...], str]]: (段の組, 逆アセンブラの出す形の字) の並び。段の組は、
            名前の字の候補の段（あれば）と、Widths の段の順。
    """
    texts = operands.texts(numbers) if operands.parts else [((), "")]
    letters = list(enumerate(operands.letters)) or [(None, "")]
    out = []
    for level, letter in letters:
        head = () if level is None else (level,)
        for levels, text in texts:
            line = f"{mnemonic}{letter} {text}" if text else mnemonic + letter
            out.append((head + levels, line))
    return out


def _data_format_names(core, fields):
    """サイズ指定がデータの形を表す命令の名前（asm の名前の後ろが `.{欄}` で、欄が fields）。

    Args:
        core (Core): コア。
        fields (Iterable[str]): データの形を表す欄の名前。

    Returns:
        set[str]: 命令の名前。
    """
    marks = tuple(f".{{{field}}}" for field in fields)
    names = set()
    for row in core.rows:
        if row["asm"].split()[0].endswith(marks):
            names |= _row_names(row, core.tables["encodings"])
    return names


def _mode_size(hit):
    """読み解いた命令のモードのオペランドのサイズが 1 つなら、その字。

    Args:
        hit (Instruction): 読み解いた命令。

    Returns:
        str | None: サイズ指定。
    """
    sizes = {v.size for v in hit.values.values() if isinstance(v, Mode) and v.size}
    return sizes.pop() if len(sizes) == 1 else None


def _row_names(row, encodings):
    """行の命令の名前（`asm` の名前のサイズ指定の前。差し込み口は値の表の字で広げる）。

    Args:
        row (dict): 命令の行。
        encodings (dict): 値の表。

    Returns:
        set[str]: 命令の名前。
    """
    head = row["asm"].partition(" ")[0].partition(".")[0]
    pieces = []
    for literal, field, _, _ in string.Formatter().parse(head):
        choices = [literal]
        if field:
            encoding = row["fields"][field].get("encoding")
            letters = sorted(set(encodings[encoding].values())) if encoding else []
            choices = [literal + letter for letter in letters]
        pieces.append(choices)
    return {"".join(p) for p in itertools.product(*pieces)} - {""}


def _instruction_names(core):
    """命令の名前を集める（`asm` の名前のサイズ指定の前。差し込み口は値の表の字で広げる）。

    Args:
        core (Core): コア。

    Returns:
        set[str]: 命令の名前。
    """
    names = set()
    for row in core.rows:
        names |= _row_names(row, core.tables["encodings"])
    return names


def _list_positions(core):
    """命令の名前から、並びの欄のオペランドの位置と、その欄の並べ方。

    並びの欄は、オペランドの型が欄 1 つ（`{mask}`）で、その欄が
    * レジスターリスト（`register_list`）: 並べ方は、逆アセンブラの出す順のレジスターの名前
    * 値の表の字が `/` でつないだレジスターの名前の組（制御レジスターリスト）: 並べ方は、表の字

    Args:
        core (Core): コア。

    Returns:
        dict[str, dict[int, list]]: 命令の名前から {位置: 並べ方の並び}。
    """
    encodings = core.tables["encodings"]
    found = {}
    for row in core.rows:
        operands = split_operands(row["asm"].partition(" ")[2])
        for position, template in enumerate(operands):
            m = _WHOLE_FIELD.match(template)
            spec = row["fields"].get(m.group(1)) if m else None
            if spec is None:
                continue
            if spec["kind"] == "register_list":
                way = tuple(reversed(spec["files"]))
            elif spec.get("encoding") and all(
                "/" in str(v) for v in encodings[spec["encoding"]].values()
            ):
                way = tuple(sorted(encodings[spec["encoding"]].values()))
            else:
                continue
            for name in _row_names(row, encodings):
                ways = found.setdefault(name, {}).setdefault(position, [])
                if way not in ways:
                    ways.append(way)
    return found


def _list_kinds(lists):
    """並びの欄に並べられるレジスターの種類（`reg` の組の種類。仕様 8.5）。

    並べ方（`_list_positions`）から作る。番号のレジスターの並べ方は、そのレジスターが 1 つの種類。
    制御レジスターの組の字は、字に出るレジスターすべてが 1 つの種類で、順はいちばん長い組の字の順。
    同じレジスターの並べ方が向きを変えて 2 つあれば、先に出た並べ方の順にする。

    Args:
        lists (dict[str, dict[int, list]]): 命令の名前から、並びの欄の位置と並べ方。

    Returns:
        tuple[tuple[str, ...], ...]: 種類ごとの、レジスターの名前の並び（`reg` の結果の順）。
    """
    kinds = {}
    for positions in lists.values():
        for ways in positions.values():
            for way in ways:
                if any("/" in w for w in way):
                    longest = max((w.split("/") for w in way), key=len)
                    rest = sorted({r for w in way for r in w.split("/")} - set(longest))
                    members = tuple(longest) + tuple(rest)
                else:
                    members = tuple(way)
                kinds.setdefault(frozenset(members), members)
    return tuple(kinds.values())


def _address_bases(core):
    """アドレスそのものの bd の形（`({bd},zpc)`）の、ベースの名前を集める。

    アドレスの印（`address`）の付いた欄 1 つを括弧で包んだ形（コアの使う形）から。自分の位置からの
    変位の欄（プログラムカウンター相対）は除く。

    Args:
        core (Core): コア。

    Returns:
        set[str]: 名前。
    """
    names = set()
    for mode in core.tables["modes"].values():
        for form in mode["forms"]:
            m = _ADDRESS_FORM.match(form["syntax"])
            if not m or form["block"] not in core.blocks:
                continue
            spec = form["fields"][m.group(1)]
            if spec.get("address") and spec["kind"] != _DISPLACEMENT and m.group(2):
                names |= {m.group(2)}
    return names


def _relative_bases(core):
    """プログラムカウンター相対の形の、ベースのレジスターの名前を集める。

    自分の位置からの変位の欄を持つ形（コアの使う形）の書き方にある名前。

    Args:
        core (Core): コア。

    Returns:
        set[str]: 名前。
    """
    names = set()
    for mode in core.tables["modes"].values():
        for form in mode["forms"]:
            kinds = {spec.get("kind") for spec in form["fields"].values()}
            if form["block"] in core.blocks and _DISPLACEMENT in kinds:
                names |= set(_WORD.findall(form["syntax"]))
    return names


def _absolute_ranges(core):
    """絶対アドレスの形の、サイズ指定から、アドレスの欄に書ける値の範囲。

    範囲は、表のアドレスの欄の種類（符号付きか、符号なしか）と幅で決まる。

    Args:
        core (Core): コア。

    Returns:
        dict[str, tuple[int, int]]: サイズ指定（`.w` など）から (いちばん小さい値, いちばん大きい値)。
    """
    ranges = {}
    for mode in core.tables["modes"].values():
        for form in mode["forms"]:
            m = _ABSOLUTE_FORM.match(form["syntax"])
            if not m or form["block"] not in core.blocks:
                continue
            spec = form["fields"][m.group(1)]
            bits = spec["bits"]
            if spec["kind"] == "signed":
                ranges[m.group(2)] = (-(1 << (bits - 1)), (1 << (bits - 1)) - 1)
            else:
                ranges[m.group(2)] = (0, (1 << bits) - 1)
    return ranges


def _register_names(core):
    """レジスターの名前を集める（命令の表にある名前）。

    * レジスターの欄（`file` のある欄）: 種類の字と、欄の幅で数えられる番号（`d0`〜`d7`）
    * オペランドの字の型と、コアの使うモードの形の書き方にある名前（状態レジスターなど）
    * オペランドの値の表の字（制御レジスターなど。`/` で並べた字は分ける）

    Args:
        core (Core): コア。

    Returns:
        set[str]: レジスターの名前。
    """
    names = set()
    encodings = core.tables["encodings"]
    templates = []
    for row in core.rows:
        rest = row["asm"].partition(" ")[2]
        templates.append(rest)
        widths = {n: w for word in row["words"] for n, (_, w) in word["fields"].items()}
        for name, spec in row["fields"].items():
            if spec["kind"] == "register" and spec.get("file") and name in widths:
                names |= {f"{spec['file']}{i}" for i in range(1 << widths[name])}
            encoding = spec.get("encoding")
            if encoding and "{" + name + "}" in rest:
                for letters in encodings[encoding].values():
                    names |= {n for n in str(letters).split("/") if _NAME.match(n)}
    for mode in core.tables["modes"].values():
        templates += [f["syntax"] for f in mode["forms"] if f["block"] in core.blocks]
    for template in templates:
        names |= set(_WORD.findall(template.replace("{{", "").replace("}}", "")))
    return names


# --------------------------------------------------------------------------
# オペランドを読む
# --------------------------------------------------------------------------


class _OperandReader:
    """オペランドの並びを、トークンの頭から読む。

    Attributes:
        iset (InstructionSet): コアの命令。
        tokens (list[Token]): 行のトークン。
        pos (int): 次に読むトークンの位置。
        parts (list[str | Slot | Choice]): 読んだ字と欄と、並びの候補。
        lists (dict[int, list]): 並びの欄のオペランドの位置と、並べ方。
        recovery (bool): 逆アセンブル出力なら True。
        lists_of (Callable[[str], tuple[str, ...] | None] | None): `reg` の名前から、その組の
            レジスター。
        set_only (bool): `reg` の並びだけを読むなら True（どこでも組の名前を読む）。
        index (int): 読んでいるオペランドの位置。
        commas (list[int]): オペランドを区切るコンマの、`parts` の中の位置。
    """

    def __init__(self, iset, tokens, start, lists, recovery, lists_of=None, real=None):
        """読む所を作る。

        Args:
            iset (InstructionSet): コアの命令。
            tokens (list[Token]): 行のトークン。
            start (int): オペランドの始まり。
            lists (dict[int, list]): 並びの欄の位置と、並べ方。
            recovery (bool): 逆アセンブル出力なら True。
            lists_of (Callable[[str], tuple[str, ...] | None] | None): `reg` の名前から、その組の
                レジスター。None なら、組の名前を読まない。
            real (str | None): 即値が浮動小数点の欄なら、命令のサイズ指定。
        """
        self.iset = iset
        self.tokens = tokens
        self.pos = start
        self.parts = []
        self.lists = lists
        self.recovery = recovery
        self.lists_of = lists_of
        self.real = real
        self.set_only = False
        self.index = 0
        self.commas = []

    def read_set(self):
        """`reg` の並びを、行の終わりまで読む。

        Returns:
            tuple[str, ...]: 並びのレジスター（書いた順。組の名前は広げる）。

        Raises:
            LineError: 並びの形のエラー。
        """
        if self._peek() is None:
            raise LineError("'reg' needs a register list")
        self.set_only = True
        names, written, joints = self._list_items()
        token = self._peek()
        if token is not None:
            raise LineError(f"unexpected {token.text!r} after the register list")
        return _list_members(names, written, joints)

    def read(self):
        """コンマで区切ったオペランドを、行の終わりまで読む。

        Returns:
            Operands: オペランドの型。

        Raises:
            LineError: オペランドの形のエラー。
        """
        if self._peek() is not None:
            self._operand()
            while self._is(","):
                self.commas.append(len(self.parts))
                self._take()
                self.index += 1
                self._operand()
            token = self._peek()
            if token is not None:
                raise LineError(f"unexpected {token.text!r} after the operand")
        return Operands(tuple(self.parts), tuple(self.commas))

    def _operand(self):
        """1 つのオペランド: 項目を `:` でつないだもの（`d2:d1`、`(a0):(a1)`）と、続く `{…}`。"""
        self._item()
        while self._is(":"):
            self._take()
            self._item()
        if self._is("{"):
            self._braces()

    def _item(self):
        """オペランドの項目を 1 つ読む。

        Raises:
            LineError: 項目の無い所。
        """
        token = self._peek()
        if token is None or (token.kind == OP and token.text in (",", ":")):
            raise LineError("missing operand")
        if self._is("#"):
            self._take()
            if self.real is not None:
                self._real_slot()
                return
            if self._lone_string():
                # MPW のリテラル `pea #'Hello'`: エラーは、アドレスを書く所かを見てから出す
                # （仕様 8.8）。値は、行の段で計算するときに確かめる
                token = self._peek()
                self.pos += 1
                self.parts.append(Slot(IMMEDIATE, (token,), token.start))
                return
            self._expression(IMMEDIATE)
        elif self.iset.register(token) or self._list_name(token) is not None:
            self._register_list()
        elif self._is("-") and self._is("(", 1) and self.iset.register(self._peek(2)):
            self._take()
            self._parentheses()
        elif self._is("("):
            self._parentheses()
        else:
            self._expression(TARGET)

    # ----------------------------------------------------------------------
    # レジスター
    # ----------------------------------------------------------------------

    def _register_list(self):
        """レジスターか、`-` と `/` でつないだ並び（`d0-d7/a0`、`fpcr/fpsr`、`d2-d1`）。

        並びの欄なら、`reg` の名前も読み（仕様 8.5）、逆アセンブラの出す形の候補にそろえる。ほかの欄
        （2 つのデータレジスターの組 `d2-d1` など）は、書いたまま。
        """
        ways = self.lists.get(self.index)
        if ways is None:
            names = [self._register(append=False)]
            joints = []
            while self._is("-") or self._is("/"):
                joints.append(self.tokens[self.pos].text)
                self.pos += 1
                names.append(self._register(append=False))
            for i, name in enumerate(names):
                self.parts.append(joints[i - 1] + name if i else name)
            return
        names, written, joints = self._list_items()
        self.parts.append(Choice(_list_texts(names, written, joints, ways)))

    def _list_items(self):
        """並びの項目（レジスターか `reg` の名前）を、`-` と `/` でつないだ所まで読む。

        Returns:
            tuple[list, list[str], list[str]]: 項目（レジスターの名前か、組のレジスターのタプル）、
                書いたままの項目（エラーメッセージ）、項目の間の字（`-` か `/`）。

        Raises:
            LineError: レジスターでも `reg` の名前でもない項目。
        """
        names, written, joints = [], [], []
        self._list_item(names, written)
        while self._is("-") or self._is("/"):
            joints.append(self.tokens[self.pos].text)
            self.pos += 1
            self._list_item(names, written)
        return names, written, joints

    def _list_item(self, names, written):
        """並びの項目を 1 つ読んで足す。

        Args:
            names (list): 項目を足す並び。
            written (list[str]): 書いたままの項目を足す並び。

        Raises:
            LineError: レジスターでも `reg` の名前でもない。
        """
        token = self._peek()
        if self.iset.register(token) is None:
            registers = self._list_name(token)
            if registers is not None:
                self.pos += 1
                names.append(registers)
                written.append(token.text)
                after = self._peek()
                if after is not None and after.kind == DOT:
                    raise LineError(f"unexpected {after.text!r} after {token.text!r}")
                return
        written.append("" if token is None else token.text.lower())
        names.append(self._register(append=False))

    def _list_name(self, token):
        """並びの欄の `reg` の名前なら、その組のレジスター（仕様 8.5）。

        Args:
            token (Token | None): トークン。

        Returns:
            tuple[str, ...] | None: 組のレジスター。組の名前を読む所でなければ None。

        Raises:
            LineError: 定義の行より前で使った `reg` の名前など（`lists_of` のエラー）。
        """
        if self.lists_of is None or token is None or token.kind != NAME:
            return None
        if not self.set_only and self.index not in self.lists:
            return None
        return self.lists_of(token.text)

    def _register(self, append=True):
        """レジスターを 1 つ読む。

        Args:
            append (bool): 字に足すなら True。

        Returns:
            str: レジスターの名前（逆アセンブラの出す名前）。

        Raises:
            LineError: レジスターでない。
        """
        token = self._peek()
        name = self.iset.register(token)
        if name is None:
            found = "the end of the line" if token is None else repr(token.text)
            raise LineError(f"expected a register, found {found}")
        self.pos += 1
        if append:
            self.parts.append(name)
        token = self._peek()
        if token is not None and token.kind == DOT:
            raise LineError(f"unexpected {token.text!r} after the register {name!r}")
        return name

    # ----------------------------------------------------------------------
    # 括弧の形
    # ----------------------------------------------------------------------

    def _parentheses(self):
        """`(` で始まる形を読む。

        Raises:
            LineError: 形のエラー。
        """
        start = self.pos
        self.pos += 1
        if self._is("["):
            self._memory_indirect()
            return
        components = self._components(")")
        self._expect(")")
        if len(components) == 1 and isinstance(components[0], Slot):
            self._single_expression(start, components[0])
            return
        components = self._index_sizes(components)
        base = _base(components)
        if not any(isinstance(c, Slot) for c in components) and len(components) == 2:
            components = self._omitted_displacement(components, base)
        kind = RELATIVE if base in self.iset.relative_bases else DISPLACEMENT
        if len(components) == 2 and base in self.iset.address_bases:
            kind = ADDRESS
        self.parts.append("(")
        self._join(components, kind)
        self.parts.append(")")
        if (
            len(components) == 1
            and not isinstance(components[0], Slot)
            and self._is("+")
        ):
            self._take()

    def _single_expression(self, start, slot):
        """括弧の中が式 1 つだけの形: `(式).w`・`(式).l`、括弧で始まる式、またはエラー。

        Args:
            start (int): `(` の位置。
            slot (Slot): 括弧の中の式。

        Raises:
            LineError: 式だけを括弧で包んだアドレスのオペランドと、`.w`・`.l` でない字。
        """
        token = self._peek()
        if self._old_form_follows():
            # `(x+2)(a0)`: 括弧で包んだ式の変位の、古い形
            self._old_form(slot)
            return
        if token is not None and token.kind == DOT:
            if not token.follows(self.tokens[self.pos - 1]):
                raise LineError(f"write the size letter right after ')' ({token.text})")
            if token.text.lower() not in self.iset.absolute:
                raise LineError(
                    f"absolute addresses take {' or '.join(self.iset.absolute)},"
                    f" not {token.text!r}"
                )
            self.pos += 1
            size = token.text.lower()
            self.parts += ["(", Slot(ABSOLUTE, slot.tokens, slot.column, size)]
            self.parts.append(")" + token.text.lower())
            return
        if _continues(token):
            # `(1+2)*4` のように、括弧の外にも続く式
            self.pos = start
            self._expression(TARGET)
            return
        if self.recovery:
            # 逆アセンブル出力では、bd だけの形（仕様 4 章）
            self.parts += ["(", Slot(ADDRESS, slot.tokens, slot.column), ")"]
            return
        text = " ".join(t.text for t in slot.tokens)
        raise LineError(
            f"'({text})' is not read as a memory address; write {text} for a branch"
            f" target, or {' or '.join(f'({text}){s}' for s in self.iset.absolute)}"
            " for absolute addressing"
        )

    def _memory_indirect(self):
        """メモリー間接の形 `([…],…)` を読む（`(` と `[` の後ろから）。"""
        self.pos += 1
        inner = self._components("]")
        self._expect("]")
        outer = []
        while self._is(","):
            self._take(append=False)
            outer.append(self._component())
        self._expect(")")
        inner = self._index_sizes(inner)
        outer = self._index_sizes(outer, base_first=False)
        kind = RELATIVE if _base(inner) in self.iset.relative_bases else DISPLACEMENT
        self.parts.append("([")
        self._join(inner, kind)
        self.parts.append("]")
        for component in outer:
            self.parts.append(",")
            self._join([component], DISPLACEMENT)
        self.parts.append(")")

    def _components(self, close):
        """括弧の中の、コンマで区切った要素を読む。

        Args:
            close (str): 閉じる字（`)` か `]`）。

        Returns:
            list[str | Slot]: 要素（レジスターは字、式は欄。欄の種類は後で決める）。
        """
        components = []
        if self._is(close):
            return components
        components.append(self._component())
        while self._is(","):
            self.pos += 1
            components.append(self._component())
        return components

    def _component(self):
        """括弧の中の要素を 1 つ読む: レジスター、インデックス（`d0.w*2`）、式。

        Returns:
            str | Slot: レジスターとインデックスは字、式は欄（種類は仮）。

        Raises:
            LineError: インデックスの形のエラー。
        """
        token = self._peek()
        name = self.iset.register(token)
        if name is None:
            return self._slot(DISPLACEMENT)
        self.pos += 1
        size = self._peek()
        if size is not None and size.kind == DOT:
            if not size.follows(token):
                raise LineError(
                    f"write the size letter right after {name!r} ({size.text})"
                )
            self.pos += 1
            text = name + size.text.lower()
        elif self._is("*") and not self.recovery:
            # 字を省いたインデックス（仕様 8.4）
            text = f"{name}.{self.iset.default_index_size}"
        else:
            return name
        if self._is("*"):
            self.pos += 1
            scale = self._peek()
            if scale is None or scale.kind != NUMBER:
                raise LineError("write the index scale as a number (2, 4 or 8)")
            if scale.value == _LONG_SCALE and not self.recovery:
                raise LineError(
                    "remove '*1' from the index; it means the long form in"
                    " recovery files and the short form in other assemblers"
                )
            self.pos += 1
            text += f"*{scale.value}"
        return text

    def _index_sizes(self, components, base_first=True):
        """サイズ指定の無いインデックスレジスターに、既定の字を付ける（通常のソース。仕様 8.4）。

        字もスケールも無いレジスターのうち、最初のものはベース（`base_first` のとき）、ほかはインデックス。

        Args:
            components (list[str | Slot]): 括弧の中の要素。
            base_first (bool): 最初の字の無いレジスターをベースとするなら True。

        Returns:
            list[str | Slot]: インデックスに字を付けた要素。
        """
        if self.recovery:
            return components
        out, seen = [], not base_first
        for component in components:
            if isinstance(component, str) and "." not in component:
                if seen:
                    component = f"{component}.{self.iset.default_index_size}"
                seen = True
            out.append(component)
        return out

    def _omitted_displacement(self, components, base):
        """変位を省いた `(a0,d0.w)` を、変位 0 の形にする（通常のソース。仕様 8.4）。

        Args:
            components (list[str | Slot]): 括弧の中の要素（式の無い 2 つ）。
            base (str | None): ベースのレジスター。

        Returns:
            list[str | Slot]: 要素。

        Raises:
            LineError: プログラムカウンター相対の形で、アドレスを省いた。
        """
        if self.recovery or base is None or components[0] != base:
            return components
        if base in self.iset.address_bases:
            # `(zpc,d0.w*2)` は、ベースを抑えた形そのもの
            return components
        if "." not in components[1]:
            return components
        if base in self.iset.relative_bases:
            raise LineError(
                f"write the address before {base!r}: '(label,{base},{components[1]})'"
            )
        return ["0", *components]

    def _lone_string(self):
        """次が、文字定数だけのオペランドか（通常のソース）。

        Returns:
            bool: 文字定数の後ろが、行の終わりかコンマなら True。
        """
        token = self._peek()
        if self.recovery or token is None or token.kind != STRING:
            return False
        return self._peek(1) is None or self._is(",", 1)

    def _old_form_follows(self):
        """次が、古い形の括弧（`(` とレジスター）か。

        Returns:
            bool: そうなら True。
        """
        return self._is("(") and self.iset.register(self._peek(1)) is not None

    def _old_form(self, slot):
        """古い形 `式(a0)`・`式(a0,d0.w)` を、新しい形にそろえて読む（仕様 8.4）。

        プログラムカウンター相対の古い形も同じで、変位の式はアドレスの欄（RELATIVE）になる。

        Args:
            slot (Slot): 変位の式。

        Raises:
            LineError: 逆アセンブル出力と、形のエラー。
        """
        if self.recovery:
            raise LineError(
                "the form 'x(register)' is not read in recovery files;"
                " write '(x,register)'"
            )
        self.pos += 1
        components = self._components(")")
        self._expect(")")
        if any(isinstance(c, Slot) for c in components):
            raise LineError("write the displacement of 'x(register)' only before '('")
        components = self._index_sizes(components)
        base = _base(components)
        kind = RELATIVE if base in self.iset.relative_bases else DISPLACEMENT
        self.parts.append("(")
        self._join([slot, *components], kind)
        self.parts.append(")")

    def _join(self, components, kind):
        """要素をコンマでつないで字に足す。式の欄は `kind` の種類にする。

        通常のソースの、スケールを書かないインデックスは、短い形と長い形（`*1`）の候補にする（仕様 8.1）。

        Args:
            components (list[str | Slot]): 要素。
            kind (str): 式の欄の種類。
        """
        for i, component in enumerate(components):
            if i:
                self.parts.append(",")
            if isinstance(component, Slot):
                component = Slot(kind, component.tokens, component.column)
            elif not self.recovery and "." in component and "*" not in component:
                component = Widths((component, f"{component}*{_LONG_SCALE}"))
            self.parts.append(component)

    # ----------------------------------------------------------------------
    # 波括弧（ビットフィールドと k-factor）
    # ----------------------------------------------------------------------

    def _braces(self):
        """`{位置:幅}` か `{#k}` を読む。中は、レジスターか、前で定義した定数だけの式。"""
        self._take()
        self._brace_item()
        while self._is(":"):
            self._take()
            self._brace_item()
        self._expect("}")
        self.parts.append("}")

    def _brace_item(self):
        """波括弧の中の項目を 1 つ読む。"""
        if self._is("#"):
            self._take()
        if self.iset.register(self._peek()):
            self._register()
        else:
            self._expression(FIELD)

    # ----------------------------------------------------------------------
    # 式
    # ----------------------------------------------------------------------

    def _expression(self, kind):
        """式の欄を読み、字に足す。

        Args:
            kind (str): 欄の種類。

        Raises:
            LineError: 文字定数だけの分岐の行き先。古い形 `式(a0)`。
        """
        slot = self._slot(kind)
        if kind == TARGET and self._absolute_letter(slot):
            return
        if kind == TARGET and self._old_form_follows():
            # 古い形 `'A'(a0)` の文字定数は変位の欄なので、行き先のエラーより先に読む（仕様 6.7）
            self._old_form(slot)
            return
        if kind == TARGET and len(slot.tokens) == 1 and slot.tokens[0].kind == STRING:
            raise LineError(
                f"a string {slot.tokens[0].text} is not a branch target or a memory address"
            )
        self.parts.append(slot)

    def _real_slot(self):
        """浮動小数点の即値の欄を読み、字に足す（形だけを確かめる。仕様 9 章）。

        データの形の字を省いた命令（`real` が空）は、次の `,` までを欄にする。字が要るエラーは、
        サイズ指定を決めるときに出す。
        """
        start = self.pos
        if self.real:
            self.pos = field_end(self.tokens, start)
        else:
            self.pos = _next_comma(self.tokens, start)
        if self.pos == start:
            raise LineError("missing operand")
        tokens = tuple(self.tokens[start : self.pos])
        self.parts.append(Slot(IMMEDIATE, tokens, tokens[0].start, real=self.real))

    def _absolute_letter(self, slot):
        """かっこの無い `式.w`・`式.l` を、`(式).w`・`(式).l` として読む（通常のソース。仕様 8.4）。

        Args:
            slot (Slot): 式。

        Returns:
            bool: 読んだら True。式の後ろにサイズ指定が無ければ False。

        Raises:
            LineError: `.w`・`.l` でない字と、古い形の変位に付けた字。
        """
        token = self._peek()
        if self.recovery or token is None or token.kind != DOT:
            return False
        if not token.follows(self.tokens[self.pos - 1]):
            raise LineError(
                f"write the size letter right after the address ({token.text})"
            )
        letter = token.text.lower()
        if self._is("(", 1):
            raise LineError(
                f"a size letter cannot be put on the displacement of 'x(register)' ({token.text})"
            )
        if letter not in self.iset.absolute:
            raise LineError(
                f"absolute addresses take {' or '.join(self.iset.absolute)},"
                f" not {token.text!r}"
            )
        self.pos += 1
        self.parts += ["(", Slot(ABSOLUTE, slot.tokens, slot.column, letter)]
        self.parts.append(")" + letter)
        return True

    def _slot(self, kind):
        """式の範囲を読み、欄にする（値は計算しない。構文だけを確かめる）。

        Args:
            kind (str): 欄の種類。

        Returns:
            Slot: 欄。
        """
        start = self.pos
        _, end = evaluate_prefix(
            self.tokens, start, lambda name: _ANY_VALUE, read_through=True
        )
        self.pos = end
        tokens = tuple(self.tokens[start:end])
        for token in tokens:
            if self.iset.register(token):
                raise LineError(f"{token.text!r} is a register name, not a value")
        return Slot(kind, tokens, tokens[0].start)

    # ----------------------------------------------------------------------
    # 小さな道具
    # ----------------------------------------------------------------------

    def _peek(self, ahead=0):
        """先のトークン。

        Args:
            ahead (int): 次のトークンからいくつ先か。

        Returns:
            Token | None: トークン。行の終わりなら None。
        """
        if self.pos + ahead < len(self.tokens):
            return self.tokens[self.pos + ahead]
        return None

    def _is(self, text, ahead=0):
        """先のトークンが、その字の演算子か区切りか。

        Args:
            text (str): 字。
            ahead (int): 次のトークンからいくつ先か。

        Returns:
            bool: そうなら True。
        """
        token = self._peek(ahead)
        return token is not None and token.kind == OP and token.text == text

    def _take(self, append=True):
        """次のトークン（演算子か区切り）を読み、字に足す。

        Args:
            append (bool): 字に足すなら True。
        """
        if append:
            self.parts.append(self.tokens[self.pos].text)
        self.pos += 1

    def _expect(self, text):
        """次のトークンが、その字であることを確かめて読む。

        Args:
            text (str): 字。

        Raises:
            LineError: 違うトークンか、行の終わり。
        """
        if not self._is(text):
            token = self._peek()
            found = "the end of the line" if token is None else repr(token.text)
            raise LineError(f"expected {text!r}, found {found}")
        self.pos += 1


def _next_comma(tokens, start):
    """括弧の外の次の `,` の位置（無ければ終わり）。

    Args:
        tokens (Sequence[Token]): トークン。
        start (int): 探し始める位置。

    Returns:
        int: 位置。
    """
    depth = 0
    for i in range(start, len(tokens)):
        text = tokens[i].text
        if text == "," and depth == 0:
            return i
        depth += {"(": 1, ")": -1}.get(text, 0)
    return len(tokens)


def _list_texts(names, written, joints, ways):
    """レジスターリストを、逆アセンブラの出す形の候補にそろえる（仕様 4 章、8.5）。

    Args:
        names (list[str]): 書いたレジスターの名前（逆アセンブラの出す名前）。
        written (list[str]): 書いたままのレジスターの名前（エラーメッセージ。別名をそのまま出す）。
        joints (list[str]): 名前の間の字（`-` か `/`）。
        ways (list[tuple[str, ...]]): 並べ方（番号のレジスターの順、または制御レジスターの組の字）。

    Returns:
        tuple[str, ...]: 候補の字。

    Raises:
        LineError: 並びのエラー。
    """
    chosen = set(_list_members(names, written, joints))
    texts = []
    for way in ways:
        if any("/" in w for w in way):
            texts += [w for w in way if set(w.split("/")) == chosen]
        elif chosen <= set(way):
            texts.append(register_list(tuple(r for r in way if r in chosen)))
    if not texts and len(chosen) == 1:
        # 1 つだけなら並びでない（核が、書いた形で組み立てられるかを決める）
        texts = sorted(chosen)
    if not texts:
        listed = "/".join(sorted(chosen))
        raise LineError(f"the registers {listed!r} cannot be listed together here")
    return tuple(dict.fromkeys(texts))


def _list_members(names, written, joints):
    """並びの範囲と `reg` の名前を広げ、書いたレジスターリストにする。

    範囲は、同じ種類で番号の続くレジスターの、小さい番号から大きい番号へ（`d0-d3`）。範囲の端には
    レジスターだけを書ける。`reg` の名前は、その組のレジスターに広げてから、重なりを確かめる。

    Args:
        names (list[str | tuple[str, ...]]): 書いたレジスターの名前（逆アセンブラの出す名前）か、
            `reg` の名前の組のレジスター。
        written (list[str]): 書いたままの項目。
        joints (list[str]): 項目の間の字。

    Returns:
        tuple[str, ...]: レジスター（書いた順）。

    Raises:
        LineError: 範囲のエラーと、同じレジスターを 2 回書いたこと。
    """
    groups = [[0]]
    for i, joint in enumerate(joints, start=1):
        if joint == "-":
            groups[-1].append(i)
        else:
            groups.append([i])
    members = []
    for group in groups:
        shown = "-".join(written[i] for i in group)
        if len(group) > 2:
            raise LineError(f"the range {shown!r} has more than two ends")
        if len(group) == 2:
            if any(isinstance(names[i], tuple) for i in group):
                raise LineError(
                    f"the range {shown!r} has a register list name for one end;"
                    " write registers at both ends"
                )
            members += _range(names[group[0]], names[group[1]], shown)
        elif isinstance(names[group[0]], tuple):
            members += names[group[0]]
        else:
            members.append(names[group[0]])
    seen = set()
    for name in members:
        if name in seen:
            raise LineError(_twice(name, names, written))
        seen |= {name}
    return tuple(members)


def _twice(name, names, written):
    """同じレジスターを 2 回書いたエラーメッセージ。別名で書いていれば、両方の書き方を出す。

    Args:
        name (str): 2 回書いたレジスター（逆アセンブラの出す名前）。
        names (list[str]): 書いたレジスターの名前（逆アセンブラの出す名前）。
        written (list[str]): 書いたままのレジスターの名前。

    Returns:
        str: エラーメッセージ。
    """
    spellings = sorted({w for n, w in zip(names, written, strict=True) if n == name})
    if len(spellings) > 1:
        return f"{' and '.join(map(repr, spellings))} are the same register in the list"
    return f"{name!r} is written twice in the register list"


def _range(low, high, shown):
    """並びの範囲を広げる。

    Args:
        low (str): 始まりのレジスター。
        high (str): 終わりのレジスター。
        shown (str): 書いたままの範囲（エラーメッセージ）。

    Returns:
        list[str]: 範囲のレジスター。

    Raises:
        LineError: 番号の無いレジスター、種類をまたぐ範囲、両端が同じ範囲、逆向きの範囲。
    """
    a, b = _NUMBERED.match(low), _NUMBERED.match(high)
    if a is None or b is None:
        raise LineError(f"write {shown.replace('-', '/')!r} with '/', not '-'")
    if a.group(1) != b.group(1):
        raise LineError(f"the range {shown!r} crosses register kinds")
    first, last = int(a.group(2)), int(b.group(2))
    if first == last:
        raise LineError(f"the range {shown!r} has the same register at both ends")
    if first > last:
        raise LineError(f"the range {shown!r} runs backward")
    return [f"{a.group(1)}{n}" for n in range(first, last + 1)]


def _continues(token):
    """トークンが、括弧で包んだ式の後ろに続けられる 二項演算子か（`(1+2)*4` の `*`）。

    Args:
        token (Token | None): トークン。

    Returns:
        bool: 続けられるなら True。
    """
    if token is None:
        return False
    if token.kind == NAME:
        return token.text.upper() == _MOD
    return token.kind == OP and token.text not in _CLOSERS


def _base(components):
    """括弧の中の要素の、ベースのレジスター（最初の、インデックスでないレジスター）。

    Args:
        components (list[str | Slot]): 要素。

    Returns:
        str | None: レジスターの名前。無ければ None。
    """
    for component in components:
        if isinstance(component, str) and "." not in component:
            return component
    return None
