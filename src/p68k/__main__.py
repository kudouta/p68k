#!/usr/bin/env python3

"""CLI（config の形は docs/config.md）。

    p68k walk -c config.py              # 入口からたどり、データの範囲を config の形で出す
    p68k disasm -c config.py -o out.s   # 組み直せるソースを出す
    p68k asm -f out.s -o out.bin        # ソースを組み立てる

config は Python のモジュール（ファイルのパスかモジュールの名前）。使うキーは docs/config.md。
"""

import argparse
import importlib
import importlib.util
import os
import sys
from dataclasses import dataclass, field

from p68k import __about__, frontend
from p68k._errors import SourceError
from p68k._listing import DEFAULT_CHARACTERS, check_characters


class ConfigError(Exception):
    """config か引数が使えない。"""


def _number(text):
    """数の字を読む（Python の整数の書き方）。

    Args:
        text (str): 数の字。

    Returns:
        int: 数。

    Raises:
        argparse.ArgumentTypeError: 数でない。
    """
    try:
        return int(text, 0)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None


def _dict_key(module, key):
    """config のキーの値を、dict として取り出す。

    Args:
        module (module): 読んだ config。
        key (str): キーの名前。

    Returns:
        dict | None: 値の写し（キーが無ければ None）。

    Raises:
        ConfigError: dict でない。
    """
    if not hasattr(module, key):
        return None
    value = getattr(module, key)
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a dict: {value!r}")
    return dict(value)


def _list_key(module, key):
    """config のキーの値を、list か tuple として取り出す。

    Args:
        module (module): 読んだ config。
        key (str): キーの名前。

    Returns:
        list: 値の写し（キーが無ければ空）。

    Raises:
        ConfigError: list でも tuple でもない。
    """
    value = getattr(module, key, [])
    if not isinstance(value, (list, tuple)):
        raise ConfigError(f"{key} must be a list: {value!r}")
    return list(value)


def load_config(path):
    """config を Python のモジュールとして読む。

    Args:
        path (str): ファイルのパスか、モジュールの名前。

    Returns:
        module: 読んだモジュール。

    Raises:
        ConfigError: 読めない。
    """
    if os.path.exists(path):
        spec = importlib.util.spec_from_file_location("p68k_config", path)
        if spec is None or spec.loader is None:
            raise ConfigError(f"cannot load config: {path}")
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception as e:
            raise ConfigError(f"cannot load config: {path}: {e}") from e
        return module
    name = path.removesuffix(".py")
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError:
        raise ConfigError(f"config not found: {path}") from None


def load_bins(bins):
    """`bins`（[(パス, アドレス), …]）のファイルを読み、1 つの続いたバイト列にする。

    Args:
        bins (list[tuple[str, int]]): ファイルのパスと、置くアドレス。
            例: `[("lo.bin", 0), ("hi.bin", 65536)]`

    Returns:
        tuple[int, bytes]: 先頭のアドレスとバイト列。

    Raises:
        ConfigError: 読めないか、置いた所が続いていない。
    """
    if not isinstance(bins, (list, tuple)):
        raise ConfigError(f"bins must be a list of (path, address): {bins!r}")
    pieces = []
    for item in bins:
        try:
            path, address = item
        except (TypeError, ValueError):
            raise ConfigError(f"bins items must be (path, address): {item!r}") from None
        if not isinstance(address, int) or address < 0:
            raise ConfigError(f"invalid bins address: {address!r}")
        try:
            with open(path, "rb") as f:
                pieces.append((address, f.read()))
        except OSError as e:
            raise ConfigError(f"cannot read bins file: {path}: {e}") from None
    if not pieces:
        raise ConfigError("bins is empty")
    pieces.sort()
    start, data = pieces[0][0], pieces[0][1]
    for address, more in pieces[1:]:
        if address != start + len(data):
            raise ConfigError(
                f"bins are not contiguous ({address:#x} does not follow the previous file)"
            )
        data += more
    return start, data


@dataclass
class Settings:
    """config と引数を合わせた結果。キーの意味は、ここだけで決める。

    Attributes:
        data (bytes): バイト列。
        base (int): 先頭のアドレス。
        cpu (str): コアの名前。
        entries (list[int]): 入口（config の `entry` に、引数の `-e` を足したもの）。
        data_ranges (list): データの範囲（`data`）。
        labels (dict | None): ラベルの名前。
        comments (dict | None): コメント。
        equ (dict | None): バイト列の外のアドレスと名前。
        characters (tuple[str, ...]): 文字の表（`chr`）。
        next_words (dict | None): 代わりの読み方の範囲。
        address_bits (int): walk で飛び先を見るときのアドレスの幅。
        call_seeds (int): walk で、呼ばれる数がこれ以上の所を入口に足す（0 なら足さない）。
        follow (list): walk で、オペランドのアドレスもたどる `(命令の名前, レジスター)`。
        vectors (int | dict): 例外ベクター（数か、`base` と `count`）。0 なら読まない。
    """

    data: bytes = b""
    base: int = 0
    cpu: str = frontend.DEFAULT_CPU
    entries: list = field(default_factory=list)
    data_ranges: list = field(default_factory=list)
    labels: dict | None = None
    comments: dict | None = None
    equ: dict | None = None
    characters: tuple = DEFAULT_CHARACTERS
    next_words: dict | None = None
    address_bits: int = frontend.ADDRESS_BITS
    call_seeds: int = 0
    follow: list = field(default_factory=list)
    vectors: int | dict = 0


def resolve(args):
    """config と引数を合わせる。引数の `--cpu`・`-b` は config より先に使い、`-e` は足す。

    Args:
        args (argparse.Namespace): 引数（`input`、`base`、`config`、`cpu`、`entry`）。

    Returns:
        Settings: 合わせた結果。

    Raises:
        ConfigError: 使えない。
    """
    settings = Settings()
    module = load_config(args.config) if getattr(args, "config", None) else None
    if module is not None:
        if hasattr(module, "bins"):
            settings.base, settings.data = load_bins(module.bins)
        settings.cpu = getattr(module, "cpu", settings.cpu)
        settings.entries = _list_key(module, "entry")
        settings.data_ranges = _list_key(module, "data")
        settings.labels = _dict_key(module, "labels")
        settings.comments = _dict_key(module, "comments")
        settings.equ = _dict_key(module, "equ")
        if hasattr(module, "chr"):
            try:
                settings.characters = check_characters(module.chr)
            except (TypeError, ValueError):
                raise ConfigError("chr must be a sequence of 256 strings") from None
        settings.next_words = _dict_key(module, "next_words")
        settings.address_bits = getattr(module, "address_bits", settings.address_bits)
        settings.call_seeds = getattr(module, "call_seeds", settings.call_seeds)
        settings.follow = _list_key(module, "follow")
        settings.vectors = getattr(module, "vectors", settings.vectors)
    if getattr(args, "input", None):
        try:
            with open(args.input, "rb") as f:
                settings.data = f.read()
        except OSError as e:
            raise ConfigError(f"cannot read file: {args.input}: {e}") from None
        settings.base = 0
    if getattr(args, "base", None) is not None:
        settings.base = args.base
    if not settings.data:
        raise ConfigError("no input bytes (give -i, or bins in the config)")
    if getattr(args, "cpu", None):
        settings.cpu = args.cpu
    settings.entries += getattr(args, "entry", None) or []
    for value in settings.entries:
        if not isinstance(value, int):
            raise ConfigError(f"entry must be a number: {value!r}")
    return settings


def command_walk(args):
    """walk: 入口からたどり、データの範囲を config の形で出す。

    たどれなかった所（読めないワード、飛び先の分からない命令、バイト列の外への飛び先、命令の途中から
    始まる命令）は、`# ` で始まる行で知らせる。Python のコメントなので、出力をそのまま config に
    写せる。

    Args:
        args (argparse.Namespace): 引数。
    """
    settings = resolve(args)
    if not settings.entries and not settings.vectors:
        raise ConfigError(
            "no entry points (give entry or vectors in the config, or -e)"
        )
    image = frontend.Image(
        settings.data,
        settings.base,
        settings.cpu,
        settings.next_words,
        address_bits=settings.address_bits,
    )
    result = image.walk(
        settings.entries, settings.call_seeds, settings.follow, settings.vectors
    )
    print(
        f"# walk: {len(result.instructions)} instructions, {result.covered()} bytes"
        f" (of {len(image.data)} bytes)"
    )
    if settings.call_seeds:
        print(
            f"# walk: {len(image.call_seeds(settings.call_seeds))} call targets as entry points"
        )
    _report("unreadable", sorted(result.unreadable))
    _report("unresolved", sorted(result.unresolved))
    _report("outside", sorted(t for _, t in result.outside))
    _report("overlaps", sorted(b for _, b in result.overlaps))
    print("data = [")
    for low, high in image.data_ranges(result):
        print(f"    [0x{low:08X}, 0x{high:08X}],")
    print("]")


def _report(name, addresses):
    """アドレスの並びを、`# 名前:` の行で知らせる。

    Args:
        name (str): 名前。
        addresses (list[int]): アドレス。
    """
    if addresses:
        print(f"# {name}: " + " ".join(f"0x{a:08X}" for a in addresses))


def command_disasm(args):
    """disasm: 組み直せるソースを出す。

    Args:
        args (argparse.Namespace): 引数。
    """
    settings = resolve(args)
    text = frontend.disassemble(
        settings.data,
        settings.base,
        settings.data_ranges,
        cpu=settings.cpu,
        next_words=settings.next_words,
        entries=settings.entries,
        labels=settings.labels,
        comments=settings.comments,
        characters=settings.characters,
        dump=not args.nodump,
        equ=settings.equ,
        vectors=settings.vectors,
        output_range=args.range,
        as_code=args.code,
    )
    _write_text(args.output, text)


def command_asm(args):
    """asm: ソースを組み立てる。

    Args:
        args (argparse.Namespace): 引数。
    """
    try:
        with open(args.file, encoding="utf-8") as f:
            source = f.read()
    except OSError as e:
        raise ConfigError(f"cannot read source: {args.file}: {e}") from None
    start, image = frontend.assemble(source, cpu=args.cpu)
    with open(args.output, "wb") as f:
        f.write(image)
    print(f"# asm: {len(image)} bytes at 0x{start:08X}", file=sys.stderr)


def _write_text(path, text):
    """テキストを書く（パスが無ければ標準出力）。ソースのアセンブラと同じく UTF-8 で書く。

    Args:
        path (str | None): ファイルのパス。
        text (str): 書くテキスト。
    """
    if path is None:
        sys.stdout.write(text)
        return
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _add_input(parser):
    """バイト列と config の引数を足す。

    Args:
        parser (argparse.ArgumentParser): 足す先。
    """
    parser.add_argument(
        "-i", "--input", help="input file (instead of bins in the config)"
    )
    parser.add_argument(
        "-b",
        "--base",
        type=_number,
        default=None,
        help="address of the first input byte (default: 0)",
    )
    parser.add_argument("-c", "--config", help="config (a Python module)")
    parser.add_argument(
        "--cpu",
        choices=frontend.cpu_names(),
        help=f"core (default: {frontend.DEFAULT_CPU})",
    )


class _HelpFormatter(argparse.HelpFormatter):
    """ヘルプの書き方を、Python のバージョンによらず同じにする。

    Python 3.13 から、値を取る引数を `-f, --file FILE` と書くようになった（3.12 までは
    `-f FILE, --file FILE`）。文書のヘルプの例が、どのバージョンでも出力と同じになるよう、
    3.13 の形にそろえる。
    """

    def _format_action_invocation(self, action):
        """引数の書き方（ヘルプの左の欄）を作る。

        Args:
            action (argparse.Action): 引数。

        Returns:
            str: 書き方。
        """
        if not action.option_strings or action.nargs == 0:
            return super()._format_action_invocation(action)
        metavar = self._format_args(
            action, self._get_default_metavar_for_optional(action)
        )
        return ", ".join(action.option_strings) + " " + metavar


def build_parser():
    """引数の読み方を作る。

    Returns:
        argparse.ArgumentParser: 引数の読み方。
    """
    parser = argparse.ArgumentParser(
        prog="p68k",
        formatter_class=_HelpFormatter,
        description=f"68000 family disassembler and assembler v{__about__.__version__}",
    )
    commands = parser.add_subparsers()

    def add_command(name, text):
        """サブコマンドを足す（ヘルプの書き方をそろえて）。

        Args:
            name (str): サブコマンドの名前。
            text (str): 一覧に出す説明。

        Returns:
            argparse.ArgumentParser: サブコマンドの引数の読み方。
        """
        return commands.add_parser(name, help=text, formatter_class=_HelpFormatter)

    p = add_command("disasm", "write source that reassembles to the input")
    _add_input(p)
    p.add_argument(
        "-r",
        "--range",
        type=_number,
        nargs=2,
        metavar=("FROM", "TO"),
        help="output only these addresses (TO is included)",
    )
    p.add_argument(
        "--code",
        action="store_true",
        help="read the output range as instructions, ignoring data in the config",
    )
    p.add_argument(
        "-n", "--nodump", action="store_true", help="omit the address and word comments"
    )
    p.add_argument("-o", "--output", help="output file (default: standard output)")
    p.set_defaults(handler=command_disasm)

    p = add_command("walk", "trace from the entry points and report the data ranges")
    _add_input(p)
    p.add_argument(
        "-e",
        "--entry",
        type=_number,
        action="append",
        help="entry point address (repeatable)",
    )
    p.set_defaults(handler=command_walk)

    p = add_command("asm", "assemble a source file")
    p.add_argument("-f", "--file", required=True, help="source file")
    p.add_argument("-o", "--output", required=True, help="output file")
    p.add_argument(
        "--cpu",
        choices=frontend.cpu_names(),
        help=f"core (default: {frontend.ASSEMBLER_CPU})",
    )
    p.set_defaults(handler=command_asm)
    return parser


def main(argv=None):
    """CLI の本体（引数を読み、サブコマンドを走らせる）。

    Args:
        argv (list[str] | None): 引数（None ならコマンドラインの引数）。

    Returns:
        int: 終了コード（使えない設定や組み立てられないソースなら 1）。
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "handler"):
        parser.print_help()
        return 0
    try:
        args.handler(args)
    except (ConfigError, ValueError, SourceError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
