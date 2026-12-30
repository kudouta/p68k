#!/usr/bin/env python3

"""README.md と英語の README.en.md の作りがそろっていることの検査。

2 つのファイルを手で合わせるので、片方だけを直す間違いが起きやすい。訳が古くなったかは
機械では分からないので、作りがそろっているかを見る。

* 印（HTML のコメント）の並び
* コードの例（コメントを除いた中身）
* リンクの先の並び（2 つの README どうしのリンクは除く）
* 見出しの深さの並び
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JA = (ROOT / "README.md").read_text(encoding="utf-8")
EN = (ROOT / "README.en.md").read_text(encoding="utf-8")


def code_blocks(text):
    """コードの例を、言語と、コメントと空行を除いた行にして並べる。

    Args:
        text (str): README の中身。

    Returns:
        list[tuple[str, list[str]]]: 言語と行。`text` の例は `#` を除かない。
    """
    found = []
    for language, body in re.findall(r"^```(\w*)\n(.*?)^```", text, re.S | re.M):
        lines = body.splitlines()
        if language != "text":
            lines = [re.split(r"(?:^|\s)# ", line)[0].rstrip() for line in lines]
        found.append((language, [line for line in lines if line]))
    return found


def links(text):
    """リンクの先を、出てくる順に並べる。

    Args:
        text (str): README の中身。

    Returns:
        list[str]: リンクの先。2 つの README どうしのリンクは除く。
    """
    found = re.findall(r"\]\(([^)\s]+)\)", text)
    return [link for link in found if link not in ("README.md", "README.en.md")]


def test_marks_are_in_the_same_order():
    """印が同じ順に並ぶ。"""
    pattern = r"<!-- [\w:/]+"
    assert re.findall(pattern, EN) == re.findall(pattern, JA)


def test_code_examples_are_the_same():
    """コードの例の、言語と中身（コメントを除く）が同じ。"""
    assert code_blocks(JA)
    assert code_blocks(EN) == code_blocks(JA)


def test_links_are_in_the_same_order():
    """リンクの先が同じ順に並ぶ。"""
    assert links(JA)
    assert links(EN) == links(JA)


def test_headings_have_the_same_levels():
    """見出しの深さが同じ順に並ぶ。"""
    pattern = r"^(#+) (?=\S)"
    assert re.findall(pattern, EN, re.M) == re.findall(pattern, JA, re.M)


def test_each_links_to_the_other():
    """どちらの README も、もう一方へのリンクで始まる。"""
    assert JA.startswith("[English](README.en.md)")
    assert EN.startswith("English | [日本語](README.md)")
