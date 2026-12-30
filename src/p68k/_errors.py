#!/usr/bin/env python3

"""ソースのエラー。

エラーは 2 つの形で運ぶ:

    LineError     行を読む所の中で起きたエラー。まだ位置が付いていない
       ↓          行を読む所（1 行ずつ回す所）が捕まえて、その行の位置を付ける
    SourceError   使う人に届くエラー。位置（識別子、行番号、書いた行）と、もう一方の位置を持つ

LineError のうち、未確定の印の付いた値で計算できなかったものは UnsettledError にする。
途中のパスではエラーにせず、仮の値 0 で進むため（最後のパスでもそうならエラー）。

SourceError の文は、頭に位置を付ける:

    main.asm line 5: undefined name 'undef'      識別子があるとき
    line 5: undefined name 'undef'               識別子の無い assemble のエラー
    label addresses keep changing                行の決まらないエラー
"""


class LineError(Exception):
    """行を読む所の中で起きた、まだ位置の付いていないエラー。

    行を読む所が捕まえて、`SourceError` に直す（`located`）。

    Attributes:
        related (tuple[tuple[str | None, int, str], ...]): もう一方の位置の並び
            （同じ名前の 2 度目の定義なら、1 度目の行）。1 か所のエラーなら `()`。
    """

    def __init__(self, reason, related=()):
        """エラーを作る。

        Args:
            reason (str): エラーメッセージ（英語）。
            related (Iterable[tuple[str | None, int, str]]): もう一方の位置の並び。
        """
        self.related = tuple(tuple(place) for place in related)
        super().__init__(reason)

    def located(self, source, line, text):
        """このエラーに、行の位置を付ける。

        Args:
            source (str | None): 識別子。
            line (int): 行番号。
            text (str): 書いた行そのまま。

        Returns:
            SourceError: 位置の付いたエラー。
        """
        return SourceError(
            str(self), source=source, line=line, text=text, related=self.related
        )


class UnsettledError(LineError):
    """未確定の印の付いた値（ラベルなど）で、計算ができなかったエラー（0 で割るなど）。

    印の付いた値はパスを重ねると変わるので、途中のパスでは、計算できない所を仮の値 0 にして進む。
    最後のパスでもこのエラーなら、ふつうのエラーとして出す（仕様 6.5）。
    """


class SourceError(Exception):
    """ソースを組み立てられない。

    Attributes:
        source (str | None): エラーの行の識別子（`assemble` のエラーでは None）。
        line (int | None): エラーの行の行番号（チャンクごとに 1 から）。行の決まらないエラーでは None。
        text (str | None): エラーの行の、書いたとおりの字（行の終わりの字は除く）。
        related (tuple[tuple[str | None, int, str], ...]): もう一方の位置の
            (source, line, text) の並び。1 か所のエラーなら `()`。
            例: `((None, 3, "lab:"),)`
    """

    def __init__(self, reason, source=None, line=None, text=None, related=()):
        """エラーを作る。

        Args:
            reason (str): 位置を付ける前のエラーメッセージ（英語）。
                例: `"undefined name 'undef'"`
            source (str | None): 識別子。
            line (int | None): 行番号。
            text (str | None): 書いた行そのまま。
            related (Iterable[tuple[str | None, int, str]]): もう一方の位置の並び。
        """
        self.source = source
        self.line = line
        self.text = text
        # 例外の属性なので、書き換えられない形（タプルのタプル）にする
        self.related = tuple(tuple(place) for place in related)
        super().__init__(_with_place(reason, source, line))


def _with_place(reason, source, line):
    """エラーメッセージの頭に位置を付ける。

    Args:
        reason (str): エラーメッセージ。
        source (str | None): 識別子。
        line (int | None): 行番号。

    Returns:
        str: `"main.asm line 5: …"`、`"line 5: …"`、行番号が無ければエラーメッセージのまま。
    """
    if line is None:
        return reason
    if source is None:
        return f"line {line}: {reason}"
    return f"{source} line {line}: {reason}"
