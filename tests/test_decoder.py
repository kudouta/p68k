"""解釈器（src/p68k/_decoder.py）と整形（src/p68k/_format.py）の検査。

表は、tests/fixtures の架空の表（名前もビットパターンも 68000 ファミリーとは関係ない）を、
tools/generate_tables.py で読み解きやすい形に直して使う。書式の書き方を 1 つずつ通す。
"""

import copy
import importlib.util
from pathlib import Path

import pytest

from p68k._decoder import BytesMemory, Core, Displacement, RegisterList, TableConflict
from p68k._format import MOTOROLA, Notation, register_list, text

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SPEC = importlib.util.spec_from_file_location(
    "generate_tables", ROOT / "tools" / "generate_tables.py"
)
generate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate)

TABLES = generate.load(FIXTURES / "tables", FIXTURES / "cores.yaml")
FULL = Core("full", TABLES)
SMALL = Core("small", TABLES)
BASE = 0x2000


def decode(core, *words):
    """ワードを並べたメモリーの先頭を読み解く。

    Args:
        core (Core): コア。
        *words (int): 命令のワード（後ろに 0 のワードを足す）。

    Returns:
        Instruction | None: 命令。
    """
    data = b"".join(w.to_bytes(2, "big") for w in words) + bytes(8)
    return core.decode(BytesMemory(data, BASE), BASE)


def show(core, *words):
    """ワードを並べたメモリーの先頭を読み解き、文字にする。

    Args:
        core (Core): コア。
        *words (int): 命令のワード。

    Returns:
        str | None: Motorola 表記の 1 行。読めなければ None。
    """
    instruction = decode(core, *words)
    return None if instruction is None else text(instruction)


@pytest.mark.parametrize(
    "words, expected",
    [
        # ea の欄、size_from、モードの形の続くワード
        ((0x956B, 0x0010), "zfrob.k <0x10>r3,d2"),
        # 即値の長さはオペランドのサイズ（size_from: operand）で決まる
        ((0x953C, 0x00AB), "zfrob.h !0xAB,d2"),
        ((0x957C, 0x1234), "zfrob.k !0x1234,d2"),
        ((0x95BC, 0x1234, 0x5678), "zfrob.m !0x12345678,d2"),
        # ワードの型（file_from、符号付きの欄）
        ((0x9571, 0xB0FE), "zfrob.k <-0x2>r1+a3.k,d2"),
        ((0x9579, 0x0012, 0x3456), "zfrob.k 0x123456.m,d2"),
        # 値の表に無い値と、モードの表に無いモードは未定義
        ((0x95FC, 0x0000), None),
        ((0x9549,), None),
        # ワードの数を決めていない字（sizes.yaml の pending）は、長さが要らなければ字だけ使い、
        # 即値の長さが要れば読まない
        ((0x56C1,), "zslow.v r1"),
        ((0x56BC, 0x1234), "zslow.k !0x1234"),
        ((0x56FC, 0x1234), None),
        # reads の順と、register_mode
        ((0xD569, 0x0001, 0x0002), "zcpy.k <0x1>r1,<0x2>r2"),
        # zero_means と、when の付いたモード
        ((0xC045,), "zq.k #0x8,r5"),
        ((0xC055,), "zq.k #0x8,[r5]"),
        ((0xC015,), None),
        # 2 ワード目の固定のビットと値の表
        ((0x2001, 0x9001), "zmovc zc1,a1"),
        ((0x2001, 0x9002), None),
        ((0x2001, 0x9101), None),
        # register_list と reverse_when
        ((0x4C53, 0x0013), "zmovm.m d0-d1/a0,[r3]"),
        ((0x4C6B, 0x0013, 0x0004), "zmovm.m d3/a2-a3,<0x4>r3"),
        # as_mode（続くワードを読むモード）と reads
        ((0x3501, 0x0003, 0x0005), "zqel <0x3>r1,<0x5>r2"),
        # indirect
        ((0x72C9, 0x5699), "zswp d3,(d5)"),
        # equal_fields と unequal_fields
        ((0xA741, 0x2602), "zmod.k r1,d2"),
        ((0xA741, 0x2603), "zmodx.k r1,d2:d3"),
        # reserved
        ((0xF583,), "zrsv a3"),
        ((0xF503,), None),
        # modes の項目の size（即値の長さ）
        ((0x033C, 0x00FF), "zbt d1,!0xFF"),
        # 続くワードの欄の bits と words（値は下位のビット）
        ((0x7001, 0x12AB, 0xCDEF), "zimm #0xABCDEF"),
    ],
)
def test_decode_and_format(words, expected):
    """架空の表の書き方を 1 つずつ通し、読み解いて文字にした結果を確かめる。"""
    assert show(FULL, *words) == expected


def test_lengths_and_operands():
    """命令の長さ、名前とサイズ、オペランドの並びと access を返す。"""
    instruction = decode(FULL, 0xD569, 0x0001, 0x0002)
    assert instruction.length == 6
    assert instruction.mnemonic == "zcpy" and instruction.size == "k"
    assert [o.template for o in instruction.operands] == ["{src}", "{dst}"]
    assert instruction.values["src"].access == "r"
    assert instruction.values["dst"].access == "w"
    assert instruction.block == "base"


def test_branch_rule_versions():
    # 規則のバージョンに無い値は、欄そのものの値
    """規則のバージョン: バージョンに無い値は欄の値、バージョンの値なら続くワードから読む。"""
    instruction = decode(FULL, 0x8404)
    assert instruction.mnemonic == "zbaa" and instruction.flow == "branch"
    assert instruction.targets == (BASE + 2 + 4,)
    assert instruction.length == 2
    # バージョンの値: 続くワードから 16 ビット、32 ビットを読む
    assert decode(FULL, 0x8400, 0xFFFC).targets == (BASE + 2 - 4,)
    assert decode(FULL, 0x84FF, 0x0000, 0x0100).length == 6
    assert decode(FULL, 0x84FF, 0x0000, 0x0100).targets == (BASE + 2 + 0x100,)


def test_branch_length_letters():
    """規則で続くワードを読んだ分岐には、規則の読み方の size を付ける（ワードの中の変位なら付けない）。"""
    assert decode(FULL, 0x8404).size is None
    assert decode(FULL, 0x8400, 0xFFFC).size == "k"
    assert decode(FULL, 0x84FF, 0x0000, 0x0100).size == "m"
    assert show(FULL, 0x8400, 0xFFFC) == "zbaa.k 0x1FFE"
    # 読み方に size が無ければ、字を付けない
    tables = copy.deepcopy(TABLES)
    tables["rules"]["disp_zz"]["versions"]["wide"][0]["size"] = None
    assert show(Core("full", tables), 0x8400, 0xFFFC) == "zbaa 0x1FFE"


def test_special_case_rows_win():
    """特別な場合の行（special_case_of）が当たるワードは、名指しした行ではなく、その行で読む。"""
    assert show(FULL, 0xC041) == "znoq"
    assert show(FULL, 0xC045) == "zq.k #0x8,r5"
    assert [
        i.mnemonic for i in FULL.matches(BytesMemory(bytes([0xC0, 0x41]), BASE), BASE)
    ] == ["znoq"]


def test_fixed_fields_of_a_core():
    """コアが決めた欄の値（fixed_fields）のときだけ、その行に当たる。"""
    fixed = Core("fixed", TABLES)
    assert show(fixed, 0xC645) == "zq.k #0x3,r5"
    assert show(fixed, 0xC445) is None
    assert show(SMALL, 0xC445) == "zq.k #0x2,r5"


def test_pending_rules_are_not_decoded():
    """読み方が未決の規則（pending）を使う行は読まず、pending に数える。"""
    assert decode(SMALL, 0x8404) is None
    assert [r["name"] for r in SMALL.pending] == ["zb{cc}"]


def test_blocks_select_rows_forms_and_mode_entries():
    """コアのブロックで、行、モードの形、modes の項目が選ばれる。"""
    assert show(FULL, 0x6000) == "zext"
    assert show(SMALL, 0x6000) is None
    # モードの形のブロック
    assert show(FULL, 0x9571, 0xB2FE) == "zfrob.k <-0x2>r1+a3.k*2,d2"
    assert show(SMALL, 0x9571, 0xB2FE) is None
    # modes の項目のブロック
    assert show(FULL, 0x032A, 0x0008) == "zbt d1,<0x8>r2"
    assert show(SMALL, 0x032A, 0x0008) is None


def test_targets_of_indirect_flows():
    # アドレスの決まる addr のオペランドなら、飛び先が分かり、流れは jump になる
    """アドレスの決まる addr のオペランドなら飛び先が分かり、流れが jump になる。"""
    instruction = decode(FULL, 0x4EFA, 0x0010)
    assert instruction.flow == "jump"
    assert instruction.targets == (BASE + 2 + 0x10,)
    assert text(instruction) == f"zjmp 0x{BASE + 2 + 0x10:X}@rel"
    assert decode(FULL, 0x4ED3).flow == "jump_indirect"
    # base のある displacement でも、address: true が無ければ飛び先にしない（ほかの欄を足す形）
    instruction = decode(FULL, 0x4EFB, 0x0010)
    assert (instruction.flow, instruction.targets) == ("jump_indirect", ())
    assert instruction.values["ea"].address is None
    assert instruction.values["ea"].values["disp"].target == BASE + 2 + 0x10
    # 形の欄に address: true があれば、その値がアドレス（signed は 2 の補数で、アドレスの幅で見る）
    instruction = decode(FULL, 0x4EF9, 0x0001, 0x2000)
    assert (instruction.flow, instruction.targets) == ("jump", (0x12000,))
    assert text(instruction) == "zjmp 0x12000.m"
    instruction = decode(FULL, 0x4EF8, 0xFFF0)
    assert (instruction.flow, instruction.targets) == ("jump", (0xFFFFFFF0,))
    assert text(instruction) == "zjmp -0x10.n"
    assert instruction.values["ea"].address == 0xFFFFFFF0


def test_displacement_and_lists_are_structures():
    """変位とレジスターリストを、構造で返す。"""
    instruction = decode(FULL, 0x8404)
    assert isinstance(instruction.values["disp"], Displacement)
    lst = decode(FULL, 0x4C53, 0x0013).values["mask"]
    assert isinstance(lst, RegisterList) and lst.registers == ("d0", "d1", "a0")


def test_unreadable_memory():
    """ワードが読めない（範囲の外、奇数のアドレス）ときは None。"""
    assert FULL.decode(BytesMemory(bytes.fromhex("95"), BASE), BASE) is None
    # 続くワードが範囲の外
    assert FULL.decode(BytesMemory(bytes.fromhex("956B"), BASE), BASE) is None
    assert FULL.decode(BytesMemory(bytes(4), BASE), BASE + 1) is None


def test_overlapping_rows_are_reported():
    """2 つの行が当たれば TableConflict。"""
    tables = copy.deepcopy(TABLES)
    duplicate = next(r for r in tables["rows"] if r["name"] == "zrsv")
    tables["rows"].append({**duplicate, "id": "copy"})
    with pytest.raises(TableConflict):
        Core("full", tables).decode(BytesMemory(bytes.fromhex("F583"), BASE), BASE)


def test_fixture_rows_do_not_overlap():
    """架空の表が、どの 1 ワード目でも 2 つ以上の行に当たらない（続くワードが 0 のとき）。"""
    for core in (FULL, SMALL):
        for word in range(1 << 16):
            memory = BytesMemory(word.to_bytes(2, "big") + bytes(8), BASE)
            core.decode(memory, BASE)


def test_notation():
    """表記: 数の前の字、負の数、レジスターリストのまとめ方。"""
    assert MOTOROLA.number(-2) == "-0x2"
    assert Notation(number_prefix="$").number(255) == "$FF"
    assert register_list(("d0", "d1", "d2", "d5", "a0", "a1")) == "d0-d2/d5/a0-a1"
    instruction = decode(FULL, 0x957C, 0x1234)
    assert text(instruction, Notation(number_prefix="$")) == "zfrob.k !$1234,d2"
