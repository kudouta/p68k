#!/usr/bin/env python3

"""逆アセンブル出力（ヘッダー行のあるソース。仕様 4 章）の検査。

ソースは、`|` で行を区切って書く。ヘッダー行（`;!p68k 68030` など）は、道具が足す。
"""

import pytest

import p68k
from p68k._assembly import assemble_lines
from p68k._decoder import BytesMemory
from p68k._errors import SourceError
from p68k._instructions import InstructionSet
from p68k._lines import read
from p68k._tables import TABLES
from p68k.frontend import cpu_names, make_core

_CORES = ("68000", "68030")
_BASE = 0x1000


def _program(source, cpu="68030"):
    """ヘッダー行を足して組み立てる。

    Args:
        source (str): `|` で行を区切ったソース（ヘッダー行を除く）。
        cpu (str): コアの名前。

    Returns:
        Program: 組み立てた結果。
    """
    lines = [f";!p68k {cpu}", *source.split("|")]
    return assemble_lines(read([(None, lines)], None, cpu_names()), make_core(cpu))


def _hex(source, cpu="68030"):
    """組み立てて、置いたバイト列の 16 進を返す。

    Args:
        source (str): ソース。
        cpu (str): コアの名前。

    Returns:
        str: バイト列の 16 進。
    """
    return _program(source, cpu).image(0)[1].hex()


def _error(source, cpu="68030"):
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


def _round_trip(data, cpu, labels=()):
    """逆アセンブラの出力を組み立て直し、元のバイト列になるかを確かめる。

    Args:
        data (bytes): バイト列（`_BASE` に置く）。
        cpu (str): コアの名前。
        labels (Iterable[int]): ラベルを付けるアドレス。

    Returns:
        str: 逆アセンブラの出力。
    """
    names = {a: f"L_{a:08X}" for a in labels}
    text = p68k.disassemble(data, base=_BASE, cpu=cpu, labels=names)
    lines = read([(None, text.splitlines())], None, cpu_names())
    program = assemble_lines(lines, make_core(cpu))
    assert program.image(0) == (_BASE, data), text
    return text


# --------------------------------------------------------------------------
# 逆アセンブラの出力を組み立て直す
# --------------------------------------------------------------------------


@pytest.mark.parametrize("cpu", _CORES)
@pytest.mark.parametrize("high", range(16))
def test_disassembler_output_assembles_back(cpu, high):
    """読める 1 ワード目（7 つおき）を並べた出力を組み立て直すと、元のバイト列になる。

    命令の頭すべてにラベルを付け、行き先とプログラムカウンター相対のラベルも通す。
    """
    core = make_core(cpu)
    data, starts = bytearray(), []
    for first in range(high << 12, (high + 1) << 12, 7):
        words = bytes([first >> 8, first & 255, 0, 18, 0, 52, 0, 86]) + bytes(16)
        address = _BASE + len(data)
        instruction = core.decode(BytesMemory(words, address), address)
        if instruction is None:
            continue
        starts.append(address)
        data += words[: instruction.length]
    if data:
        _round_trip(bytes(data), cpu, starts)


@pytest.mark.parametrize(
    ("words", "expected", "labels"),
    [
        # 符号付きのインデックスの変位
        ("20300880", "move.l (-0x80,a0,d0.l),d0", ()),
        # サイズ指定の無い分岐は 1 バイトの変位
        ("6002", "bra 0x1004", ()),
        ("60000002", "bra.w 0x1004", ()),
        # dbcc はワードの変位だけで、サイズ指定は無い
        ("51c8fffe", "dbf d0,L_00001000", (_BASE,)),
        # movem の並びは、番号の続くものを範囲にする
        ("48e7c0c0", "movem.l d0-d1/a0-a1,-(a7)", ()),
        # プログラムカウンター相対は、アドレスの数か、ラベル
        ("41fa0006", "lea (0x1008,pc),a0", ()),
        ("41fa00064e714e714e71", "lea (L_00001008,pc),a0", (_BASE + 8,)),
        # bd だけの形と、インデックスの `*1`（長い形）
        ("41f001e00006", "lea (0x6),a0", ()),
        ("223001200012", "move.l (0x12,a0,d0.w*1),d1", ()),
        ("22300122000000c8", "move.l ([0x0,a0,d0.w*1],0xC8),d1", ()),
        # ラベルは `L_` と 8 桁の大文字の 16 進
        ("6000fffe", "bra.w L_00001000", (_BASE,)),
    ],
)
def test_disassembler_forms(words, expected, labels):
    """逆アセンブラが、逆アセンブル出力の読む形で出す（仕様 4 章の前提）。"""
    data = bytes.fromhex(words)
    text = _round_trip(data, "68030", labels)
    assert expected in [line.strip() for line in text.splitlines()]


def test_wrapped_relative_address():
    """自分の位置からの変位で 0 より前を指すプログラムカウンター相対は、32 ビットで回した数で出る。"""
    data = bytes.fromhex("41fb0880")
    text = p68k.disassemble(data, base=16, cpu="68030")
    assert "lea (0xFFFFFF92,pc,d0.l),a0" in text
    program = assemble_lines(
        read([(None, text.splitlines())], None, cpu_names()), make_core("68030")
    )
    assert program.image(0) == (16, data)


# --------------------------------------------------------------------------
# 書き方の揺れ
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (" MOVE.L D0,D1", "2200"),
        (" Move.L d0 , d1 ; comment", "2200"),
        (" moveq #$7f,d0", "707f"),
        (" moveq #127,d0", "707f"),
        (" moveq #-1,d0", "70ff"),
        (" moveq #+1,d0", "7001"),
        (" move.l (sp)+,d0", "201f"),
        ("lab: bra lab", "60fe"),
        ("lab:| bra lab", "60fe"),
        (" dc.b 1,2,-3", "0102fd"),
        (" dc.w $1234", "1234"),
        (" movem.l d1/d0,-(a7)", "48e7c000"),
        (" movem.l d1/d0,-(sp)", "48e7c000"),
        (" movem.l a1/d0-d2,(a0)", "48d00207"),
        (" movem.l d0/d1/d2/a1,(a0)", "48d00207"),
        (" fmovem.x fp3/fp1,-(a7)", "f227e00a"),
        (" fmovem.l fpsr/fpcr,(a0)", "f210b800"),
    ],
)
def test_variations(source, expected):
    """大文字と小文字、`$`、10 進、空白、コメント、符号 1 つ、`sp`、並びの順と 1 つずつの書き方を読む。"""
    assert _hex(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (" lea (L),a0|L:", "41f001e00006"),
        (" jmp (L).l|L:", "4ef900000006"),
        (" move.w (L).w,d0|L:", "30380004"),
        (" lea (L,pc),a0|L:", "41fa0002"),
        (" lea (L,zpc),a0|L:", "41fb01e00006"),
        (" bra.w L|L:", "60000002"),
    ],
)
def test_labels_in_address_fields(source, expected):
    """ラベルは、逆アセンブラがラベルを出す欄（行き先、絶対アドレス、プログラムカウンター相対、bd）に書ける。"""
    assert _hex(source) == expected


def test_no_address_count():
    """逆アセンブル出力では、プログラムカウンター相対にアドレスの数を書ける（数の確かめは通常のソースだけ）。"""
    assert _hex(" lea (0x8,pc),a0") == "41fa0006"


def test_bit_numbers_are_not_checked():
    """逆アセンブル出力では、余りに頼るビット番号も読む（逆アセンブラはそのまま出す）。"""
    assert _hex(" btst #18,(a0)") == "08100012"


# --------------------------------------------------------------------------
# エラー
# --------------------------------------------------------------------------

_WRITER = "write this in a writer file"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        # レジスターリスト
        (" movem.l d0/d0,(a0)", "'d0' is written twice in the register list"),
        (" movem.l sp/a7,(a0)", "'a7' and 'sp' are the same register in the list"),
        (" movem.l d1-d0,(a0)", "the range 'd1-d0' runs backward"),
        (" movem.l d0-d0,(a0)", "the range 'd0-d0' has the same register at both ends"),
        (" movem.l a7-sp,(a0)", "the range 'a7-sp' has the same register at both ends"),
        (" movem.l d0-a1,(a0)", "the range 'd0-a1' crosses register kinds"),
        (" movem.l d0-d2-d4,(a0)", "the range 'd0-d2-d4' has more than two ends"),
        (" fmovem.l fpcr-fpsr,(a0)", "write 'fpcr/fpsr' with '/', not '-'"),
        (" fmovem.l fpsr/fpcr/fpsr,(a0)", "'fpsr' is written twice"),
        # ラベルを書けない欄
        (" moveq #L,d0|L:", "a name (L) cannot be written here in a recovery file"),
        (" dc.w L|L:", "a name (L) cannot be written here"),
        (" org L|L:", "a name (L) cannot be written here"),
        (" move.l (L,a0),d0|L:", "a name (L) cannot be written here"),
        (" move.l ([0x0,a0],L),d0|L:", "a name (L) cannot be written here"),
        # 式と文字列
        (
            " bra L+2|L:",
            "expressions are not read in recovery files; write a number or a label",
        ),
        (
            " moveq #1+1,d0",
            "expressions are not read in recovery files; write a number",
        ),
        (" moveq #- -1,d0", "expressions are not read"),
        (" moveq #'A',d0", "strings are not read in recovery files"),
        (" dc.b 'abc'", "strings are not read in recovery files"),
        # ローカルラベル
        (".loc: nop", "local labels such as '.loc' are not read in recovery files"),
        (" bra .loc", "local labels such as '.loc' are not read in recovery files"),
        ("@loc: nop", "a name cannot start with '@' (@loc)"),
        (" bra @loc", "a name cannot start with '@' (@loc)"),
        # 通常のソースの機能
        (" x set 3", "'set': recovery files"),
        (" x reg d0", "'reg': recovery files"),
        # equ は、数だけを、最初の org・ラベル・dc・命令より前に（仕様 4 章）
        ("x equ 1+1", "expressions are not read in recovery files; write a number"),
        ("x equ y|y equ 1", "a name (y) cannot be written here"),
        (
            " nop|x equ 1",
            "'equ' lines come before the first org, label, dc or instruction",
        ),
        ("L:|x equ 1", "'equ' lines come before the first org"),
        ("x equ 1| move.l #x,d0", "a name (x) cannot be written here"),
        ("x equ 1| dc.w x", "a name (x) cannot be written here"),
        ("dbra equ 1", "'dbra' is reserved (instruction alias)"),
        ("x equ 1|x:", "'x'"),
        (" if 1", "'if': recovery files"),
        (" endif", "'endif': recovery files"),
        (" end", "'end': recovery files"),
        (" cpu 68000", "'cpu': recovery files"),
        (" ds.b 4", "'ds': recovery files"),
        (" dcb.b 4,0", "'dcb': recovery files"),
        (" even", "'even': recovery files"),
        (" balign 4", "'balign': recovery files"),
        (" assert 1", "'assert': recovery files"),
        # 逆アセンブラの出さないサイズ指定
        (" dc.s 0", "'dc.s' is not read in recovery files; dc takes .b, .w or .l"),
        (" move.x d0,d1", "cannot assemble 'move.x d0,d1'"),
    ],
)
def test_errors(source, message):
    """逆アセンブル出力のエラー。"""
    assert message in str(_error(source))


def test_conditions_are_not_read():
    """逆アセンブル出力には条件の段が無く、読み飛ばす部分も無い（`if` の行そのものがエラー）。"""
    error = _error(" if 0| nop| endif")
    assert error.line == 2


# --------------------------------------------------------------------------
# 逆アセンブラの引数と config を使った出力（本物の 68000 の表）
# --------------------------------------------------------------------------

# 0x1000: 分岐（0x1006 へ）、0x1002: 4 バイトの命令、0x1006 から: 68000 では読めないワードと文字
_LISTED = bytes.fromhex("60040C400010FFFF4142434445")
# 0xF0F1 は戻らないワード、0xF0F2 は後ろに 2 ワードが続くワード（68000 では、どちらも読めないワード）
_TRAPS = {
    "high": {
        "range": (0xF000, 0xFFFF),
        "mask": 0xF0FF,
        "names": {
            0xF0F1: {"name": "_Quux", "flow": "noreturn"},
            0xF0F2: {"name": "_Zap", "words": 2},
        },
    }
}


def _listed(data, cpu="68000", base=_BASE, **options):
    """逆アセンブラの出力を、公開する入口で組み直す。

    Args:
        data (bytes): バイト列。
        cpu (str): コアの名前。
        base (int): 置くアドレス。
        **options: p68k.disassemble のほかの引数。

    Returns:
        str: 逆アセンブラの出力。
    """
    text = p68k.disassemble(data, base, cpu=cpu, **options)
    assert p68k.assemble(text) == (base, data), text
    return text


@pytest.mark.parametrize(
    "data, options",
    [
        (_LISTED, {}),
        (_LISTED, {"next_words": {"zz": (0xFF00, 0xFFFF)}}),
        (_LISTED[:6] + bytes.fromhex("F0F1F4F1F0F3"), {"next_words": _TRAPS}),
        (bytes.fromhex("F0F10C400010"), {"next_words": _TRAPS}),
        (bytes.fromhex("F0F2111122220C400010"), {"next_words": _TRAPS}),
        (_LISTED, {"data_ranges": [(_BASE + 2, _BASE + 5)]}),
        (
            _LISTED,
            {
                "dump": True,
                "labels": {_BASE + 2: "frob_here"},
                "comments": {
                    _BASE + 2: "a note",
                    _BASE + 6: {"block": "first\nsecond", "line": "x"},
                },
            },
        ),
        (
            bytes.fromhex("010203") * 2,
            {"data_ranges": [{"range": (_BASE, _BASE + 5), "fmt": "b w"}]},
        ),
        (
            bytes.fromhex("010203"),
            {
                "data_ranges": [{"range": (_BASE, _BASE + 2), "fmt": "b w"}],
                "comments": {_BASE + 2: "here"},
            },
        ),
    ],
)
def test_listing_options_assemble_back(data, options):
    """名前、戻らないワード、データの範囲と書式、ダンプ、ラベルの名前、コメントを付けても組み直せる。"""
    _listed(data, **options)


@pytest.mark.parametrize(
    "base, operand", [(0xFFFFFFF0, "(-0x10).w"), (0x10, "(L_00000010).w")]
)
def test_signed_absolute_address_assembles_back(base, operand):
    """符号付きの絶対アドレスの欄は、数でもラベルでも組み直せる。"""
    data = bytes.fromhex("4EF8") + (base & 0xFFFF).to_bytes(2, "big")
    assert f"    jmp {operand}" in _listed(data, "68030", base)


def test_vector_labels_assemble_back():
    """例外ベクターの中身をラベルで出した `dc.l` を組み直す。"""
    data = (0x1000).to_bytes(4, "big") + (_BASE + 8).to_bytes(4, "big")
    _listed(data + bytes.fromhex("4E714E75"), "68030", vectors=2, entries=(_BASE + 8,))


def test_data_format_labels_assemble_back():
    """書式の 32 ビットの値をラベルで出した `dc.l` を組み直す。"""
    data = bytes.fromhex("01020300001000")
    _listed(data, data_ranges=[{"range": (_BASE, _BASE + 6), "fmt": "b w l"}])


def test_equ_names_assemble_back():
    """`equ` の行と、絶対アドレスの欄の `equ` の名前を組み直す。"""
    _listed(bytes.fromhex("4EF900012000"), equ={0x12000: "Far"})


def test_equ_and_named_dc():
    """`名前 equ 数` の名前は、ラベルを書ける欄と `dc.l` に書ける（逆アセンブラの出す形。仕様 4 章）。"""
    source = (
        "; memo|Low equ 0x10|Far equ 0x2000  ; outside| org 0x1000"
        "| move.b (Low).w,d0| dc.l Low,L|L: bsr.l Far| lea (Low,pc),a0| jmp (Far).l"
    )
    assert _hex(source) == ("10380010000000100000100c61ff00000ff241faeffc4ef900002000")


def test_instruction_aliases_are_reserved():
    """命令の別名は、先の命令がコアにあれば名前にできない（仕様 5.2、8.6）。"""
    assert p68k.assemble("traphs: dc.b 1\n") == (0, b"\x01")
    for source in ("dbra: dc.b 1", "bhs equ 1", "traphs: dc.b 1"):
        with pytest.raises(SourceError, match="instruction alias"):
            p68k.assemble(source, cpu="68030")
    names = InstructionSet(make_core("68030")).names
    assert set(TABLES["assembler"]["instruction_aliases"].values()) <= names


def test_disassembler_refuses_what_cannot_assemble_back():
    """逆アセンブラは、dc の受けない書式の字と、名前にできない名前を断る（仕様 4 章）。"""
    for options in (
        {"data_ranges": [{"range": (_BASE, _BASE + 3), "fmt": "s"}]},
        {"labels": {_BASE: "dbra"}},
        {"labels": {_BASE: "Elseif"}},
        {"equ": {0x10: "sp"}},
    ):
        with pytest.raises(ValueError):
            p68k.disassemble(bytes(4), _BASE, cpu="68030", **options)
