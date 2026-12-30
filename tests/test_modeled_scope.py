"""モデル化範囲（docs/modeled-scope.md）の表の検査。

文書の表を読み、次のことを確かめる。

* 表が読めていること。読み取りの空振りで「何も無いので合格」にならないよう、
  各表に行があり、番号が 1 から欠けずに並ぶことを確かめる
* 「載せない」と「決めたこと」の各行に、出所・理由・帰結がそろっていること
* 「載せない」と「決めたこと」の帰結が、1 ワード目の分け方の「未定義」であること
* X7（F-line）の範囲と X8（A-line）の範囲が重ならないこと

68k の事実はこのテストに書かない。範囲の値は、すべて文書から読む。
"""

import re
from pathlib import Path

import pytest

DOC = Path(__file__).resolve().parents[1] / "docs" / "modeled-scope.md"

HEADING = re.compile(r"^(#{2,3}) (.+)$")
HEX_RANGE = re.compile(r"`\$([0-9A-Fa-f]{4})`〜`\$([0-9A-Fa-f]{4})`")


def read_tables(text):
    """見出しごとに、その直下の表を、見出しの欄名をキーにした行のリストで返す。

    Args:
        text (str): 文書の中身。

    Returns:
        dict[str, list[dict[str, str]]]: 見出しと、表の行（欄名をキーにした辞書）。
    """
    tables = {}
    heading = None
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = HEADING.match(lines[i])
        if m:
            heading = m.group(2).strip()
            i += 1
            continue
        if lines[i].startswith("|") and heading is not None:
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(
                    [c.strip() for c in lines[i].strip().strip("|").split("|")]
                )
                i += 1
            header, separator, *rows = block
            assert all(set(c) <= set("-: ") for c in separator), (
                f"{heading}: 表の 2 行目が区切りではない"
            )
            for row in rows:
                assert len(row) == len(header), (
                    f"{heading}: 欄の数が見出しと違う行 {row}"
                )
            assert heading not in tables, f"{heading}: 1 つの見出しの下に表が 2 つある"
            tables[heading] = [dict(zip(header, row, strict=True)) for row in rows]
            continue
        i += 1
    return tables


@pytest.fixture(scope="module")
def tables():
    """モデル化範囲の文書の表を読む。

    Returns:
        dict[str, list[dict[str, str]]]: 見出しと、表の行。
    """
    return read_tables(DOC.read_text(encoding="utf-8"))


# 見出し、番号の接頭辞、中身が空であってはならない欄
NUMBERED = [
    ("載せる", "I", ["コア", "内容", "出所"]),
    ("正誤表", "E", ["PRM の印刷ページ", "内容", "範囲との関係"]),
    ("載せない", "X", ["載せないもの", "出所", "理由", "帰結"]),
    ("決めたこと", "D", ["決めたこと", "出所", "理由", "帰結"]),
]


@pytest.mark.parametrize(("heading", "prefix", "required"), NUMBERED)
def test_numbered_table_is_read(tables, heading, prefix, required):
    """表があり、番号が 1 から欠けずに並び、必要な欄がそろっている。"""
    rows = tables.get(heading)
    assert rows, f"「{heading}」の表が読めない"
    numbers = [row["#"] for row in rows]
    assert numbers == [f"{prefix}{n}" for n in range(1, len(rows) + 1)], numbers
    for row in rows:
        for column in required:
            assert row.get(column), f"{row['#']}: 「{column}」が空"


@pytest.mark.parametrize("heading", ["載せない", "決めたこと"])
def test_consequence_is_undefined(tables, heading):
    """載せないもの・決めたことの帰結は、1 ワード目の分け方の「未定義」に入る。"""
    undefined = [
        row["区分"]
        for row in tables["1 ワード目の分け方"]
        if row["区分"] == "**未定義**"
    ]
    assert undefined, "1 ワード目の分け方に「未定義」の区分が無い"
    for row in tables[heading]:
        assert row["帰結"].startswith("未定義"), (
            f"{row['#']}: 帰結が「未定義」でない: {row['帰結']}"
        )


def test_core_column_names_known_cores(tables):
    """「載せる」のコアの欄は、「作るコア」の表にあるコアか「両方」。"""
    cores = {row["コア"] for row in tables["作るコア"]}
    assert len(cores) == len(tables["作るコア"]) >= 1
    for row in tables["載せる"]:
        assert row["コア"] in cores | {"両方"}, (
            f"{row['#']}: 知らないコア {row['コア']}"
        )


def only_range(text, where):
    """字の中に書かれた 16 進の範囲（`$xxxx`〜`$xxxx`）を 1 つだけ読む。

    Args:
        text (str): 表のセルの字。
        where (str): エラーメッセージに出す場所。

    Returns:
        range: 範囲（終わりを含む）。
    """
    found = HEX_RANGE.findall(text)
    assert len(found) == 1, f"{where}: 範囲がちょうど 1 つ書かれていない: {found}"
    lo, hi = (int(v, 16) for v in found[0])
    assert lo <= hi, f"{where}: 範囲の始まりが終わりより後ろ"
    return range(lo, hi + 1)


def row_by_number(tables, heading, number):
    """見出しの表から、番号の行を 1 つ選ぶ。

    Args:
        tables (dict[str, list[dict[str, str]]]): 見出しと表の行。
        heading (str): 見出し。
        number (str): 番号（I1 など）。

    Returns:
        dict[str, str]: 行。
    """
    rows = [row for row in tables[heading] if row["#"] == number]
    assert len(rows) == 1, f"「{heading}」に {number} がちょうど 1 行ない"
    return rows[0]


def test_aline_and_x7_are_disjoint(tables):
    """X7（F-line）の範囲と X8（A-line）の範囲が重ならない。"""
    x7 = only_range(row_by_number(tables, "載せない", "X7")["載せないもの"], "X7")
    x8 = only_range(row_by_number(tables, "載せない", "X8")["載せないもの"], "X8")
    assert not set(x7) & set(x8)
