#!/usr/bin/env python3

"""使い方の文書（README.md と docs/*.md）の例が、今の p68k の動きと同じであることの検査。

文書の例の前に置いた印（HTML のコメント）で、確かめ方を決める。印の無い例は確かめない。

* `<!-- file: 名前 -->`: 次の例を、その名前のファイルに書く（後ろのコマンドが読む）
* `<!-- run -->`: 次の例（1 行のコマンド）を走らせ、その次の例と出力を比べる
* `<!-- run:silent -->`: 次の例（1 行のコマンド）を走らせ、出力が無く、終了コードが 0 であることを確かめる
* `<!-- check:asm -->`: 次の例を組み立てる。行のコメントが 16 進の数だけなら、その行のバイト列と比べる
* `<!-- check:run -->`: 次の Python の例を走らせる。続けて `<!-- output -->` があれば、その次の例と
  出力を比べる。同じ文書の Python の例は、同じ名前の空間で、順に走らせる
* `<!-- check:same A B -->`: 2 つのファイルが同じバイト列であることを確かめる

文書ごとに空の作業場所を作り、印を文書の順に当てる。
"""

import contextlib
import io
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

import p68k

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    ROOT / "README.md",
    ROOT / "README.en.md",
    *sorted((ROOT / "docs").glob("*.md")),
]

# 印か、例（コードのかたまり）
_PIECE = re.compile(
    r"^<!-- (?P<mark>.+?) -->$|^```(?P<lang>\w*)\n(?P<body>.*?)^```$",
    re.DOTALL | re.MULTILINE,
)
# 行のコメントが、16 進の数（2 桁以上のかたまり）を空白で区切って並べただけのもの
_HEX_COMMENT = re.compile(r";\s*([0-9a-fA-F]{2,}(?:\s+[0-9a-fA-F]{2,})*)\s*$")
# 文書の例は、ふつうの端末の幅で出たヘルプと比べる
_COLUMNS = "80"


def _pieces(text):
    """文書を、印と例の並びに分ける。

    Args:
        text (str): 文書。

    Returns:
        list[tuple[str, str]]: ("mark", 印の中身) か ("block", 例の中身) の並び。
            例: `[("mark", "run"), ("block", "p68k --help\\n")]`
    """
    pieces = []
    for m in _PIECE.finditer(text):
        if m.group("mark") is not None:
            pieces.append(("mark", m.group("mark")))
        else:
            pieces.append(("block", m.group("body")))
    return pieces


def _steps(text):
    """印と、印が当たる例を組にする。

    Args:
        text (str): 文書。

    Returns:
        list[tuple[str, list[str]]]: (印, 当たる例の並び) の並び。`run` と、`output` の続く
            `check:run` は例を 2 つ取る。`check:same` は例を取らない。
    """
    pieces = _pieces(text)
    steps = []
    i = 0
    while i < len(pieces):
        kind, value = pieces[i]
        i += 1
        if kind != "mark" or not _is_check(value):
            continue
        if value.startswith("check:same "):
            steps.append((value, []))
            continue
        blocks = [_next_block(pieces, i)]
        i = _after_next_block(pieces, i)
        if value == "run":
            blocks.append(_next_block(pieces, i))
            i = _after_next_block(pieces, i)
        elif (
            value == "check:run" and i < len(pieces) and pieces[i] == ("mark", "output")
        ):
            blocks.append(_next_block(pieces, i + 1))
            i = _after_next_block(pieces, i + 1)
        steps.append((value, blocks))
    return steps


def _is_check(mark):
    """確かめ方の印か。

    Args:
        mark (str): 印の中身。

    Returns:
        bool: 確かめ方の印なら True。
    """
    return (
        mark.startswith("file: ")
        or mark.startswith("check:same ")
        or mark in ("run", "run:silent", "check:asm", "check:run")
    )


def _next_block(pieces, i):
    """i から後ろの、最初の例。

    Args:
        pieces (list[tuple[str, str]]): 印と例の並び。
        i (int): 探し始める所。

    Returns:
        str: 例の中身。
    """
    for kind, value in pieces[i:]:
        if kind == "block":
            return value
        raise AssertionError(f"印の後ろに例が無い（{value}）")
    raise AssertionError("文書の終わりまで例が無い")


def _after_next_block(pieces, i):
    """i から後ろの、最初の例の次の所。

    Args:
        pieces (list[tuple[str, str]]): 印と例の並び。
        i (int): 探し始める所。

    Returns:
        int: 例の次の所。
    """
    while pieces[i][0] != "block":
        i += 1
    return i + 1


def _run_command(command, workdir):
    """文書のコマンド（`p68k …`）を走らせる。

    Args:
        command (str): コマンドの行。
        workdir (Path): 作業場所。

    Returns:
        tuple[int, str]: 終了コードと、標準出力の後ろに標準エラー出力をつないだもの。
    """
    words = shlex.split(command)
    assert words[0] == "p68k", f"p68k のコマンドでない: {command}"
    env = dict(os.environ, COLUMNS=_COLUMNS, PYTHONIOENCODING="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "p68k", *words[1:]],
        cwd=workdir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


def _check_asm(block, name):
    """アセンブリの例を組み立て、コメントに書いたバイト列と比べる。

    Args:
        block (str): 例。
        name (str): 文書の名前（エラーの位置に出す）。
    """
    rows = p68k.assemble_chunks([(name, block.splitlines())])
    for row in rows:
        m = _HEX_COMMENT.search(row["text"])
        if m is None:
            continue
        expected = "".join(m.group(1).split()).lower()
        assert row.get("data") is not None, f"バイトを置かない行: {row['text']}"
        assert row["data"].hex() == expected, row["text"]


def _check_python(block, names, workdir):
    """Python の例を走らせ、出力を返す。

    Args:
        block (str): 例。
        names (dict): 名前の空間（同じ文書の例で使い回す）。
        workdir (Path): 作業場所。

    Returns:
        str: 標準出力に書いたもの。
    """
    out = io.StringIO()
    with _chdir(workdir), contextlib.redirect_stdout(out):
        exec(compile(block, "<doc>", "exec"), names)
    return out.getvalue()


@contextlib.contextmanager
def _chdir(path):
    """作業場所を一時的に変える（Python 3.10 には contextlib.chdir が無い）。

    Args:
        path (Path): 作業場所。

    Yields:
        None: 変えている間。
    """
    before = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


def _same_output(actual, expected):
    """出力が同じか（終わりの改行の数は問わない）。

    Args:
        actual (str): 出た出力。
        expected (str): 文書に書いた出力。

    Returns:
        bool: 同じなら True。
    """
    return actual.rstrip("\n") == expected.rstrip("\n")


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.name)
def test_doc_examples(doc, tmp_path):
    """文書の印の付いた例が、どれも今の動きと同じ。"""
    text = doc.read_text(encoding="utf-8")
    names = {}
    for mark, blocks in _steps(text):
        if mark.startswith("file: "):
            (tmp_path / mark[len("file: ") :]).write_text(blocks[0], encoding="utf-8")
        elif mark in ("run", "run:silent"):
            command = blocks[0].strip()
            code, output = _run_command(command, tmp_path)
            if mark == "run:silent":
                assert (code, output) == (0, ""), command
                continue
            expected = blocks[1]
            assert code == (1 if expected.startswith("Error:") else 0), command
            assert _same_output(output, expected), f"{command}\n{output}"
        elif mark == "check:asm":
            _check_asm(blocks[0], doc.name)
        elif mark == "check:run":
            output = _check_python(blocks[0], names, tmp_path)
            if len(blocks) > 1:
                assert _same_output(output, blocks[1]), output
        else:
            first, second = mark[len("check:same ") :].split()
            assert (tmp_path / first).read_bytes() == (tmp_path / second).read_bytes()


@pytest.mark.parametrize(
    "name",
    ["README.md", "cli.md", "config.md", "language.md", "python-api.md", "workflow.md"],
)
def test_doc_has_checked_examples(name):
    """使い方の文書には、確かめる例がある（印の書き損じで、黙って確かめなくならないように）。"""
    doc = next(p for p in DOCS if p.name == name)
    assert _steps(doc.read_text(encoding="utf-8"))


def test_hex_comment_reads_only_hex():
    """16 進の数だけのコメントを読み、ほかのコメントは読まない。"""
    assert _HEX_COMMENT.search("    nop ; 4e71").group(1) == "4e71"
    assert (
        _HEX_COMMENT.search("    jmp x ; 4ef9 0012 3456").group(1) == "4ef9 0012 3456"
    )
    assert _HEX_COMMENT.search("loop: ; ラベルだけの行") is None
    assert _HEX_COMMENT.search("    dc.b 'a' ; a") is None
