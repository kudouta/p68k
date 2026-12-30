"""字句解析の段（src/p68k/_tokenizer.py）の検査。

空白、コメント、行末の字、数、文字列のトークンと、空白を捨てて組み直す確かめを見る。
字句解析の段は命令を知らないので、検査にも命令の字は使わない（疑似命令の `dc` と、名前だけ）。
"""

import pytest

from p68k._errors import LineError
from p68k._tokenizer import (
    AT,
    DOT,
    FLOAT,
    NAME,
    NUMBER,
    OP,
    STRING,
    tokenize,
)


def _kinds(text):
    """トークンの種類と字の並び。

    Args:
        text (str): 1 行。

    Returns:
        list[tuple[str, str]]: (種類, 字) の並び。
    """
    return [(t.kind, t.text) for t in tokenize(text)]


def _texts(text):
    """トークンの字の並び。

    Args:
        text (str): 1 行。

    Returns:
        list[str]: 字の並び。
    """
    return [t.text for t in tokenize(text)]


def _error(text):
    """字句解析の段のエラーメッセージ。

    Args:
        text (str): 1 行。

    Returns:
        str: エラーメッセージ。
    """
    with pytest.raises(LineError) as info:
        tokenize(text)
    return str(info.value)


# --------------------------------------------------------------------------
# トークンの種類と位置
# --------------------------------------------------------------------------


def test_kinds():
    """トークンの種類を見分ける。"""
    assert _kinds("lab: dc.w x+1, .loop, @loop, 1.5, 'A' ; memo") == [
        (NAME, "lab"),
        (OP, ":"),
        (NAME, "dc"),
        (DOT, ".w"),
        (NAME, "x"),
        (OP, "+"),
        (NUMBER, "1"),
        (OP, ","),
        (DOT, ".loop"),
        (OP, ","),
        (AT, "@loop"),
        (OP, ","),
        (FLOAT, "1.5"),
        (OP, ","),
        (STRING, "'A'"),
    ]


def test_positions_and_follows():
    """トークンの位置と、続けて書いたか。"""
    tokens = tokenize("x d0.w d0 .w")
    assert [(t.start, t.end) for t in tokens] == [
        (0, 1),
        (2, 4),
        (4, 6),
        (7, 9),
        (10, 12),
    ]
    assert tokens[2].follows(tokens[1])
    assert not tokens[4].follows(tokens[3])
    assert not tokens[0].follows(None)


@pytest.mark.parametrize(
    "op",
    [
        "||",
        "&&",
        "|",
        "^",
        "&",
        "==",
        "!=",
        "<",
        "<=",
        ">",
        ">=",
        "<<",
        ">>",
        "+",
        "-",
        "*",
        "/",
        "~",
        "!",
        "(",
        ")",
        "[",
        "]",
        "{",
        "}",
        ",",
        "#",
        ":",
        "=",
    ],
)
def test_operators(op):
    """演算子と区切りを 1 つのトークンにする。"""
    assert _kinds(f"a{op}b") == [(NAME, "a"), (OP, op), (NAME, "b")]


def test_operators_two_chars_first():
    """2 字の演算子を 1 字のものより先に取る。"""
    assert _texts("a<<=b") == ["a", "<<", "=", "b"]


def test_values():
    """数と文字列のトークンに値を付ける。"""
    tokens = tokenize("123, $1A3C, 'AB'")
    assert [t.value for t in tokens] == [123, None, 6716, None, b"AB"]


@pytest.mark.parametrize("text", ["", "   ", "; only", "\t; only"])
def test_empty_lines(text):
    """空行とコメントだけの行は、トークンが無い。"""
    assert tokenize(text) == []


# --------------------------------------------------------------------------
# 空白（仕様 3.3）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("dc.l d0, d1", "dc .l d0 , d1"),
        ("dc.l # 1,d0", "dc .l # 1 , d0"),
        ("( a0 )", "( a0 )"),
        ("(8 , a0)", "( 8 , a0 )"),
        ("d0 - d7", "d0 - d7"),
        ("d0 / a6", "d0 / a6"),
        ("- (a0)", "- ( a0 )"),
        ("(a0) +", "( a0 ) +"),
        ("- -5", "- - 5"),
        ("--5", "- - 5"),
        ("a- -b", "a - - b"),
        ("lab:x", "lab : x"),
        ("dc.w 'A' MOD 2", "dc .w 'A' MOD 2"),
        ("dc.w 10 MOD 'A'", "dc .w 10 MOD 'A'"),
        ("dc.w 1 2", "dc .w 1 2"),
        ("dc.b\u00a01", "dc .b 1"),
        ("dc.b\u30001", "dc .b 1"),
        ("\u00a0endif", "endif"),
        ("\fendif", "endif"),
        ("dc.b\f1", "dc .b 1"),
        ("lab:\tdc.b\t1", "lab : dc .b 1"),
        ("x .w", "x .w"),
        ("x .loop", "x .loop"),
    ],
)
def test_blanks_are_separators(text, expected):
    """空白はトークンの区切りで、意味を持たない。"""
    assert _texts(text) == expected.split()


@pytest.mark.parametrize(
    ("text", "merged"),
    [
        ("a < < 2", "<<"),
        ("a > > 2", ">>"),
        ("a & & b", "&&"),
        ("a | | b", "||"),
        ("a ! = b", "!="),
        ("a > = b", ">="),
        ("a < = b", "<="),
        ("a = = b", "=="),
    ],
)
def test_blanks_inside_a_token(text, merged):
    """組み直すと 1 つのトークンになる空白はエラー。"""
    assert _error(text) == f"blanks split {merged!r}; write it without blanks"


@pytest.mark.parametrize(
    "text", ["x . loop", "dc . w", "x. w", "dc. w 1", "(8,a0,d0. w)", ".", "x."]
)
def test_lone_dot(text):
    """後ろに語の続かない `.` はエラー。"""
    assert _error(text) == "'.' must be followed directly by a size letter or a name"


def test_lone_at():
    """後ろに語の続かない `@` はエラー。"""
    assert _error("@") == "'@' must be followed directly by a name"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # 名前とサイズ指定は 1 つの語として読み、知らないサイズかは行を読む所が決める
        ("dc.b1", [(NAME, "dc"), (DOT, ".b1")]),
        ("x.loop", [(NAME, "x"), (DOT, ".loop")]),
        ("x@loop", [(NAME, "x@loop")]),
        ("lab.w:", [(NAME, "lab"), (DOT, ".w"), (OP, ":")]),
        ("label+2.w", [(NAME, "label"), (OP, "+"), (NUMBER, "2"), (DOT, ".w")]),
        ("(label).w", [(OP, "("), (NAME, "label"), (OP, ")"), (DOT, ".w")]),
        ("'AB'.w", [(STRING, "'AB'"), (DOT, ".w")]),
        ("x *.w", [(NAME, "x"), (OP, "*"), (DOT, ".w")]),
        ("0x1234.w", [(NUMBER, "0x1234"), (DOT, ".w")]),
        ("dc.w 1 MOD2", [(NAME, "dc"), (DOT, ".w"), (NUMBER, "1"), (NAME, "MOD2")]),
        ("foo'AB'", [(NAME, "foo"), (STRING, "'AB'")]),
        ("1'AB'", [(NUMBER, "1"), (STRING, "'AB'")]),
    ],
)
def test_words(text, expected):
    """名前、`.` と `@` で始まる語、続けて書いたトークンの分け方。"""
    assert _kinds(text) == expected


# --------------------------------------------------------------------------
# コメント（仕様 3.2）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("dc.b 1 ; memo", "dc .b 1"),
        ("dc.b 1;memo", "dc .b 1"),
        ("dc.b ';'", "dc .b ';'"),
        ("dc.b 'abc' ; don't", "dc .b 'abc'"),
        ("dc.b 1 ; \v \u2028 \\ 'x é", "dc .b 1"),
        ("* memo", ""),
        ("  * memo", ""),
        ("\u00a0* memo 'x \\", ""),
        ("lab: * text", "lab : * text"),
        ("x equ *", "x equ *"),
    ],
)
def test_comments(text, expected):
    """`;` から後ろと、最初の空白でない字が `*` の行はコメント。"""
    assert _texts(text) == expected.split()


def test_unclosed_string_hides_the_comment():
    """閉じない文字列の中の `;` は、コメントを始めない。"""
    assert _error("dc.b 'abc ; c") == "unclosed string (no closing ')"


# --------------------------------------------------------------------------
# 字と行の終わり（仕様 3.3、3.4）
# --------------------------------------------------------------------------


@pytest.mark.parametrize("ch", "\v\x1c\x1d\x1e\x1f\x85\u2028\u2029")
def test_not_blanks(ch):
    """isspace() が空白とするほかの字は、コメントの外ではエラー。"""
    assert _error(f"dc.b{ch}1") == (
        f"character U+{ord(ch):04X} is not a blank (use a space or a tab)"
    )


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("x\x00", "U+0000"),
        ("x\x7f", "U+007F"),
        ("é", "U+00E9"),
        ("x ? y", "'?'"),
        ("a \\ b", "'\\\\'"),
    ],
)
def test_unexpected_characters(text, shown):
    """トークンにならない字はエラー。"""
    assert _error(text) == f"unexpected character {shown}"


@pytest.mark.parametrize("text", ["dc.b 1 \\", "dc.b 1 \\  ", "\\", "dc.b 'a\\"])
def test_line_continuation(text):
    """行末の `\\` は、文字列の中でも外でもエラー。"""
    assert _error(text) == "a line cannot end with '\\' (lines are not joined)"


def test_leftmost_error_first():
    """同じ行のエラーは、左のものを出す。"""
    assert _error("a < < 2 'x") == "blanks split '<<'; write it without blanks"
    assert _error("'x a < < 2") == "unclosed string (no closing ')"
    assert _error("%2 \v") == _error("%2")


# --------------------------------------------------------------------------
# 数（仕様 3.6、9 章）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("123", 123),
        ("0x1A3C", 6716),
        ("0X1a3c", 6716),
        ("$1A3C", 6716),
        ("0b1010", 10),
        ("%1010", 10),
        ("0o17", 15),
        ("0", 0),
        ("00", 0),
        ("0_0", 0),
        ("0x_FF", 255),
        ("$_FF", 255),
        ("%_1010", 10),
        ("1_000", 1000),
    ],
)
def test_integers(text, value):
    """整数の書き方と値。"""
    (token,) = tokenize(text)
    assert (token.kind, token.text, token.value) == (NUMBER, text, value)


def test_exponent_sign_only_in_decimal():
    """`e` の後ろの符号は、10 進の数でだけ数の一部。"""
    assert _kinds("1e-3") == [(FLOAT, "1e-3")]
    assert [t.value for t in tokenize("$1e-3")] == [30, None, 3]
    assert [t.value for t in tokenize("0x1e-3")] == [30, None, 3]


@pytest.mark.parametrize(
    "text",
    [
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
        "1e+3",
        "1e007",
        "1e1_0",
        "1_0e1_0",
        "1e+1_0",
        "0123.",
        "0123e1",
    ],
)
def test_floats(text):
    """浮動小数点の数の書き方（Python のリテラルと同じ）。"""
    assert _kinds(text) == [(FLOAT, text)]


@pytest.mark.parametrize(
    "text",
    [
        "$FFg",
        "123abc",
        "0123",
        "0_1",
        "0x__FF",
        "1_",
        "1e",
        "1e+",
        "1.5abc",
        "1.5_",
        "1e_10",
        "1MOD",
        "0b102",
        "0o18",
    ],
)
def test_malformed_numbers(text):
    """全体が数でない数のトークンはエラー。"""
    assert _error(f"dc.w {text}") == f"malformed number {text!r}"


def test_hex_float_is_malformed():
    """16 進の浮動小数点の数は読まない。"""
    assert _error("0x1.8p1") == "malformed number '.8p1'"


@pytest.mark.parametrize("text", ["%102", "%", "%b"])
def test_percent(text):
    """`%` は 2 進の頭の字で、剰余ではない。"""
    assert _error(f"a {text}") == (
        f"malformed number {text!r} ('%' starts a binary number;"
        " the remainder operator is MOD)"
    )


def test_bare_dollar():
    """裸の `$` はエラーで、ロケーションカウンターは `*` と促す。"""
    assert _error("x+$") == "'$' alone is not a number (the current address is '*')"


def test_number_length():
    """数のトークンは 100 字まで。"""
    assert _kinds("1" * 100) == [(NUMBER, "1" * 100)]
    assert _kinds("0." + "5" * 98) == [(FLOAT, "0." + "5" * 98)]
    assert _error("1" * 101) == "number is longer than 100 characters"


# --------------------------------------------------------------------------
# 文字列（仕様 6.7、7.1）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("'A'", b"A"),
        ('"A"', b"A"),
        ('"it\'s"', b"it's"),
        ("'say \"hi\"'", b'say "hi"'),
        ("'a;b'", b"a;b"),
        ("'\t'", b"\t"),
        ("' ~'", b" ~"),
        ("'\\a\\b\\f\\n\\r\\t\\v'", bytes([7, 8, 12, 10, 13, 9, 11])),
        ("'\\\\\\'\\\"'", b"\\'\""),
        ('"\\\'"', b"'"),
        ("'\\x41\\x42'", b"AB"),
        ("'\\x4142'", b"A42"),
        ("'\\xff'", b"\xff"),
        ("'\\1011'", b"A1"),
        ("'\\012'", b"\n"),
        ("'\\08'", b"\x008"),
        ("'\\0'", b"\x00"),
        ("'\\377'", b"\xff"),
        ("'\\u00e9'", b"\xe9"),
        ("'\\U000000e9'", b"\xe9"),
        ("'\\N{null}'", b"\x00"),
        ("'\\N{NULL}'", b"\x00"),
        ("'\\N{BEL}'", b"\x07"),
        ("'\\N{NUL}'", b"\x00"),
        ("'\\N{ESC}'", b"\x1b"),
        ("'\\N{DEL}'", b"\x7f"),
        ("'\\N{latin small letter e with acute}'", b"\xe9"),
    ],
)
def test_strings(text, value):
    """文字列の書き方とエスケープの値。"""
    (token,) = tokenize(text)
    assert (token.kind, token.text, token.value) == (STRING, text, value)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("''", "empty string"),
        ('""', "empty string"),
        ("'''abc'''", "triple-quoted strings are not supported"),
        ("''''", "triple-quoted strings are not supported"),
        ("'abc", "unclosed string (no closing ')"),
        ('"abc', 'unclosed string (no closing ")'),
        ("'\\q'", "unknown escape '\\\\q'"),
        ("'\\e'", "unknown escape '\\\\e'"),
        ("'\\X41'", "unknown escape '\\\\X'"),
        ("'\\8'", "unknown escape '\\\\8'"),
        ("'\\x4'", "malformed escape '\\\\x4' (needs 2 hex digits)"),
        ("'\\u123'", "malformed escape '\\\\u123' (needs 4 hex digits)"),
        ("'\\U0000e9'", "malformed escape '\\\\U0000e9' (needs 8 hex digits)"),
        ("'\\U00110000'", "malformed escape '\\\\U00110000' (beyond Unicode)"),
        ("'\\Nnull'", "malformed escape '\\N' (write \\N{name})"),
        ("'\\N{}'", "unknown character name in '\\\\N{}'"),
        ("'\\N{no such name}'", "unknown character name in '\\\\N{no such name}'"),
        ("'\\N{  null  }'", "unknown character name in '\\\\N{  null  }'"),
        ("'\\N{LINE_FEED}'", "unknown character name in '\\\\N{LINE_FEED}'"),
        ("'\\N{LINE-FEED}'", "unknown character name in '\\\\N{LINE-FEED}'"),
        (
            "'\\N{LATIN CAPITAL LETTER A WITH MACRON AND GRAVE}'",
            "unknown character name in"
            " '\\\\N{LATIN CAPITAL LETTER A WITH MACRON AND GRAVE}'",
        ),
        ("'\\400'", "escape '\\\\400' is U+0100, which does not fit in one byte"),
        ("'\\u0100'", "escape '\\\\u0100' is U+0100, which does not fit in one byte"),
        ("'\\ud800'", "escape '\\\\ud800' is U+D800, which does not fit in one byte"),
        (
            "'\\N{BELL}'",
            "escape '\\\\N{BELL}' is U+1F514, which does not fit in one byte",
        ),
    ],
)
def test_string_errors(text, message):
    """文字列のトークンのエラー。"""
    assert _error(text) == message


@pytest.mark.parametrize("ch", ["\x00", "\x7f", "\f", "\v", "é", "\u00a0", "\u3000"])
def test_characters_written_directly(ch):
    """印字できる ASCII とタブのほかは、直接書けない。"""
    assert _error(f"'a{ch}'") == (
        f"character U+{ord(ch):04X} cannot be written directly in a string"
        " (write it with a backslash escape, such as \\x8E)"
    )


@pytest.mark.parametrize("prefix", ["u", "R", "rb", "Br", "f", "rf", "b"])
def test_string_prefixes(prefix):
    """文字列の前置きは読まない。"""
    assert _error(f"{prefix}'abc'") == (
        f"string prefixes such as {prefix}'...' are not supported"
    )
    # 空白を挟んでも、組み直すと前置きの形になる
    assert _error(f"{prefix} 'abc'") == _error(f"{prefix}'abc'")


def test_name_before_string_is_not_a_prefix():
    """前置きでない名前に続く文字列は、字句解析の段では分けるだけ。"""
    assert _kinds("MOD'A'") == [(NAME, "MOD"), (STRING, "'A'")]


@pytest.mark.parametrize("text", ["'a''b'", "'a' 'b'", "'it''s'", "\"a\"'b'"])
def test_string_after_string(text):
    """文字列のすぐ後ろの文字列は、空白を挟んでもエラー（連結しない）。"""
    assert _error(text) == (
        "a string cannot follow a string (strings are not joined;"
        " for a quote inside, write \\' or use the other quote)"
    )
