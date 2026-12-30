#!/usr/bin/env python3

"""整数の式（通常のソース。仕様 6.1〜6.6）。

    トークンの並び ──→ 値（整数と、未確定の印）

木を作らずに、読みながら計算する。パスごとに名前の値が変わるので、
パスごとに読み直す。

演算子の順位は C と同じ（弱い順）:

    段   演算子
    0    ||
    1    &&
    2    |
    3    ^
    4    &
    5    ==  !=
    6    <  <=  >  >=
    7    <<  >>
    8    +  -
    9    *  /  MOD
    --   単項の -  +  ~  !（どの 二項演算子より強い）

二項演算子は左から結ぶ。この表をデータ（`_LEVELS`）に持ち、1 つのメソッド（`_binary`）が
表を引いて読む（順位を上りながら読む読み方）。段ごとにメソッドを分けると、
括弧 1 重ごとに Python の呼び出しが 12 段重なり、入れ子の上限 100（仕様 6.6）まで読むと
Python の再帰の上限（1000）を超える。表を引く形なら、括弧 1 重で 3 段で済む。

C と Python で読み方の分かれる形はエラー（仕様 6.3）:

* 比較（`==` など）と `&`・`^`・`|` が、括弧の無い直接の親子になっている（`a & b == 0`）
* 比較の相手が、括弧の無い比較（`3>2>1`、`a==b==c`）

判定は、読んだ部分式の「いちばん上の演算子」（括弧で包むと無くなる）だけを見る。

値の意味（仕様 6.4）:

* Python の整数で計算し、途中で切らない。範囲は使う所で確かめる
* 比較と論理の演算子（`&&`・`||`・単項の `!`）の値は 0 か 1。`&&`・`||` は短絡しない
* `/` と `MOD` は、負の数が関わって割り切れなければエラー（C と Python で結果が違う）。0 で割るのもエラー
* 途中の値が、符号を除いて 128 ビットを超えたらエラー。左シフトの数が 128 を超えるか負ならエラー

未確定の印（仕様 6.5）: ラベルなど、パスを重ねると変わる値には印が付き、その値から計算した値にも
印が付く。印の付いた値で計算できなければ `UnsettledError` にする（途中のパスでは仮の値 0 で進む）。

ここに無い決まり（名前と `*` の値、定数だけの所かどうか）は、呼ぶ側が値を引く関数（`names`）で
決める。`*` は名前にならないので、同じ関数で `"*"` を引く。

呼ぶ側の決める読み方が 2 つある:

* `mark_all`: 読んだ値すべてに印を付ける。アドレスに依る `equ` の右辺は、計算のエラーを
  （印の無い `1/0` も）パスの中で判定するため（仕様 6.5）
* `read_through`: 印の付いた値で計算できなくても止まらず、その所を印の付いた 0 にして最後まで読む。
  行の段で、式の形と引いた名前を最後まで確かめるため（値のエラーはパスの中で判定する）
"""

from dataclasses import dataclass

from p68k._errors import LineError, UnsettledError
from p68k._tokenizer import AT, DOT, FLOAT, NAME, NUMBER, OP, STRING

# --------------------------------------------------------------------------
# 演算子の表
# --------------------------------------------------------------------------

# 二項演算子の段（弱い順）。`MOD` は名前のトークンなので、大文字にして引く
_LEVELS = (
    ("||",),
    ("&&",),
    ("|",),
    ("^",),
    ("&",),
    ("==", "!="),
    ("<", "<=", ">", ">="),
    ("<<", ">>"),
    ("+", "-"),
    ("*", "/", "MOD"),
)
_LEVEL_OF = {op: level for level, ops in enumerate(_LEVELS) for op in ops}
_UNARY = ("-", "+", "~", "!")
_MOD = "MOD"
# ロケーションカウンター（今組み立てている行の頭のアドレス）の字。値を引く関数（names）に、この字を渡して引く
HERE = "*"
# 浮動小数点の欄だけの語（仕様 9 章）。大小を分けないので、小文字で比べる。`inf`・`nan` は
# 名前にできない語（予約語）。`bits` は予約語にせず、次のトークンが `(` のときだけ包みとして読む
INF = "inf"
NAN = "nan"
FLOAT_WORDS = (INF, NAN)
BITS = "bits"

# 混ぜたときのエラー（仕様 6.3）の 2 つの組
_COMPARISONS = ("==", "!=", "<", "<=", ">", ">=")
_BITWISE = ("&", "^", "|")

# --------------------------------------------------------------------------
# 上限（仕様 6.6）
# --------------------------------------------------------------------------

_VALUE_BITS = 128
_SHIFT_LIMIT = 128
_DEPTH_LIMIT = 100
_TOKEN_LIMIT = 1000
# 文字定数の字の数の上限（Mac の型の名前が 4 字）
_CHARACTER_LIMIT = 4


@dataclass(frozen=True)
class Value:
    """式の値。

    Attributes:
        number (int): 値。
        unsettled (bool): 未確定の印。ラベル、`*`、アドレスに依る名前と、それらから計算した値に付く。
    """

    number: int
    unsettled: bool = False


@dataclass(frozen=True)
class _Term:
    """読んだ部分式。

    Attributes:
        value (Value): 値。
        top (str | None): いちばん上の 二項演算子。数、名前、単項演算子の式、括弧で包んだ式は None。
    """

    value: Value
    top: str | None = None


# --------------------------------------------------------------------------
# 入り口
# --------------------------------------------------------------------------


def evaluate(tokens, names, mark_all=False, read_through=False):
    """トークンの並び全体を 1 つの式として計算する。

    例: `x+1` のトークンと、`x` を 3 にする `names` なら、`Value(4)`。

    Args:
        tokens (list[Token]): 式のトークン。
        names (Callable[[str], Value]): 名前（`.loop`・`@loop` も）と `*` の値を引く関数。
            引けない名前と、`*` を使えない所は、この関数がエラー（LineError）にする。
        mark_all (bool): 読んだ値すべてに印を付ける。
        read_through (bool): 印の付いた値で計算できなくても、最後まで読む。

    Returns:
        Value: 値。

    Raises:
        LineError: 式のエラー。印の付いた値で計算できなければ UnsettledError。
    """
    value, end = evaluate_prefix(tokens, 0, names, mark_all, read_through)
    if end < len(tokens):
        raise LineError(f"unexpected {tokens[end].text!r} after the expression")
    return value


def evaluate_prefix(tokens, start, names, mark_all=False, read_through=False):
    """`start` から読めるだけ読んで、1 つの式として計算する。

    式を続けられないトークン（`,`、閉じる側の `)`、前のトークンに続けて書いた `.w` など）で止まる。
    オペランドの中の式を読むときに使う。

    Args:
        tokens (list[Token]): トークンの並び。
        start (int): 式の始まり。
        names (Callable[[str], Value]): 名前と `*` の値を引く関数。
        mark_all (bool): 読んだ値すべてに印を付ける。
        read_through (bool): 印の付いた値で計算できなくても、最後まで読む。

    Returns:
        tuple[Value, int]: (値, 式の後ろの位置)。

    Raises:
        LineError: 式のエラー。
    """
    reader = _Reader(tokens, start, names, mark_all, read_through)
    term = reader.expression()
    if reader.pos - start > _TOKEN_LIMIT:
        raise LineError(f"the expression has more than {_TOKEN_LIMIT} tokens")
    return term.value, reader.pos


# --------------------------------------------------------------------------
# 読む所
# --------------------------------------------------------------------------


class _Reader:
    """トークンの並びを頭から読み、読みながら計算する。

    Attributes:
        tokens (list[Token]): トークンの並び。
        pos (int): 次に読むトークンの位置。
        names (Callable[[str], Value]): 名前と `*` の値を引く関数。
        mark_all (bool): 読んだ値すべてに印を付ける。
        read_through (bool): 印の付いた値で計算できなくても、最後まで読む。
        depth (int): 今の入れ子の深さ（括弧と単項演算子の重なり）。
    """

    def __init__(self, tokens, start, names, mark_all, read_through):
        """読む所を作る。

        Args:
            tokens (list[Token]): トークンの並び。
            start (int): 読み始める位置。
            names (Callable[[str], Value]): 名前と `*` の値を引く関数。
            mark_all (bool): 読んだ値すべてに印を付ける。
            read_through (bool): 印の付いた値で計算できなくても、最後まで読む。
        """
        self.tokens = tokens
        self.pos = start
        self.names = names
        self.mark_all = mark_all
        self.read_through = read_through
        self.depth = 0

    def expression(self):
        """式全体を読む（いちばん弱い段から）。

        Returns:
            _Term: 読んだ式。
        """
        return self._binary(0)

    # ----------------------------------------------------------------------
    # 二項演算子
    # ----------------------------------------------------------------------

    def _binary(self, level):
        """`level` 以上の段の 二項演算子でつながった式を、左から結んで読む。

        `1+2*3` は、`1` を読み、`+`（段 8）の右を段 9 以上で読む（`2*3`）。
        `10-3-2` は、`-` の右を段 9 以上で読むので `3` で止まり、`(10-3)-2` になる。

        Args:
            level (int): 読む段のいちばん弱いもの。

        Returns:
            _Term: 読んだ式。
        """
        left = self._unary()
        while True:
            op = self._binary_operator()
            if op is None or _LEVEL_OF[op] < level:
                return left
            self.pos += 1
            right = self._binary(_LEVEL_OF[op] + 1)
            _check_mixing(op, left, right)
            left = _Term(self._calculate(_apply, op, left.value, right.value), op)

    def _binary_operator(self):
        """次のトークンが 二項演算子なら、その演算子（`MOD` は大文字）。

        Returns:
            str | None: 演算子。式を続けられないトークンなら None。
        """
        token = self._peek()
        if token is None:
            return None
        if token.kind == OP and token.text in _LEVEL_OF:
            return token.text
        if token.kind == NAME and token.text.upper() == _MOD:
            return _MOD
        return None

    # ----------------------------------------------------------------------
    # 単項演算子と、値
    # ----------------------------------------------------------------------

    def _unary(self):
        """単項演算子（`-`・`+`・`~`・`!`）を読む。重ねられる（`--5` は 5）。

        Returns:
            _Term: 読んだ式（いちばん上の 二項演算子は無い）。
        """
        token = self._peek()
        if token is None or token.kind != OP or token.text not in _UNARY:
            return self._primary()
        self.pos += 1
        self._enter()
        operand = self._unary().value
        self.depth -= 1
        return _Term(self._calculate(_apply_unary, token.text, operand))

    def _primary(self):
        """値を 1 つ読む: 数、文字定数、名前、`*`、括弧で包んだ式。

        Returns:
            _Term: 読んだ値。

        Raises:
            LineError: 値の来る所に値が無い。
        """
        token = self._peek()
        if token is None:
            raise LineError("the expression ends where a value is expected")
        if token.kind == OP and token.text == "(":
            return self._parenthesized()
        self.pos += 1
        check_float_word(token, self._peek())
        if token.kind == NUMBER:
            return _Term(self._calculate(_checked, self._marked(Value(token.value))))
        if token.kind == STRING:
            return _Term(self._marked(_character_constant(token)))
        if token.kind in (NAME, DOT, AT):
            return _Term(self._marked(self._name(token)))
        if token.kind == OP and token.text == HERE:
            return _Term(self._marked(self.names(HERE)))
        if token.kind == FLOAT:
            raise LineError(
                f"floating-point number {token.text!r} in integer expression"
            )
        raise LineError(f"expected a value, found {token.text!r}")

    def _parenthesized(self):
        """括弧で包んだ式を読む。包んだ式には、いちばん上の演算子が無い（6.3 の判定に入らない）。

        Returns:
            _Term: 読んだ式。

        Raises:
            LineError: 括弧が閉じない。
        """
        self.pos += 1
        self._enter()
        inner = self._binary(0)
        token = self._peek()
        if token is None or token.kind != OP or token.text != ")":
            raise LineError("unclosed parenthesis in the expression")
        self.pos += 1
        self.depth -= 1
        return _Term(inner.value)

    def _name(self, token):
        """名前の値を引く。`MOD` は演算子なので、値の来る所ではエラー。

        Args:
            token (Token): 名前のトークン。

        Returns:
            Value: 値。

        Raises:
            LineError: `MOD` か、引けない名前。
        """
        if token.kind == NAME and token.text.upper() == _MOD:
            raise LineError(f"{token.text!r} is the remainder operator, not a value")
        return self.names(token.text)

    # ----------------------------------------------------------------------
    # 呼ぶ側の決める読み方
    # ----------------------------------------------------------------------

    def _marked(self, value):
        """`mark_all` なら、値に印を付ける。

        Args:
            value (Value): 読んだ値。

        Returns:
            Value: 値。
        """
        if self.mark_all and not value.unsettled:
            return Value(value.number, unsettled=True)
        return value

    def _calculate(self, function, *operands):
        """計算する。`read_through` なら、印の付いた値で計算できない所を、印の付いた 0 にする。

        Args:
            function (Callable[..., Value]): 計算（`_apply` など）。
            *operands: 計算に渡すもの。

        Returns:
            Value: 計算した値。

        Raises:
            UnsettledError: 印の付いた値で計算できない（`read_through` でないとき）。
            LineError: 印の無い値で計算できない。
        """
        try:
            return function(*operands)
        except UnsettledError:
            if not self.read_through:
                raise
            return Value(0, unsettled=True)

    # ----------------------------------------------------------------------
    # 小さな道具
    # ----------------------------------------------------------------------

    def _peek(self):
        """次のトークン。

        Returns:
            Token | None: 次のトークン。読み終えていれば None。
        """
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _enter(self):
        """入れ子を 1 つ深くする。

        Raises:
            LineError: 深さが上限を超える。
        """
        self.depth += 1
        if self.depth > _DEPTH_LIMIT:
            raise LineError(f"the expression nests deeper than {_DEPTH_LIMIT} levels")


# --------------------------------------------------------------------------
# 混ぜたときのエラー（仕様 6.3）
# --------------------------------------------------------------------------


def is_wrap(token, following):
    """`bits(…)` の包みの始まりか（`bits` の後ろに `(` が続く。間の空白は問わない。仕様 9 章）。

    Args:
        token (Token): トークン。
        following (Token | None): 次のトークン。

    Returns:
        bool: 包みの始まりなら True。
    """
    return (
        token.kind == NAME
        and token.text.lower() == BITS
        and following is not None
        and following.kind == OP
        and following.text == "("
    )


def check_float_word(token, following):
    """整数の式に、浮動小数点の欄だけの語を書いていないか（仕様 9 章）。

    Args:
        token (Token): 値の来る所のトークン。
        following (Token | None): 次のトークン。

    Raises:
        LineError: `inf`・`nan` と、`bits(…)` の包み。
    """
    if is_wrap(token, following):
        raise LineError(
            f"'{token.text}(…)' can be used only in floating-point fields"
            " (dc.s, dc.d, dc.x and the immediates of floating-point formats)"
        )
    if token.kind == NAME and token.text.lower() in FLOAT_WORDS:
        raise LineError(
            f"{token.text!r} can be used only in floating-point fields"
            " (dc.s, dc.d, dc.x and the immediates of floating-point formats)"
        )


def _check_mixing(op, left, right):
    """二項演算子と、その左右の部分式のいちばん上の演算子が、混ぜてはいけない組か確かめる。

    例: `a & b == 0` は `a & (b == 0)` と読み、`&` の右が括弧の無い `==` なのでエラー。
    `(a & b) == 0` は、`==` の左が括弧で包んだ式なので読む。

    Args:
        op (str): 二項演算子。
        left (_Term): 左の部分式。
        right (_Term): 右の部分式。

    Raises:
        LineError: 混ぜてはいけない組。
    """
    for child in (left.top, right.top):
        if child is None:
            continue
        if op in _COMPARISONS and child in _COMPARISONS:
            raise LineError(
                f"comparisons {child!r} and {op!r} are chained;"
                " C and Python read this differently (use parentheses)"
            )
        if (op in _COMPARISONS and child in _BITWISE) or (
            op in _BITWISE and child in _COMPARISONS
        ):
            raise LineError(
                f"{child!r} and {op!r} are mixed without parentheses;"
                " C and Python read this differently (use parentheses)"
            )


# --------------------------------------------------------------------------
# 計算（仕様 6.4、6.6）
# --------------------------------------------------------------------------

_SIMPLE = {
    "||": lambda x, y: int(bool(x) or bool(y)),
    "&&": lambda x, y: int(bool(x) and bool(y)),
    "|": lambda x, y: x | y,
    "^": lambda x, y: x ^ y,
    "&": lambda x, y: x & y,
    "==": lambda x, y: int(x == y),
    "!=": lambda x, y: int(x != y),
    "<": lambda x, y: int(x < y),
    "<=": lambda x, y: int(x <= y),
    ">": lambda x, y: int(x > y),
    ">=": lambda x, y: int(x >= y),
    "+": lambda x, y: x + y,
    "-": lambda x, y: x - y,
    "*": lambda x, y: x * y,
}


def _apply(op, left, right):
    """二項演算子で計算する。`&&`・`||` も、左右の両方を計算した後で呼ぶ（短絡しない）。

    Args:
        op (str): 演算子。
        left (Value): 左の値。
        right (Value): 右の値。

    Returns:
        Value: 結果（どちらかに印があれば、結果にも印）。

    Raises:
        LineError: 計算できない（印があれば UnsettledError）。
    """
    unsettled = left.unsettled or right.unsettled
    x, y = left.number, right.number
    if op in _SIMPLE:
        number = _SIMPLE[op](x, y)
    elif op in ("/", _MOD):
        number = _divide(op, x, y, unsettled)
    elif op == "<<":
        number = _shift_left(x, y, unsettled)
    else:
        number = _shift_right(x, y, unsettled)
    return _checked(Value(number, unsettled))


def _apply_unary(op, operand):
    """単項演算子で計算する。`~x` は `-x-1`、`!x` は 0 か 1。

    Args:
        op (str): 演算子。
        operand (Value): 値。

    Returns:
        Value: 結果。
    """
    x = operand.number
    number = {"-": -x, "+": x, "~": ~x, "!": int(not x)}[op]
    return _checked(Value(number, operand.unsettled))


def _divide(op, x, y, unsettled):
    """`/` と `MOD`。0 で割るのと、負の数が関わって割り切れないのはエラー。

    C は 0 の方へ切り捨て、Python は床なので、負の数で割り切れないと結果が分かれる。
    割り切れるとき（`-8/2`）と、正の数どうしは、どちらでも同じ結果。

    Args:
        op (str): `/` か `MOD`。
        x (int): 割られる数。
        y (int): 割る数。
        unsettled (bool): 印。

    Returns:
        int: 結果。

    Raises:
        LineError: 計算できない（印があれば UnsettledError）。
    """
    if y == 0:
        _fail("division by zero", unsettled)
    if (x < 0 or y < 0) and x % y != 0:
        _fail(
            f"{op} with a negative number that does not divide evenly"
            " (C and Python round differently)",
            unsettled,
        )
    return x // y if op == "/" else x % y


def _shift_left(x, y, unsettled):
    """`<<`。シフトの数は、計算する前に確かめる（`1<<(1<<40)` で止まらないように）。

    Args:
        x (int): 値。
        y (int): シフトの数。
        unsettled (bool): 印。

    Returns:
        int: 結果。

    Raises:
        LineError: シフトの数が負か、128 を超える。
    """
    if y < 0:
        _fail("shift by a negative count", unsettled)
    if y > _SHIFT_LIMIT:
        _fail(f"left shift by more than {_SHIFT_LIMIT}", unsettled)
    return x << y


def _shift_right(x, y, unsettled):
    """`>>`（Python と同じく、負の数は床）。大きな数でのシフトも読む（値は 0 か -1）。

    Args:
        x (int): 値。
        y (int): シフトの数。
        unsettled (bool): 印。

    Returns:
        int: 結果。

    Raises:
        LineError: シフトの数が負。
    """
    if y < 0:
        _fail("shift by a negative count", unsettled)
    return x >> y


def _checked(value):
    """途中の値が、符号を除いて 128 ビットに収まるか確かめる。

    Args:
        value (Value): 値。

    Returns:
        Value: そのままの値。

    Raises:
        LineError: 128 ビットを超える（印があれば UnsettledError）。
    """
    if abs(value.number).bit_length() > _VALUE_BITS:
        _fail(f"a value in the expression exceeds {_VALUE_BITS} bits", value.unsettled)
    return value


def _character_constant(token):
    """文字定数の値。右に詰める（`'AB'` は 0x4142）。

    Args:
        token (Token): 文字列のトークン。

    Returns:
        Value: 値。

    Raises:
        LineError: 4 字を超える。
    """
    if len(token.value) > _CHARACTER_LIMIT:
        raise LineError(
            f"character constant {token.text} has more than"
            f" {_CHARACTER_LIMIT} characters"
        )
    return Value(int.from_bytes(token.value, "big"))


def _fail(message, unsettled):
    """計算できないエラーを出す。

    Args:
        message (str): エラーメッセージ。
        unsettled (bool): 印の付いた値の計算なら True。

    Raises:
        UnsettledError: 印の付いた値の計算。
        LineError: 印の無い値の計算。
    """
    if unsettled:
        raise UnsettledError(message)
    raise LineError(message)


# --------------------------------------------------------------------------
# アドレスの数（仕様 8.4）
# --------------------------------------------------------------------------


def count_addresses(tokens, counts):
    """式の中のアドレスの数を数える（プログラムカウンター相対の欄に書けるかを決める）。

    値の代わりに数を持って、式と同じ順位で読む。

    * ラベルと `*` は 1、数と文字定数は 0。名前の数は `counts` が決める
    * 単項の `+` と括弧は数を変えず、単項の `-` は数の符号を変える
    * `a+b` は数を足し、`a-b` は引く
    * ほかの演算子は、相手の数がどちらも 0 なら 0。そうでなければ数えられない（None）
    * 数えられない部分式を含む式は、全体が数えられない

    例: `lab+(fin-top)*2` は 1、`fin-top+8` は 0、`lab*1` と `lab&~1` は None。

    Args:
        tokens (list[Token]): 式のトークン（構文は、前に計算したときに確かめてある）。
        counts (Callable[[str], int | None]): 名前と `*` の数を引く関数。

    Returns:
        int | None: アドレスの数。数えられなければ None。
    """
    return _Counter(tokens, 0, counts, False, False).expression().value


class _Counter(_Reader):
    """式の値の代わりに、アドレスの数を持って読む。"""

    def _primary(self):
        """値を 1 つ読み、その数にする。

        Returns:
            _Term: 読んだ値の数。
        """
        token = self._peek()
        if token.kind == OP and token.text == "(":
            return self._parenthesized()
        self.pos += 1
        if token.kind in (NAME, DOT, AT) or (token.kind == OP and token.text == HERE):
            return _Term(self.names(token.text))
        return _Term(0)

    def _calculate(self, function, *operands):
        """2 項と単項演算子で、数を組み合わせる。

        Args:
            function (Callable): 式の読み手が値の計算に使う関数（`_apply` か `_apply_unary`）。
            *operands: 演算子と、数。

        Returns:
            int | None: 組み合わせた数。
        """
        if function is _apply_unary:
            op, operand = operands
            if operand is None:
                return None
            return {"-": -operand, "+": operand}.get(op, None if operand else 0)
        op, left, right = operands
        if left is None or right is None:
            return None
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        return 0 if left == 0 and right == 0 else None
