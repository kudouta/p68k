"""assemble の呼び方と、ソースのエラー（SourceError）の形の検査。

検査に 68k の事実を書かないよう、命令の字は使わない（空のソースと、どの命令にもならない行だけ）。
"""

import pytest

import p68k
from p68k import frontend
from p68k._errors import LineError, SourceError


class _Text(str):
    """str のサブクラス（呼び方のエラーにする）。"""


class _Number(int):
    """int のサブクラス（呼び方のエラーにする）。"""


@pytest.mark.parametrize("text", [b"", None, [""], _Text("")])
def test_text_must_be_str(text):
    """ソースが str でなければ TypeError。"""
    with pytest.raises(TypeError, match="text"):
        frontend.assemble(text)


@pytest.mark.parametrize("cpu", [True, 68030, _Text("68000")])
def test_cpu_must_be_str_or_none(cpu):
    """コアの名前が str でも None でもなければ TypeError。"""
    with pytest.raises(TypeError, match="cpu"):
        frontend.assemble("", cpu=cpu)


def test_unknown_cpu():
    """知らないコアの名前は ValueError。"""
    with pytest.raises(ValueError, match="cpu"):
        frontend.assemble("", cpu="68040")


@pytest.mark.parametrize("fill", [True, 1.0, "a", None, b"\x00", _Number(1)])
def test_fill_must_be_int(fill):
    """fill が int でなければ TypeError（bool と int のサブクラスも）。"""
    with pytest.raises(TypeError, match="fill"):
        frontend.assemble("", fill=fill)


@pytest.mark.parametrize("fill", [256, -1])
def test_fill_range(fill):
    """fill が 0〜255 の外なら ValueError。"""
    with pytest.raises(ValueError, match="fill"):
        frontend.assemble("", fill=fill)


@pytest.mark.parametrize(
    ("args", "error", "word"),
    [
        ((b"",), {"cpu": True}, (TypeError, "text")),
        (("",), {"cpu": True, "fill": 256}, (TypeError, "cpu")),
        (("",), {"cpu": "68040", "fill": True}, (ValueError, "cpu")),
        (("",), {"fill": True}, (TypeError, "fill")),
    ],
)
def test_call_errors_in_order(args, error, word):
    """呼び方のエラーは、text の型、cpu の型、cpu の値、fill の型、fill の値の順に確かめる。"""
    kind, name = word
    with pytest.raises(kind, match=name):
        frontend.assemble(*args, **error)


def test_default_core(monkeypatch):
    """cpu を渡さないのと cpu=None は同じで、アセンブラの既定のコア 68000 で組み立てる。"""
    used = []
    real = frontend.make_core

    def record(cpu, tables=None):
        """使ったコアの名前を覚える。"""
        used.append(cpu)
        return real(cpu, tables)

    monkeypatch.setattr(frontend, "make_core", record)
    assert frontend.ASSEMBLER_CPU == "68000"
    assert frontend.assemble("") == (0, b"")
    assert frontend.assemble("", cpu=None) == (0, b"")
    assert frontend.assemble("", "68030") == (0, b"")
    assert used == ["68000", "68000", "68030"]


def test_source_error_has_the_place():
    """組み立てられない行のエラーは、行の位置を属性に持ち、文の頭に行番号を付ける。"""
    with pytest.raises(SourceError) as caught:
        frontend.assemble("; head\n  x y z ; memo\n")
    e = caught.value
    assert (e.source, e.line, e.text, e.related) == (None, 2, "  x y z ; memo", ())
    assert str(e).startswith("line 2: ")
    assert p68k.SourceError is SourceError


def test_source_error_text():
    """SourceError の文の頭の位置と、もう一方の位置の形。"""
    e = SourceError(
        "duplicate", source="main.asm", line=5, text="lab:", related=[[None, 3, "lab:"]]
    )
    assert str(e) == "main.asm line 5: duplicate"
    assert e.related == ((None, 3, "lab:"),)
    assert str(SourceError("duplicate", line=5)) == "line 5: duplicate"
    assert str(SourceError("label addresses keep changing")) == (
        "label addresses keep changing"
    )


def test_line_error_is_located():
    """行の中のエラーに、行の位置を付けて SourceError にする。"""
    e = LineError("bad").located("main.asm", 7, " bad")
    assert isinstance(e, SourceError)
    assert (str(e), e.source, e.line, e.text) == (
        "main.asm line 7: bad",
        "main.asm",
        7,
        " bad",
    )


def test_assemble_fills_gaps():
    """org で分かれた所の隙間は fill で埋め、重ねて置けば SourceError（両方の行を示す）。"""
    text = " org 0x2000\n dc.b 1\n org 0x2004\n dc.b 2\n"
    assert frontend.assemble(text, fill=0xEE) == (0x2000, bytes.fromhex("01EEEEEE02"))
    with pytest.raises(SourceError) as caught:
        frontend.assemble(" org 0x2000\n dc.b 1\n org 0x2000\n dc.b 2\n")
    assert (caught.value.line, caught.value.related) == (4, ((None, 2, " dc.b 1"),))


# --------------------------------------------------------------------------
# assemble_chunks（仕様 3.7、3.10）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "chunks",
    [
        "main",
        (c for c in [("main", [])]),
        [("main",)],
        [("main", [], [])],
        [["main", "x"]],
        [("main", (line for line in [""]))],
        [(None, [])],
        [(_Text("main"), [])],
        [("main", [b""])],
        [("main", [_Text("")])],
        [{"main": []}],
    ],
)
def test_chunks_must_be_lists_or_tuples(chunks):
    """並び、組、行の並びは list か tuple、識別子と行は str（サブクラスも断る）。"""
    with pytest.raises(TypeError):
        frontend.assemble_chunks(chunks)


def test_chunk_source_must_not_contain_hash():
    """識別子に # を含めば ValueError（形のエラーが先、cpu より先）。"""
    with pytest.raises(ValueError, match="#"):
        frontend.assemble_chunks([("main#2", [])], cpu=True)
    with pytest.raises(TypeError):
        frontend.assemble_chunks([("main#2", []), ("x", "y")])


def test_chunks_take_no_fill():
    """assemble_chunks は fill を受けない（行ごとの結果には隙間が無い）。"""
    with pytest.raises(TypeError):
        frontend.assemble_chunks([("main", [])], fill=0)


def test_chunk_results():
    """行ごとの辞書: どの行にも位置と種類があり、ほかの項目は種類で決まる。"""
    results = p68k.assemble_chunks(
        [
            ("main", [" org 0x10\n", "top: dc.b 1\n", "X equ top+1\n"]),
            ("main", ["; memo", " if 0", " dc.b 2", " endif", " end", "after"]),
        ]
    )
    assert results == [
        {
            "source": "main",
            "line": 1,
            "text": " org 0x10",
            "kind": "org",
            "address": 16,
        },
        {
            "source": "main",
            "line": 2,
            "text": "top: dc.b 1",
            "kind": "data",
            "label": "top",
            "address": 16,
            "data": b"\x01",
        },
        {
            "source": "main",
            "line": 3,
            "text": "X equ top+1",
            "kind": "definition",
            "name": "X",
            "value": 17,
        },
        {"source": "main#2", "line": 1, "text": "; memo", "kind": "blank"},
        {
            "source": "main#2",
            "line": 2,
            "text": " if 0",
            "kind": "condition",
            "taken": False,
        },
        {"source": "main#2", "line": 3, "text": " dc.b 2", "kind": "false_branch"},
        {
            "source": "main#2",
            "line": 4,
            "text": " endif",
            "kind": "condition",
            "taken": None,
        },
        {"source": "main#2", "line": 5, "text": " end", "kind": "end"},
        {"source": "main#2", "line": 6, "text": "after", "kind": "after_end"},
    ]


def test_chunk_results_without_label():
    """ラベルの無い行も label の項目を持ち（None）、ラベルだけの行と、そろえの行も 1 つの辞書。"""
    results = p68k.assemble_chunks([("", [" dc.b 1", " even", "fin:", " ds.b 2"])])
    assert [(r["kind"], r["label"], r["address"]) for r in results] == [
        ("data", None, 0),
        ("align", None, 1),
        ("label", "fin", 2),
        ("area", None, 2),
    ]
    assert [r.get("data") for r in results] == [b"\x01", b"\x00", None, b"\x00\x00"]
    assert "data" not in results[2]


def test_chunk_error_has_the_source():
    """エラーの source は、#2 を付けた識別子。空の文字列の識別子は、そのまま空の文字列。"""
    with pytest.raises(SourceError) as caught:
        frontend.assemble_chunks([("a", [" dc.b 1"]), ("a", [" x y z"])])
    assert (caught.value.source, caught.value.line) == ("a#2", 1)
    with pytest.raises(SourceError) as caught:
        frontend.assemble_chunks([("", [" x y z"])])
    assert (caught.value.source, caught.value.line) == ("", 1)
