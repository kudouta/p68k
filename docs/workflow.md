# ROM 解析の流れ

> p68k で ROM を読み解く手順を、練習用の小さな ROM で通します。コマンドの細かいことは [cli.md](cli.md)、config のキーは [config.md](config.md) を見てください。

ROM を読み解くときは、次の流れを繰り返します。下の節の 2〜5 が、この流れに当たります。

- `walk` で入口からたどり、命令の所とデータの所を分ける（2）
- `disasm` で逆アセンブルして眺める（3）
- 分かったこと（入口、データの形、名前、コメント）を config に書き、もう一度 `walk` と `disasm` を走らせる（4）
- 出力を `asm` で組み立て、元の ROM と同じバイト列に戻ることを確かめる（5）

この文書の ROM は、p68k のアセンブラで作る架空のものです。アドレスと値に意味はありません。

## 1. 練習用の ROM を作る

68000 の ROM の頭には、例外ベクターが並びます。アドレス 0 の 4 バイトが最初のスタックの値、アドレス 4 の 4 バイトが最初に実行するアドレスです。練習用の ROM は、ベクターを 2 つだけ置き、その後ろにプログラムを置きます。

プログラムは、文字列を書いた後、飛び先の表を使って 4 つの小さな処理を順に呼び続けます。表の飛び先はレジスターで決まるので、`walk` には飛び先が分かりません。そこは、手で読み解きます。

ソースでは、`print` が文字列を 1 字ずつ書く所、`loop` が表（`table`）を引いて `task0`〜`task3` を呼ぶ所です。

`practice.asm`:

<!-- file: practice.asm -->

```asm
; 練習用の ROM（68000）。アドレス 0 にベクター、その後ろにプログラム
        cpu 68000
        org 0
        dc.l 0x00010000         ; 最初のスタックの値
        dc.l start              ; 最初に実行するアドレス

start:  lea message,a0          ; 文字列の頭
        bsr print
        moveq #0,d0
loop:   lea table,a1            ; 飛び先の表
        move.w d0,d1
        add.w d1,d1
        move.w (a1,d1.w),d1
        jsr (a1,d1.w)
        addq.w #1,d0
        and.w #3,d0
        bra loop

print:  move.b (a0)+,d1         ; 0 まで 1 字ずつ書く
        beq done
        move.b d1,0xFF0000      ; 架空の出力のアドレス
        bra print
done:   rts

table:  dc.w task0-table,task1-table,task2-table,task3-table

task0:  rts
task1:  addq.l #1,0xFF1000
        rts
task2:  subq.l #1,0xFF1000
        rts
task3:  clr.l 0xFF1000
        rts

message:
        dc.b 'HELLO',0
```

<!-- run -->

```powershell
p68k asm -f practice.asm -o practice.bin
```

```text
# asm: 94 bytes at 0x00000000
```

ここからは、このソースを知らないものとして、`practice.bin` だけを読み解きます。

## 2. コードとデータを分ける

最初の config には、ROM の置き場所とコアと、例外ベクターの数だけを書きます。`vectors = 2` で、`walk` は 2 つ目のベクター（最初に実行するアドレス）の中身を入口にします。

`step1.py`:

<!-- file: step1.py -->

```python
bins = [("practice.bin", 0x0)]
cpu = "68000"
vectors = 2
```

<!-- run -->

```powershell
p68k walk -c step1.py
```

```text
# walk: 16 instructions, 46 bytes (of 94 bytes)
# unresolved: 0x0000001C
data = [
    [0x00000000, 0x00000007],
    [0x00000036, 0x0000005D],
]
```

- 16 の命令をたどり、0x36〜0x5D はたどれなかったので、データの範囲として出ています。0x0〜0x7 はベクターの所です。
- `# unresolved: 0x0000001C` は、0x1C の命令の飛び先が分からなかったという知らせです。

## 3. 逆アセンブルして眺める

`walk` の出した `data` を config に写して、`disasm` を走らせます。ベクターの所は、`disasm` が自分でデータとして出すので、写す必要はありません。

`step2.py`:

<!-- file: step2.py -->

```python
bins = [("practice.bin", 0x0)]
cpu = "68000"
vectors = 2
data = [
    [0x00000036, 0x0000005D],
]
```

<!-- run -->

```powershell
p68k disasm -c step2.py
```

```text
;!p68k 68000
    org 0x0
    dc.l 0x00010000                      ; 00000000 ; [....] ; vector 0: Reset Initial Interrupt Stack Pointer
    dc.l L_00000008                      ; 00000004 ; [....] ; vector 1: Reset Initial Program Counter
L_00000008:
    lea (L_00000058).w,a0                ; 00000008 41F8 0058
    bsr L_00000028                       ; 0000000C 611A
    moveq #0x0,d0                        ; 0000000E 7000
L_00000010:
    lea (L_00000036).w,a1                ; 00000010 43F8 0036
    move.w d0,d1                         ; 00000014 3200
    add.w d1,d1                          ; 00000016 D241
    move.w (0x0,a1,d1.w),d1              ; 00000018 3231 1000
    jsr (0x0,a1,d1.w)                    ; 0000001C 4EB1 1000
    addq.w #0x1,d0                       ; 00000020 5240
    and.w #0x3,d0                        ; 00000022 C07C 0003
    bra L_00000010                       ; 00000026 60E8
L_00000028:
    move.b (a0)+,d1                      ; 00000028 1218
    beq L_00000034                       ; 0000002A 6708
    move.b d1,(0xFF0000).l               ; 0000002C 13C1 00FF 0000
    bra L_00000028                       ; 00000032 60F4
L_00000034:
    rts                                  ; 00000034 4E75
L_00000036:
    dc.w 0x0008,0x000A,0x0012,0x001A,0x4E75,0x52B9,0x00FF,0x1000 ; 00000036 ; [........NuR.....]
    dc.w 0x4E75,0x53B9,0x00FF,0x1000,0x4E75,0x42B9,0x00FF,0x1000 ; 00000046 ; [NuS.....NuB.....]
    dc.w 0x4E75                          ; 00000056 ; [Nu]
L_00000058:
    dc.w 0x4845,0x4C4C,0x4F00            ; 00000058 ; [HELLO.]
```

読み取れること:

- 0x10〜0x1C の命令は、0x36 の表から `d0` 番目のワードを取り、表の頭に足した所を呼んでいます。0x36 は飛び先の表で、ワードは表の頭からの差です。
- 表の 4 つのワード（0x0008、0x000A、0x0012、0x001A）を 0x36 に足すと、飛び先は 0x3E、0x40、0x48、0x50 です。
- 0x3E〜0x57 のワードは、命令に見えます（0x3E の 0x4E75 は `rts`）。`walk` が飛び先を知らなかったので、データの範囲に入っていました。
- 0x58 からは `HELLO` と 0 の文字列で、0x8 で `a0` に入れ、0x28 で 1 字ずつ 0xFF0000 に書いています。

命令に見える所は、`-r` で範囲を、`--code` で命令として読むことを指定すると、config を直さずに確かめられます（[cli.md の「範囲だけを出す」](cli.md#範囲だけを出す)）。

<!-- run -->

```powershell
p68k disasm -c step2.py -r 0x3E 0x57 --code
```

```text
;!p68k 68000
    org 0x3E
    rts                                  ; 0000003E 4E75
    addq.l #0x1,(0xFF1000).l             ; 00000040 52B9 00FF 1000
    rts                                  ; 00000046 4E75
    subq.l #0x1,(0xFF1000).l             ; 00000048 53B9 00FF 1000
    rts                                  ; 0000004E 4E75
    clr.l (0xFF1000).l                   ; 00000050 42B9 00FF 1000
    rts                                  ; 00000056 4E75
```

0x3E、0x40、0x48、0x50 から始まる 4 つの処理が、どれも `rts` で終わっています。

## 4. 分かったことを config に書く

飛び先を `entry` に足して、もう一度 `walk` を走らせます。

`step3.py`:

<!-- file: step3.py -->

```python
bins = [("practice.bin", 0x0)]
cpu = "68000"
vectors = 2
entry = [0x003E, 0x0040, 0x0048, 0x0050]
```

<!-- run -->

```powershell
p68k walk -c step3.py
```

```text
# walk: 23 instructions, 72 bytes (of 94 bytes)
# unresolved: 0x0000001C
data = [
    [0x00000000, 0x00000007],
    [0x00000036, 0x0000003D],
    [0x00000058, 0x0000005D],
]
```

データの範囲が、表（0x36〜0x3D）と文字列（0x58〜0x5D）だけになりました。`# unresolved:` は、飛び先を調べ終えた後も出続けます。

この `data` に、表の形と、名前とコメントを足した config を作ります。

- [`entry`](config.md#entry) は、たどる入口です。`disasm` は、入口の行に `L_0000003E:` のようなラベルを付けます。[`labels`](config.md#labels) は、そのラベルを読める名前にするだけで、たどり方は変えません。
- `comments` の値は、文字列なら行の後ろに、`{"block": …}` なら行の前に出ます（[config.md の comments](config.md#comments)）。
- `fmt` の無いデータの範囲は、`dc.w` の並びで出ます（文字列も）。`fmt` の字は `b`・`w`・`l` です（[config.md の fmt](config.md#表の形に合わせて出す-fmt)）。

`practice_cfg.py`:

<!-- file: practice_cfg.py -->

```python
bins = [("practice.bin", 0x0)]
cpu = "68000"
vectors = 2
entry = [0x003E, 0x0040, 0x0048, 0x0050]

data = [
    {"range": [0x0036, 0x003D], "fmt": "w"},   # 飛び先の表（表の頭からの差）
    [0x0058, 0x005D],                          # 文字列
]

labels = {
    0x0008: "Start",
    0x0010: "MainLoop",
    0x0028: "Print",
    0x0034: "PrintDone",
    0x0036: "TaskTable",
    0x003E: "Task0",
    0x0040: "Task1",
    0x0048: "Task2",
    0x0050: "Task3",
    0x0058: "Message",
}

equ = {
    0xFF0000: {"name": "OUT_PORT", "comment": "1 字ずつ書く出力のアドレス"},
    0xFF1000: "Counter",
}

comments = {
    0x0008: {"block": "最初に実行する所"},
    0x001C: "表の飛び先を呼ぶ",
}
```

<!-- run -->

```powershell
p68k disasm -c practice_cfg.py
```

```text
;!p68k 68000
OUT_PORT equ 0xFF0000                    ; 1 字ずつ書く出力のアドレス
Counter equ 0xFF1000
    org 0x0
    dc.l 0x00010000                      ; 00000000 ; [....] ; vector 0: Reset Initial Interrupt Stack Pointer
    dc.l Start                           ; 00000004 ; [....] ; vector 1: Reset Initial Program Counter
; 最初に実行する所
Start:
    lea (Message).w,a0                   ; 00000008 41F8 0058
    bsr Print                            ; 0000000C 611A
    moveq #0x0,d0                        ; 0000000E 7000
MainLoop:
    lea (TaskTable).w,a1                 ; 00000010 43F8 0036
    move.w d0,d1                         ; 00000014 3200
    add.w d1,d1                          ; 00000016 D241
    move.w (0x0,a1,d1.w),d1              ; 00000018 3231 1000
    jsr (0x0,a1,d1.w)                    ; 0000001C 4EB1 1000 ; 表の飛び先を呼ぶ
    addq.w #0x1,d0                       ; 00000020 5240
    and.w #0x3,d0                        ; 00000022 C07C 0003
    bra MainLoop                         ; 00000026 60E8
Print:
    move.b (a0)+,d1                      ; 00000028 1218
    beq PrintDone                        ; 0000002A 6708
    move.b d1,(OUT_PORT).l               ; 0000002C 13C1 00FF 0000
    bra Print                            ; 00000032 60F4
PrintDone:
    rts                                  ; 00000034 4E75
TaskTable:
    dc.w 0x0008                          ; 00000036 ; [..]
    dc.w 0x000A                          ; 00000038 ; [..]
    dc.w 0x0012                          ; 0000003A ; [..]
    dc.w 0x001A                          ; 0000003C ; [..]
Task0:
    rts                                  ; 0000003E 4E75
Task1:
    addq.l #0x1,(Counter).l              ; 00000040 52B9 00FF 1000
    rts                                  ; 00000046 4E75
Task2:
    subq.l #0x1,(Counter).l              ; 00000048 53B9 00FF 1000
    rts                                  ; 0000004E 4E75
Task3:
    clr.l (Counter).l                    ; 00000050 42B9 00FF 1000
    rts                                  ; 00000056 4E75
Message:
    dc.w 0x4845,0x4C4C,0x4F00            ; 00000058 ; [HELLO.]
```

- `labels` の名前は、定義の行と、そこを指すオペランドの両方に出ます（`bsr Print`、`lea (Message).w,a0`）。
- [`equ`](config.md#equ) は、バイト列の外のアドレス（RAM や入出力のアドレス）の名前です。出力の頭に `equ` の行が出て、オペランドもその名前になります。
- 表の `fmt` を `"w"` にしたので、表のワードが 1 行に 1 つずつ並びます。

## 5. 組み直して確かめる

出力をファイルに書き、`asm` で組み立てて、元の ROM と比べます。`-n` で、アドレスとワードのコメントを省きます。出力の 1 行目がヘッダー行（`;!p68k 68000`）なので、`asm` はコアを指定しなくても 68000 で組み立てます。

<!-- run:silent -->

```powershell
p68k disasm -c practice_cfg.py -n -o practice.000.asm
```

<!-- run -->

```powershell
p68k asm -f practice.000.asm -o rebuilt.bin
```

```text
# asm: 94 bytes at 0x00000000
```

<!-- check:same practice.bin rebuilt.bin -->

`rebuilt.bin` は、`practice.bin` と同じバイト列です。`-n` を付けない出力でも、コメントは組み立てに影響しないので、同じバイト列になります。比べるには、PowerShell なら次のようにします。同じなら `True` が出ます。

```powershell
(Get-FileHash practice.bin).Hash -eq (Get-FileHash rebuilt.bin).Hash
```

ほかのシェルなら `cmp practice.bin rebuilt.bin` です。同じなら何も出ません。

組み直して同じバイト列に戻れば、逆アセンブルが ROM をすべて写せていると分かります。ラベルの名前やコメントを足しても、バイト列は変わりません。

## 繰り返す

本物の ROM では、1 回で全部は分かりません。`walk` の `# unresolved:` の所や、データの範囲に残った命令らしい所を読み、分かったことを config に足して、「3. 逆アセンブルして眺める」から「5. 組み直して確かめる」までを繰り返します。

- 命令として読めない所は、`dc.w` で出ます。命令の途中から読んでいることもあるので、`# overlaps:` の行も見ます。
- 飛び先の表が絶対アドレスの並びなら、`fmt` を `"l"` にすると、アドレスが名前で出ます（[config.md の data](config.md#data)）。
- 入口が多い ROM では、`call_seeds` で、よく呼ばれる所を入口に足せます（[config.md の call_seeds](config.md#call_seeds)）。
- 戻り先をレジスターに入れてから飛ぶ書き方は、`follow` でたどれます（[config.md の follow](config.md#follow)）。
- config は Python のファイルなので、残しておけば、いつでも同じ出力を作り直せます。

### 実物の ROM で見ること

練習用の ROM は、1 つのファイルがアドレス 0 から始まり、先頭にベクターがある形でした。実物の ROM では、次の所も見ます。

- ROM のアドレスが 0 でないときは、`bins` にそのアドレスを書きます。ROM が複数のファイルに分かれていれば、`bins` に並べます。続いていなければエラーです（[config.md の bins](config.md#bins)）。
- ベクターの表が先頭に無いときは、`vectors` に表のアドレスと数を書きます（[config.md の vectors](config.md#vectors)）。
- 上位のバイトを見ない 24 ビットのアドレスで飛ぶ ROM では、`# outside:` に、上位のバイトの付いた飛び先が並びます。`address_bits = 24` にすると、たどれます（[config.md の address_bits](config.md#address_bits)）。
- CPU には未定義でも、システムの呼び出しに使うワード（A-line のワードなど）があると、そこで `# unreadable:` になります。`next_words` に範囲を書くと、その先もたどれます（[config.md の next_words](config.md#next_words)）。
- `# unreadable:` がほかの所に出たら、データを命令としてたどっていないかを見ます。前の飛び先か、その表の読み方が違っていることがあります。
- 知らせの行の意味は、[cli.md の walk](cli.md#walk) の表にあります。
