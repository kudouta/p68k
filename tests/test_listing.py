#!/usr/bin/env python3

"""逆アセンブルの出力（src/p68k/_listing.py）の検査。

* ラベルと飛び先の名前、数え方、1 行に入らないワードの行は、本物の 68000 の表で確かめ、組み直して
  元のバイト列に戻ることも確かめる。命令として出すのは、逆アセンブル出力の行として読めるものだけ
  なので、68k の書き方でない架空の表（tests/fixtures）では確かめない（命令の組み直しは
  tests/test_recovery.py）
"""

import pytest

import p68k
from p68k._decoder import BytesMemory
from p68k._listing import Listing, label_name
from p68k.frontend import make_core


def _bytes(*words):
    """ワードを並べたバイト列。

    Args:
        *words (int): ワード。

    Returns:
        bytes: バイト列。
    """
    return b"".join(w.to_bytes(2, "big") for w in words)


def test_listing_labels():
    """飛び先にラベルを付け、命令のオペランドにラベルの名前を書き、組み直すと元に戻る。"""
    core = make_core("68000")
    base = 0x2000
    # bra.s 0x2006、jmp (0x2000).w、nop、命令でない端のバイト
    data = _bytes(0x6004, 0x4EF8, 0x2000, 0x4E71) + bytes([0xAB])
    memory = BytesMemory(data, base)
    code = {a: core.decode(memory, a) for a in (base, base + 2, base + 6)}
    text, counts = Listing(core).source(data, base, code)
    lines = text.splitlines()
    assert lines[0] == ";!p68k 68000"
    assert f"{label_name(base)}:" in lines and f"{label_name(base + 6)}:" in lines
    assert f"    bra {label_name(base + 6)}" in lines
    assert f"    jmp ({label_name(base)}).w" in lines
    assert counts == {"instructions": 3, "words": 0, "other": 0}
    assert p68k.assemble(text) == (base, data)


@pytest.mark.parametrize(
    "keys, message",
    [
        ({"labels": {"a": "x"}}, "invalid labels address: 'a'"),
        ({"comments": {"a": "x"}}, "invalid comments address: 'a'"),
        ({"comments": {0: {"line": 5}}}, "line comment at 0x0 must be a string: 5"),
        ({"comments": {0: {"block": None}}}, "block comment at 0x0 must be a string"),
        (
            {"equ": {256: {"name": "x", "comment": 5}}},
            "equ comment at 0x100 must be a string: 5",
        ),
    ],
)
def test_wrong_types_inside_the_values(keys, message):
    """`labels`・`comments`・`equ` の中の型の違いは、どこが違うかを示す ValueError。"""
    with pytest.raises(ValueError) as caught:
        p68k.disassemble(bytes(4), **keys)
    assert message in str(caught.value)


def test_every_label_splits_the_data():
    """データの途中のラベルごとに行を分け、分けても組み直せる。"""
    data = bytes(range(64))
    labels = {a: f"x{a}" for a in range(1, 64, 3)}
    text = p68k.disassemble(data, data_ranges=[(0, 63)], labels=labels)
    lines = text.splitlines()
    assert [n for n in lines if n.endswith(":")] == [f"x{a}:" for a in labels]
    assert p68k.assemble(text) == (0, data)


def test_long_words_keep_every_line():
    """命令として出せないワードが 1 行に入らなくても、どのワードも出し、組み直すと元に戻る。"""
    core = make_core("68000")
    piece = _bytes(*range(1, 12))
    rows = Listing(core)._commented(piece, 0x2000, "zz", dump=False)
    assert len(rows) == 2 and rows[-1][1] == ["zz"] and rows[0][1] == []
    source = ";!p68k 68000\n    org 0x2000\n" + "\n".join(b for b, _ in rows) + "\n"
    assert p68k.assemble(source) == (0x2000, piece)


# マスクが 0 の並び: アドレスの形、向き、サイズを一通り（ワード、命令の字のコメント）
_EMPTY_LISTS = [
    # レジスターからメモリーへ
    ("48d00000", "movem.l ,(a0)"),
    ("48e70000", "movem.l ,-(a7)"),
    ("48e80000000a", "movem.l ,(0xA,a0)"),
    ("48f000000000", "movem.l ,(0x0,a0,d0.w)"),
    ("48f800000100", "movem.l ,(0x100).w"),
    ("48f9000000010000", "movem.l ,(0x10000).l"),
    ("48900000", "movem.w ,(a0)"),
    ("48a70000", "movem.w ,-(a7)"),
    ("f210f000", "fmovem.x ,(a0)"),
    ("f227e000", "fmovem.x ,-(a7)"),
    # メモリーからレジスターへ
    ("4cd00000", "movem.l (a0),"),
    ("4cdf0000", "movem.l (a7)+,"),
    ("4ce80000000a", "movem.l (0xA,a0),"),
    ("4cfa00000002", "movem.l (0x6,pc),"),
    ("4cfb00000000", "movem.l (0x4,pc,d0.w),"),
    ("4c900000", "movem.w (a0),"),
    ("f210d000", "fmovem.x (a0),"),
    ("f21fd000", "fmovem.x (a7)+,"),
]


@pytest.mark.parametrize("words, comment", _EMPTY_LISTS)
def test_empty_register_list_is_data(words, comment):
    """マスクが 0 の並びは、核で往復しても行としてオペランドが無いので、dc.w で出して組み直せる。"""
    data = bytes.fromhex(words)
    source = p68k.disassemble(data, cpu="68030")
    body = source.splitlines()[2:]
    assert len(body) == 1 and body[0].lstrip().startswith("dc.w ")
    assert body[0].endswith(f"; {comment}")
    assert p68k.assemble(source) == (0, data)


def test_empty_register_lists_are_counted_as_words():
    """マスクが 0 の形は、どれも命令でなく dc.w のワードとして数える（知らない形が黙って落ちていない）。"""
    core = make_core("68030")
    for words, _ in _EMPTY_LISTS:
        data = bytes.fromhex(words)
        code = {0: core.decode(BytesMemory(data, 0), 0)}
        _, counts = Listing(core).source(data, 0, code)
        assert counts == {"instructions": 0, "words": 1, "other": 0}, words


@pytest.mark.parametrize(
    "words, line",
    [
        ("48d00003", "movem.l d0-d1,(a0)"),
        ("4cdf0101", "movem.l (a7)+,d0/a0"),
        ("f227e0c0", "fmovem.x fp6-fp7,-(a7)"),
    ],
)
def test_register_list_is_still_an_instruction(words, line):
    """レジスターのある並びは、今までどおり命令として出す。"""
    source = p68k.disassemble(bytes.fromhex(words), cpu="68030")
    assert source.splitlines()[-1] == f"    {line}"


@pytest.mark.parametrize("words", ["f2108000", "f2278000"])
def test_empty_control_register_list_is_not_read(words):
    """制御レジスターの FMOVEM のマスク 0 は、命令として読まない（PRM の FMOVEM、PDF p.395）。"""
    source = p68k.disassemble(bytes.fromhex(words), cpu="68030")
    assert "fmovem" not in source
