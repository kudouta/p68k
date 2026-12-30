# config リファレンス

config は、読む ROM のファイルと、ROM について分かったこと（入口、データの範囲、名前、コメント）を書いておく Python のファイルです。CLI の `walk` と `disasm` は、`-c` で渡した config を読みます。`asm` は config を使いません。ROM を読み解きながら、config に書き足していきます。流れの実例は [workflow.md](workflow.md)、コマンドとオプションは [cli.md](cli.md) にあります。

いちばん小さな config は、ファイルと入口だけです。

```python
bins = [("rom.bin", 0x0)]
cpu = "68000"
entry = [0x0400]
```

コマンドは、どのシェルでも同じです。

```powershell
p68k walk -c config.py              # 入口からたどり、データの範囲を出す
p68k disasm -c config.py -o out.asm # 組み直せるソースを出す
p68k asm -f out.asm -o out.bin      # ソースを組み立てる
```

流れは次のとおりです。

1. `walk` で入口からたどります。命令の無い所が `data = [...]` の形で出るので、config に写します。
2. `disasm` は、`data` の範囲をデータとして出し、ほかを頭から順に命令として読みます。
3. `disasm` の出力は、`asm` で組み立てると元のバイト列に戻ります。出力の 1 行目は、コアの名前を書いたヘッダー行（`;!p68k 68030` など）で、`asm` はそのコアで組み立てます。

使えない値を書くと、エラーです。CLI は `Error:` で始まる 1 行を標準エラー出力に出し、終了コード 1 で止まります。同じ値を Python の関数（[python-api.md](python-api.md)）に渡すと `ValueError` です。ただし、キーの値そのものの型が違うとき（`labels` に list を渡すなど）は、`TypeError` か `AttributeError` です。この文書で「エラーです」「`ValueError` です」と書く所は、どれもこの形です。

この文書のアドレスと値の例は、すべて架空です。

## キーの一覧

| キー | 使うコマンド | 中身 |
| --- | --- | --- |
| [`bins`](#bins) | disasm / walk | 読むファイルと、置くアドレス |
| [`cpu`](#cpu) | disasm / walk | コアの名前 |
| [`entry`](#entry) | disasm / walk | 入口のアドレス |
| [`vectors`](#vectors) | disasm / walk | 例外ベクターの数（入口に足し、出力に割り当てを付ける） |
| [`data`](#data) | disasm | データの範囲 |
| [`labels`](#labels) | disasm | ラベルの名前 |
| [`comments`](#comments) | disasm | 出力に出すコメント |
| [`equ`](#equ) | disasm | バイト列の外のアドレスの名前 |
| [`chr`](#chr) | disasm | データの行の `; [文字]` に使う文字の表 |
| [`next_words`](#next_words) | disasm / walk | コアでは読めないワードを、1 ワードの命令の代わりとして読む範囲 |
| [`address_bits`](#address_bits) | walk | 飛び先を見るときのアドレスの幅 |
| [`call_seeds`](#call_seeds) | walk | 多くの所から呼ばれている所を入口に足す |
| [`follow`](#follow) | walk | オペランドのアドレスもたどる命令 |

出力の形は、後ろの[出力](#出力)と[walk の出力](#walk-の出力)の節で説明します。

数は、どれも Python の整数の書き方で書きます（`0x0001_2000` のように `_` も使えます）。アドレスの範囲は、両端を含む `[開始, 終了]` です。

config は、Python のモジュールとして実行して読みます。表に無い名前は無視します。キーの綴りを間違えてもエラーにはならず、そのキーを書かなかったのと同じになります（`vectrs = 2` と書いても、`vectors` とは読みません）。`_` で始まる名前は、config の中の作業に使えます（[chr](#chr) の例）。

## bins

```python
bins = [
    ("lo.bin", 0x0001_0000),
    ("hi.bin", 0x0001_8000),
]
```

ファイルを決まったアドレスに置きます。

- ファイルのパスは、コマンドを実行した所（今のディレクトリー）から見たパスです。config の置き場所からではありません。
- 書く順は問いません。アドレスの順に並べてつなぎます。
- 置いた所は続いていなければなりません。隙間や重なりがあると、エラーです（`Error: bins are not contiguous …`）。
- config の代わりに、`-i ファイル -b 先頭のアドレス` でも渡せます。`-b` を付けると、`bins` のアドレスより優先します。オプションの数の書き方は、[cli.md](cli.md) にあります。

`disasm` と `walk` は、置いた所がコアのアドレスの幅（68000 は `0xFFFFFF` まで、68030 は `0xFFFFFFFF` まで）を外れるときと、全体が 16 MiB を超えるときは、エラーです。出力を組み立てられないからです。

## cpu

```python
cpu = "68030"
```

コアの名前で、`"68000"` か `"68030"` です。既定は `68030` です。`--cpu` を渡すと、そちらを使います。ROM 全体で 1 つのコアを使います。

`disasm` は、出力の 1 行目に、このコアの名前をヘッダー行（`;!p68k 68030`）として書きます。`asm` は、ヘッダー行があればそのコアで組み立てます（`--cpu` を渡してヘッダー行と違えばエラー）。ヘッダー行の無いソースの既定は `68000` です。

## entry

```python
entry = [0x0001_0400, 0x0001_0800]
```

`walk` は、ここからたどります。`-e` で足すこともできます（config の `entry` の後ろに足されます）。`disasm` は、入口の行にラベルを付けます。例外ベクターから入口を取るときは、[`vectors`](#vectors) を使います。

### 入口を計算して渡す

config は Python なので、入口をバイト列から計算できます。`walk` は命令の流れだけを見るので、機械ごとの癖は、このように config の側で足します。

次の `far.asm` は、`helper` までの差をレジスターに入れ、PC 相対のインデックスとして足して呼びます。32 KiB より遠い所を、置く場所によらずに呼ぶための書き方です。`walk` はレジスターの値を追わないので、そのままでは `helper` をたどりません。

<!-- file: far.asm -->

```asm
    org 0x10000
    lea (helper-back).l,a0      ; helper までの差を a0 に入れる
    jsr (back,pc,a0.l)          ; back に差を足した所、つまり helper を呼ぶ
back:
    rts
    dc.b "TABLE!"
helper:
    moveq #0,d0
    rts
```

<!-- run -->

```powershell
p68k asm -f far.asm -o far.bin
```

```text
# asm: 22 bytes at 0x00010000
```

この 2 つの命令の並びを探し、飛び先を `entry` に足します。

<!-- file: far_config.py -->

```python
from pathlib import Path

_BASE = 0x0001_0000
bins = [("far.bin", _BASE)]
cpu = "68000"
_rom = Path("far.bin").read_bytes()


def _word(i):
    """先頭から i バイト目のワード。"""
    return int.from_bytes(_rom[i : i + 2], "big")


def _far_calls():
    """lea (差).l,An のすぐ後の jsr・jmp (d8,pc,An.l) を探し、{jsr・jmp のアドレス: 飛び先} を返す。"""
    found = {}
    for i in range(0, len(_rom) - 9, 2):
        n = _word(i) >> 9 & 7  # An の番号
        if (
            _word(i) == 0x41F9 | n << 9  # lea (差).l,An
            and _word(i + 6) in (0x4EBB, 0x4EFB)  # jsr・jmp (d8,pc,インデックス)
            and _word(i + 8) & 0xFF00 == 0x8800 | n << 12  # インデックスが An.l
        ):
            offset = int.from_bytes(_rom[i + 2 : i + 6], "big", signed=True)
            d8 = int.from_bytes(_rom[i + 9 : i + 10], "big", signed=True)
            target = _BASE + i + 8 + d8 + offset
            if _BASE <= target < _BASE + len(_rom) and target % 2 == 0:
                found[_BASE + i + 6] = target
    return found


_calls = _far_calls()
entry = [_BASE, *_calls.values()]
comments = {at: f"-> 0x{target:08X}" for at, target in _calls.items()}
```

<!-- run -->

```powershell
p68k walk -c far_config.py
```

```text
# walk: 5 instructions, 16 bytes (of 22 bytes)
# unresolved: 0x00010006
data = [
    [0x0001000C, 0x00010011],
]
```

`helper` もたどり、残ったデータの範囲は文字列の 6 バイトだけです。

- `jsr` のアドレスは `unresolved` に出続けます。`walk` が飛び先を決めたわけではないからです。
- `comments` にも同じ結果を使っているので、`disasm` は `jsr` の行の後ろに `-> 0x00010012` を出します。
- バイト列を頭から探すので、データの中にたまたま同じ並びがあると、命令でない所を入口に足します。`walk` の `unreadable` や `overlaps` が増えたら、見つかった組を確かめてください。

## vectors

```python
vectors = 2                                   # バイト列の先頭に並んでいる例外ベクターの数
vectors = {"base": 0x0001_0000, "count": 64}  # ベクターの表が先頭に無いとき
```

バイト列の中の例外ベクターを、例外ベクターの表のとおりに読みます。表は、Motorola の *M68000 Family Programmer's Reference Manual*（68000 系の命令とその形を決めた資料。略して PRM）の付録 B のものです。既定は 0 で、読みません。

- `walk` は、中身が実行を始めるアドレスのベクター（リセットのときの PC など）の中身を、入口に足します。`entry` が無くても、`vectors` があればたどれます。
- `disasm` は、ベクターの所をデータとして出し、`; vector 1: …`（表の割り当ての名前）をコメントに付けます。実行を始めるアドレスの中身には、ラベルを付けます（中身が命令の途中を指すときは、そこは行の頭ではないので付けません）。
- 表に無い番号のベクターや、バイト列からはみ出すベクター、負の数は、エラーです。
- ベクターの所が `data` の範囲と重なっても構いません。
- 例外ベクターの表は、68000 系をまとめた 1 つの表で、どのコアでも同じ表を使います。

`vectors = 2` の出力は、次の形です（[workflow.md](workflow.md) の 3）。

```text
    org 0x0
    dc.l 0x00010000                      ; 00000000 ; [....] ; vector 0: Reset Initial Interrupt Stack Pointer
    dc.l L_00000008                      ; 00000004 ; [....] ; vector 1: Reset Initial Program Counter
L_00000008:
```

## data

```python
data = [
    [0x0001_0000, 0x0001_03FF],
]
```

`disasm` は、この範囲を命令として読まず、データとして出します。`walk` の出力をそのまま写せます。範囲の外でも、命令として読めないワードはデータとして出します。

### 表の形に合わせて出す (fmt)

要素を dict で書くと、書式を付けられます。`fmt` は型の字の並びで、**範囲の先頭から繰り返します。**

```python
data = [
    {"range": [0x0001_0000, 0x0001_001F], "fmt": "w w l"},   # 番号, 大きさ, ポインター の繰り返し
    {"range": [0x0001_0020, 0x0001_003F], "fmt": "l"},       # ポインターの並び
]
```

```text
    dc.w 0x0001                         ; [..]
    dc.w 0x0040                         ; [.@]
    dc.l L_00010400                     ; [....]
```

この文書の出力の例は、`-n` を付けた形（行のアドレスとダンプのコメントを省いた形）です。

- 型の字は、小文字の `b`（1 バイト）、`w`（2 バイト）、`l`（4 バイト）だけです。空白で区切ります（空白がいくつ続いても構いません）。空の `fmt`、大文字（`W`）、知らない字、`,` の区切りは `ValueError` です。浮動小数点の数の型（`s`・`d`・`x`・`p`）は、まだ書けません（`ValueError`）。
- dict には `range` が要ります。`fmt` を書かなければ、`dc.w` の並びで出します。
- 範囲が重なっていても構いません。重なった所は 1 つのデータの範囲になります。
- 型ごとに 1 行で出します。どの行にも `; [文字]` が付きます。
- `l` のように 32 ビットの型の値が、バイト列の中の行の頭か [`equ`](#equ) のアドレスなら、名前で出します。バイト列の中なら、その所にラベルを付けます。
- 範囲が型の並びで割り切れないときや、ラベルやコメントの所で欄の途中が切れるときは、切れた欄のバイトを `dc.b` で 1 つずつ出し、その次の欄から書式に戻ります。たとえば、`fmt` が `"w"` の範囲の 0x10003 にラベル `Mid` を付けると、0x10002 からのワードが切れます。

```text
    dc.w 0x0001                          ; [..]
    dc.b 0x00                            ; [.]
Mid:
    dc.b 0x40                            ; [@]
    dc.w 0x0000                          ; [..]
```

## labels

```python
labels = {
    0x0001_0400: "Start",
    0x0001_0800: "ReadTable",
}
```

自動で付く `L_xxxxxxxx` の代わりの名前です。参照されていない所にも、その行にラベルを付けます。

- アドレスは、バイト列の中の、命令の頭かデータの中でなければなりません。外れると `ValueError` です。
- 名前は、英字か `_` で始まり、英数字と `_` と `@` だけを使います。
- 同じ名前を 2 つのアドレスに付けると、`ValueError` です。大文字と小文字は区別しないので、`Label` と `label` も同じ名前です。
- 出力を組み立てるとき、名前を読み直します。そのため、アセンブラで名前にできない語はエラーです（`ValueError`。大文字と小文字を問いません）。
  - 疑似命令の名前（`org`、`dc`、`ds`、`equ`、`end`、`cpu`、`if` など）と、演算子の `mod`
  - 命令の名前と別名（`dbra`、`bhs` など）
  - コアのレジスターの名前（`sp` も）
  - 浮動小数点の値の `inf`・`nan`
- `rs`・`rsreset`・`rsset` は、v0.1.1 から使えます。
- 名前の決まりの全体は、[language.md の名前](language.md#名前ラベルequreg) にあります。

## comments

```python
comments = {
    0x0001_0400: "ここから始まる",                              # 行の後ろに出す
    0x0001_0800: {"block": "表を読む\n引数は A0", "line": "頭"},  # 行の前と後ろ
}
```

出力に残したい注釈を書きます。config の中の Python のコメントは、出力には出ません。出力に手で書き足した注釈は、作り直すと消えます。アドレスは、行の頭（命令の頭か、データの中）でなければなりません。

- `block` は、改行で分けた 1 行ずつを `; ` の後ろに出します。空の行は `; ` だけの行になり、終わりの改行は出しません。
- `line` には改行を入れられません。`equ` の説明と `next_words` の名前にも、改行を入れられません（`ValueError`）。
- コメントの文（`equ` の説明、`chr` の字、`next_words` の名前も）には、BOM（U+FEFF）を入れられません。出力を組み立てるときにエラーになるからです。

## equ

```python
equ = {
    0x0000_0CB0: "BoxKind",
    0x0000_0D00: {"name": "SoundBase", "comment": "音の周辺装置の所"},
}
```

次の例では、`box.asm` を組み立てたバイト列を、この `equ` で逆アセンブルします。

<!-- file: box.asm -->

```asm
    org 0x10000
    move.b (0xCB0).w,d0
    lea (0xD00).w,a0
    move.w #0xCB0,d1
    rts
    dc.l 0xD00
```

<!-- run -->

```powershell
p68k asm -f box.asm -o box.bin
```

```text
# asm: 18 bytes at 0x00010000
```

<!-- file: box_config.py -->

```python
bins = [("box.bin", 0x0001_0000)]
cpu = "68000"
data = [{"range": [0x0001_000E, 0x0001_0011], "fmt": "l"}]
equ = {
    0x0000_0CB0: "BoxKind",
    0x0000_0D00: {"name": "SoundBase", "comment": "音の周辺装置の所"},
}
```

<!-- run -->

```powershell
p68k disasm -c box_config.py -n
```

```text
;!p68k 68000
BoxKind equ 0xCB0
SoundBase equ 0xD00                      ; 音の周辺装置の所
    org 0x10000
    move.b (BoxKind).w,d0
    lea (SoundBase).w,a0
    move.w #0xCB0,d1
    rts
    dc.l SoundBase                       ; [....]
```

絶対アドレスの欄（`(BoxKind).w`、`(SoundBase).w`）と、`data` の `l` の型の値（`dc.l SoundBase`）は名前で出ます。即値の `#0xCB0` は、値が当たっても数のままです。

低いメモリーや周辺装置のように、**バイト列の外**にあるアドレスに名前を付けます。例のアドレスと名前は架空です。

- 出力の頭に `名前 equ 値` がアドレスの順に並び、次の所で、そのアドレスを名前で出します。
  - 命令の、分岐の飛び先、絶対アドレス、PC 相対の欄
  - `data` の 32 ビットの型（`l`）の値
- 即値と、アドレスレジスターの変位（`(0x1000,a0)`）は、値が当たっても数で出します。
- ワードの欄で、上位を 1 で埋めて当たる値（`0xFFFF_8000` から `0xFFFF_FFFF`。`(-0x8000).w` など）も、数で出します。
- 値を dict にして `comment` を書くと、`equ` の行に説明が付きます。
- バイト列の中のアドレスと、負の数はエラーです（`ValueError`。バイト列の中は [`labels`](#labels) を使います）。名前の決まりは `labels` と同じで、`labels` の名前と重なるのもエラーです。
- アドレスは 32 ビットの形で書きます。符号の付く 16 ビットの形の絶対アドレス（`0x8000` から `0xFFFF`）は、`0xFFFF_8000` のように上位を 1 で埋めた値になります。

## chr

`chr` は、データの行の後ろに付ける、バイトを文字にしたもの（`; [Hello...]`）に使う文字の表です。データか命令かの見当を付けるためです。

- `chr` は、バイトの値 0〜255 ごとの文字列の並び（256 個）です。256 個でなければ `ValueError` です。1 つの値に、2 字以上の文字列や空の文字列を当てても構いません。
- 既定の [`DEFAULT_CHARACTERS`](python-api.md#default_characters) は 256 個の文字列の tuple で、ASCII の印字できる字はその字のまま、ほかは `.` です。

```python
from p68k import DEFAULT_CHARACTERS

_chr = list(DEFAULT_CHARACTERS)
_chr[0xA5] = "*"   # 0xA5 を * で見せる
chr = tuple(_chr)
```

独自の文字コードの ROM なら、256 個をすべて書きます。既定の前半に自分の字の後半をつないでも、256 字の文字列 1 つで書いても構いません。文字列なら、1 字が、1 つのバイトの値に当たります。例の字は架空です。

```python
from p68k import DEFAULT_CHARACTERS

# 0x00〜0x7F は既定のまま、0x80〜0xFF に自分の字を当てる
chr = DEFAULT_CHARACTERS[:128] + ("#",) * 128

# 同じ形を、256 字の文字列 1 つで書く
chr = "".join(DEFAULT_CHARACTERS[:128]) + "#" * 128
```

## next_words

```python
next_words = {"aline": (0xA000, 0xAFFF)}
```

A-line のワード（0xA000〜0xAFFF）のように、CPU には未定義でも、ROM の中でシステムの呼び出しに使われるワードがあります。`next_words` は、そのためのものです。コアで読めないワードのうち、この範囲のワードを、1 ワードの命令の代わりとして読み、次のワードへ続けます。`walk` はその次のワードへ続けてたどり、`disasm` は `dc.w` で出して、`種類->値()` をコメントに付けます（`aline->0xA9F0()` など）。

### 名前の表 (names)

範囲の代わりに dict を書くと、A-trap（Mac の ROM などで、A-line のワードで呼ぶシステムの手続き）の名前のように、ワードの名前を出せます。例の名前は架空です。

```python
next_words = {
    "toolbox": {
        "range": (0xA800, 0xAFFF),
        "mask": 0xFBFF,                                  # 名前を引く前にワードと AND を取る
        "names": {0xA9F0: "_Frob", 0xA9F2: "_Quux"},
    },
    "os": {
        "range": (0xA000, 0xA7FF),
        "mask": 0xF8FF,
        "names": {0xA010: "_Zap"},
    },
}
```

- `range`（必ず書く）: ワードの範囲（両端を含む）。
- `mask`（書かなくてもよい）: 名前を引く前に、ワードと AND を取る値です。ワードの中の印のビット（トラップの種類ごとに違う）を外すために使います。書かなければ、ワードそのもので引きます。
- `names`（書かなくてもよい）: マスクをかけた値と名前です。

範囲は種類ごとに分けて、いくつでも書けます。範囲が重なると、先に書いた種類を使います。`names` のキーが範囲の外なら、そのキーは使いません。出力は次のとおりです。

```text
    dc.w 0xA9F0                         ; 00010020 ; toolbox->_Frob()
    dc.w 0xADF0                         ; 00010022 ; toolbox->_Frob()
    dc.w 0xA9F8                         ; 00010024 ; toolbox->0xA9F8()
```

ワードは、まずマスクをかけた値で `names` を引きます。当たればその名前を、無ければマスクをかけた値を出します（`0xADF0` も、マスクをかけると `0xA9F0` になるので、同じ名前になります）。`names` に書くキーも、マスクをかけた値です。

範囲とマスクも、書き方を示すための値です。トラップの名前と、印のビットの意味は、Apple の資料の事実です。p68k には入れていないので、手元の資料から config に書きます。

### 戻らないワードと、後ろに続くワード (flow、words)

名前の代わりに dict を書くと、そのワードの性質を決められます。

```python
next_words = {
    "toolbox": {
        "range": (0xA800, 0xAFFF),
        "mask": 0xFBFF,
        "names": {
            0xA9F0: "_Frob",                                   # 名前だけ
            0xA9F2: {"name": "_Quux", "flow": "noreturn"},     # 戻らない
            0xA9F4: {"name": "_Zap", "words": 2},              # 後ろに 2 ワードが続く
        },
    },
}
```

- `name`（必ず書く）: 名前です。
- `flow`（書かなくてもよい）: `"noreturn"` なら、呼んだら戻ってこないワードです。`walk` は、その次へ進みません。戻らないワードの後ろはデータのことが多いので、データを命令として読むのを防げます。書かなければ `"next"`（次のワードへ続く）です。`disasm` は、頭から順に読むので、後ろのデータは `data` に書きます（`walk` の出す `data` を写せば入ります）。
- `words`（書かなくてもよい）: ワードの後ろに続く、引数などのワードの数です。そのワードも一緒に読み、`disasm` は 1 つの `dc.w` の行に並べます。`walk` は、その後ろから続けます。0 なら書かないのと同じで、負の数は `ValueError` です。後ろのワードがバイト列からはみ出すときは、読めないワードとして、`walk` は `unreadable` に入れ、`disasm` はデータとして出します。
- `flow` と `words` は、両方書けます。

`words` の数を間違えると、`walk` は、その後ろの命令を間違った区切りで読みます。`walk` の出力に `# overlaps:`（命令の途中から始まる命令）が出たら、まず `words` を確かめてください。

## address_bits

```python
address_bits = 24
```

上位のバイトを見ない 24 ビットの形のアドレスで飛ぶ ROM のためのものです。`walk` が飛び先を見るときのアドレスの幅で、1〜32 を書けます。既定は 32 です。32 より小さければ、飛び先の下位のビットがバイト列に当たるとき、その飛び先もバイト列の中とみなしてたどります。コアのアドレスの幅（68000 の 24 ビット）とは別に決めます。

## call_seeds

```python
call_seeds = 2
```

入口の分からない ROM で、よく呼ばれる所を入口にするためのものです。`walk` の前に、バイト列を頭から順に読み、この数以上の所から呼ばれている所を入口に足します。数えるのは、`bsr` と、飛び先の決まる `jsr` です。既定は 0 で、足しません。データを命令として読んだ所の呼び出しも数えるので、1 にすると、でたらめな入口が増えます。

## follow

```python
follow = [("lea", "a6")]
```

戻り先をレジスターに入れてから飛ぶ書き方のためのものです。

```asm
        lea back(pc),a6     ; 戻り先を a6 に入れる
        jmp helper          ; helper は jmp (a6) で戻る
back:   rts                 ; ここは、どこからも飛んでこないように見える
```

`(命令の名前, レジスター)` の並びです。その名前の命令が、そのレジスターをオペランドに持つとき、命令のオペランドのアドレス（PC 相対や絶対の形で決まるもの）もたどります。上の例では、`back` もたどります。名前とレジスターは、`disasm` の出力の字と同じ書き方です（大文字と小文字は区別しません）。サイズ指定は付けず（`lea`、`movea`）、`sp` ではなく `a7` と書きます。

## 出力

```text
    org 0x10000
L_00010000:
    dc.w 0x4865,0x6C6C,0x6F00               ; 00010000 ; [Hello.]
```

- 組み直せる命令は命令の字で、組み直せない命令（字から元のワードに戻らないもの）は `dc.w` でワードのとおりに出し、命令の字をコメントに付けます。
- 16 ビットや 32 ビットの変位の分岐は、名前の後ろにサイズ指定を付けます（`.w`、`.l`）。サイズ指定の無い分岐は 8 ビットの変位です。
- 行の後ろのコメントには、行のアドレスと命令のワード（ダンプ）を付けます。`-n` を渡すと付けません。
- 浮動小数点の数の形の即値は、ビットパターンの `#bits(0x3FC00000)` の形で出します。
- レジスターのマスクが 0 の `movem`・`fmovem` は、命令でなく `dc.w` で出します。
- コメントは `;` の後ろなので、どれも組み立てには影響しません。
- 出力を手で直すときに読む形は、[language.md の逆アセンブル出力](language.md#逆アセンブル出力) にあります。ほかのオプションは [cli.md](cli.md) にあります。

## walk の出力

```text
# walk: 1200 instructions, 7168 bytes (of 8192 bytes)
# unresolved: 0x00010A20 0x00010C40
data = [
    [0x00010000, 0x000103FF],
]
```

`# ` で始まる行は、たどった結果の知らせです。Python のコメントなので、出力をそのまま config に写せます。知らせの行の形は、[cli.md](cli.md) にあります。

- `unreadable`: 命令としてたどったのに読めなかった所
- `unresolved`: 飛び先の分からない飛び方（レジスターを使う飛び方など）。計算で決められるものは、[config で入口に足せます](#入口を計算して渡す)
- `outside`: バイト列の外への飛び先
- `overlaps`: 命令の途中から始まる命令（長さがずれて読んでいる目印）
