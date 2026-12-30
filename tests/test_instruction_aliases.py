#!/usr/bin/env python3

"""命令の別名と、オペランドを入れ替えて読む命令（仕様 8.6）の検査。

別名の先と、入れ替えて読む命令は、コアのファイルの `assembler` の節のデータ。ここでは、別名で
書いた行が、先の命令で書いた行と同じバイト列になることを確かめる（先の命令のワードは、命令の表の
検査で確かめてある）。
"""

import pytest

import p68k
from p68k.frontend import TABLES


def _bytes(source, cpu=None):
    """組み立てたバイト列。

    Args:
        source (str): ソース（行の終わりは足す）。
        cpu (str | None): `cpu` 引数。

    Returns:
        bytes: バイト列。
    """
    return p68k.assemble(source + "\n", cpu=cpu)[1]


# --------------------------------------------------------------------------
# 命令の別名
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "alias, written, cpu",
    [
        (" dbra d0,x\nx:", " dbf d0,x\nx:", None),
        (" DBRA d0,x\nx:", " dbf d0,x\nx:", None),
        (" bhs.w x\nx:", " bcc.w x\nx:", None),
        (" blo x\n nop\nx:", " bcs x\n nop\nx:", None),
        (" dbhs d1,x\nx:", " dbcc d1,x\nx:", None),
        (" dblo d1,x\nx:", " dbcs d1,x\nx:", None),
        (" shs d0", " scc d0", None),
        (" slo (a0)", " scs (a0)", None),
        (" traphs", " trapcc", "68030"),
        (" traplo.w #1", " trapcs.w #1", "68030"),
    ],
)
def test_alias_is_the_same_as_the_instruction(alias, written, cpu):
    """別名で書いた行は、先の命令で書いた行と同じバイト列（大小を問わない）。"""
    assert _bytes(alias, cpu) == _bytes(written, cpu)


def test_every_alias_of_the_data_is_read():
    """データのどの別名も、先の命令がコアにあれば、命令として読む（名前にもできない）。"""
    aliases = TABLES["assembler"]["instruction_aliases"]
    assert set(aliases) == {
        "dbra",
        "bhs",
        "blo",
        "dbhs",
        "dblo",
        "shs",
        "slo",
        "traphs",
        "traplo",
    }


def test_alias_without_its_instruction_in_the_core():
    """先の命令がコアに無ければ、別名も無い（68000 の traphs は知らない命令で、名前にできる）。"""
    with pytest.raises(p68k.SourceError, match="unknown directive 'traphs'"):
        _bytes(" traphs")
    assert _bytes("traphs: nop") == bytes.fromhex("4e71")


@pytest.mark.parametrize("source", [" bt x\nx:", " bf x\nx:", " fbhs x\nx:"])
def test_words_that_are_not_aliases(source):
    """分岐の bt・bf と、FPU の条件の hs は、別名ではない（エラーのまま）。"""
    with pytest.raises(p68k.SourceError, match="unknown directive"):
        _bytes(source, "68030")


@pytest.mark.parametrize(
    "source", [" st d0", " sf d0", " dbt d0,x\nx:", " dbf d0,x\nx:"]
)
def test_true_and_false_conditions_of_other_instructions(source):
    """分岐のほかの T・F の条件は、正しい命令のまま。"""
    assert _bytes(source)


def test_label_hint_knows_aliases():
    """`:` の無いラベルの後ろの別名も、知っている語として、ラベルの `:` を勧める。"""
    with pytest.raises(p68k.SourceError, match="a label needs ':'"):
        _bytes("x dbra d0,x")


def test_alias_in_recovery_file():
    """逆アセンブル出力では、別名はエラーで、先の命令を勧める。"""
    with pytest.raises(p68k.SourceError, match="write 'dbf'") as caught:
        p68k.assemble(";!p68k 68000\n dbra d0,*\n")
    assert caught.value.line == 2


# --------------------------------------------------------------------------
# オペランドを入れ替えて読む命令
# --------------------------------------------------------------------------


def test_exchanged_operands_of_the_data():
    """入れ替えて読む命令は、データの並び。"""
    assert TABLES["assembler"]["exchanged_operands"] == ["exg"]


def test_address_register_first():
    """アドレスレジスターを先に書いても、データレジスターを先にした形と同じ（仕様 8.6）。"""
    assert _bytes(" exg a1,d0") == _bytes(" exg d0,a1")
    assert _bytes(" EXG A1,D0") == _bytes(" exg d0,a1")


def test_same_kinds_keep_the_written_order():
    """同じ種類どうしは、書いた順のまま組み立てる（入れ替えると違うワードになる）。"""
    assert _bytes(" exg a0,a1") != _bytes(" exg a1,a0")
    assert _bytes(" exg d0,d1") != _bytes(" exg d1,d0")


def test_exchange_does_not_make_wrong_forms_right():
    """入れ替えても組み立てられない形は、書いた形のエラー。"""
    with pytest.raises(p68k.SourceError, match="cannot assemble 'exg a1,#1'"):
        _bytes(" exg a1,#1")


def test_exchange_in_recovery_file():
    """逆アセンブル出力では入れ替えない（逆アセンブラの出す形だけを読む）。"""
    assert p68k.assemble(";!p68k 68000\n exg d0,a1\n")[1] == _bytes(" exg d0,a1")
    with pytest.raises(p68k.SourceError, match="cannot assemble 'exg a1,d0'"):
        p68k.assemble(";!p68k 68000\n exg a1,d0\n")
