#!/usr/bin/env python3

"""長さを選ぶ所（仕様 8.1、6.5。通常のソース）の検査。

字の無い分岐、字の無い絶対アドレス、スケールを書かないインデックスの長い形は、回ごとに、届くいちばん短い形に
伸ばし、戻さない。期待するバイト列は、長さを書いた形（`bra.w`、`(式).l` など）と比べるか、
PRM の命令の形から手で組んだもの。
"""

import pytest

import p68k


def _assemble(source, cpu="68030"):
    """`|` を行の区切りにして組み立てる。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str): コア。

    Returns:
        tuple[int, bytes]: 始まりのアドレスとバイト列。
    """
    return p68k.assemble(source.replace("|", "\n") + "\n", cpu=cpu)


def _hex(source, cpu="68030"):
    """組み立てたバイト列の 16 進。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str): コア。

    Returns:
        str: 16 進の字。
    """
    return _assemble(source, cpu)[1].hex()


def _error(source, cpu="68030"):
    """組み立てて、エラーメッセージを返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str): コア。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _assemble(source, cpu)
    return str(caught.value)


# --------------------------------------------------------------------------
# 字の無い分岐
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same, cpu",
    [
        (" bra lab| nop|lab: nop", " bra.s lab| nop|lab: nop", "68000"),
        (" bra lab|lab: nop", " bra.w lab|lab: nop", "68000"),
        (" bra lab| ds.b 200|lab: nop", " bra.w lab| ds.b 200|lab: nop", "68000"),
        (" bsr lab| ds.b 200|lab: nop", " bsr.w lab| ds.b 200|lab: nop", "68000"),
        (" bne lab| ds.b 40000|lab: nop", " bne.l lab| ds.b 40000|lab: nop", "68030"),
        (" fbne lab|lab: nop", " fbne.w lab|lab: nop", "68030"),
        (
            " fbne lab| ds.b 40000|lab: nop",
            " fbne.l lab| ds.b 40000|lab: nop",
            "68030",
        ),
    ],
)
def test_branch_takes_the_shortest_reaching_form(written, same, cpu):
    """字の無い分岐は、届く中でいちばん短い形。変位 0 はワード、FBcc はワードから。"""
    assert _hex(written, cpu) == _hex(same, cpu)


def test_byte_letters():
    """`.s` と `.b` は、整数の分岐のバイトの形。"""
    assert _hex(" bra.s lab| nop|lab: nop") == "60024e714e71"
    assert _hex(" bra.b lab| nop|lab: nop") == "60024e714e71"


@pytest.mark.parametrize(
    "source, cpu",
    [
        (" bra.s lab| ds.b 200|lab: nop", "68030"),
        (" bra.s lab|lab: nop", "68030"),
        (" bra lab| ds.b 40000|lab: nop", "68000"),
        (" fbne.s lab|lab: nop", "68030"),
    ],
)
def test_branch_errors(source, cpu):
    """書いた長さで届かない分岐、68000 でワードでも届かない分岐、FBcc の `.s` はエラー。"""
    assert "cannot assemble" in _error(source, cpu)


@pytest.mark.parametrize(
    "source",
    [
        " org 0| bra 0xFFFFFFFE",
        " org 0| bra 0xFFFFFFFE+0",
        "X equ 0xFFFFFFFE| org 0| bra X",
    ],
)
def test_number_targets_wrap(source):
    """印の無い値の行き先は、32 ビットで回して差を計算する。"""
    assert _hex(source) == "60fc"


# --------------------------------------------------------------------------
# 字の無い絶対アドレス
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, data",
    [
        (" jmp 0x1234", "4ef81234"),
        (" jmp 0x12346", "4ef900012346"),
        (" move.l 0xFFFF8000,d0", "2039ffff8000"),
        (" jmp -2", "4ef8fffe"),
        (" pea -8", "4878fff8"),
        (" jsr -2", "4eb8fffe"),
        (" jmp *", "4ef80000"),
        ("top: nop|fin: lea fin-top,a0", "4e7141f80002"),
        ("top: nop|fin: lea top-fin,a0", "4e7141f8fffe"),
        (" jmp lab|lab: nop", "4ef800044e71"),
        (" move.l lab+2,d0|lab: nop", "203800064e71"),
    ],
)
def test_absolute_without_letter(source, data):
    """値が -0x8000〜0x7FFF なら .w、そうでなければ .l。負の値は .w の符号を広げたアドレス。"""
    assert _hex(source) == data


def test_absolute_grows_with_the_label():
    """印の付いた値は .w から始め、入らなければ .l に伸ばす。"""
    assert _hex(" org 0x7FF0| jmp lab| ds.b 100|lab: nop")[:12] == "4ef90000805a"


def test_each_absolute_has_its_own_length():
    """1 つの命令の 2 つの絶対アドレスは、欄ごとに長さを選ぶ。"""
    data = _hex(" move.w X,Y|X equ 0x10|Y equ 0x20000")
    assert data == "33f8" + "0010" + "00020000"


@pytest.mark.parametrize(
    "source", [" jmp -0x8001", " jmp 0x100000000", " jmp X|X equ -0x8001"]
)
def test_absolute_out_of_range(source):
    """-0x8000〜0xFFFFFFFF の外はエラー（印の付いた値は最後のパスで）。"""
    assert "is outside -0x8000 to 0xffffffff" in _error(source)


# --------------------------------------------------------------------------
# インデックス付きの変位と、bd・od
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, same",
    [
        (" jmp (200,a0,d0.w)", " jmp (200,a0,d0.w*1)"),
        (" jmp ([200,a0],d0.w)", " jmp ([200,a0],d0.w*1)"),
        (" jmp (8,a0,d0.w)", " jmp (8,a0,d0.w)"),
    ],
)
def test_index_long_form(written, same):
    """8 ビットに入らない変位は長い形。通常のソースの `*1` は書けないので、逆アセンブル出力と比べる。"""
    assert _hex(written) == p68k.assemble(f";!p68k 68030\n{same}\n")[1].hex()


def test_index_long_form_relative():
    """プログラムカウンター相対のインデックス付きも、8 ビットに入らなければ長い形。"""
    assert _hex(" jmp (lab,pc,d0.w)| ds.b 200|lab: nop")[:12] == "4efb012000cc"


def test_index_long_form_on_68000():
    """68000 では、8 ビットに入らない変位はエラーのまま。"""
    assert "cannot assemble" in _error(" jmp (200,a0,d0.w)", "68000")


def test_written_outer_displacement_starts_at_word():
    """書いた od は、後ろの名前でもワードの形から始める。"""
    assert _hex(" jmp ([a0],X)|X equ 4") == "4ef001520004"


# --------------------------------------------------------------------------
# 回（仕様 6.5 の例）
# --------------------------------------------------------------------------


def test_branch_reaches_after_another_grows():
    """`jmp` が伸びた後の回で届く `bra.s` は読む。"""
    data = _hex(" org 0| jmp Y| ds.b 122| bra.s 256|Y equ 0x10000")
    assert data[:12] == "4ef900010000"
    assert data[-4:] == "607e"


def test_branch_that_stops_reaching():
    """1 回目に届いても、最後のパスに届かない `bra.s` はエラー。"""
    assert "cannot assemble 'bra.s 0'" in _error(
        " org 0| jmp Y| ds.b 122| bra.s 0|Y equ 0x10000"
    )


@pytest.mark.parametrize(
    "names",
    [
        "X equ lab+0/(fin-0x1006)",
        "X0 equ lab+0/(fin-0x1006)|X equ X0",
        "X0 equ lab+0/(fin-0x1006)|X equ X0-X0+0x1008",
    ],
)
def test_provisional_values_do_not_grow(names):
    """仮の値 0 を通した欄は、そのパスでは伸ばさない（別の equ と演算を通っても同じ）。"""
    data = _hex(f" org 0x1000| bra X| jmp Y|lab:|fin:|{names}|Y equ 0x10000")
    assert data == "6006" + "4ef900010000"


def test_marked_targets_do_not_wrap():
    """印の付いた値の行き先は、値そのものから引く。途中のパスだけ届いて伸びることは無い。"""
    data = _hex(
        " org 0| bra X| org 0x1000| jmp Y|fin:"
        "|X equ 0x100000100-(fin-0x1004)*0x80000040|Y equ 0x10000"
    )
    assert data[:4] == "607e"


def test_fields_waiting_for_each_other():
    """届く形が無い欄どうしが待つと、成り立つ長さの組があってもエラー。

    仕様 6.5 の例と同じソースで確かめる。
    """
    source = " org 0| jmp X| bra far|lab:| org 32774|far:|X equ 0x7FF8+lab"
    assert "cannot assemble 'bra far'" in _error(source, "68000")
    written = " org 0| jmp (X).l| bra far|lab:| org 32774|far:|X equ 0x7FF8+lab"
    assert _hex(written, "68000")[:20] == "4ef90000800260007ffe"
