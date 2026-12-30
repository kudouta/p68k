#!/usr/bin/env python3

"""アセンブラの仕様の文書（docs/assembler-spec.md）の番号の検査。

ソースコード、テスト、道具のコメントは「仕様 5.3」のように、この文書の章と節を番号で指す。
節を消したり番号を変えたりして、指す先が無くなったら、ここで気付けるようにする。
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "assembler-spec.md"
# 参照を書いてよい所
FOLDERS = ("src", "tests", "tools", "docs")


def headings():
    """仕様の文書にある章と節の番号を並べる。

    Returns:
        list[str]: 書いてある順の番号。例: `["0", "1", "2", "3", "3.1"]`
    """
    text = SPEC.read_text(encoding="utf-8")
    return re.findall(r"^#+ (\d+(?:\.\d+)?)[. ]", text, re.MULTILINE)


def test_section_numbers_are_unique():
    """同じ番号の章や節が 2 つ無い。"""
    numbers = headings()
    assert numbers
    assert len(numbers) == len(set(numbers))


def test_references_point_to_sections():
    """「仕様 N.N」の指す章と節が、すべて文書にある。"""
    known = set(headings())
    missing = []
    count = 0
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*")):
            if path.suffix not in (".py", ".yaml", ".md"):
                continue
            text = path.read_text(encoding="utf-8")
            for number in re.findall(r"仕様(?:の)? ?(\d+(?:\.\d+)?)", text):
                count += 1
                if number not in known:
                    missing.append(f"{path.relative_to(ROOT)}: {number}")
    assert count, "参照が 1 つも見つからない"
    assert not missing, missing


def test_chapter_references_inside_the_spec():
    """文書の中の「N 章」の指す章が、すべて文書にある。"""
    known = set(headings())
    text = SPEC.read_text(encoding="utf-8")
    numbers = re.findall(r"(?<![\d.])(\d{1,2}(?:\.\d+)?) 章", text)
    assert numbers
    assert not set(numbers) - known
