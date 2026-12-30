# CLI リファレンス

> p68k のコマンドの使い方です。config のキーは [config.md](config.md)、ソースの書き方は [language.md](language.md)、Python から使うときは [python-api.md](python-api.md) を見てください。

`p68k` には、3 つのサブコマンドがあります。

| サブコマンド | すること |
| --- | --- |
| [`asm`](#asm) | ソースを組み立てて、バイト列のファイルにする |
| [`disasm`](#disasm) | バイト列を、組み直せるソースにする |
| [`walk`](#walk) | 入口から命令の流れをたどり、命令の無い所を config の形で出す |

ROM を読み解くときは `walk`、`disasm`、`asm` の順に使います（[workflow.md](workflow.md)）。この文書の節は、例のファイルを作る順に並べています。`asm` の節で作ったバイト列を、`disasm` の節の例で読みます。

`-c` で渡す config は、Python のファイルとして実行して読みます。人からもらった config は、中身を読んでから使ってください。config に書くファイルのパスは、コマンドを実行した所から見たパスです（[config.md](config.md)）。

<!-- run -->

```powershell
p68k --help
```

```text
usage: p68k [-h] {disasm,walk,asm} ...

68000 family disassembler and assembler v0.1.2

positional arguments:
  {disasm,walk,asm}
    disasm           write source that reassembles to the input
    walk             trace from the entry points and report the data ranges
    asm              assemble a source file

options:
  -h, --help         show this help message and exit
```

- 使えない config、読めないファイル、組み立てられないソースでは、`Error: …` を標準エラー出力に書き、終了コード 1 で止まります。
- オプションのエラー（知らないオプション、必要なオプションが無い、`--cpu` に選べない値、数でない `-b`）では、使い方（`usage: …`）とエラーメッセージを標準エラー出力に書き、終了コード 2 で止まります。
- うまくいけば、終了コードは 0 です。
- 数を取るオプション（`-b`、`-e`、`-r`）は、Python の整数の書き方で読みます（`0x400`、`1024`、`0o2000`、`0x1_0000`）。負のアドレスはエラーです。
- この文書のアドレスと値の例は、すべて架空です。

## asm

ソースを組み立てて、バイト列をファイルに書きます。

<!-- run -->

```powershell
p68k asm --help
```

```text
usage: p68k asm [-h] -f FILE -o OUTPUT [--cpu {68000,68030}]

options:
  -h, --help           show this help message and exit
  -f, --file FILE      source file
  -o, --output OUTPUT  output file
  --cpu {68000,68030}  core (default: 68000)
```

- ソースは UTF-8 で読みます。
- コアは、次のように決まります。
  - ソースの 1 行目がヘッダー行（`;!p68k 68030`。`disasm` が書く）なら、ヘッダー行のコアです。ヘッダー行のあるソースには、`cpu` の行を書けません（[逆アセンブル出力](language.md#逆アセンブル出力)）。
  - ヘッダー行が無く、`cpu` の行（`cpu 68030`）があれば、そのコアです（[コア](language.md#コア)）。
  - どちらも無ければ、`--cpu` のコアです。
  - `--cpu` も無ければ、`68000` です。
  - `--cpu` を渡して、ヘッダー行か `cpu` の行のコアと違えば、エラーです。
- `org` で分かれた所の隙間は 0 で埋め、置いた所でいちばん低いアドレスから書きます。そのアドレスとバイト数を、標準エラー出力に 1 行で知らせます。

`hello.asm`:

<!-- file: hello.asm -->

```asm
    org 0x1000
    moveq #1,d0
    rts
```

<!-- run -->

```powershell
p68k asm -f hello.asm -o hello.bin
```

```text
# asm: 4 bytes at 0x00001000
```

組み立てられない行があると、位置と理由を書いて止まります。

`broken.asm`:

<!-- file: broken.asm -->

```asm
    org 0x1000
    bra missing
```

<!-- run -->

```powershell
p68k asm -f broken.asm -o broken.bin
```

```text
Error: line 2: undefined name 'missing'
```

## disasm

バイト列を、組み直せるソースにします。

<!-- run -->

```powershell
p68k disasm --help
```

```text
usage: p68k disasm [-h] [-i INPUT] [-b BASE] [-c CONFIG] [--cpu {68000,68030}]
                   [-r FROM TO] [--code] [-n] [-o OUTPUT]

options:
  -h, --help           show this help message and exit
  -i, --input INPUT    input file (instead of bins in the config)
  -b, --base BASE      address of the first input byte (default: 0)
  -c, --config CONFIG  config (a Python module)
  --cpu {68000,68030}  core (default: 68030)
  -r, --range FROM TO  output only these addresses (TO is included)
  --code               read the output range as instructions, ignoring data in
                       the config
  -n, --nodump         omit the address and word comments
  -o, --output OUTPUT  output file (default: standard output)
```

- 読むバイト列は、`-i` か、config の `bins` で渡します。どちらも無ければエラーです。
  - `-i` を渡すと、config の `bins` の代わりに使います。config のほかのキー（`data`、`labels`、`cpu` など）は、そのまま使います。
  - `-b` は、バイト列の先頭のアドレスです。`-i` のときの既定は 0 です。`bins` のときに `-b` を渡すと、`bins` のアドレスの代わりになります。
  - config を使う例は、[ROM 解析の流れ](workflow.md) にあります。
- コアは、`--cpu`、config の `cpu`、どちらも無ければ `68030` の順に決まります。出力の 1 行目に、そのコアのヘッダー行（`;!p68k 68030` など。逆アセンブル出力であることを示す行。[language.md](language.md#ファイルの種類)）を書きます。
- config の [`data`](config.md#data) の範囲はデータとして出し、ほかの所は頭から順に命令として読みます。命令として読めないワードは `dc.w` で出します。
- 名前とコメントは、config の [`labels`](config.md#labels)、[`comments`](config.md#comments)、[`equ`](config.md#equ)、[`vectors`](config.md#vectors) で付けます。
- `-r 始まり 終わり` を渡すと、その範囲だけを出します（[範囲だけを出す](#範囲だけを出す)）。
- 行の後ろには、行のアドレスと命令のワード（ダンプ）のコメントを付けます。`-n` を渡すと付けません。どちらでも、組み立てたバイト列は同じです。

<!-- run -->

```powershell
p68k disasm -i hello.bin -b 0x1000 --cpu 68000
```

```text
;!p68k 68000
    org 0x1000
    moveq #0x1,d0                        ; 00001000 7001
    rts                                  ; 00001002 4E75
```

<!-- run -->

```powershell
p68k disasm -i hello.bin -b 0x1000 --cpu 68000 -n
```

```text
;!p68k 68000
    org 0x1000
    moveq #0x1,d0
    rts
```

### 範囲だけを出す

`-r`（`--range`）で、見たい所だけを出せます。範囲は config の `data` と同じ書き方で、終わりのアドレスも含みます。

<!-- run -->

```powershell
p68k disasm -i hello.bin -b 0x1000 --cpu 68000 -r 0x1002 0x1003
```

```text
;!p68k 68000
    org 0x1002
    rts                                  ; 00001002 4E75
```

- ラベルは、全体を出すときと同じ名前になります。範囲の中で使う外のアドレスの名前（ラベルと config の `equ`）は、ソースの頭に `equ` の行で並べます。使わない名前は並べません。
- 範囲だけの出力も、`asm` で組み立てられます。できるのは、その範囲のバイト列です。
- 範囲の始まりや終わりが命令の途中なら、その命令の全体を出します。
- 範囲が、読むバイト列からはみ出すとエラーです。

`--code` を一緒に渡すと、config の `data` のうち、範囲の中の指定を無視して命令として読みます。データの範囲に残っている所が、命令かどうかを見るときに使います（例は [ROM 解析の流れ](workflow.md#3-逆アセンブルして眺める) にあります）。

- 範囲の外の `data` は、そのまま効きます。`-r` が無ければ、全体の `data` を無視します。
- `vectors` のベクターの所も、範囲の中なら命令として読みます。
- 命令として読めないワードは、データの行で出します。
- 命令の途中に当たったラベルとコメントは付けません。

出力の書き方（ラベル、データの行、コメント）は、[config.md の「出力」](config.md#出力) にあります。

## walk

入口から命令の流れをたどり、命令の無い所を、config の `data` の形で出します。

<!-- run -->

```powershell
p68k walk --help
```

```text
usage: p68k walk [-h] [-i INPUT] [-b BASE] [-c CONFIG] [--cpu {68000,68030}]
                 [-e ENTRY]

options:
  -h, --help           show this help message and exit
  -i, --input INPUT    input file (instead of bins in the config)
  -b, --base BASE      address of the first input byte (default: 0)
  -c, --config CONFIG  config (a Python module)
  --cpu {68000,68030}  core (default: 68030)
  -e, --entry ENTRY    entry point address (repeatable)
```

- 読むバイト列とコアの決まり方は、[disasm](#disasm) と同じです。
- 入口は、次のものから取ります。どれも無ければエラーです。
  - config の `entry`
  - `-e`（何度でも書ける。`entry` の後ろに足す）
  - config の `vectors` で読む例外ベクターのうち、実行を始めるアドレスを持つもの（リセットのときの PC など）の中身（[config.md の vectors](config.md#vectors)）
- 出力は、そのまま config に写せる Python の形です。`# ` で始まる行は、たどれなかった所の知らせで、Python のコメントなので、一緒に写しても構いません。

`loop.asm`:

<!-- file: loop.asm -->

```asm
    org 0x1000
    lea table,a0
    move.w (a0),d0
    jmp (a0,d0.w)
table:
    dc.w 0x0002,0x4E75
```

<!-- run -->

```powershell
p68k asm -f loop.asm -o loop.bin
```

```text
# asm: 14 bytes at 0x00001000
```

<!-- run -->

```powershell
p68k walk -i loop.bin -b 0x1000 --cpu 68000 -e 0x1000
```

```text
# walk: 3 instructions, 10 bytes (of 14 bytes)
# unresolved: 0x00001006
data = [
    [0x0000100A, 0x0000100D],
]
```

`jmp (a0,d0.w)` の飛び先は実行するまで分からないので、`walk` は表の後ろの `0x4E75`（`rts` の命令の形）をたどれず、表と一緒にデータの範囲に残します。

`# ` の行の種類は、次のとおりです。知らせの行は、`# 種類: 0x00001006 0x00001010` のように、アドレスを空白で区切って 1 行に並べます。その種類のアドレスが無ければ、行を出しません。

| 行 | 意味 |
| --- | --- |
| `# walk:` | たどった命令の数と、そのバイト数。config に `call_seeds` を書いたときは、入口に足した呼び先の数の行も出す |
| `# unreadable:` | 命令としてたどったのに、命令として読めなかった所 |
| `# unresolved:` | 飛び先の分からない命令（レジスターを使う飛び方など）のアドレス |
| `# outside:` | バイト列の外への飛び先のアドレス |
| `# overlaps:` | ほかの命令の途中から始まる命令のアドレス（命令の長さがずれて読んでいる目印） |

`# unresolved:` の命令の飛び先は、ソースを読んで調べ、config の `entry` に足します。足し方は [ROM 解析の流れ](workflow.md) にあります。
