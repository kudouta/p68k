"""表の検査と生成（tools/generate_tables.py）の検査。

* 生成したモジュール（src/p68k/_tables.py）が、今の表（src/p68k/tables と src/p68k/cores.yaml）と合う
* 架空の表（tests/fixtures）を 1 か所ずつ壊すと、検査がそれを見つける（空振りしない）
"""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SPEC = importlib.util.spec_from_file_location(
    "generate_tables", ROOT / "tools" / "generate_tables.py"
)
generate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate)


def test_generated_module_is_up_to_date():
    """生成したモジュール（src/p68k/_tables.py）が、今の表と合う。"""
    expected = generate.render(generate.load())
    actual = generate.OUTPUT.read_text(encoding="utf-8")
    assert actual == expected, (
        "src/p68k/_tables.py が古い（tools/generate_tables.py で作り直す）"
    )


def test_fixture_tables_load():
    """架空の表が、検査を通って読める。"""
    tables = generate.load(FIXTURES / "tables", FIXTURES / "cores.yaml")
    assert len(tables["rows"]) >= 15
    assert set(tables["cores"]) == {"full", "small", "fixed"}


@pytest.fixture
def broken(tmp_path):
    """架空の表を写し、1 か所を置き換えて読む。

    Args:
        tmp_path (Path): pytest の一時フォルダー。

    Returns:
        callable: `load(file, old, new)`。置き換えて読み、見つかったエラーの並びを返す。
    """
    shutil.copytree(FIXTURES / "tables", tmp_path / "tables")
    shutil.copy(FIXTURES / "cores.yaml", tmp_path / "cores.yaml")

    def load(file, old, new):
        """ファイルの 1 か所を置き換えて読み、検査が止まることを確かめる。

        Args:
            file (str): 置き換えるファイル（一時フォルダーからの相対）。
            old (str): 元の字。
            new (str): 置き換える字。

        Returns:
            list[str]: 見つかったエラー。
        """
        path = tmp_path / file
        text = path.read_text(encoding="utf-8")
        assert old in text, f"{file} に {old!r} が無い（置き換えが空振り）"
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        with pytest.raises(generate.TableError) as e:
            generate.load(tmp_path / "tables", tmp_path / "cores.yaml")
        return e.value.problems

    return load


ROWS = "tables/instructions/base.yaml"
VECTORS = "tables/vectors.yaml"


@pytest.mark.parametrize(
    "file, old, new, message",
    [
        (ROWS, "    flow: next\n", "    flow: next\n    flavor: x\n", "知らないキー"),
        (ROWS, '"1001 reg:3 1 size:2 ea:6"', '"1001 reg:3 size:2 ea:6"', "幅の合計"),
        (ROWS, "    reads: [src, dst]\n", "", "reads が無い"),
        (ROWS, "    reads: [ay, ax]\n", "    reads: [ay]\n", "reads が"),
        (ROWS, "flow: branch", "flow: leap", "知らない flow"),
        (ROWS, "encoding: size_zz}", "encoding: size_one_zz}", "幅"),
        (
            ROWS,
            "modes: [rd, rind, rdisp, rix",
            "modes: [rd, zzz, rdisp, rix",
            "モードの表に無い",
        ),
        (
            ROWS,
            "access: rw}\n      ea:   {kind: ea",
            "access: x}\n      ea:   {kind: ea",
            "access",
        ),
        (
            ROWS,
            "{mode: rind, when: {size: [k, m]}}",
            "{mode: rind, when: {data: [k]}}",
            "条件",
        ),
        (
            ROWS,
            "size_from: size, modes: [rd, rind",
            "modes: [rd, rind",
            "長さがオペランドのサイズ",
        ),
        (ROWS, 'value: "10"', 'value: "1"', "reserved"),
        (ROWS, "equal_fields: [rp, rq]", "equal_fields: [rp, ea]", "equal_fields"),
        (ROWS, "files: [a3, a2, a1, a0, d3, d2, d1, d0]", "files: [a3, a2]", "files"),
        (ROWS, "bits: 24, words: 2", "bits: 40, words: 2", "bits と words"),
        (ROWS, 'asm: "zrsv {reg}"', 'asm: "zrsv {reg},{zz}"', "差し込み口"),
        (ROWS, 'asm: "zrsv {reg}"', 'asm: "zrsx {reg}"', "name で始まらない"),
        (ROWS, "as_mode: rdisp, access: r}", "as_mode: rel, access: r}", "as_mode"),
        (ROWS, "indirect: true", "indirect: 1", "indirect"),
        (ROWS, "source: [920]", "source: []", "source"),
        (
            ROWS,
            "data: {kind: immediate, bits: 24, words: 2}",
            "data: {kind: unsigned, bits: 24, words: 2, address: true}",
            "address は true だけで、モードの形の欄にだけ",
        ),
        (
            "tables/modes.yaml",
            "bits: 32, words: 2, address: true}",
            "bits: 32, words: 2, address: 1}",
            "address は true だけ",
        ),
        (
            "tables/modes.yaml",
            "addr: {kind: signed, bits: 16, words: 1, address: true}",
            "addr: {kind: signed, bits: 16, words: 1, address: true}\n"
            "        far: {kind: displacement, base: extension, bits: 16, words: 1, address: true}",
            "アドレスを決める欄",
        ),
        (
            "tables/modes.yaml",
            "disp: {kind: displacement, base: extension, bits: 16, words: 1, address: true}",
            "disp: {kind: displacement, bits: 16, words: 1, address: true}",
            "base が無い",
        ),
        ("tables/modes.yaml", 'register: "001"', 'register: "010"', "重なる"),
        (
            "tables/encodings.yaml",
            '{"0": d, "1": a}',
            '{"0": d, "11": a}',
            "幅がそろって",
        ),
        ("tables/sizes.yaml", "format: 2", "format: 1", "format: 2"),
        (ROWS, "special_case_of: zq", "special_case_of: zqq", "同じブロックに無い"),
        (ROWS, "special_case_of: zq", "special_case_of: znoq", "ほかの行の名前でない"),
        (
            ROWS,
            '"1100 000 0 01 000001"',
            '"1101 000 0 01 000001"',
            "特別な場合になっていない",
        ),
        (
            ROWS,
            '    asm: "znoq"\n',
            '    asm: "znoq"\n    flow: next\n  - name: znoq2\n    block: base\n'
            '    source: [934]\n    words: ["1100 000 0 01 000001"]\n'
            '    special_case_of: znoq\n    asm: "znoq2"\n',
            "重ねられない",
        ),
        ("tables/sizes.yaml", "pending: [v]", "pending: []", "サイズの表に無い字"),
        ("tables/sizes.yaml", "pending: [v]", "pending: [v, k]", "values にもある"),
        ("tables/sizes.yaml", "pending: [v]", "pending: v", "字の並びでない"),
        ("tables/sizes.yaml", "pending: [v]", "waiting: [v]", "pending は書いてもよい"),
        (
            "cores.yaml",
            "rules: {disp_zz: wide}",
            "rules: {disp_zz: narrow}",
            "バージョン",
        ),
        (VECTORS, "size: k", "size: h", "offsets の差"),
        (VECTORS, "size: k", "size: z", "size が"),
        (VECTORS, "size: k", "size: q", "size が"),
        (VECTORS, "holds: code", "holds: jump", "holds が"),
        (VECTORS, "offsets: [2, 2]", "offsets: [3, 3]", "同じ並び"),
        (
            VECTORS,
            "numbers: [1, 1], offsets: [2, 2]",
            "numbers: [0, 0], offsets: [0, 0]",
            "2 つの行にある",
        ),
        (VECTORS, "numbers: [2, 3]", "numbers: [3, 2]", "numbers と offsets"),
        (VECTORS, 'assignment: "Zz Unused"', 'assignment: ""', "assignment"),
        (VECTORS, 'assignment: "Zz Unused"', 'note: "x"', "キーが numbers"),
        (VECTORS, "  size: k\n", "", "キーが format と vectors"),
        (VECTORS, "source: [940]", "source: []", "source"),
        (
            "tables/rules.yaml",
            "extension: 16, size: k",
            "extension: 16, size: m",
            "16 ビット",
        ),
        (
            "tables/rules.yaml",
            "extension: 16, size: k",
            "extension: 16, size: q",
            "16 ビット",
        ),
        (
            "tables/rules.yaml",
            "extension: 16, size: k",
            "extension: 16, kind: k",
            "読み方が",
        ),
        ("cores.yaml", '{base: {data: "011"}}', '{base: {data: "01"}}', "fixed_fields"),
        ("cores.yaml", '{base: {data: "011"}}', '{base: {size: "01"}}', "fixed_fields"),
        (
            "cores.yaml",
            '{base: {data: "011"}}',
            '{ext_zz: {data: "011"}}',
            "コアに無い",
        ),
        (
            "cores.yaml",
            "rules: {disp_zz: wide}",
            "rules: {}",
            "バージョンを選んでいない",
        ),
        (
            "cores.yaml",
            "blocks: [base, ext_zz]",
            "blocks: [base, zzz]",
            "表に無いブロック",
        ),
        ("cores.yaml", "    address_bits: 32\n", "", "address_bits が無い"),
        ("cores.yaml", "address_bits: 32", "address_bits: 33", "address_bits が 1"),
        ("cores.yaml", "address_bits: 32", "address_bits: 0", "address_bits が 1"),
        ("cores.yaml", "address_bits: 32", 'address_bits: "32"', "address_bits が 1"),
        ("cores.yaml", "  bit_numbers:", "  bit_number:", "キーが"),
        ("cores.yaml", "{rz: r7}", "{Rz: r7}", "register_aliases が"),
        ("cores.yaml", "{rz: r7}", "[rz]", "register_aliases が"),
        ("cores.yaml", "data_sizes: [h, k, m]", "data_sizes: [h, q]", "data_sizes が"),
        ("cores.yaml", "data_sizes: [h, k, m]", "data_sizes: [h, h]", "data_sizes が"),
        ("cores.yaml", "data_sizes: [h, k, m]", "data_sizes: []", "data_sizes が"),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: [h]\n  float_formats: {}",
            "float_sizes が",
        ),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: [q]\n  float_formats: {}",
            "float_sizes が",
        ),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: []\n  float_formats: {m: {}}",
            "float_formats が",
        ),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: [z]\n  float_formats: {z: {exponent_bits: 1}}",
            "項目が読めない",
        ),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: [z]\n  float_formats: {z: {exponent_bits: 1, bias: 0,"
            " fraction_bits: 1, integer_bit: false, reserved_bits: 0,"
            " denormal_exponent: -1}}",
            "ビットの数",
        ),
        (
            "cores.yaml",
            "float_sizes: []\n  float_formats: {}",
            "float_sizes: [z]\n  float_formats: {z: {exponent_bits: 1, bias: 0,"
            " fraction_bits: 1, integer_bit: 0, reserved_bits: 0,"
            " denormal_exponent: -1}}",
            "項目が読めない",
        ),
        ("cores.yaml", "{zgo: zbaa}", "{zgo: zgo}", "instruction_aliases が"),
        ("cores.yaml", "{zgo: zbaa}", "{Zgo: zbaa}", "instruction_aliases が"),
        (
            "cores.yaml",
            "exchanged_operands: []",
            "exchanged_operands: [zgo]",
            "exchanged_operands が",
        ),
        (
            "cores.yaml",
            "exchanged_operands: []",
            "exchanged_operands: zbaa",
            "exchanged_operands が",
        ),
        (
            "cores.yaml",
            "exchanged_operands: []",
            "exchanged_operands: [zbaa, zbaa]",
            "exchanged_operands が",
        ),
        ("cores.yaml", "rewrites: {}", "rewrites: {zgo: [zbaa]}", "rewrites が"),
        ("cores.yaml", "rewrites: {}", "rewrites: {zbaa: [zbaa]}", "rewrites が"),
        ("cores.yaml", "rewrites: {}", "rewrites: {zbaa: []}", "rewrites が"),
        (
            "cores.yaml",
            "data_format_fields: []",
            "data_format_fields: [nothing]",
            "data_format_fields が",
        ),
        ("cores.yaml", "default_size: k", "default_size: q", "default_size が"),
        (
            "cores.yaml",
            "default_index_size: h",
            "default_index_size: 1",
            "default_index_size が",
        ),
        (
            "cores.yaml",
            "short_branch_letters: []",
            "short_branch_letters: [s, s]",
            "short_branch_letters が",
        ),
        ("cores.yaml", "  data_sizes: [h, k, m]\n", "", "キーが"),
        ("cores.yaml", "{field: data, operand: ea}", "{field: data}", "bit_numbers が"),
        (
            "cores.yaml",
            "{field: data, operand: ea}",
            "{field: reg, operand: ea}",
            "持つ行が無い",
        ),
        (
            "cores.yaml",
            "{field: data, operand: ea}",
            "{field: data, operand: reg}",
            "持つ行が無い",
        ),
    ],
)
def test_mistakes_are_found(broken, file, old, new, message):
    """架空の表を 1 か所ずつ壊すと、検査がそれを見つける。"""
    problems = broken(file, old, new)
    assert any(message in p for p in problems), problems


def test_word_helpers():
    """ワードのビットの並びの読み方、マスクと値、ワードの型の fix と rename。"""
    assert generate.word_fields("1010 reg:3 0 ea:6 00") == {"reg": 3, "ea": 6}
    with pytest.raises(generate.TableError):
        generate.word_fields("1010 reg:3 ea:6")
    word = generate.compile_word("1010 reg:3 0 ea:6 00")
    assert word["fields"] == {"reg": (9, 3), "ea": (2, 6)}
    assert word["mask"] == int("1111000100000011", 2)
    assert word["value"] == int("1010000000000000", 2)
    types = {"t": {"word": "a:4 0000 b:8", "fields": {"b": {"kind": "signed"}}}}
    text, fields = generate.expand(
        {"type": "t", "rename": {"b": "c"}, "fix": {"a": "1010"}}, types
    )
    assert text == "1010 0000 c:8" and set(fields) == {"c"}
    with pytest.raises(generate.TableError):
        generate.expand({"type": "t", "fix": {"a": "101"}}, types)


def test_vectors_are_optional(tmp_path):
    """例外ベクターの表は無くてもよい（無ければ vectors は None）。"""
    shutil.copytree(FIXTURES / "tables", tmp_path / "tables")
    (tmp_path / "tables" / "vectors.yaml").unlink()
    tables = generate.load(tmp_path / "tables", FIXTURES / "cores.yaml")
    assert tables["vectors"] is None
    vectors = generate.load(FIXTURES / "tables", FIXTURES / "cores.yaml")["vectors"]
    assert vectors["bytes"] == 2 and sorted(vectors["entries"]) == [0, 1, 2, 3]
    assert vectors["entries"][2] == {
        "offset": 4,
        "holds": "code",
        "assignment": "Zz Start",
    }
