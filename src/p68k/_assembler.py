#!/usr/bin/env python3

"""命令の字を、表でワードに組み立てる（アセンブラの核）。

逆アセンブラ（p68k._decoder と p68k._format）が出す字を、同じ表を逆に引いてワードにする。68k の事実は
持たない（命令の形、モードの書き方、値の表、サイズの長さ、規則は、すべて表から引く。
表の書式は docs/table-format.md）。

    assembler = Assembler(core)
    found = assembler.assemble(text, address)   # 組み立てられるワードの並びの集まり

字が表の書き方（行の `asm` と、モードの形の `syntax`）に当たる行と形を探し、欄の値を字から決めて
ワードを組み立てる。組み立てたワードは解釈器で読み直し、同じ行で同じ字に戻るものだけを答えにする。
字に出ない欄（値を問わない欄など）は 0 にする。

答えのうち、いちばん短いものがちょうど 1 つなら、それを決まった組み立て方にする（`encode`）。
命令の字を encode して元のワードに戻れば、その命令は組み直せる（`round_trip`）。
"""

import itertools
import re
import string
from dataclasses import dataclass, field

from p68k import _format as formatting
from p68k._decoder import EXTENSION, OPERAND, WORD_BITS, BytesMemory, split_operands

_WORD_BYTES = 2
_ADDRESS_BITS = 32
_REGISTER = re.compile(r"^([a-z]+?)([0-9]+)$")
# 差し込み口の字の決まり。値の欄は括弧とコンマをまたがない。モードの欄は括弧を含んでよい
_VALUE = r"[^,()\[\]{}]*?"
_ANY = r".+?"
_NAME = r"[a-z0-9]*?"
# モードの形の書式で、モードの Register の欄を差し込む口の名前（docs/table-format.md）
_REG = "reg"
# 字の中の数（Python の整数の書き方）。名前やレジスターの字の中の数字と、値の表の字（スケールの * の後ろ
# など）は数とみなさない。読み直した字と比べる前に、整形と同じ 16 進の書き方にそろえる
# 名前（ラベルなど）の字。名前と値の表にある字だけを数に置き換える
_SYMBOL = re.compile(r"(?<![0-9a-z_@])[a-z_][a-z0-9_@]*", re.IGNORECASE)
_NUMBER = re.compile(
    r"(?<![a-z0-9_.*])(-?)(0x[0-9a-f_]+|[0-9][0-9_]*)(?![0-9a-z_])", re.IGNORECASE
)
# ea の欄は、3 ビットの Mode と 3 ビットの Register（docs/table-format.md）
_MODE_BITS = 3
# 規則で続くワードの長さが変わる変位の行で、名前の後ろに書くサイズ指定の組の名前（欄の名前と重ならない）
_LENGTH = "_length"


class AssemblyError(Exception):
    """字をワードに組み立てられない。"""


def _pattern(template, group, tail=""):
    """書式を、差し込み口を名前付きの組にした正規表現にする。

    Args:
        template (str): str.format の書式。
        group (Callable[[str], str]): 差し込み口の名前から、その組の正規表現を返す。
        tail (str): 終わりに足す正規表現。

    Returns:
        re.Pattern: 字全体に当てる正規表現。
    """
    parts, seen = [], set()
    for text, name, _, _ in string.Formatter().parse(template):
        parts.append(re.escape(text))
        if name:
            if name in seen:
                parts.append(f"(?P={name})")
            else:
                seen |= {name}
                parts.append(f"(?P<{name}>{group(name)})")
    return re.compile("^" + "".join(parts) + tail + "$")


def _replace(pattern, text, func):
    """文字列の中の、正規表現に当たる所を置き換える。

    Args:
        pattern (re.Pattern): 正規表現。
        text (str): 文字列。
        func (Callable[[re.Match], str]): 当たった所から、置き換える文字列を返す。

    Returns:
        str: 置き換えた字。
    """
    parts, end = [], 0
    for m in pattern.finditer(text):
        parts += [text[end : m.start()], func(m)]
        end = m.end()
    return "".join(parts) + text[end:]


def _number(text):
    """数の字を読む（Python の整数の書き方。0x と _ と - を使える）。

    Args:
        text (str): 数の字。

    Returns:
        int: 数。

    Raises:
        AssemblyError: 数でない。
    """
    try:
        return int(text, 0)
    except (TypeError, ValueError):
        raise AssemblyError(f"not a number: {text!r}") from None


def _fits(value, bits):
    """`bits` 幅に入る値（2 の補数の負の値も受け付ける）を、符号の無い値にする。

    Args:
        value (int): 値。
        bits (int): 幅。

    Returns:
        int: 符号の無い値。

    Raises:
        AssemblyError: 幅に入らない。
    """
    if not -(1 << (bits - 1)) <= value < (1 << bits):
        raise AssemblyError(f"{value} does not fit in {bits} bits")
    return value & ((1 << bits) - 1)


def _difference(target, origin):
    """アドレスの差を、アドレスの幅の 2 の補数で見た値にする。

    Args:
        target (int): 飛び先。
        origin (int): 起点。

    Returns:
        int: 差（符号付き）。
    """
    half = 1 << (_ADDRESS_BITS - 1)
    return (target - origin + half) % (1 << _ADDRESS_BITS) - half


def _split_words(value, count):
    """数を、上のワードから `count` 個のワードに分ける。

    Args:
        value (int): 符号の無い数。
        count (int): ワードの数。

    Returns:
        list[int]: ワードの並び。
    """
    mask = (1 << WORD_BITS) - 1
    return [value >> (WORD_BITS * (count - 1 - i)) & mask for i in range(count)]


@dataclass
class _Choice:
    """モードの欄の 1 つの読み方（モード、形、形の欄の値）。

    Attributes:
        mode (str): モードの名前。
        register (int): Register の欄の値。
        form (dict): 形。
        texts (dict[str, str]): 形の欄の字。
            例: `{"disp": "16", "reg": "2"}`
        raw (dict[str, int]): 形のワードの中の欄の値。
            例: `{"reg": 2}`
        letters (dict[str, str]): 形の値の表の欄の字。
            例: `{"scale": "4"}`
        size (str | None): オペランドのサイズ指定。
    """

    mode: str
    register: int
    form: dict
    texts: dict
    raw: dict = field(default_factory=dict)
    letters: dict = field(default_factory=dict)
    size: str | None = None


class Assembler:
    """1 つのコアの表で、命令の字をワードに組み立てる。

    Attributes:
        core (Core): 読み直しに使うコア（組み立てに使う行とモードの形も、このコアのもの）。
        tables (dict): 表。
    """

    def __init__(self, core):
        """コアを決め、行の書式を正規表現にしておく。

        Args:
            core (Core): コア。
        """
        self.core = core
        self.tables = core.tables
        self._letters = {}
        for name, values in self.tables["encodings"].items():
            inverse = {}
            for value, letter in sorted(values.items()):
                inverse.setdefault(letter, []).append(value)
            self._letters[name] = inverse
        self._heads = []
        for row in core.rows:
            head, _, rest = row["asm"].partition(" ")
            templates = split_operands(rest)
            operands = [
                _pattern(t, lambda n, r=row: self._group(r["fields"], n))
                for t in templates
            ]
            tail = ""
            if head == row["name"] and any("rule" in f for f in row["fields"].values()):
                # 名前にサイズ指定が無く、規則で長さの変わる変位の行は、サイズ指定を書いてよい
                tail = rf"(?:\.(?P<{_LENGTH}>[a-z]+))?"
            self._heads.append((row, _pattern(head, lambda n: _NAME, tail), operands))
        self._form_patterns = {}
        self._loose = False

    def _fit(self, value, bits):
        """`bits` 幅に入る値を、符号の無い値にする（見積もりのときは、入らなくても下位を取る）。

        Args:
            value (int): 値。
            bits (int): 幅。

        Returns:
            int: 符号の無い値。

        Raises:
            AssemblyError: 幅に入らない（見積もりでないとき）。
        """
        if self._loose:
            return value & ((1 << bits) - 1)
        return _fits(value, bits)

    def lengths(self, text, address, symbols=None):
        """字を組み立てたときにありうる長さ（変位が届くかと、読み直しは見ない）。

        ソースを組み立てるとき、アドレスがまだ決まらないうちの長さの見積もりに使う。

        Args:
            text (str): 命令の字。
            address (int): 命令のアドレス（仮）。
            symbols (Mapping[str, int] | None): 名前と値（仮）。

        Returns:
            set[int]: バイト数。
        """
        self._loose = True
        try:
            return {
                len(d) for d in self._candidates(text, address, symbols, check=False)
            }
        finally:
            self._loose = False

    # ---- 入口 ----

    @staticmethod
    def normalize(text, symbols=None):
        """字の名前（ラベルなど）を数にし、空白と数の書き方を、整形の出す形にそろえる。

        Args:
            text (str): 命令の字。
            symbols (Mapping[str, int] | None): 名前と値。

        Returns:
            str: そろえた字。
        """
        if symbols:
            text = _replace(
                _SYMBOL, text, lambda m: str(symbols.get(m.group(0), m.group(0)))
            )

        def number(m):
            """数を整形と同じ書き方にする。"""
            value = int(m.group(2), 0)
            return formatting.MOTOROLA.number(-value if m.group(1) else value)

        return _replace(_NUMBER, " ".join(text.split()), number)

    def assemble(self, text, address, symbols=None):
        """字をワードに組み立てる。

        Args:
            text (str): 命令の字（逆アセンブラの出す形）。
            address (int): 命令のアドレス。
            symbols (Mapping[str, int] | None): 名前（ラベルなど）と値。

        Returns:
            set[bytes]: 組み立てられるワードの並び（どれも、読み直すと同じ行で同じ字になる）。
        """
        return set(self._candidates(text, address, symbols, check=True))

    def _candidates(self, text, address, symbols, check):
        """字を組み立てたワードの並びを並べる。

        Args:
            text (str): 命令の字。
            address (int): 命令のアドレス。
            symbols (Mapping[str, int] | None): 名前と値。
            check (bool): 読み直して同じ行で同じ字になるものだけにするなら True。

        Returns:
            set[bytes]: ワードの並び。
        """
        text = self.normalize(text, symbols)
        head, _, rest = text.partition(" ")
        operands = split_operands(rest)
        found = set()
        for row, pattern, templates in self._heads:
            m = pattern.match(head)
            if not m or len(templates) != len(operands):
                continue
            texts = {k: v for k, v in m.groupdict().items()}
            ok = True
            for template, operand in zip(templates, operands, strict=True):
                om = template.match(operand)
                if not om:
                    ok = False
                    break
                for name, value in om.groupdict().items():
                    if texts.setdefault(name, value) != value:
                        ok = False
                if not ok:
                    break
            if not ok:
                continue
            for data in self._row(row, texts, address):
                if not check or self._reads_back(data, address, text, row):
                    found |= {data}
        return found

    def encode(self, text, address, symbols=None, at_least=0):
        """字を、決まった 1 つのワードの並びに組み立てる（いちばん短いもの）。

        Args:
            text (str): 命令の字。
            address (int): 命令のアドレス。
            symbols (Mapping[str, int] | None): 名前（ラベルなど）と値。
            at_least (int): これより短いものは選ばない（ソースで長さを伸ばしていくときに使う）。

        Returns:
            bytes: ワードの並び。

        Raises:
            AssemblyError: 組み立てられないか、いちばん短いものが 2 つ以上ある。
        """
        found = {d for d in self.assemble(text, address, symbols) if len(d) >= at_least}
        if not found:
            raise AssemblyError(f"cannot assemble: {text!r}")
        shortest = min(len(d) for d in found)
        best = [d for d in found if len(d) == shortest]
        if len(best) > 1:
            raise AssemblyError(f"more than one shortest encoding: {text!r}")
        return best[0]

    def round_trip(self, instruction, data):
        """命令の字を組み立てると（encode）、元のワードに戻るか。

        Args:
            instruction (Instruction): 読んだ命令。
            data (bytes): 元のワード（命令の長さ分）。

        Returns:
            bool: 戻れば True。
        """
        try:
            return self.encode(
                formatting.text(instruction), instruction.address
            ) == bytes(data)
        except AssemblyError:
            return False

    def _reads_back(self, data, address, text, row):
        """組み立てたワードを読み直し、同じ行で同じ字になるかを見る。

        Args:
            data (bytes): 組み立てたワード。
            address (int): 命令のアドレス。
            text (str): 元の字。
            row (dict): 組み立てに使った行。

        Returns:
            bool: 同じなら True。
        """
        hits = self.core.matches(BytesMemory(data, address), address)
        return (
            len(hits) == 1
            and hits[0].row == row["id"]
            and hits[0].length == len(data)
            and formatting.text(hits[0]) == text
        )

    @staticmethod
    def _group(fields, name):
        """差し込み口の正規表現（モードの欄は括弧を含んでよい）。

        Args:
            fields (dict): 欄の設定。
            name (str): 差し込み口の名前。

        Returns:
            str: 正規表現。
        """
        spec = fields.get(name, {})
        if spec.get("kind") == "ea" or "as_mode" in spec:
            return _ANY
        return _VALUE

    # ---- 欄の値 ----

    def _codes(self, fields, texts):
        """値の表の欄、レジスターの欄、reserved の欄の値を、字から決める。

        値の表の字に値が 2 つ以上あるときと、字に出ない値の表の欄は、値ごとに分かれる。

        Args:
            fields (dict): 欄の設定。
            texts (dict[str, str]): 欄の字。

        Returns:
            list[tuple[dict, dict]]: （ワードの中の欄の値、値の表の欄の字）の並び。
                例: `[({"reg": 3, "kind": 6}, {"kind": "xx"})]`

        Raises:
            AssemblyError: 字が欄に合わない。
        """
        choices = [({}, {})]
        for name, spec in fields.items():
            kind, text = spec["kind"], texts.get(name)
            if kind == "reserved":
                choices = [({**r, name: spec["value"]}, s) for r, s in choices]
            elif kind == "encoding" and text is not None:
                values = self._letters[spec["encoding"]].get(text)
                if not values:
                    raise AssemblyError(
                        f"{text!r} is missing from the value table of {name}"
                    )
                choices = [
                    ({**r, name: v}, {**s, name: text})
                    for r, s in choices
                    for v in values
                ]
        for name, spec in fields.items():
            text = texts.get(name)
            if spec["kind"] != "register" or "as_mode" in spec or text is None:
                continue
            m = _REGISTER.match(text)
            if not m:
                raise AssemblyError(f"not a register: {text!r}")
            file, number = m.group(1), int(m.group(2))
            if "file" in spec:
                if spec["file"] != file:
                    raise AssemblyError(
                        f"{name} must be a register from {spec['file']}"
                    )
                choices = [({**r, name: number}, s) for r, s in choices]
                continue
            source = spec["file_from"]
            encoding = fields[source]["encoding"]
            values = self._letters[encoding].get(file, [])
            choices = [
                ({**r, name: number, source: v}, {**s, source: file})
                for r, s in choices
                for v in values
                if s.get(source, file) == file
            ]
        # 字に出ない値の表の欄。続くワードの長さを決める欄（size_from に名指しされる欄）は、表のどの値も
        # ありうる（読み直しで字が同じになるものが残る）。ほかは、字に出ない欄と同じく、いちばん小さい値
        sources = {s.get("size_from") for s in fields.values()}
        for name, spec in fields.items():
            if spec["kind"] != "encoding":
                continue
            table = sorted(self.tables["encodings"][spec["encoding"]].items())
            ways = table if name in sources else table[:1]
            choices = [
                (r, s) if name in s else ({**r, name: v}, {**s, name: letter})
                for r, s in choices
                for v, letter in ([(None, None)] if name in s else ways)
            ]
        return choices

    def _plain_number(self, spec, text, bits):
        """数の欄（unsigned、signed、immediate）の値を決める。

        Args:
            spec (dict): 欄の設定。
            text (str | None): 欄の字（無ければ None）。
            bits (int): 幅。

        Returns:
            int: 符号の無い値。

        Raises:
            AssemblyError: 字が無いか、幅に入らない。
        """
        if text is None:
            return 0  # 字に出ない欄
        value = _number(text)
        if (
            spec["kind"] == "unsigned"
            and "zero_means" in spec
            and value == spec["zero_means"]
        ):
            return 0
        return self._fit(value, bits)

    @staticmethod
    def _displacement(spec, text, origin):
        """変位の欄の、符号付きの値を決める。

        Args:
            spec (dict): 欄の設定。
            text (str | None): 字（base があれば飛び先、無ければ変位）。
            origin (int | None): 起点のアドレス（base が無ければ None）。

        Returns:
            int: 変位。

        Raises:
            AssemblyError: 字が無い。
        """
        if text is None:
            raise AssemblyError("missing displacement")
        value = _number(text)
        return value if origin is None else _difference(value, origin)

    def _length(self, spec, letters, operand, size):
        """続くワードの欄の、値の幅とワードの数。

        Args:
            spec (dict): 欄の設定。
            letters (dict[str, str]): 値の表の欄の字。
            operand (str | None): モードの形で、命令の側のオペランドのサイズ指定。
            size (str | None): 行の size キー。

        Returns:
            tuple[int, int]: 幅とワードの数。
                例: `(16, 1)`

        Raises:
            AssemblyError: 長さが決まらない。
        """
        if "bits" in spec:
            return spec["bits"], spec["words"]
        source = spec.get("size_from")
        if source == OPERAND:
            letter = operand
        elif source is not None:
            letter = letters.get(source)
        else:
            letter = size
        if letter is None or letter in self.tables["pending_sizes"]:
            raise AssemblyError("cannot decide the length of the extension words")
        return self.tables["sizes"][letter]

    def _continuation(self, spec, text, letters, operand, size, origin):
        """続くワードの欄をワードにする。

        Args:
            spec (dict): 欄の設定。
            text (str | None): 欄の字（無ければ None）。
            letters (dict[str, str]): 値の表の欄の字。
            operand (str | None): オペランドのサイズ指定（モードの形）。
            size (str | None): 行の size キー。
            origin (int): 変位の起点（base があるときに使う）。

        Returns:
            list[int]: ワードの並び。

        Raises:
            AssemblyError: 字が合わない。
        """
        bits, count = self._length(spec, letters, operand, size)
        if count == 0:
            if text:
                raise AssemblyError("text given for a field without extension words")
            return []
        if spec["kind"] == "displacement":
            value = self._fit(self._displacement(spec, text, origin), bits)
        else:
            value = self._plain_number(spec, text, bits)
        return _split_words(value, count)

    # ---- モード ----

    def _choices(self, spec, text, letters, row_size):
        """モードの欄の字に当たる、モードと形の読み方を並べる。

        Args:
            spec (dict): ea の欄か as_mode の欄の設定。
            text (str): オペランドの字。
            letters (dict[str, str]): 行の値の表の欄の字（サイズに使う）。
            row_size (str | None): 行の size キー。

        Returns:
            list[_Choice]: 読み方。
        """
        if spec["kind"] == "ea":
            entries = [
                e
                for e in spec["modes"]
                if "block" not in e or e["block"] in self.core.blocks
            ]
        else:
            entries = [{"mode": spec["as_mode"]}]
        found = []
        for entry in entries:
            mode = self.tables["modes"][entry["mode"]]
            if "size" in entry:
                size = entry["size"]
            elif "size_from" in spec:
                size = letters.get(spec["size_from"])
            else:
                size = row_size
            for i, form in enumerate(mode["forms"]):
                if form["block"] not in self.core.blocks:
                    continue
                key = (entry["mode"], i)
                if key not in self._form_patterns:
                    self._form_patterns[key] = _pattern(
                        form["syntax"],
                        lambda n, f=form: (
                            r"[0-9]+" if n == _REG else self._group(f["fields"], n)
                        ),
                    )
                m = self._form_patterns[key].match(text)
                if not m:
                    continue
                texts = m.groupdict()
                if mode["register"] is None:
                    # 書式に Register の欄が出ない形は、字に出ない欄と同じく 0 にする
                    register = int(texts.pop(_REG, "0"))
                    if register >= 1 << _MODE_BITS:
                        continue
                else:
                    register = mode["register"]
                try:
                    codes = self._codes(form["fields"], texts)
                except AssemblyError:
                    continue
                for raw, form_letters in codes:
                    found.append(
                        _Choice(
                            entry["mode"],
                            register,
                            form,
                            texts,
                            raw,
                            form_letters,
                            size,
                        )
                    )
        return found

    def _mode_value(self, spec, choice):
        """モードの欄の、ワードの中の値。

        Args:
            spec (dict): ea の欄か as_mode の欄の設定。
            choice (_Choice): 読み方。

        Returns:
            int: 値。
        """
        if spec["kind"] != "ea":
            return choice.register
        mode = self.tables["modes"][choice.mode]["mode"]
        if spec.get("order") == "register_mode":
            return choice.register << _MODE_BITS | mode
        return mode << _MODE_BITS | choice.register

    def _mode_words(self, choice, start):
        """モードの形のワード（形のワードと、続くワード）を組み立てる。

        Args:
            choice (_Choice): 読み方。
            start (int): 形の最初の語のアドレス（base が extension の変位の起点）。

        Returns:
            list[int]: ワードの並び。

        Raises:
            AssemblyError: 字が合わない。
        """
        form = choice.form
        raw = dict(choice.raw)
        for name, spec in form["fields"].items():
            kind = spec["kind"]
            if (
                name in raw
                or name in form["readers"]
                or kind in ("encoding", "reserved")
            ):
                continue
            width = self._width(form["words"], name)
            if width is None:
                continue
            text = choice.texts.get(name)
            if kind == "displacement":
                origin = start if spec.get("base") == EXTENSION else None
                raw[name] = self._fit(self._displacement(spec, text, origin), width)
            elif kind in ("unsigned", "signed", "immediate"):
                raw[name] = self._plain_number(spec, text, width)
        words = self._pattern_words(form["words"], raw)
        for name in form["readers"]:
            words += self._continuation(
                form["fields"][name],
                choice.texts.get(name),
                choice.letters,
                choice.size,
                None,
                start,
            )
        return words

    # ---- ワード ----

    @staticmethod
    def _width(patterns, name):
        """ワードの中の欄の幅。

        Args:
            patterns (list[dict]): ワードごとのマスクと値と欄の位置。
            name (str): 欄の名前。

        Returns:
            int | None: 幅。ワードの中に無ければ None。
        """
        for pattern in patterns:
            if name in pattern["fields"]:
                return pattern["fields"][name][1]
        return None

    @staticmethod
    def _pattern_words(patterns, raw):
        """固定のビットと欄の値から、ワードを組み立てる（固定のビットが優先）。

        Args:
            patterns (list[dict]): ワードごとのマスクと値と欄の位置。
            raw (dict[str, int]): 欄の値。

        Returns:
            list[int]: ワードの並び。

        Raises:
            AssemblyError: 欄の値が欄の幅に入らない。
        """
        words = []
        for pattern in patterns:
            word = pattern["value"]
            for name, (shift, width) in pattern["fields"].items():
                value = raw.get(name, 0)
                if not 0 <= value < 1 << width:
                    raise AssemblyError(f"value of {name} does not fit in its field")
                word |= value << shift & ~pattern["mask"]
            words.append(word)
        return words

    # ---- 行 ----

    def _row(self, row, texts, address):
        """1 つの行で組み立てる。

        Args:
            row (dict): 表の行。
            texts (dict[str, str]): 欄の字。
            address (int): 命令のアドレス。

        Returns:
            list[bytes]: 組み立てたワードの並び（読み直しの前）。
        """
        fields = row["fields"]
        try:
            codes = self._codes(fields, texts)
        except AssemblyError:
            return []
        modes = [n for n, s in fields.items() if s["kind"] == "ea" or "as_mode" in s]
        found = []
        for raw, letters in codes:
            options = [
                self._choices(fields[n], texts.get(n, ""), letters, row["size"])
                for n in modes
            ]
            for combo in itertools.product(*options):
                chosen = dict(zip(modes, combo, strict=True))
                try:
                    found += self._layouts(row, texts, raw, letters, chosen, address)
                except AssemblyError:
                    continue
        return found

    def _layouts(self, row, texts, raw, letters, chosen, address):
        """欄の値とモードの読み方から、ワードの並びを組み立てる。

        規則で続くワードの長さが変わる変位の欄があれば、規則の値ごとに分かれる。

        Args:
            row (dict): 表の行。
            texts (dict[str, str]): 欄の字。
            raw (dict[str, int]): 決めたワードの中の欄の値。
            letters (dict[str, str]): 値の表の欄の字。
            chosen (dict[str, _Choice]): モードの欄の読み方。
            address (int): 命令のアドレス。

        Returns:
            list[bytes]: ワードの並び。

        Raises:
            AssemblyError: 字が合わない。
        """
        fields = row["fields"]
        raw = dict(raw)
        letters = {**letters, **{n: c.mode for n, c in chosen.items()}}
        for name, choice in chosen.items():
            raw[name] = self._mode_value(fields[name], choice)
        # ワードの中の数とレジスターリスト。規則のある変位は、あとで分かれる
        ruled = []
        for name, spec in fields.items():
            kind = spec["kind"]
            if (
                name in raw
                or name in row["readers"]
                or kind in ("encoding", "reserved")
            ):
                continue
            width = self._width(row["words"], name)
            if width is None:
                continue
            text = texts.get(name)
            if kind == "register_list":
                raw[name] = self._mask(spec, text, width, letters)
            elif kind == "displacement":
                base = spec.get("base")
                origin = None if base is None else address + base
                disp = self._displacement(spec, text, origin)
                ruled.append(
                    (name, width, disp, self.core.rules.get(spec.get("rule"), {}))
                )
            elif kind in ("unsigned", "signed", "immediate"):
                raw[name] = self._plain_number(spec, text, width)
        # サイズ指定が無ければワードの中の変位だけ、あれば、規則の読み方の size がその字のものだけにする
        length = texts.get(_LENGTH)
        options = []
        for name, width, disp, rules in ruled:
            ways = []
            try:
                value = self._fit(disp, width)
                if length is None and (self._loose or value not in rules):
                    ways.append((name, value, []))
            except AssemblyError:
                pass
            for key, how in rules.items():
                if length is None or how["size"] != length:
                    continue
                bits = how["extension"]
                try:
                    count = -(-bits // WORD_BITS)
                    ways.append((name, key, _split_words(self._fit(disp, bits), count)))
                except AssemblyError:
                    continue
            options.append(ways)
        found = []
        for combo in itertools.product(*options):
            r = dict(raw)
            extra = []
            for name, value, words in combo:
                r[name] = value
                extra += words
            try:
                words = self._pattern_words(row["words"], r) + extra
                position = address + _WORD_BYTES * len(words)
                order = list(row["readers"]) + [
                    n for n in chosen if n not in row["readers"]
                ]
                for name in order:
                    more = self._read(
                        row, texts, letters, chosen, name, position, address
                    )
                    position += _WORD_BYTES * len(more)
                    words += more
            except AssemblyError:
                continue
            found.append(b"".join(w.to_bytes(_WORD_BYTES, "big") for w in words))
        return found

    def _read(self, row, texts, letters, chosen, name, position, address):
        """続くワードの欄（モードの欄を含む）のワードを組み立てる。

        Args:
            row (dict): 表の行。
            texts (dict[str, str]): 欄の字。
            letters (dict[str, str]): 値の表の欄の字。
            chosen (dict[str, _Choice]): モードの欄の読み方。
            name (str): 欄の名前。
            position (int): その欄の最初の語のアドレス。
            address (int): 命令のアドレス（行の変位の base の起点）。

        Returns:
            list[int]: ワードの並び。
        """
        if name in chosen:
            return self._mode_words(chosen[name], position)
        spec = row["fields"][name]
        base = spec.get("base")
        origin = None if base is None else address + base
        return self._continuation(
            spec, texts.get(name), letters, None, row["size"], origin
        )

    def _mask(self, spec, text, width, letters):
        """レジスターリストの字から、マスクを決める。

        Args:
            spec (dict): register_list の欄の設定。
            text (str | None): 並びの字。
            width (int): マスクの幅。
            letters (dict[str, str]): 値の表の欄とモードの欄の字（reverse_when に使う）。

        Returns:
            int: マスク。

        Raises:
            AssemblyError: 並びの字が読めない。
        """
        chosen = set()
        for part in (text or "").split("/"):
            if not part:
                continue
            first, _, last = part.partition("-")
            a, b = _REGISTER.match(first), _REGISTER.match(last or first)
            if not a or not b or a.group(1) != b.group(1):
                raise AssemblyError(f"cannot read register list: {text!r}")
            for n in range(int(a.group(2)), int(b.group(2)) + 1):
                chosen |= {f"{a.group(1)}{n}"}
        files = spec["files"]
        if not chosen <= set(files):
            raise AssemblyError(f"register not allowed in the list: {text!r}")
        reverse = "reverse_when" in spec and all(
            letters.get(n) in allowed for n, allowed in spec["reverse_when"].items()
        )
        order = list(reversed(files)) if reverse else files
        return sum(1 << (width - 1 - i) for i, f in enumerate(order) if f in chosen)
