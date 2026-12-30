#!/usr/bin/env python3

"""名前（ラベルと、`equ`・`reg` の名前）と前方の参照（仕様 3.1、5.1、5.2、6.5、6.8）。

名前の表は、組み立ての段（仕様 3.9）に沿って使う:

    行の段（3 段目）    定義を、読む行の順に覚える（define_label など）。
                        名前にできない語、同じ名前の 2 度目の定義、定数の equ の値、
                        使う前に定義が要る reg の名前を、その行で確かめる。
                        式の名前は、定数だけの所なら constant_names、ほかの所なら field_names で引く。
                        field_names は、引いた名前を行ごとに覚えておく
    名前の段（4 段目）  check_names: 全部の行を読んだ後で、覚えた名前を行の順に確かめる
                        （定義の無い名前、式の中の reg の名前、
                        循環する equ、名前の連なりの深さ）
    回（6.8）           start_pass: そのパスの行のアドレスで、equ と欄の名前の値を引く（Pass）

名前は 2 つに分ける（仕様 6.8）。分け方は equ の行で、それより前の定義だけを見て決める:

    定数                数・文字定数と、前で定義した定数の equ だけでできた名前。
                        その行で値が決まる。前の行から引けば、印が付かない
    アドレスに依る名前  ラベルと、それ以外のすべての equ。値はパスごとに決まり、いつも印が付く

例:

            org 0x1000
    top:                        ラベル
    size    equ 4               定数
    last    equ top+size        アドレスに依る名前（ラベルを引く）
            dc.b fin-top        fin は後ろのラベル（前方参照）
    fin:

名前の値と印（仕様 6.5）:

    ラベル                       その行のアドレス。印が付く
    定数（前の行で定義）         その値。印が付かない
    定数（後ろの行で定義）       その値。印が付く（「前で定義した定数」でないので）
    アドレスに依る equ           右辺を、値すべてに印を付けて計算する（mark_all）。
                                 途中のパスで計算できなければ、仮の値 0。
                                 最後のパスでも計算できなければ、その equ の行のエラー
"""

from dataclasses import dataclass

from p68k._errors import LineError, SourceError, UnsettledError
from p68k._evaluator import FLOAT_WORDS, HERE, Value, count_addresses, evaluate
from p68k._tokenizer import marked_name_message

# --------------------------------------------------------------------------
# 名前にできない語（仕様 5.2）
# --------------------------------------------------------------------------

# 疑似命令の名前の一覧。最後の 3 つは、エラーメッセージで直し方を示すためだけの語
DIRECTIVES = (
    "org",
    "dc",
    "ds",
    "dcb",
    "balign",
    "even",
    "end",
    "cpu",
    "equ",
    "reg",
    "assert",
    "if",
    "elseif",
    "else",
    "endif",
    "ifdef",
    "ifndef",
    "elif",
    "align",
    "set",
)
# 演算子の名前
OPERATORS = ("mod",)

# --------------------------------------------------------------------------
# 名前の種類
# --------------------------------------------------------------------------

LABEL = "label"
EQU = "equ"
REG = "reg"

# 名前の連なりの深さの上限（仕様 6.6）。equ の右辺から equ の名前をたどる回数の合計で数える
_CHAIN_LIMIT = 100


def reserved_words(instructions=(), registers=(), aliases=()):
    """名前にできない語の表（仕様 5.2）。大小を問わないので、小文字で引く。

    命令とレジスターの名前と命令の別名は、選んだコアの表から、呼ぶ側が渡す。

    Args:
        instructions (Iterable[str]): 選んだコアの命令の名前。
        registers (Iterable[str]): 選んだコアのレジスターの名前。
        aliases (Iterable[str]): 選んだコアの命令の別名（先の命令がコアにあるもの）。

    Returns:
        dict[str, str]: 小文字の語から、何の名前か（エラーメッセージに入れる）。
            例: `{"org": "directive", "mod": "operator", ...}`
    """
    words = {}
    groups = (
        ("register name", registers),
        ("instruction name", instructions),
        ("instruction alias", aliases),
        ("operator", OPERATORS),
        ("directive", DIRECTIVES),
        ("floating-point value", FLOAT_WORDS),
    )
    for kind, names in groups:
        for name in names:
            words[name.lower()] = kind
    return words


@dataclass(frozen=True)
class Definition:
    """1 つの名前の定義。

    Attributes:
        name (str): 名前（大小を分ける）。
        kind (str): `LABEL`・`EQU`・`REG`。
        order (int): 定義した行の、読む行の中の順（チャンクをまたいで数える）。
        line (Line): 定義した行。
        tokens (tuple[Token, ...]): `equ` の右辺のトークン。ほかの種類では空。
        value (Value | None): 定数の `equ` の値。ほかは None。
    """

    name: str
    kind: str
    order: int
    line: object
    tokens: tuple = ()
    value: Value | None = None

    @property
    def constant(self):
        """定数か（値が行の段で決まっているか）。

        Returns:
            bool: 定数なら True。
        """
        return self.value is not None


# --------------------------------------------------------------------------
# 名前の表
# --------------------------------------------------------------------------


class Symbols:
    """組み立て 1 回分（1 つのソース）の名前の表。

    Attributes:
        reserved (dict[str, str]): 名前にできない語（`reserved_words`）。
        reg_names (frozenset[str]): `reg` の行が定義する名前すべて（読み飛ばす部分も）。行の段より
            前に、頭だけを読んで集めて渡す。`reg` の名前を定義の行より前で使うエラー（仕様 8.5）を、
            使った行で見つけるため。読み飛ばす部分だけで定義した名前は、行の段の後で直す
            （`settle_early`）。
        definitions (dict[str, Definition]): 名前から定義。
        lists (dict[str, tuple[str, ...]]): `reg` の名前から、組のレジスター。
        early (list[tuple[int, Line, str]]): 定義の行より前で使った `reg` の名前（行の順、行、
            名前）。行の段の後で確かめ直す。
        broken (dict[str, SourceError]): 右辺のエラーで定義できなかった `equ` の名前から、その行のエラー。
            後ろの定数だけの所（`if X`・`org X`）で引くと、続いて起きる「前で定義した定数でない」
            でなく、元のエラーを出すため。
        references (dict[int, tuple[Line, list[str]]]): 行の順から、その行と、行の段で欄と
            `equ` の右辺から引いた名前の並び（`*` も含む。書いた順）。
    """

    def __init__(self, reserved=None, reg_names=frozenset()):
        """空の表を作る。

        Args:
            reserved (dict[str, str] | None): 名前にできない語。None なら疑似命令と演算子だけ。
            reg_names (Iterable[str]): `reg` の行が定義する名前すべて（読み飛ばす部分も）。
        """
        self.reserved = reserved_words() if reserved is None else reserved
        self.reg_names = frozenset(reg_names)
        self.definitions = {}
        self.lists = {}
        self.early = []
        self.broken = {}
        self.references = {}

    # ----------------------------------------------------------------------
    # 行の段: 定義
    # ----------------------------------------------------------------------

    def define_label(self, name, order, line):
        """ラベルを定義する。値は、パスごとに決まるその行のアドレス。

        Args:
            name (str): 名前。
            order (int): 行の順。
            line (Line): 行。

        Raises:
            LineError: 名前にできない語か、2 度目の定義。
        """
        self._check_new(name)
        self.definitions[name] = Definition(name, LABEL, order, line)

    def define_reg(self, name, registers, order, line):
        """`reg` の名前を定義する。式の中では使えない（名前の段でエラー）。

        Args:
            name (str): 名前。
            registers (tuple[str, ...]): 組のレジスター。
            order (int): 行の順。
            line (Line): 行。

        Raises:
            LineError: 名前にできない語か、2 度目の定義。
        """
        self._check_new(name)
        self.definitions[name] = Definition(name, REG, order, line)
        self.lists[name] = registers

    def check_new(self, name):
        """新しく定義する名前を、定義する前に確かめる（行の中の左のエラーを先に出すため）。

        Args:
            name (str): 名前。

        Raises:
            LineError: 名前にできない語か、2 度目の定義。
        """
        self._check_new(name)

    def define_equ(self, name, tokens, order, line):
        """`equ` の名前を定義する。

        右辺は 2 度読む。1 度目は、値すべてに印を付けて最後まで読み、式の形と引いた名前を確かめる
        （引いた名前は名前の段のために覚える）。引いた名前が前で定義した定数だけなら定数なので、
        2 度目に計算する。計算のエラーは、この行のエラー（`X equ 1/0` は引いていなくてもエラー）。
        アドレスに依る名前の計算のエラーは、パスの中で判定する（`Y equ lab+1/0` は最後のパスのエラー）。

        Args:
            name (str): 名前。
            tokens (list[Token]): 右辺のトークン。
            order (int): 行の順。
            line (Line): 行。

        Raises:
            LineError: 名前にできない語、2 度目の定義、右辺の式のエラー、定数の計算のエラー。
        """
        self._check_new(name)
        try:
            names = self.field_names(order, line)
            evaluate(tokens, names, mark_all=True, read_through=True)
            value = None
            if self._only_constants(self.references[order][1], order):
                value = evaluate(tokens, self.constant_names(order))
        except LineError as error:
            self.broken[name] = error.located(line.source, line.number, line.text)
            raise
        self.definitions[name] = Definition(
            name, EQU, order, line, tuple(tokens), value
        )

    def _check_new(self, name):
        """新しく定義する名前を確かめる。

        Args:
            name (str): 名前。

        Raises:
            LineError: 名前にできない語か、2 度目の定義（もう一方の位置は 1 度目の行）。
        """
        kind = self.reserved.get(name.lower())
        if kind is not None:
            raise LineError(f"{name!r} is reserved ({kind}) and cannot be defined")
        first = self.definitions.get(name)
        if first is not None:
            raise LineError(
                f"{name!r} is already defined", related=[first.line.place()]
            )

    def _only_constants(self, names, order):
        """引いた名前が、前で定義した定数だけか（`*` があれば違う）。

        Args:
            names (list[str]): 引いた名前。
            order (int): 引いた行の順。

        Returns:
            bool: 前で定義した定数だけなら True。
        """
        for name in names:
            definition = self.definitions.get(name)
            if definition is None or not definition.constant:
                return False
            if definition.order >= order:
                return False
        return True

    # ----------------------------------------------------------------------
    # 行の段: 式の名前を引く
    # ----------------------------------------------------------------------

    def constant_names(self, order):
        """定数だけの所（`org`、`ds` の個数、条件など。仕様 6.8）の、名前と `*` の値を引く関数。

        前で定義した定数のほかは、まとめて「前で定義した定数でない」のエラー。

        Args:
            order (int): 引く行の順。

        Returns:
            Callable[[str], Value]: 値を引く関数。
        """

        def names(name):
            """名前の値を引く。

            Args:
                name (str): 名前か `*`。

            Returns:
                Value: 値（印は無い）。

            Raises:
                LineError: 前で定義した定数でない。
                SourceError: 右辺のエラーで定義できなかった `equ` の名前（その `equ` の行のエラー）。
            """
            if name in self.broken:
                raise self.broken[name]
            if name == HERE:
                raise LineError(
                    "the current address '*' is not a constant defined before this"
                    " line; to leave room, write ds.b with the count"
                )
            definition = self.definitions.get(name)
            if (
                definition is None
                or not definition.constant
                or definition.order >= order
            ):
                raise LineError(f"{name!r} is not a constant defined before this line")
            return definition.value

        return names

    def field_names(self, order, line):
        """定数だけの所でない所（欄、`dc` の値、`equ` の右辺など）の、行の段での値を引く関数。

        引いた名前を、行ごとに覚える（名前の段で確かめる）。前で定義した定数は、その値。
        ほかの名前と `*` は、値がまだ決まらないので、印の付いた 0。

        Args:
            order (int): 引く行の順。
            line (Line): 引く行。

        Returns:
            Callable[[str], Value]: 値を引く関数。
        """
        _, seen = self.references.setdefault(order, (line, []))

        def names(name):
            """名前の値を引き、引いた名前を覚える。

            Args:
                name (str): 名前か `*`。

            Returns:
                Value: 値。

            Raises:
                LineError: ローカルラベルか、定義の行より前で使った `reg` の名前。
            """
            _check_not_local(name)
            seen.append(name)
            definition = self.definitions.get(name)
            if definition is None and name in self.reg_names:
                self.early.append((order, line, name))
                raise LineError(_early_message(name))
            if definition is not None and definition.constant:
                return definition.value
            return Value(0, unsettled=True)

        return names

    def defined_list(self, name):
        """`reg` の並びに書いた組の名前の、前で定義した組のレジスター（仕様 8.5）。

        自分自身と、後ろで定義する組も、定義の無い名前（`g reg g/d0`）。

        Args:
            name (str): 名前。

        Returns:
            tuple[str, ...]: 組のレジスター。

        Raises:
            LineError: 前で定義した `reg` の名前でない。
        """
        definition = self.definitions.get(name)
        if definition is None:
            raise LineError(f"undefined name {name!r}")
        if definition.kind != REG:
            raise LineError(f"{name!r} is not a register list name")
        return self.lists[name]

    def list_names(self, order, line):
        """命令の並びの欄の、`reg` の名前を引く関数（仕様 8.5）。

        Args:
            order (int): 引く行の順。
            line (Line): 引く行。

        Returns:
            Callable[[str], tuple[str, ...] | None]: 名前から、前で定義した組のレジスター。
                `reg` の名前でなければ None（ほかの名前は、式として読む）。
        """

        def lists_of(name):
            """組の名前を引く。

            Args:
                name (str): 名前。

            Returns:
                tuple[str, ...] | None: 組のレジスター。`reg` の名前でなければ None。

            Raises:
                LineError: 定義の行より前で使った `reg` の名前。
            """
            definition = self.definitions.get(name)
            if definition is not None:
                return self.lists.get(name) if definition.kind == REG else None
            if name in self.reg_names:
                self.early.append((order, line, name))
                raise LineError(_early_message(name))
            return None

        return lists_of

    def settle_early(self, errors):
        """行の段の後で、定義の行より前で使った `reg` の名前を確かめ直す（仕様 8.5）。

        行の段では、どこかに `名前 reg` の行があれば（読み飛ばす部分も）、定義より前の使い方として
        エラーにした。読み飛ばす部分だけで定義した名前は、定義に数えないので、そのエラーを取り消し、
        名前の段の「定義の無い名前」にする。

        Args:
            errors (dict[int, SourceError]): 行の順から、行の段のエラー。取り消したものを除く。
        """
        for order, line, name in self.early:
            if name in self.definitions:
                continue
            error = errors.get(order)
            if error is not None and str(error).endswith(_early_message(name)):
                del errors[order]
                self.references.setdefault(order, (line, []))[1].append(name)

    # ----------------------------------------------------------------------
    # 名前の段
    # ----------------------------------------------------------------------

    def check_names(self):
        """名前の段（仕様 3.9 の 4 段目）。全部の行を読んだ後で、引いた名前を行の順に確かめる。

        1 つの行では、引いた名前を書いた順に確かめ、`equ` の行なら、続けて循環と連なりの深さを
        確かめる（仕様 6.8）。

        Raises:
            SourceError: 最初に見つかったエラー。
        """
        equs = {d.order: d for d in self.definitions.values() if d.kind == EQU}
        for order in sorted(self.references):
            line, names = self.references[order]
            for name in names:
                self._check_reference(name, order, line)
            definition = equs.get(order)
            if definition is not None and not definition.constant:
                self._check_chain(definition)

    def _check_reference(self, name, order, line):
        """引いた 1 つの名前を確かめる。

        Args:
            name (str): 名前か `*`。
            order (int): 引いた行の順。
            line (Line): 引いた行。

        Raises:
            SourceError: 定義の無い名前か、式の中の `reg` の名前。
        """
        if name == HERE:
            return
        definition = self.definitions.get(name)
        if definition is None:
            raise line.error(f"undefined name {name!r}")
        if definition.kind == REG:
            raise line.error(
                f"{name!r} is a register list name and cannot be used inside expressions"
            )

    def _check_chain(self, definition):
        """アドレスに依る `equ` の、循環と名前の連なりの深さを確かめる。

        循環に入る名前を引くだけの `equ`（`a equ b` と `b equ a` の後ろの `x equ a`）は、エラーに
        しない。エラーは循環の行で出す。

        Args:
            definition (Definition): `equ` の定義。

        Raises:
            SourceError: 循環か、連なりが深すぎる。
        """
        name = definition.name
        if self._on_cycle(name):
            raise definition.line.error(
                f"circular definition: {name!r} depends on itself"
            )
        if any(self._on_cycle(other) for other in self._reachable(name)):
            return
        if self._too_deep(name):
            raise definition.line.error(
                f"the chain of names from {name!r} is longer than {_CHAIN_LIMIT} steps"
            )

    def _next_equs(self, name):
        """アドレスに依る `equ` の右辺から引く、`equ` の名前（書いた順）。

        Args:
            name (str): 名前。

        Returns:
            list[str]: 右辺の `equ` の名前。アドレスに依る `equ` でなければ空。
        """
        definition = self.definitions[name]
        if definition.kind != EQU or definition.constant:
            return []
        _, names = self.references[definition.order]
        return [
            n
            for n in names
            if n in self.definitions and self.definitions[n].kind == EQU
        ]

    def _reachable(self, name):
        """`name` から `equ` を 1 回以上たどって届く名前（循環していても止まる）。

        Args:
            name (str): 名前。

        Returns:
            set[str]: 届く名前。
        """
        seen = set()
        stack = list(self._next_equs(name))
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen |= {current}
            stack.extend(self._next_equs(current))
        return seen

    def _on_cycle(self, name):
        """`name` が循環の上にあるか（たどると `name` に戻るか）。

        Args:
            name (str): 名前。

        Returns:
            bool: 循環の上にあれば True。
        """
        return name in self._reachable(name)

    def _too_deep(self, name):
        """`name` から `equ` をたどる回数の合計が、上限を超えるか。上限で打ち切る。

        `a1 equ a2`〜`a100 equ a101`、`a101 equ 1` なら、`a1` から 100 回で、上限を超えない。
        循環が無いと分かってから呼ぶ（循環があると止まらない）。

        Args:
            name (str): 名前。

        Returns:
            bool: 超えれば True。
        """
        count = 0
        stack = list(self._next_equs(name))
        while stack:
            current = stack.pop()
            count += 1
            if count > _CHAIN_LIMIT:
                return True
            stack.extend(self._next_equs(current))
        return False

    # ----------------------------------------------------------------------
    # パス
    # ----------------------------------------------------------------------

    def equs_to_calculate(self):
        """アドレスに依る `equ` を、計算する順に並べる。右辺で引く `equ` が、必ず先に来る。

        `x equ y`、`y equ z+1`、`z equ lab` なら、`z`、`y`、`x` の順。

        名前の段を通った後で呼ぶ（循環があると止まらない）。

        Returns:
            list[Definition]: `equ` の定義。
        """
        waiting = {
            d.name: d
            for d in self.definitions.values()
            if d.kind == EQU and not d.constant
        }
        ordered = []
        for start in list(waiting):
            stack = [start]
            while stack:
                before = [n for n in self._next_equs(stack[-1]) if n in waiting]
                if before:
                    stack.extend(before)
                    continue
                name = stack.pop()
                if name in waiting:
                    ordered.append(waiting.pop(name))
        return ordered

    def start_pass(self, addresses, final):
        """アセンブルの 1 パスの、名前の値を引くものを作る。

        Args:
            addresses (dict[int, int]): 行の順から、そのパスのその行の頭のアドレス。
            final (bool): 最後のパスか。

        Returns:
            Pass: そのパスの名前の値。
        """
        return Pass(self, addresses, final)


def _early_message(name):
    """定義の行より前で使った `reg` の名前の、エラーメッセージ。

    Args:
        name (str): 名前。

    Returns:
        str: エラーメッセージ。
    """
    return f"register list name {name!r} is used before its definition"


def _check_not_local(name):
    """ローカルラベル（`.loop`。仕様 5.3）と、頭が `@` の名前（`@loop`）をエラーにする。

    Args:
        name (str): 名前か `*`。

    Raises:
        LineError: 頭に `.` か `@` の付いた名前。
    """
    if name[0] in ".@":
        raise LineError(marked_name_message(name))


# --------------------------------------------------------------------------
# パスごとの名前の値
# --------------------------------------------------------------------------


class Pass:
    """アセンブルの 1 パスの、名前の値（仕様 6.8 の 1 回の 2 つ目の段）。

    名前の段を通った後で使う（定義の無い名前や循環は、もう無い）。アドレスに依る `equ` は、作った
    ときに、引かれる側から順に 1 度ずつ計算しておく。引くときに右辺をたどって計算すると、名前の
    連なりの分だけ関数の呼び出しが重なり、Python の再帰の上限に当たる。

    Attributes:
        symbols (Symbols): 名前の表。
        addresses (dict[int, int]): 行の順から、そのパスのその行の頭のアドレス。
        final (bool): 最後のパスか。
    """

    def __init__(self, symbols, addresses, final):
        """そのパスの名前の値を引くものを作る。

        Args:
            symbols (Symbols): 名前の表。
            addresses (dict[int, int]): 行の順から、行の頭のアドレス。
            final (bool): 最後のパスか。
        """
        self.symbols = symbols
        self.addresses = addresses
        self.final = final
        # equ の名前から、計算した値か、最後のパスのエラー（右辺で引いた equ のエラーも）
        self._equs = {}
        # equ の名前から、右辺のアドレスの数
        self._counts = {}
        # そのパスの値が仮の値の equ の名前（計算できなかったものと、仮の値を引いたもの）
        self._provisional = set()
        # 最後のパスで計算できない equ の、(行の順, その行のエラー)
        self._failed = []
        for definition in symbols.equs_to_calculate():
            self._equs[definition.name] = self._calculate(definition)
            self._counts[definition.name] = count_addresses(
                definition.tokens, self.address_count
            )

    def names(self, order):
        """`order` の行の式の、名前と `*` の値を引く関数。

        Args:
            order (int): 行の順。

        Returns:
            Callable[[str], Value]: 値を引く関数。
        """

        def names(name):
            """名前の値を引く。

            Args:
                name (str): 名前か `*`。

            Returns:
                Value: 値。

            Raises:
                SourceError: 最後のパスでも計算できない `equ` を引いた（その `equ` の行のエラー）。
            """
            if name == HERE:
                return Value(self.addresses[order], unsettled=True)
            return self._value(self.symbols.definitions[name], order)

        return names

    def provisional(self, name):
        """名前のそのパスの値が、仮の値か（仕様 6.5）。

        途中のパスで計算できなかった `equ`（仮の値 0）と、仮の値を引いて計算した `equ`。
        別の `equ` や演算を通っても、仮の印は消えない。

        Args:
            name (str): 名前か `*`。

        Returns:
            bool: 仮の値なら True。
        """
        return name in self._provisional

    def address_count(self, name):
        """名前と `*` の、アドレスの数（仕様 8.4。プログラムカウンター相対の欄に書けるかを決める）。

        ラベルと `*` は 1、定数は 0。アドレスに依る `equ` は、右辺の数。

        Args:
            name (str): 名前か `*`。

        Returns:
            int | None: アドレスの数。数えられなければ None。
        """
        if name == HERE:
            return 1
        definition = self.symbols.definitions[name]
        if definition.kind == LABEL:
            return 1
        if definition.constant:
            return 0
        return self._counts[name]

    def _value(self, definition, order):
        """名前の値。

        Args:
            definition (Definition): 名前の定義。
            order (int): 引いた行の順。

        Returns:
            Value: 値。

        Raises:
            SourceError: 最後のパスでも計算できない `equ`。
        """
        if definition.kind == LABEL:
            return Value(self.addresses[definition.order], unsettled=True)
        if definition.constant:
            if definition.order < order:
                return definition.value
            return Value(definition.value.number, unsettled=True)
        result = self._equs[definition.name]
        if isinstance(result, SourceError):
            raise result
        return result

    def _calculate(self, definition):
        """アドレスに依る `equ` の右辺を、値すべてに印を付けて計算する。

        途中のパスで計算できなければ、仮の値 0（印は付けたまま。仮の値として覚える）。仮の値を
        引いて計算した値も、仮の値として覚える。

        Args:
            definition (Definition): `equ` の定義。

        Returns:
            Value | SourceError: 値か、最後のパスでも計算できないエラー（その `equ` の行か、右辺で
                引いた、計算できない `equ` の行）。
        """
        names = self.names(definition.order)
        used = []

        def recorded(name):
            """名前の値を引き、引いた名前を覚える。

            Args:
                name (str): 名前か `*`。

            Returns:
                Value: 値。
            """
            used.append(name)
            return names(name)

        try:
            value = evaluate(definition.tokens, recorded, mark_all=True)
        except UnsettledError as error:
            if not self.final:
                self._provisional |= {definition.name}
                return Value(0, unsettled=True)
            failure = definition.line.error(str(error))
            self._failed.append((definition.order, failure))
            return failure
        except SourceError as error:
            return error
        if any(name in self._provisional for name in used):
            self._provisional |= {definition.name}
        return value

    def check_equs(self):
        """最後のパスで計算できない、アドレスに依る `equ` を調べる（引いていなくてもエラー。仕様 6.5）。

        計算できない `equ` が複数あれば、行の順で最初のもの。

        Raises:
            SourceError: 計算できない `equ` の行のエラー。
        """
        failed = self.failed_equs()
        if failed:
            raise failed[0][1]

    def failed_equs(self):
        """最後のパスで計算できない、アドレスに依る `equ` を並べる。

        ほかの `equ` が計算できないために計算できない `equ`（`X equ 1/(fin-fin)` の後ろの
        `Y equ X+5`）は、エラーの行にしない。

        Returns:
            list[tuple[int, SourceError]]: (行の順, その行のエラー) の並び（行の順）。
        """
        return sorted(self._failed, key=lambda failed: failed[0])
