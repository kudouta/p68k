#!/usr/bin/env python3

"""RAM の変数と構造体の並びから `equ` の行を作る例（docs/ram-variables.md）。

p68k には、数え値で名前を定義する疑似命令も、構造体の疑似命令も無い。並びは Python のデータとして
持ち、ここで `equ` の行を作って、`assemble_chunks` に先のチャンクとして渡す。オフセットと
大きさは、この関数が足し算する。

名前は `_` でつなぐ（`TASK_pos_y`）。p68k の名前の字は英字、数字、`_`、`@` で、`.` はサイズの
字の前に、`[` はメモリー間接の形に使うので、名前には入らない。

68000 は、ワードとロングワードを奇数のアドレスから読めない。ワードかロングワードの欄（それを含む構造体も）が奇数の
オフセットに来る並びは、黙って詰め物を入れずに ValueError にする。詰め物が要るなら、
`("pad", BYTE)` のような欄を自分で書く。
"""

# 欄の大きさ（バイト）
BYTE = 1
WORD = 2
LONG = 4


class Struct:
    """構造体の並び（欄の名前と、大きさか入れ子の構造体）。

    Attributes:
        name (str): 構造体の名前（作る名前の頭）。
        members (list[tuple[str, int | Struct]]): 欄の名前と、大きさか構造体の並び。
        offsets (dict[str, int]): 欄の名前（入れ子は `_` でつなぐ）から、頭からのオフセット。
        size (int): 1 つの大きさ（バイト）。
        aligned (bool): ワードかロングワードの欄を含むなら True（偶数のアドレスに置く要がある）。
    """

    def __init__(self, name, members):
        """欄を頭から並べ、オフセットと大きさを決める。

        Args:
            name (str): 構造体の名前。
            members (list[tuple[str, int | Struct]]): 欄の並び。
                例: `[("x", WORD), ("y", WORD)]`

        Raises:
            ValueError: ワードかロングワードの欄が奇数のオフセットに来るとき。
        """
        self.name = name
        self.members = list(members)
        self.offsets = {}
        self.aligned = False
        offset = 0
        for member, kind in self.members:
            needs_even = _needs_even(kind)
            if needs_even and offset % 2:
                raise ValueError(
                    f"{name}_{member} would be at the odd offset {offset};"
                    " add a BYTE member before it"
                )
            self.aligned = self.aligned or needs_even
            self.offsets[member] = offset
            if isinstance(kind, Struct):
                for inner, inner_offset in kind.offsets.items():
                    self.offsets[f"{member}_{inner}"] = offset + inner_offset
            offset += _size_of(kind)
        self.size = offset

    def equ(self, base=None, count=1):
        """`equ` の行を作る。

        いつも作る名前:
            `名前_size`      1 つの大きさ
            `名前_欄`        頭からのオフセット（入れ子は `名前_欄_欄`）

        base を渡したときに足す名前:
            `名前`           0 番目の頭のアドレス
            `名前_番号`      番号の頭のアドレス（`TASK_2`）
            `名前_count`     数
            `名前_end`       並びの後ろのアドレス

        Args:
            base (int | None): 並びを置くアドレス。None ならオフセットと大きさだけ。
            count (int): 並べる数。

        Returns:
            list[str]: `equ` の行。

        Raises:
            ValueError: ワードかロングワードを含む構造体の大きさが奇数で、2 つ以上並べるとき。
                並びの頭が奇数のアドレスのとき。
        """
        lines = [f"{self.name}_size equ {self.size}"]
        lines += [
            f"{self.name}_{member} equ {offset}"
            for member, offset in self.offsets.items()
        ]
        if base is None:
            return lines
        if self.aligned and base % 2:
            raise ValueError(f"{self.name} would start at the odd address {base:#x}")
        if self.aligned and self.size % 2 and count > 1:
            raise ValueError(
                f"{self.name}_1 would start at an odd address (the size is {self.size});"
                " add a BYTE member at the end"
            )
        lines.append(f"{self.name} equ {base:#x}")
        for index in range(count):
            lines.append(f"{self.name}_{index} equ {base + self.size * index:#x}")
        lines.append(f"{self.name}_count equ {count}")
        lines.append(f"{self.name}_end equ {base + self.size * count:#x}")
        return lines


def variables(base, items):
    """RAM の変数を、base から頭に並べて `equ` の行を作る。

    Args:
        base (int): 1 つ目の変数のアドレス。
        items (list[tuple[str, int | Struct]]): 変数の名前と、大きさか構造体の並び。
            例: `[("counter", LONG), ("flags", WORD)]`

    Returns:
        list[str]: `equ` の行（最後に、並びの後ろのアドレスの `ram_end`）。

    Raises:
        ValueError: ワードかロングワードの変数が奇数のアドレスに来るとき。
    """
    lines = []
    address = base
    for name, kind in items:
        if _needs_even(kind) and address % 2:
            raise ValueError(
                f"{name} would be at the odd address {address:#x}; add a BYTE before it"
            )
        lines.append(f"{name} equ {address:#x}")
        address += _size_of(kind)
    lines.append(f"ram_end equ {address:#x}")
    return lines


def _size_of(kind):
    """欄の大きさ（バイト）。

    Args:
        kind (int | Struct): 大きさか構造体。

    Returns:
        int: 大きさ。
    """
    if isinstance(kind, Struct):
        return kind.size
    return kind


def _needs_even(kind):
    """偶数のアドレスに置く要がある欄か。

    Args:
        kind (int | Struct): 大きさか構造体。

    Returns:
        bool: ワードかロングワードの欄、またはそれを含む構造体なら True。
    """
    if isinstance(kind, Struct):
        return kind.aligned
    return kind >= WORD
