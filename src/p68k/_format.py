#!/usr/bin/env python3

"""命令の構造を文字にする整形の部品。

整形は表記（Notation）を 1 つ受け取る。今あるのは Motorola 表記（モードの書き方は表の
syntax のとおり、数は 0x の 16 進）だけ。gcc（GNU as）の表記などを足すときは、表記に
レジスターの前に付ける字（`%` など）と、モードの書き方を表の syntax から取るか表記が持つかを足す。

細部（大文字か小文字か、桁のそろえ方など）は、まだ決めていない。
"""

import re
from dataclasses import dataclass

from p68k._decoder import (
    Code,
    Displacement,
    Mode,
    Number,
    Register,
    RegisterList,
)

_REGISTER_NAME = re.compile(r"^([a-z]+)([0-9]+)$")
# アドレスは、コアによらず 32 ビットの整数で扱う（p68k._decoder と同じ）
_ADDRESS_MASK = (1 << 32) - 1
# 即値の欄の種類（表の書式の欄の kind）
_IMMEDIATE = "immediate"


@dataclass(frozen=True)
class Notation:
    """表記（数の書き方、名前とサイズのつなぎ方）。

    Attributes:
        number_prefix (str): 16 進の数の前の字（"0x" か "$"）。
        size_separator (str): 名前とサイズ指定の間の字。
    """

    number_prefix: str = "0x"
    size_separator: str = "."

    def number(self, value):
        """数を 16 進の字にする。

        Args:
            value (int): 数（負なら前に - を付ける）。

        Returns:
            str: 16 進の字。
        """
        sign = "-" if value < 0 else ""
        return f"{sign}{self.number_prefix}{abs(value):X}"


MOTOROLA = Notation()


def register_list(registers):
    """レジスターリストを、続いた番号を「-」でまとめ、「/」でつなぐ。

    Args:
        registers (tuple[str, ...]): レジスターの名前の並び。

    Returns:
        str: まとめた字（例: `d0-d2/a0`）。
    """
    groups = []
    for name in registers:
        m = _REGISTER_NAME.match(name)
        key = (m.group(1), int(m.group(2))) if m else (name, -1)
        last = groups[-1][-1] if groups else None
        if last and m and last[0] == key[0] and last[1] == key[1] - 1:
            groups[-1].append((*key, name))
        else:
            groups.append([(*key, name)])
    return "/".join(g[0][2] if len(g) == 1 else f"{g[0][2]}-{g[-1][2]}" for g in groups)


def _address_text(address, notation, labels):
    """アドレスを文字にする。ラベルがあればラベル、無ければ数。

    Args:
        address (int): アドレス（32 ビット）。
        notation (Notation): 表記。
        labels (Mapping[int, str] | None): アドレスからラベルを引く。
            例: `{4096: "start", 4352: "xyz_loop"}`

    Returns:
        str: 文字。
    """
    if labels is not None and address in labels:
        return labels[address]
    return notation.number(address)


def _value_text(value, notation=MOTOROLA, labels=None, real_sizes=frozenset()):
    """欄の値を文字にする。

    Args:
        value: 欄の値（None はワードの数が 0 の欄）。
        notation (Notation): 表記。
        labels (Mapping[int, str] | None): アドレスからラベルを引く（分岐先と、アドレスの欄の値に使う）。
        real_sizes (Collection[str]): 即値をビットパターンの包み `bits(…)` で書くサイズ指定
            （浮動小数点の数のデータの形）。

    Returns:
        str: 文字。

    Raises:
        TypeError: 文字にできない値。
    """
    if value is None:
        return ""  # サイズの表でワードの数が 0 の欄（その欄が無い）
    if isinstance(value, Register):
        return f"{value.file}{value.number}"
    if isinstance(value, Code):
        return value.letter
    if isinstance(value, Number):
        if value.address and labels is not None:
            address = value.value & _ADDRESS_MASK
            # ラベルの値と欄に書く値が同じときだけ置き換える。`.w` の負の値（32 ビットに
            # 回すと上の端のアドレス）をラベルにすると、アセンブラは欄の範囲を外れた値として
            # 読み、組み直せない。
            if address == value.value and address in labels:
                return labels[address]
        return notation.number(value.value)
    if isinstance(value, Displacement):
        if value.target is not None:
            return _address_text(value.target, notation, labels)
        return notation.number(value.value)
    if isinstance(value, RegisterList):
        return register_list(value.registers)
    if isinstance(value, Mode):
        texts = {
            k: _value_text(v, notation, labels, real_sizes)
            for k, v in value.values.items()
        }
        if value.size in real_sizes:
            texts = {
                k: f"bits({texts[k]})" if _is_immediate(v) else texts[k]
                for k, v in value.values.items()
            }
        if value.register is not None:
            texts["reg"] = str(value.register)
        return value.syntax.format_map(texts)
    raise TypeError(f"cannot format value: {value!r}")


def _is_immediate(value):
    """即値の欄の数か（欄の種類が `immediate`）。

    Args:
        value: 欄の値。

    Returns:
        bool: 即値の欄の数なら True。
    """
    return isinstance(value, Number) and value.kind == _IMMEDIATE


def text(instruction, notation=MOTOROLA, labels=None, real_sizes=frozenset()):
    """命令を 1 行の文字にする（名前、サイズ、オペランド）。

    Args:
        instruction (Instruction): 命令。
        notation (Notation): 表記。
        labels (Mapping[int, str] | None): アドレスからラベルを引く。分岐先と、アドレスの欄の値が
            ちょうどラベルのアドレスなら、数の代わりにラベルを書く。
            例: `{4096: "start", 4352: "xyz_loop"}`
        real_sizes (Collection[str]): 即値を `bits(0x…)` で書くサイズ指定（浮動小数点の数のデータの
            形。逆アセンブル出力は、この形で読む）。核の組み立ては、包まない字で比べる。

    Returns:
        str: 1 行の文字。
    """
    head = instruction.mnemonic
    if instruction.size:
        head += notation.size_separator + instruction.size
    texts = {
        k: _value_text(v, notation, labels, real_sizes)
        for k, v in instruction.values.items()
    }
    operands = ",".join(o.template.format_map(texts) for o in instruction.operands)
    return f"{head} {operands}" if operands else head
