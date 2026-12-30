#!/usr/bin/env python3

"""サイズ指定が無いときの決め方と、オペランドで決まる別の命令（仕様 8.2、8.3）の検査。

決めた名前とサイズ指定で書いた行と、同じバイト列になることを確かめる（その行のワードは、命令の表の
検査で確かめてある）。書き換え先、データの形の字、既定の字は、コアのファイルの `assembler` の節の
データ。
"""

import pytest

import p68k
from p68k._tables import TABLES


def _bytes(source, cpu=None):
    """組み立てたバイト列。

    Args:
        source (str): 命令の行（頭の空白と行の終わりは足す）。
        cpu (str | None): `cpu` 引数。

    Returns:
        bytes: バイト列。
    """
    return p68k.assemble(f" {source}\n", cpu=cpu)[1]


def _error(source, cpu=None):
    """組み立てて、エラーメッセージを返す。

    Args:
        source (str): 命令の行。
        cpu (str | None): `cpu` 引数。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _bytes(source, cpu)
    return str(caught.value)


# --------------------------------------------------------------------------
# データ
# --------------------------------------------------------------------------


def test_data_of_the_assembler_section():
    """書き換え先、データの形の欄、既定の字は、コアのファイルのデータ。"""
    rules = TABLES["assembler"]
    assert rules["rewrites"] == {
        "add": ["adda", "addi", "addq"],
        "and": ["andi"],
        "cmp": ["cmpa", "cmpi", "cmpm"],
        "eor": ["eori"],
        "move": ["movea"],
        "or": ["ori"],
        "sub": ["suba", "subi", "subq"],
    }
    assert rules["data_format_fields"] == ["fmt"]
    assert rules["default_size"] == "w"


# --------------------------------------------------------------------------
# サイズ指定が無いとき（仕様 8.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same, cpu",
    [
        # 1 段目: 形でサイズが 1 つに決まる
        ("btst d0,(a0)", "btst d0,(a0)", None),
        ("fadd fp1,fp0", "fadd.x fp1,fp0", "68030"),
        ("fmovem fp0-fp7,-(a7)", "fmovem.x fp0-fp7,-(a7)", "68030"),
        ("fsne d0", "fsne.b d0", "68030"),
        ("fmovem fpcr/fpsr,-(a7)", "fmovem.l fpcr/fpsr,-(a7)", "68030"),
        ("fmovem (a0),fp0-fp7", "fmovem.x (a0),fp0-fp7", "68030"),
        ("mulu d0,d2-d1", "mulu.l d0,d2-d1", "68030"),
        ("divu d0,d2:d1", "divu.l d0,d2:d1", "68030"),
        ("andi #1,ccr", "andi #1,ccr", None),
        ("link a6,#-8", "link.w a6,#-8", None),
        ("chk (a0),d0", "chk.w (a0),d0", None),
        ("fmove (a0),fpcr", "fmove.l (a0),fpcr", "68030"),
        ("trapne", "trapne", "68030"),
        ("ftrapne", "ftrapne", "68030"),
        # 2 段目: 選べる字に .w があれば .w
        ("add d0,d1", "add.w d0,d1", None),
        ("clr (a0)", "clr.w (a0)", None),
        ("ext d0", "ext.w d0", None),
        ("adda d0,a0", "adda.w d0,a0", None),
        ("move d0,d1", "move.w d0,d1", None),
        ("movem d0-d7/a0-a6,-(a7)", "movem.w d0-d7/a0-a6,-(a7)", None),
        ("addq #1,d0", "addq.w #1,d0", None),
        ("movep d0,(8,a0)", "movep.w d0,(8,a0)", None),
        ("add #1,d0", "add.w #1,d0", None),
        ("trapne #5", "trapne.w #5", "68030"),
        ("ftrapne #5", "ftrapne.w #5", "68030"),
        ("chk2 (a0),d0", "chk2.w (a0),d0", "68030"),
        ("cas d0,d1,(a0)", "cas.w d0,d1,(a0)", "68030"),
        ("cas2 d0:d1,d2:d3,(a0):(a1)", "cas2.w d0:d1,d2:d3,(a0):(a1)", "68030"),
        ("mulu d0,d1", "mulu.w d0,d1", "68030"),
        ("chk (a0),d0", "chk.w (a0),d0", "68030"),
        ("link a6,#-8", "link.w a6,#-8", "68030"),
    ],
)
def test_size_without_letter(written, same, cpu):
    """字を省いた形は、決めた字で書いた形と同じバイト列。"""
    assert _bytes(written, cpu) == _bytes(same, cpu)


@pytest.mark.parametrize(
    "source",
    ["fadd (a0),fp0", "fmove #1,fp0", "ftst (a0)", "fmove fp0,(a0)"],
)
def test_data_format_letter_cannot_be_left_out(source):
    """3 段目: FPU のデータの形の字は、メモリーなどが相手なら省けない。"""
    assert "needs a size letter" in _error(source, "68030")
    assert "data format" in _error(source, "68030")


def test_branch_letters_are_lengths():
    """分岐の字は変位の長さ（仕様 8.1）。字の無い FBcc は、いちばん短い語の形。"""
    assert _bytes("fbne *+4", "68030") == _bytes("fbne.w *+4", "68030")


# --------------------------------------------------------------------------
# ただ 1 つのサイズと同じ字
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        ("moveq.l #1,d0", "moveq #1,d0"),
        ("lea.l (a0),a1", "lea (a0),a1"),
        ("pea.l (a0)", "pea (a0)"),
        ("swap.w d0", "swap d0"),
        ("exg.l d0,a1", "exg d0,a1"),
        ("exg.l a1,d0", "exg d0,a1"),
        ("scc.b d0", "scc d0"),
        ("andi.b #1,ccr", "andi #1,ccr"),
        ("andi.w #1,sr", "andi #1,sr"),
        ("bset.b d0,(a0)", "bset d0,(a0)"),
        ("bset.l d0,d1", "bset d0,d1"),
        ("dbf.w d0,x\nx:", "dbf d0,x\nx:"),
        ("dbra.w d0,x\nx:", "dbf d0,x\nx:"),
        ("move.w d0,sr", "move d0,sr"),
        ("asl.w (a0)", "asl (a0)"),
    ],
)
def test_the_only_size_letter_is_accepted(written, same):
    """字の無い形のサイズと同じ字は受け付ける。"""
    assert _bytes(written) == _bytes(same)


@pytest.mark.parametrize(
    "source, message",
    [
        ("moveq.w #1,d0", "the only size of this form is .l"),
        ("bset.l d0,(a0)", "the only size of this form is .b"),
        ("nop.w", "this form takes no size letter"),
        ("rts.w", "this form takes no size letter"),
        ("jmp.l (a0)", "this form takes no size letter"),
        ("unlk.w a6", "this form takes no size letter"),
    ],
)
def test_other_letters_are_errors(source, message):
    """違う字と、サイズの無い命令の字はエラー。"""
    assert message in _error(source)


# --------------------------------------------------------------------------
# オペランドで決まる別の命令（仕様 8.3）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        ("add.w d0,a0", "adda.w d0,a0"),
        ("move.l a0,a1", "movea.l a0,a1"),
        ("cmp.l d0,a0", "cmpa.l d0,a0"),
        ("cmp.w (a0)+,(a1)+", "cmpm.w (a0)+,(a1)+"),
        ("eor.w #1,d0", "eori.w #1,d0"),
        ("move.l #1,a0", "movea.l #1,a0"),
        ("and #1,ccr", "andi #1,ccr"),
        ("or.b #1,(a0)", "ori.b #1,(a0)"),
        ("sub.l d0,a0", "suba.l d0,a0"),
        # サイズを決めてから書き換える
        ("add d0,a0", "adda.w d0,a0"),
        ("move d0,a0", "movea.w d0,a0"),
        ("cmp d0,a0", "cmpa.w d0,a0"),
        ("eor #1,d0", "eori.w #1,d0"),
    ],
)
def test_rewritten_instruction(written, same):
    """書いた名前で組み立てられなければ、形の当たる 1 つの命令にする。"""
    assert _bytes(written) == _bytes(same)


def test_written_instruction_comes_first():
    """書いた名前で組み立てられれば、書き換えない（短くするための書き換えもしない）。"""
    assert _bytes("add.l #0x1234,d0") == bytes.fromhex("d0bc00001234")
    assert _bytes("add.w #1,d0") == bytes.fromhex("d07c0001")


@pytest.mark.parametrize(
    "source, names",
    [
        ("add #1,(a0)", "'addi', 'addq'"),
        ("add.w #1,(a0)", "'addi', 'addq'"),
        ("add.w #9,(a0)", "'addi', 'addq'"),
        ("add.l #4,a7", "'adda', 'addq'"),
        ("add.w #1,a0", "'adda', 'addq'"),
        ("sub.w #1,(a0)", "'subi', 'subq'"),
    ],
)
def test_more_than_one_instruction(source, names):
    """形の当たる命令が 2 つ以上なら、値で 1 つに絞れてもエラー。"""
    assert f"fits more than one instruction ({names}); write one of them" in _error(
        source
    )


def test_rewritten_instruction_needs_the_written_size():
    """書き換え先に書いた字が無ければエラーで、ほかの字は試さない。"""
    assert "cannot assemble 'cmp.b d0,a0'" in _error("cmp.b d0,a0")


def test_recovery_files_read_the_written_form_only():
    """逆アセンブル出力では、字を省いた形も書き換えも読まない。"""
    for source in (" add d0,d1", " add.w d0,a0", " moveq.l #1,d0"):
        with pytest.raises(p68k.SourceError, match="cannot assemble"):
            p68k.assemble(f";!p68k 68000\n{source}\n")
