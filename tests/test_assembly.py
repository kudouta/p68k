#!/usr/bin/env python3

"""行の段と組み立て（通常のソースの疑似命令。仕様 3.1、3.7、3.8、3.9、3.10、7 章）の検査。

ソースは、`|` で行を区切って書く。
"""

import tracemalloc

import pytest

from p68k._assembly import assemble_lines
from p68k._errors import SourceError
from p68k._lines import read
from p68k.frontend import cpu_names, make_core


def _program(chunks, cpu="68000"):
    """組み立てる。

    Args:
        chunks (str | list[str]): `|` で行を区切ったソースか、その並び（識別子は c1、c2、…）。
        cpu (str): コアの名前。

    Returns:
        Program: 組み立てた結果。
    """
    if isinstance(chunks, str):
        pairs = [(None, chunks.split("|"))]
    else:
        pairs = [(f"c{i}", c.split("|")) for i, c in enumerate(chunks, 1)]
    return assemble_lines(read(pairs, None, cpu_names()), make_core(cpu))


def _image(source, cpu="68000", fill=0):
    """組み立てて、始まりのアドレスとバイト列の 16 進を返す。

    Args:
        source (str | list[str]): ソース。
        cpu (str): コアの名前。
        fill (int): 隙間を埋める値。

    Returns:
        tuple[int, str]: 始まりのアドレスと、バイト列の 16 進。
    """
    start, data = _program(source, cpu).image(fill)
    return start, data.hex()


def _error(source, cpu="68000"):
    """組み立てのエラー。

    Args:
        source (str | list[str]): ソース。
        cpu (str): コアの名前。

    Returns:
        SourceError: エラー。
    """
    with pytest.raises(SourceError) as info:
        _program(source, cpu)
    return info.value


# --------------------------------------------------------------------------
# 行の形とラベル（仕様 3.1、3.3）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, image",
    [
        ("lab:| dc.b 1", (0, "01")),
        ("lab: dc.b 1", (0, "01")),
        ("lab:dc.b 1", (0, "01")),
        ("lab:\tdc.b\t1", (0, "01")),
        (" DC.W 1", (0, "0001")),
        (" dc.B 1 ; memo", (0, "01")),
        ("* memo| dc.b 1", (0, "01")),
        (" dc.b 1", (0, "01")),
    ],
)
def test_line_forms(source, image):
    """ラベルは `:` を続けて書く。疑似命令とサイズ指定は大小を問わない。"""
    assert _image(source) == image


@pytest.mark.parametrize(
    "source, message",
    [
        ("lab : dc.b 1", "write the label and ':' together ('lab:')"),
        ("a: b: dc.b 1", "only one label can be put on a line"),
        (".loop: dc.b 1", "local labels such as '.loop' are not available yet"),
        ("@loop:", "a name cannot start with '@' (@loop)"),
        ("..loop: dc.b 1", "'.' must be followed directly by"),
        ("lab.w: dc.b 1", "a label name cannot contain '.' (lab.w)"),
        ("org: dc.b 1", "'org' is reserved (directive) and cannot be defined"),
        ("Mod:", "'Mod' is reserved (operator)"),
        ("1: dc.b 1", "a label must be a name, not '1'"),
        ("foo dc.b 1", "a label needs ':' (write 'foo:')"),
        ("foo", "unknown directive 'foo'"),
        (" foo 1", "unknown directive 'foo'"),
        (" (1)", "expected a directive, not '('"),
    ],
)
def test_line_form_errors(source, message):
    """行の形のエラー（行の段）。"""
    error = _error(source)
    assert (error.line, error.related) == (1, ())
    assert message in str(error)


def test_second_definition_shows_the_first():
    """同じ名前の 2 度目の定義は、1 度目の行を示す。"""
    error = _error("lab: dc.b 1|lab:")
    assert error.line == 2
    assert error.related == ((None, 1, "lab: dc.b 1"),)
    assert "'lab' is already defined" in str(error)


@pytest.mark.parametrize(
    "source, word",
    [
        ("lab: org 0", "org"),
        ("lab: balign 2", "balign"),
        ("lab: even", "even"),
        ("lab: end", "end"),
        ("lab: x equ 1", "equ"),
    ],
)
def test_lines_that_cannot_take_a_label(source, word):
    """`org`・`balign`・`even`・`end`・`equ` には、ラベルを付けられない。"""
    assert f"a label cannot be put on a line of {word!r}" in str(_error(source))


@pytest.mark.parametrize(
    "source, message",
    [
        (" dc.b'abc'", "put a blank between 'dc.b' and \"'abc'\""),
        (" dc.b-1", "put a blank between 'dc.b' and '-'"),
        (" dc.b(1)", "put a blank"),
        (" org-2", "put a blank between 'org' and '-'"),
        (" even-1", "put a blank"),
        (" end-1", "put a blank"),
        ("X equ-3", "put a blank between 'equ' and '-'"),
        ("X equ'AB'", "put a blank"),
        (" dc.b1", "unknown size letter '.b1'"),
        (" dc .w 1", "'dc' needs a size letter"),
        (" dc . w 1", "'.' must be followed directly by a size letter or a name"),
    ],
)
def test_blank_after_the_directive(source, message):
    """疑似命令の名前（とサイズ指定）の後ろには、空白か行の終わりが要る。"""
    assert message in str(_error(source))


# --------------------------------------------------------------------------
# サイズ指定
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        (" dc 1", "'dc' needs a size letter"),
        (" ds 4", "'ds' needs a size letter"),
        (" dcb 3", "'dcb' needs a size letter"),
        (" org.w 0", "'org' takes no size letter"),
        (" even.w", "'even' takes no size letter"),
        (" balign.b 2", "'balign' takes no size letter"),
        (" end.w", "'end' takes no size letter"),
        ("X equ.w 1", "'equ' takes no size letter"),
        (" dc.p 1", "'dc.p' is not available; dc takes .b, .w, .l, .s, .d or .x"),
        (" dcb.d 1,1", "'dcb.d' is not available; dcb takes .b, .w or .l"),
        (" dc.q 1", "unknown size letter '.q'"),
    ],
)
def test_size_letters(source, message):
    """`dc`・`ds`・`dcb` はサイズ指定が要り、ほかの疑似命令には付けられない。"""
    assert message in str(_error(source))


def test_ds_takes_every_size_letter():
    """`ds` は、サイズの表のどの字も単位にできる（値を置かないので、意味は変わらない）。"""
    assert _image(" ds.x 1| dc.b 1") == (0, "00" * 12 + "01")


# --------------------------------------------------------------------------
# dc（仕様 3.7、3.8、7.1）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, data",
    [
        (" dc.b 1,2,3", "010203"),
        (" dc.w 1,-1", "0001ffff"),
        (" dc.l 0x12345678", "12345678"),
        (" dc.b -128,255", "80ff"),
        (" dc.w -32768,65535", "8000ffff"),
        (" dc.l -2147483648,4294967295", "80000000ffffffff"),
        (" dc.b 'abc',0", "61626300"),
        (" dc.b 'a;b'", "613b62"),
        (" dc.w 'AB'", "4142"),
        (" dc.l 'ABCD','EFGH'", "4142434445464748"),
        (" dc.w 'A'+1", "0042"),
        (" dc.w ('A')", "0041"),
        (" dc.b 'caf\\x8E'", "6361668e"),
        ("X equ 3| dc.l X*2", "00000006"),
        (" dc.b fin-top|top:| dc.b 1,2|fin:", "0201 02".replace(" ", "")),
        (" dc.l *| dc.l *", "0000000000000004"),
    ],
)
def test_dc(source, data):
    """値を並べる。文字列だけの値は字を並べ、式の一部なら数。"""
    assert _image(source)[1] == data


@pytest.mark.parametrize(
    "source, message",
    [
        (" dc.b", "'dc.b' needs at least one value"),
        (" dc.b;comment", "'dc.b' needs at least one value"),
        (" dc.b 1,,2", "a value is missing"),
        (" dc.b 1,", "a value is missing"),
        (" dc.b ,1", "a value is missing"),
        (" dc.w 1 2", "unexpected '2' after the value"),
        (" dc.w 1+", "the expression ends where a value is expected"),
        (" dc.w 'A'", "the string length 1 is not a multiple of 2 for dc.w"),
        (" dc.l 'ABCDEF'", "not a multiple of 4 for dc.l"),
        (" dc.b 'a' 'b'", "a string cannot follow"),
        (" dc.b 300", "300 does not fit in dc.b (-128 to 255)"),
        (" dc.b -129", "does not fit in dc.b"),
        (" dc.w 65536", "does not fit in dc.w (-32768 to 65535)"),
        (" dc.l 4294967296", "does not fit in dc.l"),
        ("size equ 300| dc.b size", "300 does not fit in dc.b"),
    ],
)
def test_dc_errors(source, message):
    """値のエラーと、印の無い値の範囲（行の段）。"""
    error = _error(source)
    assert error.line == len(source.split("|"))
    assert message in str(error), str(error)


def test_marked_values_are_checked_in_the_final_pass():
    """印の付いた値の範囲は、最後のパスで確かめる。"""
    error = _error("top:| dc.b fin-top| ds.b 300|fin:")
    assert error.line == 2
    assert "301 does not fit in dc.b" in str(error)


def test_values_are_checked_from_the_left():
    """同じ行の値のエラーは、左のもの。"""
    error = _error(" dc.b fin, 300|fin:")
    assert "300 does not fit" in str(error)
    error = _error(" dc.b fin+253, fin+254|fin:")
    assert "256 does not fit" in str(error)


# --------------------------------------------------------------------------
# ds・dcb（仕様 7 章）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, image",
    [
        (" ds.l 4", (0, "00" * 16)),
        (" ds.w 0", (0, "")),
        (" org 0x1000|lab: ds.w 0", (0, "")),
        ("N equ 2| ds.w N| dc.b 1", (0, "0000000001")),
        (" dcb.w 3,0x4E71", (0, "4e71" * 3)),
        (" dcb.b 2", (0, "0000")),
        (" dcb.w 3,('A')", (0, "0041" * 3)),
        (" dcb.b 0,0xFF", (0, "")),
        (" dcb.b 2,fin|fin:", (0, "0202")),
    ],
)
def test_ds_and_dcb(source, image):
    """`ds` は 0 で埋め、`dcb` は値を並べる（値を省けば 0）。"""
    assert _image(source) == image


@pytest.mark.parametrize(
    "source, message",
    [
        (" ds.b -1", "the count must not be negative, not -1"),
        (" dcb.b -1,0", "the count must not be negative"),
        (" ds.b", "'ds' needs a value"),
        (" ds.b 1,2", "unexpected ','"),
        (" ds.w lab|lab:", "'lab' is not a constant defined before this line"),
        (" ds.b 1/0", "division by zero"),
        (" dcb.b 3,'AB'", "a string cannot be used here; write ('AB') for its value"),
        (" dcb.w 3,'A'", "a string cannot be used here"),
        (" dcb.b 0,256", "256 does not fit in dcb.b (-128 to 255)"),
        (" dcb.b 2,", "a value is missing"),
        (" dcb.b 2,1,2", "unexpected ','"),
        (" ds.b 1<<100", "bytes do not fit in the address range (0 to 0xffffff)"),
        (" ds.b 0x1000001", "16777217 bytes do not fit"),
    ],
)
def test_ds_and_dcb_errors(source, message):
    """個数は前で定義した定数だけで、負ならエラー。`dcb` の値に文字列だけは書けない。"""
    assert message in str(_error(source)), str(_error(source))


def test_dcb_value_is_checked_with_count_zero():
    """個数 0 の `dcb` も、値の名前を確かめる。"""
    assert "undefined name 'undef'" in str(_error(" dcb.b 0,undef"))


def test_ds_of_the_whole_address_range():
    """68030 では、アドレスの幅に入る大きな `ds` は、行の段のエラーにならない（16 MiB のエラー）。"""
    error = _error(" ds.b 0x1000001", cpu="68030")
    assert "larger than 16 MiB" in str(error)
    assert error.related == ()


# --------------------------------------------------------------------------
# balign・even（仕様 7 章）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, image",
    [
        (" org 0x1001| balign 4", (0x1001, "000000")),
        (" org 0x1001| balign 4,0xFF", (0x1001, "ffffff")),
        (" org 0x1001| balign 4,-1", (0x1001, "ffffff")),
        (" org 0x1000| balign 4| dc.b 1", (0x1000, "01")),
        (" dc.b 1| balign 1| dc.b 2", (0, "0102")),
        (" dc.b 1| even| dc.b 2", (0, "010002")),
        (" dc.b 1,2| even| dc.b 3", (0, "010203")),
        ("A equ 8| dc.b 1| balign A", (0, "01" + "00" * 7)),
    ],
)
def test_align(source, image):
    """アドレスが数の倍数になるまで埋める。埋めたバイトも置いたバイト。"""
    assert _image(source) == image


@pytest.mark.parametrize(
    "source, message",
    [
        (" balign 0", "'balign' takes a power of two (1, 2, 4, ...), not 0"),
        (" balign 3", "not 3"),
        (" balign -2", "not -2"),
        (" balign", "'balign' needs a value"),
        (" balign lab|lab:", "'lab' is not a constant defined before this line"),
        (" balign 4,'A'", "a string cannot be used here"),
        (" balign 4,256", "256 does not fit in the fill value (-128 to 255)"),
        (" balign 4,fin|fin:", "'fin' is not a constant"),
        (" balign 4,1,2", "unexpected ','"),
        (
            " balign 1<<127",
            "'balign 170141183460469231731687303715884105728' is larger",
        ),
        (" even 2", "'even' takes no operand"),
    ],
)
def test_align_errors(source, message):
    """数は 1 以上の 2 の累乗で、数と埋める値は前で定義した定数だけ。"""
    assert message in str(_error(source))


def test_balign_of_the_address_range():
    """コアのアドレスの幅と同じ大きさのそろえは読む。"""
    assert _image(" balign 0x1000000") == (0, "")
    assert "is larger than" in str(_error(" balign 0x2000000"))


# --------------------------------------------------------------------------
# org（仕様 3.7）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, image",
    [
        (" org 0x100000| dc.w 1", (0x100000, "0001")),
        (" org 0x1001| dc.b 1", (0x1001, "01")),
        (
            " org 0| dc.b 1| org 8| dc.b 2| org 4| dc.b 3",
            (0, "0100000003000000" + "02"),
        ),
        (" org 0x1000", (0, "")),
        ("X equ 0x10| org X+1| dc.b 1", (0x11, "01")),
    ],
)
def test_org(source, image):
    """置く場所を変える。隙間に後ろの `org` で戻って置ける。"""
    assert _image(source) == image


def test_fill():
    """隙間は `fill` で埋める。"""
    assert _image(" org 0| dc.b 1| org 4| dc.b 2", fill=0xFF) == (0, "01ffffff02")


@pytest.mark.parametrize(
    "source, message",
    [
        (" org lab|lab:", "'lab' is not a constant defined before this line"),
        (
            " org *+16",
            "the current address '*' is not a constant defined before this line;"
            " to leave room, write ds.b with the count",
        ),
        (" org 1/0", "division by zero"),
        (" org", "'org' needs a value"),
        (" org -2", "the address -0x2 is outside the address range (0 to 0xffffff)"),
        (" org 0x1000000", "the address 0x1000000 is outside"),
        (" org 1,2", "unexpected ','"),
    ],
)
def test_org_errors(source, message):
    """`org` は前で定義した定数だけで、コアのアドレスの幅に入る（行の段）。"""
    error = _error(source)
    assert error.line == 1
    assert message in str(error)


def test_org_of_68030():
    """68030 のアドレスの幅は 32 ビット。"""
    assert _image(" org 0xFFFFFFFE| dc.b 1,2", cpu="68030") == (0xFFFFFFFE, "0102")
    assert "outside" in str(_error(" org 0x100000000", cpu="68030"))


# --------------------------------------------------------------------------
# equ（仕様 6.8、7 章）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, message",
    [
        ("X equ", "'equ' needs a value"),
        ("X equ 1/0", "division by zero"),
        ("org equ 1", "'org' is reserved (directive) and cannot be defined"),
        ("x.w equ 1", "a name cannot contain '.' (x.w)"),
        (".x equ 1", "local labels such as '.x' are not available yet"),
        ("@x equ 1", "a name cannot start with '@' (@x)"),
        (" equ 1", "unknown directive 'equ'"),
        ("x set 1", "'set' is not available: use 'equ' for a value given once"),
        (" set 1", "'set' is not available"),
        (" align 4", "'align' is not available: write 'balign' with a byte count"),
    ],
)
def test_equ_errors(source, message):
    """`equ` のエラーと、直し方を示すワード。"""
    assert message in str(_error(source))


@pytest.mark.parametrize("source", [" rsreset", " rsset 4"])
def test_structure_counter_is_not_a_directive(source):
    """`rs`・`rsreset`・`rsset` は作らない。疑似命令として書けば、知らない疑似命令のエラー。"""
    assert "unknown directive" in str(_error(source))


@pytest.mark.parametrize("word", ["rs", "rsreset", "rsset"])
def test_structure_counter_words_are_names(word):
    """`rs`・`rsreset`・`rsset` は、名前にできる。"""
    assert _image(f"{word}: nop| bra {word}") == (0, "4e7160fc")
    assert _image(f"{word} equ 3| dc.w {word}") == (0, "0003")


@pytest.mark.parametrize(
    "source", ["X equ 1/0| if X| endif", "X equ 1/0| org X", "X equ 1+| if X| endif"]
)
def test_failed_equ_is_reported_at_its_line(source):
    """右辺のエラーで定義できなかった `equ` を後ろの定数だけの所で引くと、`equ` の行のエラー。"""
    error = _error(source)
    assert error.line == 1


@pytest.mark.parametrize(
    "source, line, message",
    [
        ("Y equ lab+1/0|lab:", 1, "division by zero"),
        ("X equ 1/(fin-fin)|Y equ X+5| dc.w Y|fin:", 1, "division by zero"),
        (" dc.w Y|Y equ lab+1/0|lab:", 2, "division by zero"),
    ],
)
def test_equ_that_cannot_be_calculated_in_the_final_pass(source, line, message):
    """最後のパスでも計算できない `equ` は、引いていなくても、その `equ` の行のエラー。"""
    error = _error(source)
    assert error.line == line
    assert message in str(error)


# --------------------------------------------------------------------------
# end（仕様 7.4）
# --------------------------------------------------------------------------


def test_end():
    """`end` の後ろは読まない。"""
    assert _image(" dc.b 1| end| dc.b 2| foo bar") == (0, "01")
    assert _image([" dc.b 1| end| memo", "; c|"]) == (0, "01")


@pytest.mark.parametrize(
    "source, message",
    [(" end 1", "'end' takes no operand"), ("x: end", "a label cannot be put")],
)
def test_end_errors(source, message):
    """`end` に式とラベルは付けられない（行の段）。"""
    assert message in str(_error(source))


# --------------------------------------------------------------------------
# 置く所（仕様 3.7）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, line, related",
    [
        (" org 0|lab: dc.l 1| org 2| dc.w 2", 4, 2),
        (" org 0| dc.l 1| dc.l 2| org 2| dc.l 3", 5, 2),
        (" org 2| dc.w 2| org 0| dc.l 1", 4, 2),
        (" org 1| even| org 1| dc.b 1", 4, 2),
        (" org 0| ds.b 4| org 3| dc.b 1", 4, 2),
    ],
)
def test_overlap(source, line, related):
    """前に置いたバイトと同じ所に置くのはエラー。後ろの行に出し、前に置いた行を示す。"""
    error = _error(source)
    assert error.line == line
    assert [r[1] for r in error.related] == [related]
    assert "these bytes overlap bytes placed by another line" in str(error)


@pytest.mark.parametrize(
    "source", [" org 0| dc.b 1| org 0| ds.w 0", " org 0| dc.b 1| org 0| dcb.b 0,1"]
)
def test_zero_length_lines_do_not_overlap(source):
    """長さ 0 の行は、置くバイトが無いので重ならない。"""
    assert _image(source) == (0, "01")


@pytest.mark.parametrize(
    "source, line, message",
    [
        (" org 0xFFFFFE| dc.b 1,2| dc.b 3", 3, "bytes are placed up to 0x1000000"),
        (" org 0xFFFFFF| dc.w 1", 2, "bytes are placed up to 0x1000000"),
        (" org 0xFFFFFE| dc.b 1,2|lab:", 3, "the label 'lab' is at 0x1000000"),
        (" org 0xFFFFFE| dc.b 1,2| ds.w 0", 3, "the line is placed at 0x1000000"),
        (" org 0xFFFFFE| dc.b 1,2| even", 3, "the line is placed at 0x1000000"),
    ],
)
def test_address_width(source, line, message):
    """前の行のアドレスに依る置く所とラベルの値は、最後のパスでアドレスの幅を確かめる。"""
    error = _error(source)
    assert error.line == line
    assert message in str(error)
    assert "outside the address range (0 to 0xffffff)" in str(error)


def test_address_width_is_checked_after_names():
    """名前の段のエラーが先（`undef` の行）。"""
    error = _error(" org 0xFFFFFE| ds.b 4| dc.l undef")
    assert (error.line, "undefined name 'undef'" in str(error)) == (3, True)


def test_output_of_16_mib():
    """ちょうど 16 MiB は読み、超えれば、いちばん低い行と高い行を示す。"""
    source = " org 0| dc.b 1| org 0xFFFFFF| dc.b 2"
    assert _image(source, cpu="68030")[0] == 0
    error = _error(" org 0| dc.b 1| org 0x1000000| dc.b 2", cpu="68030")
    assert error.line == 4
    assert error.related == ((None, 2, " dc.b 1"),)
    assert "the output from 0x0 to 0x1000000 is larger than 16 MiB" in str(error)


@pytest.mark.parametrize(
    "source",
    [
        " ds.b 0x8000000",
        " dcb.l 0x2000000,1",
        " org 1| balign 0x8000000",
        " ds.b 0xC00000| ds.b 0xC00000| ds.b 0xC00000| ds.b 0xC00000",
    ],
)
def test_too_large_output_is_refused_before_it_is_built(source):
    """16 MiB を超える `ds`・`dcb`・`balign` は、バイト列を作る前に断る。"""
    tracemalloc.start()
    try:
        error = _error(source, cpu="68030")
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert "larger than 16 MiB" in str(error)
    assert peak < 1 << 23


def test_output_of_16_mib_written_high_first():
    """高いアドレスの行を先に書けば、`related` は高いアドレスの行。"""
    error = _error(" org 0x1000000| dc.b 2| org 0| dc.b 1", cpu="68030")
    assert error.line == 4
    assert error.related == ((None, 2, " dc.b 2"),)


# --------------------------------------------------------------------------
# エラーの段の順（仕様 3.9）
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, line, message",
    [
        (" dc.b 300| endif", 2, "without a matching if"),
        (" dc.b undef| dc.b 300", 2, "300 does not fit"),
        (" dc.b fin| ds.b 300|fin:| dc.b undef", 4, "undefined name"),
        (" dc.b '\\q'| ifdef x y| endif", 2, "takes one name"),
    ],
)
def test_stages(source, line, message):
    """条件の段、行の段、名前の段、最後のパスの順。"""
    error = _error(source)
    assert error.line == line
    assert message in str(error)


# --------------------------------------------------------------------------
# 行ごとの結果（仕様 3.10）
# --------------------------------------------------------------------------


def _fields(result):
    """結果の、値のある項目。

    Args:
        result (Result): 1 行の結果。

    Returns:
        dict: 項目の名前と値（行は除く）。
    """
    return {k: v for k, v in vars(result).items() if v is not None and k != "line"}


def test_results():
    """どの行も、ちょうど 1 つの結果にする。"""
    source = (
        "; memo| org 0x10|lab: dc.b 1|X equ lab+1|N equ 2| if 0| dc.b 2| else"
        "| ds.b 2| endif| balign 4,1|fin:| dcb.b 2,7| end| junk"
    )
    results = _program(source).results
    assert [_fields(r) for r in results] == [
        {"kind": "blank"},
        {"kind": "org", "address": 0x10},
        {"kind": "data", "label": "lab", "address": 0x10, "data": b"\x01"},
        {"kind": "definition", "name": "X", "value": 0x11},
        {"kind": "definition", "name": "N", "value": 2},
        {"kind": "condition", "taken": False},
        {"kind": "false_branch"},
        {"kind": "condition", "taken": True},
        {"kind": "area", "address": 0x11, "data": b"\x00\x00"},
        {"kind": "condition"},
        {"kind": "align", "address": 0x13, "data": b"\x01"},
        {"kind": "label", "label": "fin", "address": 0x14},
        {"kind": "data", "address": 0x14, "data": b"\x07\x07"},
        {"kind": "end"},
        {"kind": "after_end"},
    ]
    assert [r.line.number for r in results] == list(range(1, 16))


def test_header_result():
    """1 行目のヘッダー行は、種類「ヘッダー行」にする。"""
    results = _program(";!p68k 68000| dc.b 1").results
    assert _fields(results[0]) == {"kind": "header", "core": "68000"}


def test_results_across_chunks():
    """チャンクをまたいでラベルを引ける。結果は行ごとに 1 つ。"""
    results = _program(["top:| dc.w fin", " dc.b 1|fin:"]).results
    assert [(r.line.source, r.line.number) for r in results] == [
        ("c1", 1),
        ("c1", 2),
        ("c2", 1),
        ("c2", 2),
    ]
    assert results[1].data == b"\x00\x03"
