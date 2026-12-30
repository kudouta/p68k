#!/usr/bin/env python3

"""奇数のアドレス（仕様 11 章。通常のソース）の検査。

バイトより大きい行を奇数のアドレスに置くことと、流れを変える命令の奇数の行き先はエラー。
逆アセンブル出力は、どちらもそのまま読む。
"""

import pytest

import p68k


def _assemble(source, cpu="68030"):
    """`|` を行の区切りにして組み立てる。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        tuple[int, bytes]: 始まりのアドレスとバイト列。
    """
    return p68k.assemble(source.replace("|", "\n") + "\n", cpu=cpu)


def _error(source, cpu="68030"):
    """組み立てて、エラーを返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _assemble(source, cpu)
    return caught.value


# --------------------------------------------------------------------------
# 置く所
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line, what",
    [
        (" nop", "the instruction"),
        (" dc.w 2", "'dc.w'"),
        (" dc.l 2", "'dc.l'"),
        (" dc.w 'AB'", "'dc.w'"),
        (" dcb.w 2,1", "'dcb.w'"),
        (" dcb.l 1,1", "'dcb.l'"),
        (" ds.w 1", "'ds.w'"),
        (" ds.l 1", "'ds.l'"),
        (" ds.w 0", "'ds.w'"),
        (" dcb.w 0,1", "'dcb.w'"),
    ],
)
def test_larger_than_a_byte_at_an_odd_address(line, what):
    """バイトより大きい行は、個数によらず、奇数のアドレスに置けない。

    浮動小数点の `dc.s`・`dc.d`・`dc.x` は、読めるようになる段 8 で足す。
    """
    error = _error(f" dc.b 1|{line}")
    assert error.line == 2
    assert str(error) == (
        f"line 2: {what} cannot be placed at the odd address 0x1;"
        " put 'even' or 'balign 2' before it"
    )


@pytest.mark.parametrize(
    "source, data",
    [
        (" dc.b 1| dc.b 2", "0102"),
        (" dc.b 1| dcb.b 2,7", "010707"),
        (" dc.b 1| ds.b 1| dc.b 2", "010002"),
        (" dc.b 1| dc.b 'abc'", "01616263"),
        (" dc.b 1| even| dc.w 2", "01000002"),
        (" dc.b 1| balign 2| nop", "01004e71"),
        (" org 0x1001|lab: dc.b 1", "01"),
    ],
)
def test_bytes_and_alignment_are_fine(source, data):
    """`dc.b`・`dcb.b`・`ds.b`、文字列、奇数への `org`、奇数のラベルは構わない。"""
    assert _assemble(source)[1].hex() == data


def test_recovery_file_reads_odd_addresses():
    """逆アセンブル出力は、奇数のアドレスの命令とデータをそのまま読む。"""
    assert _assemble(";!p68k 68030| dc.b 1| nop| dc.w 2", None)[1].hex() == (
        "014e710002"
    )


def test_width_comes_before_the_odd_address():
    """同じ行では、置いたバイトのアドレスの幅のエラーを、奇数のアドレスより先に出す。"""
    error = _error(" org 0xFFFFFF|lab: nop", "68000")
    assert "outside the address range" in str(error)


# --------------------------------------------------------------------------
# 流れを変える命令の行き先
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, destination",
    [
        (" bra X|X equ 0x1001", "0x1001"),
        (" bsr.w X|X equ 0x1003", "0x1003"),
        (" bne X|X equ 0x1001", "0x1001"),
        (" bra.s X|X equ 0x11", "0x11"),
        (" dbf d0,X|X equ 0x1003", "0x1003"),
        (" fbne X|X equ 0x3", "0x3"),
        (" fdbne d0,X|X equ 0x3", "0x3"),
        (" jmp 0x1001", "0x1001"),
        (" jmp (0x1001).w", "0x1001"),
        (" jsr (0x10001).l", "0x10001"),
        (" jsr -1", "0xffffffff"),
        (" jmp (lab,pc)| dc.b 1|lab: dc.b 1", "0x5"),
        (" jmp (lab,pc,d0.w)| dc.b 1|lab: dc.b 1", "0x5"),
        (" jmp ([lab,pc])| dc.b 1|lab: dc.b 1", "0x7"),
    ],
)
def test_odd_destination(source, destination):
    """分岐、DBcc、FBcc、FDBcc、jmp、jsr の奇数の行き先はエラー。"""
    error = _error(source)
    assert error.line == 1
    assert str(error) == (
        f"line 1: the destination {destination} is odd;"
        " instructions must be at even addresses"
    )


@pytest.mark.parametrize(
    "source",
    [
        " lea 0x1001,a0",
        " pea (lab,pc)|lab: dc.b 1",
        " move.l (lab,pc),d0| dc.b 1|lab: dc.b 1",
        " jmp (8,a0)",
        " jmp 0x1000",
        " bra X|X equ 0x1002",
    ],
)
def test_other_fields_are_not_checked(source):
    """lea・pea と、ほかの命令のプログラムカウンター相対の欄、偶数の行き先はエラーにしない。"""
    _assemble(source)


def test_recovery_file_reads_odd_destinations():
    """逆アセンブル出力は、奇数の行き先の命令もそのまま読む。"""
    assert _assemble(";!p68k 68030| jmp (0x1001).w", None)[1].hex() == "4ef81001"


def test_odd_destination_comes_before_reach():
    """奇数で届かない `bra.s` は、奇数の行き先のエラー（仕様 3.9）。"""
    error = _error(" org 0x1000| bra.s X|X equ 0x2001")
    assert "the destination 0x2001 is odd" in str(error)


def test_odd_address_comes_before_the_destination():
    """同じ行では、奇数のアドレスのエラーを、欄のエラーより先に出す。"""
    error = _error(" dc.b 1| bra.s X|X equ 0x2001")
    assert "cannot be placed at the odd address 0x1" in str(error)
