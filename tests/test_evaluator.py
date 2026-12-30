"""整数の式（src/p68k/_evaluator.py）の検査。

順位、混ぜたときのエラー、値の意味、未確定の印、大きな式の上限を見る（仕様 6.1〜6.6）。
式は命令を知らないので、検査にも命令の字は使わない。
"""

import pytest

from p68k._errors import LineError, UnsettledError
from p68k._evaluator import Value, count_addresses, evaluate, evaluate_prefix
from p68k._tokenizer import tokenize

# 名前の値。lab・top・fin はラベル（未確定の印が付く）、x は定数
NAMES = {
    "x": Value(3),
    "lab": Value(4096, True),
    "top": Value(4096, True),
    "fin": Value(4112, True),
}
HERE = Value(8192, True)


def _names(name):
    """検査の名前と `*` の値を引く。

    Args:
        name (str): 名前か `*`。

    Returns:
        Value: 値。

    Raises:
        LineError: 定義の無い名前。
    """
    if name == "*":
        return HERE
    if name in NAMES:
        return NAMES[name]
    raise LineError(f"undefined name {name!r}")


def _tokens(text):
    """式のトークン（行の頭の `*` をコメントにしないよう、前に名前を置いて読み、外す）。

    Args:
        text (str): 式。

    Returns:
        list[Token]: トークン。
    """
    return tokenize("dc " + text)[1:]


def _value(text):
    """式の値。

    Args:
        text (str): 式。

    Returns:
        Value: 値。
    """
    return evaluate(_tokens(text), _names)


def _number(text):
    """印の無い式の値。

    Args:
        text (str): 式。

    Returns:
        int: 値。
    """
    value = _value(text)
    assert not value.unsettled
    return value.number


def _error(text, kind=LineError):
    """式のエラーメッセージ。

    Args:
        text (str): 式。
        kind (type): エラーの型。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(kind) as info:
        _value(text)
    assert type(info.value) is kind
    return str(info.value)


# --------------------------------------------------------------------------
# 順位（仕様 6.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("1+2*3", 7),
        ("(1+2)*3", 9),
        ("10-3-2", 5),
        ("64/4/2", 8),
        ("1 << 2 + 1", 8),
        ("1+1 << 2", 8),
        ("1 | 2 ^ 3 & 6", 1),
        ("6 & 3 ^ 1", 3),
        ("1 || 0 && 0", 1),
        ("0 && 1 || 1", 1),
        ("1 < 2 && 3 > 2", 1),
        ("2 + 3 MOD 2", 3),
        ("7 mod 4", 3),
        ("-2*3", -6),
        ("-(2+3)", -5),
        ("~0+1", 0),
        ("!0+1", 2),
        ("- -5", 5),
        ("--5", 5),
        ("4- -1", 5),
        ("+-+5", -5),
    ],
)
def test_precedence(text, number):
    """C と同じ順位で、二項演算子は左から結ぶ。"""
    assert _number(text) == number


# --------------------------------------------------------------------------
# 混ぜたときのエラー（仕様 6.3）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "child", "op"),
    [
        ("3>2>1", ">", ">"),
        ("2==2==1", "==", "=="),
        ("1<2==1", "<", "=="),
        ("1 == 2 < 3", "<", "=="),
    ],
)
def test_chained_comparisons(text, child, op):
    """比較の相手が括弧の無い比較ならエラー。"""
    assert _error(text) == (
        f"comparisons {child!r} and {op!r} are chained;"
        " C and Python read this differently (use parentheses)"
    )


@pytest.mark.parametrize(
    ("text", "child", "op"),
    [
        ("2 & 1 == 0", "==", "&"),
        ("1 & 2 | 3 == 4", "==", "|"),
        ("1 == 2 ^ 3", "==", "^"),
        ("(x & 2 == 0)", "==", "&"),
        ("(1 | 2) < 3 | 4", "<", "|"),
    ],
)
def test_comparison_mixed_with_bitwise(text, child, op):
    """比較と `&`・`^`・`|` が、括弧の無い直接の親子ならエラー。"""
    assert _error(text) == (
        f"{child!r} and {op!r} are mixed without parentheses;"
        " C and Python read this differently (use parentheses)"
    )


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("(2 & 1) == 0", 1),
        ("2 & (1 == 0)", 0),
        ("(1 & 2) | (3 == 4)", 0),
        ("(3>2)>1", 0),
        ("1<2 && 2<3", 1),
        ("1 & 2 | 3", 3),
        ("!1 == 0", 1),
        ("-(1 < 2) & 3", 3),
    ],
)
def test_parentheses_allow_mixing(text, number):
    """括弧で包んだ部分式と、単項演算子の式は、判定に入らない。"""
    assert _number(text) == number


# --------------------------------------------------------------------------
# 値の意味（仕様 6.4）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("3 == 3", 1),
        ("3 != 3", 0),
        ("2 <= 2", 1),
        ("2 >= 3", 0),
        ("5 && 7", 1),
        ("0 || 7", 1),
        ("!5", 0),
        ("!0", 1),
        ("~15", -16),
        ("0xFFFF0000 >> 16", 65535),
        ("-1 >> 200", -1),
        ("1 >> 200", 0),
        ("-8/2", -4),
        ("-8 MOD 2", 0),
        ("7/2", 3),
        ("7 MOD 2", 1),
        ("'AB'", 16706),
        ("'ABCD'", 1094861636),
        ("('A')", 65),
        ("'A'+1", 66),
        ("'\\x41\\x42'", 16706),
        ("x+1", 4),
    ],
)
def test_values(text, number):
    """比較と論理の値は 0 か 1、文字定数は右に詰める。"""
    assert _number(text) == number


def test_no_short_circuit():
    """`&&`・`||` は短絡せず、右のエラーも出す。"""
    assert _error("0 && 1/0") == "division by zero"
    assert _error("1 || 1/0") == "division by zero"


@pytest.mark.parametrize("text", ["-7/2", "7/-2", "-7 MOD 2", "7 MOD -2"])
def test_negative_division(text):
    """負の数が関わって割り切れない `/`・`MOD` はエラー。"""
    op = "MOD" if "MOD" in text else "/"
    assert _error(text) == (
        f"{op} with a negative number that does not divide evenly"
        " (C and Python round differently)"
    )


@pytest.mark.parametrize("text", ["1/0", "1 MOD 0", "1/(x-3)"])
def test_division_by_zero(text):
    """0 で割るのはエラー。"""
    assert _error(text) == "division by zero"


def test_character_constant_length():
    """文字定数は 4 字まで。"""
    assert _error("'ABCDE'") == "character constant 'ABCDE' has more than 4 characters"


def test_float_in_integer_expression():
    """整数の式に浮動小数点の数は書けない。"""
    assert _error("1.5") == "floating-point number '1.5' in integer expression"


# --------------------------------------------------------------------------
# ロケーションカウンターと名前（仕様 6.1）
# --------------------------------------------------------------------------


def test_current_address():
    """`*` は値の来る所でロケーションカウンター、演算子の来る所でかけ算。"""
    assert _value("*") == HERE
    assert _value("*+4") == Value(8196, True)
    assert _value("*-*") == Value(0, True)
    assert _number("2*3") == 6


def test_current_address_not_allowed():
    """`*` を使えない所は、値を引く関数がエラーにする。"""

    def names(name):
        """`*` をエラーにする。"""
        raise LineError(f"{name!r} is not a constant defined before this line")

    with pytest.raises(LineError, match=r"'\*' is not a constant"):
        evaluate(_tokens("*+1"), names)


def test_names_are_looked_up():
    """名前は呼ぶ側の関数で引く。ローカルラベルの形も渡す。"""
    seen = []

    def names(name):
        """引いた名前を覚え、どれも 1 にする。"""
        seen.append(name)
        return Value(1)

    evaluate(_tokens("a + .loop + @loop + Mixed_Case@2"), names)
    assert seen == ["a", ".loop", "@loop", "Mixed_Case@2"]


def test_undefined_name():
    """引けない名前のエラーは、名前を引く関数が出す。"""
    assert _error("undef+1") == "undefined name 'undef'"


@pytest.mark.parametrize("text", ["MOD", "mod+1", "1 + Mod"])
def test_mod_is_not_a_value(text):
    """`MOD` は演算子で、値の来る所ではエラー。"""
    word = next(w for w in text.split() if w.lower().startswith("mod"))
    word = word.split("+")[0]
    assert _error(text) == f"{word!r} is the remainder operator, not a value"


# --------------------------------------------------------------------------
# 未確定の印（仕様 6.5）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("fin-top", Value(16, True)),
        ("lab*0", Value(0, True)),
        ("fin>top", Value(1, True)),
        ("x+1", Value(4)),
        ("(lab-lab)+x", Value(3, True)),
    ],
)
def test_unsettled_mark(text, value):
    """印の付いた値から計算した値には、印が付く。"""
    assert _value(text) == value


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("1/(fin-fin)", "division by zero"),
        ("(top-fin)/3", "/ with a negative number that does not divide evenly"),
        ("1 << lab", "left shift by more than 128"),
        ("lab << 120", "a value in the expression exceeds 128 bits"),
    ],
)
def test_unsettled_errors(text, message):
    """印の付いた値で計算できなければ UnsettledError。"""
    assert _error(text, UnsettledError).startswith(message)


# --------------------------------------------------------------------------
# 大きな式（仕様 6.6）
# --------------------------------------------------------------------------


def test_value_bits():
    """途中の値は、符号を除いて 128 ビットまで。"""
    assert _number("1<<127") == 1 << 127
    assert _number("-(1<<127)") == -(1 << 127)
    assert _number("0x" + "F" * 32) == (1 << 128) - 1
    for text in ["1<<128", "(1<<127)*4", "0x1" + "0" * 32, "(1<<127)*2-1"]:
        assert _error(text) == "a value in the expression exceeds 128 bits"


def test_shift_counts():
    """左シフトの数は、計算する前に確かめる。"""
    assert _error("0<<200") == "left shift by more than 128"
    assert _error("1<<(1<<40)") == "left shift by more than 128"
    assert _error("1<<-1") == "shift by a negative count"
    assert _error("1>>-1") == "shift by a negative count"
    assert _number("0<<128") == 0


def test_depth_limit():
    """括弧と単項演算子の重なりは 100 まで。"""
    assert _number("(" * 100 + "1" + ")" * 100) == 1
    assert _number("-" * 100 + "1") == 1
    assert _number("(-" * 50 + "1" + ")" * 50) == 1
    message = "the expression nests deeper than 100 levels"
    assert _error("(" * 101 + "1" + ")" * 101) == message
    assert _error("-" * 101 + "1") == message
    assert _error("(-" * 50 + "-1" + ")" * 50) == message


def test_token_limit():
    """1 つの式のトークンは 1000 まで。"""
    assert _number("+".join(["1"] * 500)) == 500
    assert _error("+".join(["1"] * 501)) == "the expression has more than 1000 tokens"


# --------------------------------------------------------------------------
# 式の形のエラーと、読めるだけ読む形
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("1 2", "unexpected '2' after the expression"),
        ("1 )", "unexpected ')' after the expression"),
        ("(1+2", "unclosed parenthesis in the expression"),
        ("1+", "the expression ends where a value is expected"),
        ("1+)", "expected a value, found ')'"),
        ("1+,", "expected a value, found ','"),
        ("1 ** 2", "unexpected '2' after the expression"),
        ("1 = 2", "unexpected '=' after the expression"),
    ],
)
def test_syntax_errors(text, message):
    """式の形のエラー。"""
    assert _error(text) == message


def test_empty_expression():
    """トークンの無い式はエラー。"""
    with pytest.raises(
        LineError, match="the expression ends where a value is expected"
    ):
        evaluate([], _names)


def test_prefix_stops_where_the_expression_ends():
    """読めるだけ読み、式を続けられないトークンの位置を返す。"""
    tokens = _tokens("1+2, x")
    assert evaluate_prefix(tokens, 0, _names) == (Value(3), 3)
    assert evaluate_prefix(tokens, 4, _names) == (Value(3), 5)
    tokens = _tokens("(lab+2).w")
    assert evaluate_prefix(tokens, 0, _names) == (Value(4098, True), 5)
    tokens = _tokens("lab+2.w")
    assert evaluate_prefix(tokens, 0, _names) == (Value(4098, True), 3)


# --------------------------------------------------------------------------
# 呼ぶ側の決める読み方
# --------------------------------------------------------------------------


def test_mark_all_marks_every_value():
    """`mark_all` なら、数も文字定数も、印の無い名前も印付きになる。"""
    assert evaluate(_tokens("1+'A'+x"), _names, mark_all=True) == Value(69, True)


def test_mark_all_turns_calculation_errors_into_unsettled_errors():
    """`mark_all` なら、印の無い値の計算のエラーも UnsettledError になる。"""
    with pytest.raises(UnsettledError, match="division by zero"):
        evaluate(_tokens("lab+1/0"), _names, mark_all=True)
    with pytest.raises(UnsettledError, match="exceeds 128 bits"):
        evaluate(_tokens("0x" + "f" * 40), _names, mark_all=True)


def test_read_through_reads_the_whole_expression():
    """`read_through` なら、印の付いた値で計算できない所を印の付いた 0 にして、最後まで読む。"""
    seen = []

    def names(name):
        """引いた名前を覚え、ラベルとして印を付ける。"""
        seen.append(name)
        return Value(0, True)

    assert evaluate(_tokens("a/b + c"), names, read_through=True) == Value(0, True)
    assert seen == ["a", "b", "c"]
    with pytest.raises(LineError, match="the expression ends where a value"):
        evaluate(_tokens("a/b +"), names, read_through=True)


def test_read_through_keeps_errors_of_values_without_the_mark():
    """`read_through` でも、印の無い値の計算のエラーはエラーのまま。"""
    assert _error_with("lab+1/0", read_through=True) == "division by zero"


def test_read_through_with_mark_all_defers_every_calculation_error():
    """2 つを合わせると、計算のエラーはどれも止まらず、印の付いた 0 になる。"""
    value = evaluate(_tokens("lab+1/0+x"), _names, mark_all=True, read_through=True)
    assert value == Value(4099, True)


def _error_with(text, **options):
    """読み方を決めて読んだ式の、エラーメッセージ。

    Args:
        text (str): 式。
        **options: `evaluate` に渡す読み方。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(LineError) as info:
        evaluate(_tokens(text), _names, **options)
    assert type(info.value) is LineError
    return str(info.value)


# --------------------------------------------------------------------------
# アドレスの数（仕様 8.4）
# --------------------------------------------------------------------------


def _counts(name):
    """アドレスの数を引く（`lab`・`fin`・`top` と `*` は 1、ほかは 0）。

    Args:
        name (str): 名前か `*`。

    Returns:
        int: 数。
    """
    return 1 if name in ("lab", "fin", "top", "*") else 0


@pytest.mark.parametrize(
    "text, count",
    [
        ("lab", 1),
        ("lab+2", 1),
        ("*+8", 1),
        ("lab+lab-top", 1),
        ("fin-top+8", 0),
        ("8", 0),
        ("'A'", 0),
        ("x+y", 0),
        ("-lab", -1),
        ("-(-lab)", 1),
        ("(lab)", 1),
        ("lab+lab", 2),
        ("lab+(fin-top)*2", 1),
        ("lab+~(fin-top)", 1),
        ("lab+(3 MOD 2)", 1),
        ("lab*1", None),
        ("lab&~1", None),
        ("lab+(fin>top)", None),
        ("~lab", None),
        ("!lab", None),
        ("lab MOD 2", None),
    ],
)
def test_count_addresses(text, count):
    """ラベルと `*` は 1。`+`・`-` は数を足し引きし、ほかの演算子はどちらも 0 のときだけ 0。"""
    assert count_addresses(_tokens(text), _counts) == count
