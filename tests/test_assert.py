#!/usr/bin/env python3

"""`assert`（仕様 7 章、3.9、3.10、6.5）の検査。"""

import pytest

import p68k


def _hex(source, cpu="68030"):
    """`|` を行の区切りにして組み立て、バイト列を 16 進で返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str): コア。

    Returns:
        str: バイト列の 16 進。
    """
    return p68k.assemble(source.replace("|", "\n") + "\n", cpu=cpu)[1].hex()


def _error(source, cpu="68030"):
    """組み立てて、エラーを返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str): コア。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _hex(source, cpu)
    return caught.value


@pytest.mark.parametrize(
    "source",
    [
        " assert 1",
        " assert -1",
        " assert 'A'",
        " assert fin-top==2|top: nop|fin:",
        " assert later|later equ 1",
        " assert 1,'not shown'",
    ],
)
def test_true_assertions(source):
    """式が 0 でなければ、何も置かずに通る（前方の参照も書ける）。"""
    _hex(source)


@pytest.mark.parametrize(
    "source, text",
    [
        (" assert 0", "line 1: assertion failed"),
        (" assert 0,'too big'", "line 1: assertion failed: too big"),
        (" assert 0,'tab\there'", "line 1: assertion failed: tab\there"),
        (" assert 0,'\\x8e'", "line 1: assertion failed: \\x8E"),
        (" nop| assert fin-top==4|top: nop|fin:", "line 2: assertion failed"),
    ],
)
def test_false_assertions(source, text):
    """式が 0 なら、位置と文を付けたエラー。"""
    assert str(_error(source)) == text


def test_checked_on_the_last_pass_only():
    """確かめるのは最後のパスだけ（途中のパスの値ではエラーにしない。仕様 6.5 の例）。"""
    error = _error(" org 0| assert lab==4| jmp X|lab:|X equ -0x8001")
    assert str(error).startswith("line 3: the absolute address -0x8001")


def test_assertion_and_other_last_pass_errors_go_in_line_order():
    """最後のパスのエラーは行の順で、前の `assert` のエラーが先に出る。"""
    error = _error(" assert fin==0| dc.b lab|lab equ 300+fin-fin|fin:")
    assert str(error) == "line 1: assertion failed"


@pytest.mark.parametrize(
    "source, message",
    [
        (" assert 1/0", "line 1: division by zero"),
        (" assert lab/(fin-lab)|lab:|fin:", "line 1: division by zero"),
        ("x: assert 1", "a label cannot be put on a line of 'assert'"),
        (" assert.l 1", "'assert' takes no size letter"),
        (" assert", "'assert' needs the expression to check"),
        (" assert ,'msg'", "'assert' needs the expression to check"),
        (" assert 1,", "the message is missing after ','"),
        (" assert 1,('msg')", "must be a quoted string only"),
        (" assert 1,'msg'+0", "must be a quoted string only"),
        (" assert 1,+'msg'", "must be a quoted string only"),
        (" assert 1,-'a'", "must be a quoted string only"),
        (" assert 1,~'msg'", "must be a quoted string only"),
        (" assert 1,'msg' MOD 2", "must be a quoted string only"),
        (" assert 1,'msg'==0", "must be a quoted string only"),
        (" assert 1,msg", "must be a quoted string only"),
        (" assert 1,'a','b'", "'assert' takes one message"),
        (" assert 1,''", "empty string"),
        (" assert 1,'\\u65e5'", "does not fit in one byte"),
        (" assert 1 2", "unexpected '2' after the expression"),
        (" assert undefined", "undefined name 'undefined'"),
    ],
)
def test_assert_line_errors(source, message):
    """`assert` の行の形と式のエラー。"""
    assert message in str(_error(source))


def test_assert_before_the_cpu_line():
    """`cpu` の行より前の `assert` は、`cpu` の行の置き場所のエラー。"""
    assert "may come before the cpu line" in str(_error(" assert 1| cpu 68030"))


def test_assert_in_a_false_branch():
    """読み飛ばす部分の `assert` は確かめない。"""
    assert _hex(" if 0| assert 0| endif| nop") == "4e71"


def test_recovery_files_have_no_assert():
    """逆アセンブル出力では、`assert` はエラー。"""
    with pytest.raises(p68k.SourceError, match="recovery files"):
        p68k.assemble(";!p68k 68030\n assert 1\n", cpu=None)


def test_results_of_assert_lines():
    """`assert` の行の結果には、ほかの項目が無い。"""
    results = p68k.assemble_chunks([("m", [" assert 1"])], cpu="68030")
    assert results == [
        {"source": "m", "line": 1, "text": " assert 1", "kind": "assert"}
    ]
