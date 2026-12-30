#!/usr/bin/env python3

"""浮動小数点の欄（通常のソースの仕様 9 章）。

`dc.s`・`dc.d`・`dc.x` の値と、FPU の命令の浮動小数点の即値（`#1.5`）を、同じ読み方で読む。欄に書けるのは、次の 3 つの形だけ（浮動小数点の計算はしない）:

    形                          例                      値
    符号と 10 進の数・inf・nan   1.5、-1e3、-inf、nan    字を正確な分数で読み、いちばん近い値に丸める
    bits(式)                    bits(0x3FC00000)        ビットパターン（中は整数の式。前方の参照も書ける）
    前で定義した定数の名前       ONE                     整数の値を、10 進の数と同じく丸める

符号（`+`・`-`）は 1 つまでで、数と `inf`・`nan` にだけ付けられる。括弧で包んだ形、式の形、16 進・
2 進・8 進の数、文字定数はエラー（ビットパターンのつもりの値が、黙って値になるのを防ぐ）。

丸めは、真ん中なら偶数の側。丸めて表せないほど大きい値と、0 でない値が丸めで 0 になるのはエラー
（非正規化数は読む）。形式（指数と仮数のビットの数など）は、コアのファイルの `assembler` の
`float_formats` から引く。形式の無い字（パック形式の `.p`）の欄は、`bits(…)` だけを書ける。

    letter = "s"
    end = field_end(tokens, pos)                        # 欄の終わり（形だけを確かめる）
    field = read_field(tokens[pos:end], letter, ...)    # 値（ビットパターン）
"""

from dataclasses import dataclass
from fractions import Fraction

from p68k._errors import LineError
from p68k._evaluator import (
    FLOAT_WORDS,
    HERE,
    INF,
    Value,
    evaluate,
    evaluate_prefix,
    is_wrap,
)
from p68k._tokenizer import AT, DOT, FLOAT, NAME, NUMBER, OP, STRING

_SIGNS = ("+", "-")
# 10 進でない数の頭（3.6。`$`・`%` と、Python の `0x`・`0b`・`0o`）
_PREFIX_MARKS = ("$", "%")
_PREFIXES = ("0x", "0b", "0o")
# 10 進の数の指数の絶対値の上限（仕様 6.6。正確な分数を作る前に止める）
_EXPONENT_LIMIT = 10000
_BASE = 10
# エラーメッセージで、整数のまま見せる値の大きさの上限（ビット）
_SHOWN_BITS = 64
# log10(2) の近い値（エラーメッセージの、10 進の桁の見当）
_LOG10_2_TOP = 30103
_LOG10_2_BOTTOM = 100000
# 形だけを確かめるときの名前の値
_ZERO = Value(0)

# 欄の形のエラーメッセージ（仕様 9 章）
_FORMS = "write a number, inf, nan, bits(…) or a constant name"
_NO_CALCULATION = (
    "floating-point values are not calculated; " + _FORMS + " (one value per field)"
)


@dataclass(frozen=True)
class Field:
    """浮動小数点の欄の値。

    Attributes:
        pattern (int | None): 置くビットパターン。`bits(…)` の中が印の付いた値なら None。
        tokens (tuple[Token, ...]): pattern が None のとき、`bits(…)` の中の式のトークン（最後のパスに
            計算する）。
    """

    pattern: int | None
    tokens: tuple = ()


# --------------------------------------------------------------------------
# 欄の形
# --------------------------------------------------------------------------


def field_end(tokens, pos):
    """浮動小数点の欄の終わりを探す。形だけを確かめ、値は計算しない。

    欄の後ろは、`,` か行の終わりでなければならない（`dc.s 1.5*2`、`bits(…)+0` はエラー）。

    Args:
        tokens (Sequence[Token]): 行のトークン。
        pos (int): 欄の始まり。

    Returns:
        int: 欄の終わりの位置。

    Raises:
        LineError: 欄の形のエラー。
    """
    end = _value_end(tokens, pos)
    if end < len(tokens) and tokens[end].text != ",":
        raise LineError(_NO_CALCULATION)
    return end


def _value_end(tokens, pos):
    """欄の値の終わり（後ろのトークンは見ない）。

    Args:
        tokens (Sequence[Token]): 行のトークン。
        pos (int): 値の始まり。

    Returns:
        int: 値の終わりの位置。

    Raises:
        LineError: 書けない形。
    """
    token = _at(tokens, pos)
    if token is None or token.text == ",":
        raise LineError("a value is missing")
    if token.kind == OP and token.text in _SIGNS:
        after = _at(tokens, pos + 1)
        if after is None or after.text == ",":
            raise LineError(f"a value is missing after {token.text!r}")
        if after.kind == OP and after.text in _SIGNS:
            raise LineError(
                f"only one sign can be put on a floating-point value ({token.text}{after.text})"
            )
        if not (_is_decimal(after) or _is_word(after)):
            _check_plain(after, _at(tokens, pos + 2))
            raise LineError(
                f"a sign can be put only on a number, inf or nan, not on {after.text!r};"
                " set the sign bit inside bits(…), or define the name with the sign"
            )
        return pos + 2
    if is_wrap(token, _at(tokens, pos + 1)):
        return _wrap_end(tokens, pos)
    _check_plain(token, _at(tokens, pos + 1))
    return pos + 1


def _check_plain(token, following):
    """符号の後ろか欄の頭の、1 つのトークンの値が書ける形か。

    Args:
        token (Token): トークン。
        following (Token | None): 次のトークン。

    Raises:
        LineError: 書けない形。
    """
    if is_wrap(token, following):
        return
    if token.kind == OP and token.text == "(":
        raise LineError(
            "a floating-point value cannot be put in parentheses; " + _FORMS
        )
    if token.kind == STRING:
        raise LineError(
            f"a quoted {token.text} cannot be written in a floating-point field;"
            f" write a number without quotes, or bits({token.text}) for its bit pattern"
        )
    if token.kind == OP and token.text == "#":
        raise LineError("'#' marks immediate operands; write dc values without it")
    if token.kind == NUMBER and not _is_decimal(token):
        raise LineError(
            f"{token.text!r} cannot be written in a floating-point field (only decimal"
            f" numbers); write bits({token.text}) for its bit pattern"
        )
    if token.kind in (NUMBER, FLOAT, NAME, DOT, AT):
        return
    if token.kind == OP and token.text == HERE:
        return
    raise LineError(f"expected a value, found {token.text!r}; " + _FORMS)


def _wrap_end(tokens, pos):
    """`bits(式)` の終わり。中は整数の式で、浮動小数点の数、`inf`・`nan`、`bits(…)` を書けない。

    Args:
        tokens (Sequence[Token]): 行のトークン。
        pos (int): `bits` の位置。

    Returns:
        int: 閉じ括弧の後ろの位置。

    Raises:
        LineError: 中のエラー、閉じない括弧。
    """
    start = pos + 2
    depth = 0
    for i in range(start, len(tokens)):
        token = tokens[i]
        if token.kind == FLOAT:
            raise LineError(
                f"bits(…) takes integer expressions, not the floating-point number"
                f" {token.text!r}"
            )
        if token.kind == NAME and token.text.lower() in FLOAT_WORDS:
            raise LineError(
                f"bits(…) takes integer expressions; write {token.text} without bits(…)"
            )
        if is_wrap(token, _at(tokens, i + 1)):
            raise LineError("bits(…) cannot be put inside bits(…)")
        if token.kind == OP and token.text == "(":
            depth += 1
        elif token.kind == OP and token.text == ")":
            if depth == 0:
                break
            depth -= 1
    _, end = evaluate_prefix(tokens, start, lambda name: _ZERO, read_through=True)
    closing = _at(tokens, end)
    if closing is None or closing.kind != OP or closing.text != ")":
        raise LineError(f"unclosed parenthesis in {tokens[pos].text}(…)")
    return end + 1


# --------------------------------------------------------------------------
# 欄の値
# --------------------------------------------------------------------------


def wrapped(tokens):
    """欄が `bits(式)` なら、中の式のトークン。

    Args:
        tokens (Sequence[Token]): 欄のトークン（`field_end` で確かめた範囲）。

    Returns:
        tuple[Token, ...] | None: 中の式のトークン。`bits(…)` でなければ None。
    """
    if len(tokens) >= 2 and is_wrap(tokens[0], tokens[1]):
        return tuple(tokens[2:-1])
    return None


def read_field(tokens, letter, bits, formats, field_names, constant_names):
    """浮動小数点の欄の値を読む。

    Args:
        tokens (Sequence[Token]): 欄のトークン（`field_end` で確かめた範囲）。
        letter (str): サイズ指定。
        bits (int): サイズのビットの数。
        formats (dict[str, dict]): 字から浮動小数点の形式（コアのファイルの `float_formats`）。
        field_names (Callable[[str], Value]): `bits(…)` の中の名前を引く（前方の参照も引ける）。
        constant_names (Callable[[str], Value]): 欄に直に書いた名前を引く（前で定義した定数だけ）。

    Returns:
        Field: 値。

    Raises:
        LineError: 値のエラー（範囲、丸め、書けない名前、形式の無い字の値）。
    """
    inner = wrapped(tokens)
    if inner is not None:
        value = evaluate(inner, field_names, read_through=True)
        if value.unsettled:
            return Field(None, inner)
        return Field(pattern_of(value.number, bits))
    if letter not in formats:
        raise LineError(
            f"'.{letter}' fields take only bits(…) (the value is not converted);"
            f" write the bit pattern, such as bits(0x0)"
        )
    form = formats[letter]
    negative = len(tokens) == 2 and tokens[0].text == "-"
    token = tokens[-1]
    if token.kind == NAME and token.text.lower() in FLOAT_WORDS:
        if token.text.lower() == INF:
            return Field(_special(form, negative, nan=False))
        return Field(_special(form, negative, nan=True))
    if _is_decimal(token):
        return Field(encode(form, negative, exact_value(token.text), letter))
    number = constant_names(token.text).number
    return Field(encode(form, number < 0, Fraction(abs(number)), letter))


def pattern_of(value, bits):
    """`bits(…)` の値を確かめる: 0 以上で、サイズのビットの数に収まる（黙って切らない）。

    Args:
        value (int): 値。
        bits (int): サイズのビットの数。

    Returns:
        int: 値。

    Raises:
        LineError: 負か、収まらない。
    """
    if not 0 <= value < 1 << bits:
        raise LineError(
            f"the bit pattern {_hex(value)} does not fit in {bits} bits"
            f" (0x0 to {_hex((1 << bits) - 1)}); bits(…) takes no sign"
        )
    return value


def exact_value(text):
    """10 進の数の字を、正確な分数で読む（Python のリテラルの書き方。仕様 3.6、9 章）。

    Args:
        text (str): 数の字（`1.5`、`1_000.5`、`1e-3`、`5.`、`00`）。字句解析の段で形を確かめてある。

    Returns:
        Fraction: 値（0 以上）。

    Raises:
        LineError: 指数の絶対値が 10000 を超える（仮数が 0 でも。仕様 6.6）。
    """
    digits = text.replace("_", "").lower()
    mantissa, _, exponent = digits.partition("e")
    whole, _, fraction = mantissa.partition(".")
    power = int(exponent) if exponent else 0
    if abs(power) > _EXPONENT_LIMIT:
        raise LineError(
            f"the exponent {power} of {text!r} is outside"
            f" -{_EXPONENT_LIMIT} to {_EXPONENT_LIMIT}"
        )
    scaled = int(whole + fraction or "0")
    return Fraction(scaled) * Fraction(_BASE) ** (power - len(fraction))


# --------------------------------------------------------------------------
# 形式に丸める
# --------------------------------------------------------------------------


def encode(form, negative, magnitude, letter):
    """値を形式のビットパターンにする（いちばん近い値。真ん中なら偶数の側。仕様 9 章）。

    `form` の項目（コアのファイルの `float_formats`）:

    * 正規化数は 2^(e-bias) × 1.f（整数のビットを持つ形式は j.f）。いちばん小さい指数は
      `denormal_exponent`（単精度と倍精度は e = 1、整数のビットを持つ形式は e = 0）
    * 非正規化数は e = 0 で、2^denormal_exponent × 0.f
    * 指数のいちばん大きい値（すべて 1）は、無限大と NaN

    Args:
        form (dict): 形式。
        negative (bool): 符号のビットを立てるなら True（0 の符号も保つ）。
        magnitude (Fraction): 値の絶対値。
        letter (str): サイズ指定（エラーメッセージ）。

    Returns:
        int: ビットパターン。

    Raises:
        LineError: 丸めて表せないほど大きい（無限大になる）か、0 でない値が丸めで 0 になる。
    """
    if magnitude == 0:
        return _pack(form, negative, 0, 0)
    precision = form["fraction_bits"] + 1
    lowest = form["denormal_exponent"]
    highest = (1 << form["exponent_bits"]) - 2 - form["bias"]
    exponent = max(_floor_log2(magnitude), lowest)
    significand = round(magnitude / Fraction(2) ** (exponent - precision + 1))
    if significand == 1 << precision:
        significand >>= 1
        exponent += 1
    if significand == 0:
        raise LineError(
            f"{_shown(negative, magnitude)} rounds to 0 in '.{letter}';"
            " write 0 or bits(…)"
        )
    if exponent > highest:
        raise LineError(
            f"{_shown(negative, magnitude)} is too large for '.{letter}';"
            " write inf or bits(…) for infinity"
        )
    normal = significand >> (precision - 1)
    biased = exponent + form["bias"] if normal else 0
    if not form["integer_bit"]:
        significand &= (1 << form["fraction_bits"]) - 1
    return _pack(form, negative, biased, significand)


def _special(form, negative, nan):
    """無限大か NaN のビットパターン（指数はすべて 1）。

    無限大の仮数は 0（拡張精度の整数のビットも 0）。NaN の仮数は、FPU が作る NaN と同じくすべて 1
    （拡張精度は整数のビットも 1）。

    Args:
        form (dict): 形式。
        negative (bool): 符号のビットを立てるなら True。
        nan (bool): NaN なら True、無限大なら False。

    Returns:
        int: ビットパターン。
    """
    width = form["fraction_bits"] + int(form["integer_bit"])
    mantissa = (1 << width) - 1 if nan else 0
    return _pack(form, negative, (1 << form["exponent_bits"]) - 1, mantissa)


def _pack(form, negative, biased, mantissa):
    """符号、指数、0 の所、仮数（整数のビットを持つ形式はそれも）を並べる。

    Args:
        form (dict): 形式。
        negative (bool): 符号のビット。
        biased (int): 偏りを足した指数。
        mantissa (int): 仮数。

    Returns:
        int: ビットパターン。
    """
    width = form["fraction_bits"] + int(form["integer_bit"])
    pattern = int(negative) << form["exponent_bits"] | biased
    pattern <<= form["reserved_bits"]
    return pattern << width | mantissa


def _floor_log2(magnitude):
    """2 を底とする対数の整数部（2^k <= 値 < 2^(k+1) の k）。

    Args:
        magnitude (Fraction): 正の値。

    Returns:
        int: k。
    """
    top, bottom = magnitude.numerator, magnitude.denominator
    k = top.bit_length() - bottom.bit_length()
    if (top << max(-k, 0)) < (bottom << max(k, 0)):
        k -= 1
    return k


# --------------------------------------------------------------------------
# 小さな道具
# --------------------------------------------------------------------------


def _is_decimal(token):
    """10 進の数のトークンか（浮動小数点の数か、頭の字の無い整数）。

    Args:
        token (Token): トークン。

    Returns:
        bool: 10 進の数なら True。
    """
    if token.kind == FLOAT:
        return True
    return (
        token.kind == NUMBER
        and token.text[0] not in _PREFIX_MARKS
        and token.text[:2].lower() not in _PREFIXES
    )


def _is_word(token):
    """`inf`・`nan` か（大小を分けない）。

    Args:
        token (Token): トークン。

    Returns:
        bool: `inf`・`nan` なら True。
    """
    return token.kind == NAME and token.text.lower() in FLOAT_WORDS


def _at(tokens, pos):
    """位置のトークン。

    Args:
        tokens (Sequence[Token]): トークン。
        pos (int): 位置。

    Returns:
        Token | None: トークン。外なら None。
    """
    return tokens[pos] if pos < len(tokens) else None


def _shown(negative, magnitude):
    """エラーメッセージに入れる値（10 進の近い値）。

    Args:
        negative (bool): 負なら True。
        magnitude (Fraction): 絶対値。

    Returns:
        str: 字。
    """
    sign = "-" if negative else ""
    if magnitude.denominator == 1 and magnitude.numerator.bit_length() <= _SHOWN_BITS:
        return f"{sign}{magnitude.numerator}"
    return f"{sign}{_scientific(magnitude)}"


def _scientific(magnitude):
    """値を、有効数字 6 桁の指数の形で書く（float に入らない値も）。

    Args:
        magnitude (Fraction): 正の値。

    Returns:
        str: 字（`1.23457e+40` の形）。
    """
    # 10 進の桁の見当（log10(2) の近い値）から始めて、[1, 10) に入るまで直す。大きな整数を
    # 10 進の字にしない（Python は 4300 桁を超える整数を字にしない）
    bits = magnitude.numerator.bit_length() - magnitude.denominator.bit_length()
    power = bits * _LOG10_2_TOP // _LOG10_2_BOTTOM
    scaled = magnitude / Fraction(_BASE) ** power
    while scaled >= _BASE:
        scaled /= _BASE
        power += 1
    while scaled < 1:
        scaled *= _BASE
        power -= 1
    return f"{float(scaled):.6g}e{power:+d}"


def _hex(value):
    """数を 16 進で書く（負の数は頭に `-`）。

    Args:
        value (int): 数。

    Returns:
        str: 字。
    """
    return f"-{-value:#x}" if value < 0 else f"{value:#x}"
