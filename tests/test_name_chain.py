#!/usr/bin/env python3

"""名前の連なり（`n1 equ n2`、`n2 equ n3`、…）を、上限まで値の計算を含めて組み立てるテスト（仕様 6.6）。

名前の段の確かめだけでは、値の計算で Python の再帰の上限に当たっても気付けない。
"""

import pytest

import p68k

LIMIT = 100


def _chain(steps, tail, right="{}"):
    """`n1` から `steps` 回たどる連なり。

    Args:
        steps (int): たどる回数。
        tail (str): 最後の equ の右辺。
        right (str): 途中の equ の右辺の形。`{}` に次の名前が入る。

    Returns:
        str: ソース。
    """
    lines = [f"n{i} equ {right.format(f'n{i + 1}')}" for i in range(1, steps + 1)]
    return "\n".join([*lines, f"n{steps + 1} equ {tail}", ""])


@pytest.mark.parametrize("right", ["{}", "((((({})))))", "-(-{})", "{}+1-1"])
@pytest.mark.parametrize("tail", ["7", "lab+7"])
def test_chain_up_to_the_limit(tail, right):
    """後ろの名前を上限まで次々に引いても、値が決まる。"""
    source = "lab:\n" + _chain(LIMIT, tail, right) + " dc.w n1\n"
    assert p68k.assemble(source) == (0, b"\x00\x07")


def test_chain_over_the_limit():
    """上限を 1 回でも超えれば、連なりの先頭の行のエラー。"""
    with pytest.raises(p68k.SourceError, match="longer than 100 steps") as info:
        p68k.assemble(_chain(LIMIT + 1, "7"))
    assert info.value.line == 1


def test_addresses_are_counted_through_the_chain():
    """PC 相対に書けるかを決めるアドレスの数も、上限まで引き継ぐ。"""
    source = " nop\nlab:\n" + _chain(LIMIT, "lab") + " lea (n1,pc),a0\n"
    assert p68k.assemble(source)[1].hex() == "4e7141fafffe"
    with pytest.raises(p68k.SourceError, match="exactly one address"):
        p68k.assemble("lab:\n" + _chain(LIMIT, "lab-lab") + " lea (n1,pc),a0\n")


def test_error_at_the_end_of_the_chain():
    """連なりの末尾が計算できなければ、末尾の equ の行のエラー。引いた行や途中の行ではない。"""
    source = _chain(LIMIT, "1/(lab-lab)") + "lab: dc.w n1\n"
    with pytest.raises(p68k.SourceError, match="division by zero") as info:
        p68k.assemble(source)
    assert info.value.line == LIMIT + 1


def test_provisional_value_passes_through_the_chain():
    """途中のパスの仮の値の印は、連なりを通っても消えない。書き方で分岐の長さが変わらない。"""
    source = """\
        org 0x1000
        bra {target}
        jmp far
lab:
fin:
x       equ lab+0/(fin-0x1006)
far     equ 0x10000
"""
    direct = p68k.assemble(source.format(target="x"))
    chained = p68k.assemble(source.format(target="n1") + _chain(LIMIT - 1, "x"))
    assert chained == direct
    assert direct[1][:2] == b"\x60\x06"
