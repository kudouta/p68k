#!/usr/bin/env python3

"""CLI（src/p68k/__main__.py）の検査。

CLI は実際の表で読む。検査に 68k の事実を書かないよう、決まった種から作ったでたらめなバイト列を
使い、命令の字は見ずに、組み直すと元のバイト列に戻ることと、config の読み方だけを確かめる。
"""

import random

import pytest

from p68k import _decoder, frontend
from p68k.__main__ import main

BASE = 0x40000
SIZE = 4096


def _write(path, data):
    """バイト列をファイルに書く。

    Args:
        path (Path): ファイル。
        data (bytes): バイト列。

    Returns:
        Path: ファイル。
    """
    path.write_bytes(data)
    return path


@pytest.fixture
def rom(tmp_path):
    """でたらめなバイト列と、それを置く config。

    Returns:
        tuple[Path, bytes, Path]: config、バイト列、作業の場所。
    """
    data = random.Random(68).randbytes(SIZE)
    _write(tmp_path / "a.bin", data[: SIZE // 2])
    _write(tmp_path / "b.bin", data[SIZE // 2 :])
    config = tmp_path / "config.py"
    config.write_text(
        f"bins = [('b.bin', {BASE + SIZE // 2}), ('a.bin', {BASE})]\n"
        "chr = tuple('#' for _ in range(256))\n"
        f"comments = {{{BASE}: 'head'}}\n",
        encoding="utf-8",
    )
    return config, data, tmp_path


@pytest.mark.parametrize("dump", [[], ["-n"]])
def test_disasm_and_asm_round_trip(rom, monkeypatch, dump):
    """disasm の出力を asm で組み立てると、元のバイト列に戻る。"""
    config, data, where = rom
    monkeypatch.chdir(where)
    assert main(["disasm", "-c", str(config), "-o", "out.s", *dump]) == 0
    text = (where / "out.s").read_text(encoding="utf-8")
    assert "; head" in text and "[#" in text
    assert main(["asm", "-f", "out.s", "-o", "out.bin"]) == 0
    assert (where / "out.bin").read_bytes() == data


def test_walk_prints_config(rom, monkeypatch, capsys):
    """walk の出力は、そのまま config に写せる Python。"""
    config, data, where = rom
    monkeypatch.chdir(where)
    assert main(["walk", "-c", str(config), "-e", str(BASE)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# walk: ")
    found = {}
    exec(out, {}, found)
    for low, high in found["data"]:
        assert BASE <= low <= high < BASE + SIZE


def test_input_and_base(tmp_path, capsys):
    """-i と -b でもバイト列を渡せる。"""
    path = _write(tmp_path / "x.bin", random.Random(1).randbytes(64))
    assert main(["disasm", "-i", str(path), "-b", str(BASE), "-n"]) == 0
    assert capsys.readouterr().out.startswith(f";!p68k 68030\n    org 0x{BASE:X}")


@pytest.mark.parametrize(
    "config, extra",
    [
        ("bins = [('a.bin', 0), ('a.bin', 100)]\n", []),
        ("bins = [('none.bin', 0)]\n", []),
        ("bins = [('a.bin', 0)]\nlabels = {100: 'far'}\n", []),
        ("bins = [('a.bin', 0)]\nentry = ['x']\n", []),
        ("bins = [('a.bin', 0)]\nchr = ('a',)\n", []),
        ("raise RuntimeError('broken')\n", []),
        ("", []),
        # 型の違う値も、Python のトレースバックでなく Error の 1 行で止める
        ("bins = 5\n", []),
        ("bins = [('a.bin', 0)]\nentry = 8\n", []),
        ("bins = [('a.bin', 0)]\ndata = 5\n", []),
        ("bins = [('a.bin', 0)]\nlabels = [1]\n", []),
        ("bins = [('a.bin', 0)]\ncomments = 3\n", []),
        ("bins = [('a.bin', 0)]\nequ = [1]\n", []),
        ("bins = [('a.bin', 0)]\nchr = 5\n", []),
        ("bins = [('a.bin', 0)]\nnext_words = 3\n", []),
        ("bins = [('a.bin', 0)]\nfollow = 3\n", []),
        # 値の中の型の違い
        ("bins = [('a.bin', 0)]\nlabels = {'a': 'x'}\n", []),
        ("bins = [('a.bin', 0)]\nlabels = {0: 5}\n", []),
        ("bins = [('a.bin', 0)]\ncomments = {'a': 'x'}\n", []),
        ("bins = [('a.bin', 0)]\ncomments = {0: {'line': 5}}\n", []),
        ("bins = [('a.bin', 0)]\ncomments = {0: {'block': ['x']}}\n", []),
        ("bins = [('a.bin', 0)]\nequ = {256: {'name': 'x', 'comment': 5}}\n", []),
        ("bins = [('a.bin', 0)]\nequ = {256: {'name': 5}}\n", []),
        # 負の数
        ("bins = [('a.bin', 0)]\nvectors = -1\n", []),
    ],
)
def test_bad_config_is_an_error(tmp_path, monkeypatch, capsys, config, extra):
    """使えない config は、Error の 1 行で止める（終了コード 1）。"""
    monkeypatch.chdir(tmp_path)
    _write(tmp_path / "a.bin", bytes(8))
    (tmp_path / "config.py").write_text(config, encoding="utf-8")
    assert main(["disasm", "-c", "config.py", *extra]) == 1
    assert capsys.readouterr().err.startswith("Error: ")


def test_walk_needs_an_entry(tmp_path, capsys):
    """walk は入口が無ければ止める。"""
    path = _write(tmp_path / "x.bin", bytes(8))
    assert main(["walk", "-i", str(path)]) == 1
    assert "no entry points" in capsys.readouterr().err


def test_walk_stops_when_the_input_is_out_of_range(tmp_path, capsys):
    """walk も、disasm と同じく、コアのアドレスの幅を外れる入力を Error の 1 行で止める。"""
    path = _write(tmp_path / "x.bin", bytes(8))
    for command in ("disasm", "walk"):
        extra = ["-e", "0xFFFFFC"] if command == "walk" else []
        options = ["-i", str(path), "-b", "0xFFFFFC", "--cpu", "68000", *extra]
        assert main([command, *options]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("Error: the input from 0xfffffc to 0x1000003 ")


def test_missing_config_and_bad_source(tmp_path, monkeypatch, capsys):
    """config が無い、ソースが組み立てられない、も Error の 1 行で止める。"""
    monkeypatch.chdir(tmp_path)
    assert main(["disasm", "-c", "nothing_here"]) == 1
    (tmp_path / "bad.s").write_text("    dc.q 1\n", encoding="utf-8")
    assert main(["asm", "-f", "bad.s", "-o", "bad.bin"]) == 1
    assert capsys.readouterr().err.count("Error: ") == 2


def test_walk_options(rom, monkeypatch, capsys):
    """walk の config の address_bits、call_seeds、follow を読む。"""
    config, _, where = rom
    monkeypatch.chdir(where)
    with config.open("a", encoding="utf-8") as f:
        f.write("address_bits = 24\ncall_seeds = 1\nfollow = [('zz', 'a6')]\n")
    assert main(["walk", "-c", str(config), "-e", str(BASE)]) == 0
    assert " call targets as entry points" in capsys.readouterr().out
    with config.open("a", encoding="utf-8") as f:
        f.write("follow = ['bad']\n")
    assert main(["walk", "-c", str(config), "-e", str(BASE)]) == 1


def test_data_format_and_equ(rom, monkeypatch):
    """config の data の fmt と equ を読み、組み直すと元のバイト列に戻る。"""
    config, data, where = rom
    monkeypatch.chdir(where)
    with config.open("a", encoding="utf-8") as f:
        f.write(f"data = [{{'range': ({BASE}, {BASE + 99}), 'fmt': 'b w l'}}]\n")
        f.write("equ = {0x10: 'LowThing', 0x20: {'name': 'Other', 'comment': 'x'}}\n")
    assert main(["disasm", "-c", str(config), "-o", "out.s"]) == 0
    text = (where / "out.s").read_text(encoding="utf-8")
    assert text.startswith(";!p68k 68030\nLowThing equ 0x10\nOther equ 0x20")
    assert "    dc.l " in text
    assert main(["asm", "-f", "out.s", "-o", "out.bin"]) == 0
    assert (where / "out.bin").read_bytes() == data


def test_vectors_need_a_table(rom, monkeypatch, capsys):
    """vectors は、表に例外ベクターの表が無ければ Error で止める（入口の代わりにもなる）。"""
    config, _, where = rom
    monkeypatch.chdir(where)
    with config.open("a", encoding="utf-8") as f:
        f.write("vectors = 2\n")
    # 表に例外ベクターの表が無いときの形にする（実物の表には例外ベクターの表があるため）
    tables = {**frontend.TABLES, "vectors": None}
    monkeypatch.setattr(frontend, "TABLES", tables)
    monkeypatch.setattr(_decoder, "TABLES", tables)
    assert main(["walk", "-c", str(config)]) == 1
    assert "vectors.yaml" in capsys.readouterr().err
