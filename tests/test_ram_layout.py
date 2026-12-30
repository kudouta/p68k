#!/usr/bin/env python3

"""RAM の変数と構造体を Python の側で `equ` の行にする例（docs/ram-variables.md）の検査。

`tests/fixtures/ram_layout.py` が作った `equ` の行を `assemble_chunks` に渡し、名前の値と、
それを使った命令のバイト列を確かめる。期待する値は、並びから手で足し算した値。文書の Python の
例もそのまま走らせ、文書と例のコードが食い違わないようにする。
"""

import re
import sys
from pathlib import Path

import pytest

import p68k

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
from ram_layout import BYTE, LONG, WORD, Struct, variables  # noqa: E402

DOC = ROOT / "docs" / "ram-variables.md"
BLOCKS = re.findall(r"```python\n(.*?)```", DOC.read_text(encoding="utf-8"), re.DOTALL)


def _definitions(results):
    """行ごとの結果から、`equ` の名前と値。

    Args:
        results (list[dict]): 行ごとの結果。

    Returns:
        dict[str, int]: 名前から値。
    """
    return {r["name"]: r["value"] for r in results if r["kind"] == "definition"}


def _bytes(results):
    """行ごとの結果の、置いたバイト列をつないだもの。

    Args:
        results (list[dict]): 行ごとの結果。

    Returns:
        bytes: バイト列。
    """
    return b"".join(r["data"] for r in results if r.get("data"))


def _run_doc_example():
    """文書の Python の例を走らせ、その名前の空間を返す。

    Returns:
        dict: 例が定義した名前。
    """
    assert len(BLOCKS) == 2
    names = {}
    exec(BLOCKS[0], names)  # noqa: S102 -- 手元の文書の例
    return names


def test_doc_example_names():
    """文書の例の名前の値は、並びから手で足し算した値。"""
    defined = _definitions(_run_doc_example()["results"])
    # 変数: counter（ロングワード）、flags（ワード）、mode・pad（バイト）
    assert defined["counter"] == 0x1E00
    assert defined["flags"] == 0x1E04
    assert defined["mode"] == 0x1E06
    assert defined["pad"] == 0x1E07
    assert defined["ram_end"] == 0x1E08
    # TASK: pos（POINT の x・y で 4）、handler（ロングワード）、timer・state（バイト）で 10
    assert defined["TASK_size"] == 10
    assert defined["TASK_pos"] == 0
    assert defined["TASK_pos_x"] == 0
    assert defined["TASK_pos_y"] == 2
    assert defined["TASK_handler"] == 4
    assert defined["TASK_timer"] == 8
    assert defined["TASK_state"] == 9
    assert defined["TASK"] == 0x1E10
    assert [defined[f"TASK_{i}"] for i in range(4)] == [0x1E10, 0x1E1A, 0x1E24, 0x1E2E]
    assert defined["TASK_count"] == 4
    assert defined["TASK_end"] == 0x1E38


def test_doc_example_bytes():
    """文書の例の命令は、名前の値を使ったバイト列になり、`equ` の行はバイトを置かない。"""
    results = _run_doc_example()["results"]
    assert all(not r.get("data") for r in results if r["source"] == "ram.asm")
    assert _bytes(results).hex() == "".join(
        [
            "41f81e1a",  # lea TASK_1,a0（0x1E1A のワードの絶対アドレス）
            "30280002",  # move.w (TASK_pos_y,a0),d0
            "22781e28",  # move.l TASK_2+TASK_handler,a1（0x1E24 + 4）
            "3e3c0003",  # move.w #TASK_count-1,d7
            "52b81e00",  # addq.l #1,counter
        ]
    )


def test_offsets_without_base():
    """base を渡さなければ、大きさとオフセットだけを作る。"""
    point = Struct("POINT", [("x", WORD), ("y", WORD)])
    assert point.equ() == ["POINT_size equ 4", "POINT_x equ 0", "POINT_y equ 2"]


def test_nested_struct_offsets():
    """入れ子の構造体のオフセットは、外の欄のオフセットに足す。"""
    point = Struct("POINT", [("x", WORD), ("y", WORD)])
    line = Struct("LINE", [("color", WORD), ("start", point), ("end", point)])
    assert line.size == 10
    assert line.offsets == {
        "color": 0,
        "start": 2,
        "start_x": 2,
        "start_y": 4,
        "end": 6,
        "end_x": 6,
        "end_y": 8,
    }


def test_byte_only_struct_can_be_odd():
    """バイトだけの構造体は、奇数の大きさでも並べられる。"""
    triple = Struct("RGB", [("r", BYTE), ("g", BYTE), ("b", BYTE)])
    lines = triple.equ(base=0x2001, count=2)
    assert "RGB_1 equ 0x2004" in lines


@pytest.mark.parametrize(
    "make, message",
    [
        (
            lambda: Struct("S", [("a", BYTE), ("b", WORD)]),
            "S_b would be at the odd offset 1",
        ),
        (
            lambda: Struct("S", [("a", BYTE), ("b", LONG)]),
            "S_b would be at the odd offset 1",
        ),
        (
            lambda: Struct("S", [("a", BYTE), ("p", Struct("P", [("x", WORD)]))]),
            "S_p would be at the odd offset 1",
        ),
        (
            lambda: Struct("S", [("a", WORD), ("b", BYTE)]).equ(base=0x1000, count=2),
            "S_1 would start at an odd address",
        ),
        (
            lambda: Struct("S", [("a", WORD)]).equ(base=0x1001),
            "S would start at the odd address 0x1001",
        ),
        (
            lambda: variables(0x1000, [("mode", BYTE), ("count", WORD)]),
            "count would be at the odd address 0x1001",
        ),
    ],
)
def test_odd_placement_is_rejected(make, message):
    """ワードかロングワードが奇数の所に来る並びは、詰め物を入れずに ValueError にする。"""
    with pytest.raises(ValueError, match=message):
        make()


def test_single_struct_with_odd_size():
    """ワードを含む奇数の大きさの構造体も、1 つだけなら置ける（後ろの所は奇数になる）。"""
    lines = Struct("S", [("a", WORD), ("b", BYTE)]).equ(base=0x1000)
    assert "S_end equ 0x1003" in lines


def test_org_and_ds_fill_the_gap():
    """`org` と `ds` で取った RAM の所は、0 で埋めて出力に入る（文書の後ろの節）。"""
    source = " org 0x1000\n nop\n org 0x1E00\ncounter: ds.l 1\nflags: ds.w 1\n"
    start, data = p68k.assemble(source)
    assert start == 0x1000
    assert len(data) == 0x1E00 - 0x1000 + 6
    assert data[:2].hex() == "4e71"
    assert data[2:] == bytes(len(data) - 2)
    # 行ごとの結果から、RAM の所（ds の行）を除いて組み立てられる
    rows = p68k.assemble_chunks([("main.asm", source.splitlines())])
    code = [r for r in rows if r["kind"] != "area" and r.get("data")]
    assert [(r["address"], r["data"].hex()) for r in code] == [(0x1000, "4e71")]


# asm の囲み（ソースの例）。囲みを頭から順に読み、開く行の後ろの名前で分ける
FENCES = re.findall(
    r"^```(\w*)\n(.*?)^```$", DOC.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE
)
SOURCES = [body for language, body in FENCES if language == "asm"]


def test_doc_rom_image_example():
    """文書の後ろの Python の例は、RAM の所を除いた出力を作る。"""
    source = " org 0x1000\n nop\n dc.b 1\n even\n org 0x1E00\ncounter: ds.l 1\n"
    names = {"rows": p68k.assemble_chunks([("main.asm", source.splitlines())])}
    exec(BLOCKS[1], names)  # noqa: S102 -- 手元の文書の例
    assert names["start"] == 0x1000
    assert names["image"].hex() == "4e710100"


@pytest.mark.parametrize("source", SOURCES)
def test_doc_sources_assemble(source):
    """文書のソースの例は、そのまま組み立てられる。"""
    assert len(SOURCES) == 2
    p68k.assemble(source)
