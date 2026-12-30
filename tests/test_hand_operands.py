#!/usr/bin/env python3

"""手書きのオペランドの形（仕様 8.4、8.8）の検査。

手書きの形が、逆アセンブラの出す形（新しい形）で書いた行と同じバイト列になることを確かめる
（新しい形のワードは、命令の表の検査で確かめてある）。逆アセンブル出力では、手書きの形を読まない。
"""

import re

import pytest

import p68k

# 変位と行き先に使う名前
NAMES = "\nx equ 8\nlab: nop\n"


def _bytes(source, cpu="68030"):
    """名前の行を後ろに付けて組み立てたバイト列。

    Args:
        source (str): 命令の行（頭の空白は足す）。
        cpu (str): コア。

    Returns:
        bytes: バイト列。
    """
    return p68k.assemble(f" {source}{NAMES}", cpu=cpu)[1]


def _error(source, cpu="68030"):
    """組み立てて、エラーメッセージを返す。

    Args:
        source (str): 命令の行。
        cpu (str): コア。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _bytes(source, cpu)
    return str(caught.value)


# --------------------------------------------------------------------------
# 古い形 式(An)
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        ("move.l 8(a0),d0", "move.l (8,a0),d0"),
        ("move.l x(a0),d0", "move.l (x,a0),d0"),
        ("move.l 8(a0,d0.w),d1", "move.l (8,a0,d0.w),d1"),
        ("move.l 8(a0,d0),d1", "move.l (8,a0,d0.w),d1"),
        ("move.l (x+2)(a0),d0", "move.l (x+2,a0),d0"),
        ("move.l x+2(a0),d0", "move.l (x+2,a0),d0"),
        ("lea lab(pc),a0", "lea (lab,pc),a0"),
        ("lea lab+8(pc),a0", "lea (lab+8,pc),a0"),
        ("lea *+8(pc),a0", "lea (*+8,pc),a0"),
        ("lea lab(pc,d0.w),a0", "lea (lab,pc,d0.w),a0"),
    ],
)
def test_old_form(written, same):
    """古い形は、新しい形と同じ。"""
    assert _bytes(written, "68000") == _bytes(same, "68000")


@pytest.mark.parametrize(
    "source",
    [
        "move.l 8(pc),d0",
        "move.l 8(pc,d0.w),d0",
        "move.l x(pc),d0",
        "move.l lab-lab+8(pc),d0",
    ],
)
def test_old_form_relative_needs_one_address(source):
    """古い形のプログラムカウンター相対も、アドレスの数が 1 でなければエラー。"""
    assert "must use exactly one address" in _error(source)


@pytest.mark.parametrize(
    "source, message",
    [
        ("move.l x-(a0),d0", "'a0' is a register name, not a value"),
        ("move.l lab.w(a0),d0", "a size letter cannot be put on the displacement"),
    ],
)
def test_old_form_errors(source, message):
    """演算子で終わる式と、変位に付けたサイズ指定はエラー。"""
    assert message in _error(source)


# --------------------------------------------------------------------------
# 省いた変位と、インデックスの字
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        ("jmp (a0,d0.w)", "jmp (0,a0,d0.w)"),
        ("jmp (a0,d0)", "jmp (0,a0,d0.w)"),
        ("jmp (a1,a0)", "jmp (0,a1,a0.w)"),
        ("jmp (8,a0,d0)", "jmp (8,a0,d0.w)"),
        ("jmp (8,a0,d0*2)", "jmp (8,a0,d0.w*2)"),
        ("move.l (d0*2),d1", "move.l (d0.w*2),d1"),
        ("move.l ([8,a0],d0*4),d1", "move.l ([8,a0],d0.w*4),d1"),
        ("jmp (zpc,d0*2)", "jmp (zpc,d0.w*2)"),
    ],
)
def test_omitted_parts(written, same):
    """省いた変位は 0 の短い形、省いたインデックスの字は .w。"""
    assert _bytes(written) == _bytes(same)


def test_omitted_displacement_on_68000():
    """68000 でも、省いた変位は 0 の短い形。"""
    assert _bytes("jmp (a0,d0)", "68000") == _bytes("jmp (0,a0,d0.w)", "68000")
    assert _bytes("jmp (a0,d0)", "68000").startswith(bytes.fromhex("4ef00000"))


def test_relative_needs_the_address():
    """プログラムカウンター相対で、アドレスを省いた形はエラー。"""
    assert "write the address before 'pc': '(label,pc,d0.w)'" in _error("jmp (pc,d0)")


# --------------------------------------------------------------------------
# かっこの無い 式.w・式.l
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        ("jmp lab.w", "jmp (lab).w"),
        ("jmp lab.l", "jmp (lab).l"),
        ("jmp lab+2.w", "jmp (lab+2).w"),
        ("pea 'AB'.w", "pea ('AB').w"),
        ("move.l x.w,d0", "move.l (x).w,d0"),
        ("jmp *.w", "jmp (*).w"),
    ],
)
def test_absolute_letter_without_parentheses(written, same):
    """字は式全体に付き、`(式).w`・`(式).l` と同じ。"""
    assert _bytes(written) == _bytes(same)


@pytest.mark.parametrize(
    "source, message",
    [
        ("jmp lab.w+2", "unexpected '+' after the operand"),
        ("jmp lab.l-2", "unexpected '-' after the operand"),
        ("jmp lab .w", "write the size letter right after the address (.w)"),
        ("jmp lab.s", "absolute addresses take .w or .l, not '.s'"),
        ("jmp lab.b", "absolute addresses take .w or .l, not '.b'"),
        ("pea 'AB'.s", "absolute addresses take .w or .l, not '.s'"),
        ("bra lab.w", "cannot assemble"),
        ("dbf d0,lab.w", "cannot assemble"),
        ("move.l #lab.w,d0", "unexpected '.w' after the operand"),
        ("move.l (lab.w,a0),d0", "expected ')', found '.w'"),
    ],
)
def test_absolute_letter_errors(source, message):
    """字は絶対アドレスの最後にだけ、`.w`・`.l` だけを付けられる。"""
    assert message in _error(source)


# --------------------------------------------------------------------------
# リテラル（仕様 8.8）
# --------------------------------------------------------------------------


@pytest.mark.parametrize("source", ["pea #'Hello'", "lea #lab,a0", "pea #lab"])
def test_literal_suggests_relative_addressing(source):
    """即値をアドレスの所に書いた形はエラーで、ラベルとプログラムカウンター相対を促す。"""
    message = _error(source)
    assert "'#' gives a value, not a memory address" in message
    assert "'(label,pc)'" in message


def test_long_string_immediate_elsewhere():
    """アドレスを書く所でなければ、長い文字定数は今までどおりのエラー。"""
    assert "has more than 4 characters" in _error("move.l #'Hello',d0")


@pytest.mark.parametrize("source", ["pea 'Hell'", "lea 'AB',a0"])
def test_string_address_without_letter(source):
    """`#` の無い、文字定数だけのアドレスはエラーのまま。"""
    assert "is not a branch target or a memory address" in _error(source)


# --------------------------------------------------------------------------
# 欄より字の少ない文字定数（仕様 6.7）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, cpu, hint",
    [
        ("move.w #'A',d0", "68000", "write 0x0041, or 'A'<<8"),
        ("move.l #'ABC',d0", "68000", "write 0x00414243, or 'ABC'<<8"),
        ("move.l #'AB',d0", "68030", "write 0x00004142, or 'AB'<<16"),
        ("move.l ('A',a0),d0", "68000", "write 0x0041, or 'A'<<8"),
        ("move.l 'A'(a0),d0", "68000", "write 0x0041, or 'A'<<8"),
        ("link a6,#'A'", "68000", "write 0x0041, or 'A'<<8"),
        ("move.l (['A',a0],8),d0", "68030", "write 0x0041, or 'A'<<8"),
        ("move.l ([8,a0],'A'),d0", "68030", "write 0x0041, or 'A'<<8"),
    ],
)
def test_short_character_constant_is_an_error(source, cpu, hint):
    """欄より字の少ない文字定数はエラーで、右に詰めた数か、左に寄せる式を促す。"""
    message = _error(source, cpu)
    assert "is shorter than its field" in message
    assert hint in message


@pytest.mark.parametrize(
    "source, cpu, expected",
    [
        ("moveq #'a',d0", "68000", "7061"),
        ("cmp.b #'A',d0", "68000", "b03c0041"),
        ("cmp.w #'AB',d0", "68000", "b07c4142"),
        ("cmp.l #'TEXT',d0", "68000", "b0bc54455854"),
        ("move.l ('AB',a0),d0", "68000", "20284142"),
        ("move.l 'AB'(a0),d0", "68000", "20284142"),
        ("move.l ('A',a0,d0.w),d1", "68030", "22300041"),
        ("move.w #('A'),d0", "68000", "303c0041"),
        ("move.w #'A'+1,d0", "68000", "303c0042"),
        ("move.l (('A'),a0),d0", "68000", "20280041"),
    ],
)
def test_character_constant_that_fills_its_field(source, cpu, expected):
    """字の数と欄が合う形と、括弧で包んだ形と、式の一部は構わない。"""
    assert _bytes(source, cpu).hex() == expected + "4e71"  # 後ろの nop は NAMES の行


def test_short_character_constant_in_recovery_file():
    """逆アセンブル出力は文字定数を書かないので、このエラーは通常のソースだけ。"""
    with pytest.raises(p68k.SourceError):
        p68k.assemble(";!p68k 68000\n move.w #'A',d0\n")


# --------------------------------------------------------------------------
# 逆アセンブル出力
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        (" move.l 8(a0),d0", "the form 'x(register)' is not read in recovery files"),
        (" jmp (a0,d0.w)", "cannot assemble"),
        (" jmp (8,a0,d0)", "cannot assemble"),
        (" jmp 0x10.w", "unexpected '.w' after the operand"),
    ],
)
def test_recovery_files_read_only_the_new_forms(source, message):
    """逆アセンブル出力では、手書きの形を読まない。"""
    with pytest.raises(p68k.SourceError, match=re.escape(message)):
        p68k.assemble(f";!p68k 68030\n{source}\n")
