English | [日本語](README.md)

# p68k

An assembler and disassembler for the Motorola 68000 family (currently the 68000 and the 68030). One tool takes you from disassembling a ROM and working out what it does, to reassembling it back into the same bytes. Use it as a command or as a Python module.

## Features

* **Disassembly you can reassemble**: assembling the output of `disasm` with `asm` gives back the original bytes. The first line of the output is a header line that names the core (such as `;!p68k 68030`), and `asm` assembles for that core.
* **Separating code from data**: `walk` follows the flow of instructions from the entry points and reports the places it did not reach as data ranges. It can also use the contents of the exception vectors as entry points.
* **Keep your analysis in a config file**: names for addresses, comments, and table layouts (such as runs of `dc.w`) written in a Python config file appear in the disassembly. Regenerating the output does not lose them.
* **Instruction encodings live in tables**: the tables (YAML) are made from Motorola's manuals. The disassembler and the assembler have no per-instruction code; they work by reading the tables.
* **No silently different bytes**: where a notation is ambiguous, or likely to give a different result from other assemblers, the assembler reports an error instead of quietly assembling it. For example, `0123` is an error, because some assemblers read it as decimal and others as octal ([Assembly language](docs/language.md), [Differences from other assemblers](docs/other-assemblers.md)).

## About this repository

This repository is a **snapshot** of the public part of a private development repository, with one commit per release. It does not include the development history or the development records. The tests (`tests/`) include only those that do not need real ROMs. Each release has a tag such as `v0.1.2`.

**No support is provided.** Issues are open, but a reply or a fix is not guaranteed. This is a tool made for personal use, published in a form others can use too. Use and modify it freely under the MIT License. If you need something fixed, fork it.

## Installation

Requires Python 3.10 or later. No other packages are needed at run time. This README and the documents in docs/ are for p68k v0.1.2.

```powershell
pip install git+https://github.com/kudouta/p68k.git
```

To install a specific release, add the tag at the end (for example `p68k.git@v0.1.2`). p68k is not on PyPI. You can also get the source and install from it, as follows.

```powershell
cd p68k
pip install .
```

## Getting started

The examples are written for PowerShell, but the `p68k` commands are the same in any shell.

```powershell
# Follow the code from the entry point and print the data ranges as a config
p68k walk -i rom.bin -b 0x0 --cpu 68000 -e 0x400 > rom_config.py

# Use the config to write source you can reassemble (-n omits the address and word comments)
p68k disasm -i rom.bin -b 0x0 --cpu 68000 -c rom_config.py -n -o rom.000.asm

# Assemble the source
p68k asm -f rom.000.asm -o rebuilt.bin
```

`walk` prints only the data ranges (`data`), so `disasm` also needs the file to read and the core. If you write `bins` and `cpu` in the config, you can omit `-i`, `-b`, and `--cpu`.

Without `--cpu`, `walk` and `disasm` read the input as 68030 code. The default for `asm` is 68000 (source with a header line is assembled for the core named there).

The whole process of working out a ROM is explained with a practice ROM in **[ROM analysis workflow](docs/workflow.md)** (in Japanese).

From Python:

<!-- check:run -->

```python
import p68k

start, binary = p68k.assemble("    org 0x1000\n    moveq #42,d0\n    rts\n")
print(hex(start), binary.hex())        # the start address and the bytes

text = p68k.disassemble(binary, base=start, cpu="68000")
print(text)                            # source you can reassemble

result = p68k.walk(binary, base=start, entries=[start], cpu="68000")
print(len(result.instructions))        # the number of instructions followed
```

<!-- output -->

```text
0x1000 702a4e75
;!p68k 68000
    org 0x1000
    moveq #0x2A,d0
    rts

2
```

The functions and their return values are described in the [Python API](docs/python-api.md).

## Differences from pz80 and p8080

p68k has two sibling projects: [pz80](https://github.com/kudouta/pz80) for the Z80, and [p8080](https://github.com/kudouta/p8080), a port of pz80 to the Intel 8080. p68k shares their `walk` → `disasm` → `asm` workflow, the Python config file that keeps your analysis, and the use of Python to join sources instead of `INCLUDE` and macros.

However, p68k is not a port of pz80. It is a new tool built on the same ideas. pz80 assumes a table that lists every instruction one by one, and 16-bit addresses. The 68000 has too many combinations of registers and addressing modes to list them all, and its addresses do not fit in 16 bits. As a result, some things are written differently from pz80 and p8080, and some are not available.

**What works differently**

| | pz80 and p8080 | p68k | Why it changed |
| --- | --- | --- | --- |
| `$` and `%` | `$` is the location counter and `%` is the remainder operator | `$` starts a hexadecimal number and `%` starts a binary number. The location counter is `*` and the remainder operator is `MOD` | Follows the conventions of 68000 assemblers. `0x`, `0b`, and `0o` work in all three |
| Data directives | `db`, `dw`, `ds`, `align` | `dc.b`, `dc.w`, `dc.l`, `ds.b`, `balign`, and others | Also a 68000 convention, and there are more sizes to handle |
| Odd addresses | Anything can go anywhere | Instructions, and word and longword data, are errors at an odd address. Write `even` before them ([Odd addresses](docs/language.md#奇数のアドレス)) | The 68000 cannot read instructions or words at odd addresses |
| Core | No choice | Choose the 68000 or the 68030 with `--cpu` or `cpu` in the config | The available instructions depend on the core |
| Python return values | `assemble` returns the bytes, `disassemble` a list of lines, and `walk` the data ranges | `assemble` returns the start address and the bytes, `disassemble` a single string, and `walk` a result that also holds the instructions it followed ([Python API](docs/python-api.md)) | Lets the caller use the start address and the places that could not be followed |

**What p68k does not have**

| | What to do instead | Why it is not there |
| --- | --- | --- |
| `walk --auto-entry` (guesses entry points from jump tables and the like) | Pass the entry points with `-e`, or with `entry` and `vectors` in the config. [Finding entry point candidates](docs/python-api.md#入口の候補を探す) has a Python example that looks for candidates | As the guessing rules grow, it becomes hard to see what `walk` is doing |
| `asm -D` (passes values for conditional assembly on the command line) | Use Python to put a line such as `DEBUG equ 1` before the source ([Joining several sources](docs/python-api.md#いくつかのソースをつなぐ)) | Joining sources is enough |
| `m1_handler` in the config (decrypts encrypted instructions) | Decrypt the ROM yourself first, then pass the resulting file | Encrypted ROMs are not a target for now |

## Documentation

The documents below are written in Japanese. The commands, options, config keys, and code examples in them are the same in any language.

| | Contents |
| --- | --- |
| **[ROM analysis workflow](docs/workflow.md)** | Go through `walk` → `disasm` → naming → reassembly with a practice ROM |
| **[CLI reference](docs/cli.md)** | Options and output of `asm`, `disasm`, and `walk` |
| **[Config reference](docs/config.md)** | Every key of the config passed with `-c` (`bins`, `data`, `labels`, `equ`, `comments`, and more) |
| **[Assembly language](docs/language.md)** | What you can write in the source: numbers, expressions, directives, conditional assembly, instructions, and operands |
| **[Python API](docs/python-api.md)** | Functions and return values for use as a module |
| **[RAM variables and structures](docs/ram-variables.md)** | How to give names to RAM addresses |
| **[Differences from other assemblers](docs/other-assemblers.md)** | What to watch for when assembling source written for MPW, ASM68K, or GNU as |
| **[Change log](CHANGELOG.md)** | What changed for users in each release |

### For developers

These documents are for developing p68k itself. To use p68k, the documents in the table above are enough.

| | Contents |
| --- | --- |
| **[Scope](docs/modeled-scope.md)** | Which instructions are in the instruction tables and which are not (rules for the people writing the tables) |
| **[Assembler specification](docs/assembler-spec.md)** | The fine points of the source rules and the reasons for them. Source comments such as 「仕様 5.3」 refer to the section numbers here |
| **[Format of the instruction tables](docs/table-format.md)** | How to write the instruction tables (YAML) (rules for the people writing the tables) |
| **[How to read the comments in the tables](src/p68k/tables/README.md)** | What the numbers and terms in the table comments mean, and their sources |

## Language in the source

**Comments and docstrings are in Japanese.** This keeps the source easy to maintain.

Everything you interact with is in English: the CLI help, the error messages, the lines `walk` prints, and the API names (functions, arguments, and keys). Tests check that these are in English.

## License

p68k is released under the [MIT License](LICENSE).

The source and the documents contain short quotations from manuals to show where facts come from. The rights to the quoted text belong to the respective rights holders, and the MIT License does not cover it. The comments in the instruction tables quote mainly from the following manual.

* *M68000 Family Programmer's Reference Manual*, M68000PM/AD Rev. 1, Motorola, 1992
