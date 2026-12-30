"""アセンブラの核（src/p68k/_assembler.py）の検査。

表は、解釈器の検査と同じ架空の表（tests/fixtures）を使う。

* 読めるワードの字は、組み立てられる（組み立てたワードは、読み直すと同じ字になる）
* 字に出ない欄が 0 で、ほかに同じ字になる短い語が無ければ、元のワードに組み直せる
* 分岐の長さは字で決まる（サイズ指定が無ければワードの中の変位）
* ほかの字から長さが決まらない形は、いちばん短いものを選び、決まらなければ止める
* 実際の表（68000 と 68030 のコア）でも、1 ワード目のどの読めるワードも、字から組み立てられる
"""

import pytest

from p68k._assembler import Assembler, AssemblyError
from p68k._decoder import BytesMemory, Core
from p68k._format import text
from tests.test_decoder import BASE, FULL, decode

ASSEMBLER = Assembler(FULL)


def _bytes(*words):
    """ワードを並べたバイト列。

    Args:
        *words (int): ワード。

    Returns:
        bytes: バイト列。
    """
    return b"".join(w.to_bytes(2, "big") for w in words)


@pytest.mark.parametrize(
    "words",
    [
        (0x956B, 0x0010),
        (0x953C, 0x00AB),
        (0x95BC, 0x1234, 0x5678),
        (0x9571, 0xB0FE),
        (0x9579, 0x0012, 0x3456),
        (0xD569, 0x0001, 0x0002),
        (0x4EFA, 0x0010),
        (0x4EF9, 0x0001, 0x2000),
        (0x4C53, 0x0013),
    ],
)
def test_round_trip(words):
    """読んだ命令の字を組み立てると、元のワードに戻る。"""
    instruction = decode(FULL, *words)
    data = _bytes(*words)[: instruction.length]
    assert ASSEMBLER.round_trip(instruction, data), text(instruction)


def test_every_readable_word_assembles():
    """1 ワード目のどの読めるワードも、字から組み立てられ、元のワードはその答えに入る。"""
    missing = []
    for first in range(1 << 16):
        instruction = decode(FULL, first, 0x0012, 0x0034)
        if instruction is None:
            continue
        data = (_bytes(first, 0x0012, 0x0034) + bytes(8))[: instruction.length]
        if data not in ASSEMBLER.assemble(text(instruction), BASE):
            missing.append(f"{first:04x} {text(instruction)}")
    assert missing == []


def test_numbers_in_python_notation():
    """数は Python の整数の書き方で読む（0x、_、10 進）。"""
    a = ASSEMBLER.encode("zfrob.m !0x1234_5678,d2", BASE)
    assert a == _bytes(0x95BC, 0x1234, 0x5678)
    assert ASSEMBLER.encode("zfrob.h !171,d2", BASE) == _bytes(0x953C, 0x00AB)


@pytest.mark.parametrize(
    "words", [(0x8404,), (0x8400, 0xFFFC), (0x8400, 0x0004), (0x84FF, 0x0000, 0x0100)]
)
def test_branch_length_comes_from_the_text(words):
    """分岐の長さは字で決まる（サイズ指定が無ければワードの中の変位、あればその幅の続くワード）。"""
    instruction = decode(FULL, *words)
    data = _bytes(*words)
    assert ASSEMBLER.assemble(text(instruction), BASE) == {data}
    assert ASSEMBLER.lengths(text(instruction), BASE) == {len(data)}


def test_branch_out_of_reach_is_refused():
    """字の長さで届かない分岐や、ワードの中の変位に使えない値の分岐は、長くせずにエラーにする。"""
    for target in (BASE + 2 + 0x100, BASE + 2, BASE + 1):
        with pytest.raises(AssemblyError):
            ASSEMBLER.encode(f"zbaa {target:#x}", BASE)
    with pytest.raises(AssemblyError):
        ASSEMBLER.encode(f"zbaa.k {BASE + 2 + 0x10000:#x}", BASE)
    assert ASSEMBLER.encode(f"zbaa.k {BASE + 2:#x}", BASE) == _bytes(0x8400, 0x0000)
    assert ASSEMBLER.assemble(f"zbaa.q {BASE:#x}", BASE) == set()


def test_unknown_text_is_refused():
    """表に無い字は組み立てない。"""
    assert ASSEMBLER.assemble("zzz d0", BASE) == set()
    with pytest.raises(AssemblyError):
        ASSEMBLER.encode("zfrob.k !0x1234,d9", BASE)


_CORES = {name: Core(name) for name in ("68000", "68030")}
_REAL = {name: Assembler(core) for name, core in _CORES.items()}


@pytest.mark.parametrize("core", sorted(_CORES))
@pytest.mark.parametrize("high", range(16))
def test_real_tables_assemble_every_readable_word(core, high):
    """実際の表で、1 ワード目のどの読めるワードも、字から組み立てられる（上位の 4 ビットごとに分けて確かめる）。"""
    decoder, assembler = _CORES[core], _REAL[core]
    missing = []
    for first in range(high << 12, (high + 1) << 12):
        data = _bytes(first, 0x0012, 0x0034, 0x0056) + bytes(16)
        instruction = decoder.decode(BytesMemory(data, BASE), BASE)
        if instruction is None:
            continue
        if not assembler.assemble(text(instruction), BASE):
            missing.append(f"{first:04x} {text(instruction)}")
    assert missing == []
