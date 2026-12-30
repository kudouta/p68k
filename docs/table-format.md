# 命令の表の書式

命令の表、アドレッシングモードの表、値の表、規則の表の書き方です。
表を書く人は、この文書と [modeled-scope.md](modeled-scope.md) と、PRM のページの画像だけを見て書きます。

**この文書の例は、すべて架空です。** 命令の名前（`frob`、`quux` など）も、ビットの並びも、値の表も、モードの値も、出所のページ（900 番台。PRM には無いページ）も、でたらめに決めたもので、68000 ファミリーの命令ではありません。ビットの並びがたまたま本物の命令と同じになっていても、偶然です。例から値を写さず、値はすべて PRM のページから書いてください。

## ファイル

| ファイル | 中身 |
| --- | --- |
| `src/p68k/tables/instructions/<ブロック>.yaml` | 命令の表。ブロック（`base`、`fpu` など）ごとに 1 つ |
| `src/p68k/tables/modes.yaml` | アドレッシングモードの表 |
| `src/p68k/tables/encodings.yaml` | 値の表（欄の値と、その意味の対応） |
| `src/p68k/tables/sizes.yaml` | サイズの表（サイズの字と、続くワードの長さ） |
| `src/p68k/tables/word_types.yaml` | ワードの型（同じ形のワードに名前を付けて 1 回だけ書く） |
| `src/p68k/tables/rules.yaml` | 規則の表（CPU によって読み方が変わる所のバージョン） |
| `src/p68k/tables/vectors.yaml` | 例外ベクターの表（ベクターの番号、オフセット、中身、割り当て） |

どのファイルも、表に書くのは値だけです。ただし、出力の型（`asm`）と名前の型（`name`）は、Python の `str.format` の書式で書きます（下の「出力の型」）。

### 書式のバージョン

この文書の書式のバージョンは **2** です。どのファイルも、いちばん上に `format: 2` を書きます。命令の表のファイルは、`format` と `rows`（行の並び）の 2 つのキーにします。表を読み込むときにバージョンが合っているかを確かめ、合わなければ読みません。書式を変えるときはバージョンを上げ、すでに書いた表は変換のスクリプトで移します。

バージョン 2 での変更（バージョン 1 から）: アドレッシングモードの表の `categories` を外しました。モードの形の欄の `size_from` に `operand` を書けるようにしました（下の「アドレッシングモードの表」）。

書き方を足すだけで、すでに書いた表がそのまま正しく読める変更では、バージョンを上げません。キーを外す、意味を変える、といった変更のときにバージョンを上げます。

バージョン 2 の中で足したものは、次のとおりです。

- `displacement` の `base` に `extension` を書けるようにした
- `access` に `addr` を足した
- `register` の欄に `as_mode` と `indirect` を足した
- `modes` の項目に `size` を足した
- 行に `equal_fields` と `unequal_fields` を足した
- モードの形の `signed`・`unsigned` の欄に `address` を足した
- サイズの表に `pending` を足した
- 行に `special_case_of` を足した
- モードの形の `displacement` の欄に `address` を足した
- 規則の表の読み方に `size` を足した
- 例外ベクターの表（`vectors.yaml`）を足した

```yaml
format: 2
rows:
  - name: frob
    ...
```

この文書の例は、行の部分だけを見せています。

## 命令の表

1 行に、命令の形を 1 つ書きます。PRM の命令のページの図 1 つが、ふつうは 1 行になります。

```yaml
- name: frob                      # 名前（サイズを除く）。欄の値で変わるなら型で書く
  block: base                     # ブロックの名前
  source: [901, 951]              # 出所の PDF のページ（命令のページ、命令の形の一覧のページ）
  words:                          # ワードごとのビットの並び（上のワードから）
    - "1001 1 reg:3 size:2 ea:6"
  fields:                         # 欄の読み方
    size: {kind: encoding, encoding: size_frob}
    ea:   {kind: ea, access: r, modes: [postincrement, absolute_l, pc_index]}
    reg:  {kind: register, file: d, access: rw}
  asm: "frob.{size} {ea},{reg}"   # 出力の型
  flow: next                      # 流れの種類
```

| キー | 必須 | 中身 |
| --- | :-: | --- |
| `name` | ○ | 命令の名前。小文字。欄の値で名前が変わる命令は、型で書く（`"zb{cc}"` など） |
| `block` | ○ | ブロックの名前。どのコアがこのブロックを使うかは、コアのファイルが決める |
| `source` | ○ | 出所の PDF のページ番号の並び。**その行を書くのに読んだページをすべて書く** |
| `words` | ○ | ワードごとのビットの並びか、ワードの型（下の「ビットの並び」「ワードの型」） |
| `fields` | | 欄の読み方（下の「欄の種類」）。`words` に出てくる欄は、すべてここに書く |
| `asm` | ○ | 出力の型（下の「出力の型」） |
| `flow` | ○ | `next`、`jump`、`branch`、`call`、`jump_indirect`、`call_indirect`、`return`、`trap` のどれか |
| `size` | | オペランドのサイズが欄で決まらず、いつも同じなら、その字（`w` など）。即値の長さなどに使います。名前の後ろに字を付けるかどうかは、`name` と `asm` の型で決まり、`size` を書いても字は付きません |
| `reads` | | 続くワードを読む欄の順（下の「続くワードの欄と読む順」）。続くワードを読む欄が 2 つ以上あるときは必ず書く |
| `equal_fields` | | 2 つの欄の名前の並び。その 2 つの欄の値が等しいときだけ、この行に当たる（下の「行の分け方」） |
| `unequal_fields` | | 2 つの欄の名前の並び。その 2 つの欄の値が違うときだけ、この行に当たる |
| `special_case_of` | | ほかの行の名前。この行が、その行の特別な場合であることを表す（下の「行の分け方」） |
| `note` | | 補足。PRM の脚注や、読み方に迷った所を書く |

- `flow` の `trap` は、例外を起こすことが命令の働きであるもの（条件が合ったときだけ起こすものも含む）に書きます。命令の働きがほかにあり、その検査の結果として例外になりうるもの（欄やオペランドの値によって例外になるもの）は `next` にします。

### ビットの並び

- 1 ワードを 1 つの文字列で、左（ビット 15）から右（ビット 0）へ書きます。
- 空白で区切った 1 つずつのうち、`0` と `1` だけでできたものは**固定のビット**、`名前:幅` の形のものは**欄**です。
- 欄の名前は、小文字の英字で始め、小文字の英字、数字、`_` で書きます。`yes`、`no`、`on`、`off`、`true`、`false` は使えません（YAML が `fields` のキーを真偽値として読むため。下の「書かないもの」）。
- 固定のビットと欄の幅の合計は、16 にします。
- 区切りの空白は読みやすさのためだけのもので、意味はありません。PRM の図の区切りに合わせると見比べやすくなります。
- PRM の図で欄の名前が付いていても、その行で値が決まっているなら、固定のビットで書きます（`frob` と `frobx` が 1 ビットだけ違うなら、別の行にして、そのビットを固定で書く）。
- オペランドのための拡張ワード（即値、変位、絶対アドレスなど）は、`words` に書きません。`words` には、命令の形を決めるワードだけを書きます。拡張ワードは、欄が読みます（下の「続くワードの欄と読む順」）。

### ワードの型

同じ形のワードが何行にも出てくるときは、`word_types.yaml` に名前を付けて 1 回だけ書き、行からは名前で引きます。

```yaml
# word_types.yaml
word_types:
  zfp_gen:
    source: [920]
    word: "op:7 dst:3 1 fmt:3 0 rm:1"
    fields:
      fmt: {kind: encoding, encoding: fp_format_zz}
      dst: {kind: register, file: fp, access: w}
  zpair:
    source: [921]
    word: "du:3 rk:1 rn:3 0110 dc:3 10"
    fields:
      rk: {kind: encoding, encoding: register_kind}
      rn: {kind: register, file_from: rk, access: rw}
      du: {kind: register, file: d, access: r}
      dc: {kind: register, file: d, access: rw}
  zbrief:
    source: [926]
    word: "disp:10 xs:1 xr:3 xk:1 fm:1"
    fields:
      xk:   {kind: encoding, encoding: register_kind}
      xr:   {kind: register, file_from: xk, access: r}
      xs:   {kind: encoding, encoding: index_size_zz}
      disp: {kind: signed}
  zfull:
    source: [927]
    word: "iis:3 000 ods:2 xs:1 bds:2 xk:1 fm:1 xr:3"
    fields:
      xk:  {kind: encoding, encoding: register_kind}
      xr:  {kind: register, file_from: xk, access: r}
      xs:  {kind: encoding, encoding: index_size_zz}
      bds: {kind: encoding, encoding: ext_size_zz}
      ods: {kind: encoding, encoding: ext_size_zz}
```

行の `words` には、文字列の代わりに `{type: 型の名前}` を書けます。

- `fix`: 型の欄を、固定のビットに変えます（`{op: "1001011"}`）。幅は欄の幅と同じにします。行ごとに違う opmode などは、これで書きます。固定した欄は欄でなくなるので、型の `fields` にあるその欄の設定は使いません。
- `rename`: 型の欄の名前を変えます（`{rn: rn1}`）。1 つの行の中で同じ型を 2 回以上使うときは、欄の名前が重ならないように変えます。型の欄の設定の中で欄を指している所（`file_from`、`size_from`、`when`、`reverse_when` の欄の名前）も、同じように変わります。
- 型の `fields` は、名前を変えたうえで行の `fields` に足されます。行の `fields` に同じ名前があれば、行のほうを使います。
- 型は、固定のビットと欄の名前を入れ替えるだけです。条件や計算は持てません。
- 型を使った行にも、`source` にその命令のページを書きます。型の `source` は、型を書くのに読んだページです。

### 欄の種類

| `kind` | 読み方 | 設定 |
| --- | --- | --- |
| `register` | レジスターの番号 | `file`（`d`、`a`、`fp` など。レジスターの種類）か、`file_from`（種類を決める別の欄の名前。その欄は `kind: encoding` で、値の表がレジスターの種類を返す）か、`as_mode`（下の「レジスターの欄がモードを表す」）。`indirect`（下の「レジスターが指すメモリー」）。`access` |
| `ea` | アドレッシングモード（Mode の欄と Register の欄） | `modes`（使えるモードの並び）、`access`、`order`（`mode_register` が既定。`register_mode` なら上位が Register）、`size_from`（即値の長さを決める欄の名前。書かなければ行の `size` キーの字。`modes` に `immediate` があり、行に `size` キーが無ければ、必ず書く） |
| `encoding` | 値の表を引いた字 | `encoding`（値の表の名前）。表に無い値なら、その行に当たらない（未定義） |
| `unsigned` | 符号の無い数 | `zero_means`（0 のときの値。無ければ 0 のまま）。続くワードから読むなら `bits` と `words`。`address`（モードの形の欄だけ。下の「アドレッシングモードの表」） |
| `signed` | 2 の補数の数 | 続くワードから読むなら `bits` と `words`、または `size_from`。`address`（モードの形の欄だけ） |
| `immediate` | 続くワードの即値 | `size_from`（サイズの字を決める欄の名前）か `bits` と `words`（値の幅と、占めるワードの数） |
| `displacement` | 変位（飛び先やアドレスを計算する） | `base`（計算の起点。命令のアドレスからのバイト数か、`extension`）、`rule`（規則の表の名前。特別な値の読み方）。続くワードから読むなら `bits` と `words`、または `size_from`。`address`（モードの形の欄で、`base` があるときだけ。下の「アドレッシングモードの表」） |
| `register_list` | レジスターの並びのマスク | `files`（マスクの欄の左のビットから右のビットへ、各ビットに当たるレジスター）、`reverse_when`（条件に当たるときは、`files` を逆の順に当てる。下の「条件」） |
| `reserved` | 決まった値でなければならない欄 | `value`（欄と同じ幅の `0` と `1` の文字列。違えば未定義） |

`register` と `ea` の `access` は、そのオペランドの使い方です。`r`（読む）、`w`（書く）、`rw`（読んで書く）、`addr`（オペランドを読み書きせず、計算したアドレスだけを使う。`ea` の欄と、`as_mode` を書いた `register` の欄だけ）のどれかを書きます。

ここに無い読み方が要るときは、作らずに `note` に書いて、作業を止めて相談してください。

### 続くワードの欄と読む順

- `fields` にあって `words` に出てこない欄は、**続くワードの欄**です。命令の形を決めるワード（`words`）の後ろに続くワードから読みます。
- 続くワードの欄には、`bits` と `words` の両方（値の幅と、占めるワードの数。値は占めるワードの下位のビットにある）か、`size_from` を書きます。`words` は省けません。
- `size_from` は、サイズの字を決める欄の名前です。その欄を値の表で引いた字を、サイズの表で引いて、値の幅とワードの数を決めます（`pending` の字のときは、下の「サイズの表」）。`size_from` を書かず、行に `size` キーがあれば、その字を使います。どちらも無ければ、その欄は書式のエラーです（テストが見つけます）。
- `ea` の欄も、モードによっては続くワードを読みます（アドレッシングモードの表の形が決める）。
- 続くワードを読む欄（続くワードの欄と `ea` の欄）が 2 つ以上ある行は、読む順を `reads` に書きます。読む順は、PRM の命令のページと命令の形の一覧から書きます。

```yaml
- name: zlnk
  block: base
  source: [922, 951]
  words: ["0110 0011 1010 0 ay:3"]
  fields:
    ay:   {kind: register, file: a, access: rw}
    disp: {kind: signed, bits: 24, words: 2}
  asm: "zlnk {ay},#{disp}"
  flow: next
- name: zcpy
  block: base
  source: [923, 951]
  words: ["10 size:2 src:6 dst:6"]
  fields:
    size: {kind: encoding, encoding: size_frob}
    src:  {kind: ea, access: r, size_from: size, modes: [absolute_w, immediate]}
    dst:  {kind: ea, access: w, modes: [absolute_l, an_displacement]}
  reads: [dst, src]
  asm: "zcpy.{size} {src},{dst}"
  flow: next
```

### 使えるモード

- `modes` には、命令のページのモードの表で使えるとされたモードを、アドレッシングモードの表の名前ですべて並べます。分類の名前（data alterable など）では書きません。
- 条件の付くモードは、`{mode: 名前, when: 条件}` で書きます。

```yaml
    ea: {kind: ea, access: r, modes: [predecrement, absolute_w, {mode: dn, when: {fmt: [q, y]}}]}
```

  この例は「Dn は、欄 `fmt` を値の表で引いた字が `q` か `y` のときだけ使える」という意味です。

- CPU によって使えるかが変わるモード（PRM の表の区切りの下にあるものや、脚注で CPU が限られたもの）は、`{mode: 名前, block: ブロックの名前}` で書きます。
- モードによってオペランドのサイズが変わるときは、そのモードを `{mode: 名前, size: サイズの字}` で書きます。そのモードのときのオペランドのサイズは、行の `size` キーや `ea` の欄の `size_from` ではなく、この字になります。即値などの長さ（モードの形の欄の `size_from: operand`）も、この字で決まります。`when` や `block` と一緒に書けます。

```yaml
    ea: {kind: ea, access: r, modes: [{mode: an, size: k}, absolute_l, {mode: literal, size: h}]}
```

  この例は「An のときのオペランドのサイズは `k`、`literal` のときは `h`（`literal` の値の長さも `h` で決まる）」という意味です。ほかのモードは、行の `size` キーか `size_from` で決まります。

- `when`、`block`、`size` は、1 つの項目に、どれをいくつ組み合わせて書いても構いません。たとえば `{mode: dn, when: {fmt: [q]}, block: ext_frob}` は「Dn は、`ext_frob` のブロックを使う CPU で、欄 `fmt` を引いた字が `q` のときだけ使える」という意味です。

### 条件

`when` と `reverse_when` の条件は、「欄の名前: 値の並び」の組です。欄の値（`encoding` の欄なら引いた字、`ea` の欄ならモードの名前）が、並びのどれかなら当たります。組が複数あれば、すべてに当たるときだけ当たります。

## 出力の型

`asm` は Python の `str.format` の書式で、`str.format_map` で埋めます。

- 差し込み口 `{名前}` の名前は、`fields` の欄の名前です。フロントエンドが、欄を種類に合わせて文字にして（`ea` ならモードの書き方で、`encoding` なら引いた字で）埋めます。
- 差し込み口の並びが、オペランドの並び（PRM の Assembler Syntax の並び）になります。オペランドの構造（モード、`access`、計算したアドレス）も、この並びで返します。
- `{size}` のように名前の後ろのサイズを書くときは、`.` も型に書きます（`"frob.{size} ..."`）。
- 波括弧そのものを出すときは、Python の決まりどおり `{{` と `}}` と書きます。
- レジスターの名前など、欄でない決まった字は、そのまま書きます（`"zmov {ea},usp"`）。

`name` も同じ書式で書けます。欄で名前が変わる命令（条件の欄で名前の後半が変わるなど）は、`name: "zb{cc}"` のように書き、`asm` は `"zb{cc}.{size} {target}"` のように書きます。

## 行の分け方

- 固定のビットが違えば、別の行にします。
- 欄の値によってオペランドの数や並びが変わるなら、その欄を固定のビットにして、値ごとに別の行にします。
- 1 つの欄の値が、2 つのオペランドのレジスターの種類を同時に決めるときも、その欄を固定のビットにして、値ごとに別の行にします（`file_from` は 1 つの欄から 1 つの種類しか引けないため）。
- 欄の一部のビットで、残りのビットの読み方（数か、レジスターの番号か、決まった名前か）が変わるときは、その一部のビットを固定のビットにして行を分け、残りを読み方に合わせた欄に割ります。使わないビットは `reserved` の欄にします。決まった名前になるときは、欄にせず `asm` に字で書きます。
- 2 つの欄の値が等しいかどうかで、名前やオペランドの数や並びが変わるときは、ビットの並びが同じ 2 つの行にし、片方に `equal_fields`、もう片方に `unequal_fields` で同じ 2 つの欄を書きます。この 2 つの行は重ならないものとして扱います（下の「欄の値が等しいかで形が変わる」）。2 つの欄は同じ幅にします。
- 1 つの行に当たるビット列が、ほかの行にも当たってはいけません。重なりは、コアが並べるブロックの組ごとに調べます（テストが調べます）。違うブロックの行どうしは、同じコアに並ばなければ重なってかまいません。アドレッシングモードの表の形（`forms`）も同じです。
- ただし、PRM が、ある命令の一部のワード（欄や続くワードが決まった値のもの）を、別の名前の命令として載せているときは、そのワードを別の行に書き、`special_case_of` にもとの行の名前を書きます（下の「ほかの行の特別な場合」）。`special_case_of` を書いた行には、次の決まりがあります（テストが確かめます）。
  - もとの行と同じブロックに置きます。
  - 1 ワード目の固定のビットは、もとの行の 1 ワード目の固定のビットをすべて含み、値も同じにします。
  - 2 ワード目以降のうち、もとの行の `words` にもあるワードは、そのワードの固定のビットをすべて含み、値も同じにします。
  - 2 ワード目以降のうち、もとの行の `words` に無いワードは、もとの行では続くワードの欄が読む位置に置きます。
  - 両方の行に当たるワードは、`special_case_of` を書いた行として読みます。この 2 つの行は重ならないものとして扱います。
  - `special_case_of` を書いた行を、ほかの行の `special_case_of` で名指しすることはできません（特別な場合の特別な場合は作りません）。

## 架空の例

どれも、書きにくい形を書式で書けることを示すための架空の命令です。

### 2 ワード目のビットで名前が変わる

```yaml
- name: quuxa
  block: ext_frob
  source: [902, 952]
  words:
    - "1010 0110 size:2 ea:6"
    - "0110 rk:1 rn:3 1011 0010"
  fields:
    size: {kind: encoding, encoding: size_quux}
    ea:   {kind: ea, access: r, modes: [postincrement, an_index, absolute_w]}
    rk:   {kind: encoding, encoding: register_kind}
    rn:   {kind: register, file_from: rk, access: r}
  asm: "quuxa.{size} {ea},{rn}"
  flow: next
- name: quuxb
  block: ext_frob
  source: [902, 952]
  words:
    - "1010 0110 size:2 ea:6"
    - "0110 rk:1 rn:3 1011 0011"
  fields: {...}                     # quuxa と同じ
  asm: "quuxb.{size} {ea},{rn}"
  flow: next
```

レジスターの種類のビットと番号のビットが続く所は、`rk` と `rn` のように 2 つの欄に分けて書き、`file_from` でつなぎます。

### レジスターの組

```yaml
- name: zdivl
  block: ext_frob
  source: [903, 953]
  words:
    - "0011 1001 10 ea:6"
    - "dr:3 1010 dq:3 110101"
  fields:
    ea: {kind: ea, access: r, modes: [an, absolute_l, immediate]}
    dq: {kind: register, file: d, access: rw}
    dr: {kind: register, file: d, access: rw}
  size: l
  asm: "zdivl.l {ea},{dr}:{dq}"
  flow: next
```

### マスクの向きが変わる

```yaml
- name: zmovm
  block: base
  source: [904, 951]
  words:
    - "1101 0 sz:1 1 0 1 1 ea:6"
    - "mask:16"
  fields:
    sz:   {kind: encoding, encoding: size_one_bit}
    ea:   {kind: ea, access: w, modes: [an_displacement, absolute_w]}
    mask: {kind: register_list, files: [a5, d2, a0, d7, d1, a3, d4, a6, d0, a2, d6, a7, d3, a1, d5, a4],
           reverse_when: {ea: [absolute_w]}}
  asm: "zmovm.{sz} {mask},{ea}"
  flow: next
```

### 欄の値で、続くワードの数が変わる

```yaml
- name: "zt{cc}"
  block: ext_frob
  source: [905, 954]
  words: ["1000 0010 cc:4 0 110"]
  fields:
    cc:  {kind: encoding, encoding: condition_zz}
    imm: {kind: immediate, bits: 24, words: 2}
  asm: "zt{cc}.w #{imm}"
  flow: trap
- name: "zt{cc}"
  block: ext_frob
  source: [905, 954]
  words: ["1000 0010 cc:4 0 011"]
  fields:
    cc: {kind: encoding, encoding: condition_zz}
  asm: "zt{cc}"
  flow: trap
```

### 制御レジスターの表を引く

```yaml
- name: zmovc
  block: ext_ctrl
  source: [906, 955]
  words:
    - "0010 0111 1001 0110"
    - "cr:12 rk:1 rn:3"
  fields:
    rk: {kind: encoding, encoding: register_kind}
    rn: {kind: register, file_from: rk, access: w}
    cr: {kind: encoding, encoding: control_register_zz}
  asm: "zmovc {cr},{rn}"
  flow: next
```

向きのビットで、オペランドの並びが逆になる命令は、そのビットを固定にして 2 行に分けます。

### 形式の欄で、使えるモードと名前の後ろのサイズが変わる

```yaml
- name: zfabs
  block: fpu
  source: [907, 956]
  words:
    - "0111 cpid:3 101 ea:6"
    - {type: zfp_gen, fix: {rm: "1", op: "1001011"}}   # ワードの型（上の「ワードの型」）
  fields:
    cpid: {kind: unsigned}             # コプロセッサー ID。どの値を使うかは規則の表とコアが決める
    ea:   {kind: ea, access: r, size_from: fmt,
           modes: [postincrement, pc_displacement, immediate, {mode: dn, when: {fmt: [q, y]}}]}
  asm: "zfabs.{fmt} {ea},{dst}"
  flow: next
  note: 'Dn は形式が q か y のときだけ（モードの表の脚注）'
```

### 同じ型のワードを 1 つの行で 2 回使う

```yaml
- name: zcas2
  block: ext_frob
  source: [924, 957]
  words:
    - "0110 1 size:2 100101011"
    - {type: zpair, rename: {rk: rk1, rn: rn1, du: du1, dc: dc1}}
    - {type: zpair, rename: {rk: rk2, rn: rn2, du: du2, dc: dc2}}
  fields:
    size: {kind: encoding, encoding: size_quux}
  asm: "zcas2.{size} {dc1}:{dc2},{du1}:{du2},({rn1}):({rn2})"
  flow: next
```

### 分岐の変位と、名前の型

```yaml
- name: "zb{cc}"
  block: base
  source: [908, 951]
  words: ["1110 disp:8 cc:4"]
  fields:
    cc:   {kind: encoding, encoding: condition_zz}
    disp: {kind: displacement, base: 6, rule: branch_disp_zz}
  asm: "zb{cc} {disp}"
  flow: branch
```

### 0 がほかの数を表す欄

```yaml
- name: zaddq
  block: base
  source: [909, 951]
  words: ["1100 size:2 data:3 1 ea:6"]
  fields:
    data: {kind: unsigned, zero_means: 6}
    size: {kind: encoding, encoding: size_frob}
    ea:   {kind: ea, access: rw, modes: [predecrement, an_index]}
  asm: "zaddq.{size} #{data},{ea}"
  flow: next
```

### 行き先の Mode と Register が逆に並ぶ

```yaml
    - "10 src:6 size:2 dst:6"
  fields:
    dst: {kind: ea, order: register_mode, access: w, modes: [...]}
```

### レジスターの欄がモードを表す

```yaml
- name: zqel
  block: base
  source: [925, 952]
  words: ["1011 ax:3 01 0110 ay:3"]
  fields:
    ay: {kind: register, as_mode: an_displacement, access: r}
    ax: {kind: register, as_mode: an_displacement, access: w}
  reads: [ay, ax]
  asm: "zqel {ay},{ax}"
  flow: next
```

命令の図に Mode の欄が無く、レジスターの番号の欄だけがあるのに、資料がそのオペランドを決まったアドレッシングモードとして書いているときは、`register` の欄に `as_mode` を書きます。

- `as_mode` の値は、アドレッシングモードの表のモードの名前です。そのモードの Register が `reg`（番号）のものに限ります。欄の値が、そのモードの Register の欄の値になります。
- `file` と `file_from` は書きません（レジスターの種類は、モードの形の `syntax` で決まります）。
- オペランドは、そのモードの `ea` の欄と同じに扱います。モードの形が続くワードを読むなら、この欄も続くワードを読む欄に数え、`reads` に並べます。`access` はオペランドの使い方で、`size_from` も `ea` の欄と同じに書けます。
- 出力は、モードの形の `syntax` のとおりです。この例なら「zqel (12,a3),(34,a5)」のような形になります。`asm` に、モードの書き方の字（括弧など）を書き足しません。

### レジスターが指すメモリー

```yaml
- name: zswp
  block: ext_frob
  source: [926, 954]
  words:
    - "0111 0010 1100 1001"
    - "pk:1 pn:3 0110 10 dv:3 001"
  fields:
    pk: {kind: encoding, encoding: register_kind}
    pn: {kind: register, file_from: pk, indirect: true, access: rw}
    dv: {kind: register, file: d, access: r}
  asm: "zswp {dv},({pn})"
  flow: next
```

資料が、レジスターの番号の欄を「オペランドのアドレスを持つレジスター」として書いていて、そのオペランドがアドレッシングモードの表のどのモードにも当たらないときは、`register` の欄に `indirect: true` を書きます。モードに当たるときは、`as_mode` を使います。

- オペランドは、レジスターが持つアドレスにあるメモリーです。`access` は、そのメモリーのオペランドの使い方（`r`、`w`、`rw`）です。レジスターそのものは読むだけです。
- レジスターの種類は、ふだんの `register` の欄と同じく `file` か `file_from` で書きます。`as_mode` とは一緒に書きません。
- 出力の括弧などは、`asm` に字で書きます（この例の出力は「zswp d3,(a5)」や「zswp d3,(d5)」のような形）。

### 欄の値が等しいかで形が変わる

```yaml
- name: zmod
  block: base
  source: [928, 958]
  words:
    - "1010 0111 01 ea:6"
    - "0 rp:3 0110 0000 0 rq:3"
  fields:
    ea: {kind: ea, access: r, modes: [dn, absolute_l]}
    rp: {kind: register, file: d, access: w}
    rq: {kind: register, file: d, access: rw}
  equal_fields: [rp, rq]
  size: w
  asm: "zmod.w {ea},{rq}"
  flow: next
- name: zmodx
  block: base
  source: [928, 958]
  words:
    - "1010 0111 01 ea:6"
    - "0 rp:3 0110 0000 0 rq:3"
  fields:
    ea: {kind: ea, access: r, modes: [dn, absolute_l]}
    rp: {kind: register, file: d, access: w}
    rq: {kind: register, file: d, access: rw}
  unequal_fields: [rp, rq]
  size: w
  asm: "zmodx.w {ea},{rp}:{rq}"
  flow: next
```

この例は「`rp` と `rq` が同じ値なら `zmod`、違えば `zmodx`」という意味です。

### ほかの行の特別な場合

```yaml
- name: "zt{cc}"
  block: base
  source: [929, 959]
  words: ["0101 1011 cc:4 0000"]
  fields:
    cc:  {kind: encoding, encoding: cond_zz}
    val: {kind: immediate, bits: 16, words: 1}
  asm: "zt{cc} #{val}"
  flow: next
- name: zidle
  block: base
  source: [930, 959]
  words: ["0101 1011 0011 0000", "0000 0000 0000 0000"]
  special_case_of: "zt{cc}"
  asm: "zidle"
  flow: next
```

この例は「`cc` が `0011` で、続くワードが 0 の `zt{cc}` のワードは、`zidle` という別の命令として読む」という意味です。`zidle` の 2 ワード目は、`zt{cc}` では続くワードの欄（`val`）に当たるワードを、固定のビットとして書いています。

### 波括弧を出す

```yaml
  asm: "zbfx {ea}{{{off}:{wid}}},{reg}"     # 出力は「zbfx (a0){3:5},d1」のような形
```

## 値の表

```yaml
size_frob:
  source: [901]
  values: {"11": h, "00": k, "10": m}
register_kind:
  source: [902]
  values: {"1": d, "0": a}
control_register_zz:
  source: [906]
  values: {"011010011100": zcr1, "110001101001": zcr2}
```

- キーは、欄のビットをそのまま `0` と `1` の文字列で書きます（左が上位のビット）。値は、出力する字です。
- 表に無い値は、未定義です（その行に当たらない）。
- `source` には、その値の表の値を書くのに読んだページを書きます。ほかの命令が同じ値の表を使うだけなら、その命令のページは使う行の `source` に書き、値の表の `source` には足しません。値の表に値を足すときは、足す値を読んだページを足します。

## サイズの表

サイズの字（名前の後ろに付く字）ごとに、続くワードの値の幅と、占めるワードの数を書きます。

```yaml
# sizes.yaml
sizes:
  source: [925]
  values:
    q: {bits: 24, words: 2}
    y: {bits: 40, words: 3}
    n: {bits: 0, words: 0}     # 続くワードが無い
  pending: [u]                 # 字はあるが、幅とワードの数を決めていない
```

- 値は、占めるワードの下位のビットにあります。PRM がそうでない置き方を書いていたら、作業を止めて相談してください。
- `words` が 0 の字は、その欄が無いことを表します。出力では、その差し込み口を空にします。
- `pending` には、サイズの字として使うのに、読んだページから値の幅とワードの数を決められない字を並べます（無ければ書きません）。`values` と同じ字は書けません。決められなかった理由は `NOTES.md` に書き留めます。
- `pending` の字は、値の表の字や、行と `modes` の項目の `size` に、`values` の字と同じように使えます。出力では、その字をそのまま書きます。続くワードの長さをその字で決める所（即値など）だけは長さが決まらないので、解釈器はその命令のワードを読みません。長さを使わないモードでは、ふつうに読みます。

## アドレッシングモードの表

```yaml
an_displacement:
  source: [910, 911]
  mode: "011"
  register: reg                 # Register の欄が番号なら reg。決まった値なら "110" のように書く
  forms:
    - block: base
      fields:
        disp: {kind: signed, bits: 24, words: 2}
      syntax: "({disp},a{reg})"
an_index:
  source: [912, 913]
  mode: "100"
  register: reg
  forms:
    - block: base
      words: [{type: zbrief, fix: {fm: "1"}}]
      syntax: "({disp},a{reg},{xr}.{xs})"
    - block: ext_index
      words: [{type: zfull, fix: {fm: "0", iis: "100"}}]
      fields:
        bd: {kind: signed, size_from: bds}
        od: {kind: signed, size_from: ods}
      reads: [od, bd]
      syntax: "([{bd},a{reg}],{xr}.{xs},{od})"
rel_off:
  source: [916]
  mode: "110"
  register: "011"
  forms:
    - block: base
      fields:
        dist: {kind: displacement, base: extension, bits: 24, words: 2, address: true}
      syntax: "<{dist}>"
literal:
  source: [914]
  mode: "010"
  register: "101"
  forms:
    - block: base
      fields:
        val: {kind: immediate, size_from: operand}
      syntax: "!{val}"
far_loc:
  source: [915]
  mode: "001"
  register: "110"
  forms:
    - block: base
      fields:
        loc: {kind: signed, bits: 24, words: 2, address: true}
      syntax: "@{loc}"
```

- 1 つのモードに、読み方の違う**形**（`forms`）を並べます。形の `words` は、モードの欄の後ろに続くワードのうち、形を決めるワードです（命令の行の `words` と同じ書き方で、ワードの型も使えます）。固定のビットで形を見分けます。
- 形の `block` は、その形を読む CPU のブロックです。インデックスの拡張ワードのように CPU によって形が増えるものは、形ごとにブロックを分けます。どの形を使うかは、コアが並べるブロックで決まります。
- 形の `fields`、`reads`、`syntax` は、命令の行の `fields`、`reads`、`asm` と同じ書き方です。`syntax` の `{reg}` は、モードの Register の欄です。
- モードの分類（PRM の表 2-4 の分類）は書きません。命令の行の `modes` は、分類ではなく、命令のページのモードの表から書きます。
- 形の欄の `size_from` に `operand` と書くと、その欄の値の長さは、命令の側で決まるオペランドのサイズの字（命令の行の `ea` の欄の `size_from`、それが無ければ行の `size` キー）で、サイズの表を引いて決めます。命令によって長さが変わる即値などに使います。`operand` は、モードの形の欄にだけ書けます。命令の行の中にある即値の欄（命令のサイズと違う、決まった長さのものがある）は、`bits` と `words` か、欄の名前の `size_from` で書きます。
- 形の欄の `displacement` の `base` に `extension` と書くと、計算の起点は、そのモードの最初の拡張ワード（モードの欄の後ろに続くワードのうち、最初のワード）のアドレスです。起点が命令の中の位置によって変わるモードに使います。`extension` は、モードの形の欄にだけ書けます。`base` は、その変位が実際に起点に足される形にだけ書きます。同じモードでも、起点が計算に入らない形では、`signed` などで書きます。
- 形の欄に `address: true` と書くと、その欄から決まる値が、その形のオペランドのアドレスであることを表します。書けるのは、モードの形の `signed`・`unsigned`・`displacement` の欄です。
  - `signed`・`unsigned` の欄では、欄の値そのものがアドレスです（起点を足しません）。`signed` の負の値は、2 の補数としてアドレスの幅で見ます。PRM が、その形のオペランドのアドレスを、続くワードの値そのもの（またはその値を広げたもの）として定めているときに書きます。
  - `displacement` の欄では、起点に変位を足した値がアドレスです。`base` のある欄にだけ書けます。PRM が、その形のオペランドのアドレスを、起点と変位の和だけとして定めているときに書きます。
  - **モードの形の欄では、`base` は計算の起点を表すだけで、それだけではオペランドのアドレスを表しません。** 起点と変位の和に、ほかの欄（レジスターなど）を足す形や、その和の所のメモリーを読んでアドレスを決める形では、`base` は書きますが、`address` は書きません。
  - どれも、モード全体の計算の式ではなく、形ごとに見ます。値が数として使われるだけの欄（即値など）には書きません。出力の字は変わりません（差し込み口には欄の値をそのまま書きます）。
  - `address` は `true` だけです。1 つの形に、`address` の欄は 1 つまでです。

## 規則の表

CPU によって読み方が変わる所のうち、形やブロックで書けないもの（分岐の変位の特別な値など）を、バージョンごとに書きます。どのバージョンを使うかは、コアが選びます。

```yaml
branch_disp_zz:
  source: [908]
  versions:
    narrow:  {"01010101": {extension: 24, size: q}}
    wide:    {"01010101": {extension: 24, size: q}, "10101010": {extension: 40, size: y}}
```

- バージョンの値は、欄の値（`0` と `1` の文字列）ごとの読み方です。バージョンに無い欄の値は、ふだんどおり欄そのものの値として読みます。
- `{extension: N}` は、その欄の値のとき、欄の値を使わず、続くワードから N ビットの値を読むことを表します。占めるワードの数は N を 16 で割って切り上げた数で、値は占めるワードの下位のビットにあります（続くワードの欄と同じ）。
- `size` は、続くワードから読んだ値の大きさを表すサイズの字（サイズの表の字）です。PRM が、その読み方のときの命令のサイズを定めているときに、そのサイズの字を書きます。サイズは、構文の行に字として印刷されていることも、構文の行には字が無く、命令の属性のサイズと文とで読み方ごとに決まっていることもあります。どちらも定めていなければ書きません。字の幅とワードの数は、サイズの表で `extension` と合っていなければなりません（上の例の `q` は 24 ビットで 2 ワード）。
  - 出力では、その字を名前の後ろに付けます。行の `asm` の名前にサイズの字が無い行でだけ使います。欄の値を使う（続くワードを読まない）ときは、字を付けません。

## 例外ベクターの表

例外ベクターの表（ベクターの番号ごとの、表の中の位置と、そのベクターが何に使われるか）を書きます。

```yaml
# vectors.yaml
vectors:
  source: [930]
  size: q
  rows:
    - {numbers: [0, 0], offsets: [0x000, 0x000], holds: code, assignment: "Frob Fault"}
    - {numbers: [1, 3], offsets: [0x003, 0x009], holds: reserved, assignment: "Unassigned"}
    - {numbers: [4, 4], offsets: [0x00C, 0x00C], holds: stack, assignment: "Frob Pointer"}
```

- `size` は、1 つのベクターの中身の大きさを表すサイズの字（サイズの表の字）です。字のバイトの数（幅を 8 で割った数）が、ベクターどうしのオフセットの差です。上の例の `q` は 24 ビットなので、3 バイトずつ並びます。
- `rows` の 1 つが、PRM の表の 1 行です。同じ割り当ての、続いた番号は、範囲で 1 行に書けます。
  - `numbers` は、ベクターの番号の範囲（最初と最後。1 つなら同じ数を 2 回）です。
  - `offsets` は、その最初と最後のベクターの、表の先頭からのオフセット（バイト数）です。PRM の表のとおりに書きます。
  - `holds` は、ベクターの中身が何かです。`code`（その例外のとき実行を始めるアドレス）、`stack`（スタックポインターに入れる値）、`reserved`（割り当てが無い、予約されている）のどれかです。PRM の表の割り当てと、表の前後の文から決めます。
  - `assignment` は、PRM の表の割り当ての欄の字です（出力のコメントに使います）。
- 番号は重ならないように書きます。どの行も、オフセットが「番号 × ベクターのバイトの数」に、表の中で同じ差を足した値になっていなければなりません（検査が確かめます）。
- CPU によって使わないベクターがあっても、表は 1 つにします。PRM の表に CPU ごとの注があれば、`assignment` の字に含めず、`NOTES.md` に書き留めます。

## 書かないもの

- 文字の整形の細部（大文字か小文字か、`$` の書き方、`.s` と `.b` のどちらを使うか）。フロントエンドが決めます。
- `eval` で読む Python の式。数の読み方は、欄の種類の設定で書きます。設定で書けない読み方が要るときは、作業を止めて相談してください。
- 欄、値の表、ワードの型、モードの名前に、`yes`、`no`、`on`、`off`、`true`、`false`（大文字を含む書き方も）を使うこと。YAML がキーを真偽値として読むためです。値の表の値（出力する字）に使うときは、`"on"` のように引用符で囲みます。
