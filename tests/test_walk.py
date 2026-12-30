"""walk（src/p68k/_walk.py）の検査。

命令は、`flow` と `targets` と `length` だけを持つ架空のもので作る（68k の事実を使わない）。

* 流れの種類ごとに、続く・止まる・飛び先をたどる・分からない飛び先を数える
* 読めないワード、読める場所の外への飛び先、命令の途中から始まる命令を報告する
* `place` と `follow` が、飛び先の直しと入口の足しに使われる
"""

from dataclasses import dataclass

import pytest

from p68k._walk import walk


@dataclass(frozen=True)
class Fake:
    """架空の命令。

    Attributes:
        address (int): アドレス。
        length (int): バイト数。
        flow (str): 流れの種類。
        targets (tuple[int, ...]): 飛び先。
    """

    address: int
    length: int
    flow: str
    targets: tuple = ()


def program(*rows):
    """アドレスと命令の並びから、decode を作る。

    Args:
        *rows (tuple): （アドレス、長さ、flow、飛び先）。

    Returns:
        Callable[[int], Fake | None]: アドレスの命令を返す。無ければ None。
    """
    table = {a: Fake(a, n, f, tuple(t)) for a, n, f, t in rows}
    return table.get


def test_flows_continue_stop_and_follow():
    """next・branch・call・trap は続き、jump・return は止まり、飛び先をたどる。"""
    decode = program(
        (100, 2, "next", ()),
        (102, 4, "branch", (200,)),
        (106, 2, "trap", ()),
        (108, 4, "call", (300,)),
        (112, 4, "jump", (400,)),
        (116, 2, "next", ()),  # jump の後ろなので、たどらない
        (200, 2, "return", ()),
        (300, 2, "return", ()),
        (400, 2, "return", ()),
    )
    result = walk(decode, [100])
    assert sorted(result.instructions) == [100, 102, 106, 108, 112, 200, 300, 400]
    assert result.unreadable == [] and result.unresolved == []
    assert result.overlaps == [] and result.outside == []
    assert result.covered() == 2 + 4 + 2 + 4 + 4 + 2 + 2 + 2


def test_indirect_flows_are_unresolved():
    """jump_indirect は止まり、call_indirect は続き、どちらも分からない飛び先に数える。"""
    decode = program(
        (100, 2, "call_indirect", ()),
        (102, 2, "jump_indirect", ()),
        (104, 2, "next", ()),
    )
    result = walk(decode, [100])
    assert sorted(result.instructions) == [100, 102]
    assert result.unresolved == [100, 102]


def test_unreadable_and_outside_are_reported():
    """読めないワードで止まり、読める場所の外への飛び先は、たどらずに残す。"""
    decode = program(
        (100, 4, "branch", (900,)),
        (104, 2, "next", ()),
        # 106 は読めない
    )
    result = walk(decode, [100], place=lambda a: a if a < 500 else None)
    assert sorted(result.instructions) == [100, 104]
    assert result.unreadable == [106]
    assert result.outside == [(100, 900)]


def test_overlaps_are_found():
    """命令の途中から始まる命令を、長さのずれとして報告する。"""
    decode = program(
        (100, 6, "branch", (102,)),
        (102, 2, "return", ()),
        (106, 2, "return", ()),
    )
    result = walk(decode, [100])
    assert result.overlaps == [(100, 102)]


def test_place_and_follow():
    """place は飛び先と入口を直し、follow は入口を足す。"""
    decode = program(
        (100, 4, "jump", (1200,)),
        (200, 2, "return", ()),
        (300, 2, "return", ()),
    )

    def place(address):
        """1000 ずつ繰り返して見える場所。"""
        return address % 1000

    def follow(instruction):
        """100 の命令から 300 を足す。"""
        return (300,) if instruction.address == 100 else ()

    result = walk(decode, [1100], place=place, follow=follow)
    assert sorted(result.instructions) == [100, 200, 300]


def test_unknown_flow_is_an_error():
    """知らない flow は、黙ってたどらずに止める。"""
    with pytest.raises(ValueError, match="unknown flow"):
        walk(program((100, 2, "zzz", ())), [100])
