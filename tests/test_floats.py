#!/usr/bin/env python3

"""浮動小数点の欄（通常のソースの仕様 9 章）の検査。

`dc.s`・`dc.d`・`dc.x` の値と、FPU の命令の浮動小数点の即値。期待するバイト列は、p68k を通さずに
作る: 単精度と倍精度は Python の struct（倍精度を経ても丸めが変わらない値だけ）、拡張精度と
無限大・NaN は仕様 9 章の表と、形式（符号 1、指数 15、0 の 16、整数のビット 1、仮数 63）から手で
並べた値。
"""

import struct

import pytest

import p68k


def _assemble(source, cpu="68030"):
    """`|` を行の区切りにして組み立てる。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        tuple[int, bytes]: 始まりのアドレスとバイト列。
    """
    return p68k.assemble(source.replace("|", "\n") + "\n", cpu=cpu)


def _hex(source, cpu="68030"):
    """組み立てたバイト列を 16 進で返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        str: バイト列の 16 進。
    """
    return _assemble(source, cpu)[1].hex()


def _error(source, cpu="68030"):
    """組み立てて、エラーを返す。

    Args:
        source (str): ソース（`|` で行を区切る）。
        cpu (str | None): コア。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(p68k.SourceError) as caught:
        _assemble(source, cpu)
    return caught.value


def _single(number):
    """Python の struct で、単精度のバイト列の 16 進。

    Args:
        number (float): 値。

    Returns:
        str: 16 進。
    """
    return struct.pack(">f", number).hex()


def _double(number):
    """Python の struct で、倍精度のバイト列の 16 進。

    Args:
        number (float): 値。

    Returns:
        str: 16 進。
    """
    return struct.pack(">d", number).hex()


# 仕様 9 章の 10 進の数の書き方の例（どれも Python のリテラルとして読める）
LITERALS = [
    "1",
    "1.5",
    ".5",
    "5.",
    "1e3",
    "1E3",
    "1.5e-3",
    ".5e3",
    "5.e3",
    "00.5",
    "01.5",
    "0_0.5",
    "1_000.5",
    "1_0",
    "00",
    "1e+3",
    "1e007",
    "1e1_0",
    "1_0e1_0",
    "1e+1_0",
    "0.1",
    "123456789",
]


@pytest.mark.parametrize("text", LITERALS)
def test_decimal_literals(text):
    """10 進の数は、Python のリテラルと同じ値を、いちばん近い単精度と倍精度にする。"""
    value = float(text.replace("_", ""))
    assert _hex(f" dc.s {text}") == _single(value)
    assert _hex(f" dc.d {text}") == _double(value)
    assert _hex(f" dc.s -{text}") == _single(-value)
    assert _hex(f" dc.d +{text}") == _double(value)


@pytest.mark.parametrize(
    "source, data",
    [
        # 符号は 1 つの数・inf・nan にだけ。空白はトークンの区切り
        (" dc.s - 1.5", _single(-1.5)),
        (" dc.s - inf", "ff800000"),
        (" dc.s +nan", "7fffffff"),
        # 0 の符号を保つ
        (" dc.s -0", "80000000"),
        (" dc.s -0.0", "80000000"),
        (" dc.s -0e10", "80000000"),
        (" dc.s 0", "00000000"),
        (" dc.s +0.0", "00000000"),
        (" dc.d -0", "8000000000000000"),
        (" dc.x -0", "800000000000000000000000"),
        # 並び
        (" dc.s 1.5,-2.5,inf", _single(1.5) + _single(-2.5) + "7f800000"),
        # 拡張精度: 符号 1、指数 15、0 の 16、整数のビット 1、仮数 63
        (" dc.x 1", "3fff00008000000000000000"),
        (" dc.x 1.5", "3fff0000c000000000000000"),
        (" dc.x -2", "c00000008000000000000000"),
        # 0.1 は 2^-4 × 1.6。仮数 0xCCCC…CCCD（64 ビット。最後の桁を切り上げる）
        (" dc.x 0.1", "3ffb0000cccccccccccccccd"),
    ],
)
def test_values(source, data):
    """符号、0 の符号、並び、拡張精度の値。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "word, single, double, extended",
    [
        ("inf", "7f800000", "7ff0000000000000", "7fff00000000000000000000"),
        ("nan", "7fffffff", "7fffffffffffffff", "7fff0000ffffffffffffffff"),
        ("-inf", "ff800000", "fff0000000000000", "ffff00000000000000000000"),
        ("-nan", "ffffffff", "ffffffffffffffff", "ffff0000ffffffffffffffff"),
        ("INF", "7f800000", "7ff0000000000000", "7fff00000000000000000000"),
        ("NaN", "7fffffff", "7fffffffffffffff", "7fff0000ffffffffffffffff"),
    ],
)
def test_infinity_and_nan(word, single, double, extended):
    """`inf`・`nan` は仕様 9 章の表のビットパターン（大小を分けない）。"""
    assert _hex(f" dc.s {word}") == single
    assert _hex(f" dc.d {word}") == double
    assert _hex(f" dc.x {word}") == extended


def test_rounding_from_the_exact_value():
    """丸めは正確な分数から 1 回だけ（倍精度を経ない）。真ん中なら偶数の側。"""
    # 1 + 2^-24 + 2^-54: 倍精度に丸めると 1 + 2^-24（単精度の真ん中）になり、偶数の側の 1.0 に
    # なってしまう。正確な値は真ん中より上なので、1 + 2^-23
    text = "1.000000059604644830901776231257827021181583404541015625"
    assert _hex(f" dc.s {text}") == "3f800001"
    # 真ん中は偶数の側: 2^24 + 1 は 2^24、2^24 + 3 は 2^24 + 4
    assert _hex(" dc.s 16777217") == _single(16777216.0)
    assert _hex(" dc.s 16777219") == _single(16777220.0)
    # 倍精度の真ん中
    assert _hex(" dc.d 9007199254740993") == _double(9007199254740992.0)


@pytest.mark.parametrize(
    "source, data",
    [
        # 単精度の最大の有限値と、丸めて最大になる値
        (" dc.s 3.4028234663852886e38", "7f7fffff"),
        (" dc.s 3.4028235677973366e38", "7f7fffff"),
        # 非正規化数は読む。最小の非正規化数の半分を少し超えれば、最小の非正規化数
        (" dc.s 1.4e-45", "00000001"),
        (" dc.s 7.1e-46", "00000001"),
        (" dc.d 5e-324", "0000000000000001"),
        (" dc.d 1.7976931348623157e308", _double(1.7976931348623157e308)),
        # 拡張精度の最大の有限値（指数 0x7FFE、仮数すべて 1）
        (" dc.x 1.18973149535723176502e4932", "7ffe0000ffffffffffffffff"),
        # 拡張精度の最小の非正規化数は 2^-16446（指数 0 のとき 2^-16383 × 0.f。仕様 9 章の形式）
        (" dc.x 1e-4951", "000000000000000000000001"),
    ],
)
def test_boundaries(source, data):
    """表せる範囲の端。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "source, message",
    [
        (" dc.s 3.4028235677973367e38", "too large for '.s'"),
        (" dc.s 1e39", "too large for '.s'"),
        (" dc.s -1e39", "too large for '.s'"),
        (" dc.d 1.7976931348623159e308", "too large for '.d'"),
        (" dc.x 1.18973149535723176508e4932", "too large for '.x'"),
        (" dc.s 7.0e-46", "rounds to 0 in '.s'"),
        (" dc.s 1e-50", "rounds to 0 in '.s'"),
        (" dc.d 2.4703282292062327e-324", "rounds to 0 in '.d'"),
        # 指数の値の絶対値は 10000 まで（字の桁ではなく値で見る。仮数が 0 でも）
        (" dc.s 0e99999", "the exponent 99999"),
        (" dc.s 1e10001", "the exponent 10001"),
        (" dc.s 1e00010000", "too large for '.s'"),
        (" dc.s 1e-00010000", "rounds to 0 in '.s'"),
    ],
)
def test_range_errors(source, message):
    """丸めて無限大になる値と、0 でない値が丸めで 0 になるのはエラー。指数の上限。"""
    assert message in str(_error(source))


def test_number_length():
    """数のトークンは 100 字まで。符号は字に含めない（仕様 6.6、9 章）。"""
    text = "1." + "0" * 98
    assert len(text) == 100
    assert _hex(f" dc.s {text}") == "3f800000"
    assert _hex(f" dc.s -{text}") == "bf800000"
    assert "longer than 100" in str(_error(f" dc.s {text}0"))


@pytest.mark.parametrize(
    "source, data",
    [
        (" dc.s bits(0x3FC00000)", "3fc00000"),
        (" dc.s bits('ABCD')", "41424344"),
        (" dc.s bits('1.5')", "00312e35"),
        (" dc.s bits (0x3FC00000)", "3fc00000"),
        (" dc.s BITS(0x3FC00000)", "3fc00000"),
        (" dc.s bits(0xFFFFFFFF)", "ffffffff"),
        (" dc.d bits(0x7FF0000000000001)", "7ff0000000000001"),
        (" dc.x bits(0x7FFF0000BFFFFFFFFFFFFFFF)", "7fff0000bfffffffffffffff"),
        (" dc.s bits(X)|X equ 1<<30", "40000000"),
        # 中のラベルと前方の参照は、最後のパスで計算する（仕様 6.5）
        ("lab: dc.s bits(lab+4)", "00000004"),
        (" dc.s bits(fin)|fin:", "00000004"),
        # `bits` は予約語ではない（名前の値。ラベルの `bits` は書けない名前のエラー）
        ("bits equ 3| dc.s bits", "40400000"),
        ("bits equ 4| move.l (bits,a0),d0", "20280004"),
    ],
)
def test_bit_patterns(source, data):
    """`bits(式)` はビットパターン。中は整数の式。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "source, message, line",
    [
        (" dc.s bits(-1)", "does not fit in 32 bits", 1),
        (" dc.s bits(~0)", "does not fit in 32 bits", 1),
        (" dc.s bits(1<<32)", "does not fit in 32 bits", 1),
        (" dc.d bits(1<<64)", "does not fit in 64 bits", 1),
        (" dc.x bits(1<<96)", "does not fit in 96 bits", 1),
        # 中のラベルの範囲は、最後のパスで確かめる
        (" dc.s bits(lab)|lab equ 1<<40", "does not fit in 32 bits", 1),
        (" dc.s bits(1.5)", "not the floating-point number '1.5'", 1),
        (" dc.s bits(inf)", "write inf without bits", 1),
        (" dc.s bits(bits(1))", "cannot be put inside bits", 1),
        (" dc.s bits(1", "unclosed parenthesis", 1),
        (" dc.s bits(undef)", "undefined name 'undef'", 1),
        (" dc.s bits(saved)|saved reg d0", "used before its definition", 1),
        ("saved reg d0| dc.s bits(saved)", "register list name", 2),
        (" dc.s -bits(1)", "a sign can be put only on a number, inf or nan", 1),
        (" dc.s +bits(1)", "a sign can be put only on a number, inf or nan", 1),
        (" dc.s (bits(1))", "cannot be put in parentheses", 1),
        (" dc.s bits(1)+0", "floating-point values are not calculated", 1),
        (" dc.s #bits(1)", "'#' marks immediate operands", 1),
        (" fmove.s bits(1),fp0", "can be used only in floating-point fields", 1),
        (" dc.l bits(1)", "can be used only in floating-point fields", 1),
        (" dc.w 1+bits(2)", "can be used only in floating-point fields", 1),
        ("X equ bits(1)", "can be used only in floating-point fields", 1),
        (" move.l bits(a0),d0", "can be used only in floating-point fields", 1),
        (" org bits(1)", "can be used only in floating-point fields", 1),
        (" assert bits(1)", "can be used only in floating-point fields", 1),
        ("bits:| dc.s bits", "'bits' is not a constant defined before this line", 2),
    ],
)
def test_bit_pattern_errors(source, message, line):
    """`bits(…)` の範囲と、書けない所。"""
    error = _error(source)
    assert message in str(error)
    assert error.line == line


@pytest.mark.parametrize(
    "source, data",
    [
        # 名前を通した整数は、値として読む（10 進の数と同じ丸め）
        ("X equ 1| dc.s X", _single(1.0)),
        ("X equ -2| dc.s X", _single(-2.0)),
        ("X equ 0| dc.s X", "00000000"),
        ("X equ 1<<100| dc.s X", _single(2.0**100)),
        # 2^128 - 1 は、丸めると 2^128（単精度の最大を超えるが、拡張精度には入る）
        ("X equ ((1<<127)-1)*2+1| dc.x X", "407f00008000000000000000"),
        # ビットパターンのつもりの名前も、値として読む（0x7F800000 は 255 × 2^23）
        ("INF_S equ 0x7F800000| dc.s INF_S", _single(float(0x7F800000))),
        ("INF_S equ 0x7F800000| dc.s bits(INF_S)", "7f800000"),
        ("x equ 'ABCD'| dc.s x", _single(float(0x41424344))),
        ("X equ 1| fmove.s #X,fp0", "f23c4400" + _single(1.0)),
    ],
)
def test_constant_names(source, data):
    """前で定義した定数の名前は、整数の値を浮動小数点の数にする。"""
    assert _hex(source) == data


@pytest.mark.parametrize(
    "source, message, line",
    [
        ("X equ ((1<<127)-1)*2+1| dc.s X", "too large for '.s'", 2),
        ("lab:| dc.s lab", "'lab' is not a constant defined before this line", 2),
        (" dc.s X|X equ 1", "'X' is not a constant defined before this line", 1),
        ("lab:|X equ lab| dc.s X", "'X' is not a constant defined before this line", 3),
        (
            "X equ Y| dc.s X|Y equ 1",
            "'X' is not a constant defined before this line",
            2,
        ),
        (" dc.s *", "the current address '*'", 1),
        (" dc.s undef", "'undef' is not a constant defined before this line", 1),
        ("saved reg d0| dc.s saved", "not a constant defined before this line", 2),
        ("X equ 1| dc.s -X", "a sign can be put only on a number, inf or nan", 2),
        ("X equ 1| dc.s +X", "a sign can be put only on a number, inf or nan", 2),
        ("X equ 1| dc.s 1.5,-X", "a sign can be put only on a number, inf or nan", 2),
        ("X equ 1| fmove.p #X,fp0", "'.p' fields take only bits", 2),
    ],
)
def test_constant_name_errors(source, message, line):
    """書ける名前は、前で定義した定数の `equ` だけ（定義したときの分類で見る）。"""
    error = _error(source)
    assert message in str(error)
    assert error.line == line


@pytest.mark.parametrize(
    "source, message",
    [
        (
            " dc.s 0x3FC00000",
            "'0x3FC00000' cannot be written in a floating-point field",
        ),
        (" dc.s $3FC00000", "'$3FC00000' cannot be written in a floating-point field"),
        (" dc.s %101", "'%101' cannot be written in a floating-point field"),
        (" dc.s 0b101", "'0b101' cannot be written in a floating-point field"),
        (" dc.s 0o17", "'0o17' cannot be written in a floating-point field"),
        (" dc.s -0x10", "'0x10' cannot be written in a floating-point field"),
        (" dc.s +0x10", "'0x10' cannot be written in a floating-point field"),
        (" dc.s 'ABCD'", "a quoted 'ABCD' cannot be written"),
        (' dc.s "1.5"', 'a quoted "1.5" cannot be written'),
        (" dc.s ('ABCD')", "cannot be put in parentheses"),
        (" dc.s (0x3FC00000)", "cannot be put in parentheses"),
        (" dc.s (1.5)", "cannot be put in parentheses"),
        (" dc.s -(1.5)", "cannot be put in parentheses"),
        (" dc.s 'ABCD'+0", "a quoted 'ABCD' cannot be written"),
        (" dc.s 0x3FC00000+0", "'0x3FC00000' cannot be written"),
        (" dc.s 1.5*2", "floating-point values are not calculated"),
        (" dc.s 1+1", "floating-point values are not calculated"),
        (" dc.s --1.5", "only one sign"),
        (" dc.s -", "a value is missing after '-'"),
        (" dc.s 1.5,", "a value is missing"),
        (" dc.s ,1.5", "a value is missing"),
        (" dc.s 1e", "malformed number"),
        (" dc.s 1e+", "malformed number"),
        (" dc.s 1.5abc", "malformed number"),
        (" dc.s 1.5_", "malformed number"),
        (" dc.s 1e_10", "malformed number"),
        (" dc.s 0x1.8p1", "malformed number"),
        (" dc.s infinity", "'infinity' is not a constant defined before this line"),
        (" dc.p 1", "'dc.p' is not available; dc takes .b, .w, .l, .s, .d or .x"),
        (" dcb.s 2,1.5", "'dcb.s' is not available; dcb takes .b, .w or .l"),
    ],
)
def test_form_errors(source, message):
    """欄に書けない形（16 進などの数、文字定数、括弧、式、符号の重なり）。"""
    assert message in str(_error(source))


@pytest.mark.parametrize(
    "source, data",
    [
        (" fmove.s #1.5,fp0", "f23c4400" + _single(1.5)),
        (" fmove.s #1,fp0", "f23c4400" + _single(1.0)),
        (" fmove.s #-1,fp0", "f23c4400" + _single(-1.0)),
        (" fadd.s #1,fp0", "f23c4422" + _single(1.0)),
        (" ftst.s #1.0", "f23c443a" + _single(1.0)),
        (" fmove.d #1,fp0", "f23c5400" + _double(1.0)),
        (" fmove.x #1.5,fp0", "f23c48003fff0000c000000000000000"),
        (" fmove.s #inf,fp0", "f23c44007f800000"),
        (" fmove.d #-nan,fp0", "f23c5400ffffffffffffffff"),
        (" fmove.s #bits(0x3FC00000),fp0", "f23c44003fc00000"),
        (" fmove.p #bits(0x1),fp0", "f23c4c00000000000000000000000001"),
        # 整数の形の字の即値は、今までどおり整数
        (" fmove.l #1,fp0", "f23c400000000001"),
        (" fmove.w #-1,fp0", "f23c5000ffff"),
    ],
)
def test_immediates(source, data):
    """FPU の即値は、浮動小数点の数の形の字なら浮動小数点の欄。"""
    assert _hex(source) == data


def test_immediates_match_bit_patterns():
    """値で書いた即値と、同じビットパターンを `bits(…)` で書いた即値は、同じバイト列。"""
    for value, pattern in (("1.5", "0x3FC00000"), ("-2", "0xC0000000")):
        assert _hex(f" fmove.s #{value},fp0") == _hex(f" fmove.s #bits({pattern}),fp0")


def test_immediate_label_in_bit_pattern():
    """即値の `bits(…)` の中のラベルは、最後のパスで計算する。"""
    assert _hex(" fmove.s #bits(lab),fp0|lab:") == "f23c440000000008"
    error = _error(" fmove.s #bits(lab),fp0|lab equ 1<<40")
    assert "does not fit in 32 bits" in str(error)


@pytest.mark.parametrize(
    "source, message",
    [
        (" fmove.s #1+0,fp0", "floating-point values are not calculated"),
        (" fmove.s #'ABCD',fp0", "a quoted 'ABCD' cannot be written"),
        (" fmove.s #('ABCD'),fp0", "cannot be put in parentheses"),
        (" fmove.s #0x3FC00000,fp0", "'0x3FC00000' cannot be written"),
        ("lab:| fmove.s #lab,fp0", "'lab' is not a constant defined before this line"),
        (" fmove.s #*,fp0", "the current address '*'"),
        (" fmove.p #1,fp0", "'.p' fields take only bits"),
        (" fmove.p #inf,fp0", "'.p' fields take only bits"),
        (" fmove.s #,fp0", "a value is missing"),
        # 字を省いた形は、浮動小数点の数のエラーではなく、字の要るエラー（仕様 8.2 の 3 段目）
        (" fadd #1.5,fp0", "needs a size letter"),
        (" fmove #lab+1,fp0", "needs a size letter"),
    ],
)
def test_immediate_errors(source, message):
    """即値の欄のエラー。"""
    assert message in str(_error(source))


@pytest.mark.parametrize("size, length", [("s", 4), ("d", 8), ("x", 12)])
def test_odd_addresses(size, length):
    """`dc.s`・`dc.d`・`dc.x` は、奇数のアドレスに置けない（仕様 11 章）。"""
    error = _error(f" dc.b 1| dc.{size} 1.5")
    assert f"'dc.{size}' cannot be placed at the odd address 0x1" in str(error)
    assert error.line == 2
    assert len(_assemble(f" dc.b 1| even| dc.{size} 1.5")[1]) == 2 + length


@pytest.mark.parametrize(
    "source, message",
    [
        ("inf: nop", "'inf' is reserved (floating-point value)"),
        ("NaN equ 1", "'NaN' is reserved (floating-point value)"),
        ("inf reg d0", "'inf' is reserved (floating-point value)"),
        (" dc.l inf", "'inf' can be used only in floating-point fields"),
        ("x equ nan", "'nan' can be used only in floating-point fields"),
        (" if inf| endif", "'inf' can be used only in floating-point fields"),
        (" move.l #inf,d0", "'inf' can be used only in floating-point fields"),
    ],
)
def test_reserved_words(source, message):
    """`inf`・`nan` は名前にできず、整数の式に書けない。"""
    assert message in str(_error(source))


def test_reserved_words_in_recovery_files():
    """逆アセンブル出力でも、`inf`・`nan` は名前にできない（`bits` はできる）。"""
    error = _error(";!p68k 68030|inf:")
    assert "'inf' is reserved" in str(error)
    assert _hex(";!p68k 68030|bits:| bra bits") == "60fe"


def test_disassembler_writes_bit_patterns():
    """逆アセンブラは、浮動小数点の数の形の即値を `#bits(0x…)` で出し、組み直せる。"""
    source = "\n".join(
        [
            " org 0x1000",
            " fmove.s #1.5,fp0",
            " fmove.d #bits(0x3FF8000000000000),fp1",
            " fmove.x #-inf,fp2",
            " fmove.p #bits(0x1),fp3",
            " fadd.s #nan,fp0",
            " fmove.l #1,fp0",
            "",
        ]
    )
    start, data = p68k.assemble(source, cpu="68030")
    text = p68k.disassemble(data, start, cpu="68030")
    assert "fmove.s #bits(0x3FC00000),fp0" in text
    assert "fmove.d #bits(0x3FF8000000000000),fp1" in text
    assert "fmove.x #bits(0xFFFF00000000000000000000),fp2" in text
    assert "fmove.p #bits(0x1),fp3" in text
    assert "fadd.s #bits(0x7FFFFFFF),fp0" in text
    assert "fmove.l #0x1,fp0" in text
    assert p68k.assemble(text, cpu="68030") == (start, data)


@pytest.mark.parametrize(
    "line, message",
    [
        # v0.1.0 の逆アセンブラの形（ビットパターンを数で書いた形）は読まない
        (" fmove.s #0x3FC00000,fp0", "'0x3FC00000' cannot be written"),
        (" fmove.s #1.5,fp0", "only in the form '#bits(0x"),
        (" fmove.s #inf,fp0", "only in the form '#bits(0x"),
        (" fmove.s #bits(1+1),fp0", "expressions are not read in recovery files"),
        ("L_0:| fmove.s #bits(L_0),fp0", "cannot be written here in a recovery file"),
        (" dc.s 1.5", "'dc.s' is not read in recovery files"),
        (" dc.l bits(0x1234)", "expressions are not read in recovery files"),
    ],
)
def test_recovery_file_forms(line, message):
    """逆アセンブル出力の浮動小数点の即値は `#bits(数)` だけ（仕様 4 章）。"""
    assert message in str(_error(";!p68k 68030|" + line))


def test_recovery_file_bit_patterns():
    """逆アセンブル出力の `#bits(…)` の中は、数の書き方の揺れを読む。"""
    expected = "f23c44003fc00000"
    assert _hex(";!p68k 68030| fmove.s #bits(0x3FC00000),fp0") == expected
    assert _hex(";!p68k 68030| fmove.s #bits($3FC00000),fp0") == expected
    assert _hex(";!p68k 68030| fmove.s #bits(1069547520),fp0") == expected


def test_disassembler_rejects_reserved_label():
    """逆アセンブラの config のラベルにも、`inf`・`nan` は使えない。"""
    with pytest.raises(ValueError, match="reserved"):
        p68k.disassemble(bytes.fromhex("4e71"), 0, cpu="68000", labels={0: "inf"})
