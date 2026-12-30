#!/usr/bin/env python3

"""行の段（通常のソース。仕様 3.1、3.7、3.9 の 3 段目、7 章）。

    読む 1 行 ──→ 行の中身（Row）

条件の段で読むと決まった行（と、効いた `end` の行）をトークンに分け、行の形を読み、
その行だけで分かるエラーを確かめる。

行の形:

    [ラベル:] [疑似命令 [オペランド]] [; コメント]
    名前 equ 式
    名前 reg リスト

読む疑似命令と、行の中身の種類:

    疑似命令                     種類       置くバイト
    （空行とコメント）            BLANK      無い
    lab:                         LABEL      無い（ラベルの値はその行のアドレス）
    org 式                       ORG        無い（次に置くアドレスを変える）
    dc.b 値,値,...               DC         値を並べる（.w・.l も）。文字列は字を並べる
    ds.w 個数                    DS         単位 × 個数の 0
    dcb.w 個数[,値]              DCB        値を個数だけ並べる（値を省けば 0）
    balign 数[,値]・even         ALIGN      アドレスが数の倍数になるまで値で埋める
    名前 equ 式                  EQU        無い（名前を定義する）
    名前 reg リスト              REG        無い（レジスターの組の名前を定義する）
    assert 式[,'文']             ASSERT     無い（式が 0 かを、最後のパスで確かめる）
    end                          END        無い（条件の段が、チャンクの残りを捨てる）
    命令[.サイズ] [オペランド]    INSTRUCTION 命令のワード（p68k._instructions）

この段で見るエラー（仕様 3.9 の 3 段目）:

* トークンのエラー（p68k._tokenizer）
* 行の形: ラベルの形と名前、ラベルを付けられない行、知らない疑似命令、サイズ指定、
  疑似命令の名前の後ろの空白、オペランドの形と式の構文
* 定数だけの所（`org`、`ds`・`dcb` の個数、`balign` の数と埋める値）の値: 前で定義した定数で
  ない名前、計算のエラー、負の個数、2 の累乗でない数、行の中の定数だけでアドレスの幅を超えるもの
* 印の無い値（数と、前で定義した定数だけの式）の範囲（`dc.b 300`）
* 名前の定義のエラー（p68k._symbols。名前にできない語、2 度目の定義、定数の `equ` の計算）
* 命令の行: オペランドの形（p68k._instructions）、印の無い行き先と絶対アドレスの範囲。
  欄の値に印が無く、行き先も プログラムカウンター相対も無い命令は、この段でワードにする（組み立てられないエラーも
  この段）

逆アセンブル出力（ヘッダー行のあるソース。仕様 4 章）では、読むのはラベル、`org`、`dc.b`・`dc.w`・
`dc.l`、命令だけ。値は数（前に符号 1 つまで）だけで、ラベルは逆アセンブラがラベルを出す欄
（分岐の行き先、絶対アドレス、プログラムカウンター相対、bd だけの形）にだけ書ける。式、文字列、
ほかの疑似命令はエラー。

印の付いた値（ラベルなどを引く式）は、最後のパスで計算する（p68k._assembly）。命令の長さは、
パスごとに伸ばす（p68k._assembly）。この段では、欄の値を仮に 0 にしてありうる長さを見積もり、
いちばん短いものから始める。
"""

from dataclasses import dataclass

from p68k._errors import LineError
from p68k._evaluator import Value, evaluate, evaluate_prefix
from p68k._floats import field_end, read_field, wrapped
from p68k._instructions import ADDRESSED, FIELD, LABELED, Form, cannot_assemble
from p68k._symbols import DIRECTIVES
from p68k._tokenizer import (
    AT,
    DOT,
    NAME,
    NUMBER,
    OP,
    STRING,
    marked_name_message,
    tokenize,
)

# --------------------------------------------------------------------------
# 行の中身の種類
# --------------------------------------------------------------------------

BLANK = "blank"
LABEL = "label"
ORG = "org"
DC = "dc"
DS = "ds"
DCB = "dcb"
ALIGN = "align"
EQU = "equ"
REG = "reg"
ASSERT = "assert"
END = "end"
INSTRUCTION = "instruction"

# 疑似命令の名前（小文字）から、行の中身の種類
_DIRECTIVES = {
    "org": ORG,
    "dc": DC,
    "ds": DS,
    "dcb": DCB,
    "balign": ALIGN,
    "even": ALIGN,
    "assert": ASSERT,
    "end": END,
}
# ラベルを付けられる行（バイトを置く行。仕様 3.1）
_LABELED = (DC, DS, DCB, INSTRUCTION)
# サイズ指定が要る疑似命令
_SIZED = (DC, DS, DCB)
# 逆アセンブル出力で、`dc` の値に名前を書ける幅（逆アセンブラが名前で出す 32 ビットの型。
# p68k._listing と同じ）
_NAMED_BITS = 32
# `even` は `balign 2`
_EVEN = "even"
_EVEN_BOUNDARY = 2
# 名前を先に書く疑似命令
_EQU = "equ"
# エラーメッセージで直し方を示すためだけの語
_ALIGN_WORD = "align"
_SET_WORD = "set"
_NAME_FIRST = (_EQU, REG, _SET_WORD)
_BYTE_BITS = 8
# 逆アセンブル出力で読む疑似命令（仕様 4 章）
_RECOVERY_DIRECTIVES = (ORG, DC)
# 通常のソースの機能の語（逆アセンブル出力ではエラー）
_WRITER_WORDS = frozenset(DIRECTIVES) | {_SET_WORD, _ALIGN_WORD}
_SIGNS = ("+", "-")


# --------------------------------------------------------------------------
# 行の中身
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    """`dc` の値の 1 つ（と、`dcb` の値）。

    Attributes:
        column (int): 行の中の始まりの位置（同じ行のエラーの順）。
        data (bytes | None): 置くバイト列。印の付いた値で、最後のパスまで決まらなければ None。
        tokens (tuple[Token, ...]): 値の式のトークン（data が None のとき、最後のパスに計算する）。
        pattern (bool): tokens が浮動小数点の欄の `bits(…)` の中なら True（値はビットパターンで、
            0 以上でサイズのビットの数に収まる。仕様 9 章）。
    """

    column: int
    data: bytes | None
    tokens: tuple = ()
    pattern: bool = False


@dataclass(frozen=True)
class Row:
    """読んだ 1 行の中身。

    Attributes:
        order (int): 行の順（チャンクをまたいで数える）。
        line (Line): 行。
        kind (str): 種類（BLANK、LABEL、ORG、DC、DS、DCB、ALIGN、EQU、REG、ASSERT、END、
            INSTRUCTION）。
        label (str | None): 行の頭のラベル。
        name (str | None): `equ`・`reg` で定義した名前。
        registers (tuple[str, ...]): `reg` の組のレジスター。
        address (int | None): `org` の新しいアドレス。
        size (str | None): サイズ指定（小文字）。
        unit (int): `dc`・`ds`・`dcb` の 1 つの値のバイト数。
        count (int): `ds`・`dcb` の個数。
        boundary (int): `balign` の数（バイト）。
        fill (int): `balign` の埋める値。
        items (tuple[Item, ...]): `dc` の値の並び。`dcb` は値 1 つ。`assert` は式 1 つ。
        message (bytes | None): `assert` の文。
        mnemonic (str | None): 命令の名前（サイズ指定を含む。小文字）。
        operands (Operands | None): 命令のオペランドの型。
        source (str | None): 書いた命令の字（エラーメッセージ）。
        data (bytes | None): 行の段でワードにした命令のワード。最後のパスでワードにするなら None。
        estimate (Form | None): 最後のパスでワードにする命令の、始めの長さの組。
    """

    order: int
    line: object
    kind: str
    label: str | None = None
    name: str | None = None
    registers: tuple = ()
    address: int | None = None
    size: str | None = None
    unit: int = 0
    count: int = 0
    boundary: int = 0
    fill: int = 0
    items: tuple = ()
    message: bytes | None = None
    mnemonic: str | None = None
    operands: object = None
    source: str | None = None
    data: bytes | None = None
    estimate: Form | None = None

    def length(self, address):
        """この行が置くバイトの数。

        Args:
            address (int): この行の頭のアドレス（`balign` の埋める数が決まる）。

        Returns:
            int: バイトの数。
        """
        if self.kind == DC:
            return sum(self.unit if i.data is None else len(i.data) for i in self.items)
        if self.kind in (DS, DCB):
            return self.unit * self.count
        if self.kind == ALIGN:
            return -address % self.boundary
        if self.kind == INSTRUCTION:
            return self.estimate.length if self.data is None else len(self.data)
        return 0


# --------------------------------------------------------------------------
# 行の段
# --------------------------------------------------------------------------


class RowReader:
    """読む行を、行の順に読む。

    Attributes:
        symbols (Symbols): 名前の表。ラベルと `equ` の名前を定義し、式の名前を引く。
        sizes (dict[str, tuple[int, int]]): サイズ指定から（ビットの数, ワードの数）（表の sizes）。
        address_bits (int): コアのアドレスの幅（ビット）。
        instructions (InstructionSet | None): コアの命令。None なら命令を読まない。
        recovery (bool): 逆アセンブル出力なら True。
    """

    def __init__(
        self,
        symbols,
        sizes,
        data_sizes,
        address_bits,
        instructions=None,
        recovery=False,
        float_formats=None,
    ):
        """行の段を始める。

        Args:
            symbols (Symbols): 名前の表。
            sizes (dict[str, tuple[int, int]]): サイズの表。
            data_sizes (Sequence[str]): `dc`・`dcb` が受けるサイズ指定（コアのファイルの
                `assembler` の節。ほかの字は、値が浮動小数点の数になるバージョンで意味が変わるので、
                それまではエラー。仕様 3.7）。
            address_bits (int): コアのアドレスの幅（ビット）。
            instructions (InstructionSet | None): コアの命令。
            recovery (bool): 逆アセンブル出力なら True。
            float_formats (dict[str, dict] | None): 字から浮動小数点の形式（コアのファイルの
                `assembler` の `float_formats`）。通常のソースの `dc` は、この字も受ける
                （仕様 9 章）。
        """
        self.symbols = symbols
        self.sizes = sizes
        self.data_sizes = tuple(data_sizes)
        self.address_bits = address_bits
        self.instructions = instructions
        self.recovery = recovery
        self.float_formats = dict(float_formats or {})
        # 逆アセンブル出力で、equ の行より後ろの行（org、ラベル、dc、命令）を読んだか
        self.body = False

    def is_instruction(self, lowered):
        """命令の名前か。

        Args:
            lowered (str): 小文字にした語。

        Returns:
            bool: 命令の名前なら True。
        """
        return self.instructions is not None and lowered in self.instructions.names

    def alias_target(self, lowered):
        """命令の別名なら、先の命令の名前（仕様 8.6）。

        Args:
            lowered (str): 小文字にした語。

        Returns:
            str | None: 先の命令の名前。別名でなければ None。
        """
        if self.instructions is None:
            return None
        return self.instructions.instruction_aliases.get(lowered)

    def read(self, order, line):
        """1 行を読む。

        Args:
            order (int): 行の順。
            line (Line): 行。

        Returns:
            Row: 行の中身。

        Raises:
            SourceError: この行のエラー（行の中の左から最初のもの）。前の `equ` のエラーで
                決まらない名前を引いたときは、その `equ` の行のエラー。
        """
        try:
            row = _Line(self, order, line, tokenize(line.text)).read()
        except LineError as error:
            raise error.located(line.source, line.number, line.text) from None
        if row.kind not in (BLANK, EQU):
            self.body = True
        return row

    @property
    def top(self):
        """コアのアドレスの幅で、いちばん大きいアドレス。"""
        return (1 << self.address_bits) - 1


class _Line:
    """1 行を、トークンの頭から読む。

    Attributes:
        reader (RowReader): 行の段。
        order (int): 行の順。
        line (Line): 行。
        tokens (list[Token]): トークン。
        pos (int): 次に読むトークンの位置。
        label (str | None): 読んだラベル。
    """

    def __init__(self, reader, order, line, tokens):
        """読む行を決める。

        Args:
            reader (RowReader): 行の段。
            order (int): 行の順。
            line (Line): 行。
            tokens (list[Token]): トークン。
        """
        self.reader = reader
        self.order = order
        self.line = line
        self.tokens = tokens
        self.pos = 0
        self.label = None

    def read(self):
        """行を読む。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: この行のエラー。
        """
        if not self.tokens:
            return self._row(BLANK)
        self._read_label()
        if self._at_end():
            return self._row(LABEL)
        if self._name_first():
            if self.reader.recovery:
                self._check_recovery_equ()
            return self._read_name_first()
        word = self.tokens[self.pos]
        if word.kind != NAME:
            raise LineError(f"expected a directive, not {word.text!r}")
        lowered = word.text.lower()
        target = self.reader.alias_target(lowered)
        if target is not None:
            if self.reader.recovery:
                raise LineError(
                    f"the instruction alias {lowered!r} is not read in recovery files;"
                    f" write {target!r}"
                )
            self.pos += 1
            return self._read_instruction(word, target)
        if self.reader.is_instruction(lowered):
            self.pos += 1
            return self._read_instruction(word, lowered)
        kind = _DIRECTIVES.get(lowered)
        if self.reader.recovery and kind not in _RECOVERY_DIRECTIVES:
            if lowered in _WRITER_WORDS:
                raise LineError(f"{lowered!r}: {_RECOVERY_MESSAGE}")
        if kind is None:
            self._unknown(word, lowered)
        self.pos += 1
        self._check_label(word, kind)
        size = self._read_size(word, kind)
        self._check_blank_after(word)
        return self._read_directive(word, lowered, kind, size)

    # ----------------------------------------------------------------------
    # ラベル
    # ----------------------------------------------------------------------

    def _read_label(self):
        """行の頭のラベル（`名前:`）を読み、定義する。

        Raises:
            LineError: ラベルの形と名前のエラー。
        """
        tokens = self.tokens
        if len(tokens) > 2 and tokens[1].kind == DOT and tokens[2].text == ":":
            raise LineError(
                f"a label name cannot contain '.' ({tokens[0].text}{tokens[1].text})"
            )
        if len(tokens) < 2 or tokens[1].text != ":":
            return
        first = tokens[0]
        if first.kind in (DOT, AT):
            raise LineError(_local_label_message(first.text, self.reader.recovery))
        if first.kind != NAME:
            raise LineError(f"a label must be a name, not {first.text!r}")
        if not tokens[1].follows(first):
            raise LineError(f"write the label and ':' together ('{first.text}:')")
        self.pos = 2
        if len(tokens) > 3 and tokens[3].text == ":" and tokens[2].kind == NAME:
            raise LineError("only one label can be put on a line")
        self.reader.symbols.define_label(first.text, self.order, self.line)
        self.label = first.text

    def _check_label(self, word, kind):
        """ラベルを付けられない行に、ラベルが無いか（仕様 3.1）。

        Args:
            word (Token): 疑似命令の名前。
            kind (str): 行の中身の種類。

        Raises:
            LineError: ラベルを付けられない行。
        """
        if self.label is not None and kind not in _LABELED:
            raise LineError(f"a label cannot be put on a line of {word.text.lower()!r}")

    # ----------------------------------------------------------------------
    # 疑似命令の名前
    # ----------------------------------------------------------------------

    def _unknown(self, word, lowered):
        """知らない語のエラー。

        Args:
            word (Token): 語。
            lowered (str): 小文字にした語。

        Raises:
            LineError: いつも。
        """
        if lowered == _ALIGN_WORD:
            raise LineError(
                "'align' is not available: write 'balign' with a byte count, or 'even'"
            )
        if lowered == _SET_WORD:
            raise LineError(_SET_MESSAGE)
        following = (
            self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else None
        )
        if following is not None and following.kind == NAME and self._known(following):
            raise LineError(f"a label needs ':' (write '{word.text}:')")
        raise LineError(f"unknown directive {word.text!r}")

    def _known(self, token):
        """知っている疑似命令か命令の名前か。

        Args:
            token (Token): 名前のトークン。

        Returns:
            bool: 知っていれば True。
        """
        lowered = token.text.lower()
        return (
            lowered in _DIRECTIVES
            or self.reader.is_instruction(lowered)
            or self.reader.alias_target(lowered) is not None
        )

    def _read_size(self, word, kind):
        """疑似命令の名前に続けて書いたサイズ指定を読む。

        Args:
            word (Token): 疑似命令の名前。
            kind (str): 行の中身の種類。

        Returns:
            str | None: サイズ指定（小文字）。

        Raises:
            LineError: 要るのに無い、付けられない、知らない字。
        """
        directive = word.text.lower()
        token = self.tokens[self.pos] if not self._at_end() else None
        if token is None or token.kind != DOT or not token.follows(word):
            if kind in _SIZED:
                raise LineError(f"{directive!r} needs a size letter")
            return None
        self.pos += 1
        letter = token.text[1:].lower()
        if kind not in _SIZED:
            raise LineError(f"{directive!r} takes no size letter")
        if letter not in self.reader.sizes:
            raise LineError(f"unknown size letter {token.text!r}")
        if kind in (DC, DCB) and letter not in self._data_letters(kind):
            later = (
                "not read in recovery files"
                if self.reader.recovery
                else ("not available")
            )
            *head, last = (f".{x}" for x in self._data_letters(kind))
            letters = f"{', '.join(head)} or {last}" if head else last
            raise LineError(
                f"'{directive}.{letter}' is {later}; {directive} takes {letters}"
            )
        return letter

    def _data_letters(self, kind):
        """`dc`・`dcb` が受けるサイズ指定。

        通常のソースの `dc` は、浮動小数点の形式の字（`.s`・`.d`・`.x`。仕様 9 章）も受ける。

        Args:
            kind (str): DC か DCB。

        Returns:
            tuple[str, ...]: サイズ指定。
        """
        letters = self.reader.data_sizes
        if kind == DC and not self.reader.recovery:
            letters += tuple(self.reader.float_formats)
        return letters

    def _check_blank_after(self, word):
        """疑似命令の名前（とサイズ指定）の後ろに、空白か行の終わりがあるか（仕様 3.3）。

        Args:
            word (Token): 疑似命令の名前。

        Raises:
            LineError: 空白を挟まずにオペランドを書いた。
        """
        if self._at_end():
            return
        token = self.tokens[self.pos]
        previous = self.tokens[self.pos - 1]
        if token.follows(previous):
            name = self.line.text[word.start : previous.end]
            raise LineError(f"put a blank between {name!r} and {token.text!r}")

    # ----------------------------------------------------------------------
    # 命令
    # ----------------------------------------------------------------------

    def _read_instruction(self, word, lowered):
        """命令の行を読む（仕様 8 章）。

        欄の値をこの行の段で計算する。印の無い値なら行き先と絶対アドレスの範囲を確かめ、
        欄に印の付いた値も行き先も プログラムカウンター相対も無ければ、ここでワードにする。そうでなければ、
        始めの長さの組を決める（仕様 6.5）: 印の無い値の欄は値で届くいちばん短い形、印の付いた値と
        行き先の欄は、仮の 0（命令のアドレスも 0）で届くいちばん短い形。

        Args:
            word (Token): 命令の名前。
            lowered (str): 小文字にした命令の名前。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: サイズ指定、オペランド、値のエラーと、組み立てられない命令。
        """
        instructions = self.reader.instructions
        letter = self._read_instruction_size(word)
        self._check_blank_after(word)
        lists_of = None
        if not self.reader.recovery:
            lists_of = self.reader.symbols.list_names(self.order, self.line)
        operands = instructions.read_operands(
            lowered + letter, self.tokens, self.pos, self.reader.recovery, lists_of
        )
        source = self.line.text[word.start : self.tokens[-1].end]
        if self.reader.recovery:
            mnemonic = lowered + letter
        else:
            # 通常のソース: サイズ指定と、別の命令への書き換え（仕様 8.2、8.3、8.6）
            mnemonic, operands = instructions.resolve(lowered, letter, operands, source)
        if self.reader.recovery:
            for slot in operands.slots:
                if slot.real is not None:
                    _check_recovery_real(slot.tokens)
                else:
                    _check_recovery_value(slot.tokens, slot.kind in LABELED)
        values = [self._slot_value(slot) for slot in operands.slots]
        for slot, value in zip(operands.slots, values, strict=True):
            if not value.unsettled:
                instructions.check_range(slot, value.number)
        numbers = [0 if v.unsettled else v.number for v in values]
        fields = {"mnemonic": mnemonic, "operands": operands, "source": source}
        settled = not any(v.unsettled for v in values)
        start = instructions.start(operands)
        if settled and not any(s.kind in ADDRESSED for s in operands.slots):
            data = instructions.encode(
                mnemonic, operands, numbers, 0, start, source, not self.reader.recovery
            )
            return self._row(INSTRUCTION, data=data, **fields)
        probe = [
            0 if slot.kind in ADDRESSED else number
            for slot, number in zip(operands.slots, numbers, strict=True)
        ]
        estimate = instructions.fit(mnemonic, operands, probe, 0, start)
        if estimate is None:
            lengths = instructions.lengths(mnemonic, operands, numbers)
            if not lengths:
                raise LineError(cannot_assemble(source))
            estimate = Form(start.levels, min(lengths))
        return self._row(INSTRUCTION, estimate=estimate, **fields)

    def _read_instruction_size(self, word):
        """命令の名前に続けて書いたサイズ指定を読む。

        Args:
            word (Token): 命令の名前。

        Returns:
            str: `.` とサイズ指定（小文字）。無ければ空。

        Raises:
            LineError: 空白を挟んだサイズ指定と、知らないサイズ指定。空白の後ろの `.` で始まる語が
                サイズ指定でなければ、オペランド（ローカルラベル）として読む。
        """
        if self._at_end() or self.tokens[self.pos].kind != DOT:
            return ""
        token = self.tokens[self.pos]
        letter = token.text[1:].lower()
        if not token.follows(word):
            if letter in self.reader.sizes:
                raise LineError(
                    f"write the size letter right after {word.text!r} ({token.text})"
                )
            return ""
        if letter not in self.reader.sizes:
            raise LineError(f"unknown size letter {token.text!r}")
        self.pos += 1
        return "." + letter

    def _slot_value(self, slot):
        """命令の欄の、行の段での値。

        ビットフィールドと k-factor の欄（FIELD）は、前で定義した定数だけ。ほかの欄は、
        引いた名前を覚え（名前の段で確かめる）、決まらない値は印の付いた値。

        浮動小数点の即値の欄（仕様 9 章）は、ビットパターンにする。`bits(…)` の中が印の付いた値なら、
        印の付いた 0（最後のパスに計算する）。

        Args:
            slot (Slot): 欄。

        Returns:
            Value: 値。
        """
        symbols = self.reader.symbols
        if slot.real:
            field = self._real_field(slot.tokens, slot.real)
            if field.pattern is None:
                return Value(0, unsettled=True)
            return Value(field.pattern)
        if slot.kind == FIELD:
            names = symbols.constant_names(self.order)
        else:
            names = symbols.field_names(self.order, self.line)
        value, _ = evaluate_prefix(list(slot.tokens), 0, names, read_through=True)
        return value

    # ----------------------------------------------------------------------
    # 疑似命令
    # ----------------------------------------------------------------------

    def _read_directive(self, word, lowered, kind, size):
        """疑似命令のオペランドを読む。

        Args:
            word (Token): 疑似命令の名前。
            lowered (str): 小文字にした疑似命令の名前。
            kind (str): 行の中身の種類。
            size (str | None): サイズ指定。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: オペランドのエラー。
        """
        if kind == ORG:
            tokens = self._whole(lowered)
            if self.reader.recovery:
                _check_recovery_value(tokens, labels=False)
            address = self._constant(tokens).number
            self._check_address(address)
            return self._row(ORG, address=address)
        if kind == END:
            self._nothing(lowered)
            return self._row(END)
        if kind == ALIGN:
            return self._read_align(lowered)
        if kind == ASSERT:
            return self._read_assert()
        unit = self.reader.sizes[size][0] // _BYTE_BITS
        if kind == DC:
            items = self._read_items(lowered, size)
            return self._row(DC, size=size, unit=unit, items=items)
        count = self._count(self._operand(lowered, last=kind == DS))
        self._check_area(count * unit)
        if kind == DS:
            return self._row(DS, size=size, unit=unit, count=count)
        item = Item(0, bytes(unit))
        if self._comma():
            item = self._read_value(lowered, size, allow_string=False)
        self._expect_end()
        return self._row(DCB, size=size, unit=unit, count=count, items=(item,))

    def _read_align(self, lowered):
        """`balign 数[,埋める値]` と `even` を読む。

        Args:
            lowered (str): 小文字にした疑似命令の名前。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: 数か埋める値のエラー。
        """
        if lowered == _EVEN:
            self._nothing(lowered)
            return self._row(ALIGN, boundary=_EVEN_BOUNDARY)
        boundary = self._constant(self._operand(lowered, last=False)).number
        if boundary < 1 or boundary & (boundary - 1):
            raise LineError(
                f"'balign' takes a power of two (1, 2, 4, ...), not {boundary}"
            )
        if boundary > self.reader.top + 1:
            raise LineError(
                f"'balign {boundary}' is larger than the address range"
                f" (0 to {_hex(self.reader.top)})"
            )
        fill = 0
        if self._comma():
            tokens = self._operand(lowered, last=True)
            _check_not_string(tokens)
            fill = self._constant(tokens).number
            _check_fits(fill, _BYTE_BITS, "the fill value")
        else:
            self._expect_end()
        return self._row(ALIGN, boundary=boundary, fill=fill)

    def _read_assert(self):
        """`assert 式[,'文']` を読む（仕様 7 章）。

        式は何でも書ける（前方の参照も）。印の無い値の計算のエラーは、この行のエラー。式が 0 かは、
        最後のパスでだけ確かめる。文は、引用符の文字列だけ（字の決まりは `dc` の文字列と同じ）。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: 式が無い、式のエラー、文の形のエラー。
        """
        if self._at_end() or self.tokens[self.pos].text == ",":
            raise LineError("'assert' needs the expression to check")
        start = self.pos
        names = self.reader.symbols.field_names(self.order, self.line)
        _, end = evaluate_prefix(self.tokens, start, names, read_through=True)
        self.pos = end
        if not self._ends_value(end):
            raise LineError(
                f"unexpected {self.tokens[end].text!r} after the expression"
            )
        item = Item(self.tokens[start].start, None, tuple(self.tokens[start:end]))
        message = None
        if self._comma():
            token = None if self._at_end() else self.tokens[self.pos]
            if token is None:
                raise LineError("the message is missing after ','")
            if token.kind != STRING or not self._ends_value(self.pos + 1):
                raise LineError(
                    "the message of 'assert' must be a quoted string only,"
                    " such as 'size is too large'"
                )
            if self.pos + 1 < len(self.tokens):
                raise LineError("'assert' takes one message")
            self.pos += 1
            message = token.value
        return self._row(ASSERT, items=(item,), message=message)

    def _read_items(self, lowered, size):
        """`dc` の値の並びを読む。

        Args:
            lowered (str): 小文字にした疑似命令の名前。
            size (str): サイズ指定。

        Returns:
            tuple[Item, ...]: 値の並び。

        Raises:
            LineError: 値の無い `dc`、空の値、値のエラー。
        """
        if self._at_end():
            raise LineError(f"'dc.{size}' needs at least one value")
        items = [self._read_value(lowered, size, allow_string=True)]
        while self._comma():
            items.append(self._read_value(lowered, size, allow_string=True))
        self._expect_end()
        return tuple(items)

    def _read_value(self, lowered, size, allow_string):
        """値を 1 つ読む（`dc` の値と、`dcb` の値）。

        引用符の文字列だけの値は、字を並べる（`dc` だけ。`dcb` はエラー）。ほかは式で、印の無い値なら
        すぐに範囲を確かめてバイト列にし、印の付いた値なら最後のパスに計算する。

        Args:
            lowered (str): 小文字にした疑似命令の名前（エラーメッセージ）。
            size (str): サイズ指定。
            allow_string (bool): 文字列だけの値を読むなら True。

        Returns:
            Item: 値。

        Raises:
            LineError: 空の値、文字列のエラー、式のエラー、範囲の外の値。
        """
        if self._at_end() or self.tokens[self.pos].text == ",":
            raise LineError("a value is missing")
        if size in self.reader.float_formats and allow_string:
            return self._read_real(size)
        token = self.tokens[self.pos]
        bits = self.reader.sizes[size][0]
        if self.reader.recovery:
            end = self.pos
            while not self._ends_value(end):
                end += 1
            # 逆アセンブラは、32 ビットの型の値を名前で出すことがある（仕様 4 章）
            _check_recovery_value(
                self.tokens[self.pos : end], labels=bits == _NAMED_BITS
            )
        if token.kind == STRING and self._ends_value(self.pos + 1):
            if not allow_string:
                _check_not_string([token])
            self.pos += 1
            return Item(token.start, _string_data(token, bits, size))
        start = self.pos
        names = self.reader.symbols.field_names(self.order, self.line)
        value, end = evaluate_prefix(self.tokens, start, names, read_through=True)
        self.pos = end
        if not self._ends_value(end):
            raise LineError(f"unexpected {self.tokens[end].text!r} after the value")
        if value.unsettled:
            return Item(token.start, None, tuple(self.tokens[start:end]))
        return Item(token.start, data_bytes(value.number, bits, f"{lowered}.{size}"))

    def _read_real(self, size):
        """`dc.s`・`dc.d`・`dc.x` の値を 1 つ読む（浮動小数点の欄。仕様 9 章）。

        Args:
            size (str): サイズ指定。

        Returns:
            Item: 値。`bits(…)` の中が印の付いた値なら、最後のパスに計算する。

        Raises:
            LineError: 欄の形と値のエラー。
        """
        start = self.pos
        self.pos = field_end(self.tokens, start)
        column = self.tokens[start].start
        field = self._real_field(self.tokens[start : self.pos], size)
        if field.pattern is None:
            return Item(column, None, field.tokens, pattern=True)
        unit = self.reader.sizes[size][0] // _BYTE_BITS
        return Item(column, field.pattern.to_bytes(unit, "big"))

    def _real_field(self, tokens, letter):
        """浮動小数点の欄の値（仕様 9 章）。

        `bits(…)` の中の名前は、欄の式と同じく引く（前方の参照も書ける）。欄に直に書いた名前は、
        前で定義した定数だけ（丸めと大きすぎるエラーが、いつもこの段で決まる）。

        Args:
            tokens (Sequence[Token]): 欄のトークン。
            letter (str): サイズ指定。

        Returns:
            Field: 値。
        """
        symbols = self.reader.symbols
        return read_field(
            tokens,
            letter,
            self.reader.sizes[letter][0],
            self.reader.float_formats,
            symbols.field_names(self.order, self.line),
            symbols.constant_names(self.order),
        )

    # ----------------------------------------------------------------------
    # 名前を先に書く疑似命令
    # ----------------------------------------------------------------------

    def _read_reg(self, name):
        """`名前 reg リスト` を読み、レジスターの組の名前を定義する（仕様 7 章、8.5）。

        名前を先に確かめる（行の左のエラーが先）。並びに書けるのは、レジスターと、前で定義した組の名前。

        Args:
            name (str): 定義する名前。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: 名前のエラー、並びのエラー。
        """
        symbols = self.reader.symbols
        symbols.check_new(name)
        if self.reader.instructions is None:
            raise LineError("'reg' needs the registers of a core")
        registers = self.reader.instructions.register_set(
            self.tokens, self.pos, symbols.defined_list
        )
        symbols.define_reg(name, registers, self.order, self.line)
        self.pos = len(self.tokens)
        return self._row(REG, name=name, registers=registers)

    def _name_first(self):
        """`名前 equ 式` の形か（`set`・`reg` も、エラーメッセージのために見分ける）。

        Returns:
            bool: その形なら True。
        """
        tokens = self.tokens[self.pos :]
        if len(tokens) < 2:
            return False
        second = tokens[1]
        if tokens[0].kind == NAME and second.kind == DOT and second.follows(tokens[0]):
            return len(tokens) > 2 and tokens[2].text.lower() in _NAME_FIRST
        return second.kind == NAME and second.text.lower() in _NAME_FIRST

    def _check_recovery_equ(self):
        """逆アセンブル出力の、名前を先に書く行の形（仕様 4 章）。

        読むのは `名前 equ 数` だけで、置けるのはヘッダー行の後ろ、最初の `org`・ラベル・`dc`・
        命令の行より前だけ（逆アセンブラが出す所）。

        Raises:
            LineError: `equ` でない、または置けない所の `equ`。
        """
        word = self.tokens[self.pos + 1].text.lower()
        if word != _EQU:
            raise LineError(f"{word!r}: {_RECOVERY_MESSAGE}")
        if self.reader.body:
            raise LineError(
                "in recovery files, 'equ' lines come before the first org, label,"
                " dc or instruction"
            )

    def _read_name_first(self):
        """`名前 equ 式` と `名前 reg リスト` を読み、名前を定義する。

        Returns:
            Row: 行の中身。

        Raises:
            LineError: 名前とオペランドのエラー。
        """
        first, second = self.tokens[self.pos], self.tokens[self.pos + 1]
        if second.kind == DOT:
            raise LineError(f"a name cannot contain '.' ({first.text}{second.text})")
        word = second.text.lower()
        if self.label is not None:
            raise LineError(f"a label cannot be put on a line of {word!r}")
        if first.kind in (DOT, AT):
            raise LineError(marked_name_message(first.text))
        if first.kind != NAME:
            raise LineError(
                f"expected a name before {second.text!r}, not {first.text!r}"
            )
        if word == _SET_WORD:
            raise LineError(_SET_MESSAGE)
        self.pos += 2
        if not self._at_end() and self.tokens[self.pos].kind == DOT:
            raise LineError(f"{word!r} takes no size letter")
        self._check_blank_after(second)
        if word == REG:
            return self._read_reg(first.text)
        tokens = self.tokens[self.pos :]
        if not tokens:
            raise LineError("'equ' needs a value")
        if self.reader.recovery:
            _check_recovery_value(tokens, labels=False)
        self.reader.symbols.define_equ(first.text, tokens, self.order, self.line)
        return self._row(EQU, name=first.text)

    # ----------------------------------------------------------------------
    # 定数だけの所
    # ----------------------------------------------------------------------

    def _constant(self, tokens):
        """定数だけの所の式を計算する（前で定義した定数だけを引く。仕様 6.8）。

        Args:
            tokens (list[Token]): 式のトークン。

        Returns:
            Value: 値（印は無い）。

        Raises:
            LineError: 前で定義した定数でない名前、式と計算のエラー。
            SourceError: 前の `equ` のエラーで決まらない名前（その `equ` の行のエラー）。
        """
        return evaluate(tokens, self.reader.symbols.constant_names(self.order))

    def _count(self, tokens):
        """`ds`・`dcb` の個数。

        Args:
            tokens (list[Token]): 式のトークン。

        Returns:
            int: 個数。

        Raises:
            LineError: 定数でない、負の数。
        """
        count = self._constant(tokens).number
        if count < 0:
            raise LineError(f"the count must not be negative, not {count}")
        return count

    def _check_address(self, address):
        """`org` のアドレスが、コアのアドレスの幅に入るか（仕様 3.7）。

        Args:
            address (int): アドレス。

        Raises:
            LineError: 入らない。
        """
        if not 0 <= address <= self.reader.top:
            raise LineError(
                f"the address {_hex(address)} is outside the address range"
                f" (0 to {_hex(self.reader.top)})"
            )

    def _check_area(self, length):
        """行の中の定数だけで、置く長さがアドレスの幅を超えないか（仕様 3.7）。

        Args:
            length (int): 置くバイトの数（`balign` は、埋めるかもしれないいちばん長い数）。

        Raises:
            LineError: 超える。
        """
        if length > self.reader.top + 1:
            raise LineError(
                f"{length} bytes do not fit in the address range"
                f" (0 to {_hex(self.reader.top)})"
            )

    # ----------------------------------------------------------------------
    # トークンを読む道具
    # ----------------------------------------------------------------------

    def _operand(self, lowered, last):
        """オペランドを 1 つ（次の `,` か行の終わりまで）取り出す。

        Args:
            lowered (str): 小文字にした疑似命令の名前（エラーメッセージ）。
            last (bool): 最後のオペランドなら True（後ろに `,` を書けない）。

        Returns:
            list[Token]: オペランドのトークン。

        Raises:
            LineError: オペランドが無い。
        """
        end = self.pos
        depth = 0
        while end < len(self.tokens):
            text = self.tokens[end].text
            if text == "," and depth == 0:
                break
            depth += {"(": 1, ")": -1}.get(text, 0)
            end += 1
        tokens = self.tokens[self.pos : end]
        if not tokens:
            raise LineError(f"{lowered!r} needs a value")
        self.pos = end
        if last:
            self._expect_end()
        return tokens

    def _whole(self, lowered):
        """オペランドを 1 つだけ取る疑似命令の、オペランドのトークン。

        Args:
            lowered (str): 小文字にした疑似命令の名前。

        Returns:
            list[Token]: 行の残りのトークン。

        Raises:
            LineError: オペランドが無い。
        """
        tokens = self.tokens[self.pos :]
        if not tokens:
            raise LineError(f"{lowered!r} needs a value")
        self.pos = len(self.tokens)
        return tokens

    def _nothing(self, lowered):
        """オペランドを取らない疑似命令の後ろに、何も無いか。

        Args:
            lowered (str): 小文字にした疑似命令の名前。

        Raises:
            LineError: 何か書いてある。
        """
        if not self._at_end():
            raise LineError(f"{lowered!r} takes no operand")

    def _comma(self):
        """次のトークンが `,` なら読み飛ばす。

        Returns:
            bool: `,` があれば True。
        """
        if not self._at_end() and self.tokens[self.pos].text == ",":
            self.pos += 1
            return True
        return False

    def _ends_value(self, pos):
        """`pos` で値が終わるか（`,` か行の終わり）。

        Args:
            pos (int): 位置。

        Returns:
            bool: 終わるなら True。
        """
        return pos >= len(self.tokens) or self.tokens[pos].text == ","

    def _expect_end(self):
        """行の終わりか。

        Raises:
            LineError: 後ろにトークンが残っている。
        """
        if not self._at_end():
            raise LineError(f"unexpected {self.tokens[self.pos].text!r}")

    def _at_end(self):
        """トークンを読み終えたか。

        Returns:
            bool: 読み終えたなら True。
        """
        return self.pos >= len(self.tokens)

    def _row(self, kind, **fields):
        """行の中身を作る。

        Args:
            kind (str): 種類。
            **fields: Row のほかの項目。

        Returns:
            Row: 行の中身。
        """
        return Row(self.order, self.line, kind, label=self.label, **fields)


# --------------------------------------------------------------------------
# 値をバイト列にする
# --------------------------------------------------------------------------

_RECOVERY_MESSAGE = (
    "recovery files (with the ';!p68k' header line) read only labels,"
    " 'name equ number', org, dc and instructions; write this in a writer file"
)


def _local_label_message(text, recovery):
    """ラベルの頭に `.` か `@` の付いた名前のエラーメッセージ。

    Args:
        text (str): 書いた名前。
        recovery (bool): 逆アセンブル出力なら True（いつまでも読まない。仕様 4 章）。

    Returns:
        str: エラーメッセージ。
    """
    if recovery and text[0] == ".":
        return f"local labels such as {text!r} are not read in recovery files"
    return marked_name_message(text)


def _check_recovery_value(tokens, labels):
    """逆アセンブル出力の値の形（仕様 4 章）: 数（前に符号 1 つまで）か、書ける欄ならラベル 1 つ。

    Args:
        tokens (Sequence[Token]): 値のトークン。
        labels (bool): ラベルを書ける欄なら True。

    Raises:
        LineError: 文字列、ラベルを書けない欄のラベル、式。
    """
    if len(tokens) == 1 and tokens[0].kind == NUMBER:
        return
    signed = len(tokens) == 2 and tokens[0].kind == OP and tokens[0].text in _SIGNS
    if signed and tokens[1].kind == NUMBER:
        return
    if len(tokens) == 1 and tokens[0].kind in (DOT, AT):
        raise LineError(_local_label_message(tokens[0].text, recovery=True))
    if len(tokens) == 1 and tokens[0].kind == NAME:
        if labels:
            return
        raise LineError(
            f"a name ({tokens[0].text}) cannot be written here in a recovery file;"
            " write a number, or write it in a writer file"
        )
    if any(t.kind == STRING for t in tokens):
        raise LineError(
            "strings are not read in recovery files; write the bytes as numbers"
        )
    raise LineError(
        "expressions are not read in recovery files; write a number"
        + (" or a label" if labels else "")
    )


def _check_recovery_real(tokens):
    """逆アセンブル出力の、浮動小数点の即値の形（仕様 4 章）: `bits(数)` だけ。

    Args:
        tokens (Sequence[Token]): 欄のトークン。

    Raises:
        LineError: `bits(…)` でない形と、中が数でない形。
    """
    inner = wrapped(tokens)
    if inner is None:
        raise LineError(
            "recovery files read floating-point immediates only in the form"
            " '#bits(0x…)'; disassemble the bytes again"
        )
    _check_recovery_value(inner, labels=False)


_SET_MESSAGE = (
    "'set' is not available: use 'equ' for a value given once;"
    " to change a value, build the lines in Python"
)


def data_bytes(value, bits, where):
    """値を、サイズ指定のバイト数で並べる（上位のバイトが先。仕様 3.8）。

    Args:
        value (int): 値。
        bits (int): ビットの数。
        where (str): 置く所（エラーメッセージ。`dc.b` など）。

    Returns:
        bytes: バイト列。

    Raises:
        LineError: 符号付きでも符号なしでも入らない。
    """
    _check_fits(value, bits, where)
    return (value & ((1 << bits) - 1)).to_bytes(bits // _BYTE_BITS, "big")


def _check_fits(value, bits, where):
    """値が、符号付きでも符号なしでも入る範囲か。

    Args:
        value (int): 値。
        bits (int): ビットの数。
        where (str): 置く所（エラーメッセージ）。

    Raises:
        LineError: 入らない。
    """
    low, high = -(1 << (bits - 1)), (1 << bits) - 1
    if not low <= value <= high:
        raise LineError(f"{value} does not fit in {where} ({low} to {high})")


def _string_data(token, bits, size):
    """文字列の値のバイト列（仕様 7.1）。

    Args:
        token (Token): 文字列のトークン。
        bits (int): 単位のビットの数。
        size (str): サイズ指定（エラーメッセージ）。

    Returns:
        bytes: バイト列。

    Raises:
        LineError: 字の数が単位で割り切れない。
    """
    data = token.value
    unit = bits // _BYTE_BITS
    if len(data) % unit:
        raise LineError(
            f"the string length {len(data)} is not a multiple of {unit} for dc.{size};"
            " write it with dc.b"
        )
    return data


def _check_not_string(tokens):
    """引用符の文字列だけの値でないか（`dcb` の値と `balign` の埋める値。仕様 7 章）。

    Args:
        tokens (list[Token]): 値のトークン。

    Raises:
        LineError: 文字列だけ。
    """
    if len(tokens) == 1 and tokens[0].kind == STRING:
        raise LineError(
            f"a string cannot be used here; write ({tokens[0].text}) for its value"
        )


def _hex(value):
    """アドレスを 16 進で書く（負の数は頭に `-`）。

    Args:
        value (int): 値。

    Returns:
        str: 字。
    """
    return f"-{-value:#x}" if value < 0 else f"{value:#x}"
