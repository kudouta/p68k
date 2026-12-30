#!/usr/bin/env python3

"""入口から、命令の流れをたどる。

walk は、命令の `flow` と `targets` だけを見る。文字にした命令を読み戻さない。68k の事実も
持たない（読み方は渡された `decode` が決める）。

    result = walk(lambda a: core.decode(memory, a), [entry])

* `decode(address)` は、命令（`p68k._decoder.Instruction` と同じ `address`、`length`、`flow`、
  `targets` を持つもの）か、読めなければ None を返す
* `place(address)` は、飛び先を読める場所のアドレスに直す（ミラーや 24 ビットの形など）。
  読める場所の外なら None。無ければ飛び先をそのまま使う
* `follow(instruction)` は、流れのほかに、たどる入口を足す（「A6 に入れた戻り先」など）。
  無ければ足さない

たどる途中で読めないワードに当たったら、そこで止めて `unreadable` に残す。完全さは求めない
（足りない所は、人が config で補う）。
"""

from dataclasses import dataclass, field

# flow の種類ごとの、たどり方（flow の値は docs/table-format.md の「命令の表」）。
# 次の命令へ続くもの
_CONTINUES = frozenset({"next", "branch", "call", "call_indirect", "trap"})
# 飛び先をたどるもの
_FOLLOWS = frozenset({"jump", "branch", "call"})
# 飛び先が分からないもの
_UNRESOLVED = frozenset({"jump_indirect", "call_indirect"})
# 止まるもの
_STOPS = frozenset({"jump", "jump_indirect", "return"})


@dataclass
class WalkResult:
    """たどった結果。

    Attributes:
        instructions (dict[int, object]): たどった命令。アドレスから命令を引く。
            例: `{4096: <命令>, 4100: <命令>}`
        unreadable (list[int]): 命令としてたどったのに、読めなかったアドレス。
        unresolved (list[int]): 飛び先の分からない命令のアドレス。
        outside (list[tuple[int, int]]): 読める場所の外への飛び先（命令のアドレス、飛び先）。
            例: `[(4096, 16777216)]`
        overlaps (list[tuple[int, int]]): 命令の途中から始まる命令（前の命令、後の命令のアドレス）。
            命令の長さがずれて読んでいる目印。
            例: `[(4096, 4098)]`
    """

    instructions: dict = field(default_factory=dict)
    unreadable: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)
    outside: list = field(default_factory=list)
    overlaps: list = field(default_factory=list)

    def covered(self):
        """たどった命令のバイト数の合計。

        Returns:
            int: バイト数。
        """
        return sum(i.length for i in self.instructions.values())


def _same(address):
    """飛び先をそのまま返す。

    Args:
        address (int): 飛び先。

    Returns:
        int: 同じアドレス。
    """
    return address


def _nothing(instruction):
    """足す入口が無い。

    Args:
        instruction (object): 命令。

    Returns:
        tuple: 空。
    """
    return ()


def walk(decode, entries, place=None, follow=None):
    """入口からたどる。

    Args:
        decode (Callable[[int], object | None]): アドレスの命令を返す。読めなければ None。
        entries (Iterable[int]): 入口のアドレス。
        place (Callable[[int], int | None] | None): 飛び先を読める場所のアドレスに直す。
        follow (Callable[[object], Iterable[int]] | None): 命令から、たどる入口を足す。

    Returns:
        WalkResult: たどった結果。

    Raises:
        ValueError: 知らない `flow` の命令があった。
    """
    place = place or _same
    follow = follow or _nothing
    result = WalkResult()
    unreadable = set()
    todo = []

    def push(source, target):
        """飛び先をたどる予定に入れる。

        Args:
            source (int | None): 飛び先を持つ命令のアドレス。入口なら None。
            target (int): 飛び先。
        """
        placed = place(target)
        if placed is None:
            if source is not None:
                result.outside.append((source, target))
            return
        todo.append(placed)

    for entry in entries:
        push(None, entry)
    while todo:
        address = todo.pop()
        while address not in result.instructions and address not in unreadable:
            instruction = decode(address)
            if instruction is None:
                unreadable.update((address,))
                break
            result.instructions[address] = instruction
            kind = instruction.flow
            if kind not in _CONTINUES | _STOPS:
                raise ValueError(f"unknown flow: {kind}")
            if kind in _FOLLOWS:
                for target in instruction.targets:
                    push(address, target)
            if kind in _UNRESOLVED:
                result.unresolved.append(address)
            for target in follow(instruction):
                push(address, target)
            if kind in _STOPS:
                break
            address += instruction.length
    result.unreadable = sorted(unreadable)
    result.unresolved.sort()
    result.outside.sort()
    result.overlaps = _overlaps(result.instructions)
    return result


def _overlaps(instructions):
    """命令の途中から始まる命令を探す。

    Args:
        instructions (dict[int, object]): アドレスから命令を引く。

    Returns:
        list[tuple[int, int]]: （前の命令、途中から始まる命令）のアドレス。
            例: `[(4096, 4098)]`
    """
    found = []
    end, last = None, None
    for address in sorted(instructions):
        if end is not None and address < end:
            found.append((last, address))
        if end is None or address + instructions[address].length > end:
            end, last = address + instructions[address].length, address
    return found
