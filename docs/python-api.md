# Python API

> p68k をモジュールとして使うときの関数です。CLI は [cli.md](cli.md)、ソースの書き方は [language.md](language.md) を見てください。

公開しているのは、次のものだけです。

| 名前 | 中身 |
| --- | --- |
| [`assemble`](#assemble) | ソースを組み立て、置いた所でいちばん低いアドレスとバイト列を返す |
| [`assemble_chunks`](#assemble_chunks) | いくつかのソースをつないで組み立て、行ごとの結果を返す |
| [`disassemble`](#disassemble) | バイト列を、組み直せるソースにする |
| [`walk`](#walk) | 入口から命令の流れをたどる |
| [`SourceError`](#sourceerror) | 組み立てられないソースのエラー |
| [`DEFAULT_CHARACTERS`](#default_characters) | データの行のコメントに使う、字の表の既定値 |
| `__version__` | バージョンの文字列（`"0.1.2"` など）。節はありません |

この文書のアドレスと値の例は、すべて架空です。

## assemble

```text
assemble(text, cpu=None, fill=0)
```

ソース（文字列）を組み立て、`(いちばん低いアドレス, バイト列)` を返します。

<!-- check:run -->

```python
import p68k

start, data = p68k.assemble("""
    org 0x1000
    moveq #1,d0
    rts
""")
print(hex(start), data.hex())
```

<!-- output -->

```text
0x1000 70014e75
```

- 1 つ目の値は、置いた所でいちばん低いアドレスです。バイト列は、そのアドレスから始まり、アドレス 0 からの隙間は含みません。バイトを 1 つも置かなければ `(0, b"")` です。
- `org` で分かれた所の隙間は、`fill`（0〜255。既定は 0）で埋めます。
- `cpu` はコアの名前（`"68000"`・`"68030"`）です。渡さなければ、ヘッダー行か `cpu` の行のコア、どちらも無ければ 68000 です。渡して、ヘッダー行や `cpu` の行と違えばエラーです。

<!-- check:run -->

```python
print(p68k.assemble(" org 0\n nop\n org 8\n nop\n", fill=0xFF))
```

<!-- output -->

```text
(0, b'Nq\xff\xff\xff\xff\xff\xffNq')
```

- 組み立てられないソースは、[`SourceError`](#sourceerror) になります。
- 呼び方のエラーは、ソースを読む前に、Python の例外になります。

| エラー | 例外 |
| --- | --- |
| `text` が `str` でない | `TypeError` |
| `cpu` が `str` でも `None` でもない | `TypeError` |
| `fill` が `int` でない（`True` も） | `TypeError` |
| 知らないコアの名前 | `ValueError` |
| 0〜255 の外の `fill` | `ValueError` |

## assemble_chunks

```text
assemble_chunks(chunks, cpu=None)
```

`(識別子, 行の並び)` の組の並び（チャンク）を、並べた順につないで 1 本のソースとして組み立て、行ごとの結果を返します。

- 識別子は、エラーメッセージで、どのソースの何行目かを示すための文字列です（ファイルの名前など）。`#` は入れられません。同じ識別子のチャンクが 2 つ以上あると、2 つ目から `a#2`、`a#3` のように番号を付けます。行ごとの結果と `SourceError` の `source` も、この番号の付いた形です。
- チャンクの並びと行の並びは、list か tuple です。行は `str` です。行の終わりの字（`\n`・`\r\n`・`\r`）は 1 つだけ外して読むので、`readlines()` の結果をそのまま渡せます。1 つの行の中に、ほかの行の終わりの字があるとエラーです。
- `cpu` は、`assemble` と同じです。`fill` は受けません（隙間を埋めるときは、行ごとの結果から作ります）。
- 呼び方のエラー（list でも tuple でもない並び、`str` でない行、知らないコアの名前、`#` を含む識別子）は、`TypeError`・`ValueError` です。
- `org` のアドレス、名前、条件アセンブルの状態は、チャンクをまたいで続きます。行番号は、チャンクごとに 1 から数えます。

### いくつかのソースをつなぐ

`include` やマクロの疑似命令はありません。ソースを組み合わせるときは、Python の側で行を作って、チャンクとして渡します。設定を切り替えるときは、`equ` を並べたチャンクを先につなぎます。

<!-- check:run -->

```python
rows = p68k.assemble_chunks([
    ("config", ["DEBUG equ 0"]),
    ("main.asm", [
        "    org 0x1000",
        "start:  moveq #1,d0",
        "    if DEBUG",
        "    illegal",
        "    endif",
        "    rts",
    ]),
])
for row in rows:
    print(row)
```

<!-- output -->

```text
{'source': 'config', 'line': 1, 'text': 'DEBUG equ 0', 'kind': 'definition', 'name': 'DEBUG', 'value': 0}
{'source': 'main.asm', 'line': 1, 'text': '    org 0x1000', 'kind': 'org', 'address': 4096}
{'source': 'main.asm', 'line': 2, 'text': 'start:  moveq #1,d0', 'kind': 'instruction', 'label': 'start', 'address': 4096, 'data': b'p\x01'}
{'source': 'main.asm', 'line': 3, 'text': '    if DEBUG', 'kind': 'condition', 'taken': False}
{'source': 'main.asm', 'line': 4, 'text': '    illegal', 'kind': 'false_branch'}
{'source': 'main.asm', 'line': 5, 'text': '    endif', 'kind': 'condition', 'taken': None}
{'source': 'main.asm', 'line': 6, 'text': '    rts', 'kind': 'instruction', 'label': None, 'address': 4098, 'data': b'Nu'}
```

`DEBUG` が 0 なので、`if DEBUG` の行の `taken` は `False` で、読み飛ばす部分の `illegal` の行は `false_branch` になり、バイトを置きません。`endif` の行は、条件を持たないので `taken` が `None` です。行の種類ごとの項目は、次の表にあります。

### 行ごとの結果

どの行も、ちょうど 1 つの辞書になり、書いた行の順に並びます。どの辞書にも `source`（識別子）、`line`（チャンクの中の行番号）、`text`（書いた行。行の終わりの字は除く）、`kind`（行の種類）が入ります。ほかの項目は、下の表のとおり種類で決まり、その種類の項目はいつも入ります。ラベルの無い行の `label` のように、値の無い項目の値は `None` です。

| `kind` | 行 | ほかの項目 |
| --- | --- | --- |
| `header` | ヘッダー行 | `core` |
| `cpu` | `cpu` の行 | `core` |
| `instruction` | 命令 | `label`、`address`、`data` |
| `data` | `dc`・`dcb` | `label`、`address`、`data` |
| `area` | `ds` | `label`、`address`、`data`（置いた 0 のバイト列） |
| `align` | `balign`・`even` | `label`（いつも `None`）、`address`（埋める前）、`data`（埋めたバイト列） |
| `label` | ラベルだけの行 | `label`、`address` |
| `org` | `org` | `address`（新しいアドレス） |
| `definition` | `equ` | `name`、`value` |
| `reg` | `reg` | `name`、`registers`（レジスターの名前の tuple。`('d3', 'd4', 'd5', 'd6', 'd7', 'a2')` など） |
| `assert` | `assert` | ― |
| `condition` | 条件アセンブルの疑似命令 | `taken`（その行の後ろの行をアセンブルするか。`endif` では `None`） |
| `false_branch` | 読み飛ばす部分の行 | ― |
| `end` | `end` | ― |
| `after_end` | `end` の後ろの行 | ― |
| `blank` | 空行とコメントだけの行 | ― |

- 型は、`source`・`text`・`kind`・`core`・`name` が `str`、`line`・`address`・`value` が `int`、`data` が `bytes`、`label` が `str` か `None`、`taken` が `bool` か `None` です。
- `taken` は、その後ろの行をアセンブルするときだけ `True` です。前の条件が真だった後の `elseif`・`else` と、読み飛ばす部分の条件の疑似命令は `False` です。
- 置いたバイト列（`data`）を、それぞれの `address` に並べると、`assemble` の出力と（隙間を除いて）同じになります。
- RAM の所を出力から外すなど、行ごとの結果の使い方は、次の節と [ram-variables.md](ram-variables.md) にもあります。

### リスティングを組む

アドレス、バイト列、ソースの行を並べた表示（リスティング）は、行ごとの結果から組みます。専用の機能はありません。次の例は、1 行に 8 バイトまで出し、残りを次の行に続けます。

<!-- check:run -->

```python
rows = p68k.assemble_chunks([
    ("main.asm", [
        "DEBUG equ 0",
        "        org 0x1000",
        "start:  moveq #1,d0             ; 初めの値",
        "        if DEBUG",
        "        illegal",
        "        endif",
        "        move.l #0x12345678,(0x00FF0000).l",
        "        rts",
        "msg:    dc.b 'HELLO, WORLD',0",
    ]),
])
for row in rows:
    address = f"{row['address']:08X}" if "address" in row else ""
    data = row.get("data", b"")
    line = f"{address:8}  {data[:8].hex(' ', -2):19}  {row['text']}"
    print(line.rstrip())
    for i in range(8, len(data), 8):
        print(f"{row['address'] + i:08X}  {data[i:i + 8].hex(' ', -2)}")
```

<!-- output -->

```text
                               DEBUG equ 0
00001000                               org 0x1000
00001000  7001                 start:  moveq #1,d0             ; 初めの値
                                       if DEBUG
                                       illegal
                                       endif
00001002  23fc 1234 5678 00ff          move.l #0x12345678,(0x00FF0000).l
0000100A  0000
0000100C  4e75                         rts
0000100E  4845 4c4c 4f2c 2057  msg:    dc.b 'HELLO, WORLD',0
00001016  4f52 4c44 00
```

- ファイルを組み立てるときは、行の並びに `readlines()` の結果を渡します。
- 読み飛ばす部分の行を省くなら、`kind` が `false_branch` の行を飛ばします。
- 大きい `ds` は、0 のバイト列がそのまま何行も続きます。省くなら、`kind` が `area` の行では、続きを出さないようにします。

## SourceError

組み立てられないソースのエラーです。`ValueError` などとは別の例外で、エラーメッセージの頭に位置が付きます。

<!-- check:run -->

```python
try:
    p68k.assemble_chunks([("main.asm", [" org 0x1000", " bra missing"])])
except p68k.SourceError as e:
    print(e)
    print(e.source, e.line, repr(e.text))
```

<!-- output -->

```text
main.asm line 2: undefined name 'missing'
main.asm 2 ' bra missing'
```

| 属性 | 中身 |
| --- | --- |
| `source` | エラーの行の識別子（`assemble` では `None`） |
| `line` | エラーの行の行番号（チャンクごとに 1 から） |
| `text` | エラーの行の、書いたとおりの字（行の終わりの字は除く） |
| `related` | 2 つの行に関わるエラーの、もう一方の行の `(source, line, text)` のタプルのタプル。1 か所のエラーなら `()` |

`related` に値が入るエラーは、次のとおりです。`source`・`line`・`text` は後ろの行を指します。

| エラー | `related` の行 |
| --- | --- |
| 同じ名前の 2 度目の定義 | 1 度目の定義 |
| 前に置いたバイトと重なる所 | 前に置いた行 |
| 2 度目の `cpu` の行 | 1 度目の `cpu` の行 |
| `cpu` の行より前の、そのコアで名前にできない名前 | 名前を定義した行 |
| `ifdef`・`ifndef` が調べた後ろの定義 | `ifdef`・`ifndef` の行 |
| `end` の後ろのチャンクの行 | `end` の行 |
| 出力が 16 MiB を超える | いちばん低いアドレスに置いた行 |

`assemble` のエラーは、`line 2: …` のように行番号だけが付きます。

## disassemble

```text
disassemble(data, base=0, data_ranges=(), cpu="68030", next_words=None, entries=(),
            labels=None, comments=None, characters=DEFAULT_CHARACTERS, dump=False,
            equ=None, vectors=0, output_range=None, as_code=False)
```

バイト列を、組み直せるソースの文字列にします。CLI の `disasm` と同じで、引数は config のキーに当たります。それぞれの引数の書き方は、[config.md](config.md) の、下の表に挙げたキーの節にあります。

<!-- check:run -->

```python
code = bytes.fromhex("41fa00044e75") + b"OK\x00\x00"
print(p68k.disassemble(code, base=0x1000, data_ranges=[(0x1006, 0x1009)],
                       cpu="68000", labels={0x1006: "Message"}))
```

<!-- output -->

```text
;!p68k 68000
    org 0x1000
    lea (Message,pc),a0
    rts
Message:
    dc.w 0x4F4B,0x0000                   ; [OK..]

```

| 引数 | 型 | config のキー | 中身 |
| --- | --- | --- | --- |
| `data`、`base` | bytes、int | `bins` | バイト列と、先頭のアドレス |
| `data_ranges` | list | [`data`](config.md#data) | データの範囲 `(始め, 終わり)`（両端を含む）の並び。`{"range": 範囲, "fmt": 書式}` とも書ける |
| `cpu` | str | [`cpu`](config.md#cpu) | コアの名前（`"68000"` か `"68030"`） |
| `next_words` | dict | [`next_words`](config.md#next_words) | 種類の名前から、代わりの読み方の範囲 |
| `entries` | list | [`entry`](config.md#entry) | ラベルを付ける入口のアドレス（int）の並び |
| `labels` | dict | [`labels`](config.md#labels) | アドレス（int）から、ラベルの名前 |
| `comments` | dict | [`comments`](config.md#comments) | アドレス（int）から、コメント（str か dict） |
| `characters` | 256 個の str の並び | [`chr`](config.md#chr) | データの行のコメントに使う、バイトの値ごとの字。既定は [`DEFAULT_CHARACTERS`](#default_characters) |
| `dump` | bool | （`-n` の逆） | 行のアドレスと命令のワードをコメントに付けるなら `True` |
| `equ` | dict | [`equ`](config.md#equ) | バイト列の外のアドレス（int）から、名前（str か dict） |
| `vectors` | int か dict | [`vectors`](config.md#vectors) | 例外ベクター |
| `output_range` | tuple | （`-r`） | 出す範囲 `(始め, 終わり)`（両端を含む）。`None` なら全体 |
| `as_code` | bool | （`--code`） | 出す範囲の中の `data_ranges` を無視して、命令として読むなら `True` |

- `output_range` と `as_code` の決まりは、[cli.md の「範囲だけを出す」](cli.md#範囲だけを出す) にあります。
- `dump` の既定は、CLI と違って `False` です。`False` でも、データの行には字のコメント（`; [OK..]`）が付きます。`dump` が足すのは、行のアドレスと命令のワードのコメントです。
- `labels` の名前は、そのアドレスの行と、そこを指すオペランド（`lea (Message,pc),a0`）に出ます。
- 出力を [`assemble`](#assemble) で組み立てると、`data`（`output_range` を渡したときは、その範囲）と同じバイト列に戻ります。
- 使えない設定（コアのアドレスの幅を外れる `base`、16 MiB を超えるバイト列など）は `ValueError` です。

## walk

```text
walk(data, base=0, entries=(), cpu="68030", next_words=None, address_bits=32,
     call_seeds=0, follow=(), vectors=0)
```

入口から命令の流れをたどります。CLI の `walk` と同じで、引数は config のキーに当たります。`data`、`base`、`cpu`、`next_words`、`vectors` は、`disassemble` と同じです。

| 引数 | 型 | config のキー | 中身 |
| --- | --- | --- | --- |
| `entries` | list | [`entry`](config.md#entry) | たどる入口のアドレス（int）の並び |
| `address_bits` | int | [`address_bits`](config.md#address_bits) | 飛び先を見るときのアドレスの幅（1〜32） |
| `call_seeds` | int | [`call_seeds`](config.md#call_seeds) | 呼ばれる数がこれ以上の所を、入口に足す（0 なら足さない） |
| `follow` | list | [`follow`](config.md#follow) | オペランドのアドレスもたどる `(命令の名前, レジスター)` の並び |

<!-- check:run -->

```python
start, code = p68k.assemble("""
    org 0x1000
    lea handler,a0
    jsr (a0)
    rts
handler:
    rts
""")
result = p68k.walk(code, base=start, entries=[start], cpu="68000")
print([hex(a) for a in sorted(result.instructions)])
print([hex(a) for a in result.unresolved])
```

<!-- output -->

```text
['0x1000', '0x1004', '0x1006']
['0x1004']
```

`jsr (a0)` の飛び先は、レジスターの値で決まるので、たどれません。そのため 0x1004 が `unresolved` に入り、`handler` の `rts`（0x1008）は `instructions` に入りません。分かった飛び先は、`entries` に足します（[workflow.md](workflow.md) の 4）。

戻り値の属性は、次のとおりです。

| 属性 | 型 | 中身 |
| --- | --- | --- |
| `instructions` | dict | たどった命令。アドレス（int）から命令を引く。たどった順で、アドレスの順ではない |
| `unreadable` | list | 命令としてたどったのに、読めなかったアドレスの並び（アドレスの順） |
| `unresolved` | list | 飛び先の分からない命令のアドレスの並び（アドレスの順） |
| `outside` | list | バイト列の外への飛び先の `(命令のアドレス, 飛び先)` の並び（アドレスの順） |
| `overlaps` | list | 命令の途中から始まる命令の `(前の命令のアドレス, 後の命令のアドレス)` の並び（アドレスの順） |

- `covered()` は、たどった命令のバイト数の合計です。
- 使えない設定は、[`disassemble`](#disassemble) と同じく `ValueError` です。バイト列の外の `entries` も `ValueError` です。
- 命令（`instructions` の値）で使ってよいのは、`length`（命令のバイト数）だけです。ほかの属性の形は、まだ公開していません。

命令の無い範囲（CLI の `walk` が `data` として出すもの）は、`length` から作れます。

<!-- check:run -->

```python
start, code = p68k.assemble('''
    org 0x1000
    bra skip
    dc.b 'data'
skip:
    rts
''')
result = p68k.walk(code, base=start, entries=[start], cpu="68000")
covered = set()
for address, instruction in result.instructions.items():
    covered |= set(range(address, address + instruction.length))
gaps = [a for a in range(start, start + len(code)) if a not in covered]
print(hex(gaps[0]), hex(gaps[-1]))
```

<!-- output -->

```text
0x1002 0x1005
```

### 入口の候補を探す

`walk` は、`lea`・`pea` で指しただけの所をたどりません。指す先が、後で呼ばれる関数なのか、文字列や表なのかを、命令の流れからは決められないからです。次の `candidates` は、指す先から 1 か所ずつ試しにたどり、最後まで命令として読めた所を候補として返します。

<!-- check:run -->

```python
def candidates(data, base, known, **options):
    """known の lea・pea (d16,pc) が指す先のうち、最後まで命令として読めた所を返す。"""
    covered = {a + i for a, ins in known.instructions.items() for i in range(ins.length)}
    found = set()
    for address in known.instructions:
        at = address - base
        word = int.from_bytes(data[at : at + 2], "big")
        if word & 0xF1FF != 0x41FA and word != 0x487A:  # lea (d16,pc),An と pea (d16,pc)
            continue
        target = address + 2 + int.from_bytes(data[at + 2 : at + 4], "big", signed=True)
        if target in covered or target % 2 or not base <= target < base + len(data):
            continue
        trial = p68k.walk(data, base=base, entries=[target], **options)
        zeros = any(data[a - base : a - base + 2] == b"\0\0" for a in trial.instructions)
        if not (trial.unreadable or trial.overlaps or trial.outside or zeros):
            found.add(target)
    return sorted(found)


start, code = p68k.assemble("""
    org 0x1000
    lea (handler,pc),a0     ; 後で呼ばれる関数
    lea (title,pc),a1       ; 文字列
    move.l a0,(0x100).w
    rts
title:
    dc.b 'HELLO!'
handler:
    addq.w #1,d0
    rts
""")
known = p68k.walk(code, base=start, entries=[start], cpu="68000")
print([hex(a) for a in candidates(code, start, known, cpu="68000")])
```

<!-- output -->

```text
['0x1014']
```

`handler`（0x1014）だけが候補になり、`title` は読めない命令に当たるので外れます。

- `known` には、分かっている入口からの `walk` の結果を渡します。`options` には、`cpu` と、使っていれば `next_words`・`follow` を、`known` を作ったときと同じ値で渡します。`call_seeds` と `vectors` は渡しません。
- 候補は推測です。データがたまたま命令として読めることもあるので、`disassemble` の `output_range` と `as_code` で中身を見てから、`entries`（config では `entry`）に足します。
- `0x0000` で始まる命令（`ori.b #…,d0`）が出てくる所は、0 の並ぶデータであることが多いので外しています。
- 候補を足すと、新しくたどれた所から次の候補が見つかることがあります。候補が出なくなるまで繰り返します。

## DEFAULT_CHARACTERS

データの行の `; [文字]` のコメントに使う、バイトの値ごとの字の並び（256 個）の既定値です。印字できる ASCII はその字、ほかは `.` です。一部を変えて、`disassemble` の `characters` や config の `chr` に渡せます。

<!-- check:run -->

```python
table = list(p68k.DEFAULT_CHARACTERS)
table[0x00] = "_"
print(p68k.disassemble(b"A\x00", data_ranges=[(0, 1)], characters=table))
```

<!-- output -->

```text
;!p68k 68030
    org 0x0
    dc.w 0x4100                          ; [A_]

```
