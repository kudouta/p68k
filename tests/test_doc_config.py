#!/usr/bin/env python3

"""config の文書（docs/config.md）の例が、CLI と同じ検査を通ることの検査。

文書の例は、利用者がそのまま config に写すものなので、次のことを確かめる。

* Python の例は、どれも構文として通り、実行できる
* 例が書く config のキーは、文書のキーの一覧の表にある。表のキーには、どれも節と例がある
* 例の値は、CLI が config を読むときと同じ検査を通る

例が指すファイル（bins）やアドレスは架空なので、ファイルを読んだり、逆アセンブルしたりはしない。
印 `<!-- file: 名前 -->` の付いた例は、test_doc_examples.py が CLI で走らせるので、キーの名前だけを見る。
"""

import ast
import re
from pathlib import Path

import pytest

from p68k import _listing, frontend

DOC = Path(__file__).resolve().parents[1] / "docs" / "config.md"
TEXT = DOC.read_text(encoding="utf-8")
BLOCKS = re.findall(r"```python\n(.*?)```", TEXT, re.DOTALL)
RUN_BY_CLI = re.findall(r"<!-- file: .+? -->\n\n```python\n(.*?)```", TEXT, re.DOTALL)
KEYS = re.findall(r"^\| \[`([a-z_]+)`\]\(#", TEXT, re.MULTILINE)
_CORE = frontend.make_core(frontend.DEFAULT_CPU)


def _assigned(block):
    """例が書く名前（いちばん外側で代入する名前）。

    Args:
        block (str): 例。

    Returns:
        list[str]: 名前。
    """
    names = []
    for node in ast.parse(block).body:
        if isinstance(node, ast.Assign):
            names += [t.id for t in node.targets if isinstance(t, ast.Name)]
    return names


def _check(key, value):
    """config のキーの値を、CLI と同じ検査に通す。

    Args:
        key (str): キー。
        value (object): 値。
    """
    if key == "bins":
        assert all(isinstance(p, str) and isinstance(a, int) for p, a in value)
    elif key == "cpu":
        assert value in frontend.cpu_names()
    elif key == "entry":
        assert all(isinstance(a, int) for a in value)
    elif key == "vectors":
        assert isinstance(value, int) or set(value) == {"base", "count"}
    elif key == "data":
        _, formats = frontend.split_data(value)
        checker = _listing.Listing(_CORE)
        for _, _, fmt in formats:
            checker.check_format(fmt)
    elif key == "labels":
        assert all(re.match(r"^[A-Za-z_][A-Za-z0-9_@]*$", n) for n in value.values())
    elif key == "comments":
        _listing.normalize_comments(value)
    elif key == "equ":
        _listing._normalize_equ(value)
    elif key == "chr":
        _listing.check_characters(value)
    elif key == "next_words":
        frontend.check_next_words(value)
    elif key == "address_bits":
        frontend.Image(b"", 0, address_bits=value)
    elif key == "call_seeds":
        assert isinstance(value, int) and value >= 0
    elif key == "follow":
        frontend.follow_rules(value)
    else:
        raise AssertionError(f"検査の無いキー: {key}")


def test_examples_are_found():
    """例とキーの一覧が読めている（読み取りの空振りで合格にならない）。"""
    assert len(BLOCKS) >= 10, "例が少なすぎる"
    assert len(KEYS) >= 10, "キーの一覧が読めていない"
    assert RUN_BY_CLI, "CLI で走らせる例が読めていない"


@pytest.mark.parametrize("block", BLOCKS, ids=lambda b: b.split("=")[0].strip()[:20])
def test_example_runs_and_passes_checks(block):
    """例は実行でき、書くキーは一覧にあり、値は CLI と同じ検査を通る。"""
    names = _assigned(block)
    assert names, "何も書いていない例"
    for name in names:
        assert name in KEYS or name.startswith("_"), f"一覧に無いキー: {name}"
    if block in RUN_BY_CLI:
        return
    # 同じキーを 2 つの書き方で並べた例もあるので、1 文ずつ実行して、その都度確かめる
    namespace = {}
    for node in ast.parse(block).body:
        exec(compile(ast.Module([node], []), str(DOC), "exec"), namespace)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in KEYS:
                    _check(target.id, namespace[target.id])


def test_every_key_has_a_section_and_an_example():
    """一覧のキーには、どれも節と例がある。"""
    written = {name for block in BLOCKS for name in _assigned(block)}
    for key in KEYS:
        assert f"\n## {key}\n" in TEXT, f"節が無い: {key}"
        assert key in written, f"例が無い: {key}"
