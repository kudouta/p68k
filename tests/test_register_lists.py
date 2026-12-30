#!/usr/bin/env python3

"""`reg`（レジスターの組の名前。仕様 7 章、8.5、3.10）の検査。"""

import pytest

import p68k


def _hex(source, cpu="68030"):
    """`|` を行の区切りにして組み立て、バイト列を 16 進で返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        str: バイト列の 16 進。
    """
    return p68k.assemble(source.replace("|", "\n") + "\n", cpu=cpu)[1].hex()


def _error(source, cpu="68030"):
    """組み立てて、エラーを返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _hex(source, cpu)
    return caught.value


# --------------------------------------------------------------------------
# 使う形
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, written",
    [
        ("saved reg d3-d7/a2-a4| movem.l saved,-(a7)", " movem.l d3-d7/a2-a4,-(a7)"),
        ("saved reg d3-d7/a2-a4| movem.l (a7)+,saved", " movem.l (a7)+,d3-d7/a2-a4"),
        ("saved reg d0| movem.l saved/d1,-(a7)", " movem.l d0/d1,-(a7)"),
        ("a reg d0|b reg a/d1| movem.l b,-(a7)", " movem.l d0-d1,-(a7)"),
        ("a reg d0|b reg d1| movem.l a/b,-(a7)", " movem.l d0-d1,-(a7)"),
        ("Saved reg D0| movem.l Saved,-(a7)", " movem.l d0,-(a7)"),
        ("f reg fp7/fp0| fmovem.x f,-(a7)", " fmovem.x fp0/fp7,-(a7)"),
        ("c reg fpcr/fpsr| fmovem.l c,-(a7)", " fmovem.l fpcr/fpsr,-(a7)"),
        ("c reg fpiar/fpcr| fmovem.l (a7)+,c", " fmovem.l (a7)+,fpcr/fpiar"),
        (" if 1|saved reg d0| endif| movem.l saved,-(a7)", " movem.l d0,-(a7)"),
    ],
)
def test_register_list_names_are_expanded(source, written):
    """並びの欄の `reg` の名前は、組のレジスターを書いたのと同じ。"""
    assert _hex(source) == _hex(written)


def test_register_list_name_on_the_68000():
    """68000 でも、整数のレジスターの組を使える。"""
    assert _hex("saved reg d0/a6| movem.l saved,-(a7)", "68000") == "48e78002"


def test_reg_line_after_the_cpu_line():
    """`cpu` の行の後ろの `reg` は、そのコアのレジスターで読む。"""
    written = _hex(" cpu 68030| fmovem.x fp0,-(a7)", None)
    assert _hex(" cpu 68030|f reg fp0| fmovem.x f,-(a7)", None) == written


def test_reg_name_is_defined_for_ifdef():
    """`reg` の名前は、`ifdef` で定義した名前に数える。"""
    assert _hex("saved reg d0| ifdef saved| nop| endif") == "4e71"


# --------------------------------------------------------------------------
# 定義の行のエラー
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        ("a reg d0/d0", "'d0' is written twice in the register list"),
        ("b reg d3-d1", "the range 'd3-d1' runs backward"),
        ("b reg d0-d0", "the range 'd0-d0' has the same register at both ends"),
        ("b reg d0-a1", "the range 'd0-a1' crosses register kinds"),
        ("c reg sp/a7", "'a7' and 'sp' are the same register in the list"),
        ("a reg d0|b reg a/d0", "'d0' is written twice in the register list"),
        ("a reg pc", "'pc' cannot be put in a register list"),
        ("a reg sr", "'sr' cannot be put in a register list"),
        ("a reg ccr", "'ccr' cannot be put in a register list"),
        ("a reg usp", "'usp' cannot be put in a register list"),
        ("a reg vbr", "'vbr' cannot be put in a register list"),
        ("a reg tc", "'tc' cannot be put in a register list"),
        ("a reg d0/X", "undefined name 'X'"),
        ("X equ 1|a reg d0/X", "'X' is not a register list name"),
        ("lab: nop|a reg lab", "'lab' is not a register list name"),
        ("g reg g/d0", "undefined name 'g'"),
        (
            "a reg d0/fp0",
            "a register list holds one kind of register;"
            " 'd0' and 'fp0' are of different kinds",
        ),
        (
            "a reg fpcr/fpsr/d0",
            "a register list holds one kind of register;"
            " 'fpcr' and 'd0' are of different kinds",
        ),
        ("k reg fpcr-fpiar", "write 'fpcr/fpiar' with '/', not '-'"),
        (
            "saved reg d0|s reg saved-d7",
            "the range 'saved-d7' has a register list name for one end",
        ),
        (
            "saved reg d0|s reg d0-saved",
            "the range 'd0-saved' has a register list name for one end",
        ),
        ("x: saved reg d0", "a label cannot be put on a line of 'reg'"),
        ("saved reg.l d0", "'reg' takes no size letter"),
        ("saved reg", "'reg' needs a register list"),
        ("saved reg d0,d1", "unexpected ',' after the register list"),
        ("saved reg #1", "expected a register, found '#'"),
        ("saved reg d0|saved: nop", "'saved' is already defined"),
        ("lab: nop|lab reg d0", "'lab' is already defined"),
        ("d0 reg d1", "'d0' is reserved"),
    ],
)
def test_definition_line_errors(source, message):
    """`reg` の行のエラーは、その行のエラー。"""
    error = _error(source)
    assert message in str(error)
    assert error.line == source.count("|") + 1


def test_later_list_in_a_definition():
    """後ろで定義する組を引けば、定義の無い名前（引いた定義の行のエラー）。"""
    error = _error("h reg i/d0|i reg d1")
    assert str(error) == "line 1: undefined name 'i'"


@pytest.mark.parametrize("source", ["a reg fp0", "a reg fpcr"])
def test_floating_point_registers_on_the_68000(source):
    """68000 の `fp0`・`fpcr` はレジスターでないので、定義の行のエラー。"""
    assert "undefined name" in str(_error(source, "68000"))


def test_reg_line_before_the_cpu_line():
    """`cpu` の行より前の `reg` は、`cpu` の行の置き場所のエラー（条件の段）。"""
    error = _error("f reg fp0| cpu 68030", "68000")
    assert "may come before the cpu line" in str(error)


# --------------------------------------------------------------------------
# 使う行のエラー
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        ("saved reg d0| movem.l saved/d0,-(a7)", "'d0' is written twice"),
        (
            "saved reg d0| movem.l saved-d7,-(a7)",
            "has a register list name for one end",
        ),
        ("f reg fp0| movem.l f,-(a7)", "cannot assemble 'movem.l f,-(a7)'"),
        ("d reg d0/d1| fmovem.x d,-(a7)", "cannot be listed together here"),
        ("c reg fpcr/fpsr| fmovem.x c,-(a7)", "cannot assemble"),
        (
            "saved reg d0| move.l saved,d0",
            "'saved' is a register list name and cannot be used inside expressions",
        ),
        (
            "saved reg d0| btst #8,saved",
            "'saved' is a register list name and cannot be used inside expressions",
        ),
    ],
)
def test_use_line_errors(source, message):
    """使う行のエラーは、使った行のエラー。"""
    error = _error(source)
    assert message in str(error)
    assert error.line == 2


@pytest.mark.parametrize(
    "source",
    [
        " movem.l saved,-(a7)|saved reg d0",
        " movem.l (a0),saved|saved reg d1",
        "Z equ saved|saved reg d0",
        " dc.l saved|saved reg d0",
    ],
)
def test_used_before_its_definition(source):
    """定義の行より前で使った `reg` の名前は、使った行のエラー（行の段）。"""
    error = _error(source)
    assert (
        str(error) == "line 1: register list name 'saved' is used before its definition"
    )


def test_used_before_its_definition_is_a_row_error():
    """定義より前で使ったエラーは行の段なので、後ろの行の行の段のエラーより先に出る。"""
    error = _error(" movem.l saved,-(a7)| dc.b 1/0|saved reg d0")
    assert "line 1: register list name 'saved' is used before" in str(error)
    error = _error(" dc.b 1/0| movem.l saved,-(a7)|saved reg d0")
    assert "line 1: division by zero" in str(error)


@pytest.mark.parametrize(
    "source",
    [
        " movem.l saved,-(a7)| if 0|saved reg d0| endif",
        " if 0|saved reg d0| endif| movem.l saved,-(a7)",
        "Z equ saved| if 0|saved reg d0| endif",
    ],
)
def test_reg_in_a_false_branch_is_not_a_definition(source):
    """読み飛ばす部分の `reg` は定義に数えないので、使えば定義の無い名前（名前の段）。"""
    assert "undefined name 'saved'" in str(_error(source))


def test_recovery_files_have_no_reg():
    """逆アセンブル出力では、`reg` はエラー。"""
    with pytest.raises(p68k.SourceError, match="recovery files"):
        p68k.assemble(";!p68k 68030\nsaved reg d0\n", cpu=None)


# --------------------------------------------------------------------------
# 行ごとの結果
# --------------------------------------------------------------------------


def test_results_of_reg_lines():
    """`reg` の行の結果は、書いたとおりの名前と、小文字にそろえた組のレジスター。"""
    lines = ["Saved reg D0", "h reg A0/D0", "g reg sp", "k reg fpiar/fpcr"]
    results = p68k.assemble_chunks([("m", lines)], cpu="68030")
    assert [(r["kind"], r["name"], r["registers"]) for r in results] == [
        ("reg", "Saved", ("d0",)),
        ("reg", "h", ("d0", "a0")),
        ("reg", "g", ("a7",)),
        ("reg", "k", ("fpcr", "fpiar")),
    ]
    assert set(results[0]) == {
        "source",
        "line",
        "text",
        "kind",
        "name",
        "registers",
    }
