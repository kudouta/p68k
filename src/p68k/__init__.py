#!/usr/bin/env python3

"""p68k: 68000 ファミリーの逆アセンブラー。

    import p68k

    result = p68k.walk(data, base, entries)              # 入口からたどる
    text = p68k.disassemble(data, base, data_ranges)     # 組み直せるソース
    start, image = p68k.assemble(text)                   # ソースを組み立てる
    results = p68k.assemble_chunks(chunks)               # 行ごとの結果

* 命令の表: src/p68k/tables（YAML）。tools/generate_tables.py が検査して _tables.py に書き出す
* コア: src/p68k/cores.yaml（コアごとに使うブロックと規則のバージョン）
* 解釈器: p68k._decoder（命令を構造で返す）
* 整形: p68k._format（今は Motorola 表記だけ）
* アセンブラ: p68k._lines（行）、p68k._tokenizer（トークン）、p68k._evaluator（式）、
  p68k._symbols（名前）、p68k._conditions（条件）、p68k._rows（行の中身）、
  p68k._instructions（命令とオペランド）、p68k._assembly（組み立て）、p68k._assembler（命令の字）
* 公開する関数（フロントエンド）: p68k.frontend（walk、disassemble、assemble、assemble_chunks）。
  CLI は p68k.__main__

公開するのは、この 4 つの関数と、ソースのエラー（SourceError。エラーの行の位置を属性に持つ）と、
データの行に付ける字の表の既定値（DEFAULT_CHARACTERS。disassemble の characters や、config の chr に、
一部を変えて渡すため）と、バージョンだけ。コアや命令の構造は、今は公開しない。
"""

from p68k.__about__ import __version__
from p68k.frontend import (
    DEFAULT_CHARACTERS,
    SourceError,
    assemble,
    assemble_chunks,
    disassemble,
    walk,
)

__all__ = [
    "DEFAULT_CHARACTERS",
    "SourceError",
    "__version__",
    "assemble",
    "assemble_chunks",
    "disassemble",
    "walk",
]
