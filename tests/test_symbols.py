#!/usr/bin/env python3

"""名前の表（仕様 3.1、5.2、6.5、6.8）の検査。

行を読む所はまだ無いので、検査の中の小さな読み手で、次の形の行だけを読む:

    name:             ラベル
    name equ 式       equ
    name reg          reg
    dc 式             欄の式（定数だけの所でない）
    org 式            定数だけの所
"""

import pytest

from p68k._errors import LineError, SourceError
from p68k._evaluator import Value, evaluate
from p68k._lines import Line
from p68k._symbols import Symbols, reserved_words
from p68k._tokenizer import tokenize


def _read(source):
    """小さな読み手で行の段まで読む。

    Args:
        source (str): ソース（1 行目の行番号が 1）。

    Returns:
        Symbols: 名前の表。

    Raises:
        SourceError: 行の段のエラー。
    """
    texts = source.strip("\n").split("\n")
    reg_names = {t.split()[0] for t in texts if t.split()[1:2] == ["reg"]}
    symbols = Symbols(reg_names=reg_names)
    for order, text in enumerate(texts):
        line = Line(None, order + 1, text)
        try:
            _read_line(symbols, order, line)
        except LineError as error:
            raise error.located(None, line.number, text) from None
    return symbols


def _read_line(symbols, order, line):
    """1 行を読む。

    Args:
        symbols (Symbols): 名前の表。
        order (int): 行の順。
        line (Line): 行。
    """
    tokens = tokenize(line.text)
    if not tokens:
        return
    first = tokens[0].text
    if len(tokens) == 2 and tokens[1].text == ":":
        symbols.define_label(first, order, line)
    elif first == "dc":
        evaluate(tokens[1:], symbols.field_names(order, line), read_through=True)
    elif first == "org":
        evaluate(tokens[1:], symbols.constant_names(order))
    elif tokens[1].text == "equ":
        symbols.define_equ(first, tokens[2:], order, line)
    elif tokens[1].text == "reg":
        symbols.define_reg(first, (), order, line)
    else:
        raise AssertionError(f"検査の読み手が読めない行: {line.text!r}")


def _checked(source):
    """名前の段まで読む。

    Args:
        source (str): ソース。

    Returns:
        Symbols: 名前の表。
    """
    symbols = _read(source)
    symbols.check_names()
    return symbols


def _error(source):
    """名前の段までに出るエラー。

    Args:
        source (str): ソース。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(SourceError) as info:
        _checked(source)
    return info.value


def _addresses(source, start=0x1000, step=2):
    """どの行も `step` バイトを置くとした、行の頭のアドレス。

    Args:
        source (str): ソース。
        start (int): 1 行目のアドレス。
        step (int): 1 行のバイト数。

    Returns:
        dict[int, int]: 行の順から、行の頭のアドレス。
    """
    count = len(source.strip("\n").split("\n"))
    return {order: start + step * order for order in range(count)}


def _field(symbols, run, order, text):
    """回の中で、`order` の行の式を計算する。

    Args:
        symbols (Symbols): 名前の表。
        run (Pass): 回。
        order (int): 行の順。
        text (str): 式。

    Returns:
        Value: 値。
    """
    return evaluate(tokenize("dc " + text)[1:], run.names(order))


# --------------------------------------------------------------------------
# 名前にできない語（仕様 5.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        "org:",
        "Org:",
        "equ equ 3",
        "IFNDEF:",
        "elif:",
        "set equ 3",
        "align:",
        "elseif:",
        "reg reg",
    ],
)
def test_directive_names_cannot_be_defined(source):
    """疑似命令の名前（直し方を示すためだけの語も）は、大小を問わず名前にできない。"""
    error = _error(source)
    assert error.line == 1
    assert "is reserved (directive) and cannot be defined" in str(error)


def test_operator_name_cannot_be_defined():
    """演算子の `mod` も名前にできない。"""
    assert "reserved (operator)" in str(_error("Mod:"))


def test_instruction_and_register_names_come_from_the_caller():
    """命令とレジスターの名前は、呼ぶ側がコアの表から渡す。"""
    symbols = Symbols(reserved_words(instructions=["frob"], registers=["q7"]))
    line = Line(None, 1, "x")
    with pytest.raises(LineError, match=r"'FROB' is reserved \(instruction name\)"):
        symbols.define_label("FROB", 0, line)
    with pytest.raises(LineError, match=r"'q7' is reserved \(register name\)"):
        symbols.define_equ("q7", tokenize("1"), 0, line)


@pytest.mark.parametrize(
    "source",
    [
        "string:",
        "offset equ 4",
        "bits equ 3",
        "hs:",
        "endifx:",
        "_x@2:",
        "rs:",
        "rsset equ 1",
    ],
)
def test_other_words_can_be_names(source):
    """一覧に無いワードは名前にできる。"""
    _checked(source)


# --------------------------------------------------------------------------
# 2 度目の定義（仕様 3.1）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        "lab:\ndc 1\nlab:",
        "lab:\ndc 1\nlab equ 3",
        "lab equ 3\ndc 1\nlab reg",
    ],
)
def test_second_definition_is_an_error(source):
    """同じ名前の 2 度目の定義は、種類を問わずエラー。もう一方の位置は 1 度目の行。"""
    error = _error(source)
    assert error.line == 3
    assert str(error).endswith("'lab' is already defined")
    assert error.related == ((None, 1, source.split("\n")[0]),)


def test_names_are_case_sensitive():
    """名前は大小を分ける。"""
    _checked("lab:\nLab:\nLAB equ 1")


# --------------------------------------------------------------------------
# 定数とアドレスに依る名前（仕様 6.8）
# --------------------------------------------------------------------------


def test_constants():
    """数と前で定義した定数だけの equ は、その行で値が決まる。かけ算の `*` はロケーションカウンターでない。"""
    symbols = _checked("size equ 4\ndouble equ size*2\ncount equ 3\nall equ count+'A'")
    assert symbols.definitions["size"].value == Value(4)
    assert symbols.definitions["double"].value == Value(8)
    assert symbols.definitions["all"].value == Value(68)


@pytest.mark.parametrize(
    "source",
    [
        "lab:\nx equ lab",
        "x equ *",
        "x equ later\nlater equ 1",
        "x equ x+1",
        "lab:\ny equ lab\nx equ y-y",
    ],
)
def test_address_dependent_names(source):
    """ラベル、`*`、アドレスに依る名前、後ろの名前を引く equ は、アドレスに依る名前。"""
    symbols = _read(source)
    assert not symbols.definitions["x"].constant


def test_constant_calculation_error_is_reported_on_its_line():
    """定数の equ の計算のエラーは、引いていなくても、その行のエラー（行の段）。"""
    error = _error("dc 1\nx equ 1/0")
    assert (error.line, str(error)) == (2, "line 2: division by zero")


def test_address_dependent_calculation_error_waits_for_the_last_pass():
    """アドレスに依る equ の計算のエラーは、印の無い `1/0` でも、行の段では出さない。"""
    _checked("lab:\ny equ lab+1/0")


def test_form_errors_in_equ_are_found_on_the_line():
    """右辺の式の形のエラーは、計算できない所の後ろにあっても行の段で出す。"""
    error = _error("lab:\ny equ lab/0 +")
    assert error.line == 2
    assert "the expression ends where a value is expected" in str(error)


# --------------------------------------------------------------------------
# 定数だけの所（仕様 6.8）
# --------------------------------------------------------------------------


def test_constant_places_take_constants_defined_before():
    """定数だけの所には、前で定義した定数を書ける。"""
    _checked("size equ 4\ncount equ 2\norg size+count")


@pytest.mark.parametrize(
    "source, line",
    [
        ("lab:\norg lab", 2),
        ("org later\nlater equ 1", 1),
        ("org undef", 1),
        ("lab:\nx equ lab\norg x", 3),
        ("saved reg\norg saved", 2),
    ],
)
def test_constant_places_reject_other_names(source, line):
    """前で定義した定数でない名前は、まとめて 1 つのエラー（その行の段）。"""
    error = _error(source)
    assert error.line == line
    assert "is not a constant defined before this line" in str(error)


def test_current_address_is_not_a_constant():
    """`org *+16` は、`ds.b` を書くよう促す。"""
    error = _error("org *+16")
    assert "'*' is not a constant defined before this line" in str(error)
    assert "write ds.b with the count" in str(error)


# --------------------------------------------------------------------------
# 行の段で式の名前を引く
# --------------------------------------------------------------------------


def test_field_names_on_the_line_stage():
    """前で定義した定数は値、ほかの名前と `*` は印の付いた 0。引いた名前を書いた順に覚える。"""
    symbols = _read("size equ 300\nlab:")
    line = Line(None, 3, "dc size+lab+later+*")
    names = symbols.field_names(2, line)
    assert names("size") == Value(300)
    assert names("lab") == Value(0, True)
    assert names("later") == Value(0, True)
    assert names("*") == Value(0, True)
    assert symbols.references[2] == (line, ["size", "lab", "later", "*"])


def test_local_labels_are_not_available_yet():
    """ローカルラベル（形だけ決めて、まだ作っていない）と、頭が `@` の名前はエラー。"""
    error = _error("dc .loop")
    assert "local labels such as '.loop' are not available yet" in str(error)
    assert "a name cannot start with '@' (@loop)" in str(_error("dc @loop"))


# --------------------------------------------------------------------------
# reg の名前（仕様 8.5、3.9）
# --------------------------------------------------------------------------


def test_reg_name_used_before_its_definition():
    """`reg` の名前を定義の行より前で使えば、使った行のエラー（行の段）。"""
    error = _error("dc 1\nz equ saved\nsaved reg")
    assert error.line == 2
    assert "register list name 'saved' is used before its definition" in str(error)


@pytest.mark.parametrize("source", ["saved reg\ndc saved+1", "saved reg\nz equ saved"])
def test_reg_name_inside_expressions(source):
    """前で定義した `reg` の名前を式で使えば、名前の段のエラー。"""
    error = _error(source)
    assert error.line == 2
    assert "is a register list name and cannot be used inside expressions" in str(error)


# --------------------------------------------------------------------------
# 名前の段（仕様 3.9 の 4 段目）
# --------------------------------------------------------------------------


def test_undefined_name():
    """定義の無い名前は、引いた行のエラー。"""
    error = _error("lab:\ndc lab+undef")
    assert (error.line, str(error)) == (2, "line 2: undefined name 'undef'")


def test_undefined_name_in_unused_equ():
    """`equ` の右辺の定義の無い名前は、引いていなくても `equ` の行のエラー。"""
    assert _error("dc 1\nx equ undef").line == 2


def test_forward_references_are_fine():
    """後ろで定義した名前は引ける。"""
    _checked("dc fin-top\ntop:\nx equ fin+y\ny equ 2\nfin:")


def test_names_stage_comes_after_the_line_stage():
    """定義の無い名前より、後ろの行の行の段のエラーが先。"""
    error = _error("dc undef\nx equ 1/0")
    assert error.line == 2


@pytest.mark.parametrize(
    "source, line",
    [
        ("x equ x+1", 1),
        ("a equ b\nb equ a", 1),
        ("x equ a\na equ b\nb equ a", 2),
        ("a equ b\nb equ a+undef", 1),
        ("dc 1\nb equ c\nc equ b", 2),
    ],
)
def test_circular_definitions(source, line):
    """循環は、循環に入る最初の行のエラー。循環を引くだけの equ はエラーにしない。

    行をまたぐときは並べ替えない（`b` の行の定義の無い名前より、`a` の行の循環が先）。
    """
    error = _error(source)
    assert error.line == line
    assert "circular definition" in str(error)


def _chain(length, tail="1"):
    """`a1 equ a2` から `a{length} equ {tail}` までの連なり。

    Args:
        length (int): equ の数。
        tail (str): 最後の equ の右辺。

    Returns:
        str: ソース。
    """
    lines = [f"a{i} equ a{i + 1}" for i in range(1, length)]
    return "\n".join([*lines, f"a{length} equ {tail}"])


def test_chain_of_100_steps_is_read():
    """`a1` から 100 回たどる連なり（`a101 equ 1` まで）は読む。"""
    _checked(_chain(101))


def test_chain_longer_than_100_steps():
    """101 回たどる連なりは、連なりの先頭の行のエラー。末尾の定義の無い名前より先。"""
    error = _error(_chain(102))
    assert error.line == 1
    assert "the chain of names from 'a1' is longer than 100 steps" in str(error)
    assert _error(_chain(102, tail="undef")).line == 1


def test_chain_counts_every_step():
    """同じ名前を何度も引けば、たどる回数を合計する（上限で打ち切る）。"""
    lines = [f"a{i} equ a{i + 1}+a{i + 1}" for i in range(1, 8)]
    error = _error("\n".join([*lines, "a8 equ 1"]))
    assert error.line == 1
    assert "longer than 100 steps" in str(error)


# --------------------------------------------------------------------------
# 回（仕様 6.5、6.8）
# --------------------------------------------------------------------------


def test_values_in_a_pass():
    """ラベルは行のアドレス、`*` は引いた行のアドレス。前の定数は印が無く、後ろの定数は印が付く。"""
    source = "size equ 4\ntop:\ndc 0\nlast equ top+size\nlater equ 9"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source), final=False)
    assert _field(symbols, run, 2, "top") == Value(0x1002, True)
    assert _field(symbols, run, 2, "*") == Value(0x1004, True)
    assert _field(symbols, run, 2, "size") == Value(4)
    assert _field(symbols, run, 2, "later") == Value(9, True)
    assert _field(symbols, run, 2, "last") == Value(0x1006, True)


def test_equ_follows_definitions():
    """`equ` は書いた順でなく、定義をたどって計算する。`X equ *` は、その行のアドレス。"""
    source = "dc x\nx equ y\ny equ lab2-lab1\nlab1:\nlab2:\nh equ *"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source, step=4), final=False)
    assert _field(symbols, run, 0, "x") == Value(4, True)
    assert _field(symbols, run, 0, "h") == Value(0x1014, True)


def test_equs_are_calculated_from_the_referenced_side():
    """計算する順は、右辺で引く `equ` が先。定数の `equ` は、行の段で値が決まるので入らない。"""
    symbols = _checked("x equ y+z\ny equ z+size\nsize equ 2\nz equ lab\nlab:")
    assert [d.name for d in symbols.equs_to_calculate()] == ["z", "y", "x"]


def test_provisional_zero_in_a_middle_pass():
    """途中のパスで計算できない equ は、仮の値 0（印は付けたまま）。"""
    source = "dc x+5\nx equ 1/(fin-fin)+5\nfin:"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source), final=False)
    assert _field(symbols, run, 0, "x+5") == Value(5, True)
    run.check_equs()


def test_equ_error_in_the_last_pass():
    """最後のパスでも計算できない equ は、その equ の行のエラー。引いていなくてもエラー。"""
    source = "dc 1\ny equ lab+1/0\nlab:"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source), final=True)
    with pytest.raises(SourceError) as info:
        run.check_equs()
    assert (info.value.line, str(info.value)) == (2, "line 2: division by zero")


def test_equ_error_belongs_to_the_equ_that_cannot_be_calculated():
    """ほかの equ のために計算できない equ は、エラーの行にしない。欄から引いても、その equ の行。"""
    source = "y equ x+5\nx equ 1/(fin-fin)\ndc y\nfin:"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source), final=True)
    with pytest.raises(SourceError) as info:
        run.check_equs()
    assert info.value.line == 2
    with pytest.raises(SourceError) as info:
        _field(symbols, run, 2, "y")
    assert info.value.line == 2


def test_first_equ_error_in_line_order():
    """計算できない equ が複数あれば、行の順で最初のもの。"""
    source = "a equ c\nb equ lab/0\nc equ lab MOD 0\nlab:"
    symbols = _checked(source)
    run = symbols.start_pass(_addresses(source), final=True)
    with pytest.raises(SourceError) as info:
        run.check_equs()
    assert info.value.line == 2
