"""行に分ける段（src/p68k/_lines.py）の検査。

行の終わり、BOM、ヘッダー行（ファイルの種類の見分け）、チャンクの識別子を確かめる。
検査に 68k の事実を書かないよう、命令の字は使わない（コメント、ラベル、空の行だけ）。
"""

import pytest

from p68k import frontend
from p68k._errors import SourceError
from p68k._lines import (
    RECOVERY,
    WRITER,
    header_line,
    is_blank,
    numbered_sources,
    read,
    split_text,
)

CORES = ("68000", "68030")


def _read(text, cpu=None):
    """1 本のソースを、assemble と同じく行に分ける。

    Args:
        text (str): ソース。
        cpu (str | None): `cpu` 引数。

    Returns:
        Lines: 行に分けた結果。
    """
    return read([(None, split_text(text))], cpu, CORES)


def _error(text, cpu=None):
    """行に分ける段のエラーを捕まえる。

    Args:
        text (str): ソース。
        cpu (str | None): `cpu` 引数。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(SourceError) as caught:
        _read(text, cpu)
    return caught.value


# ---------------------------------------------------------------------------
# 行の終わり
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        ("", []),
        ("\n", [""]),
        ("a\nb\n", ["a", "b"]),
        ("a\r\nb\r\n", ["a", "b"]),
        ("a\rb\r", ["a", "b"]),
        ("a\r\n\rb", ["a", "", "b"]),
        ("a\nb", ["a", "b"]),
        ("a\n\n", ["a", ""]),
        # \f、\v、U+0085、U+2028 では分けない（エディターの行番号とそろえる）
        ("a\fb\vc\x85d\u2028e\u2029f", ["a\fb\vc\x85d\u2028e\u2029f"]),
    ],
)
def test_line_ends(text, lines):
    """行の終わりは LF、CRLF、CR だけ。最後の行は、改行が無くても読む。"""
    assert split_text(text) == lines


def test_line_numbers_follow_the_editor():
    """`\\f` で分けないので、エラーの行番号がエディターの行番号とそろう。"""
    e = _error("; a\f b\n\n x\ufeff\n")
    assert (e.line, e.text) == (3, " x\ufeff")


# ---------------------------------------------------------------------------
# BOM
# ---------------------------------------------------------------------------


def test_bom_at_the_start_is_skipped():
    """チャンクの頭の BOM は 1 字だけ読み飛ばす。"""
    lines = _read("\ufefflab:\n")
    assert lines.lines[0].text == "lab:"
    assert lines.kind == WRITER


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("\ufeff\ufefflab:\n", 1),
        ("lab:\n\ufeff\n", 2),
        ("lab: ; memo \ufeff\n", 1),
    ],
)
def test_bom_elsewhere_is_an_error(text, line):
    """頭のほかの BOM は、コメントの中でもエラー。"""
    e = _error(text)
    assert e.line == line
    assert "U+FEFF" in str(e)


# ---------------------------------------------------------------------------
# ヘッダー行
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "core"),
    [
        (";!p68k 68030", "68030"),
        (";!p68k 68000", "68000"),
        (";!p68k\t68030", "68030"),
        (";!p68k  \t 68000 \t", "68000"),
        ("\ufeff;!p68k 68030", "68030"),
    ],
)
def test_header_line(first, core):
    """1 行目がヘッダー行なら、逆アセンブル出力で、コアはヘッダー行で決まる。"""
    lines = _read(first + "\nlab:\n")
    assert (lines.kind, lines.core) == (RECOVERY, core)


@pytest.mark.parametrize("first", ["", "; memo", "lab:", "  ; !p68k 68030", ";"])
def test_no_header_line(first):
    """ヘッダー行が無ければ、通常のソース。"""
    lines = _read(first + "\nlab:\n")
    assert (lines.kind, lines.core) == (WRITER, None)


@pytest.mark.parametrize(
    "first",
    [
        ";!p68k 68040",
        ";!P68K 68030",
        ";!p68k68030",
        ";!p68k",
        ";!p68k ",
        " ;!p68k 68030",
        "\t;!p68k 68030",
        "\f;!p68k 68030",
        "\u00a0;!p68k 68030",
        "\u3000;!p68k 68030",
        ";!p68k 68030 ; memo",
        ";!p68k\u00a068030",
        ";!p68k 68030\f",
        ";!",
        ";!foo",
    ],
)
def test_malformed_header_line(first):
    """1 行目の、頭の空白を除くと `;!` で始まり、ヘッダー行の形に合わない行はエラー。"""
    e = _error(first + "\nlab:\n")
    assert (e.line, e.text) == (1, first)
    assert "header" in str(e)


@pytest.mark.parametrize(
    "late",
    [";!p68k 68030", ";!P68K 68000", "  ;!p68k", "\u3000;!P68k", ";!p68k68030 ; memo"],
)
def test_header_line_only_on_the_first_line(late):
    """2 行目より後ろの `;!p68k`（大小を問わない）はエラー。"""
    e = _error(";!p68k 68030\nlab:\n" + late + "\n")
    assert (e.line, e.text) == (3, late)
    e = _error("lab:\n" + late + "\n")
    assert e.line == 2


def test_other_bang_comments_after_the_first_line():
    """2 行目より後ろの、`;!p68k` でない `;!` はただのコメント。"""
    assert _read("lab:\n;!foo\n").kind == WRITER


def test_header_and_cpu_argument():
    """cpu 引数を渡せば、ヘッダー行と同じでなければエラー。"""
    assert _read(";!p68k 68030\n", cpu="68030").core == "68030"
    e = _error(";!p68k 68030\n", cpu="68000")
    assert (e.line, e.text) == (1, ";!p68k 68030")
    assert "68000" in str(e) and "68030" in str(e)
    assert _read("lab:\n", cpu="68000").core is None


def test_errors_come_in_line_order():
    """エラーは、行の順で最初のものを出す（1 行目の食い違いが、後ろの BOM より先）。"""
    assert _error(";!p68k 68030\n\ufeff\n", cpu="68000").line == 1
    assert _error("\ufeff\ufeff\n;!p68k 68030\n").line == 1


def test_header_line_form():
    """逆アセンブラが書くヘッダー行は、読み戻せる形。"""
    assert header_line("68030") == ";!p68k 68030"
    for core in CORES:
        assert _read(header_line(core) + "\n").core == core


@pytest.mark.parametrize(
    ("ch", "blank"),
    [
        (" ", True),
        ("\t", True),
        ("\f", True),
        ("\u00a0", True),
        ("\u3000", True),
        ("\v", False),
        ("\u2028", False),
        ("a", False),
        (";", False),
    ],
)
def test_blank(ch, blank):
    """空白は、スペース、タブ、`\\f`、区分 Zs の字。"""
    assert is_blank(ch) is blank


# ---------------------------------------------------------------------------
# チャンク
# ---------------------------------------------------------------------------


def test_numbered_sources():
    """識別子が重なれば、2 つ目から `#2`、`#3` を付ける。"""
    assert numbered_sources(["main", "lib", "main", "main"]) == [
        "main",
        "lib",
        "main#2",
        "main#3",
    ]
    assert numbered_sources([None, None]) == [None, None]


def test_chunk_lines():
    """チャンクの要素は、最後の行の終わりを 1 つだけ外して読む。"""
    lines = read(
        [
            ("main", ["\ufeff;!p68k 68030\n", "lab:\r\n", "x:\r", "y:"]),
            ("lib", ["\ufeffz:\n"]),
        ],
        None,
        CORES,
    )
    assert lines.kind == RECOVERY
    assert [line.place() for line in lines.lines] == [
        ("main", 1, ";!p68k 68030"),
        ("main", 2, "lab:"),
        ("main", 3, "x:"),
        ("main", 4, "y:"),
        ("lib", 1, "z:"),
    ]


@pytest.mark.parametrize(
    "element", ["a:\nb:", "a:\n\n", "a:\rb:\n", "a:\r\n\r\n", "\n\n"]
)
def test_two_lines_in_one_item(element):
    """1 つの要素に 2 行を入れた形はエラー。"""
    with pytest.raises(SourceError) as caught:
        read([("main", ["lab:\n", element])], None, CORES)
    assert (caught.value.source, caught.value.line) == ("main", 2)


@pytest.mark.parametrize(
    "chunks",
    [
        [("main", []), ("lib", [";!p68k 68030\n"])],
        [("main", ["lab:\n"]), ("lib", ["\ufeff;!p68k 68030\n"])],
    ],
)
def test_header_only_in_the_first_chunk(chunks):
    """ヘッダー行として効くのは、最初のチャンクの 1 行目だけ。"""
    with pytest.raises(SourceError) as caught:
        read(chunks, None, CORES)
    assert (caught.value.source, caught.value.line) == ("lib", 1)


def test_repeated_source_in_errors():
    """同じ識別子のチャンクのエラーには、`#2` を付けた識別子が入る。"""
    with pytest.raises(SourceError) as caught:
        read([("main", ["a:\n"]), ("main", ["b:\n", "\ufeff\n"])], None, CORES)
    assert (caught.value.source, caught.value.line) == ("main#2", 2)
    assert str(caught.value).startswith("main#2 line 2: ")


# ---------------------------------------------------------------------------
# assemble から
# ---------------------------------------------------------------------------


def test_assemble_takes_the_core_from_the_header(monkeypatch):
    """assemble は、ヘッダー行があればそのコアで、無ければ cpu 引数か 68000 で組み立てる。"""
    used = []
    real = frontend.make_core

    def record(cpu, tables=None):
        """使ったコアの名前を覚える。"""
        used.append(cpu)
        return real(cpu, tables)

    monkeypatch.setattr(frontend, "make_core", record)
    assert frontend.assemble(";!p68k 68030\n") == (0, b"")
    assert frontend.assemble(";!p68k 68030\n", cpu="68030") == (0, b"")
    assert frontend.assemble("; memo\n") == (0, b"")
    assert used == ["68030", "68030", "68000"]
    with pytest.raises(SourceError):
        frontend.assemble(";!p68k 68030\n", cpu="68000")
    with pytest.raises(SourceError):
        frontend.assemble(";!p68k 68040\n")
