"""使う人に見える文が英語であることの検査。

エラーメッセージ、CLI のヘルプと報告の行、API の名前は英語にする。コメントと docstring は日本語のままで
よいので、grep でなく構文木で、docstring を除いた文字列のリテラルを見る。

`src/p68k` の文字列のリテラルは**全部**見る。定数に入れてから出す経路も塞ぐため。
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# ひらがな、カタカナ、CJK 統合漢字、全角の記号
JAPANESE = re.compile(r"[　-ヿ一-鿿＀-￯]")


def docstring_ids(tree):
    """docstring の文字列のノードの id を集める。

    Args:
        tree (ast.Module): 構文木。

    Returns:
        set[int]: モジュール、関数、クラスの先頭の文字列のノードの `id()`。
    """
    found = set()
    for node in ast.walk(tree):
        if not isinstance(
            node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            continue
        first = node.body[0] if node.body else None
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            found.add(id(first.value))
    return found


def japanese_literals(path):
    """docstring を除いた文字列のリテラルのうち、日本語を含むものを並べる。

    Args:
        path (Path): Python のファイル。

    Returns:
        list[str]: `ファイル名:行: 'リテラルの頭'` の並び。
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = docstring_ids(tree)
    hits = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in skip
            and JAPANESE.search(node.value)
        ):
            hits.append(f"{path.name}:{node.lineno}: {node.value[:60]!r}")
    return hits


def test_package_strings_are_english():
    """src/p68k の文字列のリテラル（docstring を除く）に日本語が無い。"""
    files = sorted((ROOT / "src" / "p68k").glob("*.py"))
    assert len(files) > 10, "ファイルが少なすぎる（検査が空振りする）"
    hits = [hit for path in files for hit in japanese_literals(path)]
    assert hits == [], "使う人に見える文が日本語:\n" + "\n".join(hits)


def test_checker_finds_japanese(tmp_path):
    """検査そのものが、日本語の文字列を見つけ、docstring とコメントは見逃す。"""
    path = tmp_path / "sample.py"
    path.write_text(
        '"""モジュールの説明。"""\n'
        "\n"
        "\n"
        "def f():\n"
        '    """関数の説明。"""\n'
        "    # コメント\n"
        '    raise ValueError("数でない")\n',
        encoding="utf-8",
    )
    assert japanese_literals(path) == ["sample.py:7: '数でない'"]
