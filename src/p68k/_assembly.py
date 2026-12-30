#!/usr/bin/env python3

"""ソースを組み立てる（通常のソース。仕様 3.7、3.9、3.10、6.5、6.8）。

    行に分けた行 ──→ 歩み ──→ 名前の段 ──→ 最後のパス ──→ 行ごとの結果と、置いたバイト列

エラーの段（仕様 3.9）と、それを見る所:

    1  行に分ける段   p68k._lines（呼ぶ前に済ませる）
    2  条件の段       p68k._conditions ┐ 1 度の歩みで、行の順に進める。どちらのエラーも、見つけても
    3  行の段         p68k._rows       ┘ 止めずに覚え、歩みの後で、2 段目のエラー、無ければ 3 段目の
                                         最初のエラーを出す
    4  名前の段       p68k._symbols の check_names
    5  最後のパス       印の付いた値、アドレスの数（プログラムカウンター相対の欄）、命令をワードにすること、
                      最後のパスでも計算できない equ、assert、置く所（アドレスの幅、奇数のアドレス、
                      16 MiB、重ねて置くこと）

`reg` の名前を定義の行より前で使った形（仕様 8.5）は、使った行の、行の段のエラー。行の段で、後ろに
`名前 reg` の行（頭だけで集める）があればエラーにしておき、歩みの後で、読み飛ばす部分だけで定義した
名前のエラーを、名前の段の「定義の無い名前」に直す（p68k._symbols の settle_early）。

逆アセンブル出力（ヘッダー行のあるソース。仕様 4 章）には、条件の段が無い（条件の疑似命令も `end` も
`cpu` の行も、行の段でエラー）。アドレスの数（仕様 8.4）は確かめない（逆アセンブラは、範囲の外の
行き先を数で出す）。

最後のパスのエラーは、全部を集めてから、並べる行、もう一方の位置の行、行の中の位置の順で、
最初のものを出す（仕様 3.9）。

アセンブルのパス（仕様 6.5、6.8）: 疑似命令の長さは、書いた字と定数だけで決まる。命令の長さの組
（p68k._instructions の Form。長さを選ぶ所ごとの段と、長さ）は、行の段で決めた組から始め、パスごとに、
そのパスの値で届くいちばん短い組（どの所も今の段以上）まで伸ばす。縮めないので、パスはいつか終わる。
伸びなくなったら、最後のパスでワードにする:

    長さ ──→ アドレス ──→ 名前の値 ──→ 命令ごとに、届く長さ ──→ 伸びた？ ─ はい ─→（はじめへ）
                                                                 └ いいえ ─→ 最後のパス

そのパスで値が計算できない命令、仮の値（途中のパスで計算できなかった equ の 0）を引いた命令、
届く形が無い命令は、そのパスでは伸ばさない（最後のパスでも届かなければエラー）。パスごとに名前の値を
引くのは p68k._symbols の Pass。
"""

from dataclasses import dataclass

from p68k._conditions import (
    AFTER_END,
    CONDITION,
    CPU,
    END,
    FALSE_BRANCH,
    READ,
    Conditions,
    Status,
    register_list_names,
)
from p68k._errors import LineError, SourceError
from p68k._evaluator import Value, count_addresses, evaluate
from p68k._floats import pattern_of, read_field, wrapped
from p68k._instructions import RELATIVE, InstructionSet
from p68k._lines import RECOVERY
from p68k._rows import (
    ALIGN,
    ASSERT,
    BLANK,
    DC,
    DCB,
    DS,
    EQU,
    INSTRUCTION,
    LABEL,
    ORG,
    REG,
    RowReader,
    data_bytes,
)
from p68k._rows import END as END_ROW
from p68k._symbols import Symbols, reserved_words

# --------------------------------------------------------------------------
# 行ごとの結果の種類（仕様 3.10）
# --------------------------------------------------------------------------

HEADER = "header"
INSTRUCTION_LINE = "instruction"
BLANK_LINE = "blank"
LABEL_ONLY = "label"
ORIGIN = "org"
DATA = "data"
AREA = "area"
ALIGNMENT = "align"
DEFINITION = "definition"
CONDITION_LINE = "condition"
FALSE_LINE = "false_branch"
END_LINE = "end"
AFTER_END_LINE = "after_end"
CPU_LINE = "cpu"
REGISTER_LIST = "reg"
ASSERTION = "assert"

# 行の中身の種類から、結果の種類
_KINDS = {
    BLANK: BLANK_LINE,
    LABEL: LABEL_ONLY,
    ORG: ORIGIN,
    DC: DATA,
    DCB: DATA,
    DS: AREA,
    ALIGN: ALIGNMENT,
    EQU: DEFINITION,
    REG: REGISTER_LIST,
    ASSERT: ASSERTION,
    END_ROW: END_LINE,
    INSTRUCTION: INSTRUCTION_LINE,
}
# 条件の段の扱いから、結果の種類（読む行と end のほか）
_STATUS_KINDS = {
    CONDITION: CONDITION_LINE,
    FALSE_BRANCH: FALSE_LINE,
    AFTER_END: AFTER_END_LINE,
    CPU: CPU_LINE,
}
# 行ごとの辞書に入れる項目（種類ごとに決まった組。値の無い項目は None。仕様 3.10）
_PLACED = ("label", "address", "data")
_FIELDS = {
    HEADER: ("core",),
    INSTRUCTION_LINE: _PLACED,
    DATA: _PLACED,
    AREA: _PLACED,
    ALIGNMENT: _PLACED,
    LABEL_ONLY: ("label", "address"),
    ORIGIN: ("address",),
    DEFINITION: ("name", "value"),
    CONDITION_LINE: ("taken",),
    CPU_LINE: ("core",),
    REGISTER_LIST: ("name", "registers"),
    ASSERTION: (),
    BLANK_LINE: (),
    FALSE_LINE: (),
    END_LINE: (),
    AFTER_END_LINE: (),
}
# 出力の大きさの上限（仕様 3.7）
_OUTPUT_LIMIT = 1 << 24
_BYTE_VALUES = 1 << 8
# 最後のパスのエラーの、同じ行の中の順（値のエラーは、行の中の位置で、これらより後ろ）
_WIDTH_COLUMN = -4
_ODD_COLUMN = -3
_SIZE_COLUMN = -2
_OVERLAP_COLUMN = -1


@dataclass(frozen=True)
class Result:
    """1 行の結果（仕様 3.10）。

    Attributes:
        line (Line): 行。
        kind (str): 結果の種類。
        label (str | None): 行の頭のラベル。
        address (int | None): 行のアドレス（`org` は新しいアドレス、そろえは埋める前のアドレス）。
        data (bytes | None): 置いたバイト列。
        name (str | None): 定義した名前。
        value (int | None): 定義した名前の、最後のパスの値。
        registers (tuple[str, ...] | None): `reg` の組のレジスター（小文字。`sp` は `a7`）。
        taken (bool | None): 条件の疑似命令が開いた枝を採ったか。
        core (str | None): ヘッダー行と `cpu` の行のコア。
    """

    line: object
    kind: str
    label: str | None = None
    address: int | None = None
    data: bytes | None = None
    name: str | None = None
    value: int | None = None
    registers: tuple | None = None
    taken: bool | None = None
    core: str | None = None

    def as_dict(self):
        """使う側に渡す辞書にする（仕様 3.10）。

        どの行にも `source`・`line`・`text`・`kind` を入れ、ほかは種類ごとに決まった項目を
        入れる（値が無ければ None。ラベルの無い命令の行の `label` など）。

        Returns:
            dict: 1 行の結果。
                例: `{"source": "main.asm", "line": 2, "text": "start: dc.w 1",
                "kind": "data", "label": "start", "address": 4096, "data": b"\x00\x01"}`
        """
        result = {
            "source": self.line.source,
            "line": self.line.number,
            "text": self.line.text,
            "kind": self.kind,
        }
        for field in _FIELDS[self.kind]:
            result[field] = getattr(self, field)
        return result


@dataclass(frozen=True)
class Program:
    """組み立てた結果。

    Attributes:
        results (tuple[Result, ...]): 行ごとの結果（書いた行の順）。
    """

    results: tuple

    def image(self, fill):
        """置いたバイト列を、隙間を `fill` で埋めて 1 つにする（仕様 3.7）。

        Args:
            fill (int): 隙間を埋めるバイトの値。

        Returns:
            tuple[int, bytes]: 始まりのアドレスとバイト列。バイトを置かなければ `(0, b"")`。
        """
        pieces = sorted((r.address, r.data) for r in self.results if r.data)
        if not pieces:
            return 0, b""
        start = pieces[0][0]
        image = bytearray()
        for address, data in pieces:
            image += bytes([fill]) * (address - start - len(image)) + data
        return start, bytes(image)


def assemble_lines(lines, core, cpu=None, make_core=None):
    """行に分けたソースを組み立てる。

    通常のソースにエラーの無い `cpu` の行があれば、その行の後ろはそのコアで組み立てる
    （仕様 10 章。`cpu` の行より前には、コアに依る行は置けない）。

    Args:
        lines (Lines): 行に分ける段（p68k._lines）の結果。
        core (Core): 始めのコア（ヘッダー行のコア、`cpu` 引数のコア、無ければ既定のコア）。
        cpu (str | None): `cpu` 引数（`cpu` の行との食い違いを確かめる）。
        make_core (Callable[[str], Core] | None): コアの名前からコアを作る。None なら、
            `cpu` の行には始めのコアだけを書ける。

    Returns:
        Program: 組み立てた結果。

    Raises:
        SourceError: ソースのエラー（段の順で最初のもの）。
    """
    return _Assembly(lines, core, cpu, make_core).run()


# --------------------------------------------------------------------------
# 組み立て
# --------------------------------------------------------------------------


class _Assembly:
    """1 つのソースの組み立て。

    Attributes:
        lines (Lines): 行に分けた結果。
        core (Core): コア（`cpu` の行の後ろでは、そのコア）。
        instructions (InstructionSet): コアの命令。
        symbols (Symbols): 名前の表。
        top (int): コアのアドレスの幅で、いちばん大きいアドレス。
        recovery (bool): 逆アセンブル出力なら True。
        cpu (str | None): `cpu` 引数。
    """

    def __init__(self, lines, core, cpu, make_core):
        """組み立てを始める。

        Args:
            lines (Lines): 行に分けた結果。
            core (Core): 始めのコア。
            cpu (str | None): `cpu` 引数。
            make_core (Callable[[str], Core] | None): コアの名前からコアを作る。
        """
        self.lines = lines
        self.cpu = cpu
        self.recovery = lines.kind == RECOVERY
        # コアの名前から (コア, 命令)。cpu の行の名前の確かめ直しと、切り替えで使う
        self._cores = {core.name: (core, InstructionSet(core))}
        self._make_core = make_core
        reg_names = frozenset()
        if not self.recovery:
            reg_names = register_list_names(line.text for line in lines.lines)
        self.symbols = Symbols(self._reserved_for(core.name), reg_names)
        self._use_core(core.name)

    def _core(self, name):
        """コアの名前から、コアとその命令を引く（作ったものは覚える）。

        Args:
            name (str): コアの名前。

        Returns:
            tuple[Core, InstructionSet]: コアとその命令。
        """
        if name not in self._cores:
            core = self._make_core(name)
            self._cores[name] = (core, InstructionSet(core))
        return self._cores[name]

    def _reserved_for(self, name):
        """コアの名前にできない語（命令とレジスターの名前、命令の別名、疑似命令、演算子。仕様 5.2）。

        Args:
            name (str): コアの名前。

        Returns:
            dict[str, str]: 名前にできない語。
        """
        instructions = self._core(name)[1]
        return reserved_words(
            instructions.names, instructions.registers, instructions.instruction_aliases
        )

    def _use_core(self, name):
        """この後ろの行を組み立てるコアにする。

        Args:
            name (str): コアの名前。
        """
        self.core, self.instructions = self._core(name)
        self.symbols.reserved = self._reserved_for(name)
        self.top = (1 << self.core.address_bits) - 1

    def _reader(self):
        """今のコアで、行の段を始める。

        Returns:
            RowReader: 行の段。
        """
        return RowReader(
            self.symbols,
            self.core.tables["sizes"],
            self.core.tables["assembler"]["data_sizes"],
            self.core.address_bits,
            self.instructions,
            self.recovery,
            self.core.tables["assembler"]["float_formats"],
        )

    def _cpu_names(self):
        """`cpu` の行に書けるコアの名前。

        Returns:
            list[str]: コアの名前。`make_core` が無ければ、始めのコアだけ。
        """
        if self._make_core is None:
            return list(self._cores)
        return list(self.core.tables["cores"])

    def run(self):
        """段の順に組み立てる。

        Returns:
            Program: 組み立てた結果。

        Raises:
            SourceError: 最初のエラー。
        """
        statuses, rows = self._walk()
        self.symbols.check_names()
        lengths = self._grow(rows)
        addresses = _addresses(rows, lengths)
        current = self.symbols.start_pass(addresses, final=True)
        data = self._final_pass(rows, addresses, lengths, current)
        return Program(tuple(self._results(statuses, rows, addresses, data, current)))

    # ----------------------------------------------------------------------
    # 2 段目と 3 段目: 歩み
    # ----------------------------------------------------------------------

    def _walk(self):
        """行の順に、条件の段と行の段を進める。

        Returns:
            tuple[list[Status], dict[int, Row]]: 行ごとの条件の段の扱いと、読んだ行の中身
                （行の順から）。

        Raises:
            SourceError: 条件の段のエラー、無ければ行の段の最初のエラー。
        """
        conditions = None
        if not self.recovery:
            conditions = Conditions(
                self.symbols,
                self.symbols.reserved,
                self._cpu_names(),
                self.cpu,
                self._reserved_for,
            )
        reader = self._reader()
        statuses, rows, errors = [], {}, {}
        for order, line in enumerate(self.lines.lines):
            if conditions is None:
                status = Status(READ)
            else:
                status = conditions.step(order, line)
            statuses.append(status)
            if status.core is not None:
                # エラーの無い cpu の行。前に読んだのは equ の行だけ（仕様 10 章）
                self._use_core(status.core)
                reader = self._reader()
            if status.kind not in (READ, END):
                continue
            try:
                rows[order] = reader.read(order, line)
            except SourceError as error:
                errors[order] = error
        if conditions is not None:
            conditions.finish()
        self.symbols.settle_early(errors)
        if errors:
            raise errors[min(errors)]
        return statuses, rows

    # ----------------------------------------------------------------------
    # パス: 命令の長さを伸ばす
    # ----------------------------------------------------------------------

    def _grow(self, rows):
        """命令の長さを、伸びなくなるまでパスごとに伸ばす（仕様 6.5、6.8）。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。

        Returns:
            dict[int, Form]: 行の順から、最後のパスでワードにする命令の長さの組。
        """
        lengths = {
            order: row.estimate
            for order, row in rows.items()
            if row.kind == INSTRUCTION and row.data is None
        }
        grown = bool(lengths)
        while grown:
            grown = False
            addresses = _addresses(rows, lengths)
            current = self.symbols.start_pass(addresses, final=False)
            for order, form in lengths.items():
                row = rows[order]
                try:
                    values = self._slot_values(row, current)
                except (LineError, SourceError, _Provisional):
                    continue
                fit = self.instructions.fit(
                    row.mnemonic,
                    row.operands,
                    [v.number for v in values],
                    addresses[order],
                    form,
                    [v.unsettled for v in values],
                )
                if fit is not None and fit != form:
                    lengths[order] = fit
                    grown = True
        return lengths

    def _slot_values(self, row, current):
        """命令の欄の、そのパスの値。

        Args:
            row (Row): 命令の行。
            current (Pass): そのパスの名前の値。

        Returns:
            list[Value]: 欄の値（印も持つ）。

        Raises:
            LineError: 計算できない値（その欄の位置を、エラーの属性 column に持つ）。
            SourceError: 最後のパスでも計算できない equ を引いた。
            _Provisional: 途中のパスの仮の値を引いた（そのパスでは伸ばさない。仕様 6.5）。
        """
        values = []
        names = current.names(row.order)
        for slot in row.operands.slots:
            try:
                value, used = _slot_value(slot, names, self.core)
            except LineError as error:
                error.column = slot.column
                raise
            if any(current.provisional(name) for name in used):
                raise _Provisional
            values.append(value)
        return values

    # ----------------------------------------------------------------------
    # 5 段目: 最後のパス
    # ----------------------------------------------------------------------

    def _final_pass(self, rows, addresses, lengths, current):
        """最後のパス。値を計算してバイト列にし、置く所を確かめる。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の順から、行の頭のアドレス。
            lengths (dict[int, Form]): 最後のパスでワードにする命令の長さの組。
            current (Pass): 最後のパスの名前の値。

        Returns:
            dict[int, bytes]: 行の順から、置いたバイト列（バイトを置く行だけ）。

        Raises:
            SourceError: 最後のパスのエラー（並べる行の順で最初のもの）。
        """
        errors = [((order, -1, 0), error) for order, error in current.failed_equs()]
        # 行の順から、(くり返すバイト列, くり返す数)。大きすぎる `ds`・`dcb` のバイト列を作らずに
        # 断れるように、つなげるのは、置く所と大きさを確かめた後
        pieces = {}
        for order, row in rows.items():
            if row.kind in (DC, DCB):
                times = row.count if row.kind == DCB else 1
                pieces[order] = self._values(row, current, errors), times
            elif row.kind == DS:
                pieces[order] = bytes(1), row.length(addresses[order])
            elif row.kind == ALIGN:
                fill = bytes([row.fill % _BYTE_VALUES])
                pieces[order] = fill, row.length(addresses[order])
            elif row.kind == INSTRUCTION:
                words = self._instruction(
                    row, addresses[order], lengths, current, errors
                )
                pieces[order] = words, 1
            elif row.kind == ASSERT:
                self._assert(row, current, errors)
        sizes = {order: len(piece) * times for order, (piece, times) in pieces.items()}
        errors += self._width_errors(rows, addresses, sizes)
        if not self.recovery:
            errors += self._odd_errors(rows, addresses)
        errors += self._size_errors(rows, addresses, sizes)
        errors += self._overlap_errors(rows, addresses, sizes)
        if errors:
            raise min(errors, key=lambda e: e[0])[1]
        return {order: piece * times for order, (piece, times) in pieces.items()}

    def _values(self, row, current, errors):
        """`dc`・`dcb` の値を、最後のパスの名前の値で計算してバイト列にする。

        Args:
            row (Row): 行の中身。
            current (Pass): 最後のパスの名前の値。
            errors (list): エラーを足す並び（(並べる鍵, エラー)）。

        Returns:
            bytes: バイト列（`dcb` は、くり返す 1 つ分）。
        """
        bits = self.core.tables["sizes"][row.size][0]
        data = bytearray()
        for item in row.items:
            if item.data is not None:
                data += item.data
                continue
            try:
                value = evaluate(item.tokens, current.names(row.order))
                if item.pattern:
                    number = pattern_of(value.number, bits)
                    data += number.to_bytes(row.unit, "big")
                else:
                    data += data_bytes(value.number, bits, f"{row.kind}.{row.size}")
            except LineError as error:
                line = row.line
                located = error.located(line.source, line.number, line.text)
                errors.append(((row.order, -1, item.column), located))
                data += bytes(row.unit)
            except SourceError:
                # 最後のパスでも計算できない equ を引いた。エラーは、その equ の行に出す
                data += bytes(row.unit)
        return bytes(data)

    @staticmethod
    def _assert(row, current, errors):
        """`assert` の式を、最後のパスの名前の値で確かめる（仕様 7 章）。

        Args:
            row (Row): 行の中身。
            current (Pass): 最後のパスの名前の値。
            errors (list): エラーを足す並び（(並べる鍵, エラー)）。
        """
        item = row.items[0]
        line = row.line
        try:
            value = evaluate(item.tokens, current.names(row.order))
        except LineError as error:
            located = error.located(line.source, line.number, line.text)
            errors.append(((row.order, -1, item.column), located))
            return
        except SourceError:
            # 最後のパスでも計算できない equ を引いた。エラーは、その equ の行に出す
            return
        if value.number == 0:
            text = "assertion failed"
            if row.message is not None:
                text += f": {_message_text(row.message)}"
            errors.append(((row.order, -1, item.column), line.error(text)))

    def _instruction(self, row, address, lengths, current, errors):
        """命令を、最後のパスの値でワードにする。

        同じ欄のエラーは、アドレスの数、値の範囲、組み立てられるか（奇数の行き先と、届くか）の
        順に確かめる（仕様 3.9）。

        Args:
            row (Row): 命令の行。
            address (int): 命令のアドレス。
            lengths (dict[int, Form]): 最後のパスでワードにする命令の長さの組。
            current (Pass): 最後のパスの名前の値。
            errors (list): エラーを足す並び（(並べる鍵, エラー)）。

        Returns:
            bytes: ワード。エラーなら、長さだけの 0。
        """
        if row.data is not None:
            # 行の段でワードにした命令（印の無い値だけの欄）も、行き先は最後のパスで確かめる
            numbers = [v.number for v in self._slot_values(row, current)]
            if self._odd_destination(row, numbers, errors):
                return bytes(len(row.data))
            return row.data
        form = lengths[row.order]
        blank = bytes(form.length)
        try:
            values = self._slot_values(row, current)
        except LineError as error:
            errors.append(((row.order, -1, error.column), self._located(row, error)))
            return blank
        except SourceError:
            # 最後のパスでも計算できない equ を引いた。エラーは、その equ の行に出す
            return blank
        numbers = [v.number for v in values]
        for slot, number in zip(row.operands.slots, numbers, strict=True):
            try:
                self._check_slot(slot, number, current)
            except LineError as error:
                errors.append(((row.order, -1, slot.column), self._located(row, error)))
                return blank
        if self._odd_destination(row, numbers, errors):
            return blank
        try:
            data = self.instructions.encode(
                row.mnemonic,
                row.operands,
                numbers,
                address,
                form,
                row.source,
                not self.recovery,
                [v.unsettled for v in values],
            )
        except LineError as error:
            errors.append(((row.order, -1, 0), self._located(row, error)))
            return blank
        if len(data) != form.length:
            # 伸びなくなった後は、今の組から届くいちばん短い語が、今の長さになる
            raise AssertionError((row.source, len(data), form))
        return data

    def _odd_destination(self, row, numbers, errors):
        """通常のソースで、流れを変える命令の行き先が奇数なら、エラーを足す（仕様 11 章）。

        Args:
            row (Row): 命令の行。
            numbers (list[int]): 欄の最後のパスの値。
            errors (list): エラーを足す並び（(並べる鍵, エラー)）。

        Returns:
            bool: エラーを足したら True。
        """
        if self.recovery:
            return False
        for slot, number in zip(row.operands.slots, numbers, strict=True):
            try:
                self.instructions.check_destination(row.mnemonic, slot, number)
            except LineError as error:
                errors.append(((row.order, -1, slot.column), self._located(row, error)))
                return True
        return False

    def _check_slot(self, slot, number, current):
        """最後のパスで、欄のアドレスの数と値の範囲を確かめる。

        Args:
            slot (Slot): 欄。
            number (int): 最後のパスの値。
            current (Pass): 最後のパスの名前の値。

        Raises:
            LineError: アドレスの数が 1 でない プログラムカウンター相対の欄、範囲の外の値。
        """
        if slot.kind == RELATIVE and not self.recovery:
            count = count_addresses(list(slot.tokens), current.address_count)
            if count != 1:
                raise LineError(
                    "a program-counter relative address must use exactly one"
                    " address (a label or '*'); for a fixed number, use absolute"
                    " addressing"
                )
        self.instructions.check_range(slot, number)

    @staticmethod
    def _located(row, error):
        """エラーに、行の位置を付ける。

        Args:
            row (Row): 行。
            error (LineError): エラー。

        Returns:
            SourceError: 位置の付いたエラー。
        """
        line = row.line
        return error.located(line.source, line.number, line.text)

    def _width_errors(self, rows, addresses, sizes):
        """置いたバイトとラベルの値が、コアのアドレスの幅に入るか（仕様 3.7）。

        長さ 0 の行（`ds.w 0` など）も、置く場所が幅を超えていればエラー。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の頭のアドレス。
            sizes (dict[int, int]): 置くバイトの数（バイトを置く行だけ）。

        Returns:
            list: (並べる鍵, エラー) の並び。
        """
        errors = []
        for order, row in rows.items():
            start = addresses[order]
            length = sizes.get(order, 0)
            reason = None
            if row.label is not None and start > self.top:
                reason = f"the label {row.label!r} is at {start:#x}"
            elif length and start + length - 1 > self.top:
                reason = f"bytes are placed up to {start + length - 1:#x}"
            elif order in sizes and start > self.top:
                reason = f"the line is placed at {start:#x}"
            if reason is not None:
                error = row.line.error(
                    f"{reason}, outside the address range (0 to {self.top:#x})"
                )
                errors.append(((order, -1, _WIDTH_COLUMN), error))
        return errors

    @staticmethod
    def _odd_errors(rows, addresses):
        """通常のソースで、バイトより大きい行を奇数のアドレスに置いていないか（仕様 11 章）。

        命令と、1 つの値が 2 バイト以上の `dc`・`dcb`・`ds` を見る。置くバイトが無くても
        （`ds.w 0`、`dcb.w 0,1`）エラー。`dc.b`・`dcb.b`・`ds.b`、`org`、ラベルは見ない。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の頭のアドレス。

        Returns:
            list: (並べる鍵, エラー) の並び。
        """
        errors = []
        for order, row in rows.items():
            if row.kind == INSTRUCTION:
                what = "the instruction"
            elif row.kind in (DC, DCB, DS) and row.unit > 1:
                what = f"'{row.kind}.{row.size}'"
            else:
                continue
            address = addresses[order]
            if address % 2:
                error = row.line.error(
                    f"{what} cannot be placed at the odd address {address:#x};"
                    " put 'even' or 'balign 2' before it"
                )
                errors.append(((order, -1, _ODD_COLUMN), error))
        return errors

    def _size_errors(self, rows, addresses, sizes):
        """出力が 16 MiB を超えないか（仕様 3.7）。

        エラーは、いちばん低いアドレスに置いた行と、いちばん高いアドレスに置いた行の両方を示し、
        後ろの行で並べる。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の頭のアドレス。
            sizes (dict[int, int]): 置くバイトの数（バイトを置く行だけ）。

        Returns:
            list: (並べる鍵, エラー) の並び。
        """
        spans = _spans(addresses, sizes)
        if not spans:
            return []
        low = min(start for start, _, _ in spans)
        high = max(end for _, end, _ in spans)
        if high - low <= _OUTPUT_LIMIT:
            return []
        lows = [order for start, _, order in spans if start == low]
        highs = [order for _, end, order in spans if end == high]
        later, other = min((max(a, b), min(a, b)) for a in lows for b in highs)
        related = [] if later == other else [rows[other].line.place()]
        error = rows[later].line.error(
            f"the output from {low:#x} to {high - 1:#x} is larger than 16 MiB",
            related=related,
        )
        return [((later, other if related else -1, _SIZE_COLUMN), error)]

    def _overlap_errors(self, rows, addresses, sizes):
        """前に置いたバイトと同じアドレスに置いていないか（仕様 3.7）。

        アドレスの順に並べ、重なる組を全部挙げる。エラーは後ろの行に出し、前に置いた行を示す。

        Args:
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の頭のアドレス。
            sizes (dict[int, int]): 置くバイトの数（バイトを置く行だけ）。

        Returns:
            list: (並べる鍵, エラー) の並び。
        """
        errors = []
        active = []
        for start, end, order in sorted(_spans(addresses, sizes)):
            active = [(e, o) for e, o in active if e > start]
            for _, other in active:
                later, earlier = max(order, other), min(order, other)
                error = rows[later].line.error(
                    "these bytes overlap bytes placed by another line",
                    related=[rows[earlier].line.place()],
                )
                errors.append(((later, earlier, _OVERLAP_COLUMN), error))
            active.append((end, order))
        return errors

    # ----------------------------------------------------------------------
    # 行ごとの結果
    # ----------------------------------------------------------------------

    def _results(self, statuses, rows, addresses, data, current):
        """行ごとの結果を作る（仕様 3.10）。

        Args:
            statuses (list[Status]): 行ごとの条件の段の扱い。
            rows (dict[int, Row]): 読んだ行の中身。
            addresses (dict[int, int]): 行の頭のアドレス。
            data (dict[int, bytes]): 置いたバイト列。
            current (Pass): 最後のパスの名前の値。

        Yields:
            Result: 1 行の結果。
        """
        for order, (line, status) in enumerate(
            zip(self.lines.lines, statuses, strict=True)
        ):
            row = rows.get(order)
            if row is None:
                yield Result(
                    line,
                    _STATUS_KINDS[status.kind],
                    taken=status.taken,
                    core=status.core,
                )
                continue
            if order == 0 and self.lines.kind == RECOVERY:
                yield Result(line, HEADER, core=self.lines.core)
                continue
            kind = _KINDS[row.kind]
            if row.kind == ORG:
                yield Result(line, kind, address=row.address)
            elif row.kind == EQU:
                value = current.names(order)(row.name).number
                yield Result(line, kind, name=row.name, value=value)
            elif row.kind == REG:
                yield Result(line, kind, name=row.name, registers=row.registers)
            elif row.kind in (BLANK, END_ROW, ASSERT):
                yield Result(line, kind)
            else:
                yield Result(
                    line,
                    kind,
                    label=row.label,
                    address=addresses[order],
                    data=None if row.kind == LABEL else data.get(order, b""),
                )


# --------------------------------------------------------------------------
# アドレス
# --------------------------------------------------------------------------


def _message_text(data):
    """`assert` の文を、エラーメッセージに入れる字にする（印字できる ASCII とタブのほかは `\\xNN`）。

    Args:
        data (bytes): 文のバイト列。

    Returns:
        str: 字。
    """
    texts = []
    for value in data:
        ch = chr(value)
        if ch == "\t" or (ch.isascii() and ch.isprintable()):
            texts.append(ch)
        else:
            texts.append(f"\\x{value:02X}")
    return "".join(texts)


def _addresses(rows, lengths):
    """読んだ行の頭のアドレスを、行の順に決める（仕様 6.8 の 1 回の 1 つ目の段）。

    `org` のほかは、前の行の長さだけで決まる。

    Args:
        rows (dict[int, Row]): 読んだ行の中身（行の順から）。
        lengths (dict[int, Form]): そのパスの、最後のパスでワードにする命令の長さの組。

    Returns:
        dict[int, int]: 行の順から、行の頭のアドレス。
    """
    addresses, address = {}, 0
    for order in sorted(rows):
        row = rows[order]
        if row.kind == ORG:
            address = row.address
        addresses[order] = address
        form = lengths.get(order)
        address += row.length(address) if form is None else form.length
    return addresses


def _slot_value(slot, names, core):
    """命令の欄の、そのパスの値と、引いた名前。

    浮動小数点の即値の欄（仕様 9 章）は、ビットパターン。`bits(…)` の中は式として計算して範囲を
    確かめ、ほかの形（数、`inf`・`nan`、前で定義した定数）は行の段と同じく読む。

    Args:
        slot (Slot): 欄。
        names (Callable[[str], Value]): そのパスの名前の値を引く。
        core (Core): コア（サイズと浮動小数点の形式）。

    Returns:
        tuple[Value, set[str]]: 値と、引いた名前。

    Raises:
        LineError: 計算できない値と、範囲の外のビットパターン。
    """
    if not slot.real:
        return _evaluate_recorded(list(slot.tokens), names)
    bits = core.tables["sizes"][slot.real][0]
    inner = wrapped(slot.tokens)
    if inner is not None:
        value, used = _evaluate_recorded(list(inner), names)
        return Value(pattern_of(value.number, bits), value.unsettled), used
    formats = core.tables["assembler"]["float_formats"]
    field = read_field(slot.tokens, slot.real, bits, formats, names, names)
    return Value(field.pattern), set()


def _evaluate_recorded(tokens, names):
    """式を計算し、引いた名前を覚える。

    Args:
        tokens (list[Token]): 式のトークン。
        names (Callable[[str], Value]): 名前と `*` の値を引く関数。

    Returns:
        tuple[Value, list[str]]: 値と、引いた名前。
    """
    used = []

    def recorded(name):
        """名前の値を引き、引いた名前を覚える。

        Args:
            name (str): 名前か `*`。

        Returns:
            Value: 値。
        """
        used.append(name)
        return names(name)

    return evaluate(tokens, recorded), used


class _Provisional(Exception):
    """途中のパスの仮の値を引いた欄（そのパスでは、その命令を伸ばさない。仕様 6.5）。"""


def _spans(addresses, sizes):
    """バイトを置いた所の並び。

    Args:
        addresses (dict[int, int]): 行の頭のアドレス。
        sizes (dict[int, int]): 置くバイトの数（バイトを置く行だけ）。

    Returns:
        list[tuple[int, int, int]]: (始まり, 終わりの次, 行の順) の並び（1 バイト以上置いた行）。
    """
    return [
        (addresses[order], addresses[order] + size, order)
        for order, size in sizes.items()
        if size
    ]
