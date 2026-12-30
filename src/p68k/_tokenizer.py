#!/usr/bin/env python3

"""字句解析の段（読む 1 行をトークンに分ける）。

    書いた 1 行 ──→ トークンの並び（種類、字、行の中の位置、値）

読み方（空白は Python と同じくトークンの区切りで、意味を持たない）:

1. 行をトークンに分ける（`_scan`）。コメントは捨てる。
   コメントは、文字列の外の `;` から後ろと、最初の空白でない字が `*` の行全体。
2. 空白を捨てて組み直す（`_rejoin`）。名前と数が並ぶ所だけ、空白を 1 つ残す。
3. 組み直した行をもう一度トークンに分け、元の並びと同じでなければエラー（`_check_rejoined`）。
   `a < < 2` は組み直すと `a<<2` で、`<` `<` が `<<` になるのでエラー。
   くっつくトークンの組み合わせの表は持たない。

トークンの種類:

    NAME    名前 `[A-Za-z_][A-Za-z0-9_@]*`。命令、疑似命令、レジスター、`MOD` も名前のトークン
    DOT     `.` で始まる語（`.w`、`.loop`）。サイズ指定かローカルラベルかは、前のトークンに
            続けて書いたか（`Token.follows`）を見て、行を読む所が決める
    AT      `@` で始まる語（`@loop`）。名前にはできない（仕様 5.1）
    NUMBER  整数（`123`、`0x1A3C`、`$1A3C`、`0b1010`、`%1010`、`0o17`）。値は int
    FLOAT   浮動小数点の数（`1.5`、`.5`、`5.`、`1e-3`）。値は持たない（読むのは浮動小数点の欄）
    STRING  文字列と文字定数（`'A'`、`"abc"`）。値は、エスケープを読んだバイトの並び
    OP      演算子と区切り（`(`、`,`、`#`、`<<` など）

この段のエラー（読む行でだけ見る。読み飛ばす部分と `end` の後ろでは見ない）:

* 空白でもトークンでもない字（`\\v`、`U+2028`、`é` など。コメントの中は何でも書ける）
* 行末の `\\`（文字列の中でも外でも。次の行にはつなげない）
* 数のトークンのエラー（`0123`、`%102`、`123abc`、裸の `$`、100 字を超える数）
* 文字列のトークンのエラー（閉じない、空、三重引用符、前置き `u'…'`、文字列のすぐ後ろの文字列、
  知らないエスケープと壊れたエスケープ、値が 256 以上、直接書けない字）
* 組み直すとトークンが変わる空白（`a < < 2`、`a ! = b`）

同じ行にエラーが 2 つあれば、左のものを出す。
"""

import re
import sys
import unicodedata
from dataclasses import dataclass
from itertools import zip_longest

from p68k._errors import LineError
from p68k._lines import is_blank

# --------------------------------------------------------------------------
# トークンの種類
# --------------------------------------------------------------------------

NAME = "name"
DOT = "dot"
AT = "at"
NUMBER = "number"
FLOAT = "float"
STRING = "string"
OP = "op"

# 組み直すとき、間に空白を 1 つ残す種類（名前と数。`a MOD b` や `1 2` を 1 つの語にしない）
_WORD_KINDS = (NAME, DOT, AT, NUMBER, FLOAT)


@dataclass(frozen=True)
class Token:
    """1 つのトークン。

    Attributes:
        kind (str): 種類（NAME、DOT、AT、NUMBER、FLOAT、STRING、OP）。
        text (str): 書いたとおりの字（文字列は引用符も含む）。
        start (int): 行の中の始まりの位置（0 から）。
        end (int): 行の中の終わりの位置（その字は含まない）。
        value (int | bytes | None): NUMBER なら整数、STRING ならバイトの並び、ほかは None。
    """

    kind: str
    text: str
    start: int
    end: int
    value: object = None

    def follows(self, other):
        """`other` のすぐ後ろに、空白を挟まずに書いたか。

        `d0.w` の `.w` は `d0` に続けて書いたトークンで、`d0 .w` の `.w` はそうでない。

        Args:
            other (Token | None): 前のトークン。

        Returns:
            bool: 続けて書いたなら True。
        """
        return other is not None and other.end == self.start


# --------------------------------------------------------------------------
# 字の決まり
# --------------------------------------------------------------------------

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_@]*")
# `.`・`@` の後ろに続く語（`.w`、`.loop`、`@loop`）
_AFTER_MARK = re.compile(r"[A-Za-z0-9_@]*")
_NAME_CHARS = re.compile(r"[A-Za-z0-9_@]")
_DIGITS = "0123456789"
_QUOTES = "'\""
_COMMENT = ";"
_COMMENT_LINE = "*"
_BACKSLASH = "\\"

# 演算子と区切り。2 字のものを 1 字のものより先に見る（`<<` を `<` `<` に分けない）
_TWO_CHAR_OPS = ("<<", ">>", "<=", ">=", "==", "!=", "&&", "||")
_ONE_CHAR_OPS = "()[]{},#:+-*/&|^~!<>="

# Python の str.isspace() が空白とするが、p68k では空白にしない字（行の区切りにもしない）
_NOT_BLANKS = "\v\x1c\x1d\x1e\x1f\x85\u2028\u2029"

_CONTINUATION = "a line cannot end with '\\' (lines are not joined)"


# --------------------------------------------------------------------------
# 数（仕様 3.6、浮動小数点の数は 9 章）
#
# トークンの終わりは広く取り（頭の字から、続く英数字と `_` をすべて）、全体が数でなければエラーにする。
# `123abc` を `123` と `abc` に分けない。`$` は `0x` に、`%` は `0b` に置き換えてから、
# Python の数の書き方（リテラル）に当てる。
# --------------------------------------------------------------------------

_ALNUM = re.compile(r"[A-Za-z0-9_]*")
_DIGIT_RUN = re.compile(r"[0-9_]*")
# 頭に `0x`・`0b`・`0o` の付いた整数は、`.`・`e` の後ろの符号を数に含めない（`0x1e-3` は 27）
_PREFIXED = re.compile(r"0[xXbBoO]")
_PREFIX_MARKS = {"$": "0x", "%": "0b"}
_INTEGER = re.compile(
    r"""
      0[xX](?:_?[0-9A-Fa-f])+
    | 0[bB](?:_?[01])+
    | 0[oO](?:_?[0-7])+
    | [1-9](?:_?[0-9])*
    | 0(?:_?0)*
    """,
    re.VERBOSE,
)
# Python の浮動小数点の数の書き方（言語リファレンスの floatnumber）。
# 小数点か指数のどちらかが要る（`0123` は整数の書き方のエラーで、`0123.` と `0123e1` は読む）。
# 選択肢は、頭から `.5`・`1.5e3` の形、`5.`・`5.e3` の形、`1e3` の形
_FLOAT = re.compile(
    r"""
      (?:[0-9](?:_?[0-9])*)? \. [0-9](?:_?[0-9])* (?:[eE][+-]?[0-9](?:_?[0-9])*)?
    | [0-9](?:_?[0-9])* \. (?:[eE][+-]?[0-9](?:_?[0-9])*)?                        
    | [0-9](?:_?[0-9])* [eE][+-]?[0-9](?:_?[0-9])*                                
    """,
    re.VERBOSE,
)
# 数のトークンの長さの上限（仕様 6.6。値の上限が 128 ビットなので、超える整数はどのみち大きすぎる）
_NUMBER_LENGTH = 100


# --------------------------------------------------------------------------
# 文字列（仕様 6.7。Python の文字列のリテラルの一部として読む）
# --------------------------------------------------------------------------

_SIMPLE_ESCAPES = {
    "a": 7,
    "b": 8,
    "f": 12,
    "n": 10,
    "r": 13,
    "t": 9,
    "v": 11,
    "\\": ord("\\"),
    "'": ord("'"),
    '"': ord('"'),
}
_OCTAL_ESCAPE = re.compile(r"\\([0-7]{1,3})")
# `\x` は 16 進ちょうど 2 桁、`\u` は 4 桁、`\U` は 8 桁
_HEX_ESCAPES = {"x": 2, "u": 4, "U": 8}
_HEX_DIGITS = re.compile(r"[0-9A-Fa-f]*")
_NAMED_ESCAPE = re.compile(r"\\N\{([^}]*)\}")
_BYTE_VALUES = 256
# Python の文字列の前置き（r、b、u、f と、その大文字や組み合わせ）。どれも読まない
_STRING_PREFIXES = {"r", "u", "b", "f", "br", "rb", "fr", "rf"}


# --------------------------------------------------------------------------
# 入り口
# --------------------------------------------------------------------------


def tokenize(text):
    """読む 1 行をトークンに分ける。

    例: `"lab: dc.w x+1 ; memo"` は
    `lab` `:` `dc` `.w` `x` `+` `1`（NAME、OP、NAME、DOT、NAME、OP、NUMBER）。

    Args:
        text (str): 書いた 1 行（行の終わりの字は除く）。

    Returns:
        list[Token]: トークンの並び。空行とコメントだけの行は空。

    Raises:
        LineError: トークンのエラー。同じ行に 2 つあれば左のもの。
    """
    tokens, error = [], None
    try:
        for token in _scan(text):
            tokens.append(token)
    except LineError as e:
        error = e
    # トークンのエラーより左に、組み直すとトークンの変わる空白があれば、そちらが先
    _check_rejoined(tokens)
    if error is not None:
        raise error
    return tokens


# --------------------------------------------------------------------------
# 1. トークンに分ける
# --------------------------------------------------------------------------


def _scan(text):
    """行を頭から読み、トークンを 1 つずつ返す。

    Args:
        text (str): 1 行。

    Yields:
        Token: トークン。

    Raises:
        LineError: トークンのエラー。
    """
    if _is_comment_line(text):
        return
    previous = None
    pos = 0
    while pos < len(text):
        ch = text[pos]
        if ch == _COMMENT:
            return
        if is_blank(ch):
            pos += 1
            continue
        token = _read_token(text, pos, previous)
        yield token
        previous = token
        pos = token.end


def marked_name_message(name):
    """頭に `.` か `@` の付いた名前のエラーメッセージ。

    `.loop` はローカルラベルのために空けてある形（仕様 5.3。まだ作っていない）、`@loop` は
    名前にできない形（仕様 5.1）。

    Args:
        name (str): 書いた名前。

    Returns:
        str: エラーメッセージ。
    """
    if name[0] == "@":
        return f"a name cannot start with '@' ({name})"
    return f"local labels such as {name!r} are not available yet"


def _is_comment_line(text):
    """最初の空白でない字が `*` の行（68k のアセンブラの習慣のコメントの行）か。

    `lab: * memo` は、ラベルの後ろの `*` なのでコメントの行ではない（命令の欄のエラー）。

    Args:
        text (str): 1 行。

    Returns:
        bool: コメントの行なら True。
    """
    for ch in text:
        if not is_blank(ch):
            return ch == _COMMENT_LINE
    return False


def _read_token(text, pos, previous):
    """`pos` から始まるトークンを 1 つ読む。

    Args:
        text (str): 1 行。
        pos (int): トークンの始まり（空白でもコメントの始まりでもない字）。
        previous (Token | None): 前のトークン。

    Returns:
        Token: トークン。

    Raises:
        LineError: トークンのエラー。
    """
    ch = text[pos]
    if ch in _QUOTES:
        return _read_string(text, pos, previous)
    if ch in _DIGITS or ch in _PREFIX_MARKS or _is_leading_point(text, pos):
        return _read_number(text, pos)
    if _NAME.match(text, pos):
        end = _NAME.match(text, pos).end()
        return Token(NAME, text[pos:end], pos, end)
    if ch in ".@":
        return _read_marked_word(text, pos)
    for op in _TWO_CHAR_OPS:
        if text.startswith(op, pos):
            return Token(OP, op, pos, pos + len(op))
    if ch in _ONE_CHAR_OPS:
        return Token(OP, ch, pos, pos + 1)
    raise LineError(_unexpected(text, pos))


def _read_marked_word(text, pos):
    """`.` か `@` で始まる語（`.w`、`.loop`、`@loop`）を読む。

    Args:
        text (str): 1 行。
        pos (int): `.` か `@` の位置。

    Returns:
        Token: DOT か AT のトークン。

    Raises:
        LineError: `.`・`@` の後ろに語が続かない（`x . loop`、`dc. w`）。
    """
    end = _AFTER_MARK.match(text, pos + 1).end()
    kind = DOT if text[pos] == "." else AT
    if end == pos + 1 and kind == DOT:
        raise LineError("'.' must be followed directly by a size letter or a name")
    if end == pos + 1:
        raise LineError("'@' must be followed directly by a name")
    return Token(kind, text[pos:end], pos, end)


def _unexpected(text, pos):
    """トークンにならない字のエラーメッセージ。

    Args:
        text (str): 1 行。
        pos (int): 字の位置。

    Returns:
        str: エラーメッセージ。
    """
    ch = text[pos]
    if ch == _BACKSLASH and all(is_blank(c) for c in text[pos + 1 :]):
        return _CONTINUATION
    if ch in _NOT_BLANKS:
        return f"character {_shown(ch)} is not a blank (use a space or a tab)"
    return f"unexpected character {_shown(ch)}"


def _shown(ch):
    """エラーメッセージに出す 1 字（印字できる ASCII はそのまま、ほかは U+ の形）。

    Args:
        ch (str): 1 字。

    Returns:
        str: 示す形（`'?'`、`U+000B`）。
    """
    if " " < ch <= "~":
        return repr(ch)
    return f"U+{ord(ch):04X}"


# --------------------------------------------------------------------------
# 数
# --------------------------------------------------------------------------


def _is_leading_point(text, pos):
    """`pos` から、頭に小数点の付いた数（`.5`）が始まるか。

    Args:
        text (str): 1 行。
        pos (int): 見る位置。

    Returns:
        bool: `.` の後ろが数字なら True。
    """
    after = text[pos + 1 : pos + 2]
    return text.startswith(".", pos) and after != "" and after in _DIGITS


def _starts_fraction(text, pos):
    """`pos` の `.` が数の一部（小数点）か。

    小数点にするのは、後ろが数字のとき（`.5`、`1.5`）、`e`・`E` のとき（`5.e3`）、
    名前の字でないとき（`5.`、`5.,`）。`2.w` の `.w` は、前の数に続くサイズ指定。

    Args:
        text (str): 1 行。
        pos (int): 見る位置。

    Returns:
        bool: 数の一部なら True。
    """
    if not text.startswith(".", pos):
        return False
    after = text[pos + 1 : pos + 2]
    if after == "" or after in _DIGITS or after in "eE":
        return True
    return not _NAME_CHARS.match(after) and after != "."


def _number_end(text, pos):
    """数のトークンの終わり。

    頭に `$`・`%`・`0x`・`0b`・`0o` の付いた数は、続く英数字と `_` まで。
    10 進の数は、それに加えて小数点と、指数の `e` の後ろの符号も含める（`1e-3`）。

    Args:
        text (str): 1 行。
        pos (int): 数の始まり。

    Returns:
        int: 終わりの位置。
    """
    if text[pos] in _PREFIX_MARKS:
        return _ALNUM.match(text, pos + 1).end()
    if _PREFIXED.match(text, pos):
        return _ALNUM.match(text, pos).end()
    end = _DIGIT_RUN.match(text, pos).end()
    if _starts_fraction(text, end):
        end = _DIGIT_RUN.match(text, end + 1).end()
    if text[end : end + 1] in ("e", "E"):
        end += 1
        if text[end : end + 1] in ("+", "-"):
            end += 1
    return _ALNUM.match(text, end).end()


def _read_number(text, pos):
    """数のトークンを読む。

    例: `$1A3C` は NUMBER（値 6716）、`1e-3` は FLOAT、`0123` と `%102` はエラー。

    Args:
        text (str): 1 行。
        pos (int): 数の始まり。

    Returns:
        Token: NUMBER か FLOAT のトークン。

    Raises:
        LineError: 数でない、または長すぎる。
    """
    end = _number_end(text, pos)
    word = text[pos:end]
    if len(word) > _NUMBER_LENGTH:
        raise LineError(f"number is longer than {_NUMBER_LENGTH} characters")
    python = _PREFIX_MARKS.get(word[0], word[0]) + word[1:]
    if _INTEGER.fullmatch(python):
        return Token(NUMBER, word, pos, end, int(python, 0))
    if word[0] not in _PREFIX_MARKS and _FLOAT.fullmatch(python):
        return Token(FLOAT, word, pos, end)
    raise LineError(_number_error(word))


def _number_error(word):
    """数のトークンのエラーメッセージ。

    Args:
        word (str): 数のトークン。

    Returns:
        str: エラーメッセージ。
    """
    if word == "$":
        return "'$' alone is not a number (the current address is '*')"
    if word[0] == "%":
        return (
            f"malformed number {word!r} ('%' starts a binary number;"
            " the remainder operator is MOD)"
        )
    return f"malformed number {word!r}"


# --------------------------------------------------------------------------
# 文字列
# --------------------------------------------------------------------------


def _read_string(text, pos, previous):
    """文字列か文字定数を読む。

    例: `'AB'` の値は b"AB"、`"it's"` は b"it's"、`'\\x8E'` は 1 バイト。

    Args:
        text (str): 1 行。
        pos (int): 引用符の位置。
        previous (Token | None): 前のトークン。

    Returns:
        Token: STRING のトークン。

    Raises:
        LineError: 文字列のトークンのエラー。
    """
    _check_string_start(text, pos, previous)
    quote = text[pos]
    values = []
    i = pos + 1
    while True:
        if i == len(text):
            raise LineError(f"unclosed string (no closing {quote})")
        ch = text[i]
        if ch == quote:
            break
        if ch == _BACKSLASH:
            value, i = _read_escape(text, i)
            values.append(value)
            continue
        if not _is_direct(ch):
            raise LineError(
                f"character {_shown(ch)} cannot be written directly in a string"
                " (write it with a backslash escape, such as \\x8E)"
            )
        values.append(ord(ch))
        i += 1
    if not values:
        raise LineError("empty string")
    return Token(STRING, text[pos : i + 1], pos, i + 1, bytes(values))


def _check_string_start(text, pos, previous):
    """文字列の始まりのエラー（三重引用符、前置き、文字列のすぐ後ろの文字列）を見る。

    Args:
        text (str): 1 行。
        pos (int): 引用符の位置。
        previous (Token | None): 前のトークン。

    Raises:
        LineError: 始まりのエラー。
    """
    quote = text[pos]
    if text.startswith(quote * 3, pos):
        raise LineError("triple-quoted strings are not supported")
    if previous is None or previous.end != pos:
        return
    if previous.kind == NAME and previous.text.lower() in _STRING_PREFIXES:
        raise LineError(
            f"string prefixes such as {previous.text}'...' are not supported"
        )
    if previous.kind == STRING:
        raise LineError(
            "a string cannot follow a string (strings are not joined;"
            " for a quote inside, write \\' or use the other quote)"
        )


def _is_direct(ch):
    """文字列の中に直接書ける字（印字できる ASCII とタブ）か。

    Args:
        ch (str): 1 字。

    Returns:
        bool: 直接書けるなら True。
    """
    return ch == "\t" or " " <= ch <= "~"


def _read_escape(text, pos):
    """`\\` で始まるエスケープを 1 つ読む。

    Args:
        text (str): 1 行。
        pos (int): `\\` の位置。

    Returns:
        tuple[int, int]: (バイトの値, エスケープの後ろの位置)。

    Raises:
        LineError: 行末の `\\`、知らないエスケープ、壊れたエスケープ、値が 256 以上。
    """
    letter = text[pos + 1 : pos + 2]
    if letter == "":
        raise LineError(_CONTINUATION)
    if letter in _SIMPLE_ESCAPES:
        return _SIMPLE_ESCAPES[letter], pos + 2
    if _OCTAL_ESCAPE.match(text, pos):
        match = _OCTAL_ESCAPE.match(text, pos)
        return _byte(match.group(0), int(match.group(1), 8)), match.end()
    if letter in _HEX_ESCAPES:
        return _read_hex_escape(text, pos, _HEX_ESCAPES[letter])
    if letter == "N":
        return _read_named_escape(text, pos)
    raise LineError(f"unknown escape {text[pos : pos + 2]!r}")


def _read_hex_escape(text, pos, digits):
    """`\\x41`・`\\u00e9`・`\\U000000e9` を読む。

    Args:
        text (str): 1 行。
        pos (int): `\\` の位置。
        digits (int): 16 進の桁の数（2、4、8）。

    Returns:
        tuple[int, int]: (バイトの値, エスケープの後ろの位置)。

    Raises:
        LineError: 桁が足りない、Unicode の範囲の外、値が 256 以上。
    """
    found = _HEX_DIGITS.match(text, pos + 2, pos + 2 + digits).end()
    escape = text[pos:found]
    if found - (pos + 2) != digits:
        raise LineError(f"malformed escape {escape!r} (needs {digits} hex digits)")
    end = found
    hex_digits = text[pos + 2 : end]
    value = int(hex_digits, 16)
    if value > sys.maxunicode:
        raise LineError(f"malformed escape {escape!r} (beyond Unicode)")
    return _byte(escape, value), end


def _read_named_escape(text, pos):
    """`\\N{名前}` を読む（`\\N{null}` は 0）。

    名前の読み方は Python と同じ（大小を問わず、別名も読む。頭と末尾の空白と、下線でつないだ名前は
    エラー）。名前の付いた字の並び（2 字以上になるもの）は、Python と同じく読まない。

    Args:
        text (str): 1 行。
        pos (int): `\\` の位置。

    Returns:
        tuple[int, int]: (バイトの値, エスケープの後ろの位置)。

    Raises:
        LineError: 形の崩れ、知らない名前、値が 256 以上。
    """
    match = _NAMED_ESCAPE.match(text, pos)
    if not match:
        raise LineError("malformed escape '\\N' (write \\N{name})")
    try:
        char = unicodedata.lookup(match.group(1))
    except KeyError:
        char = ""
    if len(char) != 1:
        raise LineError(f"unknown character name in {match.group(0)!r}")
    return _byte(match.group(0), ord(char)), match.end()


def _byte(escape, value):
    """エスケープの値を、1 バイトの値として確かめる。

    Args:
        escape (str): 書いたエスケープ（エラーメッセージに出す）。
        value (int): コードポイント。

    Returns:
        int: 値（0〜255）。

    Raises:
        LineError: 256 以上。
    """
    if value >= _BYTE_VALUES:
        raise LineError(
            f"escape {escape!r} is U+{value:04X}, which does not fit in one byte"
        )
    return value


# --------------------------------------------------------------------------
# 2・3. 空白を捨てて組み直し、トークンが変わらないか確かめる
# --------------------------------------------------------------------------


def _rejoin(tokens):
    """空白を捨てて組み直した行。名前と数が並ぶ所だけ、空白を 1 つ残す。

    例: `dc.l d0, d1` のトークンは `dc.l d0,d1` に、`- (a0)` は `-(a0)` に、
    `a < < 2` は `a<<2` になる。

    Args:
        tokens (list[Token]): トークンの並び。

    Returns:
        str: 組み直した行。
    """
    parts = []
    previous = None
    for token in tokens:
        if previous is not None and previous.kind in _WORD_KINDS:
            if token.kind in _WORD_KINDS:
                parts.append(" ")
        parts.append(token.text)
        previous = token
    return "".join(parts)


def _check_rejoined(tokens):
    """組み直した行をトークンに分け、元のトークンの並びと同じか確かめる。

    Args:
        tokens (list[Token]): 元のトークンの並び。

    Raises:
        LineError: 組み直すとトークンが変わる（空白が 1 つのトークンを分けていた）。
    """
    rejoined = list(_scan(_rejoin(tokens)))
    for before, after in zip_longest(tokens, rejoined):
        if before is None or after is None or not _same(before, after):
            merged = (after or before).text
            raise LineError(f"blanks split {merged!r}; write it without blanks")


def _same(before, after):
    """2 つのトークンの種類と字が同じか（位置は比べない）。

    Args:
        before (Token): 元のトークン。
        after (Token): 組み直した行のトークン。

    Returns:
        bool: 同じなら True。
    """
    return (before.kind, before.text) == (after.kind, after.text)
