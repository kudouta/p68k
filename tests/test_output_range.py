#!/usr/bin/env python3

"""逆アセンブルの出す範囲（`output_range`）と、範囲の中を命令として読む指定（`as_code`）の検査。

* 範囲だけの出力も、組み直すと、範囲を含む所のバイト列に戻る
* 範囲の中で使う外の名前だけを、ソースの頭に equ で並べる
* 範囲にかかる命令は、全体を出す
* `as_code` は範囲の中のデータの指定だけを無視する
* 使えない範囲は ValueError で止める
"""

import pytest

import p68k
from p68k.__main__ import main

BASE = 0x1000
# 範囲の中と外を互いに指す、短いプログラム（値は架空）
SOURCE = """
    org 0x1000
start:
    bsr.w helper
    lea (table,pc),a0
    bra.b last
helper:
    move.w (0x9000).l,d0
    rts
table:
    dc.w 0x4E71
    dc.l last
last:
    rts
"""
START, DATA = p68k.assemble(SOURCE)
END = BASE + len(DATA)
SUB, TABLE, LAST = 0x100A, 0x1012, 0x1018
OPTIONS = {
    "base": BASE,
    "cpu": "68000",
    "data_ranges": [{"range": (TABLE, LAST - 1), "fmt": "w l"}],
    "labels": {SUB: "helper", TABLE: "table"},
    "comments": {TABLE: "values"},
    "equ": {0x9000: {"name": "PORT", "comment": "port"}, 0xA000: "OTHER"},
}


def _output(first, last, **options):
    """範囲を逆アセンブルする。

    Args:
        first (int): 範囲の始まり。
        last (int): 範囲の終わり（含む）。
        **options: p68k.disassemble の引数（OPTIONS に足すか、置き換える）。

    Returns:
        str: ソース。
    """
    return p68k.disassemble(DATA, output_range=(first, last), **{**OPTIONS, **options})


@pytest.mark.parametrize("as_code", [False, True])
def test_every_range_reassembles(as_code):
    """どの範囲の出力も、範囲をすべて含む、元と同じバイト列に組み直せる。"""
    assert START == BASE
    for first in range(BASE, END):
        for last in range(first, END):
            start, image = p68k.assemble(_output(first, last, as_code=as_code))
            assert start <= first and last < start + len(image)
            assert image == DATA[start - BASE : start - BASE + len(image)]


def test_outside_names_used_in_the_range_become_equ():
    """範囲の中で使う外の名前だけを equ で並べる。渡した equ のコメントも付ける。"""
    assert _output(BASE, SUB - 1).splitlines() == [
        ";!p68k 68000",
        "helper equ 0x100A",
        "table equ 0x1012",
        "L_00001018 equ 0x1018",
        "    org 0x1000",
        "    bsr.w helper",
        "    lea (table,pc),a0",
        "    bra L_00001018",
    ]
    lines = _output(SUB, TABLE - 1).splitlines()
    assert lines[1].split(" ; ") == ["PORT equ 0x9000".ljust(40), "port"]
    assert lines[2:] == [
        "    org 0x100A",
        "helper:",
        "    move.w (PORT).l,d0",
        "    rts",
    ]


def test_names_in_formatted_data():
    """書式の付いたデータの値が範囲の外を指すときも、equ で並べる。"""
    lines = _output(TABLE, LAST - 1).splitlines()
    assert lines[1:4] == ["L_00001018 equ 0x1018", "    org 0x1012", "table:"]
    assert lines[5].startswith("    dc.l L_00001018 ")


def test_instructions_across_the_ends_are_whole():
    """始まりや終わりが命令の途中なら、その命令の全体を出す。"""
    whole = _output(BASE, BASE + 7)
    assert _output(BASE + 2, BASE + 5) == whole
    assert "org 0x1000" in whole and whole.count("\n    lea ") == 1


def test_whole_range_is_the_whole_program():
    """全体を範囲に渡したときの行は、範囲を渡さないときと同じ（使わない equ は並べない）。"""
    whole = p68k.disassemble(DATA, **OPTIONS)
    assert "OTHER equ 0xA000\n" in whole
    assert _output(BASE, END - 1) == whole.replace("OTHER equ 0xA000\n", "")


def test_as_code_ignores_data_only_in_the_range():
    """範囲の中のデータの指定を無視して命令として読み、範囲の外の指定はそのまま使う。"""
    assert "    nop\n" not in _output(TABLE, TABLE + 1, as_code=False)
    lines = _output(TABLE, TABLE + 1, as_code=True).splitlines()
    assert lines[:3] == [";!p68k 68000", "    org 0x1012", "table:"]
    assert lines[3].split(" ; ") == ["    nop".ljust(40), "values"]
    assert _output(BASE, SUB - 1, as_code=True) == _output(BASE, SUB - 1)


def test_as_code_drops_names_inside_instructions():
    """命令として読んだ結果、命令の途中に当たったラベルとコメントは付けない。"""
    data = bytes.fromhex("41f900001234")
    options = {
        "cpu": "68000",
        "data_ranges": [(0, 5)],
        "entries": [2],
        "labels": {0: "head", 4: "inner"},
        "comments": {2: "note"},
    }
    assert "inner:" in p68k.disassemble(data, **options)
    text = p68k.disassemble(data, as_code=True, **options)
    assert text.splitlines()[2:] == ["head:", "    lea (0x1234).l,a0"]


@pytest.mark.parametrize(
    ("span", "message"),
    [
        ((BASE - 2, BASE), "output range 0xffe to 0x1000 is outside the input bytes"),
        ((BASE, END), "outside the input bytes"),
        ((BASE + 2, BASE), "invalid output range"),
        ((BASE,), "output range must be"),
    ],
)
def test_unusable_ranges(span, message):
    """入力の外、逆向き、数の足りない範囲はエラー。"""
    with pytest.raises(ValueError, match=message):
        p68k.disassemble(DATA, output_range=span, **OPTIONS)


def test_command_line(tmp_path, capsys):
    """CLI の --range と --code は、output_range と as_code と同じ。"""
    path = tmp_path / "a.bin"
    path.write_bytes(DATA)
    common = ["disasm", "-i", str(path), "-b", "0x1000", "--cpu", "68000", "-n"]
    assert main([*common, "--range", "0x100A", "0x1011", "--code"]) == 0
    assert capsys.readouterr().out == p68k.disassemble(
        DATA, BASE, cpu="68000", output_range=(0x100A, 0x1011), as_code=True
    )
    assert main([*common, "-r", "0x100A", "0x2000"]) == 1
    assert "outside the input bytes" in capsys.readouterr().err
