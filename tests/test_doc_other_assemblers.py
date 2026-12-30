#!/usr/bin/env python3

"""「ほかのアセンブラとの違い」の文書（docs/other-assemblers.md）の p68k の値の検査。

文書の p68k の欄に書いたバイト列が、今の `assemble` の結果と同じであることを確かめる。
ほかのアセンブラの欄は、資料と実物で確かめたもので、ここでは確かめない。
"""

from pathlib import Path

import pytest

import p68k

DOC = Path(__file__).resolve().parents[1] / "docs" / "other-assemblers.md"

# (文書に書いた書き方, 組み立てるソース, 文書に書いた p68k のバイト列, cpu)
CASES = [
    ("`add.w #1,d0`", " add.w #1,d0", "d07c0001", None),
    ("`move.l #1,d0`", " move.l #1,d0", "203c00000001", None),
    ("`dc.b 'abc'`", " dc.b 'abc'", "616263", None),
    ("`dc.b 'a\\n'`", " dc.b 'a\\n'", "610a", None),
    ("`dc.w 'A'+1`", " dc.w 'A'+1", "0042", None),
    ("`dc.w 1 +2`", " dc.w 1 +2", "0003", None),
    ("`dc.w 1+2<<3`", " dc.w 1+2<<3", "0018", None),
    ("`dc.w 2>1`", " dc.w 2>1", "0001", None),
    ("`dc.w -1>0`", " dc.w -1>0", "0000", None),
    ('`"\\x4142"`', ' dc.b "\\x4142"', "413432", None),
    ('`"\\008"`', ' dc.b "\\008"', "0038", None),
    ('`"\\a"`', ' dc.b "\\a"', "07", None),
    ("`a: dc.w a-*,a-*`", "a: dc.w a-*,a-*", "00000000", None),
    ("`bra 0xFFFFFFFE`", " org 0\n bra 0xFFFFFFFE", "60fc", None),
    ("`sub.w #1,d0`", " sub.w #1,d0", "907c0001", None),
    ("`add.w #9,d0`", " add.w #9,d0", "d07c0009", None),
    ("`cmp.w #1,d0`", " cmp.w #1,d0", "b07c0001", None),
    ("`and.w #1,d0`", " and.w #1,d0", "c07c0001", None),
    ("`or.w #1,d0`", " or.w #1,d0", "807c0001", None),
    ("`move.w #0,d0`", " move.w #0,d0", "303c0000", None),
    ("`dc.w 'AB'`", " dc.w 'AB'", "4142", None),
    ("`dc.w 0xFFFFFFFF>0`", " dc.w 0xFFFFFFFF>0", "0001", None),
    ("`dc.l -1>>16`", " dc.l -1>>16", "ffffffff", None),
    ("`dc.w 2+2&1`", " dc.w 2+2&1", "0000", None),
    ("`fmove.s #1,fp0`", " fmove.s #1,fp0", "f23c44003f800000", "68030"),
    ("`fmove.s #bits(1),fp0`", " fmove.s #bits(1),fp0", "f23c440000000001", "68030"),
    ("`add #1,d0`", " add #1,d0", "d07c0001", None),
    ("`jmp 0xFFFF8000`", " jmp 0xFFFF8000", "4ef9ffff8000", None),
    ("`move.l (a0,d0),d1`", " move.l (a0,d0),d1", "22300000", None),
    ("`dc.s 1`", " dc.s 1", "3f800000", None),
    ("`dc.s INF_S`", "INF_S equ 0x7F800000\n dc.s INF_S", "4eff0000", None),
    (
        "`dc.s bits(INF_S)`",
        "INF_S equ 0x7F800000\n dc.s bits(INF_S)",
        "7f800000",
        None,
    ),
    ("`move d0,a0`", " move d0,a0", "3040", None),
    ("`move.w #'A'+1,d0`", " move.w #'A'+1,d0", "303c0042", None),
    ("`move.w #('A'),d0`", " move.w #('A'),d0", "303c0041", None),
    ("`dc.l 1+2<<3`", " dc.l 1+2<<3", "00000018", None),
]


@pytest.mark.parametrize("written, source, data, cpu", CASES)
def test_p68k_values_in_the_document(written, source, data, cpu):
    """文書の書き方とバイト列が文書にあり、`assemble` の結果と同じ。"""
    text = DOC.read_text(encoding="utf-8")
    assert written in text
    assert f"`{data}`" in text
    assert p68k.assemble(source + "\n", cpu=cpu)[1].hex() == data


@pytest.mark.parametrize(
    "source, message",
    [
        (' dc.b "\\q"', "unknown escape"),
        (" dc.b 1\n dc.w 2", "cannot be placed at the odd address 0x1"),
    ],
)
def test_forms_the_document_says_are_errors(source, message):
    """文書でエラーと書いた形は、エラーになる。"""
    with pytest.raises(p68k.SourceError, match=message):
        p68k.assemble(source + "\n")


def test_forward_branch_in_the_document():
    """文書の前方の分岐の例は、バイトの形の `6002` から始まる。"""
    text = DOC.read_text(encoding="utf-8")
    assert "`bra fin`" in text and "`6002`" in text
    data = p68k.assemble(" bra fin\n nop\nfin: nop\n")[1].hex()
    assert data == "6002" + "4e71" + "4e71"


def test_expression_values_in_the_document():
    """文書に書いた式の値（Python の整数で計算する）。"""
    assert p68k.assemble(" dc.w 0xFFFFFFFF>>16\n")[1].hex() == "ffff"
    assert p68k.assemble(" dc.l 0x80000000>>1\n")[1].hex() == "40000000"
    assert p68k.assemble(" dc.w ~0xFFFFFFFF==0\n")[1].hex() == "0000"
    assert p68k.assemble(" dc.l 1+1^3\n")[1].hex() == "00000001"
    assert p68k.assemble(" jmp (0xFF000000).l\n", cpu="68000")[1].hex() == (
        "4ef9ff000000"
    )
