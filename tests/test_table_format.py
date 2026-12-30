"""表の書式の文書（docs/table-format.md）の例が、書式どおりに書けていることの検査。

文書の yaml の例のうち、命令の行（name と words を持つ行の並び）、ワードの型（word_types）、
アドレッシングモードの形（forms を持つモード）として読めるものについて確かめる。

* ワードのビットの並びが、固定のビット（0 と 1 だけの語）と「名前:幅」の語でできていて、幅の合計が 16
* ワードの型を引いたワードは、fix と rename を当てたうえで同じ決まりを満たす。fix の幅は欄の幅と同じ
* ワードに出てくる欄が、fields（ワードの型の fields を含む）に書かれている（fields を「{...}」で省いた行は除く）
* asm、name、syntax の差し込み口（str.format の書式）が、欄を指している
* when、reverse_when、file_from、size_from、reads が、欄を指している
* 続くワードを読む欄が 2 つ以上ある行には reads があり、その欄をすべて並べている
* 欄の種類が、文書の「欄の種類」の表にある
* register の欄の as_mode が、Register が番号のモードを指し、file と file_from を持たない
* register の欄の indirect が true で、as_mode と一緒に書かれず、access が addr でない
* address が true で、モードの形の signed か unsigned の欄にだけある
* modes の項目のキーが mode、when、block、size だけで、size が字
* equal_fields と unequal_fields が、同じ幅の 2 つの欄を指し、1 つの行に両方は無い

68k の事実は持たない。例はすべて架空。
"""

import re
import string
from pathlib import Path

import pytest
import yaml

DOC = Path(__file__).resolve().parents[1] / "docs" / "table-format.md"
BLOCK = re.compile(r"```yaml\n(.*?)```", re.DOTALL)
FIELD = re.compile(r"^([a-z_][a-z0-9_]*):([1-9][0-9]*)$")
FIXED = re.compile(r"^[01]+$")
KIND_ROW = re.compile(r"^\| `([a-z_]+)` \|", re.MULTILINE)
NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
ACCESS = {"r", "w", "rw", "addr"}
MODE_ENTRY_KEYS = {"mode", "when", "block", "size"}
READERS = {
    "immediate",
    "displacement",
    "signed",
    "unsigned",
}  # 続くワードを読むことのある種類


def blocks():
    """書式の文書の yaml の例を、読めるものだけ読む。

    Returns:
        list: 読めた例（行の一部だけを見せる例は除く）。
    """
    found = []
    for block in BLOCK.findall(DOC.read_text(encoding="utf-8")):
        try:
            found.append(yaml.safe_load(block))
        except yaml.YAMLError:
            continue  # 行の一部だけを見せる例
    return found


def instruction_rows():
    """例のうち、命令の行（name と words を持つもの）を集める。

    Returns:
        list[dict]: 命令の行。
    """
    return [
        r
        for data in blocks()
        if isinstance(data, list)
        for r in data
        if isinstance(r, dict) and "name" in r and "words" in r
    ]


def word_types():
    """例のワードの型を集める。

    Returns:
        dict[str, dict]: ワードの型の名前と中身。
    """
    types = {}
    for data in blocks():
        if isinstance(data, dict) and "word_types" in data:
            types |= data["word_types"]
    return types


def mode_table():
    """例のアドレッシングモード（forms を持つもの）を集める。

    Returns:
        dict[str, dict]: モードの名前と中身。
    """
    return {
        name: mode
        for data in blocks()
        if isinstance(data, dict)
        for name, mode in data.items()
        if isinstance(mode, dict) and "forms" in mode
    }


def reads_words(spec):
    """as_mode の欄が、続くワードを読むか（指すモードの形のどれかが、続くワードを読むとき）。

    Args:
        spec (dict): register の欄の設定。

    Returns:
        bool: as_mode が指すモードの形のどれかが続くワードを読めば True。
    """
    if "as_mode" not in spec:
        return False
    mode = mode_table().get(spec["as_mode"], {})
    return any("words" in f or "fields" in f for f in mode.get("forms", []))


def mode_forms():
    """例のモードの形を集める。

    Returns:
        list[tuple[str, dict]]: モードの名前と形。
    """
    return [
        (name, form)
        for data in blocks()
        if isinstance(data, dict)
        for name, mode in data.items()
        if isinstance(mode, dict) and "forms" in mode
        for form in mode["forms"]
    ]


def kinds():
    """文書の「欄の種類」の表にある種類を読む。

    Returns:
        set[str]: 欄の種類。
    """
    text = DOC.read_text(encoding="utf-8")
    section = text.split("### 欄の種類", 1)[1].split("###", 1)[0]
    return set(KIND_ROW.findall(section))


def placeholders(template):
    """str.format の書式の差し込み口の名前を返す。

    Args:
        template (str): 書式。

    Returns:
        set[str]: 差し込み口の名前。
    """
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def word_fields(word):
    """ワードのビットの並びの欄（名前と幅）を返し、幅の合計が 16 であることを確かめる。

    Args:
        word (str): ワードのビットの並び。

    Returns:
        dict[str, int]: 欄の名前と幅。
    """
    width, found = 0, {}
    for token in word.split():
        if FIXED.match(token):
            width += len(token)
        elif m := FIELD.match(token):
            found[m.group(1)] = int(m.group(2))
            width += int(m.group(2))
        else:
            raise AssertionError(
                f"ビットの並びのワードとして読めない: {token!r}（{word!r}）"
            )
    assert width == 16, f"幅の合計が 16 でない: {word!r}（{width}）"
    return found


def expand(word, types):
    """ワード（文字列か、ワードの型の引用）を、ビットの並びの文字列と、型から足される欄にする。

    Args:
        word (str | dict): ワードのビットの並びか、ワードの型の引用。
        types (dict[str, dict]): ワードの型。

    Returns:
        tuple[str, dict]: ビットの並びと、型から足される欄の設定。
    """
    if isinstance(word, str):
        return word, {}
    wtype = types[word["type"]]
    fix, rename = word.get("fix", {}), word.get("rename", {})
    widths = word_fields(wtype["word"])
    assert set(fix) <= set(widths), f"型に無い欄の fix: {set(fix) - set(widths)}"
    assert set(rename) <= set(widths) | set(wtype.get("fields", {})), rename
    tokens = []
    for token in wtype["word"].split():
        m = FIELD.match(token)
        if m and m.group(1) in fix:
            value = fix[m.group(1)]
            assert FIXED.match(value) and len(value) == int(m.group(2)), (token, value)
            tokens.append(value)
        elif m:
            tokens.append(f"{rename.get(m.group(1), m.group(1))}:{m.group(2)}")
        else:
            tokens.append(token)
    fields = {
        rename.get(k, k): renamed(v, rename)
        for k, v in wtype.get("fields", {}).items()
        if k not in fix
    }
    return " ".join(tokens), fields


def renamed(spec, rename):
    """欄の設定の中で、ほかの欄を指している所の名前を変える。

    Args:
        spec (dict): 欄の設定。
        rename (dict[str, str]): 元の名前と新しい名前。

    Returns:
        dict: 名前を変えた設定。
    """
    out = dict(spec)
    for key in ("file_from", "size_from"):
        if key in out:
            out[key] = rename.get(out[key], out[key])
    if "reverse_when" in out:
        out["reverse_when"] = {
            rename.get(k, k): v for k, v in out["reverse_when"].items()
        }
    if "modes" in out:
        out["modes"] = [
            {**m, "when": {rename.get(k, k): v for k, v in m["when"].items()}}
            if isinstance(m, dict) and "when" in m
            else m
            for m in out["modes"]
        ]
    return out


def check(
    words,
    fields,
    templates,
    reads,
    extra,
    size=None,
    operand=False,
):
    """命令の行かモードの形が、書式どおりに書けていることを確かめる（AssertionError で知らせる）。

    Args:
        words (list): ワードの並び。
        fields (dict | None): 欄の設定（`{...}` で省いた例はそのまま通す）。
        templates (list[str]): 差し込み口を確かめる書式。
        reads (list[str] | None): 続くワードを読む順。
        extra (set[str]): 欄のほかに使ってよい差し込み口。
        size (str | None): 行の size キー。
        operand (bool): モードの形なら True。
    """
    types = word_types()
    in_words = {}
    from_types = {}
    for word in words:
        text, added = expand(word, types)
        in_words |= word_fields(text)
        from_types |= added
    if not isinstance(fields, dict) and words and fields is not None:
        return
    if fields == {"...": None}:
        return  # 「fields: {...}」で省いた行
    fields = from_types | (fields or {})
    names = set(fields) | extra
    assert set(in_words) - extra <= set(fields), (
        f"fields に無い欄: {set(in_words) - set(fields) - extra}"
    )
    known = kinds()
    for name, spec in fields.items():
        assert isinstance(name, str) and NAME.match(name), (
            f"欄の名前に使えない: {name!r}"
        )
        assert spec["kind"] in known, (name, spec)
        as_mode = "as_mode" in spec
        if as_mode:
            assert spec["kind"] == "register", (name, spec)
            assert "file" not in spec and "file_from" not in spec, (name, spec)
            mode = mode_table().get(spec["as_mode"])
            assert mode is not None and mode["register"] == "reg", (
                f"as_mode が Register の番号のモードを指していない: {name} {spec['as_mode']!r}"
            )
        if "indirect" in spec:
            assert spec["kind"] == "register" and spec["indirect"] is True, (name, spec)
            assert not as_mode, (name, spec)
            assert spec.get("access") != "addr", (name, spec)
        if "address" in spec:
            assert operand and spec["kind"] in ("signed", "unsigned", "displacement"), (
                name,
                spec,
            )
            assert spec["address"] is True, (name, spec)
            assert spec["kind"] != "displacement" or "base" in spec, (name, spec)
        if "access" in spec:
            assert spec["access"] in ACCESS, (name, spec["access"])
            assert spec["access"] != "addr" or spec["kind"] == "ea" or as_mode, (
                name,
                spec,
            )
        for key in ("file_from", "size_from"):
            if key == "size_from" and operand and spec.get(key) == "operand":
                continue  # モードの形の欄: 命令の側のオペランドのサイズ
            if key in spec:
                assert spec[key] in names, (name, key, spec[key])
        if spec["kind"] == "displacement" and "base" in spec:
            base = spec["base"]
            assert isinstance(base, int) or (operand and base == "extension"), (
                f"displacement の base が数でも extension でもない: {name} {base!r}"
            )
        for m in spec.get("modes", []):
            if isinstance(m, dict):
                assert set(m) <= MODE_ENTRY_KEYS, (name, m)
                assert "size" not in m or NAME.match(str(m["size"])), (name, m)
        conditions = [spec.get("reverse_when") or {}]
        conditions += [
            m.get("when") or {} for m in spec.get("modes", []) if isinstance(m, dict)
        ]
        for cond in conditions:
            assert set(cond) <= names, (name, cond)
    for template in templates:
        used = placeholders(template)
        assert used <= names, f"欄に無い差し込み口: {used - names}"
    for name, spec in fields.items():
        if name not in in_words and spec["kind"] in READERS - {"displacement"}:
            assert ("bits" in spec and "words" in spec) or "size_from" in spec, (
                f"続くワードの欄に bits と words（か size_from）が無い: {name}"
            )
        modes = [
            m if isinstance(m, str) else m["mode"]
            for m in spec.get("modes", [])
            if isinstance(m, str) or "size" not in m
        ]  # size を持つ項目は、その字で長さが決まる
        if spec["kind"] == "ea" and "immediate" in modes:
            assert "size_from" in spec or size is not None, (
                f"即値を読む ea の欄に size_from が無く、行に size も無い: {name}"
            )
    readers = {
        n
        for n, spec in fields.items()
        if n not in in_words and (spec["kind"] == "ea" or spec["kind"] in READERS)
    } | {n for n, spec in fields.items() if spec["kind"] == "ea" or reads_words(spec)}
    if len(readers) >= 2:
        assert reads is not None, (
            f"続くワードを読む欄が 2 つ以上あるのに reads が無い: {sorted(readers)}"
        )
    if reads is not None:
        assert sorted(reads) == sorted(readers), (reads, sorted(readers))


ROWS = instruction_rows()
FORMS = mode_forms()


def test_examples_are_found():
    """例が読めている（読み取りの空振りで合格にならない）。"""
    assert len(ROWS) >= 10, "例の行が少なすぎる（読み取りの空振り）"
    assert len(word_types()) >= 3, "ワードの型が読めていない"
    assert len(FORMS) >= 2, "モードの形が読めていない"
    assert len(kinds()) >= 8, "欄の種類の表が読めていない"


@pytest.mark.parametrize("row", ROWS, ids=lambda r: f"{r['name']}:{r['words'][0]}")
def test_example_row(row):
    """命令の行の例が書式どおり。"""
    check(
        row["words"],
        row.get("fields"),
        [row["asm"], row["name"]],
        row.get("reads"),
        set(),
        row.get("size"),
    )
    check_compare(row)


def check_compare(row):
    """equal_fields と unequal_fields: 同じ幅の 2 つの欄を指し、1 つの行に両方は無い。

    Args:
        row (dict): 命令の行。
    """
    keys = [k for k in ("equal_fields", "unequal_fields") if k in row]
    assert len(keys) <= 1, keys
    if not keys:
        return
    pair = row[keys[0]]
    assert isinstance(pair, list) and len(pair) == 2 and pair[0] != pair[1], pair
    widths = {}
    for word in row["words"]:
        text, _ = expand(word, word_types())
        widths |= word_fields(text)
    assert all(n in widths for n in pair), (pair, sorted(widths))
    assert widths[pair[0]] == widths[pair[1]], (pair, widths)


@pytest.mark.parametrize("form", FORMS, ids=lambda f: f"{f[0]}:{f[1]['block']}")
def test_example_mode_form(form):
    """モードの形の例が書式どおり。"""
    _, spec = form
    check(
        spec.get("words", []),
        spec.get("fields", {}),
        [spec["syntax"]],
        spec.get("reads"),
        {"reg"},
        operand=True,
    )


MODE_KEYS = {"source", "mode", "register", "forms"}


def test_mode_keys():
    """モードの表のキーは、source、mode、register、forms だけ（バージョン 2 で categories を外した）。"""
    modes = [
        mode
        for data in blocks()
        if isinstance(data, dict)
        for mode in data.values()
        if isinstance(mode, dict) and "forms" in mode
    ]
    assert modes
    for mode in modes:
        assert set(mode) <= MODE_KEYS, set(mode) - MODE_KEYS


def test_format_version():
    """書式のバージョンが 2 で、例も format: 2。"""
    text = DOC.read_text(encoding="utf-8")
    assert "書式のバージョンは **2**" in text
    assert "format: 2" in text and "format: 1" not in text


def test_word_types_are_well_formed():
    """ワードの型の例が、source を持ち、ワードに無い欄の設定を持たない。"""
    for name, wtype in word_types().items():
        assert wtype.get("source"), name
        widths = word_fields(wtype["word"])
        assert set(wtype.get("fields", {})) <= set(widths), name


def test_checker_finds_mistakes():
    """検査が空振りしないこと: 波括弧の書き方、幅のエラー、fix の幅のエラーを見分けられる。"""
    assert placeholders("zbfx {ea}{{{off}:{wid}}},{reg}") == {"ea", "off", "wid", "reg"}
    with pytest.raises(AssertionError):
        word_fields("1010 reg:3 ea:6")
    types = {"t": {"word": "a:4 0000 b:8", "fields": {}}}
    with pytest.raises(AssertionError):
        expand({"type": "t", "fix": {"a": "101"}}, types)
    text, _ = expand({"type": "t", "rename": {"b": "c"}, "fix": {"a": "1010"}}, types)
    assert text == "1010 0000 c:8"


def test_checker_finds_bad_names_and_access():
    """検査が空振りしないこと: 真偽値に読まれた欄の名前と、知らない access を見つける。"""
    with pytest.raises(AssertionError):
        check(["1010 0101 1100 off:4"], {False: {"kind": "unsigned"}}, [], None, set())
    with pytest.raises(AssertionError):
        check(
            ["1010 0101 11 ea:6"],
            {"ea": {"kind": "ea", "access": "x", "modes": ["dn"]}},
            [],
            None,
            set(),
        )


def test_checker_finds_bad_as_mode():
    """検査が空振りしないこと: as_mode の指すモードのエラー、file との併記、reads の抜けを見つける。"""
    row = ["1011 ax:3 01 0110 ay:3"]

    def fields(**ay):
        """as_mode の例の欄の設定を作る。

        Args:
            **ay: ay の欄に足す設定。

        Returns:
            dict: 欄の設定。
        """
        return {
            "ay": {"kind": "register", "access": "r", **ay},
            "ax": {"kind": "register", "as_mode": "an_displacement", "access": "w"},
        }

    check(row, fields(as_mode="an_displacement"), [], ["ax", "ay"], set())
    for bad in (
        fields(as_mode="rel_off"),  # Register が決まった値のモード
        fields(as_mode="zzz"),  # 無いモード
        fields(as_mode="an_displacement", file="a"),
    ):
        with pytest.raises(AssertionError):
            check(row, bad, [], ["ax", "ay"], set())
    with pytest.raises(AssertionError):
        check(row, fields(as_mode="an_displacement"), [], None, set())


def test_checker_finds_bad_indirect():
    """検査が空振りしないこと: indirect の値のエラー、as_mode との併記、addr を見つける。"""
    row = ["0111 0010 1100 1001", "pk:1 pn:3 0110 10 dv:3 001"]

    def fields(**pn):
        """indirect の例の欄の設定を作る。

        Args:
            **pn: pn の欄に足す設定。

        Returns:
            dict: 欄の設定。
        """
        return {
            "pk": {"kind": "encoding", "encoding": "register_kind"},
            "pn": {"kind": "register", "file_from": "pk", "access": "rw", **pn},
            "dv": {"kind": "register", "file": "d", "access": "r"},
        }

    check(row, fields(indirect=True), [], None, set())
    for bad in (
        fields(indirect="yes"),
        fields(indirect=True, as_mode="an_displacement"),
        fields(indirect=True, access="addr"),
    ):
        with pytest.raises(AssertionError):
            check(row, bad, [], None, set())


def test_checker_finds_bad_mode_entries():
    """検査が空振りしないこと: modes の項目の知らないキーと、字でない size を見つけ、size で長さが決まる即値は通す。"""
    row = ["1010 0101 11 ea:6"]

    def ea(*modes):
        """modes の項目を並べた ea の欄の設定を作る。

        Args:
            *modes (str | dict): modes の項目。

        Returns:
            dict: 欄の設定。
        """
        return {"ea": {"kind": "ea", "access": "r", "modes": list(modes)}}

    check(row, ea("dn", {"mode": "immediate", "size": "k"}), [], None, set())
    for bad in (
        ea({"mode": "dn", "sz": "k"}),
        ea({"mode": "dn", "size": 8}),
        ea("dn", "immediate"),
    ):
        with pytest.raises(AssertionError):
            check(row, bad, [], None, set())


def test_checker_finds_bad_compares():
    """検査が空振りしないこと: equal_fields の幅の違い、無い欄、両方のキーを見つける。"""
    base = {"words": ["1010 0111 01 ea:6", "0 rp:3 0110 000 rw:2 rq:3"]}
    check_compare({**base, "equal_fields": ["rp", "rq"]})
    for bad in (
        {**base, "equal_fields": ["rp", "rw"]},
        {**base, "equal_fields": ["rp", "zz"]},
        {**base, "equal_fields": ["rp", "rq"], "unequal_fields": ["rp", "rq"]},
        {**base, "unequal_fields": ["rp"]},
    ):
        with pytest.raises(AssertionError):
            check_compare(bad)


def test_checker_finds_missing_sizes():
    """検査が空振りしないこと: 続くワードの欄の words の抜けと、即値の長さの抜けを見つける。"""
    with pytest.raises(AssertionError):
        check(
            ["1010 0101 1100 0011"],
            {"v": {"kind": "immediate", "bits": 24}},
            [],
            None,
            set(),
        )
    with pytest.raises(AssertionError):
        check(
            ["1010 0101 11 ea:6"],
            {"ea": {"kind": "ea", "access": "r", "modes": ["immediate"]}},
            [],
            None,
            set(),
        )


def test_vector_example():
    """例外ベクターの表の例が書式どおり（サイズの表の例の字を使い、オフセットがその幅で並ぶ）。"""
    sizes = next(data["sizes"]["values"] for data in blocks() if "sizes" in data)
    examples = [data["vectors"] for data in blocks() if "vectors" in data]
    assert examples, "例外ベクターの表の例が読めていない"
    for spec in examples:
        assert set(spec) == {"source", "size", "rows"}
        size = sizes[spec["size"]]["bits"] // 8
        for row in spec["rows"]:
            assert set(row) == {"numbers", "offsets", "holds", "assignment"}
            assert row["holds"] in {"code", "stack", "reserved"}
            (first, last), (start, end) = row["numbers"], row["offsets"]
            assert end - start == (last - first) * size
            assert start == first * size
