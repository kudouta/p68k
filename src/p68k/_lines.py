#!/usr/bin/env python3

"""行に分ける段（エラーの段の 1 段目）と、ファイルの種類の見分け。

    チャンクの並び ──→ 書いた行の並び（識別子、行番号、書いた字）
                       ＋ ファイルの種類とコア（1 行目がヘッダー行なら逆アセンブル出力）

この段で見るエラー（読み飛ばす部分でも、end の後ろでもエラーにする）:

* チャンクの要素の中の行の終わりの字（1 つの要素に 2 行を入れた形）
* チャンクの頭のほかの BOM（コメントの中も）
* ヘッダー行の書き損じ（1 行目の、頭の空白を除くと `;!` で始まり、ヘッダー行の形に合わない行）と、
  2 行目より後ろの `;!p68k`（大小を問わない）
* ヘッダー行のコアと、`cpu` 引数の食い違い

エラーは、行の順に見て、最初のものを出す。
"""

import re
import unicodedata
from dataclasses import dataclass

from p68k._errors import SourceError

# 逆アセンブル出力（ヘッダー行のあるファイル）と、通常のソース（人が書くソース）
RECOVERY = "recovery"
WRITER = "writer"
BOM = "﻿"
# 行の終わり（Python の open() のテキストの既定の読み方と同じ。\f や U+2028 では分けない）
_LINE_END = re.compile(r"\r\n|\r|\n")
# 行の終わりの字（CRLF を CR より先に見る）
_LINE_ENDS = ("\r\n", "\r", "\n")
# ヘッダー行の形は 1 つだけ: `;!p68k`、スペースかタブを 1 つ以上、コアの名前、後ろはスペースとタブだけ。
# 逆アセンブラが書く行なので、狭くしておく
_HEADER = re.compile(r";!p68k[ \t]+([^ \t]+)[ \t]*")
_HEADER_START = ";!"
_HEADER_WORD = ";!p68k"
# 区分 Zs の字（ノーブレークスペース、全角の空白など。スペースも Zs）
_SPACE_CATEGORY = "Zs"


@dataclass(frozen=True)
class Line:
    """書いた 1 行。

    Attributes:
        source (str | None): チャンクの識別子（重なれば 2 つ目から `#2` を付けたもの）。
            `assemble` の行では None。
        number (int): チャンクの中の行番号（1 から）。
        text (str): 書いたとおりの字（行の終わりの字と、チャンクの頭の BOM は除く）。
    """

    source: str | None
    number: int
    text: str

    def place(self):
        """エラーの `related` に入れる、この行の位置。

        Returns:
            tuple[str | None, int, str]: (識別子, 行番号, 書いた字)。
        """
        return (self.source, self.number, self.text)

    def error(self, reason, related=()):
        """この行のエラーを作る。

        Args:
            reason (str): エラーメッセージ（英語）。
            related (Iterable[tuple]): もう一方の位置の並び。

        Returns:
            SourceError: 位置の付いたエラー。
        """
        return SourceError(reason, self.source, self.number, self.text, related)


@dataclass(frozen=True)
class Lines:
    """行に分けた結果。

    Attributes:
        lines (tuple[Line, ...]): 書いた行の並び（チャンクの順、行の順）。
        kind (str): `RECOVERY`（1 行目がヘッダー行）か `WRITER`。
        core (str | None): ヘッダー行のコアの名前。通常のソースでは None。
    """

    lines: tuple
    kind: str
    core: str | None


def split_text(text):
    """1 本のソースを行に分ける（行の終わりの字は外す）。

    行の終わりは LF、CRLF、CR だけ。最後の行は、改行が無くても読む。

    Args:
        text (str): ソース。

    Returns:
        list[str]: 行の並び。
            例: `"a\\r\\nb\\n"` なら `["a", "b"]`、`"a\\fb"` なら `["a\\fb"]`、`""` なら `[]`。
    """
    if not text:
        return []
    lines = _LINE_END.split(text)
    if lines[-1] == "":
        # 最後の行の終わりの後ろは、行ではない
        lines.pop()
    return lines


def numbered_sources(sources):
    """チャンクの識別子が重なれば、2 つ目から `#2`、`#3` を付ける。

    Args:
        sources (Iterable[str | None]): 識別子の並び。

    Returns:
        list[str | None]: 付けた識別子の並び。
            例: `["main", "lib", "main"]` なら `["main", "lib", "main#2"]`。
    """
    seen, numbered = {}, []
    for source in sources:
        seen[source] = seen.get(source, 0) + 1
        count = seen[source]
        numbered.append(source if count == 1 or source is None else f"{source}#{count}")
    return numbered


def read(chunks, cpu, cores):
    """チャンクを行に分け、この段のエラーを確かめ、ファイルの種類を決める。

    エラーは、行の順に見て、最初のものを出す（1 行の中では、行の終わりの字、BOM、ヘッダー行の順）。

    Args:
        chunks (Iterable[tuple[str | None, Sequence[str]]]): (識別子, 行の並び) の並び。
            識別子は、`#2` を付ける前のもの。行の並びの要素は 1 行（最後の行の終わりの字を
            1 つだけ外して読む。`readlines()` の結果をそのまま渡せる）。
            例: `[("main.asm", [" org 0x1000\\n", " dc.w 1\\n"])]`
        cpu (str | None): `cpu` 引数（渡されなければ None）。
        cores (Collection[str]): 知っているコアの名前。

    Returns:
        Lines: 書いた行の並び、ファイルの種類、ヘッダー行のコア。

    Raises:
        SourceError: この段のエラー（行の順で最初のもの）。
    """
    chunks = list(chunks)
    sources = numbered_sources(source for source, _ in chunks)
    lines, core = [], None
    for index, (source, (_, elements)) in enumerate(zip(sources, chunks, strict=True)):
        for number, element in enumerate(elements, 1):
            text = _without_line_end(element)
            if number == 1 and text.startswith(BOM):
                # BOM は、チャンクの頭の 1 字だけ読み飛ばす
                text = text[len(BOM) :]
            line = Line(source, number, text)
            _check_line_end(line)
            _check_bom(line)
            if index == 0 and number == 1:
                # ヘッダー行として効くのは、最初のチャンクの 1 行目だけ
                core = _header_core(line, cores)
                _check_cpu(line, core, cpu)
            else:
                _check_late_header(line)
            lines.append(line)
    return Lines(tuple(lines), RECOVERY if core else WRITER, core)


def header_line(core):
    """逆アセンブラが出力の 1 行目に書く、ヘッダー行。

    Args:
        core (str): コアの名前。

    Returns:
        str: ヘッダー行。例: `header_line("68030")` なら `";!p68k 68030"`。
    """
    return f"{_HEADER_WORD} {core}"


def _without_line_end(element):
    """チャンクの要素の、最後の行の終わりの字を 1 つだけ外す。

    Args:
        element (str): チャンクの要素。

    Returns:
        str: 外した字。`"lab:\\r\\n"` なら `"lab:"`、`"lab:\\n\\n"` なら `"lab:\\n"`（後でエラー）。
    """
    for end in _LINE_ENDS:
        if element.endswith(end):
            return element[: -len(end)]
    return element


def _check_line_end(line):
    """1 つの要素に 2 行を入れた形をエラーにする。

    Args:
        line (Line): 最後の行の終わりの字を外した行。

    Raises:
        SourceError: 行の中に行の終わりの字（CR か LF）がある。
    """
    if _LINE_END.search(line.text):
        raise line.error("a chunk line contains a line break (give one line per item)")


def _check_bom(line):
    """チャンクの頭のほかの BOM をエラーにする（コメントの中も）。

    Args:
        line (Line): 行。

    Raises:
        SourceError: BOM がある。
    """
    if BOM in line.text:
        raise line.error(
            "byte order mark (U+FEFF) is allowed only at the start of a chunk"
        )


def _header_core(line, cores):
    """1 行目がヘッダー行なら、そのコアの名前を返す。

    Args:
        line (Line): ソースの 1 行目（最初のチャンクの 1 行目）。
        cores (Collection[str]): 知っているコアの名前。

    Returns:
        str | None: ヘッダー行のコアの名前。ヘッダー行でなければ None（通常のソース）。

    Raises:
        SourceError: 頭の空白を除くと `;!` で始まるのに、ヘッダー行の形に合わない。
    """
    m = _HEADER.fullmatch(line.text)
    if m and m.group(1) in cores:
        return m.group(1)
    if _without_leading_blank(line.text).startswith(_HEADER_START):
        names = ", ".join(sorted(cores))
        raise line.error(
            f"malformed header line (write ';!p68k' at the line start, then a core: {names})"
        )
    return None


def _check_cpu(line, core, cpu):
    """ヘッダー行のコアと、`cpu` 引数の食い違いをエラーにする。

    Args:
        line (Line): ヘッダー行。
        core (str | None): ヘッダー行のコアの名前（ヘッダー行でなければ None）。
        cpu (str | None): `cpu` 引数。

    Raises:
        SourceError: 両方あって、違う。
    """
    if core is not None and cpu is not None and core != cpu:
        raise line.error(
            f"the header line names core {core}, but cpu={cpu!r} was given"
        )


def _check_late_header(line):
    """2 行目より後ろの `;!p68k`（大小を問わない）をエラーにする。

    ヘッダー行を書き損じたことに気付けるようにする。

    Args:
        line (Line): ソースの 1 行目でない行。

    Raises:
        SourceError: 頭の空白を除いた頭が `;!p68k`。
    """
    head = _without_leading_blank(line.text)[: len(_HEADER_WORD)]
    if head.lower() == _HEADER_WORD:
        raise line.error("a ';!p68k' header line is allowed only on the first line")


def _without_leading_blank(text):
    """行の頭の空白を除く。

    空白は、スペース、タブ、改ページ `\\f`、区分 Zs の字（ノーブレークスペース、全角の空白など）。
    ヘッダー行の中で使える空白（スペースとタブだけ）より広く取り、見えない字のせいでヘッダー行のつもりの
    行が黙って通常のソースとして読まれないようにする。

    Args:
        text (str): 行。

    Returns:
        str: 頭の空白を除いた行。
    """
    start = 0
    while start < len(text) and is_blank(text[start]):
        start += 1
    return text[start:]


def is_blank(ch):
    """トークンの外の空白の字か。

    Args:
        ch (str): 1 字。

    Returns:
        bool: スペース、タブ、`\\f`、区分 Zs の字なら True。
    """
    return ch in "\t\f" or unicodedata.category(ch) == _SPACE_CATEGORY
