#!/usr/bin/env python3

"""通常のソースの命令の行（仕様 3.8、5.2、6.5、6.8、8.1、8.4、8.5）の検査。

ソースは、`|` で行を区切って書く。
"""

import pytest

from p68k._assembly import INSTRUCTION_LINE, assemble_lines
from p68k._errors import LineError, SourceError
from p68k._instructions import (
    ABSOLUTE,
    DISPLACEMENT,
    FIELD,
    IMMEDIATE,
    RELATIVE,
    TARGET,
    InstructionSet,
    Slot,
)
from p68k._lines import read
from p68k._tokenizer import tokenize
from p68k.frontend import cpu_names, make_core


def _program(source, cpu="68000"):
    """組み立てる。

    Args:
        source (str): `|` で行を区切ったソース。
        cpu (str): コアの名前。

    Returns:
        Program: 組み立てた結果。
    """
    lines = read([(None, source.split("|"))], None, cpu_names())
    return assemble_lines(lines, make_core(cpu))


def _hex(source, cpu="68000"):
    """組み立てて、置いたバイト列の 16 進を返す。

    Args:
        source (str): ソース。
        cpu (str): コアの名前。

    Returns:
        str: バイト列の 16 進（隙間は 0）。
    """
    return _program(source, cpu).image(0)[1].hex()


def _error(source, cpu="68000"):
    """組み立てのエラー。

    Args:
        source (str): ソース。
        cpu (str): コアの名前。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(SourceError) as info:
        _program(source, cpu)
    return info.value


def _shape(text, cpu="68030"):
    """オペランドを読み、欄を `<種類:式>` にした字にする。

    Args:
        text (str): オペランドの字。
        cpu (str): コアの名前。

    Returns:
        str: 読んだ形。
    """
    tokens = tokenize(" x " + text)[1:]
    operands = InstructionSet(make_core(cpu)).read_operands("x", tokens, 0)
    return "".join(
        f"<{p.kind}:{''.join(t.text for t in p.tokens)}>" if isinstance(p, Slot) else p
        for p in operands.parts
    )


# --------------------------------------------------------------------------
# 命令とレジスターの名前（仕様 5.2、8.5）
# --------------------------------------------------------------------------


def test_names_come_from_the_core():
    """命令とレジスターの名前は、選んだコアの命令の表から集める。"""
    small = InstructionSet(make_core("68000"))
    large = InstructionSet(make_core("68030"))
    assert {"nop", "move", "bra", "beq", "dbf", "dbne"} <= small.names
    assert "bfextu" not in small.names
    assert {"bfextu", "cas2", "fmove", "pmove"} <= large.names
    assert {"d0", "d7", "a7", "sp", "pc", "sr", "ccr", "usp"} <= small.registers
    assert "fp0" not in small.registers
    assert {"fp7", "fpcr", "vbr", "zpc", "crp", "tt1"} <= large.registers
    assert large.relative_bases == {"pc"}


def test_register_alias():
    """`sp` は `a7` の別名（仕様 8.5）。"""
    assert _hex(" move.l d0,-(sp)") == _hex(" move.l d0,-(a7)")
    assert _hex(" MOVE.L D0,-(SP)") == _hex(" move.l d0,-(a7)")


@pytest.mark.parametrize(
    "source, word, kind",
    [
        ("d0: nop", "d0", "register name"),
        ("SP equ 1", "SP", "register name"),
        ("nop:", "nop", "instruction name"),
        ("bne equ 2", "bne", "instruction name"),
    ],
)
def test_names_that_cannot_be_defined(source, word, kind):
    """命令とレジスターの名前は、名前にできない（仕様 5.2）。"""
    assert f"{word!r} is reserved ({kind})" in str(_error(source))


def test_names_of_the_other_core_can_be_defined():
    """選んだコアに無い名前は、名前にできる。"""
    assert _hex("fp0 equ 1| dc.b fp0") == "01"
    assert "is reserved" in str(_error("fp0 equ 1| dc.b fp0", "68030"))


# --------------------------------------------------------------------------
# オペランドの形（仕様 8.4）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, shape",
    [
        ("d0,d1", "d0,d1"),
        ("#1,d0", f"#<{IMMEDIATE}:1>,d0"),
        ("(a0)+,-(SP)", "(a0)+,-(a7)"),
        ("(8,a0),d0", f"(<{DISPLACEMENT}:8>,a0),d0"),
        ("(lab,pc),a0", f"(<{RELATIVE}:lab>,pc),a0"),
        ("(lab+2,pc,d0.w*4),a0", f"(<{RELATIVE}:lab+2>,pc,d0.w*4),a0"),
        ("(lab).w", f"(<{ABSOLUTE}:lab>).w"),
        ("(lab).L", f"(<{ABSOLUTE}:lab>).l"),
        ("lab", f"<{TARGET}:lab>"),
        ("(1+2)*4", f"<{TARGET}:(1+2)*4>"),
        ("d0-d7/a0-a6,-(sp)", "d0-d7/a0-a6,-(a7)"),
        ("fpcr/fpsr,-(a7)", "fpcr/fpsr,-(a7)"),
        ("d0{0:32},d1", f"d0{{<{FIELD}:0>:<{FIELD}:32>}},d1"),
        ("fp0,(a0){#3}", f"fp0,(a0){{#<{FIELD}:3>}}"),
        ("d0:d1,d2:d3,(a0):(a1)", "d0:d1,d2:d3,(a0):(a1)"),
        (
            "([8,a0,d0.w*2],4),d0",
            f"([<{DISPLACEMENT}:8>,a0,d0.w*2],<{DISPLACEMENT}:4>),d0",
        ),
        (
            "([lab,pc],d0.w*2,4),d0",
            f"([<{RELATIVE}:lab>,pc],d0.w*2,<{DISPLACEMENT}:4>),d0",
        ),
        ("(zpc,d0.w*2)", "(zpc,d0.w*2)"),
        ("()", "()"),
    ],
)
def test_operand_shapes(text, shape):
    """オペランドを、字と欄に分ける。レジスターは小文字にし、別名を直す。"""
    assert _shape(text) == shape


@pytest.mark.parametrize(
    "text, message",
    [
        ("(lab)", "'(lab)' is not read as a memory address; write lab for a branch"),
        ("(0x6)", "write 0x6 for a branch target, or (0x6).w or (0x6).l"),
        ("(8,a0,d0.l*1),d1", "remove '*1' from the index"),
        ("(8,a0,d0.w*SCALE),d1", "write the index scale as a number"),
        ("(8,a0,d0 .w),d1", "write the size letter right after 'd0' (.w)"),
        ("(lab) .w", "write the size letter right after ')' (.w)"),
        ("(lab).b", "absolute addresses take .w or .l, not '.b'"),
        ("'AB'", "a string 'AB' is not a branch target"),
        ("lab.w(a0)", "a size letter cannot be put on the displacement"),
        ("(pc,d0.w)", "write the address before 'pc': '(label,pc,d0.w)'"),
        ("lab .w", "write the size letter right after the address (.w)"),
        ("lab.s", "absolute addresses take .w or .l, not '.s'"),
        ("x-(a0)", "'a0' is a register name, not a value"),
        ("#d0+1", "'d0' is a register name, not a value"),
        ("d0+1", "unexpected '+' after the operand"),
        ("#1,", "missing operand"),
        ("d0.w", "unexpected '.w' after the register 'd0'"),
        ("(8,a0", "expected ')', found the end of the line"),
    ],
)
def test_operand_errors(text, message):
    """オペランドの形のエラー。"""
    with pytest.raises(LineError) as info:
        _shape(text)
    assert message in str(info.value)


# --------------------------------------------------------------------------
# 命令をワードにする
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, data",
    [
        (" nop", "4e71"),
        (" move.l d0,d1", "2200"),
        ("start: moveq #-1,d0| bra start", "70ff60fc"),
        (" bra fin| nop|fin: rts", "60024e714e75"),
        (" lea (lab,pc),a0|lab: dc.w 1", "41fa00020001"),
        (" dbf d0,loop|loop: nop", "51c800024e71"),
        (" rts| bra *", "4e7560fe"),
        (" move.l #X,d0|X equ 5", "203c00000005"),
        (" move.l #lab,d0|lab: nop", "203c000000064e71"),
        (" moveq #X,d0|X equ lab|lab: nop", "70024e71"),
        (" moveq #lab-top,d0|top:| dc.b 1,2,3|lab:", "7003010203"),
        (" movem.l d0-d7/a0-a6,-(sp)", "48e7fffe"),
        (" jmp (lab).w|lab: nop", "4ef800044e71"),
        (" jmp (-2).w", "4ef8fffe"),
        (" move.w d0 ,d1", "3200"),
    ],
)
def test_instructions(source, data):
    """命令をワードにする。ラベルの付いた命令の行も読む。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "source, data",
    [
        (" move.l (8,a0,d0.w*2),d1", "22300208"),
        (" bfextu d0{0:32},d1", "e9c01000"),
        (" bfextu d0{d1:d2},d3", "e9c03862"),
        (" fmovem.x fp0-fp7,-(sp)", "f227e0ff"),
        (" fmovem.l fpcr/fpsr,-(a7)", "f227b800"),
        (" movec vbr,d0", "4e7a0801"),
        (" cas2.l d0:d1,d2:d3,(a0):(a1)", "0efc808090c1"),
        (" move.l ([8,a0,d0.w*2],4),d0", "2030032200080004"),
        (" jmp (zpc,d0.w*2)", "4efb0390"),
        (" fmove.p fp0,(a0){#3}", "f2106c03"),
        (" pmove crp,(a0)", "f0104e00"),
        ("W equ 8| bfextu d0{2:W},d1", "e9c01088"),
    ],
)
def test_instructions_of_68030(source, data):
    """68030 の命令（ビットフィールド、FPU、MMU、メモリー間接）。"""
    assert _hex(source, "68030") == data


def test_field_takes_constants_defined_before():
    """ビットフィールドと k-factor の欄は、前で定義した定数だけ（行の段）。"""
    error = _error(" bfextu d0{X:8},d1|X equ 4", "68030")
    assert "'X' is not a constant defined before this line" in str(error)
    error = _error(" bfextu d0{lab:8},d1|lab:", "68030")
    assert "'lab' is not a constant defined before this line" in str(error)


@pytest.mark.parametrize(
    "source, data",
    [
        (" move.w #-1,d0", "303cffff"),
        (" move.w #0xffff,d0", "303cffff"),
        (" move.b #-128,d0", "103c0080"),
        (" move.b #255,d0", "103c00ff"),
        (" cmp.b #-1,d0", "b03c00ff"),
        (" move.l #-1,d0", "203cffffffff"),
        (" move.w #X,d0|X equ -2", "303cfffe"),
    ],
)
def test_immediates_signed_or_unsigned(source, data):
    """サイズ指定で長さの決まる即値は、符号付きでも符号なしでも受け付ける（仕様 3.8）。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "source", [" move.w #-32769,d0", " move.w #65536,d0", " move.b #-129,d0"]
)
def test_immediates_out_of_range(source):
    """どちらにも入らない即値はエラー。"""
    assert f"cannot assemble {source.strip()!r}" in str(_error(source))


@pytest.mark.parametrize(
    "source, cpu, message",
    [
        (" btst #8,(a0)", "68000", "the bit number 8 is outside 0 to 7"),
        (" btst #8,(a0)", "68030", "the bit number 8 is outside 0 to 7"),
        (" bset #32,d0", "68000", "the bit number 32 is outside 0 to 31"),
        (
            " btst #X,(a0)|X equ lab+8|lab:",
            "68000",
            "the bit number 12 is outside 0 to 7",
        ),
    ],
)
def test_bit_numbers(source, cpu, message):
    """ビット番号は、相手のサイズのビットの数より小さく（仕様 3.8）。"""
    assert message in str(_error(source, cpu))


def test_bit_numbers_in_range():
    """範囲の中のビット番号は読む。"""
    assert _hex(" btst #7,(a0)| btst #31,d0") == "081000070800001f"


@pytest.mark.parametrize(
    "source, message",
    [
        (" move .w d0,d1", "write the size letter right after 'move' (.w)"),
        (" move.w(a0),d1", "put a blank between 'move.w' and '('"),
        (" move.q d0,d1", "unknown size letter '.q'"),
        (" nop.w", "'nop.w': this form takes no size letter"),
        (" moveq #300,d0", "cannot assemble 'moveq #300,d0'"),
        (" add.w #1,lab|lab:", "fits more than one instruction ('addi', 'addq')"),
        (" bra .loop", "local labels such as '.loop' are not available yet"),
        (" move.l #X,d0|X equ 4|X equ 5", "'X' is already defined"),
    ],
)
def test_instruction_line_errors(source, message):
    """命令の行のエラー（行の段）。"""
    error = _error(source)
    assert message in str(error)


def test_cannot_assemble_shows_the_values():
    """組み立てられないエラーは、値を入れた字も示す。"""
    error = _error(" bra.s lab| ds.b 200|lab: nop")
    assert "cannot assemble 'bra.s lab' (as 'bra 202')" in str(error)


# --------------------------------------------------------------------------
# 行き先と絶対アドレスの範囲（仕様 8.1）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        (" bra.w -2", "the target -0x2 is outside 0x0 to 0xffffffff"),
        ("LOW equ -2| bra.w LOW", "the target -0x2 is outside"),
        (" lea (-8,pc),a0", "the target -0x8 is outside"),
        (
            " jmp (-32769).w",
            "the absolute address (.w) -0x8001 is outside -0x8000 to 0x7fff",
        ),
        (" jmp (-2).l", "the absolute address (.l) -0x2 is outside 0x0 to 0xffffffff"),
        (" bra lab+0x100000000|lab:", "the target 0x100000002 is outside"),
        (" move.w (lab).w,d0| org 0x8000|lab:", "the absolute address (.w) 0x8000"),
    ],
)
def test_target_and_absolute_ranges(source, message):
    """行き先と絶対アドレスの値の範囲は、式の値で決める。回さない。"""
    assert message in str(_error(source))


def test_unmarked_range_is_a_row_stage_error():
    """印の無い値の範囲は行の段。名前の段のエラー（後ろの行）より先に出る。"""
    error = _error(" bra.w -2| dc.b undef")
    assert error.line == 1


# --------------------------------------------------------------------------
# アドレスの数（仕様 8.4）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        " lea (8,pc),a0",
        " lea (lab-top,pc),a0|top:|lab:",
        " lea (lab*1,pc),a0|lab:",
        " lea (-lab,pc),a0|lab:",
        " move.l (-lab,pc,d0.w),d1|lab:",
        " lea (lab+lab,pc),a0|lab:",
        " lea (X,pc),a0|X equ 8",
    ],
)
def test_address_count_must_be_one(source):
    """プログラムカウンター相対の欄の、アドレスの数は 1（最後のパス）。"""
    assert "must use exactly one address" in str(_error(source))


@pytest.mark.parametrize(
    "source",
    [
        " lea (lab+2,pc),a0|lab: dc.w 1,2",
        " lea (lab+(fin-top)*2,pc),a0|lab:|top:|fin:",
        " lea (X,pc),a0|X equ lab|lab:",
        " lea (X-2,pc),a0|X equ lab+2|lab:",
        " lea (*+2,pc),a0",
    ],
)
def test_address_count_of_one(source):
    """ラベルと `*` は 1、定数は 0、`equ` は右辺の数。"""
    _program(source)


def test_names_stage_comes_before_the_address_count():
    """名前の段のエラーは、アドレスの数のエラーより先（仕様 3.9）。"""
    error = _error(" lea (X,pc),a0|X equ undef+lab|lab:")
    assert error.line == 2
    assert "undefined name 'undef'" in str(error)


# --------------------------------------------------------------------------
# 回（仕様 6.5、6.8）
# --------------------------------------------------------------------------


def test_lengths_grow():
    """届かなければ、長い形に伸ばす（68030 のプログラムカウンター相対）。"""
    data = _hex(" lea (lab,pc),a0| ds.b 100000|lab: nop", "68030")
    assert data.startswith("41fb0170000186a6")
    assert data.endswith("4e71")
    assert _hex(" lea (lab,pc),a0|lab: nop", "68030") == "41fa00024e71"


def test_lengths_grow_with_forward_names():
    """後ろの名前の値は、行の段では仮の 0。回でその値が入らなければ伸ばす。"""
    data = _hex(" move.l (X,a0,d0.w*2),d1|X equ lab| ds.b 130|lab:", "68030")
    assert len(data) // 2 == 6 + 130
    assert data.startswith("2230032000880000")


def test_index_without_scale_grows():
    """スケールを書かないインデックス付きも、変位が 8 ビットに入らなければ長い形に伸ばす（仕様 8.1）。"""
    data = _hex(" move.l (X,a0,d0.w),d1|X equ lab| ds.b 130|lab:", "68030")
    assert data.startswith("2230012000880000")


def test_words_of_the_final_pass():
    """前方のラベルを引く命令は、最後のパスの値でワードにする。"""
    assert _hex(" bra.w lab| ds.b 200|lab: nop").startswith("600000ca")


# --------------------------------------------------------------------------
# 行ごとの結果（仕様 3.10）
# --------------------------------------------------------------------------


def test_instruction_results():
    """命令の行は、ラベル、アドレス、バイト列を持つ。"""
    results = _program("start: moveq #1,d0| bra start").results
    assert [r.kind for r in results] == [INSTRUCTION_LINE, INSTRUCTION_LINE]
    assert (results[0].label, results[0].address, results[0].data) == (
        "start",
        0,
        bytes.fromhex("7001"),
    )
    assert (results[1].label, results[1].address, results[1].data) == (
        None,
        2,
        bytes.fromhex("60fc"),
    )


# --------------------------------------------------------------------------
# レジスターリスト（仕様 8.5）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "expected", "cpu"),
    [
        (" movem.l a1/d0,-(sp)", "48e78040", "68000"),
        (" movem.l d0/a1,-(a7)", "48e78040", "68000"),
        (" movem.l d2/d0-d1,(a0)", "48d00007", "68000"),
        (" fmovem.x fp1/fp3,-(a7)", "f227e00a", "68030"),
        (" fmovem.l fpsr/fpcr,(a0)", "f210b800", "68030"),
        # 並びの欄でない所の `-` と `:` は、書いたまま
        (" mulu.l d0,d2-d1", "4c001402", "68030"),
        (" divu.l d0,d2:d1", "4c401402", "68030"),
    ],
)
def test_register_lists(source, expected, cpu):
    """通常のソースでも、並びの順と 1 つずつの書き方を、逆アセンブラの出す形にそろえて読む。"""
    assert _hex(source, cpu) == expected


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (" movem.l d0/d0,(a0)", "'d0' is written twice in the register list"),
        (" movem.l sp/a7,(a0)", "'a7' and 'sp' are the same register in the list"),
        (" movem.l d1-d0,(a0)", "the range 'd1-d0' runs backward"),
        (" movem.l d0-a1,(a0)", "the range 'd0-a1' crosses register kinds"),
    ],
)
def test_register_list_errors(source, message):
    """通常のソースの並びのエラー。"""
    assert message in str(_error(source))
