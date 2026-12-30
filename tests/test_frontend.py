#!/usr/bin/env python3

"""Python の入口（src/p68k/frontend.py）と、出力の注釈（src/p68k/_listing.py）の検査。

表は、解釈器の検査と同じ架空の表（tests/fixtures）を使う。

* 頭から読むときは、データの範囲と読めないワードをデータとして残し、代わりの読み方のワードを 1 ワードで読む
* walk の結果から、命令の無い所をデータの範囲にする
* 出力に、文字のコメント、ダンプ、ラベルの名前、コメントを付ける（組み直すと元に戻ることは、
  本物の表で tests/test_recovery.py が確かめる。架空の表の字は、アセンブラが読まないため）
* 使えない設定は ValueError で止める
"""

import pytest

import p68k
from p68k import DEFAULT_CHARACTERS, frontend
from tests.test_decoder import BASE, TABLES

CPU = "full"
# 0x2000: 分岐（0x2006 へ）、0x2002: 4 バイトの命令、0x2006 から: 架空の表では読めないワードと文字
DATA = bytes.fromhex("8404956B0010FFFF41424344") + b"E"


def _disassemble(data=DATA, **options):
    """架空の表でソースにする。

    Args:
        data (bytes): バイト列。
        **options: frontend.disassemble の引数。

    Returns:
        str: ソース。
    """
    return frontend.disassemble(data, BASE, cpu=CPU, tables=TABLES, **options)


def test_linear_leaves_unreadable_words_as_data():
    """読めないワードはデータとして出し、バイトを文字にしたコメントを付ける。"""
    text = _disassemble()
    assert "    zbaa L_00002006" in text
    assert "L_00002006:" in text
    assert "; [..ABCD]" in text and "; [E]" in text


def test_next_words_and_walk():
    """代わりの読み方のワードは 1 ワードで読み、walk はその次へ続く。"""
    next_words = {"zz": (0xFF00, 0xFFFF)}
    text = _disassemble(next_words=next_words)
    assert "dc.k 0xFFFF" in text and text.count("; zz->0xFFFF()") == 1
    image = frontend.Image(DATA, BASE, CPU, next_words, TABLES)
    result = image.walk([BASE])
    assert sorted(result.instructions) == [BASE, BASE + 2, BASE + 6]
    assert result.unreadable == [BASE + 8]
    assert image.data_ranges(result) == [(BASE + 8, BASE + len(DATA) - 1)]


def test_next_words_names_and_mask():
    """ワードにマスクをかけた値で名前を引き、無ければ値を出す。範囲は種類ごとに分けられる。"""
    # 0x2006 から: 架空の表では読めない 3 つのワード
    data = DATA[:6] + bytes.fromhex("F0F1F4F1F0F3")
    next_words = {
        "low": (0xE000, 0xEFFF),
        "high": {"range": (0xF000, 0xFFFF), "mask": 0xF0FF, "names": {0xF0F1: "_Frob"}},
    }
    image = frontend.Image(data, BASE, CPU, next_words, TABLES)
    words = [image.decode(BASE + 6 + 2 * k) for k in range(3)]
    assert [w.mnemonic for w in words] == [
        "high->_Frob()",
        "high->_Frob()",
        "high->0xF0F3()",
    ]
    assert (words[1].kind, words[1].key, words[1].name) == ("high", 0xF0F1, "_Frob")
    text = _disassemble(data, next_words=next_words)
    assert text.count("; high->_Frob()") == 2 and "; high->0xF0F3()" in text


def test_data_ranges_are_not_read():
    """データの範囲のワードは、命令として読まない。"""
    text = _disassemble(data_ranges=[(BASE + 2, BASE + 5)])
    assert "zfrob" not in text


def test_dump_labels_and_comments():
    """ダンプ、ラベルの名前、行のコメントと前の行のコメントを付け、組み直すと元に戻る。

    命令として出すのは逆アセンブル出力の行として読めるものだけなので、本物の 68000 の表で確かめる。
    """
    # 0x2000: nop、0x2002: move.l (0x10,a0),d0、0x2006〜0x200B: データ、0x200C: rts
    data = bytes.fromhex("4E71202800100001414243444E75")
    text = frontend.disassemble(
        data,
        BASE,
        [(BASE + 6, BASE + 11)],
        cpu="68000",
        dump=True,
        labels={BASE + 2: "frob_here"},
        comments={
            BASE + 2: "a note",
            BASE + 6: {"block": "first\nsecond", "line": "x"},
        },
    )
    lines = text.splitlines()
    assert any(line.endswith("; 00002000 4E71") for line in lines)
    assert any("; 00002002 2028 0010 ; a note" in line for line in lines)
    i = lines.index("frob_here:")
    assert lines[i + 1].startswith("    move.l (0x10,a0),d0")
    j = lines.index("; first")
    assert lines[j + 1] == "; second"
    assert "; 00002006 ; [..ABCD] ; x" in lines[j + 2]
    assert p68k.assemble(text) == (BASE, data)


def test_characters_table():
    """文字の表を渡せる。"""
    characters = list(DEFAULT_CHARACTERS)
    characters[ord("A")] = "@"
    assert "; [..@BCD]" in _disassemble(characters=characters)


@pytest.mark.parametrize(
    "options",
    [
        {"labels": {BASE + 3: "inside"}},
        {"labels": {BASE - 2: "outside"}},
        {"labels": {BASE + 2: "d2"}},
        {"labels": {BASE + 2: "ZFROB"}},
        {"labels": {BASE + 2: "org"}},
        {"labels": {BASE + 2: "1abc"}},
        {"labels": {BASE + 2: "L_00002006"}},
        {"comments": {BASE + 3: "inside"}},
        {"comments": {BASE: {"other": "x"}}},
        {"comments": {BASE: "two\nlines"}},
        {"entries": [BASE + 3]},
        {"characters": DEFAULT_CHARACTERS[:-1]},
        {"characters": ("\n",) * 256},
        {"next_words": {"": (0, 1)}},
        {"next_words": {"zz": (5,)}},
        {"next_words": {"zz": (3, 2)}},
        {"next_words": {"zz": (0, 1 << 16)}},
        {"next_words": {"zz": {"mask": 1}}},
        {"next_words": {"zz": {"range": (0, 1), "other": 1}}},
        {"next_words": {"zz": {"range": (0, 1), "mask": -1}}},
        {"next_words": {"zz": {"range": (0, 1), "names": {1 << 16: "x"}}}},
        {"next_words": {"zz": {"range": (0, 1), "names": {1: ""}}}},
        {"next_words": {"zz": {"range": (0, 1), "names": {1: "a\nb"}}}},
        {"next_words": {"zz": {"range": (0, 1), "names": [1]}}},
        {"data_ranges": [(BASE + 3, BASE + 2)]},
        {"cpu": "none"},
        # アセンブラで名前にできない語（疑似命令、演算子、命令の別名、レジスター）
        {"labels": {BASE + 2: "ds"}},
        {"labels": {BASE + 2: "Mod"}},
        {"labels": {BASE + 2: "zgo"}},
        {"labels": {BASE + 2: "r3"}},
        # 組み立てるときにエラーになる BOM
        {"comments": {BASE: "a\ufeffb"}},
        {"comments": {BASE: {"block": "a\ufeffb"}}},
        {"characters": ("\ufeff",) * 256},
        {"next_words": {"zz": {"range": (0, 1), "names": {1: "a\ufeff"}}}},
    ],
)
def test_bad_options_are_refused(options):
    """使えない設定は ValueError で止める。"""
    options = {"cpu": CPU, **options}
    with pytest.raises(ValueError):
        frontend.disassemble(DATA, BASE, tables=TABLES, **options)


def test_walk_entry_outside_is_refused():
    """バイト列の外の入口は止める。"""
    with pytest.raises(ValueError):
        frontend.walk(DATA, BASE, [BASE - 2], cpu=CPU, tables=TABLES)


def test_address_bits_place_aliases():
    """address_bits が 32 より小さければ、下位のビットが当たる飛び先もバイト列の中とみなす。"""
    base = 0x0100_2000
    image = frontend.Image(DATA, base, CPU, tables=TABLES, address_bits=24)
    assert image.place(base + 2) == base + 2
    assert image.place(0x0000_2004) == base + 4
    assert image.place(0x0200_2004) == base + 4
    assert image.place(0x0000_3000) is None
    assert frontend.Image(DATA, base, CPU, tables=TABLES).place(0x0000_2004) is None
    for bits in (0, 33, "24"):
        with pytest.raises(ValueError):
            frontend.Image(DATA, base, CPU, tables=TABLES, address_bits=bits)


def test_follow_adds_operand_addresses():
    """follow の名前とレジスターに当たる命令は、オペランドのアドレスもたどる。"""
    # 0x2000: オペランドのアドレスが 0x2012 で、レジスター d2 を持つ命令。後ろは読めないワード
    data = bytes.fromhex("957A0010") + bytes(0x10)
    image = frontend.Image(data, BASE, CPU, tables=TABLES)
    assert BASE + 0x12 not in image.walk([BASE]).unreadable
    for rule in (("zfrob", "d2"), ("ZFROB", "D2")):
        assert BASE + 0x12 in image.walk([BASE], follow=[rule]).unreadable
    assert BASE + 0x12 not in image.walk([BASE], follow=[("zfrob", "d3")]).unreadable
    for bad in (["zfrob"], [("zfrob", 2)], [("zfrob", "d2", "x")]):
        with pytest.raises(ValueError):
            image.walk([BASE], follow=bad)
    with pytest.raises(ValueError):
        image.walk([BASE], call_seeds=-1)


class _Calls(frontend.Image):
    """読み方を、流れと飛び先だけの架空の命令に差し替えた Image。"""

    def __init__(self, calls):
        """架空の呼び出しを決める。

        Args:
            calls (dict[int, int]): 呼び出しのアドレスと飛び先。
        """
        super().__init__(bytes(0x40), BASE, CPU, tables=TABLES)
        self._calls = calls

    def _decode(self, address):
        """呼び出しの所は呼び出し、ほかは 1 ワードの次へ続くワードにする。"""
        if address in self._calls:
            return _Fake(address, "call", (self._calls[address],))
        return _Fake(address, "next", ())


class _Fake:
    """流れと飛び先だけの架空の命令。"""

    def __init__(self, address, flow, targets):
        """値を決める。

        Args:
            address (int): アドレス。
            flow (str): 流れ。
            targets (tuple[int, ...]): 飛び先。
        """
        self.address, self.flow, self.targets, self.length = address, flow, targets, 2


def test_call_seeds_count_callers():
    """頭から順に読んで、呼ばれる数が下限以上の所を入口に足す。"""
    image = _Calls({BASE: BASE + 0x20, BASE + 2: BASE + 0x20, BASE + 4: BASE + 0x30})
    assert image.call_seeds(2) == [BASE + 0x20]
    assert image.call_seeds(1) == [BASE + 0x20, BASE + 0x30]
    assert image.call_seeds(0) == []


# 書式の範囲の 1 組（架空のサイズ指定 h: 8 ビット、k: 16 ビット、m: 32 ビット）。m の値は BASE
RECORD = bytes.fromhex("01020300002000")


def test_data_format():
    """書式の型の並びを範囲の先頭から繰り返し、32 ビットの値がラベルのアドレスなら名前で書く。"""
    data = RECORD * 2 + b"\xaa"
    text = _disassemble(
        data, data_ranges=[{"range": (BASE, BASE + len(data) - 1), "fmt": "h k m"}]
    )
    lines = [line.split(";")[0].strip() for line in text.splitlines()]
    assert lines[2:] == [
        "L_00002000:",
        "dc.h 0x01",
        "dc.k 0x0203",
        "dc.m L_00002000",
        "dc.h 0x01",
        "dc.k 0x0203",
        "dc.m L_00002000",
        "dc.h 0xAA",
    ]


def test_data_format_split_by_a_comment():
    """欄の途中で行が分かれるときは、欠けた欄をバイトで出し、次の欄から書式に戻る。"""
    data = RECORD
    text = _disassemble(
        data,
        data_ranges=[{"range": (BASE, BASE + len(data) - 1), "fmt": "h k m"}],
        comments={BASE + 2: "here"},
    )
    lines = [line.split(";")[0].strip() for line in text.splitlines()]
    assert "dc.h 0x02" in lines and "dc.h 0x03" in lines and "dc.m L_00002000" in lines


def test_equ_names_addresses_outside():
    """equ のアドレスは、ソースの頭に名前を定義し、命令の欄と 32 ビットの値で名前で書く。

    本物の 68000 の表で確かめ、組み直すと元に戻ることも確かめる。
    """
    # 0x2000: 絶対アドレス 0x12000 へ飛ぶ命令。0x2006: その値を 32 ビットで持つデータ
    data = bytes.fromhex("4EF90001200000012000")
    text = frontend.disassemble(
        data,
        BASE,
        [{"range": (BASE + 6, BASE + 9), "fmt": "l"}],
        cpu="68000",
        equ={0x12000: {"name": "Far", "comment": "外の所"}, 0x30000: "Unused"},
    )
    lines = text.splitlines()[1:]
    assert lines[0].startswith("Far equ 0x12000") and lines[0].endswith("; 外の所")
    assert lines[1] == "Unused equ 0x30000"
    assert "    jmp (Far).l" in lines
    assert any(line.startswith("    dc.l Far") for line in lines)
    assert p68k.assemble(text) == (BASE, data)


@pytest.mark.parametrize(
    "options",
    [
        {"equ": {BASE + 2: "Inside"}},
        {"equ": {0x30000: "zfrob"}},
        {"equ": {0x30000: "d2"}},
        {"equ": {0x30000: "9x"}},
        {"equ": {0x30000: {"name": "A", "other": 1}}},
        {"equ": {0x30000: {"comment": "x"}}},
        {"equ": {0x30000: {"name": "A", "comment": "a\nb"}}},
        {"equ": {-1: "A"}},
        {"equ": {0x30000: "Same"}, "labels": {BASE: "Same"}},
        {"data_ranges": [{"range": (BASE, BASE + 1), "fmt": "q"}]},
        {"data_ranges": [{"range": (BASE, BASE + 1), "fmt": ""}]},
        {"data_ranges": [{"range": (BASE, BASE + 1), "fmt": "z"}]},
        {"equ": {0x30000: {"name": "A", "comment": "a\ufeff"}}},
        {"equ": {0x30000: "zgo"}},
        {"data_ranges": [{"fmt": "h"}]},
        {"data_ranges": [{"range": (BASE, BASE + 1), "other": 1}]},
    ],
)
def test_bad_formats_and_equ_are_refused(options):
    """使えない書式と equ は ValueError で止める。"""
    with pytest.raises(ValueError):
        frontend.disassemble(DATA, BASE, cpu=CPU, tables=TABLES, **options)


# 0xF0F1 は戻らないワード、0xF0F2 は後ろに 2 ワードが続くワード（架空の表では、どちらも読めないワード）
TRAPS = {
    "high": {
        "range": (0xF000, 0xFFFF),
        "names": {
            0xF0F1: {"name": "_Quux", "flow": "noreturn"},
            0xF0F2: {"name": "_Zap", "words": 2},
        },
    }
}


def test_noreturn_stops_walk():
    """戻らないワードでは、walk は次へ進まない。"""
    data = bytes.fromhex("F0F1956B0010")
    image = frontend.Image(data, BASE, CPU, TRAPS, TABLES)
    assert sorted(image.walk([BASE]).instructions) == [BASE]
    assert image.decode(BASE).mnemonic == "high->_Quux()"
    assert "_Quux" in _disassemble(data, next_words=TRAPS)


def test_words_after_a_word():
    """後ろに続く語も一緒に読み、walk はその後ろから続ける。"""
    data = bytes.fromhex("F0F211112222956B0010")
    image = frontend.Image(data, BASE, CPU, TRAPS, TABLES)
    assert sorted(image.walk([BASE]).instructions) == [BASE, BASE + 6]
    assert image.decode(BASE).length == 6
    text = _disassemble(data, next_words=TRAPS)
    line = next(x for x in text.splitlines() if "_Zap" in x)
    assert line.split(";")[0].strip() == "dc.k 0xF0F2,0x1111,0x2222"
    # 後ろに続く語がバイト列からはみ出すなら、読めないワードにする
    assert frontend.Image(data[:4], BASE, CPU, TRAPS, TABLES).decode(BASE) is None


@pytest.mark.parametrize(
    "entry",
    [
        {"name": "_A", "flow": "stop"},
        {"name": "_A", "flow": "return"},
        {"name": "_A", "words": -1},
        {"name": "_A", "words": True},
        {"name": "_A", "other": 1},
        {"flow": "noreturn"},
        {"name": ""},
        3,
    ],
)
def test_bad_name_entries_are_refused(entry):
    """名前の表の使えない書き方は ValueError で止める。"""
    words = {"high": {"range": (0xF000, 0xFFFF), "names": {0xF0F1: entry}}}
    with pytest.raises(ValueError):
        frontend.Image(DATA, BASE, CPU, words, TABLES)


# 架空の例外ベクターの表（1 つは k の 2 バイト）: 0 は reserved、1 は stack、2 と 3 は code
VECTOR_DATA = bytes.fromhex("000030002008200C956B0010956B0010")


def test_vectors_add_entries_and_comments():
    """実行を始めるアドレスのベクターの中身を入口に足し、出力では割り当てをコメントに付ける。"""
    image = frontend.Image(VECTOR_DATA, BASE, CPU, tables=TABLES)
    vectors = image.vectors(4)
    assert [(v.number, v.address, v.value, v.holds) for v in vectors] == [
        (0, BASE, 0, "reserved"),
        (1, BASE + 2, 0x3000, "stack"),
        (2, BASE + 4, BASE + 8, "code"),
        (3, BASE + 6, BASE + 12, "code"),
    ]
    assert image.vector_entries(4) == [BASE + 8, BASE + 12]
    assert sorted(image.walk([], vectors=4).instructions) == [BASE + 8, BASE + 12]
    assert image.vectors({"base": BASE, "count": 2}) == vectors[:2]
    text = _disassemble(VECTOR_DATA, vectors=4, comments={BASE + 4: "mine"})
    lines = text.splitlines()
    assert any(x.endswith("; vector 1: Zz Stack") for x in lines)
    assert any(x.endswith("; vector 2: Zz Start ; mine") for x in lines)
    assert "L_00002008:" in lines and "L_0000200C:" in lines


def test_vectors_into_the_middle_get_no_label():
    """ベクターの中身が並べた命令の途中なら、ラベルを付けずに出す。"""
    data = VECTOR_DATA[:6] + bytes.fromhex("200A") + VECTOR_DATA[8:]
    text = _disassemble(data, vectors=4)
    assert "L_00002008:" in text.splitlines()
    assert "L_0000200A" not in text


@pytest.mark.parametrize(
    "spec",
    [
        5,
        {"base": BASE},
        {"base": BASE, "count": 2, "x": 1},
        {"base": BASE + 14, "count": 2},
        -1,
        {"base": BASE, "count": -1},
        {"base": -1, "count": 0},
    ],
)
def test_bad_vectors_are_refused(spec):
    """表に無い番号、書き方の違い、はみ出すベクターは ValueError で止める。"""
    with pytest.raises(ValueError):
        frontend.Image(VECTOR_DATA, BASE, CPU, tables=TABLES).vectors(spec)


@pytest.mark.parametrize("comment", [5, {"line": 5}, {"block": ["x"]}])
def test_bad_comments_on_vectors_are_refused(comment):
    """ベクターの所のコメントも、割り当てとつなげる前に型を確かめる（数を字にして通さない）。"""
    with pytest.raises(ValueError, match="must be a string"):
        _disassemble(VECTOR_DATA, vectors=2, comments={BASE: comment})


def test_vectors_need_the_table():
    """表に例外ベクターの表が無ければ止める。"""
    tables = {**TABLES, "vectors": None}
    with pytest.raises(ValueError, match="vectors.yaml"):
        frontend.Image(VECTOR_DATA, BASE, CPU, tables=tables).vectors(1)


@pytest.mark.parametrize(
    ("base", "operand"),
    [
        # 符号付きの欄の負の値（32 ビットに回すと上の端）は、ラベルにせず数で出す
        (0xFFFFFFF0, "(-0x10).w"),
        # 欄に書く値とラベルの値が同じなら、ラベルにする
        (0x0010, "(L_00000010).w"),
    ],
)
def test_signed_address_field_gets_a_label_only_when_the_value_matches(base, operand):
    """符号付きのアドレスの欄（`(xxx).w`）は、欄に書く値とラベルの値が同じときだけラベルにする。

    本物の 68030 の表で確かめ、組み直すと元に戻ることも確かめる。
    """
    data = bytes.fromhex("4EF8") + (base & 0xFFFF).to_bytes(2, "big")
    text = frontend.disassemble(data, base, cpu="68030")
    assert f"    jmp {operand}" in text.splitlines()
    assert p68k.assemble(text) == (base, data)


@pytest.mark.parametrize(
    ("data", "base", "cpu"),
    [
        (b"\0\0", 0x100000, "small"),
        (b"\0\0", 0xFFFFF, "small"),
        (b"", 0x100000, "small"),
        (b"\0\0", 0xFFFFFFFF, CPU),
        (bytes((1 << 24) + 2), 0, CPU),
    ],
)
def test_input_must_fit_the_core(data, base, cpu):
    """コアのアドレスの幅を外れる入力と、16 MiB を超える入力は、ValueError で止める（仕様 3.7）。"""
    message = "outside the address range|larger than 16 MiB"
    with pytest.raises(ValueError, match=message):
        frontend.disassemble(data, base, cpu=cpu, tables=TABLES)
    with pytest.raises(ValueError, match=message):
        frontend.walk(data, base, [base], cpu=cpu, tables=TABLES)
