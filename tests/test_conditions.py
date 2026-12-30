#!/usr/bin/env python3

"""条件の段（仕様 7.2〜7.4、3.9 の 2 段目）の検査。

行を読む所はまだ無いので、読む行のうち `名前 equ 式` と `名前:` だけを、名前の表に入れる。
行の扱いは、短い印で比べる:

    R    読む行            C+   枝を採った条件の疑似命令     C-   採らなかった条件の疑似命令
    C    endif             F    読み飛ばす部分の行          E    効いた end
    A    end の後ろの行    U    cpu の行
"""

import pytest

import p68k
from p68k._conditions import (
    AFTER_END,
    CONDITION,
    CPU,
    END,
    FALSE_BRANCH,
    READ,
    Conditions,
)
from p68k._errors import SourceError
from p68k._lines import Line
from p68k._symbols import Symbols
from p68k._tokenizer import tokenize

_MARKS = {READ: "R", FALSE_BRANCH: "F", END: "E", AFTER_END: "A", CPU: "U"}


def _lines(chunks):
    """チャンクを行にする。

    Args:
        chunks (str | list[str]): 1 つのソースか、チャンクの並び（識別子は c1、c2、…）。

    Returns:
        list[Line]: 行。
    """
    if isinstance(chunks, str):
        return [Line(None, n, t) for n, t in enumerate(chunks.split("\n"), 1)]
    lines = []
    for index, chunk in enumerate(chunks, 1):
        texts = chunk.split("\n")
        lines += [Line(f"c{index}", n, t) for n, t in enumerate(texts, 1)]
    return lines


def _run(chunks):
    """条件の段を通す。

    Args:
        chunks (str | list[str]): ソースか、チャンクの並び。

    Returns:
        list[str]: 行の扱いの印。

    Raises:
        SourceError: 条件の段のエラー。
    """
    symbols = Symbols()
    conditions = Conditions(symbols, symbols.reserved)
    marks = []
    for order, line in enumerate(_lines(chunks)):
        status = conditions.step(order, line)
        marks.append(_mark(status))
        if status.kind == READ:
            _read(symbols, order, line)
    conditions.finish()
    return marks


def _mark(status):
    """行の扱いの印。

    Args:
        status (Status): 行の扱い。

    Returns:
        str: 印。
    """
    if status.kind != CONDITION:
        return _MARKS[status.kind]
    if status.taken is None:
        return "C"
    return "C+" if status.taken else "C-"


def _read(symbols, order, line):
    """読む行のうち、`名前 equ 式` と `名前:` を名前の表に入れる。

    Args:
        symbols (Symbols): 名前の表。
        order (int): 行の順。
        line (Line): 行。
    """
    tokens = tokenize(line.text)
    if len(tokens) == 2 and tokens[1].text == ":":
        symbols.define_label(tokens[0].text, order, line)
    elif len(tokens) > 2 and tokens[1].text == "equ":
        symbols.define_equ(tokens[0].text, tokens[2:], order, line)


def _error(chunks):
    """条件の段のエラー。

    Args:
        chunks (str | list[str]): ソースか、チャンクの並び。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(SourceError) as info:
        _run(chunks)
    return info.value


# --------------------------------------------------------------------------
# 枝（仕様 7.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, marks",
    [
        ("if 1\nx:\nelse\ny:\nendif", "C+ R C- F C"),
        ("if 0\nx:\nelseif 1\ny:\nelse\nz:\nendif", "C- F C+ R C- F C"),
        ("if 0\nif 1\nx:\nelse\ny:\nendif\nendif", "C- C- F C- F C C"),
        ("if 1\nx:\nelseif 1\ny:\nendif", "C+ R C- F C"),
        ("IF 1\nElse\nENDIF", "C+ C- C"),
        ("if 1\nif 0\nx:\nendif\nendif\ny:", "C+ C- F C C R"),
    ],
)
def test_branches(source, marks):
    """枝の状態をスタックに積む。親が読まなければ、どの枝も採らない。"""
    assert " ".join(_run(source)) == marks


@pytest.mark.parametrize("value, taken", [("-1", True), ("'A'", True), ("2-2", False)])
def test_conditions_compare_with_zero(value, taken):
    """`if` は、式の値が 0 でなければ真。"""
    assert _run(f"if {value}\nendif")[0] == ("C+" if taken else "C-")


@pytest.mark.parametrize(
    "word",
    [
        "endc",
        "ifeq 0",
        "ifne 0",
        "ifgt 0",
        "ifge 0",
        "iflt 0",
        "ifle 0",
        "ifd X",
        "ifnd X",
    ],
)
def test_other_condition_words_are_not_directives(word):
    """`endc`・`ifeq` などと `ifd`・`ifnd` は、条件の疑似命令ではない（行の段へ渡す）。"""
    assert _run(f"if 1\n{word}\nendif") == ["C+", "R", "C"]


def test_condition_uses_constants_defined_before():
    """条件の式には、前で定義した定数を書ける。"""
    assert _run("DEBUG equ 1\nif DEBUG==1\nendif") == ["R", "C+", "C"]


@pytest.mark.parametrize(
    "source, line",
    [("if X\nendif\nX equ 1", 1), ("lab:\nif lab\nendif", 2), ("if *\nendif", 1)],
)
def test_condition_rejects_other_names(source, line):
    """後ろの名前、ラベル、`*` は、前で定義した定数でないエラー。"""
    error = _error(source)
    assert error.line == line
    assert "is not a constant defined before this line" in str(error)


def test_branches_after_a_taken_branch_are_not_read():
    """枝を採った後ろの elseif の式は読まない。"""
    source = "if 1\nx:\nelseif '\\q'\nelseif UNDEF\nelseif 1/0\nelse\ny:\nendif"
    assert _run(source) == ["C+", "R", "C-", "C-", "C-", "C-", "F", "C"]


@pytest.mark.parametrize(
    "line", ["if 1/0", "if '\\q'", "if UNDEF", "ifdef nop", "ifdef org", "if 1 2"]
)
def test_unread_branches_do_not_read_expressions(line):
    """読み飛ばす部分では、式と名前の中身を読まない。"""
    assert _run(f"if 0\n{line}\nendif\nendif")[1] == "C-"


def test_conditions_cross_chunks():
    """入れ子は、チャンクをまたいでも構わない。"""
    assert _run(["if 1", "x:\nendif"]) == ["C+", "R", "C"]


# --------------------------------------------------------------------------
# 構造のエラー
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, line, message",
    [
        ("x:\nendif", 2, "'endif' without a matching if"),
        ("else", 1, "'else' without a matching if"),
        ("if 1\nelse\nelse\nendif", 3, "a second else in the same if"),
        ("if 1\nelse\nelseif 1\nendif", 3, "'elseif' after else"),
        ("if 0\nif 1\nelse\nelse\nendif\nendif", 4, "a second else"),
        ("if 1\nx:", 1, "'if' is not closed by endif"),
        ("if 1\nifdef x\nendif", 1, "'if' is not closed by endif"),
    ],
)
def test_structure_errors(source, line, message):
    """構造のエラーは、読み飛ばす部分でもエラー。endif が足りなければ、外側の開いた行。"""
    error = _error(source)
    assert error.line == line
    assert message in str(error)


def test_missing_endif_comes_before_later_errors():
    """endif が足りないエラーは開いた行に立つので、後ろの行のエラーより先。"""
    error = _error("if 1\nif 1/0\nendif")
    assert error.line == 1
    assert "not closed" in str(error)


def test_first_error_in_line_order():
    """エラーが複数あれば、並べる行の順で最初のもの。"""
    assert _error("if 1/0\nendif\nendif").line == 1


# --------------------------------------------------------------------------
# 条件の疑似命令の見分け方と形（仕様 7.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        "endif@foo",
        "if@1",
        "endiffoo",
        "if0",
        ".endif:",
        "@endif:",
        "else:",
        "x : endif",
        "1endif",
        "-endif",
        "(endif)",
        "x::endif",
        "; endif",
        "* endif",
        "\vendif",
    ],
)
def test_lines_that_are_not_conditions(line):
    """最初の語が条件の疑似命令の名前でない行は、数えない。"""
    assert _run(f"if 0\n{line}\nendif") == ["C-", "F", "C"]


def test_comment_after_condition():
    """`endif;comment` は正しい形。"""
    assert _run("if 1\nendif;comment") == ["C+", "C"]


@pytest.mark.parametrize(
    "line, message",
    [
        ("x: endif", "a label cannot be put on a conditional line (endif)"),
        (".loop: endif", "a label cannot be put"),
        ("if.w 1", "'if' must be followed by a blank, not '.'"),
        ("if.foo 1", "must be followed by a blank"),
        ("if. 1", "must be followed by a blank"),
        ("if(1)", "'if' must be followed by a blank, not '('"),
        ("else'x'", "must be followed by a blank"),
        ("else.w", "must be followed by a blank"),
        ("elseif.w 1", "must be followed by a blank"),
        ("endif foo", "unexpected 'foo' after 'endif'"),
        ("else foo", "unexpected 'foo' after 'else'"),
        ("endif ';'", "unexpected"),
        ("endif \\", "unexpected"),
        ("if", "the expression is missing after 'if'"),
        ("elseif", "the expression is missing after 'elseif'"),
        ("if \\", "the expression is missing"),
        ("ifdef", "'ifdef' needs a name"),
        ("ifdef X Y", "'ifdef' takes one name, not 'X Y'"),
        ("ifdef X+1", "takes one name"),
        ("ifdef ';'", "takes one name"),
        ("ifdef X,Y", "takes one name"),
        ("ifdef X \\", "takes one name"),
        ("elif 1", "'elif' is not available: write 'elseif' for else-if"),
    ],
)
def test_form_errors_in_unread_branches(line, message):
    """形の崩れは、読み飛ばす部分でもエラー（条件の段）。"""
    error = _error(f"if 0\n{line}\nendif\nendif\nendif")
    assert error.line == 2
    assert message in str(error)


def test_label_on_a_read_condition():
    """読む行の、ラベルを付けた条件の疑似命令もエラー。"""
    assert "a label cannot be put" in str(_error("x: if 1\nendif"))


def test_form_errors_keep_counting():
    """形の崩れた疑似命令も、入れ子の数え方は変えない（`endif foo` も閉じる）。"""
    error = _error("if 1\nendif foo\nx:")
    assert error.line == 2
    assert "unexpected 'foo'" in str(error)


# --------------------------------------------------------------------------
# ifd・ifnd（仕様 7.3）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, marks",
    [
        ("lab:\nifdef lab\nendif", "R C+ C"),
        ("X equ 0\nifdef X\nendif", "R C+ C"),
        ("ifndef X\nendif", "C+ C"),
        ("lab:\nifndef lab\nendif", "R C- C"),
        ("saved reg d0\nifdef saved\nendif", "R C+ C"),
        ("Lab:\nifdef lab\nendif", "R C- C"),
        ("if 0\nlab:\nendif\nifdef lab\nendif", "C- F C C- C"),
        ("lab:\nend\nifdef lab", "R E A"),
    ],
)
def test_ifdef(source, marks):
    """その行より前の読む行の定義を数える。値は見ず、偽の枝の中の定義は数えない。"""
    assert " ".join(_run(source)) == marks


def test_ifd_counts_definitions_in_earlier_chunks():
    """前のチャンクの定義も数える。"""
    assert _run(["lab:", "ifdef lab\nendif"]) == ["R", "C+", "C"]


@pytest.mark.parametrize(
    "source, message",
    [
        ("ifdef org\nendif", "'org' is reserved (directive) and is never defined"),
        ("ifdef Mod\nendif", "'Mod' is reserved (operator)"),
        ("ifdef .loop\nendif", "ifdef cannot test the local label '.loop'"),
        ("ifdef @loop\nendif", "a name cannot start with '@' (@loop)"),
    ],
)
def test_ifd_of_names_that_cannot_be_defined(source, message):
    """名前にできない語とローカルラベルを引くのはエラー。"""
    assert message in str(_error(source))


@pytest.mark.parametrize(
    "source, line",
    [
        ("ifdef lab\nendif\nlab:", 3),
        ("ifndef X\nendif\nX equ 1", 3),
        ("ifdef saved\nendif\nsaved reg d3-d7/a2", 3),
        ("ifndef X\nendif\nifndef X\nX equ 1\nendif", 4),
    ],
)
def test_definition_after_ifdef(source, line):
    """前の ifdef で引いた名前を後ろで定義するのはエラー。並べる行は定義の行で、もう一方は ifdef の行。"""
    error = _error(source)
    lines = source.split("\n")
    assert error.line == line
    assert error.related == ((None, 1, lines[0]),)
    assert "is defined after" in str(error)


@pytest.mark.parametrize(
    "source",
    [
        "ifndef BUFSIZE\nBUFSIZE equ 256\nendif",
        "ifndef X\nif 1\nX equ 1\nendif\nendif",
        "ifndef X\nelse\nX equ 1\nendif",
        "ifdef lab\nendif\nif 0\nlab:\nendif",
        "ifdef lab\nendif\nend\nlab:",
    ],
)
def test_definitions_that_are_not_after_ifdef(source):
    """ifdef 自身が開いたかたまりの中の定義と、数えない定義は、エラーにしない。"""
    _run(source)


# --------------------------------------------------------------------------
# end（仕様 7.4）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chunks, marks",
    [
        ("x:\nend\ny:\nif memo", "R E A A"),
        ("if 1\nend\nendif\nz:", "C+ E A A"),
        ("if 1\nend\nelse\nx:\nendif\ny:", "C+ E A A A A"),
        ("if 0\nend\nendif\nx:", "C- F C R"),
        ("if 1\nend\nendif\nif\nfoo bar\nelse", "C+ E A A A A"),
        (["x:\nend", "; memo\n\n* memo"], "R E A A A"),
    ],
)
def test_end(chunks, marks):
    """効いた end はチャンクの残りを捨てる。開いた if を閉じるまでは入れ子を数える。"""
    assert " ".join(_run(chunks)) == marks


def test_end_keeps_checking_structure():
    """入れ子を数える間は、構造のエラーを見る。"""
    assert "a second else" in str(_error("if 1\nend\nelse\nelse\nendif"))


def test_if_must_close_in_the_chunk_with_end():
    """開いた if は、end のあるチャンクの中で閉じなければエラー。"""
    error = _error(["if 1\nend", "endif"])
    assert (error.source, error.line) == ("c1", 1)
    assert "in the chunk that has 'end'" in str(error)
    assert _error("if 1\nend").line == 1


@pytest.mark.parametrize("line", ["y:", "X equ 1", "cpu 68030", "cpu foo", "  nop"])
def test_lines_in_chunks_after_end(line):
    """end の後ろのチャンクに、空行とコメントのほかの行があればエラー（cpu の行も）。"""
    error = _error(["x:\nend\nmemo", f"; c\n{line}"])
    assert (error.source, error.line) == ("c2", 2)
    assert error.related == (("c1", 2, "end"),)
    assert "only blank lines and comments may follow 'end'" in str(error)


# --------------------------------------------------------------------------
# cpu の行（0.1.1）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        ("if 0\ncpu 68030\nendif", "the cpu line cannot be inside if"),
        ("end\ncpu-68030", "'cpu' must be followed by a blank"),
        ("end\ncpu 68030", "the cpu line cannot come after 'end'"),
        ("CPU 68000\nnop", None),
    ],
)
def test_cpu_line_is_seen_in_every_branch(source, message):
    """cpu の行は、読み飛ばす部分と end の後ろでも、行の最初の語で見分ける（大小を問わない）。"""
    if message is None:
        assert p68k.assemble(source + "\n")[1] == bytes.fromhex("4e71")
    else:
        with pytest.raises(p68k.SourceError, match=message):
            p68k.assemble(source + "\n")


def test_cpu_inside_a_name_is_not_a_cpu_line():
    """`cpu68030` は 1 つの名前なので、end の後ろでは読み飛ばす。"""
    assert _run("end\ncpu68030") == ["E", "A"]


def test_old_condition_words_through_assemble():
    """`endc`・`ifd` は名前にでき、`ifeq` などを疑似命令として書けば知らない命令のエラー。"""
    assert p68k.assemble("endc: nop\nifd: nop\n")[1] == bytes.fromhex("4e714e71")
    with pytest.raises(p68k.SourceError, match="unknown directive 'ifeq'"):
        p68k.assemble(" ifeq 0\n")
