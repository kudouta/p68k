#!/usr/bin/env python3

"""条件アセンブルと `end`（条件の段。仕様 3.9 の 2 段目、7.2〜7.4）。

1 行ずつ、その行を読むかどうかを決める（`step`）:

    READ          読む行（行の段へ渡す。空行とコメントも）
    CONDITION     条件の疑似命令の行（その行の開いた枝を採ったか）
    FALSE_BRANCH  読み飛ばす部分の行（偽の枝、親が読み飛ばす部分、どれかの枝を採った後ろの枝）
    END           効いた end
    AFTER_END     効いた end の後ろの行と、後ろのチャンクの行
    CPU           cpu の行（そのコアの名前。エラーのある cpu の行では None）

条件の疑似命令は、行の最初の語（ラベルがあればその後ろ。名前に使える字の続き）で見分ける。
読み飛ばす部分と end の後ろでも見分けて、形と構造（入れ子）は確かめる。式の中身は読まない。

枝の状態は、枠（`_Frame`）をスタックに積む:

    active         この枝を読むか
    taken          この if の連なりで、どれかの枝を採ったか（親が読まないなら初めから True。
                   そうすると後ろの elseif・else も採らない）
    else_seen      else を見たか
    parent_active  親が読むか

cpu の行（仕様 10 章）も、行の最初の語で見分ける（読み飛ばす部分と end の後ろでも）。1 つの
cpu の行のエラーは、次の順に確かめて、最初のものだけを出す:

    ラベル ──→ 形（コアの名前の語そのもの）──→ 置き場所 ──→ 2 回目 ──→ cpu 引数との食い違い
          ──→ 名前の確かめ直し

置き場所: if の中（どの枝でも）と、効いた end の後ろはエラー。cpu の行より前に置けるのは、空行、
コメント、equ の行、条件の疑似命令の行だけ（読む行だけを数える）。名前の確かめ直し: cpu の行より前で
定義した名前と ifdef で引いた名前（読む行だけ）が、新しいコアで名前にできない語ならエラー
（前のコアで名前にできない語は、もうその行のエラーなので除く）。エラーの無い cpu の行の後ろでは、
新しいコアの名前にできない語を使う。

エラーは見つけても止めずに、記録して先へ進む（`finish` で最初のものを出す）。エラーを出す順は
「並べる行」の順で（仕様 3.9）、endif の足りないエラーは開いた行に立つので、全部の行を見るまで
最初のエラーが決まらないため。エラーのあった条件の疑似命令も、入れ子の数え方は変えない
（`endif foo` も枠を閉じる）。
"""

from dataclasses import dataclass

from p68k._errors import LineError, SourceError
from p68k._evaluator import evaluate
from p68k._lines import is_blank
from p68k._tokenizer import marked_name_message, tokenize

# --------------------------------------------------------------------------
# 行の種類
# --------------------------------------------------------------------------

READ = "read"
CONDITION = "condition"
FALSE_BRANCH = "false branch"
END = "end"
AFTER_END = "after end"
CPU = "cpu"

# --------------------------------------------------------------------------
# 条件の疑似命令（仕様 7.2、7.3）
# --------------------------------------------------------------------------

# 疑似命令の働き
_OPEN = "open"  # 式を取って枝を開く
_OPEN_NAME = "open name"  # 1 語の名前を取って枝を開く
_ELSE_IF = "else if"
_ELSE = "else"
_ENDIF = "endif"
_UNAVAILABLE = "unavailable"  # エラーメッセージで直し方を示すためだけの語

_DIRECTIVES = {
    "if": _OPEN,
    "ifdef": _OPEN_NAME,
    "ifndef": _OPEN_NAME,
    "elseif": _ELSE_IF,
    "else": _ELSE,
    "endif": _ENDIF,
    "elif": _UNAVAILABLE,
}

# 名前を取る疑似命令のうち、「定義されていない」で採るもの
_IF_UNDEFINED = "ifndef"

_END = "end"
_CPU = "cpu"

# 名前を作る行の 2 つ目の語（ifdef の「定義されている」を数えるため）
_EQU = "equ"
_REG = "reg"
_DEFINING = (_EQU, _REG)

_NAME_START = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_"
_NAME_CHARS = _NAME_START + "0123456789@"
_LOCAL_MARKS = ".@"


@dataclass(frozen=True)
class Status:
    """1 行の扱い。

    Attributes:
        kind (str): 行の種類（`READ` など）。
        taken (bool | None): 条件の疑似命令の行で、その行の開いた枝を採ったか。
            endif と、条件の疑似命令でない行では None。
        core (str | None): エラーの無い cpu の行のコアの名前。ほかの行では None。
    """

    kind: str
    taken: bool | None = None
    core: str | None = None


@dataclass(frozen=True)
class _Head:
    """行の頭の語。

    Attributes:
        label (str | None): 行の頭のラベル（`名前:`。`.loop:`・`@loop:` も）。
        word (str | None): 最初の語（ラベルの後ろ。名前に使える字の続き）。
            頭の字が名前の頭の字でなければ None。
        end (int): 最初の語のすぐ後ろの位置。
    """

    label: str | None
    word: str | None
    end: int


@dataclass
class _Frame:
    """開いた if の枠。

    Attributes:
        word (str): 開いた疑似命令の名前（小文字）。
        order (int): 開いた行の順。
        line (Line): 開いた行。
        parent_active (bool): 親が読むか。
        active (bool): 今の枝を読むか。
        taken (bool): どれかの枝を採ったか。
        else_seen (bool): else を見たか。
    """

    word: str
    order: int
    line: object
    parent_active: bool
    active: bool
    taken: bool
    else_seen: bool = False


class Conditions:
    """条件の段。読む行の順に `step` を呼び、最後に `finish` を呼ぶ。

    Attributes:
        symbols (Symbols): 名前の表。条件の式で、前で定義した定数を引く（`constant_names`）。
        reserved (dict[str, str]): 名前にできない語（`ifdef` で引けばエラー）。エラーの無い cpu の
            行の後ろでは、そのコアのもの。
        cores (tuple[str, ...]): cpu の行に書けるコアの名前。
        cpu (str | None): `cpu` 引数（渡されなければ None）。
        reserved_for (Callable[[str], dict[str, str]] | None): コアの名前から、そのコアの名前に
            できない語。
    """

    def __init__(self, symbols, reserved, cores=(), cpu=None, reserved_for=None):
        """条件の段を始める。

        Args:
            symbols (Symbols): 名前の表。
            reserved (dict[str, str]): 名前にできない語。
            cores (Iterable[str]): cpu の行に書けるコアの名前。
            cpu (str | None): `cpu` 引数。
            reserved_for (Callable[[str], dict[str, str]] | None): コアの名前から、名前に
                できない語。
        """
        self.symbols = symbols
        self.reserved = reserved
        self.cores = tuple(sorted(cores))
        self.cpu = cpu
        self.reserved_for = reserved_for
        # 最初に見分けた cpu の行（エラーがあっても）
        self._cpu_line = None
        # cpu の行より前で、置けない読む行があったか
        self._placed_before_cpu = False
        # cpu の行より前で定義した名前と ifdef で引いた名前（行の順, 行, 名前, どうしたか）
        self._names_before_cpu = []
        self._stack = []
        # 読む行で、これまでに定義した名前（ifdef の「定義されている」）
        self._defined = set()
        # ifdef で引いた名前から、(ifdef の行, 開いた枠) の並び（後ろの定義を見つけるため）
        self._watched = {}
        # 効いた end の行。同じチャンクの残りは end の後ろ
        self._end_line = None
        # 効いた end の後ろのチャンクに来たか
        self._past_end_chunk = False
        # 最初のエラー（並べる行の順, エラー）
        self._first = None

    # ----------------------------------------------------------------------
    # 入り口
    # ----------------------------------------------------------------------

    def step(self, order, line):
        """1 行の扱いを決める。エラーは記録して進む。

        Args:
            order (int): 行の順（チャンクをまたいで数える）。
            line (Line): 行。

        Returns:
            Status: 行の扱い。
        """
        if line.number == 1 and order > 0:
            self._finish_chunk()
        head = _head(line.text)
        if self._past_end_chunk:
            if head is not None:
                self._fail(
                    order,
                    line.error(
                        "only blank lines and comments may follow 'end' in later chunks",
                        related=[self._end_line.place()],
                    ),
                )
            return Status(AFTER_END)
        word = head.word.lower() if head is not None and head.word else None
        if word == _CPU:
            return self._cpu(order, line, head)
        if self._end_line is not None:
            if self._stack and word in _DIRECTIVES:
                self._condition(order, line, head, word)
            return Status(AFTER_END)
        if word in _DIRECTIVES:
            return self._condition(order, line, head, word)
        if not self._active():
            return Status(FALSE_BRANCH)
        if word == _END:
            self._end_line = line
            return Status(END)
        self._note_definitions(order, line, head)
        if self._cpu_line is None and not _allowed_before_cpu(line.text, head):
            self._placed_before_cpu = True
        return Status(READ)

    def finish(self):
        """全部の行を見た後で、閉じない if を確かめ、最初のエラーを出す。

        Raises:
            SourceError: 条件の段の最初のエラー。
        """
        self._finish_chunk()
        if self._stack:
            frame = self._stack[0]
            self._fail(
                frame.order, frame.line.error(f"{frame.word!r} is not closed by endif")
            )
        if self._first is not None:
            raise self._first[1]

    # ----------------------------------------------------------------------
    # 条件の疑似命令
    # ----------------------------------------------------------------------

    def _condition(self, order, line, head, word):
        """条件の疑似命令の行を扱う。

        Args:
            order (int): 行の順。
            line (Line): 行。
            head (_Head): 行の頭。
            word (str): 疑似命令の名前（小文字）。

        Returns:
            Status: 行の扱い。
        """
        kind = _DIRECTIVES[word]
        operand = self._checked_form(order, line, head, word, kind)
        reading = self._active()
        if kind == _UNAVAILABLE:
            return self._status(None)
        if kind in (_OPEN, _OPEN_NAME):
            taken = False
            if reading and operand is not None:
                taken = self._decide(order, line, word, kind, operand)
            frame = _Frame(
                word,
                order,
                line,
                parent_active=reading,
                active=reading and taken,
                taken=taken or not reading,
            )
            self._stack.append(frame)
            if kind == _OPEN_NAME and reading and operand is not None:
                self._watched.setdefault(operand, []).append((line, frame))
            return self._status(frame.active)
        if not self._stack:
            self._fail(order, line.error(f"{word!r} without a matching if"))
            return self._status(None if kind == _ENDIF else False)
        frame = self._stack[-1]
        if kind == _ENDIF:
            self._stack.pop()
            return self._status(None)
        if frame.else_seen:
            if kind == _ELSE:
                self._fail(order, line.error("a second else in the same if"))
            else:
                self._fail(order, line.error(f"{word!r} after else"))
            return self._status(False)
        if kind == _ELSE_IF:
            if frame.taken:
                # どれかの枝を採った後ろ。式は読まない（親が読まない枠も taken は True）
                frame.active = False
            else:
                chosen = False
                if operand is not None:
                    chosen = self._decide(order, line, word, kind, operand)
                frame.active = frame.parent_active and chosen
                frame.taken = frame.active
            return self._status(frame.active)
        frame.else_seen = True
        frame.active = frame.parent_active and not frame.taken
        frame.taken = frame.taken or frame.active
        return self._status(frame.active)

    def _status(self, taken):
        """条件の疑似命令の行の扱い。効いた end の後ろなら、end の後ろの行。

        Args:
            taken (bool | None): 開いた枝を採ったか。

        Returns:
            Status: 行の扱い。
        """
        if self._end_line is not None:
            return Status(AFTER_END)
        return Status(CONDITION, taken)

    def _checked_form(self, order, line, head, word, kind):
        """条件の疑似命令の行の形を確かめる（読み飛ばす部分でも）。

        Args:
            order (int): 行の順。
            line (Line): 行。
            head (_Head): 行の頭。
            word (str): 疑似命令の名前（小文字）。
            kind (str): 疑似命令の働き。

        Returns:
            str | None: オペランドの字（コメントと前後の空白を除く。語を取らない疑似命令では空）。
                形が崩れていれば None。
        """
        try:
            return _form(line.text, head, word, kind)
        except LineError as error:
            self._fail(order, error.located(line.source, line.number, line.text))
            return None

    def _decide(self, order, line, word, kind, operand):
        """読む枝の、条件の疑似命令の真偽を決める。エラーは記録して偽にする。

        Args:
            order (int): 行の順。
            line (Line): 行。
            word (str): 疑似命令の名前（小文字）。
            kind (str): 疑似命令の働き。
            operand (str): オペランドの字。

        Returns:
            bool: 枝を採るなら True。
        """
        try:
            if kind == _OPEN_NAME:
                defined = self._is_defined(word, operand)
                if self._cpu_line is None:
                    self._names_before_cpu.append(
                        (order, line, operand, f"tested by {word}")
                    )
                return defined != (word == _IF_UNDEFINED)
            tokens = tokenize(line.text)
            value = evaluate(tokens[1:], self.symbols.constant_names(order))
            # 式の値が 0 でなければ真
            return value.number != 0
        except LineError as error:
            self._fail(order, error.located(line.source, line.number, line.text))
            return False
        except SourceError as error:
            # 右辺のエラーで定義できなかった equ を引いた。続いて起きたエラーでなく、元のエラーを出す
            self._fail(order, error)
            return False

    def _is_defined(self, word, name):
        """`ifdef` の名前が、その行より前の読む行で定義されているか。

        Args:
            word (str): 疑似命令の名前（小文字）。
            name (str): 名前。

        Returns:
            bool: 定義されていれば True。

        Raises:
            LineError: 名前にできない語か、ローカルラベルか、頭が `@` の名前。
        """
        if name[0] == "@":
            raise LineError(marked_name_message(name))
        if name[0] == ".":
            raise LineError(f"{word} cannot test the local label {name!r}")
        kind = self.reserved.get(name.lower())
        if kind is not None:
            raise LineError(f"{name!r} is reserved ({kind}) and is never defined")
        return name in self._defined

    # ----------------------------------------------------------------------
    # cpu の行（仕様 10 章）
    # ----------------------------------------------------------------------

    def _cpu(self, order, line, head):
        """cpu の行を扱う。エラーが無ければ、この後ろの名前にできない語をそのコアのものにする。

        Args:
            order (int): 行の順。
            line (Line): 行。
            head (_Head): 行の頭。

        Returns:
            Status: cpu の行（エラーが無ければ、そのコアの名前を持つ）。
        """
        first = self._cpu_line
        if first is None:
            self._cpu_line = line
        try:
            core = self._cpu_core(line, head, first)
            reserved = self._recheck_names(line, core)
        except SourceError as error:
            self._fail(order, error)
            return Status(CPU)
        self.reserved = reserved
        return Status(CPU, core=core)

    def _cpu_core(self, line, head, first):
        """cpu の行のラベル、形、置き場所、2 回目、`cpu` 引数との食い違いを確かめる。

        Args:
            line (Line): 行。
            head (_Head): 行の頭。
            first (Line | None): 前に見分けた cpu の行。

        Returns:
            str: コアの名前。

        Raises:
            SourceError: 最初のエラー。
        """
        if head.label is not None:
            raise line.error("a label cannot be put on the cpu line")
        after = line.text[head.end :]
        if after and not (is_blank(after[0]) or after[0] == ";"):
            raise line.error(f"'cpu' must be followed by a blank, not {after[0]!r}")
        operand = _strip_blanks(_without_comment(after))
        names = ", ".join(self.cores)
        if operand not in self.cores:
            shown = f"not {operand!r}" if operand else "and nothing else"
            raise line.error(f"the cpu line takes one core name ({names}), {shown}")
        if self._end_line is not None:
            raise line.error("the cpu line cannot come after 'end'")
        if self._stack:
            raise line.error(
                "the cpu line cannot be inside if (pass the chunks for each core instead)"
            )
        if self._placed_before_cpu:
            raise line.error(
                "only equ lines, conditional directives, blank lines and comments"
                " may come before the cpu line"
            )
        if first is not None:
            raise line.error("a second cpu line", related=[first.place()])
        if self.cpu is not None and operand != self.cpu:
            raise line.error(
                f"the cpu line names core {operand}, but cpu={self.cpu!r} was given"
            )
        return operand

    def _recheck_names(self, line, core):
        """cpu の行より前の名前を、新しいコアの名前にできない語で確かめ直す。

        前のコアで名前にできない語は、もうその行のエラーなので除く（コアが変わって名前に
        できなくなるものだけを出す）。並べる行はどれも cpu の行なので、前の行のものが先。

        Args:
            line (Line): cpu の行。
            core (str): 新しいコアの名前。

        Returns:
            dict[str, str]: 新しいコアの名前にできない語。

        Raises:
            SourceError: 名前にできなくなった名前（cpu の行と、名前の行を示す）。
        """
        reserved = (
            self.reserved if self.reserved_for is None else self.reserved_for(core)
        )
        for _, name_line, name, how in self._names_before_cpu:
            kind = reserved.get(name.lower())
            if kind is not None and name.lower() not in self.reserved:
                raise line.error(
                    f"{name!r} is reserved ({kind}) in core {core};"
                    f" it was {how} before the cpu line",
                    related=[name_line.place()],
                )
        return reserved

    # ----------------------------------------------------------------------
    # ifdef の後ろの定義
    # ----------------------------------------------------------------------

    def _note_definitions(self, order, line, head):
        """読む行の定義を数え、前の ifdef で引いた名前の定義なら確かめる。

        前の ifdef の後ろで定義するのはエラー（仕様 7.3）。ただし、その ifdef 自身が開いた
        かたまり（endif までの、どの枝の中でも）の中の定義はエラーにしない。

        Args:
            order (int): 行の順。
            line (Line): 行。
            head (_Head | None): 行の頭。
        """
        for name in _definitions(line.text, head):
            for ifd_line, frame in self._watched.get(name, ()):
                if not any(frame is open_frame for open_frame in self._stack):
                    self._fail(
                        order,
                        line.error(
                            f"{name!r} is defined after {frame.word} tested it",
                            related=[ifd_line.place()],
                        ),
                    )
                    break
            self._defined |= {name}
            if self._cpu_line is None:
                self._names_before_cpu.append((order, line, name, "defined"))

    # ----------------------------------------------------------------------
    # 小さな道具
    # ----------------------------------------------------------------------

    def _active(self):
        """今の行を読むか。

        Returns:
            bool: 読むなら True（効いた end の後ろは読まない）。
        """
        if self._end_line is not None:
            return False
        return not self._stack or self._stack[-1].active

    def _finish_chunk(self):
        """チャンクの終わり。効いた end があれば、そのチャンクで閉じない if はエラー。"""
        if self._end_line is None or self._past_end_chunk:
            return
        if self._stack:
            frame = self._stack[0]
            self._fail(
                frame.order,
                frame.line.error(
                    f"{frame.word!r} is not closed by endif in the chunk"
                    " that has 'end'; 'end' ends only its own chunk"
                ),
            )
            self._stack.clear()
        self._past_end_chunk = True

    def _fail(self, order, error):
        """エラーを記録する。並べる行が前のものを残す（同じなら先に見つけたもの）。

        Args:
            order (int): 並べる行の順。
            error (SourceError): エラー。
        """
        if self._first is None or order < self._first[0]:
            self._first = (order, error)


# --------------------------------------------------------------------------
# 行の頭を読む
# --------------------------------------------------------------------------


def _head(text):
    """行の頭のラベルと最初の語を読む。

    例: `x: endif` は (x, endif)、`  if 1` は (None, if)、`.loop: dc.b 1` は (.loop, dc)、
    `x::endif` と `(endif)` は語が無い、`else:` はラベルだけ。

    Args:
        text (str): 行。

    Returns:
        _Head | None: 行の頭。空行とコメントの行なら None。
    """
    pos = _skip_blanks(text, 0)
    if pos == len(text) or text[pos] in ";*":
        return None
    label = None
    name_end = _word_end(text, pos)
    if name_end is not None and name_end < len(text) and text[name_end] == ":":
        label = text[pos:name_end]
        pos = _skip_blanks(text, name_end + 1)
        name_end = _word_end(text, pos)
    if name_end is None or text[pos] in _LOCAL_MARKS:
        return _Head(label, None, pos)
    if name_end < len(text) and text[name_end] == ":":
        return _Head(label, None, pos)
    return _Head(label, text[pos:name_end], name_end)


def _word_end(text, pos):
    """`pos` から始まる名前（`.loop`・`@loop` の形も）の終わり。

    Args:
        text (str): 行。
        pos (int): 始まり。

    Returns:
        int | None: 名前のすぐ後ろの位置。名前で始まらなければ None。
    """
    start = pos
    if pos < len(text) and text[pos] in _LOCAL_MARKS:
        start = pos + 1
    if start >= len(text) or text[start] not in _NAME_START:
        return None
    end = start + 1
    while end < len(text) and text[end] in _NAME_CHARS:
        end += 1
    return end


def _skip_blanks(text, pos):
    """空白を飛ばす。

    Args:
        text (str): 行。
        pos (int): 始まり。

    Returns:
        int: 空白でない最初の位置。
    """
    while pos < len(text) and is_blank(text[pos]):
        pos += 1
    return pos


def _form(text, head, word, kind):
    """条件の疑似命令の行の形を確かめる（仕様 7.2）。ラベルのエラーを、形のエラーより先に出す。

    Args:
        text (str): 行。
        head (_Head): 行の頭。
        word (str): 疑似命令の名前（小文字）。
        kind (str): 疑似命令の働き。

    Returns:
        str: オペランドの字（コメントと前後の空白を除く）。

    Raises:
        LineError: 形のエラー。
    """
    if head.label is not None:
        raise LineError(f"a label cannot be put on a conditional line ({word})")
    if kind == _UNAVAILABLE:
        raise LineError("'elif' is not available: write 'elseif' for else-if")
    after = text[head.end :]
    if after and not (is_blank(after[0]) or after[0] == ";"):
        raise LineError(f"{word!r} must be followed by a blank, not {after[0]!r}")
    operand = _strip_blanks(_without_comment(after))
    if kind in (_ELSE, _ENDIF):
        if operand:
            raise LineError(f"unexpected {operand!r} after {word!r}")
    elif kind == _OPEN_NAME:
        if not operand:
            raise LineError(f"{word!r} needs a name")
        if _word_end(operand, 0) != len(operand):
            raise LineError(f"{word!r} takes one name, not {operand!r}")
    elif not operand or operand == "\\":
        raise LineError(f"the expression is missing after {word!r}")
    return operand


def _without_comment(text):
    """`;` から後ろのコメントを除く（文字列の中の `;` は除かない。仕様 3.2）。

    Args:
        text (str): 行の一部。

    Returns:
        str: コメントを除いた字。
    """
    quote = None
    pos = 0
    while pos < len(text):
        ch = text[pos]
        if quote is not None:
            if ch == "\\":
                pos += 1
            elif ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == ";":
            return text[:pos]
        pos += 1
    return text


def _strip_blanks(text):
    """前後の空白（仕様 3.3 の空白だけ）を除く。

    Args:
        text (str): 字。

    Returns:
        str: 前後の空白を除いた字。
    """
    start = _skip_blanks(text, 0)
    end = len(text)
    while end > start and is_blank(text[end - 1]):
        end -= 1
    return text[start:end]


def _allowed_before_cpu(text, head):
    """読む行が、cpu の行より前に置ける行か（空行、コメント、equ の行。仕様 10 章）。

    条件の疑似命令の行は、ここに来る前に扱う。

    Args:
        text (str): 行。
        head (_Head | None): 行の頭。

    Returns:
        bool: 置けるなら True。
    """
    if head is None:
        return True
    if head.label is not None or head.word is None:
        return False
    pos = _skip_blanks(text, head.end)
    second_end = _word_end(text, pos)
    return (
        pos > head.end
        and second_end is not None
        and text[pos:second_end].lower() == _EQU
    )


def _definitions(text, head):
    """行が定義する名前（ラベル、`equ`・`reg` の名前）。ifdef の数え方のための、頭だけの読み方。

    例: `lab: dc.b 1` は lab、`size equ 4` は size、`saved reg d0` は saved。

    Args:
        text (str): 行。
        head (_Head | None): 行の頭。

    Returns:
        list[str]: 定義する名前。
    """
    if head is None:
        return []
    if head.label is not None:
        if head.label[0] in _LOCAL_MARKS:
            return []
        return [head.label]
    if head.word is None or _second_word(text, head) not in _DEFINING:
        return []
    return [head.word]


def _second_word(text, head):
    """行の頭の語の後ろに、空白を挟んで続く語（小文字）。

    Args:
        text (str): 行。
        head (_Head): 行の頭（語のあるもの）。

    Returns:
        str | None: 語。空白が無いか、名前で始まらなければ None。
    """
    pos = _skip_blanks(text, head.end)
    if pos == head.end:
        return None
    end = _word_end(text, pos)
    if end is None:
        return None
    return text[pos:end].lower()


def register_list_names(texts):
    """`reg` の行が定義する名前（読み飛ばす部分も。頭だけの読み方。仕様 8.5）。

    行の段で、`reg` の名前を定義の行より前で使った形を、使った行で見つけるため。ラベルか `equ` の
    行でも定義する名前は除く（その名前は、使った所で式として読む）。

    例: `saved reg d0-d7` は saved。

    Args:
        texts (Iterable[str]): 行。

    Returns:
        frozenset[str]: 名前。
    """
    registers, others = set(), set()
    for text in texts:
        head = _head(text)
        names = _definitions(text, head)
        if names and head.label is None and _second_word(text, head) == _REG:
            registers |= set(names)
        else:
            others |= set(names)
    return frozenset(registers - others)
