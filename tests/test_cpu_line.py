#!/usr/bin/env python3

"""cpu の行（仕様 10 章、3.9 の 2 段目、3.10）の検査。

`cpu` の行のエラーは、どれも条件の段で、1 つの行では、ラベル、形、置き場所、2 回目、`cpu` 引数との
食い違い、名前の確かめ直しの順に、最初のものを出す。
"""

import pytest

import p68k

NOP = bytes.fromhex("4e71")
# 68030 だけの命令（68000 では知らない命令のエラー）
FMOVE = " fmove.x fp0,fp1"
FMOVE_BYTES = bytes.fromhex("f2000080")


def _error(source, cpu=None):
    """組み立てて、エラーを返す。

    Args:
        source (str): ソース（行の終わりは足す）。
        cpu (str | None): `cpu` 引数。

    Returns:
        p68k.SourceError: エラー。
    """
    with pytest.raises(p68k.SourceError) as caught:
        p68k.assemble(source + "\n", cpu=cpu)
    return caught.value


# --------------------------------------------------------------------------
# コアを選ぶ
# --------------------------------------------------------------------------


@pytest.mark.parametrize("cpu", [None, "68030"])
def test_cpu_line_selects_the_core(cpu):
    """cpu の行の後ろは、そのコアで組み立てる。同じ名前の `cpu` 引数は構わない。"""
    assert p68k.assemble(f" cpu 68030\n{FMOVE}\n", cpu=cpu)[1] == FMOVE_BYTES


def test_without_cpu_line_the_core_is_68000():
    """cpu の行も `cpu` 引数も無ければ 68000 で、68030 の命令はエラー。"""
    with pytest.raises(p68k.SourceError, match="unknown directive 'fmove'"):
        p68k.assemble(FMOVE + "\n")


def test_cpu_68000_line():
    """`cpu 68000` も書ける。コメントを続けても構わない。"""
    assert p68k.assemble(" cpu 68000 ; core\n nop\n")[1] == NOP


@pytest.mark.parametrize(
    "source",
    [
        "X equ 1\n if X\nY equ 2\n endif\n cpu 68030",
        " if 1\nCORE equ 1\n else\nCORE equ 0\n endif\n cpu 68030",
        "; comment\n\n cpu 68030",
    ],
)
def test_lines_that_may_come_before_the_cpu_line(source):
    """cpu の行より前に置けるのは、空行、コメント、equ の行、条件の疑似命令の行。"""
    assert p68k.assemble(f"{source}\n{FMOVE}\n")[1] == FMOVE_BYTES


def test_cpu_line_in_a_later_chunk():
    """チャンクの境い目は見ない。行ごとの結果の種類は cpu で、コアを持つ。"""
    results = p68k.assemble_chunks(
        [("config", ["X equ 1"]), ("main", [" cpu 68030", FMOVE])]
    )
    assert results[1] == {
        "source": "main",
        "line": 1,
        "text": " cpu 68030",
        "kind": "cpu",
        "core": "68030",
    }
    assert results[2]["data"] == FMOVE_BYTES


def test_names_of_another_core_before_the_cpu_line_stay_names():
    """cpu の行の無い 68000 では、68030 のレジスターと命令の名前は普通の名前。"""
    assert p68k.assemble("fp0 equ 1\npmove: nop\n")[1] == NOP


# --------------------------------------------------------------------------
# エラー
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, line, message",
    [
        ("x: cpu 68030", 1, "a label cannot be put on the cpu line"),
        (".loop: cpu 68030", 1, "a label cannot be put on the cpu line"),
        (" cpu 0x68030", 1, "takes one core name (68000, 68030), not '0x68030'"),
        (" cpu 68000+30", 1, "not '68000+30'"),
        (" cpu '68030'", 1, "not \"'68030'\""),
        (" cpu 068030", 1, "not '068030'"),
        (" cpu 68030.0", 1, "not '68030.0'"),
        (" cpu 68030 foo", 1, "not '68030 foo'"),
        (" cpu 68030,", 1, "not '68030,'"),
        (" cpu", 1, "and nothing else"),
        (" cpu-68030", 1, "'cpu' must be followed by a blank, not '-'"),
        (" cpu(68030)", 1, "not '('"),
        (" cpu.w 68030", 1, "not '.'"),
        ("cpu equ 1", 1, "not 'equ 1'"),
        ("x: nop\n cpu 68030", 2, "may come before the cpu line"),
        (" org 0\n cpu 68030", 2, "may come before the cpu line"),
        (" dc.b 1\n cpu 68030", 2, "may come before the cpu line"),
        (" if 1\n cpu 68030\n endif", 2, "the cpu line cannot be inside if"),
        (" if 0\n else\n cpu 68030\n endif", 3, "the cpu line cannot be inside if"),
        (" if 0\n cpu foo\n endif", 2, "not 'foo'"),
        (" nop\n end\n cpu 68030", 3, "the cpu line cannot come after 'end'"),
        (" end\nx: cpu foo", 2, "a label cannot be put on the cpu line"),
    ],
)
def test_cpu_line_errors(source, line, message):
    """cpu の行のラベル、形、置き場所のエラー（読み飛ばす部分と end の後ろでも）。"""
    error = _error(source)
    assert error.line == line
    assert message in str(error)


def test_label_before_the_cpu_line_is_a_placement_error_first():
    """置き場所のエラーは、名前の確かめ直しより先（同じ cpu の行）。"""
    error = _error("fp0: nop\n cpu 68030")
    assert error.line == 2
    assert "may come before the cpu line" in str(error)


def test_second_cpu_line():
    """2 回目の cpu の行は、同じ値でもエラーで、1 回目の行を示す。"""
    error = _error(" cpu 68030\n cpu 68030")
    assert error.line == 2
    assert error.related == ((None, 1, " cpu 68030"),)
    assert "a second cpu line" in str(error)


def test_cpu_line_and_argument_differ():
    """cpu 引数と cpu の行が違えばエラー。"""
    error = _error(" cpu 68030\n nop", cpu="68000")
    assert "the cpu line names core 68030, but cpu='68000' was given" in str(error)


@pytest.mark.parametrize(
    "source, line, related, how",
    [
        ("fp0 equ 1\n cpu 68030", 2, (None, 1, "fp0 equ 1"), "defined"),
        (
            " ifdef fp0\n endif\n cpu 68030",
            3,
            (None, 1, " ifdef fp0"),
            "tested by ifdef",
        ),
        (
            " ifndef tc\n endif\n cpu 68030",
            3,
            (None, 1, " ifndef tc"),
            "tested by ifndef",
        ),
        ("fp0 equ 1\ntc equ 2\n cpu 68030", 3, (None, 1, "fp0 equ 1"), "defined"),
    ],
)
def test_names_rechecked_at_the_cpu_line(source, line, related, how):
    """cpu の行より前の名前が新しいコアで名前にできなければ、cpu の行と名前の行を示す。"""
    error = _error(source)
    assert error.line == line
    assert error.related == (related,)
    assert f"in core 68030; it was {how} before the cpu line" in str(error)


def test_recheck_comes_before_line_errors():
    """名前の確かめ直し（条件の段）は、前の行の名前のエラー（行の段）より先に出る。"""
    error = _error("nop equ 1\nfp0 equ 1\n cpu 68030")
    assert (error.line, error.related) == (3, ((None, 2, "fp0 equ 1"),))


def test_names_in_a_false_branch_are_not_rechecked():
    """読み飛ばす部分の定義と ifdef は、確かめ直しに入れない。"""
    source = " if 0\nfp0 equ 1\n ifdef tc\n endif\n endif\n cpu 68030\n nop\n"
    assert p68k.assemble(source)[1] == NOP


def test_names_after_the_cpu_line_use_the_new_core():
    """cpu の行の後ろでは、新しいコアの名前にできない語で確かめる（行の段）。"""
    error = _error(" cpu 68030\npmove: nop")
    assert error.line == 2
    assert "'pmove' is reserved (instruction name)" in str(error)


def test_cpu_line_in_chunk_after_end():
    """end の後ろのチャンクの cpu の行は、形を見ずに、end の後ろの行のエラー。"""
    with pytest.raises(
        p68k.SourceError, match="only blank lines and comments"
    ) as caught:
        p68k.assemble_chunks([("a", [" end"]), ("b", [" cpu foo"])])
    assert caught.value.related == (("a", 1, " end"),)
