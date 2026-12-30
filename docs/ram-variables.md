# RAM の変数と構造体

p68k には、RAM の変数や構造体のための疑似命令がありません。大きさの分ずつアドレスを進めながら名前を付けるもの（ほかのアセンブラの `rs`・`rsreset`・`rsset` など）も、構造体の欄の名前とオフセットを決めるもの（MPW の `RECORD`、GNU as の `.struct` など）も無い、ということです。構造体の書き方はアセンブラごとに違い、共通の形が無いので、入れていません。

RAM の変数には、ソースの `equ` で名前だけを付けます。バイトは置きません。逆アセンブラの config の `equ`（[config.md の equ](config.md#equ)）は、逆アセンブラの出力にこの形の行を出すためのものです。

```asm
counter equ     0x1E00
flags   equ     0x1E04
```

どちらの書き方を使うかは、出力に RAM の所を入れたいかで決めます。

- ROM を組み直すときは、`equ` で名前を付けます。RAM の所はバイト列に入らないので、出力は ROM のバイト列だけになります。
- RAM に置くもの（初めの値を持つ表など）も組み立てたいときは、[`org` と `ds`](#org-と-ds-で-ram-の所を取る書き方) で所を取ります。

`equ` の名前は、アドレスそのものです。RAM の並びを変えたら（変数を足す、`base` を動かす）、`equ` の行を直してから組み立て直します。下の Python の例なら、`variables` や `equ` に渡す `base` と並びを直して、行を作り直します。

## Python の側で `equ` の行を作る

変数や構造体の欄が多いときは、名前と大きさの並びを Python のデータとして持ち、`equ` の行を作って、先のチャンク（`(識別子, 行の並び)` の組）として [`assemble_chunks`](python-api.md#assemble_chunks) に渡します。オフセットと全体の大きさを、人が足し算しなくて済みます。下の例の `counter`（`LONG`）と `flags`（`WORD`）は、上の 2 行と同じ名前と値になります。

写して使うのは、[tests/fixtures/ram_layout.py](../tests/fixtures/ram_layout.py) の 1 ファイルです。p68k のパッケージには入っていないので、自分のプロジェクトに写してください。[tests/test_ram_layout.py](../tests/test_ram_layout.py) は、このページの例を組み立てて確かめるためのテストで、写す必要はありません。

```python
import p68k
from ram_layout import BYTE, LONG, WORD, Struct, variables

POINT = Struct("POINT", [("x", WORD), ("y", WORD)])
TASK = Struct(
    "TASK",
    [("pos", POINT), ("handler", LONG), ("timer", BYTE), ("state", BYTE)],
)

ram = variables(0x1E00, [("counter", LONG), ("flags", WORD), ("mode", BYTE), ("pad", BYTE)])
ram += TASK.equ(base=0x1E10, count=4)

main = """
    org     0x1000
    lea     TASK_1,a0                   ; 構造体のアドレスを入れる
    move.w  (TASK_pos_y,a0),d0
    move.l  TASK_2+TASK_handler,a1      ; 欄の中身（ポインター）を読む
    move.w  #TASK_count-1,d7
    addq.l  #1,counter
"""
results = p68k.assemble_chunks([("ram.asm", ram), ("main.asm", main.splitlines())])
values = {r["name"]: r["value"] for r in results if r["kind"] == "definition"}
print(hex(values["TASK_1"]), values["TASK_size"])  # 0x1e1a 10
```

`main` は、名前の使い方を見せるための断片です。作る名前は次のとおりです。

| 名前 | 値 |
| --- | --- |
| `counter`、`flags`、… | `variables` に渡した変数のアドレス |
| `ram_end` | 最後の変数のすぐ後ろのアドレス（上の例では 0x1E08） |
| `TASK_size` | 構造体 1 つのバイト数。入れ子の構造体の大きさも含む（上の例では 10） |
| `TASK_handler`、`TASK_pos_y` | 構造体の頭から欄までのバイト数。入れ子の欄は、名前を `_` でつなぐ（上の例では 4 と 2） |
| `TASK`、`TASK_0`、`TASK_1`、… | `base` を渡したとき、並べたそれぞれの構造体の頭のアドレス（`TASK` は `TASK_0` と同じ） |
| `TASK_count` | `base` を渡したとき、並べた数 |
| `TASK_end` | `base` を渡したとき、並べた全部のすぐ後ろのアドレス（上の例では 0x1E38） |

写して使う関数と値の形は、次のとおりです。

| 形 | 決まり |
| --- | --- |
| `BYTE`・`WORD`・`LONG` | 欄の大きさのバイト数（1、2、4）。ほかの数も大きさとして渡せます（`("buf", 16)`。2 以上はワードと同じく偶数のアドレスに置きます） |
| `Struct(名前, 欄の並び)` | 欄の並びは `(欄の名前, 大きさか Struct)` の組の並びで、頭から順に置きます。`Struct` は入れ子にでき、深さに決まりはありません |
| `構造体.equ(base=None, count=1)` | `equ` の行の list を返します。`base` が None なら、オフセットと大きさの名前だけです |
| `variables(base, 並び)` | 並びは `(変数の名前, 大きさか Struct)` の組の並びです。`base` から頭に並べた `equ` の行の list を返し、最後に `ram_end` の行を足します |

関数は、名前が使えるかどうかを確かめません。使えない名前（`d0` などのレジスターの名前、`.` を含む名前）を渡したときと、同じ名前を 2 度作ったときは、組み立てるときに、その `equ` の行がエラーになります。

`variables` と `equ` は、渡したアドレスに並べるだけで、ほかの並びとの重なりは調べません。上の例の 0x1E08〜0x1E0F は、使わない所です。並べる所が重ならないことは、人が確かめます。

名前は `_` でつなぎます。p68k の名前に書ける字は、英字、数字、`_`、`@` で、`.` は入りません（[language.md の名前](language.md#名前ラベルequreg)）。

68000 は、ワードとロングワードを奇数のアドレスから読めません。この例は、ワードかロングワードの欄（それを含む構造体も）が奇数のオフセットやアドレスに来る並びを、黙って詰め物を入れずに `ValueError` にします。大きさが奇数の構造体を `count` で 2 つ以上並べ、2 つ目からが奇数のアドレスになるときも `ValueError` です。詰め物が要るときは、上の `("pad", BYTE)` のように欄を自分で書きます。構造体の中でも同じで、`[("kind", BYTE), ("pad", BYTE), ("size", WORD)]` のように書きます。

作った名前とその値は、例の `values` のように、`assemble_chunks` の[行ごとの結果](python-api.md#行ごとの結果)の、種類が `definition` の行（`name` と `value`）で確かめられます。

## `org` と `ds` で RAM の所を取る書き方

RAM の所を `org` と `ds` で取ることもできます。

```asm
        org     0x1E00
counter: ds.l   1
flags:  ds.w    1
```

ただし `assemble` は、`org` の隙間を `fill`（既定 0）で埋め、`ds` で取った所も 0 で埋めて、出力に入れます。プログラムの所と RAM の所が離れていると、間を埋めた大きな出力になります。出力が 16 MiB を超えればエラーです。

この書き方で RAM の所を出力から外したいときは、`assemble_chunks` の行ごとの結果を使います。バイトを置く行（`kind` が `instruction`・`data`・`area`・`align` の行）には、置いたアドレスとバイト列（`address` と `data`）があります。その行を `address` で選び、RAM の所の行を除いて、Python の側で出力を組み立てられます（行の項目は [python-api.md の行ごとの結果](python-api.md#行ごとの結果)）。

```python
PLACING = {"instruction", "data", "area", "align"}
rom = [r for r in rows if r["kind"] in PLACING and r["data"] and r["address"] < 0x1E00]
start = rom[0]["address"]
image = bytearray(rom[-1]["address"] + len(rom[-1]["data"]) - start)
for r in rom:
    image[r["address"] - start : r["address"] - start + len(r["data"])] = r["data"]
```

`rows` は `assemble_chunks` の戻り値です。この例は、プログラムを RAM（0x1E00 から）より低い所に、アドレスの順に置いたときの形です。隙間は 0 で埋まります。
