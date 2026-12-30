> このファイルは、命令の表を書いたときの書き留めです。後で決着したものを含みます。今の表の値が正しいものです。

# 書き手の書き留め

## S00（共通の表: モード、ワードの型、値の表、サイズの表）

読んだページ: p.42〜71、p.90、p.102（PDF のページ番号）

### 書かずに残したもの

- **absolute_l のモード**: Register の欄の値が食い違う。2.2.17（p.59）は `001`、表 2-4（p.61）は Long の行も `000`（Short と同じ）。どちらにも決めずに残した。
- **pc_index のモード**（モード 111、Register 011）: 書式で書けない。表 2-4（p.61）では、同じモードの中で「8-Bit Displacement」「Base Displacement」の行は Alterable が「—」、「Program Counter Memory Indirect」の Postindexed・Preindexed の行は Alterable が「X」で、モードに 1 つの `categories` に書けない。また、表 2-4 の Memory Indirect の行の Alterable の「X」は、2.2.14（p.57）・2.2.15（p.58）の本文「This is a program reference allowed only for reads.」と食い違う。
- **immediate のモード**（モード 111、Register 100）: 書式で書けない。即値の長さは命令の `ea` の欄の `size_from`（または行の `size`）が決める（table-format.md「欄の種類」）が、モードの表の形の `fields` に、その長さを受け取る即値の欄をどう書くかが書式に無い（続くワードの欄には `bits`・`words` か `size_from` が要る）。
- **sizes.yaml の浮動小数点の 4 つ**: 表 2-3（p.60）に Single-Precision（2 ワード）、Double-Precision（4 ワード）、Extended-Precision（6 ワード）、Packed-Decimal Real（6 ワード）があるが、サイズの字が読んだページに無いので書いていない。
  - なお、p.60 の Immediate Data の「NUMBER OF EXTENSION WORDS: 1,2,4, OR 6, EXCEPT FOR PACKED DECIMAL REAL OPERANDS」と、表 2-3 の「Packed-Decimal Real: In six extension words.」が食い違って見える。
  - Extended と Packed の 6 ワードに、値が何ビット入るか（96 ビットすべてか）は、読んだページに無い。

### 決められなかった所・食い違い

- **表 3-19（p.90）**: Mnemonic の欄が「CC(HI)」「CS(LO)」と印刷されている。括弧の中が HI で、0010 の HI と重なる。値の表 `condition` には CC・CS だけを書き、括弧の中の別名は書いていない。
- **表 3-19（p.90）・表 3-23（p.102）の Test・Equation の欄**: 画像で上線が見えない所がある（表 3-19 の CC・NE・VC・PL の Test が C・Z・V・N、表 3-23 の NE の Equation が Z と、EQ・CS などと同じに見える）。値の表には関係しない。
- **`condition_bcc`**: 表 3-19 の脚注「*Not available for the Bcc instruction.」から、T（0000）と F（0001）を除いた値の表として書いた。Bcc の命令のページは読んでいないので、Bcc の行を書くときに、そのページと突き合わせて使うかを決めてほしい。
- **図 2-7（p.68）**: 右の箱の 2 段目が「od.OD SIZE」と印刷されている。2.5.2.2 の本文（p.67）では、ここは Xn で足す所のはず（図 2-6 では「Xn.SIZE*SCALE」）。モードの表の値には関係しない。
- **長い拡張ワードの、要素がすべて（または括弧の中がすべて）抑止される組**: 2.5（p.63）は「at least one element must be active and not suppressed」と書き、2.5.1 の表（p.65）は BR・Xn・bd がすべて S の組を「Not Applicable」、2.5.2.2・2.5.2.3 の表（p.67〜68）は一部の組を「—」としている。PRM はこれを「Reserved」とは書いていない（D3 に当たらない）ので、未定義にはせず、形として載せた（構文は `()`、`([])`、`([],{od})`、`([],{xr}.{xs}*{scale})` などになる）。未定義にするかどうかは決めていない。
- **抑止された索引レジスターの欄**: IS = 1（p.44）の形でも、長い拡張ワードの D/A・REGISTER・W/L・SCALE の欄は残る。PRM はそのときの値を定めていない（読んだページには無い）ので、`reserved` にせず、型の欄のまま置き、構文では使っていない。
- **抑止されたベースレジスターの構文**: BS = 1 のとき、An を構文から外しただけにした。PC の場合の「ZPC」（p.56〜58）に当たる書き方は、An の場合には読んだページに無い。
- **2.4（p.62）**: 68000 で SCALE が 0 でない短い拡張ワードは「the scaling factor would be ignored」とあるが、modeled-scope.md D2 に従い、`brief_ext` はビット 10〜8 を `000` に固定した（それ以外は base のブロックでは未定義）。

### 書式について確かめたいこと

- **ワードの型の `fix` で固定した欄の設定**: `full_ext` の `bds`・`ods` は、Null（01）の形では `fix` で固定している。型の `fields` にある `bds`・`ods` の設定（`kind: encoding`）が、固定したあとも行（形）の `fields` に足されると、`words` に無い欄として「続くワードの欄」に見えてしまう。`fix` した欄の設定は足されない、という読み方で書いた。
- **`scale_nonzero`**: 68020 以降の短い拡張ワード（図 2-3 (b)）で SCALE = 00 のワードは、68000 の形（図 2-3 (a)）と同じビット列になる。core_68030 で base と ext_index の形が重ならないように、ext_index の形では SCALE を 00 を除いた値の表で引くことにした。そのため 68030 で SCALE = 00 のワードは base の形（構文に `*1` が付かない）で読まれる。値の表 `scale_nonzero` は、表 2-1 の Scale から 00 を除いただけのもので、PRM に同じ名前の表があるわけではない。
- **ブロックの名前 `ext_index`**: 68020 以降の索引のモードの形（短い拡張ワードの SCALE と、長い拡張ワード）のブロックの名前として選んだ。table-format.md の例にある名前だが、例は架空とされているので、名前を決め直す場合は置き換えてほしい。
- **値の表の名前と字**: `index_register_kind` は `d`・`a`、`index_size` と `displacement_size` は `w`・`l`、`scale` は `1`・`2`・`4`・`8` を出す。`displacement_size` は BD SIZE（表 2-1）と、I/IS の下 2 ビットの外側の変位の大きさ（表 2-2）の両方に使った。表 2-2 では、外側の変位の大きさは I/IS の 3 ビット全体で決まるが、ビット 2（前か後か）を形の固定のビット `ip` に分け、下 2 ビットを `ods` の欄にした（I/IS の 000 は「間接なし」、IS = 0 の 100 と IS = 1 の 1xx は Reserved で、どの形にも当たらない）。
- **モードの名前**: `dn`、`an`、`an_indirect`、`postincrement`、`predecrement`、`an_displacement`、`an_index`、`pc_displacement`、`absolute_w` とした（`an_indirect` 以外は table-format.md の例で使われている名前）。

## S00b（モード: absolute_l、pc_index、immediate）

読んだページ: p.42〜71、p.109（PDF のページ番号）

書いたもの: `modes.yaml` の `pc_index`、`absolute_l`、`immediate`。書かずに残したものは無い。

### 食い違いと、決めたこと

- **absolute_l の Register の欄**（S00 で残したもの）: 2.2.17（p.59）は `001`、表 2-4（p.61）は Long の行も `000`。BRIEF.md の決まりに従い、命令のページのモードの表として ADD（p.109）を読み足した。そこでは `(xxx).L` が `111`・`001`。
  - 出典の数: `001` は 2.2.17 と命令のページのモードの表（命令のページの表は、どの命令でも同じ形の写しなので 1 つと数える）の 2 つ、`000` は表 2-4 の 1 つ。多いほうの `001` で書いた。
  - 読み足したのは p.109 だけ。ほかの命令のページの表は、数え方の決まりで同じ 1 つの出典になるので読んでいない。
- **pc_index の Alterable**（S00 の残した理由の 1 つ）: 表 2-4（p.61）は Program Counter Memory Indirect の 2 行の Alterable が「X」、8-Bit Displacement・Base Displacement の行は「—」。本文の 2.2.12〜2.2.15（p.55〜58）はどれも「This is a program reference allowed only for reads.」。バージョン 2 でモードの表から `categories` が外れたので、この値は表に書かない。食い違いはそのまま残っている（命令の行の `modes` を書くときは、命令のページのモードの表から書くので、影響しない）。
- **immediate の拡張ワードの数**: 2.2.18（p.60）の本文は「the operand is in one or two extension words」、同じページの NUMBER OF EXTENSION WORDS は「1,2,4, OR 6, EXCEPT FOR PACKED DECIMAL REAL OPERANDS」、表 2-3 は Packed-Decimal Real も「In six extension words」。表の値は `size_from: operand` でサイズの表から決まるので、この食い違いは書いた値には関係しない。S00 の sizes.yaml の浮動小数点の 4 つの件は、そのまま残っている。

### 書き方で選んだこと

- **pc_index の形**: `an_index` と同じ分け方（短い拡張ワード 2 つ、長い拡張ワードを BS・BD SIZE の Null・IS・I/IS で分ける）で、`a{reg}` を `pc` に替えた。BS = 1 の形は、p.56〜58 の「The user must supply the assembler notation ZPC」に従い、`pc` の位置に `zpc` を書いた（`an_index` の BS = 1 は、An を構文から外しているので、ここだけ書き方が違う）。`(zpc)`、`([zpc])`、`([zpc],{od})` のように、ZPC だけが残る形も、S00 の「要素がすべて抑止される組」と同じく、形として載せた。
- **PC の値**: p.55〜58 と 2.5（p.63）は、PC の値を（最初の）拡張ワードのアドレスとしている。モードの形の欄には、飛び先の計算の起点を書く設定が無いので、`bd` と `disp` は `pc_displacement` と同じく `signed` の数として書き、起点はコメントに書いただけにした。
- **absolute_l のアドレスの欄**: `{kind: unsigned, bits: 32, words: 2}` とした。p.59 は符号拡張を書いていない（absolute_w は「sign-extended to 32 bits」なので `signed`）。table-format.md の「欄の種類」の表では、`unsigned` の設定に `bits`・`words` が挙がっていないが、「続くワードの欄と読む順」は続くワードの欄すべてに `bits`・`words` を求めているので、そう読んだ。`unsigned` で続くワードを読めない読み方なら、直してほしい。
- **immediate の欄**: `{kind: immediate, size_from: operand}`（バージョン 2 の書き方）。Byte は「Low-order byte of the extension word」（表 2-3）で、sizes.yaml の `b: {bits: 8, words: 1}`（値は下位のビット）と合う。構文は `#<xxx>`（p.60）から `#{data}`。
- **構文の字**: `(xxx).L` は、absolute_w に合わせて `({addr}).l` と小文字にした。

## S00c（モード: pc_displacement、pc_index の変位の起点）

読んだページ: p.42〜71（PDF のページ番号）

書いたもの: `modes.yaml` の `pc_displacement` と `pc_index` の変位の欄を、バージョン 2 で足された `displacement` の `base: extension` で書き直した。`source` は変えていない（どちらも、このセッションで読んだ p.42〜71 の中）。書かずに残したものは無い。S00b の「書き方で選んだこと」の「PC の値」の件は、これで片付いた。

### 書き直したもの

- **pc_displacement の `disp`**: `{kind: displacement, base: extension, bits: 16, words: 1}`。2.2.11（p.54）「The value in the PC is the address of the extension word.」
- **pc_index の短い拡張ワードの 2 つの形の `disp`**: 形の `fields` に `{kind: displacement, base: extension}` を書き、型（`brief_ext`、`brief_ext_scaled`）の `disp: {kind: signed}` を上書きした（型の欄の設定は、行に同じ名前があれば行のほうを使う）。2.2.12（p.55）「The value in the PC is the address of the extension word.」。拡張ワードは 1 ワードだけなので、最初の拡張ワードと同じ。
- **pc_index の長い拡張ワード、BS = 0 で bd がある 8 つの形の `bd`**: `{kind: displacement, base: extension, size_from: bds}`。2.2.13〜2.2.15（p.56〜58）「the address of the first extension word」、2.5（p.63）「The value of the PC is the address of the extension word」。

### signed のまま残したもの（起点が計算に入らない）

- **BS = 1（ZPC）の形の `bd`**: p.56〜58 は ZPC を「a zero value PC」「to show that the PC is not used」としている。PC が計算に入らないので、table-format.md の「base は、その変位が実際に起点に足される形にだけ書きます」に従い `signed` のまま。
- **`od`（どの形でも）**: p.57・p.58 の図と 2.5.2（p.66）で、od は間接で読んだ値（IMP の中身）に足され、PC には足されない。`signed` のまま。
- `pc_displacement` と `pc_index` 以外のモードは変えていない（`an_index` などは起点が PC でないので、`base` を書かない）。

### 書式について確かめたいこと

- **BS = 0 で BD SIZE = Null（01）の形**: PC は計算に入る（p.63「When an element is suppressed, it has an effective value of zero」の Null は bd だけ）が、変位の欄が無いので、`base: extension` を書ける欄が無い。とくに `([pc])`、`([pc],{od})`、`(pc)` の形（IS = 1）では、中間のアドレスや実効アドレスが最初の拡張ワードのアドレスそのもの（または、それと od だけ）で決まるが、表からはそれを読めない。書式に無い書き方は工夫せず、これらの形は S00b のまま（変位の欄なし）にした。起点を持たせる書き方が要るかどうかは、決めてほしい。
- **`pc_index` で `disp` と `bd` が同じ `pc` を起点にすること**: `extension` は「そのモードの最初の拡張ワード」なので、長い拡張ワードの形で bd が 2 ワード目以降にあっても、起点は長い拡張ワード（1 ワード目）のアドレスと読んだ。p.56〜58 の「the first extension word」と合う。

## S01（EXG、BFEXTU、BFINS、PFLUSH、PLOAD、PTEST）

読んだページ: p.144〜146、p.150〜152、p.209、p.486〜488、p.497〜500、p.517〜521、p.575、p.577、p.578、p.579、p.581、p.583（PDF のページ番号）

書いたもの:

- `instructions/base.yaml`: `exg`（3 行）
- `instructions/bitfield.yaml`: `bfextu`（4 行）、`bfins`（4 行）
- `instructions/mmu030.yaml`: `pflush`（4 行。MODE = 110 だけ）、`ploadr`（4 行）、`ploadw`（4 行）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い（このセッションの行は、値の表を引く欄を使っていない）。

### 書かずに残したもの

- **PTEST（MC68030 only、p.517〜521）をすべて**: 2 ワード目の欄の境が、ページによって違う。
  - p.520（命令のページの図）: `1 0 0 LEVEL(12〜10) R/W(9) A(8) REGISTER FC` で、REGISTER の字はビット 7〜4 の中央、FC の字はビット 3〜0 の中央にある（REGISTER 4 ビット、FC 4 ビットに見える）。
  - p.521（FC field の文）: 値は `10XXX`、`01DDD`、`00000`、`00001` の 5 ビット。REGISTER の幅は書いていない（「Specifies an address register」）。
  - p.581（命令の形の一覧の「MC68030 ONLY」の図）: REGISTER の字はビット 7〜6 の中央、FC の字はビット 5〜0 の中央（REGISTER 2 ビット、FC 6 ビットに見える）。
  - 命令のページの図（p.520）の幅では、同じ命令のページの文（p.521）の FC の 5 ビットの値が入らない（図と文の食い違い）。8 章の図（p.581）も、どちらとも合わない。3 つの出典が 3 つとも違う並びで、出典の数で決められないので、書いていない。
  - 字の位置から欄の幅を読んだ。画像を拡大して確かめたわけではないので、図の罫線を見て確かめてほしい。
  - p.581 の「MC68EC030」と「MC68851」の PTEST の図も、それぞれ欄の境が違って見えるが、範囲外（X5、X2）なので出典に数えていない。
- **PFLUSH の MODE = 001（PFLUSHA）と MODE = 100（PFLUSH FC,MASK）**（p.486〜488）: どちらも Assembler Syntax に `<ea>` が無いが、1 ワード目の EFFECTIVE ADDRESS の欄（ビット 5〜0）は図に残っている。この 2 つの形での、その欄の値（0 でなければならないのか、無視されるのか）が、読んだページに無い。値を決めずに書く書き方（読まずに捨てる欄）も書式に無いので、書いていない。
  - p.488 には「When mode is 001, mask must be 000」「If the mode field is 001, FC field must be 00000」がある。PFLUSHA を書くときは、MASK と FC を固定のビット `000`、`00000` にすることになる。

### 食い違いと、決めたこと

- **PFLUSH の MASK の幅**: p.487（命令のページの図）では MASK がビット 7〜5、FC が 4〜0。p.579（命令の形の一覧）では MASK がビット 7〜6 で、ビット 5 は名前の無い空欄、FC が 4〜0。BRIEF.md の決まりで、命令のページの図のとおり MASK をビット 7〜5 の 3 ビットで書いた。p.486 の本文も「The mask operand contains three bits」。
- **PLOAD の FC**: p.497 の本文の「Immediate—The function code is specified as four bits」と p.500 の「FC field (MC68851)」の `1DDDD` は MC68851 の話。MC68030 は p.498 の「Three bits in the command word」と p.500 の「FC field (MC68030)」で、こちらで書いた。MC68851 の形は X2 で範囲外。
- **EXG の Assembler Syntax（p.209）**: 2 行目が「EXG Ax,Ay EXG Dx,Ay」と 1 行に続けて印刷されている。Opmode の 3 つの値（01000、01001、10001）と、Rx・Ry の文（10001 では Rx がデータ、Ry がアドレス）から、`exg {rx},{ry}` の 3 行にした。
- p.583（命令の形の一覧）の PFLUSH・PTEST は「MC68EC040」「MC68040/MC68LC040」の形だけで、範囲外（X3）。書いていない。

### 書き方で選んだこと（確かめてほしいこと）

- **ブロックの名前**: EXG は `base`。ビットフィールドの命令（MC68020, MC68030, MC68040）は `bitfield`、68030 の MMU の命令は `mmu030` とした。どちらも、このセッションで決めた名前で、PRM の名前ではない。決め直す場合は置き換えてほしい。
- **EXG の `size: l`**: Attributes は「Size = (Long)」だが、Assembler Syntax（p.209）の名前には `.L` が付いていない。`size` キーに `l` を書き、`asm` には `.l` を付けなかった。`size` キーが「名前の後ろに付く字」だけの意味なら、外してほしい。
- **Do・Dw、FC の行の分け方**: table-format.md「行の分け方」に従い、読み方を決めるビット（BF の Do と Dw、PFLUSH・PLOAD の FC の上位 2 ビット）を固定のビットにして行を分けた。BF の Do = 1 のビット 10〜9、Dw = 1 のビット 4〜3 は「are zero」（p.145、p.151）なので `reserved`（`"00"`）。FC の `00000`・`00001` は、決まった名前なので欄にせず、`asm` に `sfc`・`dfc` と書いた（p.488、p.500）。
- **即値の書き方**: BF の offset・width の即値、PFLUSH・PLOAD の FC の即値と PFLUSH の MASK は、Assembler Syntax（`{offset:width}`、`FC,MASK`、`FC,<ea>`）に `#` が無いので、`asm` に `#` を付けなかった。
- **width の 0**: p.146・p.152「a value of zero specifies a width of 32」から、即値の width は `zero_means: 32`。Dw = 1 のレジスターの値の読み方（modulo 32）は、表には書けないし、書く必要も無いと読んだ。
- **ea の `access`**: BFEXTU は `r`、BFINS は `rw`（ビットフィールドの外のビットは残るので、読んで書くと読んだ。p.150 の Operation は「Dn → <bit field> of Destination」だけ）。PFLUSH・PLOAD の ea は、オペランドを読み書きせず、アドレスを MMU に渡すだけ（p.487、p.499 の NOTE）。`access` に「アドレスだけ」を表す値が書式に無いので、`r` とした。決め直す場合は直してほしい。
- **使えるモード**: 命令のページのモードの表で値が書かれている行を、モードの名前で並べた。`(d8,An,Xn)`・`(bd,An,Xn)`・メモリー間接はどれもモード 110 なので `an_index`、PC の 4 行は `pc_index` 1 つにまとめた（BFEXTU だけ）。

## S01b（PFLUSH の MODE = 001・100、PFLUSH と PLOAD の ea の access）

読んだページ: p.486〜488、p.497〜500、p.579（PDF のページ番号）。ほかに docs/modeled-scope.md の D4、docs/table-format.md の「欄の種類」の access の値の一覧。

書いたもの（どれも `instructions/mmu030.yaml`）:

- `pflusha`（1 行。MODE = 001）を足した
- `pflush` の MODE = 100（4 行。FC の 4 つの読み方で分けた）を足した
- `pflush` の MODE = 110（4 行）と `ploadr`（4 行）、`ploadw`（4 行）の ea の `access` を `r` から `addr` に直した

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。PTEST は、依頼のとおり書いていない（S01 の「書かずに残したもの」のまま）。書かずに残したものは、このセッションでは無い。

### PFLUSH の MODE = 001 と 100

- **1 ワード目の EFFECTIVE ADDRESS の欄（ビット 5〜0）**: p.487 の図には欄があるが、p.486 の Assembler Syntax の「PFLUSHA」「PFLUSH FC,MASK」には `<ea>` が無く、p.487〜488 にこの 2 つの形での値の定めは無い。modeled-scope.md D4 に従い、`{kind: reserved, value: "000000"}` で書いた。欄の名前は、図の名前に合わせて `ea` のまま（種類は `reserved`）。
- **MODE = 001 の MASK と FC**: p.488「When mode is 001, mask must be 000」「If the mode field is 001, FC field must be 00000」は PRM が値を定めているので、D4 ではなく、固定のビット `000`・`00000` で書いた（table-format.md「その行で値が決まっているなら、固定のビットで書きます」）。名前は Assembler Syntax（p.486）の `PFLUSHA` から `pflusha`、オペランドは無い。
- **MODE = 100 の FC**: p.488 の FC field の文で「otherwise」に当たるので、MODE = 110 と同じく 10XXX・01DDD・00000・00001 の 4 行に分けた。`asm` は p.486 の「PFLUSH FC,MASK」から `pflush {fc},{mask}`（MODE = 110 と同じく `#` は付けていない）。
- **MASK の幅**: p.579 の図で MASK がビット 7〜6、ビット 5 が名前の無い空欄に見える件（S01）は、そのまま残っている。MODE = 001・100 の行も、命令のページ（p.487）のとおり MASK を 7〜5 で書いた。

### ea の access

- **PFLUSH（MODE = 110）**: p.487 の Effective Address field「The address translation cache entry for this address is invalidated.」と NOTE「The address field must provide the memory management unit with the effective address to be flushed ..., not the effective address describing where the PFLUSH operand is located.」から、`addr`。
- **PLOAD**: `addr`。p.498 の MC68030 の文「The effective address field specifies the logical address whose translation is to be loaded.」と、p.499 の Effective Address field「Specifies the logical address whose translation is to be loaded into the address translation cache.」による。
  - p.499 の NOTE は「must provide the MC68851 with the effective address ...」と MC68851 の話として書かれていて、MC68030 の話として書かれてはいない。上の 2 つの文は MC68030 にも当たる（p.498 の文は「For the MC68030」の段落にある）ので、NOTE が 68851 だけの話でも、`addr` は変わらないと読んだ。

## S02（ABCD、ADD、ADDA、ADDI、ADDQ、ADDX、AND、ANDI、ANDI to CCR）

読んだページ: p.106〜124、p.561、p.562、p.571、p.575、p.576（PDF のページ番号）

書いたもの（どれも `instructions/base.yaml`）:

- `abcd`（2 行。R/M = 0・1）
- `add`（2 行。Opmode のビット 8 = 0・1）
- `adda`（1 行）
- `addq`（1 行。An のモードを除く。下を参照）
- `addx`（2 行。R/M = 0・1）
- `and`（2 行。Opmode のビット 8 = 0・1）
- `andi`（ANDI to CCR の 1 行）

値の表（`encodings.yaml`）に `size_bwl`（00 b、01 w、10 l）と `size_wl_opmode`（ADDA の Opmode のビット 8: 0 w、1 l）を足した。サイズの表・ワードの型・モードの表には、足したものは無い。

### 書かずに残したもの

- **ADDI（p.113〜114）と ANDI（p.122〜123）をすべて**: 命令のページの図で、2 ワード目の「16-BIT WORD DATA」と「8-BIT BYTE DATA」の境の線が、ビット 6 と 5 の間にある（1 ワード目の SIZE と EFFECTIVE ADDRESS の境と同じ位置）。この図のとおりなら「8-BIT BYTE DATA」はビット 5〜0 の 6 ビットになり、欄の名前（8-BIT）と幅が合わない。
  - 命令の形の一覧（ADDI は p.562、ANDI は p.561）では、境がビット 8 と 7 の間で、8-BIT BYTE DATA はビット 7〜0。命令のページの文（p.114、p.123）も「If size = 00, the data is the low-order byte of the immediate word.」。
  - BRIEF.md の決まりでは命令のページの図に従うが、図のとおりの置き方（8 ビットの値を 6 ビットの所に置く）は、サイズの表（値は占めるワードの下位のビット、`b` は 8 ビット）では書けない。table-format.md の「PRM がそうでない置き方を書いていたら、書き手のセッションを止めて相談してください」にも当たると読んだので、書いていない。
  - 図の線の位置は、字の位置と罫線から読んだ。画像を拡大して確かめたわけではないので、罫線を見て確かめてほしい。p.561 の ORI（ここでは書いていない）の図は、境がビット 8 と 7 の間にある。
- **ADDQ の An のモード**: p.116 のモードの表の下に脚注「*Word and long only.」があるが、表のどの行にも「*」が無い（An の行も印なし。(bd,An,Xn) には「**」、(bd,PC,Xn) には「†」がある）。p.115 の Description は「Word and long operations are also allowed on the address registers.」。
  - 表のとおりなら An はすべてのサイズで使え、文のとおりなら Word と Long だけ。出典の数が 1 対 1 で決められないので、An は `modes` に書いていない（ADDQ のほかのモードは書いた）。結果として、今の表では ADDQ の An はどのサイズでも未定義になる。
  - 「†」の脚注は p.116 に無い（(bd,PC,Xn) は「—」なので、値には関係しない）。

### 食い違いと、決めたこと

- **ADDX の SIZE の幅**: p.118（命令のページの図）は SIZE がビット 7〜6。p.575（命令の形の一覧）は SIZE の字がビット 7 の枠だけにあり、ビット 6 は字の無い空欄に見える。決まりに従い、p.118 のとおりビット 7〜6 で書いた。p.118 の Size field の文（00・01・10 の 2 ビット）とも合う。
- **ADD の (bd,PC,Xn)†（p.109）**: 「†」の脚注が p.109 に無い。使えるモードには関係しないので、`pc_index` を書いた。
- **AND の Operation（p.119）**: 「Source L Destination」と、∧ が L に見える字で印刷されている。表の値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **ADD・AND の Opmode**: p.109・p.119 の Opmode の表（Byte 000/100、Word 001/101、Long 010/110）を、ビット 8（向き。オペランドの並びが変わる）と、ビット 7〜6（サイズ）に分けた。table-format.md「行の分け方」に従い、ビット 8 を固定のビットにして 2 行にした。ビット 7〜6 の 11 は値の表 `size_bwl` に無いので、どちらの行にも当たらない（ADDA の Opmode 011・111 と重ならない）。
- **ADDA の Opmode**: 011・111 のビット 7〜6 の 11 を固定のビットにし、ビット 8 を値の表 `size_wl_opmode` で引く欄にした。値の表の名前は、このセッションで決めた。
- **`size_bwl`**: ADD・AND の Opmode の下 2 ビット、ADDQ・ADDX の Size field（00・01・10）に共通して使った。字の `b`・`w`・`l` は Attributes の「Byte, Word, Long」の頭文字で、sizes.yaml の字と同じ。
- **ADD の An（ソース）**: p.109 の脚注「*Word and long only」から、`{mode: an, when: {size: [w, l]}}`。
- **ABCD・ADDX の R/M = 1 の形**: オペランドは「-(Ay),-(Ax)」（p.106、p.117）。Rx・Ry は「an address register for the predecrement addressing mode」（p.107、p.118）。命令のモードの欄ではないので `ea` にはできず、`register`（`file: a`）の欄にして、`asm` に `-(` と `)` を字で書いた。そのため、オペランドの構造はモードの `predecrement` ではなく、アドレスレジスターとして返る。access は、どちらのレジスターも減らすので `rw` とした。書き方を決め直す場合は直してほしい。
- **ABCD の `size: b`**: Size = (Byte)（p.106）で、Assembler Syntax の名前に `.B` が無いので、EXG と同じく `size` キーに `b` を書き、`asm` に字を付けなかった。ANDI to CCR も同じ。
- **ANDI to CCR の 2 ワード目**: 図（p.124、p.561）で上位 8 ビットが 0 と決まっているので、拡張ワードだが `words` の 2 ワード目に固定のビットとして書き、下位 8 ビットを `unsigned` の欄 `data` にした（`immediate` は続くワードの欄の種類なので、`words` の中の欄には使わなかった）。名前は Assembler Syntax の「ANDI #<data>,CCR」から `andi`、`asm` は `andi #{data},ccr`。
- **ADDQ の Data**: p.116「the immediate value zero representing a value of eight」から `zero_means: 8`。
- **ea の access**: ADD・AND の向き 0 はソースなので `r`、向き 1・ADDQ は読んで書くので `rw`。ADDA のソースは `r`、行き先の An は `rw`。

## S02b（ABCD・ADDX の R/M = 1、ADDI、ANDI）

読んだページ: p.106、p.107、p.113、p.114、p.117、p.118、p.122、p.123、p.561、p.562、p.575（PDF のページ番号）

書いたもの（どれも `instructions/base.yaml`）:

- `abcd` の R/M = 1 の行を書き直した
- `addx` の R/M = 1 の行を書き直した
- `addi`（1 行）を足した
- `andi`（1 行。ANDI to CCR ではないほう）を足した

値の表・サイズの表・ワードの型・モードの表は変えていない。ADDQ の An は、依頼のとおり書いていない（S02 のまま）。書かずに残した命令は、このセッションでは無い。

### ABCD・ADDX の R/M = 1（S02 の「書き方で選んだこと」の件）

- p.107・p.118 の Register Rx field・Register Ry field は、R/M = 1 のとき「specifies an address register for the predecrement addressing mode」としている。p.106・p.117 の Description も「addressed with the predecrement addressing mode」。オペランドはモードの表の `predecrement` に当たるので、`indirect` ではなく `as_mode: predecrement` で書いた（table-format.md「レジスターが指すメモリー」の「モードに当たるときは、`as_mode` を使います」）。
- `file: a` を外し、`asm` から `-(` と `)` を外した（`abcd {ry},{rx}`、`addx.{size} {ry},{rx}`）。出力は `predecrement` の `syntax` の `-(a{reg})` になる。
- `access` はメモリーのオペランドの使い方にした。ソース（Ry）は `r`、行き先（Rx）は `rw`。p.106・p.117 の Operation「Source ... + Destination ... + X → Destination」による。S02 では、どちらのレジスターも減るので `rw` としていたが、`as_mode` の `access` は `ea` の欄と同じくオペランドの使い方なので直した。
- `predecrement` は続くワードを読まないので、`reads` は書いていない。
- `source` は変えていない（[106, 107, 575]、[117, 118, 575]。どれも、このセッションで読んだ）。
- ADDX の SIZE の幅（p.118 と p.575 の食い違い、S02）は、命令のページと命令の形の一覧の食い違いなので、決まりのとおり p.118 のままにした。

### ADDI・ANDI の Byte の即値の位置（S02 で残した件）

- 命令のページの中の食い違い:
  - 図（ADDI は p.113、ANDI は p.122）: 2 ワード目の「16-BIT WORD DATA」と「8-BIT BYTE DATA」の境の線が、ビット 6 と 5 の間（1 ワード目の SIZE と EFFECTIVE ADDRESS の境と同じ位置）にあり、8-BIT BYTE DATA はビット 5〜0 に見える。
  - 文（ADDI は p.114、ANDI は p.123）: 「If size = 00, the data is the low-order byte of the immediate word.」
- BRIEF.md の決まりで出典を数えた。命令の形の一覧の図（ADDI は p.562、ANDI は p.561）は、どちらも境がビット 8 と 7 の間で、8-BIT BYTE DATA はビット 7〜0。
  - 下位のバイト（ビット 7〜0）: 文と、命令の形の一覧の図の 2 つ
  - ビット 5〜0: 命令のページの図の 1 つ
  - 多いほうの下位のバイトで書いた。sizes.yaml の `b: {bits: 8, words: 1}`（値は占めるワードの下位のビット）でそのまま書けるので、即値の欄は `{kind: immediate, size_from: size}` とした。
- 命令のページの図は、欄の名前（8-BIT）と、線から読める幅（6 ビット）が、図の中でも合っていない。線の位置は字の位置と罫線から読んだもので、画像を拡大して確かめたわけではない。
- Byte のとき、即値のワードの上位のバイトの値は、読んだページに定めが無い（文は「low-order byte」と書くだけで、図には上位のバイトの欄が無い）。表は下位の 8 ビットだけを読み、上位のバイトは見ない書き方になっている。上位のバイトを 0 に限るかどうか（D4 に当たるか）は決めていない。

### ANDI の 1 ワード目（命令のページと命令の形の一覧の食い違い）

- p.122（命令のページの図）: ビット 15〜8 は `0000 0010`。
- p.561（命令の形の一覧の ANDI の図）: ビット 15〜8 は `0000 0000`。同じページの ORI の図とまったく同じ形で、ORI の写しの疑いがある。同じページの ANDI to CCR・ANDI to SR の図はビット 9 が `1`。
- 決まりのとおり、命令のページの図（p.122）の `0000 0010` で書いた。p.561 のとおりなら ORI と重なる。
- この食い違いは 1 ワード目の固定のビットのことで、Byte の即値の位置の出典の数え方（上）とは別の件。p.561 の図は、即値の位置については出典の 1 つとして数えた。

### 書き方で選んだこと（確かめてほしいこと）

- **読む順**: ADDI・ANDI は、即値の欄 `data` と `ea` の両方が続くワードを読むので、`reads: [data, ea]` とした。p.114・p.123 の「Immediate field—Data immediately following the instruction.」と、図（p.113・p.122・p.561・p.562）で即値が 1 ワード目のすぐ下にあることによる。`ea` の拡張ワードの位置は、図にも文にも書かれていない（即値の後ろと読んだ）。
- **使えるモード**: p.114・p.123 の表で値が書かれている行。Dn、(An)、(An)+、-(An)、(d16,An)、(d8,An,Xn)、(xxx).W、(xxx).L。「MC68020, MC68030, and MC68040 only」の 3 行はどれもモード 110 なので、S02 と同じく `an_index` 1 つにまとめた（68020 以降の形は、モードの表の `ext_index` の形が受け持つ）。An、#<data>、PC の行は「—」なので書いていない。脚注「*Can be used with CPU32」は範囲外（X4）の話なので、値には関係しない。
- **ea の access**: Operation「Immediate Data + Destination → Destination」（p.113）、「Immediate Data ∧ Destination → Destination」（p.122）から `rw`。
- **ANDI の名前**: ANDI to CCR と同じ `andi`。`asm` は Assembler Syntax「ANDI # < data > , < ea >」から `andi.{size} #{data},{ea}`（ADDI も同じ形）。ANDI to CCR（`0000 0010 0011 1100`）は ea が 111 100（#<data>）で、ANDI の `modes` に `immediate` が無いので、行は重ならない。
- **`size_bwl` の `source`**: ADDI（p.114）・ANDI（p.123）の Size field も 00 Byte、01 Word、10 Long で、`size_bwl` と同じ値。値の表の `source` には、使うページをすべて書く決まりだが、`size_bwl` の今の `source` には、このセッションで読んでいないページ（p.108、p.109、p.116、p.119）がある。書き直すと、読んでいないページを並べた項目をこのセッションで書くことになるので、`encodings.yaml` は変えず、p.114・p.123 を足していない。足すかどうかは決めてほしい。

## S03（ASL・ASR、Bcc、BCHG、BCLR、BFCHG、BFCLR、BFEXTS）

読んだページ: p.90、p.125〜143、p.563、p.564、p.565、p.572、p.576、p.577、p.578（PDF のページ番号）

- p.90（表 3-19）は依頼のページに無いが、Bcc のページ（p.129）が「refer to Table 3-19」とし、p.129 の表には Encoding が無いので読み足した。Bcc の行の `source` に入れた。

書いたもの:

- `instructions/base.yaml`: `asl`（3 行。レジスターの即値・レジスター、メモリー）、`asr`（3 行）、`b{cc}`（1 行）、`bchg`（2 行。DYNAMIC・STATIC）、`bclr`（2 行）
- `instructions/bitfield.yaml`: `bfchg`（4 行）、`bfclr`（4 行）、`bfexts`（4 行）。Do・Dw で分けたのは BFEXTU・BFINS（S01）と同じ
- `rules.yaml`（新しいファイル）: `bcc_displacement`（バージョン `mc68020` だけ。下を参照）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い（`size_bwl`、`condition_bcc` をそのまま使った）。書かずに残した命令は無い。

### 書かずに残したもの

- **規則の表 `bcc_displacement` の MC68000 のバージョン**: p.129 の Description は「If the 8-bit displacement field is all ones ($FF), the 32-bit displacement ... is used」と CPU を限らずに書くが、Attributes は「Size = (Byte, Word, Long*)」「*(MC68020, MC68030, and MC68040 only)」。68000 で 8 ビットの変位が $FF のときの読み方（8 ビットの変位 -1 として読むのか、ほかの読み方か）は、読んだページに無い。$00 → 16 ビットは 68000 にも当たると読めるが、バージョンは値すべての読み方を決めるので、68000 のバージョンは書いていない。core_68000 で Bcc を使うには、このバージョンが要る。

### 食い違いと、決めたこと

- **ASL, ASR の図の字**: p.126 の REGISTER SHIFTS の図は「COUNT? REGISTER」、p.578 は「COUNT/ REGISTER」。字の違いだけで、欄の位置と幅は同じ。
- **Bcc の表（p.129）**: 表 3-19（p.90）と同じく「CC(HI)」「CS(LO)」と印刷されている（S00 と同じ件）。Bcc の表の 14 個は、表 3-19 から T・F を除いたものと同じ（脚注「*Not available for the Bcc instruction.」とも合う）ので、`condition_bcc` を使った。
- **BCHG の STATIC のモードの表（p.133）**: 右下の表（MC68020, MC68030, and MC68040 only）の Register の欄に、「—」ではなく「(bd,An,Xn)**」「([bd,An,Xn],od)」「([bd,An],Xn,od)」と、左の表の字が入っている。Mode の欄は「—」なので、PC の 3 行は使えないと読んだ（DYNAMIC の p.132、BCLR の p.135・p.136 でも「—」）。
- **脚注「†」**: p.132・p.133・p.135・p.136 の (bd,PC,Xn)† に当たる脚注が、ページに無い。どれも「—」の行なので、値には関係しない。
- **BFCHG の「bits 3 – 4 are zero」（p.138）と BFCLR（p.140）、BFEXTS の「bits 4 – 3 are zero」（p.142）**: 同じビットを指すと読んだ。

### 書き方で選んだこと（確かめてほしいこと）

- **ASL, ASR の行の分け方**: dr（ビット 8）は名前を変えるので固定のビット、i/r（ビット 5）は COUNT/REGISTER の読み方を変えるので固定のビット。i/r = 0 は `{kind: unsigned, zero_means: 8}`（p.126「a value of zero represents a count of eight」）、i/r = 1 は `register`（`file: d`、`access: r`）。Assembler Syntax「ASd # < data > ,Dy」「ASd Dx,Dy」から、即値には `#` を付けた。
- **ASL, ASR のサイズの欄**: Size field（p.127）は 00 Byte、01 Word、10 Long で、`size_bwl` を使った。11 は表に無いので、ビット 7〜6 が 11 の MEMORY SHIFTS と重ならない。名前の後ろのサイズは、ADD と同じく `asl.{size}` とした（Assembler Syntax にはサイズの字が無い）。
- **ASL, ASR の MEMORY SHIFTS の `size: w` と `asm`**: p.125「the operand size is restricted to a word」から `size: w`。ABCD と同じく、サイズが 1 つに決まる形なので `asm` に字を付けず `asl {ea}` とした。レジスターの形は `asl.{size}`、メモリーの形は字なし、と出力が揃わないので、揃えるかどうかは決めてほしい。
- **Bcc の規則の表**: 書式の例の `{extension: 24}` を、続くワードの変位の幅（ビット数）と読んで、`{extension: 16}`、`{extension: 32}` と書いた。バージョンの名前 `mc68020` は、このセッションで決めた（MC68020, MC68030, MC68040 のバージョン）。`base: 2` は p.129「the address of the instruction word for the Bcc instruction plus two」から。続く変位は「the word immediately following the instruction」「long word immediately following the instruction」（p.129）で、起点（命令 + 2）と同じ位置にある。
- **BCHG・BCLR のサイズ**: Size = (Byte, Long)（p.131、p.134）で、モードの表の脚注「*Long only; all others are byte only.」により、Dn は Long、ほかのモードは Byte。モードでサイズが変わる書き方が書式に無いので、`size` キーは書いていない。即値のモードは使えず、`asm` にもサイズの字は無いので、今の行の読み方には影響しない。オペランドのサイズを持たせる必要があれば、書式を決めてほしい。
- **BCHG・BCLR の STATIC のビット番号のワード**: 「a second word of the instruction」（p.131、p.134）で、図（p.133・p.563、p.136・p.564）で上位 8 ビットが 0 なので、ANDI to CCR と同じく `words` の 2 ワード目に固定のビットとして書き、下位 8 ビットを `unsigned` の欄 `bitnum` にした。ea の拡張ワードは、このワードの後ろに続く（図で 2 ワード目がビット番号のワードなので、そう読んだ）。`asm` は Assembler Syntax「BCHG # < data > , < ea >」から `#` を付けた。ビット番号の modulo（Dn は 32、メモリーは 8、p.131）は、表には書いていない。
- **BCHG・BCLR の DYNAMIC の Register**: ビット番号を持つデータレジスター（p.132、p.135）なので `access: r`。ea は読んで書くので `rw`。
- **重なり**: BCHG・BCLR の DYNAMIC（`0000 rrr 1xx ea`）は、ea のモードが 001（An）だと p.565 の MOVEP と同じ形になるが、どちらの `modes` にも `an` が無いので重ならない。
- **BFCHG・BFCLR の 2 ワード目のビット 15〜12**: 図（p.137・p.139、p.577）で `0000` と決まっているので、固定のビットにした（BFEXTU・BFEXTS の REGISTER の位置）。
- **ea の access**: BFCHG・BFCLR は、フィールドを反転・消去し、外のビットは残るので `rw`（BFINS と同じ読み方）。BFEXTS は `r`、REGISTER は `w`。

## S04（BFFFO、BFSET、BFTST、BKPT、BRA、BSET、BSR、BTST）

読んだページ: p.147〜149、p.153〜167、p.563、p.564、p.565、p.567、p.572、p.576、p.577、p.578（PDF のページ番号）

- p.578 は、BFTST の命令の形の一覧を探して開いたが、BFTST は無かった（p.576 にあった）。どの行の `source` にも入れていない。

書いたもの:

- `instructions/bitfield.yaml`: `bfset`（4 行）、`bftst`（4 行）。Do・Dw で分けたのは BFCHG・BFCLR（S03）と同じ
- `instructions/base.yaml`: `bra`（1 行）、`bset`（2 行。DYNAMIC・STATIC）、`bsr`（1 行）、`btst`（1 行。STATIC だけ）
- `instructions/mc68010.yaml`（新しいファイル）: `bkpt`（1 行）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（`bcc_displacement` をそのまま使った）。

### 書かずに残したもの

- **BFFFO（p.147〜149）をすべて**: 1 ワード目の固定のビットが、命令のページと命令の形の一覧で違う。
  - p.147（命令のページの図）: ビット 15〜6 が `1110 1001 11`。これは BFEXTU の 1 ワード目（S01 で p.144・p.577 から書いた `1110 1001 11`）とまったく同じ。2 ワード目の形（`0 REGISTER Do OFFSET Dw WIDTH`）も BFEXTU と同じ。
  - p.577（命令の形の一覧の BFFFO の図）: ビット 15〜6 が `1110 1101 11`。
  - BRIEF.md の決まりでは、命令のページの図（p.147）のとおりに書くことになるが、そう書くと `bfextu` の 4 行とビット列がすべて重なる（table-format.md「1 つの行に当たるビット列が、ほかの行にも当たってはいけません」）。書式で書けない形として、BFFFO だけを残した。
  - 命令のページの中には、ほかに 1 ワード目のビットを書いた出典（文・表・脚注）は無い。
  - あわせて、p.577 の BFFFO の 2 ワード目は、OFFSET の字がビット 10〜7 の中央にあり、ビット 6 が字の無い空欄に見える（p.147 は OFFSET がビット 10〜6）。p.148 の文は Do = 1 で「Bits 8 – 6 ... bits 10 – 9 are zero」で、p.147 の幅と合う。
- **BTST の BIT NUMBER DYNAMIC（p.166、p.565）**: モードの表（p.166）では `#<data>`（111・100）と PC の 4 行が使える。即値の長さはオペランドのサイズで決まるが、Size = (Byte, Long)（p.165）で、脚注「*Long only; all others are byte only.」は Dn* だけを Long としている。即値（`#<data>`）は Byte になると読めるが、モードによってサイズが変わる書き方（`ea` の `size_from` も、行の `size` キーも、行で 1 つ）が書式に無いので、書いていない。
  - 行に `size: b` を書けば、即値の長さは 1 ワード（下位のバイト）で読めるが、Dn のオペランドのサイズ（Long）と合わなくなる。書式を決めてほしい。BCHG・BCLR・BSET は `#<data>` が「—」なので、この件は出ない（size キーを書いていないのは S03 と同じ）。

### 食い違いと、決めたこと

- **BSET の STATIC の 2 ワード目**: p.162（命令のページの図）も p.564（命令の形の一覧）も、ビット 15〜9 が 0（7 つ）で、BIT NUMBER がビット 8〜0（9 ビット）。BCHG（p.133、p.563）、BCLR（p.136、p.564）、BTST（p.167、p.563）は、上位 8 ビットが 0 で BIT NUMBER が 8 ビット。BSET の 2 つの図は互いに合っていて、p.162 の文（「Bit Number field—Specifies the bit number.」）は幅を書いていないので、食い違いは BSET の中には無い。図のとおり `"0000 000 bitnum:9"` と書いた。ほかの命令と違うことだけを書き留める。字の位置と罫線から読んだもので、画像を拡大して確かめたわけではない。
- **BKPT の範囲**: 見出しの CPU は MC68EC000, MC68010, MC68020, MC68030, MC68040, CPU32（p.157）で、MC68000 は無い。p.157 は「For the MC68000 and MC68008, the breakpoint cycle is not run, but an illegal instruction exception is taken.」。modeled-scope.md の I1（表 A-3、68000）には入らず、I2（表 A-8、68030）に入ると読んだが、表 A-3・A-8 のページ（p.608〜609、p.617〜619）は読んでいない。範囲を確かめてほしい。
- **脚注「†」**: p.161・p.162・p.166 の (bd,PC,Xn)† に当たる脚注が、ページに無い。p.161・p.162 は「—」の行なので値に関係しない。p.166 は使える行（111・011）だが、書いていない DYNAMIC の行なので、今の表には関係しない。
- **BTST の STATIC の表（p.167）**: Dn に「*」が無く、脚注の「*」は「Can be used with CPU32.」で (bd,PC,Xn)* に付いている。DYNAMIC（p.166）の「*Long only」とは印の意味が違う。使えるモードには関係しない（CPU32 は範囲外、X4）。

### 書き方で選んだこと（確かめてほしいこと）

- **ブロックの名前 `mc68010`**: BKPT を置くため、このセッションで決めた。68000 の `base` に入れると core_68000 で読まれてしまうため、別のブロックにした。MC68010 以降で加わった命令のブロックという意味で付けたが、決め直す場合は置き換えてほしい。
- **BKPT の `flow: trap`**: p.157 で、MC68010・MC68040 は必ず illegal instruction exception、MC68020・MC68030・CPU32 は外の回路の応答によって、返された命令のワードを実行するか例外になる。`trap` とした。Vector は 0〜7 の即値（p.158）で、Assembler Syntax「BKPT # < data >」から `bkpt #{vector}`（`unsigned`）。
- **BRA・BSR の規則の表**: 読み方（$00 → 16 ビット、$FF → 32 ビット、Long は MC68020, MC68030, MC68040 only）が Bcc（p.129〜130）と同じなので、`bcc_displacement` を使った。規則の表の `source`（[129, 130]）には p.159・p.163 を足していない（このセッションで p.129・p.130 を読んでいないため。S02b の `size_bwl` と同じ扱い）。MC68000 のバージョンが無い件（S03）は、BRA・BSR にもそのまま当たる。`base: 2` は p.159「the address of the instruction word of the BRA instruction plus two」、p.163「the address of the instruction word plus two」から。
- **BRA・BSR の flow**: BRA は `jump`、BSR は `call`（p.163 の Operation「SP – 4 → SP; PC → (SP); PC + dn → PC」）。
- **BSET・BTST の access**: BSET の ea は読んで書く（Operation、p.160）ので `rw`、BTST は調べるだけなので `r`。DYNAMIC の Register はビット番号を持つデータレジスターで `r`。
- **BFSET・BFTST の access**: BFSET は条件コードを決めてからフィールドを 1 にする（p.153）。外のビットは残るので `rw`。BFTST は `r`。モードは、BFSET が p.154 の表（PC の行は「—」）、BFTST が p.156 の表（PC の行も使える）。

## S04b（BTST の BIT NUMBER DYNAMIC、BCHG・BCLR・BSET・BTST のオペランドのサイズ）

読んだページ: p.131〜136、p.160〜162、p.165〜167、p.563、p.564、p.565（PDF のページ番号）。ほかに docs/table-format.md の「使えるモード」（modes の項目の `size`）。

書いたもの（どれも `instructions/base.yaml`）:

- `btst` の BIT NUMBER DYNAMIC（1 行）を足した（S04 で残した行）
- `bchg`・`bclr`・`bset`・`btst` の、すでにある 7 行（BCHG・BCLR・BSET の DYNAMIC と STATIC、BTST の STATIC）の `modes` を、`{mode: 名前, size: 字}` の書き方に直した。モードの並びは変えていない

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い。書かずに残した命令は無い。

### サイズの書き方

- **BCHG・BCLR・BSET（DYNAMIC・STATIC）と BTST の DYNAMIC**: モードの表の脚注「*Long only; all others are byte only.」（p.132、p.133、p.135、p.136、p.161、p.162、p.166）で、Dn* だけが Long。`{mode: dn, size: l}`、ほかのモードはすべて `size: b`。
- 行の `size` キーは書いていない（table-format.md の `size` キーは「いつも同じなら」なので、モードで変わるこれらの行には当たらないと読んだ）。そのため、ほかのモードも省かずに、すべて `size` を書いた。
- **BTST の DYNAMIC の即値**: `{mode: immediate, size: b}`。modes.yaml の `immediate` の欄は `size_from: operand` なので、sizes.yaml の `b`（8 ビット、1 ワード、値は下位のビット）で読む。p.166 には、即値のワードの中でのバイトの位置を書いた所は無い（サイズの表の置き方のままと読んだ）。上位のバイトの値は、読んだページに定めが無い（S02b の ADDI・ANDI の Byte と同じ件）。

### 食い違いと、決めたこと

- **BTST の STATIC のサイズ（p.167）**: モードの表に「Long only」の脚注が無い。Dn には印が無く、脚注の「*」は (bd,PC,Xn)* の「Can be used with CPU32.」（S04 にも書いた）。そこで p.165 の Attributes「Size = (Byte, Long)」と Description「When a data register is the destination, any of the 32 bits can be specified by a modulo 32- bit number. When a memory location is the destination, the operation is a byte operation」から、Dn は Long、メモリーのモード（PC の 2 つを含む）は Byte と読んだ。
  - 出典どうしの食い違いではない（表が書いていないだけ）が、Dn の Long は「32 bits」と Attributes の 2 つのサイズから読んだもので、文に「Long」とそのまま書かれてはいない。確かめてほしい。
  - BCHG・BCLR・BSET の Description（p.131、p.134、p.160）も同じ文で、こちらはモードの表の脚注と合う。
- **BTST の DYNAMIC の命令の形の一覧のページ**: S04 の書き留めと base.yaml のコメントでは「p.565」としていたが、BTST の DYNAMIC の図は p.564 の下にある（p.565 は BCHG・BCLR・BSET の DYNAMIC）。行の `source` は [165, 166, 564] とし、BTST のコメントも直した。p.564 の図は p.166 の図と同じ（`0000 REGISTER 100 EA`）。
- **脚注「**」「†」（p.166）**: (bd,An,Xn)** は「Can be used with CPU32.」で、範囲外（X4）の話。(bd,PC,Xn)† の「†」に当たる脚注は p.166 に無い（S04 と同じ）。どちらも使える行なので、`an_index`・`pc_index` に入れた。
- **BCHG の STATIC の表（p.133）**: 右下の表の Register の欄に「(bd,An,Xn)**」などの字が入っている件（S03）は、そのまま。Mode の欄は「—」なので、PC の行は書いていない。

### 書き方で選んだこと（確かめてほしいこと）

- **BTST の DYNAMIC の行**: BCHG の DYNAMIC と同じ形。Register は「Specifies the data register that contains the bit number.」（p.166）で `{kind: register, file: d, access: r}`。ea は `r`。`asm` は Assembler Syntax「BTST Dn, < ea >」（p.165）から `btst {reg},{ea}`。続くワードを読む欄は ea だけなので、`reads` は書いていない。
- **重なり**: BTST の DYNAMIC（`0000 rrr 100 ea`）は、ea のモードが 001（An）だと p.565 の MOVEP と同じ形になるが、`modes` に `an` が無いので重ならない（BCHG・BCLR・BSET と同じ）。ea が 111・100（#<data>）の形は、ビット 8 が 1 なので、ビット 8 が 0 の ANDI to CCR（base.yaml、S02）や EORI to CCR（p.563。まだ書いていない）の形とは重ならない。重なりはテストで確かめてほしい（このセッションではテストを走らせていない）。

## S05（CAS・CAS2、CHK、CHK2、CLR、CMP、CMPA、CMPI、CMPM、CMP2、DBcc）

読んだページ: p.90、p.170〜187、p.194、p.195、p.562、p.563、p.564、p.566、p.571、p.572、p.574（PDF のページ番号）

- p.90（表 3-19）は依頼のページに無いが、DBcc のページ（p.194）が「refer to Table 3-19」とし、p.194 の表には Encoding が無いので読み足した（S03 の Bcc と同じ）。DBcc の行の `source` に入れた。
- 命令の形の一覧の図は、CAS・CAS2 が p.564、CHK が p.571、CHK2・CMP2 が p.562、CLR が p.566、CMP・CMPA・CMPM が p.574、CMPI が p.563、DBcc が p.572。どれも命令のページの図と同じ並びで、食い違いは無かった。

書いたもの:

- `instructions/mc68020.yaml`（新しいファイル）: `cas`（1 行）、`cas2`（1 行）、`chk`（Long の 1 行）、`chk2`（1 行）、`cmp2`（1 行）
- `instructions/base.yaml`: `chk`（Word の 1 行）、`clr`（1 行）、`cmp`（1 行）、`cmpa`（1 行）、`cmpi`（1 行）、`cmpm`（1 行）、`db{cc}`（1 行）
- `encodings.yaml`: `size_cas`（01 b、10 w、11 l。p.171）、`size_cas2`（10 w、11 l。p.172）、`register_kind`（0 d、1 a。p.172・p.176・p.187）を足した

サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（サイズの字は b・w・l だけで、すべて sizes.yaml にある）。書かずに残した命令は無い。

### 食い違いと、気づいたこと

- **脚注「†」が無い**: p.180（CMP）・p.184（CMPI）の (bd,PC,Xn)† に当たる脚注が、ページに無い（S02〜S04 と同じ件）。CMP は使える行なので `pc_index` に入れた。CMPI は下の「PC の行」を参照。
- **CMPI の脚注の字（p.184）**: 「*PC relative addressing modes do not apply to MC68000, MC680008, or MC6801.」と印刷されている。MC680008・MC6801 は字の誤りに見えるが、読んだとおりに書き留める。この脚注から、(d16,PC)*・(d8,PC,Xn)* を 68000 では使えないと読み、`{mode: ..., block: mc68020}` にした。
- **DBcc の表（p.194）**: 表 3-19（p.90）と同じく「CC(HI)」「CS(LO)」と印刷され、そのうえ別の行に「HI」もある（S00 と同じ件）。p.194 の表には T と F もあり、16 個は表 3-19 と同じ Mnemonic なので、`condition`（16 個すべて）を使った。
- **EORI の図（p.563）**: 2 ワード目の右半分が「16-BIT BYTE DATA」と印刷されている（同じページの CMPI は「8-BIT BYTE DATA」）。EORI はこのセッションでは書いていないので、値には関係しない。EORI を書くときに確かめてほしい。

### 書き方で選んだこと（確かめてほしいこと）

- **ブロックの名前 `mc68020`**: 見出しの CPU が MC68020, MC68030, MC68040（CAS・CAS2）か、それに CPU32 を足したもの（CHK2・CMP2）の命令を置くため、このセッションで決めた。CPU32 は範囲外（X4）。ビットフィールドの命令の `bitfield`（S01）と同じく、68020 以降のブロックの名前で、決め直す場合は置き換えてほしい。
- **CHK の Long**: p.173 の Attributes「Size = (Word, Long*)」「*(MC68020, MC68030, MC68040 only)」から、SIZE（ビット 8〜7）を固定のビットにして、Word（11）の行を `base`、Long（10）の行を `mc68020` に分けた。行の `size` キーに `w`・`l` を書き、`asm` を `chk.w`・`chk.l` とした（即値のモードがあるので `size` キーが要る）。
- **CHK・CHK2 の flow**: 範囲の外なら CHK instruction exception（vector 6、p.173・p.175）になるが、ふつうは次の命令に進むので `next` とした。`trap` にすべきなら直してほしい。
- **CAS2 の Rn1・Rn2**: 「the registers that contain the addresses of the first and second memory operands」（p.172）で、D/A でデータレジスターにもなる。(Dn) に当たるモードがアドレッシングモードの表に無いので、`indirect: true`（`file_from` は D/A の欄）で書き、`asm` に括弧を字で書いた。access は、比べて等しければ書く（p.170）ので `rw`。Dc は比べて違えば書かれるので `rw`、Du は `r`。
- **CAS2 の 1 ワード目**: 図（p.172、p.564）でビット 5〜0 が `111100` と決まっている。CAS の ea が 111・100（#<data>）の形と同じビット列になるが、CAS の `modes` に `immediate` が無いので重ならない。
- **CAS・CHK2・CMP2・CMPI の、ほかの命令との重なり**: CAS の SIZE 00（`0000 1000 11`）は BSET の STATIC（p.564）と同じ 1 ワード目になるが、`size_cas` に 00 が無いので重ならない。CMPI の SIZE 11（`0000 1100 11`）は CAS の Word と同じ 1 ワード目だが、`size_bwl` に 11 が無いので重ならない。CHK2・CMP2 の SIZE 11 も同じ。重なりはテストで確かめてほしい（このセッションではテストを走らせていない）。
- **CLR の access**: Operation「0 → Destination」（p.177）から `w`。p.178 の NOTE「In the MC68000 and MC68008 a memory location is read before it is cleared.」は、バスの動きの話と読み、オペランドの使い方には入れていない。
- **CMPM**: Ax・Ay は「an address register in the postincrement addressing mode」（p.185）なので、ABCD・ADDX の R/M = 1（S02b）と同じく `as_mode: postincrement`。どちらも読むだけ（行き先は変わらない、p.185）なので `r`。
- **CMP・CMPA・CMPI の access**: どれも行き先を変えない（p.179、p.181、p.183）ので、ea もレジスターも `r`。
- **CMPI の読む順**: ADDI・ANDI（S02b）と同じく `reads: [data, ea]`（p.184「Data immediately following the instruction.」）。
- **DBcc の変位**: 続くワードの欄 `{kind: displacement, base: 2, bits: 16, words: 1}`。起点は p.194「the address of the instruction word of the DBcc instruction plus two」。`flow: branch`。Dn は下位 16 ビットを 1 減らす（p.194）ので `rw`。行の `size: w`（Size = (Word)）を書き、`asm` に字は付けていない（ABCD と同じ）。
- **値の表の `source`**: CHK2・CLR・CMP・CMPI・CMPM・CMP2 は `size_bwl`、CMPA は `size_wl_opmode` を使ったが、どちらの今の `source` にも、このセッションで読んでいないページがあるので、S02b と同じく変えていない（このセッションの使うページは、行の `source` にある）。`register_kind` は、このセッションで書いたので、p.176・p.187 を足した。
- **`register_kind` と `index_register_kind`**: 値は同じ（0 d、1 a）だが、`index_register_kind` は拡張ワードの D/A（p.43・p.44・p.62）の表で、このセッションでは読んでいないので、別の名前で足した。1 つにまとめるかは決めてほしい。

## S06（DIVS・DIVSL、DIVU・DIVUL、EOR、EORI、EORI to CCR、EXT・EXTB、ILLEGAL、JMP、JSR、LEA、LINK）

読んだページ: p.61、p.196〜208、p.210〜216、p.563、p.567、p.568、p.569、p.571、p.573、p.574（PDF のページ番号）

- p.61（表 2-4）は依頼のページに無いが、DIVS の文の「data alterable」がどのモードを指すかを確かめるために読み足した。DIVS の 2 行の `source` に入れた。
- 命令の形の一覧の図は、DIVS の WORD と DIVU の WORD が p.573、DIVS の LONG が p.569、DIVU の LONG が p.568、EOR が p.574、EORI・EORI to CCR が p.563、EXT・EXTB と LINK の LONG が p.567、ILLEGAL が p.568、LINK の WORD が p.569、JMP・JSR・LEA が p.571。

書いたもの:

- `instructions/base.yaml`: `divs`（WORD の 1 行）、`divu`（WORD の 1 行）、`eor`（1 行）、`eori`（EORI の 1 行と EORI to CCR の 1 行）、`ext`（2 行。EXT.W・EXT.L）、`illegal`（1 行）、`jmp`（1 行）、`jsr`（1 行）、`lea`（1 行）、`link`（WORD の 1 行）
- `instructions/mc68020.yaml`: `divs`（LONG の Size = 1 の 1 行）、`divu`（LONG の Size = 1 の 1 行）、`extb`（1 行）、`link`（LONG の 1 行）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（`size_bwl` をそのまま使った。サイズの字は b・w・l だけ）。

### 書かずに残したもの

- **DIVS・DIVU の LONG の Size = 0 の形（DIVS.L < ea > ,Dq、DIVSL.L < ea > ,Dr:Dq、DIVU.L < ea > ,Dq、DIVUL.L < ea > ,Dr:Dq）**: 書式で書けない。
  - Assembler Syntax（p.196、p.200）では、Size = 0（32-bit dividend is in register Dq、p.198・p.202）の形が 2 つある（32/32 → 32q と、32/32 → 32r – 32q）。Register Dr field の文（p.199、p.203）は「If Dr and Dq are the same register, only the quotient is returned.」。
  - そう読むと、Dr と Dq の欄が同じ値なら DIVS.L < ea > ,Dq、違えば DIVSL.L < ea > ,Dr:Dq で、名前とオペランドの数が 2 つの欄の値が等しいかどうかで変わる。`when` は欄の値を値の並びと比べるだけで、欄どうしを比べる書き方が書式に無いので、Size = 0 の行は書いていない。今の表では、Size = 0 のワードは未定義になる。
  - なお、どの Assembler Syntax がどのビット列に当たるかは、ページに図や表として書かれてはいない（上の文から読んだ）。
- **DIVS の #<data> と PC のモード（WORD・LONG とも）**: 命令のページの中で食い違う。
  - 文（p.197、p.198）: 「Only data alterable addressing modes can be used as listed in the following tables」。
  - モードの表（p.197、p.198）: #<data>（111・100）、(d16,PC)、(d8,PC,Xn)、(bd,PC,Xn)、([bd,PC,Xn],od)、([bd,PC],Xn,od) にも値がある。表 2-4（p.61）では、#<data>・(d16,PC)・(d8,PC,Xn)・(bd,PC,Xn) は Alterable が「—」（PC の Memory Indirect の 2 行は「X」。S00b の件）。
  - 出典の数が 1（文）対 1（表）で決められないので、`immediate`・`pc_displacement`・`pc_index` は書いていない。ほかのモード（Dn、(An)、(An)+、-(An)、(d16,An)、an_index、(xxx).W、(xxx).L）は文と表が合うので書いた。
  - DIVU（p.201、p.202）は、文が「Only data addressing modes」で表と合うので、`immediate`・`pc_displacement`・`pc_index` も書いた。

### 食い違いと、決めたこと

- **DIVU の LONG の 1 ワード目**: p.202（命令のページの図）は `0100 1100 01`、p.568（命令の形の一覧の DIVU, DIVUL の図）は `0100 1100 00`（ビット 6 が 0）。p.568 の図の 1 ワード目は、同じページの MULU・MULS の図と同じで、写しの疑いがある。決まりのとおり、命令のページの図の `0100 1100 01` で書いた。p.569 の DIVS, DIVSL の図は `0100 1100 01` で、p.198 と合う。
- **DIVU の WORD のモードの表の見出し（p.201）**: 上の表（Dn〜(d8,PC,Xn)）にも「MC68020, MC68030, and MC68040 only」の見出しが付いている（DIVS の WORD の p.197 の上の表には無い）。この見出しのとおりなら、DIVU.W のどのモードも 68000 では使えないことになる。
  - Assembler Syntax（p.200）は「*Applies to MC68020, MC68030, MC68040, CPU32 only.」の印を .L の 3 行だけに付け、DIVU.W には付けていない。
  - 出典を数えた: 68000 でも使える（DIVU.W に CPU の制限が無い）のは文（Assembler Syntax）と脚注（印の付いた行が .L だけ）の 2 つ、68020 以降だけなのはモードの表の見出しの 1 つ。多いほうで、DIVU の WORD を `base` に置いた。脚注は「印の無い行には当たらない」という読み方で数えているので、確かめてほしい。
- **DIVU の LONG の表（p.202）**: (bd,An,Xn)* と (bd,PC,Xn)* の「*」に当たる脚注がページに無い。どちらも使える行なので、値には関係しない。p.201 の脚注は「**Can be used with CPU32.」で、表の印（「*」）と数が合わない。値には関係しない。
- **EOR の文（p.205）**: 「Specifies the destination ope data alterable addressing modes can be used」と、字が抜けて印刷されている。「data alterable」は読めて、表と合うので、表のとおり書いた。
- **EORI の命令の形の一覧（p.563）**: 2 ワード目の右半分が「16-BIT BYTE DATA」と印刷されている（S05 にも書いた）。p.206 の図は「8-BIT BYTE DATA」で、欄の境はどちらもビット 8 と 7 の間。p.207 の文も「the low-order byte of the immediate word」。欄の名前の字の違いだけと読み、Byte の即値は下位のバイト（`size_from: size`、sizes.yaml の `b`）で書いた。
- **ILLEGAL の Operation の脚注（p.211）**: 「*The MC68000 and MC68008 cannot write the vector offset and format code to the system stack.」は例外の処理の話で、表の値には関係しない。
- **EXTB の CPU（p.210）**: Assembler Syntax に「(MC68020, MC68030 MC68040, CPU32)」とカンマが抜けて印刷されている。CPU32 は範囲外（X4）なので、`mc68020` に置いた。

### 書き方で選んだこと（確かめてほしいこと）

- **DIVS・DIVU の LONG の行**: 2 ワード目の Size（ビット 10）を固定のビット `1` にした。Dq・Dr はどちらも `rw`（Dq は被除数の下位 32 ビットを読み、商を書く。Dr は被除数の上位 32 ビットを読み、余りを書く。p.198・p.199、p.202・p.203）。`asm` は Assembler Syntax「DIVS.L < ea > ,Dr:Dq」から `divs.l {ea},{dr}:{dq}`（DIVU も同じ）。2 ワード目のビット 9〜3 は図（p.198・p.569、p.202・p.568）で 0 と決まっているので固定のビットにした。
- **DIVS・DIVU の WORD の行**: Register field は「always specifies the destination operand」（p.197、p.201）で、32 ビットの被除数を読み、商と余りを書くので `rw`。行の `size: w`（即値のモードがあるため）と `asm` の `.w` は Assembler Syntax「DIVS.W」「DIVU.W」から。
- **EXT・EXTB の行の分け方**: Opmode（ビット 8〜6）で名前とサイズが変わるので、値ごとに固定のビットにして 3 行にした（010 `ext.w`、011 `ext.l`、111 `extb.l`）。Opmode のほかの値は未定義。
- **JMP・JSR の flow**: `jump_indirect`・`call_indirect` にした。飛び先は ea で決まり、(An)・(d16,An)・an_index ではレジスターの値で変わる。(xxx).W・(xxx).L・(d16,PC) のように飛び先が命令から決まるモードもあるが、flow は行で 1 つなので、モードで分けられない。`jump`・`call` にすべきなら直してほしい。ea の access は、オペランドを読み書きせず計算したアドレスを使うので `addr`。
- **LEA**: ea は `addr`、An は `w`。Size = (Long)（p.214）を `size: l` に書き、`asm` には字を付けていない（ABCD・EXG と同じ）。
- **LINK の asm**: Assembler Syntax「LINK An, # < displacement >」（p.215）にはサイズの字が無いが、WORD と LONG で続くワードの長さが違う別の形なので、CHK（S05）と同じく `link.w`・`link.l` とした。字を付けないほうがよければ直してほしい。変位は SP に足す数（p.216）で、PC からの飛び先ではないので `displacement` ではなく `signed` にした。An は `rw`（An → (SP)、SP → An。p.215）。SP（A7）が暗に読み書きされることは、表には書いていない。
- **ILLEGAL の flow**: 「Forces an illegal instruction exception, vector number 4.」（p.211）から `trap`。
- **重なり**: EOR（`1011 rrr 1ss ea`）は ea のモードが 001（An）だと CMPM と同じ形になるが、`modes` に `an` が無いので重ならない。ss = 11 は `size_bwl` に無いので CMPA の 111 とも重ならない。EORI to CCR は EORI で ea が 111・100 の形と同じだが、EORI の `modes` に `immediate` が無い。LEA でビット 11〜9 が 100、ea が Dn の形は EXTB と同じだが、LEA の `modes` に `dn` が無い。EXT.W（`0100 1000 1000 0rrr`）・EXT.L（`0100 1000 1100 0rrr`）は、MOVEM（p.571 の図、`0100 1 dr 001 size ea`）で dr = 0、ea が Dn の形と同じビット列になる。MOVEM はまだ書いていないので、MOVEM を書くときに `modes` に `dn` が入らないか確かめてほしい。LINK の LONG（`0100 1000 0000 1rrr`）は、NBCD（p.567、`0100 1000 00 ea`）で ea が An の形と同じ。重なりはテストで確かめてほしい（このセッションではテストを走らせていない）。
- **値の表の `source`**: EOR・EORI は `size_bwl` を使ったが、今の `source` に、このセッションで読んでいないページがあるので、S02b・S05 と同じく変えていない。

## S06b（DIVS・DIVSL、DIVU・DIVUL の LONG の Size = 0）

読んだページ: p.61、p.196〜203、p.568、p.569（PDF のページ番号）。ほかに docs/table-format.md の行のキー（`equal_fields`・`unequal_fields`）、「行の分け方」、架空の例「欄の値が等しいかで形が変わる」。

- p.61（表 2-4）は依頼のページに無いが、DIVS の使えるモードを Size = 1 の行（S06）と同じ理由で決めるため（文の「data alterable」がどのモードか）に読み足した。DIVS の 2 行の `source` に入れた（S06 の Size = 1 の行と同じ）。
- p.197・p.201 は WORD の形のページで、依頼の範囲にあるので読んだが、このセッションの行には使っていないので `source` に入れていない。

書いたもの（どれも `instructions/mc68020.yaml`）:

- `divs`（Size = 0 で Dr = Dq の 1 行。`equal_fields: [dq, dr]`、`divs.l {ea},{dq}`）
- `divsl`（Size = 0 で Dr ≠ Dq の 1 行。`unequal_fields: [dq, dr]`、`divsl.l {ea},{dr}:{dq}`）
- `divu`（Size = 0 で Dr = Dq の 1 行。`divu.l {ea},{dq}`）
- `divul`（Size = 0 で Dr ≠ Dq の 1 行。`divul.l {ea},{dr}:{dq}`）
- S06 の Size = 1 の 2 行は、コメントの「Size = 0 は書いていない」の所だけを直した。値は変えていない。

値の表・サイズの表・ワードの型・モードの表・規則の表は変えていない。S06 の「書かずに残したもの」の 1 つ目（Size = 0 の形）は、これで片付いた。DIVS の #<data> と PC のモードは、依頼のとおり書いていない（S06 のまま。Size = 0 の DIVS の 2 行でも、Size = 1 の行と同じく `immediate`・`pc_displacement`・`pc_index` を外した）。書かずに残した命令は、このセッションでは無い。

### 読んだことと、食い違い

- p.198・p.569 の DIVS の LONG の図、p.202 の DIVU の LONG の図は、S06 の書き留めと同じ（Size はビット 10、ビット 9〜3 は 0、ビット 11 は DIVS が 1・DIVU が 0）。p.568 の DIVU, DIVUL の 1 ワード目がビット 6 = 0（`0100 1100 00`）で p.202 と食い違う件（S06）は、そのまま。Size = 0 の DIVU の 2 行も、決まりのとおり p.202 の `0100 1100 01` で書いた。
- 新しい食い違いは見つからなかった。

### 書き方で選んだこと（確かめてほしいこと）

- **どの Assembler Syntax がどのビット列か**: S06 にも書いたとおり、ページに図や表として書かれてはいない。Size field「0 — 32-bit dividend is in register Dq」（p.198・p.202）から、Size = 0 は Assembler Syntax の 32/32 の 2 つ（DIVS.L < ea > ,Dq と DIVSL.L < ea > ,Dr:Dq。DIVU も同じ）に当たり、Register Dr field「If Dr and Dq are the same register, only the quotient is returned.」（p.199・p.203）から、Dr = Dq が 32/32 → 32q（余りなし）、Dr ≠ Dq が 32/32 → 32r – 32q と読んだ。
- **名前**: Dr = Dq の行は `divs`・`divu`（Assembler Syntax の「DIVS.L」「DIVU.L」）、Dr ≠ Dq の行は `divsl`・`divul`（「DIVSL.L」「DIVUL.L」）。`asm` の `.l` は Assembler Syntax の字から付けた。
- **Dr の access**: Size = 0 では、Dr は余りを受け取るだけ（p.199・p.203「After the division, this register contains the 32-bit remainder」、被除数の上位 32 ビットを持つのは「If the size field is 1」のときだけ）なので `w`。Dq は被除数（p.198・p.202 の Register Dq field の「low-order 32 bits of the dividend」。Size = 0 では被除数の 32 ビットすべて）を読み、商を受け取るので `rw`。Dr = Dq の行でも、`dr` は欄としては残るので、table-format.md の例（`zmod`）と同じく `fields` に書き、`asm` には出していない（access は `w` のまま）。
- **Size = 1 で Dr = Dq の形**: p.199・p.203 の「If Dr and Dq are the same register, only the quotient is returned.」は Size を限らずに書かれている。Size = 1 で Dr と Dq が同じなら、64 ビットの被除数の上位と下位が同じレジスターになるが、そのときの読み方（未定義か、DIVS.L < ea > ,Dr:Dq のままか）は読んだページに無い。依頼の範囲は Size = 0 なので、Size = 1 の行（S06）は分けずにそのまま（Dr = Dq でも `divs.l {ea},{dr}:{dq}` で読まれる）。決めてほしい。
- 重なり: Size = 0 の 2 行は、Size = 1 の行とは 2 ワード目のビット 10 で分かれ、互いには `equal_fields`・`unequal_fields` で分かれる。テストは走らせていない。

## S07（LSL・LSR、MOVE、MOVEA、MOVE from CCR、MOVE to CCR、MOVE from SR、MOVEM、MOVEP、MOVEQ）

読んだページ: p.42、p.217〜229、p.232〜238、p.565、p.566、p.571、p.573、p.576、p.578（PDF のページ番号）

- このセッションを始めたとき、MOVEQ を除く行と値の表（`size_move`、`size_movea`、`size_movem`、`size_movep`）は、表のファイルにもう書かれていた（前に途中で止まった同じ依頼の分と見られる。NOTES.md には S07 の節が無かった）。BRIEF.md の「並べたページは同じセッションの中で読む」に従い、行の `source` のページをこのセッションですべて読み直し、画像と突き合わせた。値の食い違いは無く、行の値は変えていない。変えたのは、MOVEP の 2 行の `source` に p.236 を足したことだけ（下）。
- p.42（図 2-1）は依頼のページに無いが、MOVE と MOVEM の読む順（`reads`、拡張ワードの並び）を決めるのに使っているので読み、行の `source` に入れた（もとの書きかけのとおり）。
- p.236 は MOVEP の命令のページ（バイトの並べ方の例）で、依頼の範囲にあるので読み、MOVEP の行の `source` に足した。表の値には使っていない。

書いたもの:

- `instructions/base.yaml`: `lsl`（3 行）、`lsr`（3 行）、`move`（MOVE の 1 行、MOVE to CCR の 1 行）、`movea`（1 行）、`movem`（2 行。dr = 0・1）、`movep`（2 行。向き 0・1）、`moveq`（1 行。このセッションで足した）
- `instructions/mc68010.yaml`: `move`（MOVE from CCR の 1 行）
- `instructions/mc68000.yaml`（新しいファイル）: `move`（MOVE from SR の 1 行）
- `encodings.yaml`: `size_move`（01 b、11 w、10 l。p.220）、`size_movea`（11 w、10 l。p.223）、`size_movem`（0 w、1 l。p.233）、`size_movep`（Opmode のビット 6: 0 w、1 l。p.237）

サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（サイズの字は b・w・l だけ）。書かずに残した命令は無い。

### 食い違いと、気づいたこと

- **MOVE のソースの An（p.222）**: 脚注「*For byte size operation, address register direct is not allowed.」があるが、表のどの行にも「*」が無い（An の行も印なし。(bd,An,Xn)** と (bd,PC,Xn)** の「**」は「Can be used with CPU32.」）。BRIEF.md の「脚注は印で当たる行が決まる」に従い、この脚注はどの行にも当たらないと読んで、An はサイズを限らずに書いた（文「All addressing modes can be used」とも合う）。そのため、今の表では `move.b a0,d0` のようなワードも読まれる。ADDQ の An（S02）は文と表が食い違うので書かなかったが、こちらは文が Byte の制限を書いていないので、食い違いにはならないと読んだ。確かめてほしい。
- **MOVE from SR の図の欄の名前（p.565）**: 命令の形の一覧の図は EA の欄を「SOURCE」と書いているが、p.229 の図は「EFFECTIVE ADDRESS」、文は「Specifies the destination location」。字の違いだけで、ビットの並びは同じ（`0100 0000 11 ea`）。行き先として書いた。
- **LSL, LSR の Size field の文（p.218）**: 「10 — Long operation i/r field」と、次の i/r field の見出しが同じ行に続けて印刷されている。値には関係しない。
- **MOVE と MOVEM の読む順**: 命令のページにも命令の形の一覧にも書かれていないので、図 2-1（p.42）の並び（SPECIAL OPERAND SPECIFIERS、IMMEDIATE OPERAND OR SOURCE EFFECTIVE ADDRESS EXTENSION、DESTINATION EFFECTIVE ADDRESS EXTENSION）から、MOVE はソース・行き先の順、MOVEM はマスクのワード・ea の拡張ワードの順にした。
- 命令の形の一覧の図（LSL, LSR は p.578・p.576、MOVE・MOVEA・MOVEP・MOVE from SR は p.565、MOVE from CCR・MOVE to CCR は p.566、MOVEM は p.571、MOVEQ は p.573）は、どれも命令のページの図と同じビットの並びだった。

### 書き方で選んだこと（確かめてほしいこと）

- **ブロックの名前 `mc68000`**: MOVE from SR の見出しの CPU が MC68000, MC68008（p.229）だけなので、68000 のコアだけが並べるブロックとして決めた。`base` に置くと core_68030 でも読まれる。決め直す場合は置き換えてほしい。68010 以降の MOVE from SR（同じビット列の特権命令）は、依頼のページに無いので書いていない。
- **MOVE from CCR の範囲**: 見出しの CPU は MC68010, MC68020, MC68030, MC68040, CPU32（p.225）なので、BKPT（S04）と同じく `mc68010` に置いた。modeled-scope.md の I2（表 A-8）に入ると読んだが、表 A-8 のページは読んでいない。
- **サイズの字が名前に無い命令**: MOVE to CCR・MOVE from CCR・MOVE from SR（Size = (Word)）、MOVEQ（Size = (Long)）は、ABCD と同じく `size` キーを書き、`asm` に字を付けなかった。MOVEM・MOVEP は Assembler Syntax に字が無いが、Size の欄で Word と Long が変わるので、ADD と同じく `movem.{size}`・`movep.{size}` とした。
- **MOVE from SR・MOVE from CCR の access**: どちらも `w`。p.229 の NOTE「Memory destination is read before it is written to.」は、CLR（S05）と同じくバスの動きの話と読んだ。
- **MOVEP**: Address Register は「the address register which is used in the address register indirect plus displacement addressing mode」（p.237）なので `as_mode: an_displacement`。図の 2 ワード目の 16-BIT DISPLACEMENT は、`an_displacement` の形の `disp`（16 ビット、1 ワード）として読まれるので、`words` と `fields` には書いていない。Opmode のビット 8（いつも 1）は固定、ビット 7（向き）は固定にして 2 行に分け、ビット 6 を `size_movep` で引いた。
- **MOVEM のマスク**: p.234 の 2 つの図はちょうど逆の並びなので、control・postincrement の並び（ビット 15 から A7〜A0、D7〜D0）を `files` に書き、predecrement を `reverse_when` にした。predecrement は dr = 0 の行にだけある。Word の転送で読み込むレジスターが 32 ビットに符号拡張されること（p.232）は、表には書いていない。
- **MOVEQ の DATA**: 「Eight bits of data, which are sign-extended to a long operand」（p.238）から `signed`（命令のワードの中の欄）。
- **重なり**（テストは走らせていない）: MOVE の行き先に `an` が無いので MOVEA と重ならない。`size_move`・`size_movea` に 00 が無いので、ビット 13〜12 が 00 のワード（ORI など）と重ならない。MOVE to CCR（`0100 0100 11`）は NEG（p.566）で SIZE が 11 の形、MOVE from SR（`0100 0000 11`）は NEGX（p.566）で SIZE1 が 11 の形と同じビット列。NEG・NEGX はまだ書いていないので、書くときに SIZE の値の表に 11 が入らないか確かめてほしい。MOVE from CCR（`0100 0010 11`）は CLR の SIZE 11 と同じだが、`size_bwl` に 11 は無い。MOVEM の dr = 0 で ea が Dn の形は EXT.W・EXT.L と同じだが、MOVEM の `modes` に `dn` は無い。MOVEP（ビット 5〜3 が 001）は BCHG・BCLR・BSET・BTST の DYNAMIC で ea が An の形と同じだが、それらの `modes` に `an` は無い。
- **値の表の `source`**: LSL・LSR は `size_bwl` を使ったが、今の `source` に、このセッションで読んでいないページがあるので、S02b と同じく変えていない（使うページは行の `source` にある）。

## S08（MULS、MULU、NBCD、NEG、NEGX、NOP、NOT、OR、ORI）

読んだページ: p.61、p.239〜258、p.561、p.566、p.567、p.568、p.569、p.573、p.575（PDF のページ番号）

- p.61（表 2-4）は依頼のページに無いが、MULS の WORD の文の「data alterable」がどのモードを指すかを確かめるために読み足した（S06 の DIVS と同じ）。MULS の WORD の行の `source` に入れた。
- 命令の形の一覧の図は、MULS・MULU の WORD が p.575、MULS・MULU の LONG が p.568、NBCD が p.567、NEG・NEGX・NOT が p.566、NOP が p.569、OR が p.573、ORI が p.561。どれも命令のページの図と同じビットの並びだった（NEGX の欄の名前だけ違う。下）。

書いたもの:

- `instructions/base.yaml`: `muls`（WORD の 1 行）、`mulu`（WORD の 1 行）、`nbcd`（1 行）、`neg`（1 行）、`negx`（1 行）、`nop`（1 行）、`not`（1 行）、`or`（2 行。Opmode のビット 8 = 0・1）、`ori`（1 行）
- `instructions/mc68020.yaml`: `muls`（LONG の 2 行。Size = 0・1）、`mulu`（LONG の 2 行。Size = 0・1）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（`size_bwl` をそのまま使った。サイズの字は b・w・l だけで、どれも sizes.yaml にある）。書かずに残した命令は無い。

### 書かずに残したもの

- **MULS の WORD の #<data> と PC のモード**: 命令のページの中で食い違う（S06 の DIVS と同じ形）。
  - 文（p.240）: 「Only data alterable addressing modes can be used as listed in the following tables」。
  - モードの表（p.240）: #<data>（111・100）、(d16,PC)、(d8,PC,Xn)、(bd,PC,Xn)、([bd,PC,Xn],od)、([bd,PC],Xn,od) にも値がある。表 2-4（p.61）では、#<data>・(d16,PC)・(d8,PC,Xn)・(bd,PC,Xn) は Alterable が「—」。
  - 出典の数が 1（文）対 1（表）で決められないので、`immediate`・`pc_displacement`・`pc_index` は書いていない。ほかのモードは文と表が合うので書いた。
  - MULS の LONG（p.241）、MULU の WORD（p.243）・LONG（p.244）は、文が「Only data addressing modes」で表と合うので、`immediate`・`pc_displacement`・`pc_index` も書いた。

### 食い違いと、気づいたこと

- **NEGX の欄の名前（p.566）**: 命令の形の一覧の図は SIZE の欄を「SIZE1」と印刷している。p.250 の図は「SIZE」。位置（ビット 7〜6）は同じなので、字の違いだけと読んだ。
- **MULS・MULU の LONG の 1 ワード目**: p.241・p.244 と p.568 は、どちらも `0100 1100 00`。S06 で、p.568 の DIVU, DIVUL の 1 ワード目（`0100 1100 00`）が p.202（`0100 1100 01`）と食い違い、MULU・MULS の写しの疑いがあると書いたが、MULU・MULS の側は命令のページと合っている。
- 脚注「*Can be used with CPU32.」（p.240、p.241、p.243、p.244、p.246、p.248、p.250、p.253、p.255、p.256、p.258）は、範囲外（X4）の話で、値には関係しない。p.248（NEG）は、(bd,An,Xn) に「*」が無く、(bd,PC,Xn)* にだけある（ほかのページは両方にある）。どちらにしても値には関係しない。
- **OR・ORI の Operation の字**: 「Source V Destination」「Immediate Data V Destination」と、∨ が V に見える字で印刷されている（S02 の AND の L と同じ件）。表の値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **MULS・MULU の LONG の行の分け方**: Size（2 ワード目のビット 10）で Assembler Syntax のオペランドの数が変わる（Size = 0 は「MULS.L < ea > ,Dl」、Size = 1 は「MULS.L < ea > ,Dh – Dl」。p.239・p.241、p.242・p.244）ので、固定のビットにして 2 行に分けた。2 ワード目のビット 9〜3 は図（p.241・p.244・p.568）で 0 なので固定。ビット 11 は MULS が 1、MULU が 0。
- **Size = 0 の Dh の欄**: p.241・p.244「If size is one, specifies the data register into which the high-order 32 bits of the product are loaded. ... Otherwise, this field is unused.」。Size = 0 では Assembler Syntax に Dh が無く、値の定めも無いので、modeled-scope.md D4 に従い `{kind: reserved, value: "000"}` で書いた。「unused」を「値は何でもよい」と読むなら D4 に当たらないかもしれないが、値を読まずに捨てる欄の書き方は書式に無い（S01 と同じ）。
- **Size = 1 で Dh = Dl**: p.241・p.244「If Dh = Dl and size is one, the results of the operation are undefined.」。結果が定まらないとは書いているが、そのワードが命令として定義されない（例外になる）とは書いていない。`equal_fields` で未定義に分けることはせず、Size = 1 の 1 行のまま（Dh = Dl でも `muls.l {ea},{dh}-{dl}` で読まれる）。未定義にすべきなら決めてほしい。
- **asm の `{dh}-{dl}`**: Assembler Syntax（p.239、p.242）は「Dh – Dl」と、レジスターの組を「–」でつないで印刷している（DIVS・DIVU の p.196・p.200 は「Dr:Dq」で、S06 では `{dr}:{dq}` と書いた）。読んだページの字のとおり `-` にした。DIVS と揃えて `:` にするかどうかは決めてほしい。
- **access**: MULS・MULU の WORD の Dn は、下位のワードを読み 32 ビットの積を書く（p.239、p.242）ので `rw`。LONG の Dl は被乗数を読み、積の下位 32 ビットを書く（p.241、p.244）ので `rw`。Dh は積の上位 32 ビットを受け取るだけなので `w`。NBCD・NEG・NEGX・NOT・ORI の ea は、行き先を読んで書くので `rw`。OR の向き 0 の ea は `r`、Dn は `rw`。向き 1 の Dn は `r`、ea は `rw`（AND と同じ）。
- **サイズの字**: NBCD は Size = (Byte)（p.245）で、Assembler Syntax「NBCD < ea >」に字が無いので、ABCD と同じく `size: b` を書き、`asm` に字を付けていない。NOP は Attributes「Unsized」（p.251）なので `size` キーを書いていない。NEG・NEGX・NOT・OR・ORI は Size の欄でサイズが変わるので、CLR・AND と同じく `.{size}` を付けた。MULS・MULU は Assembler Syntax の字（.W・.L）から `muls.w`・`muls.l` とした。
- **NOP の flow**: 「Execution continues with the instruction following the NOP instruction.」（p.251）から `next`。
- **ORI の読む順**: ADDI・ANDI・EORI と同じく `reads: [data, ea]`（p.258「Data immediately following the instruction.」、p.257・p.561 の図で即値が 1 ワード目のすぐ下）。
- **重なり**（テストは走らせていない）: MULS・MULU の WORD（ビット 7〜6 が 11）は AND（p.575）の Opmode 011・111 の位置だが、AND の `size_bwl` に 11 は無い。ABCD（ビット 8〜4 が 10000）・EXG（Opmode 01000・01001・10001）はビット 7〜6 が 00・01・10 で、MULS（111）とは分かれる。NBCD は ea に `an` が無いので LINK の LONG（`0100 1000 0000 1rrr`、mc68020.yaml）と重ならない。NEG の SIZE 11 は MOVE to CCR、NEGX の SIZE 11 は MOVE from SR（mc68000.yaml）、NOT の SIZE 11 は MOVE to SR（p.566、まだ書いていない）と同じビット列だが、`size_bwl` に 11 は無い。OR の Opmode の位置 011・111 は DIVU・DIVS の WORD（p.573）で、`size_bwl` に 11 は無い。OR の向き 1 で ea のモードが 000・001 の形は SBCD・PACK・UNPK（p.573）と同じだが、向き 1 の `modes` に `dn`・`an` は無い。ORI で ea が 111・100 の形は ORI to CCR・ORI to SR（p.561）と同じだが、`modes` に `immediate` は無い。ORI の SIZE 11（`0000 0000 11`）は、`size_bwl` に 11 が無い。MULS と MULU の LONG は、2 ワード目のビット 11 で分かれ、DIVU・DIVS の LONG（1 ワード目 `0100 1100 01`）とは 1 ワード目のビット 6 で分かれる。
- **値の表の `source`**: `size_bwl` を使ったが、今の `source` に、このセッションで読んでいないページがあるので、S02b と同じく変えていない（使うページは行の `source` にある）。

## S09（ORI to CCR、PACK、PEA、ROL・ROR、ROXL・ROXR、RTD、RTR、RTS、SBCD、Scc）

読んだページ: p.90、p.259〜270、p.272〜277、p.561、p.567、p.570、p.571、p.572、p.573、p.576、p.578（PDF のページ番号）

- p.90（表 3-19）は依頼のページに無いが、Scc のページ（p.276）が「refer to Table 3-19」とし、p.276 の表には Encoding が無いので読み足した（S03 の Bcc、S05 の DBcc と同じ）。Scc の行の `source` に入れた。
- p.571 は、依頼の命令の形の一覧のページとして開いたが、このセッションの命令の図は無かった（JSR、JMP、MOVEM、LEA、CHK、ADDQ、SUBQ）。どの行の `source` にも入れていない。PEA の図は p.567 にあった。
- p.271 は依頼のページに無く、読んでいない。
- 命令の形の一覧の図は、ORI to CCR が p.561、PACK・SBCD が p.573、PEA が p.567、ROL, ROR と ROXL, ROXR の REGISTER ROTATE が p.578、MEMORY ROTATE が p.576、RTD・RTR・RTS が p.570、Scc が p.572。どれも命令のページの図と同じビットの並びだった。

書いたもの:

- `instructions/base.yaml`: `ori`（ORI to CCR の 1 行）、`pea`（1 行）、`rol`（3 行。レジスターの即値・レジスター、メモリー）、`ror`（3 行）、`roxl`（3 行）、`roxr`（3 行）、`rtr`（1 行）、`rts`（1 行）、`sbcd`（2 行。R/M = 0・1）、`s{cc}`（1 行）
- `instructions/mc68020.yaml`: `pack`（2 行。R/M = 0・1）
- `instructions/mc68010.yaml`: `rtd`（1 行）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（`size_bwl`、`condition` をそのまま使った。サイズの字は b・w・l だけで、どれも sizes.yaml にある）。書かずに残した命令は無い。

### 食い違いと、気づいたこと

- **ROL, ROR の Assembler Syntax（p.264）**: 2 行目が「ROd # < data > ,Dy ROd < ea > where d is direction, L or R」と、2 つの形が 1 行に続けて印刷されている（S01 の EXG と同じ件）。ROXL, ROXR（p.267）は 3 行に分かれている。図（p.265、p.266）と i/r の文から、ASL, ASR と同じ 3 つの形と読んだ。
- **PACK の 2 ワード目の名前**: p.261 の図は「16-BIT ADJUSTMENT EXTENSION:」、p.573 は「16-BIT EXTENSION: ADJUSTMENT」。字の違いだけで、位置（1 ワード目のすぐ後ろの 16 ビット）は同じ。
- **Scc の表（p.276）**: 表 3-19（p.90）と同じく「CC(HI)」「CS(LO)」と印刷され、別の行に「HI」もある（S00・S05 と同じ件）。16 個は表 3-19 と同じ Mnemonic なので、`condition`（16 個すべて）を使った。
- **脚注「*Can be used with CPU32.」**（p.263、p.266、p.269、p.277）: 範囲外（X4）の話で、値には関係しない。
- **p.90 の表 3-18**: ROXL・ROL・ROXR・ROR の行（Condition Code Computations）があるが、条件コードの話で、表の値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **PACK のサイズ**: Attributes は Unsized（p.260）なので、`size` キーは書いていない。R/M = 1 では、ソースは「two bytes from the source are fetched and concatenated」、行き先は 1 バイトを書く（p.260）ので、`-(Ax)` と `-(Ay)` で減らす量が違うはずだが、`as_mode: predecrement` の欄にオペランドのサイズを持たせる書き方（`ea` の `modes` の項目の `size` に当たるもの）が `register` の欄には無いので、書いていない。オペランドのサイズが要るなら、書式を決めてほしい。
- **PACK の Adjustment**: 「Immediate data word that is added to the source operand.」（p.262）から、続くワードの欄 `{kind: immediate, bits: 16, words: 1}`。Assembler Syntax「# < adjustment >」から `asm` に `#` を付けた。続くワードを読む欄は `adj` だけ（`predecrement` は続くワードを読まない）なので、`reads` は書いていない。
- **PACK の access**: R/M = 0 の Dy は「Bits 11 – 8 and 3 – 0 ... placed in bits 7 – 0 of the destination register. The remainder of the destination register is unaffected.」（p.260）なので `rw`、Dx は `r`。R/M = 1 の行き先は、ソースから作ったバイトを書くだけ（p.260）なので `w`、ソースは `r`。SBCD の R/M = 1 の行き先は、Destination10 – Source10 – X → Destination（p.274）で読んで書くので `rw`。
- **PACK・SBCD の欄の名前**: 図の「REGISTER Dy/Ay」「REGISTER Dx/Ax」から `dy`・`dx` とした（ABCD は図の Rx・Ry から `rx`・`ry`）。`asm` の並びは Assembler Syntax のとおり、ソース（Dx/Ax）、行き先（Dy/Ay）。
- **RTD**: ブロックは、見出しの CPU が MC68010, MC68020, MC68030, MC68040, CPU32（p.270）で MC68000 が無いので、BKPT（S04）・MOVE from CCR（S07）と同じく `mc68010` に置いた。modeled-scope.md の I2（表 A-8）に入ると読んだが、表 A-8 のページは読んでいない。変位は SP に足す数（p.270）で、PC からの飛び先ではないので、LINK（S06）と同じく `signed`（16 ビット、1 ワード）にした。`flow: return`。
- **RTR・RTS の flow**: どちらも (SP) → PC（p.272、p.273）なので `return`。Unsized なので `size` キーは書いていない。
- **PEA**: LEA と同じく、ea は `addr`、`size: l`（p.263「Size = (Long)」）、`asm` に字は付けていない。`flow: next`。
- **ROL・ROR・ROXL・ROXR**: ASL, ASR・LSL, LSR と同じ分け方（dr と i/r を固定のビット、即値の count は `zero_means: 8`、MEMORY ROTATE は `size: w` で `asm` に字なし）。
- **Scc の access**: Operation「Then 1s → Destination Else 0s → Destination」（p.276）から `w`。
- **重なり**（テストは走らせていない）: ROL, ROR・ROXL, ROXR のレジスターの形は、ビット 4〜3（11・10）で ASL, ASR（00）・LSL, LSR（01）と分かれ、MEMORY ROTATE はビット 11〜9（011・010）で ASL, ASR（000）・LSL, LSR（001）の MEMORY SHIFT と分かれる。SIZE の 11 は `size_bwl` に無いので、レジスターの形と MEMORY ROTATE は重ならない。Scc は ea のモードが 001 で DBcc と、111・010〜100 で TRAPcc（p.572、まだ書いていない）と同じビット列だが、`modes` に `an`・`pc_displacement`・`pc_index`・`immediate` は無い。PEA は ea が Dn で SWAP（p.567、まだ書いていない）、An で BKPT と同じビット列だが、`modes` に `dn`・`an` は無い。PACK・SBCD は OR の向き 1（Word・Byte）で ea のモードが 000・001 の形と同じだが、OR の向き 1 の `modes` に `dn`・`an` は無い。ORI to CCR は ORI で ea が 111・100 の形と同じだが、ORI の `modes` に `immediate` は無い。RTD・RTR・RTS は p.570 の STOP・RTE・TRAPV（まだ書いていない）と下位のビットで分かれる。
- **値の表の `source`**: `size_bwl` は、今の `source` に、このセッションで読んでいないページがあるので、S02b と同じく変えていない。`condition` の `source`（[90]）は、このセッションで読んだページだけだが、値を足していないので変えていない。

## S10（SUB、SUBA、SUBI、SUBQ、SUBX、SWAP、TAS、TRAP、TRAPcc、TRAPV、TST）

読んだページ: p.90、p.278〜297、p.562、p.567、p.568、p.569、p.570、p.571、p.572、p.574（PDF のページ番号）

- p.90（表 3-19）は依頼のページに無いが、TRAPcc のページ（p.293）が「refer to Table 3-19」とし、p.293 の表には Encoding が無いので読み足した（S03 の Bcc、S05 の DBcc、S09 の Scc と同じ）。TRAPcc の行の `source` に入れた。
- 命令の形の一覧の図は、SUB・SUBA・SUBX が p.574、SUBI が p.562、SUBQ が p.571、SWAP が p.567、TAS・TST が p.568、TRAP が p.569、TRAPV が p.570、TRAPcc が p.572。どれも命令のページの図と同じビットの並びだった。依頼の 8 章のページは、どれもいずれかの行の `source` に入っている。

書いたもの:

- `instructions/base.yaml`: `sub`（2 行。Opmode のビット 8 = 0・1）、`suba`（1 行）、`subi`（1 行）、`subq`（1 行）、`subx`（2 行。R/M = 0・1）、`swap`（1 行）、`tas`（1 行）、`trap`（1 行）、`trapv`（1 行）、`tst`（1 行）
- `instructions/mc68020.yaml`: `trap{cc}`（3 行。Opmode 010・011・100）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（`size_bwl`、`size_wl_opmode`、`condition` をそのまま使った。サイズの字は b・w・l だけで、どれも sizes.yaml にある）。書かずに残した命令は無い。

### 食い違いと、気づいたこと

- **SUBI の Byte の即値**: ADDI・ANDI（S02・S02b）と違い、p.283 の図も p.562 の図も、2 ワード目の「16-BIT WORD DATA」と「8-BIT BYTE DATA」の境がビット 8 と 7 の間（1 ワード目の SIZE の左の境と同じ位置）で、p.284 の文「the low-order byte of the immediate word」と合う。食い違いは無い。字の位置と罫線から読んだもので、画像を拡大して確かめたわけではない。
- **SUBQ の An**: ADDQ（S02）と違い、p.286 の表の An に「*」の印があり、脚注「*Word and long only.」と、p.285 の文「Only word and long operations can be used with address registers」が合う。`{mode: an, when: {size: [w, l]}}` で書いた。
- **SUB の An（p.279）**: 「An*」と脚注「*For byte-sized operation, address register direct is not allowed.」で、印も合う。ADD と同じく `{mode: an, when: {size: [w, l]}}`。
- **TRAPcc の表（p.293）**: 表 3-19（p.90）と同じく「CC(HI)」「CS(LO)」と印刷され、別の行に「HI」もある（S00・S05・S09 と同じ件）。p.293 の表には T と F もあり、16 個は表 3-19 と同じ Mnemonic なので、`condition`（16 個すべて）を使った。
- **TST の脚注の字（p.297）**: 「**PC relative addressing modes do not apply to MC68000, MC680008, or MC68010.」と、MC680008 と印刷されている（CMPI の p.184 と同じ字の誤りに見える。S05）。読んだとおりに書き留める。
- 脚注「*Can be used with CPU32.」（p.280、p.282、p.284、p.291）、「**Can be used with CPU32.」（p.279、p.286）、「***Can be used with CPU32.」（p.297）は、範囲外（X4）の話で、値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **TST の An と #<data> の脚注**: 両方に「*」が付き、脚注は「*MC68020, MC68030, MC68040, and CPU32. Address register direct allowed only for word and long.」。前半の CPU の制限は両方に当て（`block: mc68020`）、後半の「Address register direct」の制限は An にだけ当てた（`{mode: an, when: {size: [w, l]}, block: mc68020}`、`{mode: immediate, block: mc68020}`）。脚注の後半を #<data> にも当てる読み方（#<data> も Word と Long だけ）もありえるので、確かめてほしい。
- **`when` と `block` を 1 つのモードの項目に一緒に書くこと**: table-format.md は「`size` は `when` や `block` と一緒に書けます」と書くが、`when` と `block` の 2 つを一緒に書けるとは明に書いていない。TST の An で両方を書いた。書けない読み方なら、書式を決めてほしい。
- **TST の PC のモード**: CMPI（S05）と同じく、脚注「**」から `pc_displacement`・`pc_index` を `block: mc68020` にした。68020 以降の PC の 3 行（(bd,PC,Xn) など）も同じ `pc_index`。
- **TRAPcc の行の分け方**: Opmode（p.294）010・011・100 で、続くワードの数と Assembler Syntax（p.293「TRAPcc」「TRAPcc.W # < data >」「TRAPcc.L # < data >」）が変わるので、値ごとに固定のビットにして 3 行にした。ほかの Opmode の値は未定義。即値は `{kind: immediate, bits: 16, words: 1}` と `{kind: immediate, bits: 32, words: 2}`（p.293「placed in the next word(s) following the operation word」）。.W・.L の行には `size: w`・`size: l` を書き、`asm` に Assembler Syntax の字を付けた。100 の行は「Unsized」（p.293）なので `size` キーを書いていない。
- **TRAPcc のブロック**: 見出しの CPU が MC68020, MC68030, MC68040, CPU32（p.293）なので、CHK2・CMP2（S05）と同じく `mc68020` に置いた。
- **flow**: TRAP は「Causes a TRAP # < vector > exception」（p.292）で `trap`。TRAPcc・TRAPV は、条件が真なら例外（vector 7）、偽なら次の命令（p.293、p.295）で、table-format.md の架空の例（`zt{cc}`）に合わせて `trap` にした。CHK・CHK2（S05）は、範囲の外なら例外になるが `next` としていて、扱いが揃っていない。揃えるかどうかは決めてほしい。
- **TRAP の vector**: 4 ビットの欄の値そのまま（`unsigned`、p.292「The range of vector values is 0 – 15」）。Assembler Syntax「TRAP # < vector >」から `trap #{vector}`（BKPT と同じ書き方）。ベクター番号が vector + 32 になること（p.292）は、表には書いていない。
- **サイズの字が名前に無い命令**: SWAP（Size = (Word)、p.289）、TAS（Size = (Byte)、p.290）は、ABCD と同じく `size` キーを書き、`asm` に字を付けなかった。TRAP・TRAPV は Unsized なので `size` キーを書いていない。SUB・SUBA・SUBI・SUBQ・SUBX・TST は Size の欄でサイズが変わるので、ADD などと同じく `.{size}` を付けた。
- **access**: SUB は ADD と同じ（向き 0 の ea は `r`・Dn は `rw`、向き 1 の Dn は `r`・ea は `rw`）。SUBA の ea は `r`、An は `rw`。SUBI・SUBQ の ea は `rw`。SUBX の R/M = 1 は ADDX（S02b）と同じく `as_mode: predecrement` で、ソースは `r`、行き先は `rw`。SWAP の Dn は `rw`。TAS は「1 → Bit 7 of Destination」（p.290）で `rw`。TST は「Destination Tested → Condition Codes」（p.296）で `r`。
- **SUBX の欄の名前**: 図（p.288・p.574）の「REGISTER Dy/Ay」「REGISTER Dx/Ax」から `dy`・`dx` とした（PACK・SBCD と同じ）。`asm` は Assembler Syntax（p.287）の並び（ソースの Dx/Ax、行き先の Dy/Ay）。
- **読む順**: SUBI は ADDI と同じく `reads: [data, ea]`（p.284「Data immediately following the instruction.」、p.283・p.562 の図で即値が 1 ワード目のすぐ下）。
- **重なり**（テストは走らせていない）: SUB の向き 0・1 と SUBA は、ビット 7〜6 の 11 が `size_bwl` に無いので分かれる。SUBX（`1001 rrr 1 ss 00 m rrr`）は SUB の向き 1 で ea のモードが 000・001 の形と同じビット列だが、SUB の向き 1 の `modes` に `dn`・`an` は無い。SUBI の SIZE 11（`0000 0100 11`）は CHK2・CMP2 の Word と同じ 1 ワード目だが、`size_bwl` に 11 は無い。SUBQ の SIZE 11 は Scc・DBcc・TRAPcc の位置だが、`size_bwl` に 11 は無い。TRAPcc は Scc で ea が 111・010〜100 の形と同じビット列だが、Scc の `modes` に `pc_displacement`・`pc_index`・`immediate` は無い。SWAP は PEA で ea が Dn の形と同じだが、PEA の `modes` に `dn` は無い。TAS で ea が 111・100 の形は ILLEGAL と同じだが、TAS の `modes` に `immediate` は無い。TST の SIZE 11 は TAS・ILLEGAL の位置だが、`size_bwl` に 11 は無い。TRAP（`0100 1110 0100 vvvv`）は LINK の WORD（`0100 1110 0101 0rrr`）・UNLK（`0100 1110 0101 1rrr`）とビット 4 で分かれる。TRAPV は RTD・RTS・RTR・STOP・RTE・NOP・RESET と下位のビットで分かれる。
- **値の表の `source`**: `size_bwl`・`size_wl_opmode` は、今の `source` に、このセッションで読んでいないページがあるので、S02b と同じく変えていない（使うページは行の `source` にある）。`condition` は値を足していないので変えていない。

## S11（UNLK、UNPK）

読んだページ: p.298〜302、p.569、p.573（PDF のページ番号）

- p.302 は、ヘッダーとフッター（4-198）だけの白紙だった。読んだので、UNPK の行の `source` に入れた。

書いたもの:

- `instructions/base.yaml`: `unlk`（1 行）
- `instructions/mc68020.yaml`: `unpk`（1 行。R/M = 0 だけ）

値の表・サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（どちらの行も値の表を引く欄を使っていない。サイズの字も使っていない）。

### 書かずに残したもの

- **UNPK の R/M = 1（memory to memory）の行**: 名前が食い違う。
  - p.299 の Assembler Syntax（文）: 1 行目が「UNPACK – (Ax), – (Ay),# < adjustment >」、2 行目が「UNPK Dx,Dy,# < adjustment >」。R/M = 1 の形の名前だけが「UNPACK」と印刷されている。
  - p.573（命令の形の一覧）: 図の名前は「UNPK」で、R/M のビットを含む 1 つの図。
  - 命令のページの中の図（p.300）、Description・Instruction Fields の文（p.299〜301）には、名前が出てこない。モードの表と脚注は無い。
  - BRIEF.md の決まりで出典を数えると、R/M = 1 の名前は「UNPACK」が文の 1 つ、「UNPK」が命令の形の一覧の図の 1 つで、同じ数なので決めずに残した。
  - ページの見出し（p.299〜301 の「UNPK」）は、BRIEF.md の 4 つの出典（図・文・モードの表・脚注）に入らないので数えていない。見出しを出典に数えるなら「UNPK」が 2 つで、`unpk` で書くことになる。また、同じ文の中で R/M = 0 の形が「UNPK」なので、文の中でも食い違っている。どう数えるか決めてほしい。
  - 名前のほかの値は決まっている: 1 ワード目 `1000 dy:3 11000 1 dx:3`、Dx/Ax・Dy/Ay は「an address register in the predecrement addressing mode」（p.301）なので PACK の R/M = 1 と同じく `as_mode: predecrement`、ソースは 1 バイトを読み（p.300「extracts two binary-coded decimal digits from a byte at the source address」）`access: r`、行き先は 2 バイトを書く（p.300「writes the two bytes to the destination address」）`access: w`、`adj` は `{kind: immediate, bits: 16, words: 1}`。

### 食い違いと、気づいたこと

- **UNLK**: 図（p.298、p.569）は同じ並び（`0100 1110 0101 1 rrr`）。食い違いは無い。
- **UNPK の 1 ワード目**: 図（p.300、p.573）は同じ並び（`1000 rrr 11000 m rrr`、2 ワード目は 16-BIT EXTENSION: ADJUSTMENT）。食い違いは無い。
- **UNPK の Register Dx/Ax field の文（p.301）**: 「Specifies the data register.」と書いたあとに「If R/M = 1, specifies an address register」と続く。Dy/Ay は「Specifies the destination register.」。値には関係しない。
- **UNPK の p.299 の図（Source）**: Dx のビット 15〜8 が「u」（変わらない、の意味と読める字の説明はページに無い）、Destination の Dy のビット 15〜12・7〜4 が「v」「w」。文は「The high word of the destination register is unaffected.」とだけ書く。表の値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **UNLK**: Operation「An → SP; (SP) → An; SP + 4 → SP」（p.298）で An を読んで書くので `access: rw`。Unsized（p.298）なので `size` キーは書いていない（LINK は Word・Long の形があるので `size` を書いている）。`flow: next`。
- **UNPK のブロック**: 見出しの CPU が MC68020, MC68030, MC68040（p.299〜301）なので、PACK（S09）と同じく `mc68020`。
- **UNPK の R/M = 0 の Dy の access**: 「The high word of the destination register is unaffected.」（p.299）で、下位のワードだけ書くので、PACK の R/M = 0 と同じく `rw`。Dx は `r`。
- **UNPK の欄の名前と asm**: 図の「REGISTER Dy/Ay」「REGISTER Dx/Ax」から `dy`・`dx`（PACK・SBCD と同じ）。`asm` は Assembler Syntax「UNPK Dx,Dy,# < adjustment >」から `unpk {dx},{dy},#{adj}`。
- **重なり**（テストは走らせていない）: UNPK（`1000 rrr 11000 m rrr`）は OR の向き 1・Long（`1000 rrr 1 10 ea`）で ea のモードが 000・001 の形と同じビット列だが、OR の向き 1 の `modes` に `dn`・`an` は無い。DIVS の WORD（`1000 rrr 111 ea`）とはビット 6 で分かれる。UNLK（`0100 1110 0101 1rrr`）は LINK の WORD（`0101 0rrr`）とビット 3 で、MOVE USP（`0100 1110 0110 drrr`、p.569）とビット 5〜4 で分かれる。

## S12（ANDI to SR、EORI to SR、FRESTORE、FSAVE、MOVE from SR、MOVE to SR、MOVE USP、MOVEC、MOVES、ORI to SR）

読んだページ: p.456、p.464〜481、p.561、p.563、p.564、p.565、p.566、p.569、p.570、p.593、p.594（PDF のページ番号）

- 命令の形の一覧の図は、ANDI to SR・ORI to SR が p.561、EORI to SR が p.563、MOVES が p.564、MOVE from SR が p.565、MOVE to SR が p.566、MOVE USP が p.569、MOVEC が p.570、FSAVE が p.593、FRESTORE が p.594。どれも命令のページの図と同じビットの並びだった。依頼の 8 章のページは、どれもいずれかの行の `source` に入っている。

書いたもの:

- `instructions/base.yaml`: `andi`（ANDI to SR の 1 行）、`eori`（EORI to SR の 1 行）、`move`（MOVE to SR の 1 行、MOVE USP の 2 行。dr = 0・1）、`ori`（ORI to SR の 1 行）
- `instructions/mc68010.yaml`: `move`（MOVE from SR の 1 行）、`movec`（2 行。dr = 0・1。68010 からの制御レジスター）、`moves`（2 行。dr = 0・1）
- `instructions/mc68020.yaml`: `movec`（2 行。dr = 0・1。68020/68030 で加わった制御レジスター）
- `instructions/fpu.yaml`（新しいファイル）: `frestore`（1 行）、`fsave`（1 行）
- `encodings.yaml`: `control_register_mc68010`（000 sfc、001 dfc、800 usp、801 vbr。p.477）、`control_register_mc68020`（002 cacr、802 caar、803 msp、804 isp。p.477）を足した

サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（サイズの字は b・w・l だけで、どれも sizes.yaml にある）。書かずに残した命令は無い。

### 食い違いと、気づいたこと

- **ANDI to SR の図のビット番号（p.456）**: 図の上のビット番号の左端が「15」ではなく「5」と印刷されている（左が欠けている）。図の欄は 16 個あり、p.561 の図とも同じ並びなので、値には関係しない。
- **Operation の字**: ANDI to SR（p.456）は ∧ が「L」、ORI to SR（p.481）は ∨ が「V」に見える字で印刷されている（S02 の AND、S08 の OR と同じ件）。値には関係しない。
- **ORI to SR の 2 ワード目の名前（p.481）**: 「16—BIT WORD DATA」と、ハイフンがダッシュで印刷されている。p.561 は「16-BIT WORD DATA」。字の違いだけ。
- **MOVE from SR の図の欄の名前（p.565）**: 「SOURCE」（S07 と同じ件）。p.471 の図は「EFFECTIVE ADDRESS」、p.472 の文は「Specifies the destination location」なので、行き先として書いた。
- **MOVEC の A/D field（p.476）**: 「1—Address Rregister」と、字が誤って印刷されている。値には関係しない。
- **MOVEC の表（p.477）の「MC68EC040 only」の 006・007**: 「Data Access Control Register 0 (DACR1)」「Data Access Control Register 1 (DACR1)」と、略称が両方 DACR1 になっている。68040 は範囲外（X3）で書いていないので、値には関係しない。
- **MOVES の NOTE（p.480）**: 例が「MOVES.x An,(An) +」「MOVES.x An,D(An)」と印刷されている。後の「D(An)」は、続く文の「incremented or decremented value of An」から -(An) のことと見えるが、読んだとおりに書き留める。また「OinstructionO」と字が化けている所が 2 つある。どちらも値には関係しない（下の「書き方で選んだこと」も参照）。
- **FSAVE・FRESTORE の BUSY のフレームの大きさ（p.466、p.469）**: どちらも「96 ($60) bytes long in the MC68040」。modeled-scope.md の E4 の件（正誤表は当てない）。68040 の話で、命令の符号にも関係しない。
- 脚注「*Available for the CPU32.」（p.472、p.474、p.479）は、範囲外（X4）の話で、値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **ANDI・EORI・ORI to SR の 16 ビットの即値**: ANDI to CCR などの CCR の形（S02・S06・S09）は、2 ワード目の上位 8 ビットが固定なので `words` の 2 ワード目に書いていた。SR の形の 2 ワード目は全部が 16-BIT WORD DATA で固定のビットが無いので、table-format.md「オペランドのための拡張ワード（即値 ...）は、`words` に書きません」に従い、続くワードの欄 `{kind: immediate, bits: 16, words: 1}` にした。CCR の形と書き方が揃っていないので、揃えるかどうかは決めてほしい。名前は CCR の形と同じく `andi`・`eori`・`ori`、Assembler Syntax に字が無いので `size: w` を書き、`asm` に字を付けていない。
- **特権命令の flow**: この 10 の命令は、どれも Operation が「If Supervisor State Then ... Else TRAP」（FRESTORE・FSAVE は ELSE TRAP）。table-format.md の「命令の働きがほかにあり、その検査の結果として例外になりうるもの」に当たると読み、すべて `next` にした。
- **ブロックの名前 `fpu`**: FRESTORE・FSAVE を置くため、table-format.md のファイルの表に挙がっている名前を使った（例は架空とされているが、ブロックの名前の例として「`base`、`fpu` など」とある）。modeled-scope.md の I3（表 A-12）に入ると読んだが、表 A-12 のページ（p.626〜627）は読んでいない。範囲を確かめてほしい。
- **FRESTORE・FSAVE の COPROCESSOR ID**: 図で欄なので、table-format.md の例（`zfabs`）と同じく `{kind: unsigned}` の欄 `cpid` にした。ID 1 だけを受け付けるかどうかは、modeled-scope.md のとおりコアが決めると読んだ。`asm` には出していない。
- **FRESTORE・FSAVE の access**: FRESTORE はステートフレームを読む（p.465）ので `r`、FSAVE は書く（p.468）ので `w`。フレームの大きさが format word で決まる（4〜216 バイト）ことは、表には書いていない。Unsized なので `size` キーは書いていない。
- **MOVE from SR の 2 つの行**: MC68000・MC68008 の行（S07、`mc68000`、p.229）と、このセッションの MC68010 以降の行（`mc68010`、p.471〜472）は、同じビット列・同じモードで、ブロックだけが違う。`mc68000` と `mc68010` のブロックが同じコアに並ぶと重なる。コアのブロックの並べ方で確かめてほしい。
- **MOVEC の制御レジスターの値の表**: p.477 の表は、見出しの行で CPU が分かれている。値の表は CPU で分けられないので、「MC68010/MC68020/MC68030/MC68040/CPU32」の 4 つを `control_register_mc68010`、「MC68020/MC68030/MC68040」の 4 つを `control_register_mc68020` に分け、MOVEC の行を `mc68010`（2 行）と `mc68020`（2 行）のブロックに分けた。2 つの値の表に同じ値は無いので、同じコアに並んでも行は重ならない。
  - 「MC68040/MC68LC040」と「MC68EC040 only」の見出しの値（003〜007、805〜807）は、68040 が範囲外（X3）なので書いていない。core_68030 でこれらの値のワードは未定義になる（表の脚注 1「Any other code causes an illegal instruction exception」とも合う）。X3 は CINV・CPUSH・MOVE16 などの命令を挙げていて、MOVEC の制御レジスターの値を名指ししてはいないので、範囲の読み方を確かめてほしい。
  - CAAR（802）は脚注 2「For the MC68020 and MC68030 only.」。68040 を範囲に入れるときは、`mc68020` から分ける必要がある。
  - 字は、表の括弧の中の略称を小文字にした（`sfc`、`dfc`、`usp`、`vbr`、`cacr`、`caar`、`msp`、`isp`）。Hex の 3 桁を 12 ビットに直してキーにした。
- **MOVEC・MOVES の A/D**: p.476・p.479 の A/D field は 0 Data Register、1 Address Register で、S05 で書いた `register_kind`（0 d、1 a）と同じ値なので、それで引いた。値の表の `source` には足していない（同じ値の表を使うだけなので）。
- **MOVEC の access**: dr = 0（Rc → Rn）は Rn が `w`、dr = 1（Rn → Rc）は Rn が `r`。「This is always a 32-bit transfer」（p.476）から `size: l`、Assembler Syntax に字が無いので `asm` に字を付けていない。
- **MOVES の dr = 0 の Rn の access**: p.478「If the destination is a data register, the source operand replaces the corresponding low-order bits of that data register ... If the destination is an address register, the source operand is sign-extended to 32 bits」。データレジスターは下位のビットだけを書く（`rw`）、アドレスレジスターは全部を書く（`w`）で、A/D で変わる。access は欄に 1 つしか書けないので、データレジスターに合わせて `rw` にした。A/D を固定のビットにして行を分けるべきなら直してほしい。dr = 1 は Rn が `r`、ea が `w`。dr = 0 の ea は `r`。
- **MOVES の NOTE（p.480）**: 同じアドレスレジスターを Rn とモードの両方に使うと「The value stored is undefined」。命令として未定義（例外）とは書いていないので、`equal_fields` などで分けず、行の `note` に書いただけにした。
- **MOVES の名前の後ろのサイズ**: Assembler Syntax（p.478）には字が無いが、Size の欄でサイズが変わるので、ADD などと同じく `moves.{size}`。p.480 の NOTE の例も「MOVES.x」「MOVES.L」と字を付けている。
- **MOVE USP**: dr を固定のビットにして 2 行（`move {reg},usp` の Rn が `r`、`move usp,{reg}` の Rn が `w`）。Size = (Long)（p.475）から `size: l`、`asm` に字なし。
- **MOVE to SR**: MOVE to CCR（S07）と同じく、モードは p.474 の表のとおり（#<data> と PC の行も使える）。PC の行に CPU の制限の脚注は無いので、`block` は付けていない。
- **重なり**（テストは走らせていない）: ANDI・EORI・ORI to SR は、ANDI・EORI・ORI で SIZE が 01、ea が 111・100 の形と同じビット列だが、それらの `modes` に `immediate` は無い。MOVE to SR（`0100 0110 11`）は NOT の SIZE 11 の位置で、`size_bwl` に 11 は無い。MOVE USP（`0100 1110 0110 drrr`）は UNLK・LINK.W とビット 5〜4 で、MOVEC（`0100 1110 0111 101d`）は RTD・RTR・RTS・TRAPV・STOP・RTE・NOP・RESET と下位のビットで分かれる。MOVES の SIZE 11（`0000 1110 11`）は CAS の Long と同じ 1 ワード目だが、`size_bwl` に 11 は無い。FRESTORE・FSAVE（`1111 iii 101`・`1111 iii 100`）は、`fpu` のほかの行がまだ無いので、重なりは調べていない（p.593〜594 で、FScc・FBcc・FDBcc・FTRAPcc はビット 8〜6 が 001・01x で分かれる）。
- **値の表の `source`**: MOVES は `size_bwl` を、MOVEC・MOVES は `register_kind` を使ったが、使うだけなので S02b と同じく変えていない（使うページは行の `source` にある）。

## S13（PMOVE、RESET、RTE、STOP）

読んだページ: p.501〜504、p.537〜540、p.569、p.570、p.578、p.579、p.580、p.581（PDF のページ番号）

- 命令の形の一覧の図は、PMOVE の「MC68030 ONLY, TT REGISTERS」が p.579、「MC68030 ONLY, SRP, CRP, AND TC REGISTERS」と「MC68030 ONLY, MMUSR」が p.580、RESET が p.569、RTE・STOP が p.570。どれも命令のページの図と同じビットの並びだった。
- p.578 と p.581 は、依頼の命令の形の一覧のページとして開いたが、PMOVE の図は範囲外の形だけだった（p.578 は「MC68EC030, ACX REGISTERS」で X5、p.581 は「MC68851, TO/FROM PSR AND PCSR REGISTERS」「MC68851, TO/FROM BADX AND BACX REGISTERS」で X2）。どの行の `source` にも入れていない。p.580 の「MC68851, TO/FROM TC, CRP, ...」（X2）と「MC68EC030, ACUSR」（X5）も書いていない。
- p.540 は、ヘッダーとフッター（6-86）だけの白紙だった。読んだので、STOP の行の `source` に入れた（S11 の p.302 と同じ）。

書いたもの:

- `instructions/mmu030.yaml`: `pmove`・`pmovefd`（SRP・CRP・TC の形 3 行、MMU status register の形 2 行、TT の形 3 行。計 8 行）
- `instructions/base.yaml`: `reset`（1 行）、`rte`（1 行）、`stop`（1 行）
- `encodings.yaml`: `mmu_register_030`（000 tc、010 srp、011 crp。p.501〜503）、`mmu_tt_register_030`（010 tt0、011 tt1。p.501、p.504）を足した

サイズの表・ワードの型・モードの表・規則の表には、足したものは無い（下の「Quad」を参照）。命令を丸ごと書かずに残したものは無いが、PMOVE の一部のワード（下）は書いていない。

### 書かずに残したもの

- **PMOVE で R/W = 1（MMU のレジスター → メモリー）かつ FD = 1 のワード**（SRP・CRP・TC の形と TT の形）: p.501 の Assembler Syntax は、PMOVEFD を「PMOVEFD < ea > ,MRn」（メモリー → レジスター）の形だけで書く。FD field（p.503、p.504）の値の意味は「Disables flushing of the address translation cache on writes to memeory management unit registers」で、レジスターに書かない R/W = 1 のときの名前もオペランドの並びも、読んだページに無い。名前が決められないので書いていない（今の表では未定義になる）。
  - modeled-scope.md D4 は「PRM がその欄の値を定めていない欄」の話で、FD は値（0・1）の意味が定められているので、D4 に当てて `reserved` にしたのではない。結果は同じく R/W = 1 では FD = 0 だけを受け付けるが、そう決めてよいか確かめてほしい。

### 食い違いと、気づいたこと

- **PMOVE の TT の形の R/W field の文（p.504）**: 「0—Memory to MMU status register. 1—MMU status register to memory.」と、MMU status register の形（p.503）と同じ字で印刷されている。p.504 は TT のページで、P-Register field は「Specifies the transparent translation register.」。向き（0 がメモリーからレジスター、1 がレジスターからメモリー）は SRP・CRP・TC の形（p.503 の上）とも同じなので、レジスターの名前だけの写しの誤りと読み、向きはそのとおりに書いた。
- **字の誤り**: p.503 は「memeory」「Memeory」（R/W field、FD field）、p.501 は「takes an memory management unit configuration error exception」。値には関係しない。
- **FD field の文の違い**: p.503 は「1—Address translation cache is not flushed.」、p.504 は「1—Address translation cache does not flush.」。字の違いだけ。
- **MMU status register の字**: p.501〜503 の文は「MMU status register」とだけ書き、略称は p.580 の図の見出し「MC68030 ONLY, MMUSR」にだけある。そこから `mmusr` と書いた。p.503 の NOTE は MC68851 の書き方（PMMU status register）の話。
- **TC・SRP・CRP の字**: p.502 の図の見出し「SRP, CRP, and TC Registers」の略称と、p.503 の P-Register field の名前（000 Translation Control Register、010 Supervisor Root Pointer、011 CPU Root Pointer）を、名前の頭文字で結びつけた。どの略称がどの名前かを 1 か所で書いた所は、読んだページに無い。TT0・TT1 は p.501「transparent translation registers (TT0 and TT1)」と p.504 の「010—Transparent Translation Register 0」「011—Transparent Translation Register 1」から。
- **使えるモード**: p.502 の表（SRP・CRP・TC の形）は (An)、(d16,An)、(d8,An,Xn)、(bd,An,Xn)、メモリー間接の 2 行、(xxx).W、(xxx).L が使え、ほかは「—」。文「Only control alterable addressing modes can be used as in the following table」と合う（表 2-4 は読んでいないので、control alterable の中身とは突き合わせていない）。MMU status register（p.503）と TT（p.504）の形は「Control alterable addressing modes shown for supervisor root pointer register apply.」で、同じ表を使った。そのため、この 2 つの形の行の `source` にも p.502 を入れた。
- RESET（p.537・p.569）、RTE（p.538・p.570）、STOP（p.539・p.570）の図は、命令のページと命令の形の一覧で同じ。p.537 の Description の「512 (124 for MC68000, ...) clock periods」は、表の値には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- **PMOVE の行の分け方**: R/W（オペランドの並びが変わる）と FD（名前が PMOVE と PMOVEFD で変わる）を固定のビットにして行を分けた。P-Register は値の表で引いた字をオペランドとして出す（MOVEC の制御レジスターと同じ書き方）。図の形ごと（SRP・CRP・TC、MMU status register、TT）にビット 15〜13 が違う（010、011、000）ので、形ごとに行を分けた。MMU status register の形は P-Register の欄が無く（ビット 12〜10 は 000）、FD の位置も 0 なので、`asm` に `mmusr` を字で書いた。
- **PMOVE の `asm`**: Assembler Syntax（p.501）の「PMOVE MRn, < ea >」「PMOVE < ea > ,MRn」「PMOVEFD < ea > ,MRn」から、`pmove {preg},{ea}`、`pmove {ea},{preg}`、`pmovefd {ea},{preg}`。名前にサイズの字は付けていない（Assembler Syntax に字が無い）。
- **PMOVE のサイズと Quad**: p.501 の Attributes は「Size = (Word, Long, Quad)」、Description は SRP・CRP が quad-word（8 byte）、TC と TT0・TT1 が long-word、MMU status register が word。TT の形の行に `size: l`、MMU status register の形の行に `size: w` を書いた。SRP・CRP・TC の形は P-Register の値でサイズが変わり（TC は Long、SRP・CRP は Quad）、Quad に当たるサイズの字が読んだページに無い（「Quad」の語だけで、`.Q` のような字は無い）ので、sizes.yaml に字を足さず、行の `size` キーも書いていない（S00 の浮動小数点の 4 つと同じ扱い）。使えるモードに即値が無いので、読むワードの数には影響しない。オペランドのサイズを持たせるなら、字を決めたうえで、P-Register を固定のビットにして TC と SRP・CRP の行を分けることになる。
- **PMOVE の ea の access**: R/W = 0（メモリー → レジスター）は `r`、R/W = 1（レジスター → メモリー）は `w`。Description「Moves the contents of the source effective address to the specified memory management unit register or moves the contents of the memory management unit register to the destination effective address」（p.501）による。
- **特権命令の flow**: PMOVE（Operation「If Supervisor State Then ...」）と RESET（「... Else TRAP」、Description「execution continues with the next instruction」）は、S12 と同じく `next`。RTE は (SP) → PC で、RTS・RTR と同じく `return`。
- **STOP の flow**: Description（p.539）は「advances the program counter to point to the next instruction, and stops the fetching and executing of instructions」で、トレース・割り込み・リセットの例外で再開する。例外を起こすことが命令の働きではなく、PC は次の命令を指すので `next` にした。止まることを表す種類は書式に無い。`trap` などにすべきなら直してほしい。
- **STOP の即値**: 図（p.539、p.570）で 2 ワード目は全体が IMMEDIATE DATA で固定のビットが無いので、ANDI to SR など（S12）と同じく続くワードの欄 `{kind: immediate, bits: 16, words: 1}`。Attributes は「Unsized」なので、`size` キーは書かず、幅は図から決めた。`asm` は「STOP # < data >」から `stop #{data}`。
- **重なり**（テストは走らせていない）: RESET（`0100 1110 0111 0000`）、STOP（`... 0010`）、RTE（`... 0011`）は、NOP（`0001`）、RTD（`0100`）、RTS（`0101`）、TRAPV（`0110`）、RTR（`0111`）、MOVEC（`101d`）と下位のビットで分かれる。PMOVE の 2 ワード目のビット 15〜13（000・010・011）は、PFLUSH・PLOAD（001）と PTEST（100。まだ書いていない）と分かれる。TT の形と SRP・CRP・TC の形は、P-Register の値の表が 010・011 で重なるが、ビット 14 で分かれる。

## S00d（モード: モードの形の欄の address）

読んだページ: p.42〜71、p.109（PDF のページ番号）

- p.109 は、変える `absolute_l` の `source` にあるので読み足した。

書いたもの: `modes.yaml` の次の 4 つの欄に `address: true` を足した。`source` は変えていない（どれも、このセッションで読んだページだけ）。命令の行は書いていない。書かずに残したものは無い。

- **absolute_w の `addr`**（signed、16 ビット）: 2.2.16（p.59）「the address of the operand is in the extension word. The 16-bit address is sign-extended to 32 bits before it is used.」、GENERATION「EA GIVEN」。
- **absolute_l の `addr`**（unsigned、32 ビット）: 2.2.17（p.59）「the operand's address occupies the two extension words」、GENERATION「EA GIVEN」。
- **an_index の `({bd})` の形の `bd`**（BS = 1、IS = 1、I/IS = 000）: 2.5.1 の表（p.65）で BR = S、Xn = S、bd = A の組は「Absolute Addressing Mode」。2.5（p.63）「When an element is suppressed, it has an effective value of zero」から、実効アドレスは bd（符号拡張、p.51）そのもの。
- **pc_index の `({bd},zpc)` の形の `bd`**（BS = 1、IS = 1、I/IS = 000）: 上と同じ組（BR は ZPC で抑止、p.56）。p.65 の表で「Absolute Addressing Mode」。

### 書かなかった欄（address に当たらないと読んだもの）

- **メモリー間接の形の `bd`**（BS = 1 で、IS と I/IS が間接のもの）: 2.5.2 の表（p.66〜68）は、BR = S、bd = A の組の「IMP Addressing Mode」を「Absolute Addressing Mode」としているが、bd が表すのは中間のポインター（IMP）のアドレスで、オペランドのアドレスは IMP の中身に Xn や od を足したもの（p.66、p.52〜53、p.57〜58）。table-format.md の「欄の値そのものが、オペランドのアドレス」に当たらないので書いていない。
- **`od`（どの形でも）**: IMP の中身に足される変位（p.52〜53、p.66）。数として使われるだけなので書いていない。
- **BS = 1、IS = 0 の形の `bd`**（`({bd},{xr}.{xs}*{scale})` など）: 実効アドレスは bd と索引の和（p.65 の表の「Register Indirect with Constant Index」）で、bd そのものではない。
- **`an_displacement`、`an_index` の BS = 0 の形の `disp`・`bd`**: An に足される変位（p.49〜51）。
- **`pc_displacement`、`pc_index` の `displacement` の欄**: 起点に足される変位で、すでに `base` がある（S00c）。
- **`immediate` の `data`**: 欄の種類が `immediate` で、`address` を書ける種類（`signed`・`unsigned`）ではない。オペランドそのもの（p.60「OPERAND GIVEN」）。

### 確かめてほしいこと

- **an_index・pc_index の「Absolute Addressing Mode」の形**: p.65 の表が名前で「Absolute Addressing Mode」と書いていることと、抑止された要素の値が 0（p.63）であることから、bd をオペランドのアドレスそのものと読んだ。2.2.8（p.51）・2.2.13（p.56）の GENERATION は「EA = (An) + (Xn) + bd」「EA = (PC) + (Xn) + bd」で、モード全体としては和として定めている。形ごとではなくモードとして「続くワードの値そのもの」を定めたものに限るのなら、この 2 つは外してほしい。
- **absolute_l の符号**: `unsigned` のまま `address: true` を足した。32 ビットなので、アドレスの幅が 32 ビットなら、signed と unsigned で同じアドレスになる。

## S14（FABS、FACOS、FADD、FASIN、FATAN、FATANH）

読んだページ: p.60、p.306〜324、p.586、p.587、p.588、p.590（PDF のページ番号）

- p.60（表 2-3）は依頼のページに無いが、p.309 で読めた浮動小数点のサイズの字（S・D・X・P）のワードの数を決めるために読み足した。`sizes.yaml` の `source` に入れた（もとから入っていた）。
- 命令の形の一覧の図は、FASIN・FATAN が p.586、FATANH が p.587、FACOS が p.588、FABS・FADD が p.590。p.586 の FLOGNP1・FETOXM1・FTANH、p.587 の FSIN・FTAN・FETOX・FTWOTOX・FTENTOX、p.588 の FLOGN・FLOG10・FLOG2・FCOSH・FCOS、p.590 の FSGLMUL・FSINCOS・FCMP・FTST は、このセッションの命令ではないので書いていない。

書いたもの:

- `instructions/fpu.yaml`: `fabs`、`facos`、`fadd`、`fasin`、`fatanh`（どれも 2 行。R/M = 1・0）
- `word_types.yaml`: `fp_gen_ea`（2 ワード目の R/M = 1 の形）、`fp_gen_reg`（2 ワード目の R/M = 0 の形）を足した
- `encodings.yaml`: `fp_format`（Source Specifier の source data format。000 l、001 s、010 x、011 p、100 w、101 d、110 b。p.309）を足した
- `sizes.yaml`: `s`（32 ビット、2 ワード）、`d`（64 ビット、4 ワード）、`x`（96 ビット、6 ワード）を足した。`source` に p.309 を足した

### 書かずに残したもの

- **FATAN（p.319〜321）をすべて**: 命令のページの図（p.320）の 2 ワード目のビット 6〜0 が `0001100` で、命令の形の一覧（p.586）の FATAN の図は `0001010`。
  - BRIEF.md の決まりでは命令のページの図に従うが、`0001100` は FASIN の命令のページの図（p.317）と命令の形の一覧（p.586）の値と同じで、そのとおりに書くと FASIN の行とビット列がまったく同じになる（ブロックも同じ `fpu`）。table-format.md の「1 つの行に当たるビット列が、ほかの行にも当たってはいけません」に反するので、書式で書けない形として残した。
  - FATAN の命令のページの文（p.320〜321）には Opmode の値が無いので、命令のページの中の食い違いにはならない（出典の数え方は使えない）。
  - ほかに、p.319 の Assembler Syntax の 3 行目が「FATAN.X FPm,FPnz」と印刷されている（ほかの命令では「FPn」）。p.321 の Destination Register field の文は、FACOS などと同じく「If the single register syntax is used ...」なので、オペランドが 1 つの書き方の誤植に見えるが、決めていない。
- **サイズの字 `p`（Packed-Decimal Real）**: 字は p.309 などにあるが、ワードの数が p.60 の中で食い違う（S00 の件）。表 2-3 は「In six extension words.」、同じページの「NUMBER OF EXTENSION WORDS: 1,2,4, OR 6, EXCEPT FOR PACKED DECIMAL REAL OPERANDS」はパックの数を除いている。出典が 1 対 1 で決められないので、`sizes.yaml` に `p` を書いていない。
  - 結果として、`fmt` が `p` で ea が `immediate`（#<data>）のワードは、即値の長さが決まらない。値の表 `fp_format` には `p` があるので、テストが「サイズの表に無い字」を誤りとするなら、扱いを決めてほしい。
- **「FABS.X FPn」（オペランドが 1 つの書き方、p.306）の符号**: FABS の命令のページ（p.306〜309）には、FACOS などの Destination Register field にある「If the single register syntax is used, Motorola assemblers set the source and destination fields to the same value.」が無く、この書き方の符号が読んだページに無い。FABS の R/M = 0 の行は「FABS.X FPm,FPn」として書き、1 つの書き方の行は書いていない。

### 食い違いと、気づいたこと

- **FABS・FADD の Dn の脚注**: p.308（FABS）と p.315（FADD）のモードの表の下に「*Only if < fmt > is byte, word, long, or single.」があるが、表のどの行にも「*」が無い（Dn の行も「Dn」）。BRIEF.md の「どの行に当たるかは、印で決まります」から、どの行にも当てず、Dn を条件なしで `modes` に書いた。そのため、FABS・FADD では `fmt` が x・p・d でも Dn を受け付ける。
  - 同じセッションの FACOS（p.311）・FASIN（p.318）・FATANH（p.324）では「Dn*」と印があり、`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。FABS・FADD の印の抜けかもしれないが、ほかの命令のページは FABS・FADD の出典に数えていない。
  - 文の側では、FABS（p.308）・FADD（p.315）の Effective Address field に「Only data addressing modes can be used」とあるだけで、Dn のサイズの制限は書かれていない。
- **FABS の Attributes（p.306）**: 「Format = (Byte, Word, Long, Single, Quad, Extended, Packed)」と、ほかの命令（p.310、p.313、p.316、p.319、p.322）の「Double」の位置に「Quad」と印刷されている。p.309 の Source Specifier field は「101 — Double-Precision Real (D)」。値の表の字は Source Specifier field から取ったので、Attributes の字は使っていない。
- **FABS の Assembler Syntax（p.306）**: 「*FrABS.X Pn」と、「FPn」の F が抜けて印刷されている。68040 だけの書き方（X3）で、書いていない。
- **Packed の脚注の違い**: Source Specifier field の「011 — Packed-Decimal Real (P)*」の脚注は、FABS（p.309）は「*This encoding will cause an unimplemented data type exception in the MC68040 to allow emulation in software.」、FADD（p.315）は「... exception to allow emulation in software.」で、FADD では CPU が書かれていない。FACOS・FASIN・FATAN・FATANH（p.312、p.318、p.321、p.324）には「*」も脚注も無い。例外を起こすことは命令の働きではない（ソフトでまねるため）と読み、`p` は値の表に残し、flow は `next` にした。
- **FABS のページの Coprocessor ID field**: FABS（p.308〜309）と FADD（p.314〜315）の Instruction Fields には Coprocessor ID field の文が無い（FACOS・FASIN・FATAN・FATANH にはある。「Motorola assemblers default to ID = 1 for the floating-point coprocessor.」）。図には欄があるので、FRESTORE・FSAVE（S12）と同じく `cpid: {kind: unsigned}` で書いた。
- 命令の形の一覧と命令のページの図は、FATAN（上）を除いて同じだった（FABS・FADD は OPMODE の欄、FACOS 0011100、FASIN 0001100、FATANH 0001101）。

### 書き方で選んだこと（確かめてほしいこと）

- **ワードの型 `fp_gen_ea`・`fp_gen_reg`**: 浮動小数点の算術の命令はどれも 2 ワード目が同じ形（`0 R/M 0 SOURCE SPECIFIER DESTINATION REGISTER OPMODE`）なので、R/M ごとに 2 つの型を作り、行では `op` を `fix` で固定した。R/M はソースの読み方（形式か、レジスターか）とオペランドの並びを変えるので、table-format.md「行の分け方」に従って固定のビットにした。型の `dst` は `access: w`。FADD のように行き先を読んでも使う命令は、行の `fields` で `dst` を `rw` に上書きした。
- **レジスターの種類 `fp`**: 浮動小数点のデータレジスター（FPn）の種類の名前として、table-format.md の `file` の例にある `fp` を使った。
- **R/M = 0 の 1 ワード目の EFFECTIVE ADDRESS**: 各ページの「If R/M = 0, this field is unused and should be all zeros.」から `{kind: reserved, value: "000000"}`。PRM が値（すべて 0）を書いているので、D4 によるものではない。
- **R/M = 0 の名前とサイズ**: Assembler Syntax の「.X FPm,FPn」から、`asm` を `fabs.x {src},{dst}` のように字を付けて書き、`size: x` を書いた（S03 の ASL・ASR のメモリーの形は字を付けていない。こちらは Assembler Syntax に `.X` があるので付けた）。
- **オペランドが 1 つの書き方（FACOS・FASIN・FATANH の「.X FPn」）**: p.312・p.318・p.324 の Destination Register field は、R/M = 0 で 2 つの欄が等しいときの働き（同じレジスターから読み、同じレジスターに書く）と、アセンブラーが 1 つの書き方を等しい欄で符号にすることを書いている。2 つの欄が等しいワードは 2 つの書き方のどちらでも表せ、名前もオペランドの働きも変わらないので、`equal_fields`・`unequal_fields` で行を分けず、2 つのオペランドの書き方だけにした。1 つの書き方で出したいなら、行を分けることになる。
- **R/M = 1 の名前**: Assembler Syntax「FABS. < fmt > < ea > ,FPn」などから `fabs.{fmt} {ea},{dst}`。`fmt` は値の表 `fp_format` で引いた字（b・w・l・s・d・x・p）。ea の `size_from: fmt` で、即値の長さもこの字で決まる。
- **使えるモードのまとめ方**: S01 などと同じく、(d8,An,Xn)・(bd,An,Xn)・メモリー間接の 4 行は `an_index`、PC の 4 行は `pc_index`、(xxx).W・(xxx).L・#<data>・(d16,PC) はそれぞれ `absolute_w`・`absolute_l`・`immediate`・`pc_displacement`。
- **サイズの `x` の bits**: 表 2-3（p.60）は「In six extension words.」とだけ書き、6 ワード（96 ビット）すべてに値が入るかは書いていない。S00 で残した件で、占めるワードすべてに値が入ると読んで 96 ビットにした（`s` 32、`d` 64 も同じ読み方で、どちらもワードをちょうど埋める）。また p.60 の 2.2.18 の本文は「the operand is in one or two extension words」で、d（4 ワード）・x（6 ワード）と合わないが、表 2-3 と「NUMBER OF EXTENSION WORDS: 1,2,4, OR 6」の 2 つに合わせた。
- **FSABS・FDABS、FSADD・FDADD**: Opmode の表（p.309、p.315）に値があるが、Assembler Syntax の「*Supported by MC68040 only.」と、modeled-scope.md の X3（「FS」と「FD」で始まる丸めを指定する命令）から、書いていない。
- **ブロックとフロー**: どれも `fpu`（S12 と同じ）、`flow: next`。見出しの「M68040FPSP」（FACOS・FASIN・FATAN・FATANH）は 68040 でソフトでまねる意味と読んだが、68040 は範囲外なので、行には影響しない。
- **重なり**（テストは走らせていない）: 1 ワード目の `1111 iii 000` は、FRESTORE（ビット 8〜6 が 101）・FSAVE（100）と分かれる。このセッションの 5 つの命令は、2 ワード目のビット 6〜0（0011000、0011100、0100010、0001100、0001101）とビット 14（R/M）で分かれる。

## S15（sizes.yaml の pending、FBcc、FCMP、FCOS、FCOSH、FDBcc、FDIV、FETOX）

読んだページ: p.59、p.60、p.64、p.102、p.309、p.325〜344、p.587、p.588、p.590、p.591、p.593、p.594（PDF のページ番号）

- p.59・p.60・p.64・p.309 は、`sizes.yaml` を書き直すので、その `source` のページをこのセッションで読み直した。
- p.102（表 3-23）は依頼のページに無いが、FBcc の Conditional Predicate field（p.326）が「as defined in Table 3-23」とするので読み足し、FBcc の行の `source` に入れた。
- 命令の形の一覧の図は、FBcc が p.593、FDBcc が p.594、FCMP・FDIV が p.590・p.591、FCOS・FCOSH が p.588、FETOX が p.587。これらのページのほかの命令は書いていない。

書いたもの:

- `sizes.yaml`: `pending: [p]` を足した（下）。`source` は変えていない
- `encodings.yaml`: `size_fbcc`（FBcc の Size field。0 w、1 l。p.325〜326）を足した
- `instructions/fpu.yaml`: `fb{cc}`（1 行）、`fcos`（2 行。R/M = 1・0）、`fdiv`（2 行。R/M = 1・0）

書かずに残した命令: FCMP、FCOSH、FDBcc、FETOX（下）。

### sizes.yaml の pending

- S14 で書かずに残したサイズの字は `p`（Packed-Decimal Real）だけ。字は p.309 の Source Specifier field「011 — Packed-Decimal Real (P)」にある。
- 値の幅とワードの数を決められないわけは、S00・S14 と同じ: p.60 の表 2-3 は「Packed-Decimal Real: In six extension words.」、同じページの NUMBER OF EXTENSION WORDS は「1,2,4, OR 6, EXCEPT FOR PACKED DECIMAL REAL OPERANDS」で、出典が 1 対 1。また、6 ワードのうち何ビットに値が入るかも読んだページに無い。
- ほかに、S14 までに書かずに残したサイズの字は無い（S14 の「書かずに残したもの」のサイズの字は `p` だけ）。

### 書かずに残したもの

- **FCMP（p.327〜329）をすべて**: 命令のページの図（p.328）の 2 ワード目のビット 6〜0 が `0001100` で、命令の形の一覧（p.590）の FCMP は `0111000`。決まりでは命令のページの図に従うが、`0001100` は FASIN（p.317、p.586）と同じで、そのとおりに書くと FASIN の行とビット列がまったく同じになる（S14 の FATAN と同じ件）。FCMP の文（p.327〜329）には Opmode の値が無く、命令のページの中の食い違いにはならない。
- **FCOSH（p.333〜335）をすべて**: 命令のページの図（p.334）のビット 6〜0 が `0011101` で、このセッションで書いた FCOS（p.331、p.588）と同じ。命令の形の一覧（p.588）の FCOSH は `0011001`。同じ理由で書いていない。
- **FETOX（p.342〜344）をすべて**: 命令のページの図（p.343）のビット 6〜0 が `0001100`（FASIN と同じ）。命令の形の一覧（p.587）の FETOX は `0010000`。同じ理由で書いていない。
- FATAN（S14）、FCMP、FETOX の命令のページの図がどれも `0001100`（FASIN の値）になっていて、FCOSH は直前の FCOS の値になっている。図が写されたままになっている疑いがある。
- **FDBcc（p.336〜337）をすべて**: 変位の起点が、命令のページの文の中で食い違う。
  - p.336 の Description: 「The value of the program counter used in the branch address calculation is the address of the displacement word.」（図 p.337 では変位のワードは 3 ワード目で、命令のアドレス + 4）
  - p.337 の Displacement field: 「Specifies the branch distance (from the address of the instruction plus two) to the destination in bytes.」
  - どちらも「文」で、出典としては 1 つ。図（p.337）と命令の形の一覧の図（p.594）には起点が無いので、出典の数で決められない。`displacement` の `base` が書けないので、命令ごと書いていない。正誤表の E1 は、決まりのとおり当てていない。
  - ほかの値は読めている: 1 ワード目 `1111 ID 001 001 COUNT REGISTER`、2 ワード目 `0000 0000 00 CONDITIONAL PREDICATE`、3 ワード目が 16 ビットの変位（p.337 と p.594 で同じ）。Assembler Syntax「FDBcc Dn, < label >」、Attributes「Unsized」（p.336）。

### 食い違いと、気づいたこと

- **FBcc の CONDITIONAL PREDICATE の幅**: 命令のページの図（p.326）はビット 5〜0。命令の形の一覧（p.593）は、枠がビット 5 から 1 の右の線まで（字はその中央）で、1 ワード目のビット 0 の枠が無いように見える。決まりのとおり p.326 のビット 5〜0 で書いた。p.326 の文も「one of 32 conditional tests」で、表 3-23 の Predicate は 6 ビット。罫線の位置は画像を拡大して確かめていない。
- **FBcc の Size field の文**: 欄の名前は図では SIZE、文では「If Format = 0 ... If Format = 1」（p.326）。同じ欄と読んだ。
- **FBcc の Assembler Syntax**: 「FBcc. < size > , < label >」（p.325）と、サイズとラベルの間に「,」が印刷されている。`asm` は Bcc（S03）と同じく空白で区切り、`fb{cc}.{size} {disp}` とした。
- **FBcc の変位の起点**: p.325「the address of the branch instruction plus two」から `base: 2`。変位のワードは「immediately following the instruction operation word」（p.325）で、起点と同じ位置。
- **FBcc の flow**: BSUN の例外（p.325〜326）は条件の検査の結果として起こるもので、命令の働きは分岐なので `branch`。
- **FCOS・FCOSH・FETOX の Assembler Syntax**: FCOS（p.330）と FCOSH（p.333）は「FCOS.X FPm,FPn FCOS.X FPn」と、2 つの書き方が 1 行に続けて印刷されている。FETOX（p.342）は「Syntax:」の見出しが 2 回印刷されている。
- **Packed の脚注**: FETOX（p.344）は「011 — Packed-Decimal Real (P)*」と印があるが、ページに脚注が無い。FCMP（p.329）・FDIV（p.340）は「*This encoding in the MC68040 will cause an unimplemented data type exception to allow emulation in software.」。FCOS（p.332）・FCOSH（p.335）は印も脚注も無い。値には関係しない。
- **Coprocessor ID field の文**: FCOS（p.331）・FCOSH（p.334）・FETOX（p.343）にはあるが、FCMP・FDIV（p.329、p.340〜341）には無い（FABS・FADD と同じ）。図には欄があるので、`cpid: {kind: unsigned}` で書いた。
- **FDBcc の Exception Byte**: p.336 で「NEX2」と印刷されている（ほかの命令では INEX2）。値には関係しない。
- FCOS・FDIV の Dn は、モードの表（p.332、p.340）で「Dn*」と印があり、脚注「*Only if < fmt > is byte, word, long, or single.」から `{mode: dn, when: {fmt: [b, w, l, s]}}`。FCMP（p.329）・FCOSH（p.334）・FETOX（p.343）の表も同じだった。

### 書き方で選んだこと（確かめてほしいこと）

- **`size_fbcc`**: 値は `size_wl_opmode`・`size_movem`・`size_movep` と同じ（0 w、1 l）だが、これまでと同じく命令ごとの値の表として足した。
- **FBcc の変位**: `{kind: displacement, base: 2, size_from: size}`。`size` の字（w・l）でサイズの表を引き、w は 16 ビット 1 ワード、l は 32 ビット 2 ワード。p.326「If Format = 0, then the displacement is 16 bits and is sign- extended before use.」「If Format = 1, then the displacement is 32 bits.」と合う。
- **FBcc の条件**: 値の表 `fp_condition`（表 3-23 の 32 個）。p.325 の Description「any one of the 32 floating- point conditional tests」と合う。表 3-23 で、EQ・NE は IEEE Nonaware と IEEE Aware の両方に同じ値で載っている（S00 で 1 つにまとめてある）。
- **FDIV の行き先**: Operation「FPn ÷ Source → FPn」（p.338）から、FADD と同じく `dst` を `rw` に上書きした。FCOS は `w`（型の既定のまま）。
- **FSDIV・FDDIV**: Opmode の表（p.341）に値があるが、「*Supported by MC68040 only」（p.338）と modeled-scope.md の X3 から書いていない。
- **重なり**（テストは走らせていない）: FBcc の 1 ワード目 `1111 iii 01x xxxxxx` は、算術の命令（ビット 8〜6 が 000）、FRESTORE（101）、FSAVE（100）と分かれる。FCOS（0011101）、FDIV（0100000）は、S14 までの 2 ワード目のビット 6〜0 と重ならない。

## S16（FATAN・FCMP・FCOSH・FETOX を新しい決まりで、FETOXM1、FGETEXP、FGETMAN、FINT、FINTRZ、FLOG10）

読んだページ: p.317、p.319〜321、p.327〜329、p.331、p.333〜335、p.342〜362、p.585、p.586、p.587、p.588、p.589、p.590（PDF のページ番号）

- p.317（FASIN の図）と p.331（FCOS の図）は、BRIEF.md の新しい決まりで、ぶつかる相手の命令の図を比べるために読んだ。FASIN・FCOS の行は書き直していないので、その `source` は変えていない（どちらも、もとから p.317・p.331 が入っている）。
- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.585 の TBLS・LPSTOP・FMOVECR・FSINH、p.586 の FLOGNP1・FTANH、p.587 の FSIN・FTAN・FTWOTOX・FTENTOX、p.588 の FLOGN・FLOG2、p.589 の FMOD・FSGLDIV・FREM・FSCALE、p.590 の FSGLMUL・FSINCOS・FTST）は書いていない。

書いたもの（どれも `instructions/fpu.yaml`。どれも 2 行。R/M = 1・0）:

- S14・S15 で残したもの: `fatan`（0001010）、`fcmp`（0111000）、`fcosh`（0011001）、`fetox`（0010000）
- このセッションの命令: `fetoxm1`（0001000）、`fgetexp`（0011110）、`fgetman`（0011111）、`fint`（0000001）、`fintrz`（0000011）、`flog10`（0010101）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。読んだページの Source Specifier field は、どれも `fp_format` と同じ 7 つの値（000 L、001 S、010 X、011 P、100 W、101 D、110 B）で、新しいサイズの字は無い（`p` は S15 のまま `pending`）。書かずに残した命令は、このセッションでは無い。

### 新しい決まりで書いたもの（ブロック内でビット列がまったく同じになる行）

どれも、命令のページの図のとおりに書くと、`fpu` のほかの行とビット列がまったく同じになる。決まりのとおり、同じになった行の命令それぞれについて、命令のページの図と命令の形の一覧の図を比べた。

| 書いた命令 | 命令のページの図 | 命令の形の一覧の図 | 同じになったほかの行 | 相手の命令のページの図 | 相手の一覧の図 |
| --- | --- | --- | --- | --- | --- |
| FATAN | p.320 `0001100` | p.586 `0001010` | FASIN（S14） | p.317 `0001100` | p.586 `0001100` |
| FCMP | p.328 `0001100` | p.590 `0111000` | FASIN（S14） | p.317 `0001100` | p.586 `0001100` |
| FCOSH | p.334 `0011101` | p.588 `0011001` | FCOS（S15） | p.331 `0011101` | p.588 `0011101` |
| FETOX | p.343 `0001100` | p.587 `0010000` | FASIN（S14） | p.317 `0001100` | p.586 `0001100` |
| FETOXM1 | p.346 `0001100` | p.586 `0001000` | FASIN（S14） | p.317 `0001100` | p.586 `0001100` |

（値はどれも 2 ワード目のビット 6〜0。ほかのビットは、命令のページと一覧で同じだった。）

- どの組でも、食い違うのは書いた命令のほうだけで、相手（FASIN・FCOS）は命令のページと一覧が同じ。食い違う命令だけを一覧の図のとおりに書き、FASIN・FCOS の行は書き直していない。
- 一覧の図のとおりに書いた値は、どれも `fpu` のほかの行（S12〜S16 のすべての行）と重ならない（下の「重なり」）。
- 文の側（どの命令のページも、Instruction Fields に Opmode の値は無い）は、どちらの値にも出典として数えられないので、命令のページの中の食い違いにはならない。
- FETOXM1 は、このセッションで初めて書く命令だが、命令のページの図（p.346）が FASIN の値 `0001100` で、S14・S15 の 4 つと同じ件。FATAN・FCMP・FETOX・FETOXM1 の命令のページの図がどれも FASIN の値になっていて、FCOSH は直前の FCOS の値になっている（S15 で書いた「図が写されたままになっている疑い」）。

### 食い違いと、気づいたこと

- **FATAN の Assembler Syntax**: p.319 の 3 行目「FATAN.X FPm,FPnz」（S14 の件）はそのまま。R/M = 0 の行は、ほかの命令と同じく 2 つのオペランドで書いた。
- **FCMP の行き先**: Operation「FPn – Source」、Description「The result of the subtraction is not retained, but it is used to set the floating-point condition codes」（p.327）から、`dst` を `r` に上書きした（型の既定は `w`）。FCMP にオペランドが 1 つの書き方は無い（p.327）。
- **FCMP の見出しの CPU**: MC6888X, MC68040（M68040FPSP ではない）。行には影響しない。
- **Coprocessor ID field の文**: FCMP（p.327〜329）には無い（S15 の件）。ほかの命令（FATAN p.320、FCOSH p.334、FETOX p.343、FETOXM1 p.346、FGETEXP p.349、FGETMAN p.352、FINT p.355、FINTRZ p.358、FLOG10 p.361）にはある。どれも `cpid: {kind: unsigned}`。
- **Packed の印と脚注**: FCMP（p.329）は「011 — Packed-Decimal Real (P)*」と脚注「*This encoding in the MC68040 will cause an unimplemented data type exception to allow emulation in software.」がある。FETOX（p.344）は印だけで脚注が無い（S15 の件）。このセッションの 6 つの命令（p.347、p.350、p.353、p.356、p.359、p.362）は印も脚注も無い。値には関係しない。
- **FINTRZ の Source Specifier field（p.359）**: 「If RM = 1」と「/」が抜けて印刷されている。値には関係しない。
- **FINTRZ の Description（p.357）**: 「the integer part of 0.1245 x 102 is 12.0」と、10² の上付きが「102」と印刷されているように見える。値には関係しない。
- **FLOG10 の Operation Table（p.360）**: In Range の「–」の欄が「NAN²」、Infinity の「–」の欄も「NAN²」。値には関係しない。
- **FGETEXP・FGETMAN の Operation Table（p.348、p.351）**: Infinity の欄が「NAN²」で、注 2「Sets the OPERR bit」。例外のフラグの話なので flow は `next`。
- **Dn の脚注**: このセッションで読んだモードの表（p.320、p.329、p.334、p.343、p.346、p.349、p.352、p.356、p.359、p.361）は、どれも「Dn*」と印があり、脚注「*Only if < fmt > is byte, word, long, or single.」がある。`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。An だけ「—」で、ほかの行はどれも値が書かれている。
- **FINT・FINTRZ の丸め**: 丸めのモード（FPCR か、round-to-zero か、p.354・p.357）は命令の働きで、表には関係しない。

### 書き方で選んだこと（確かめてほしいこと）

- 書き方はどれも S14 の FACOS などと同じ（ワードの型 `fp_gen_ea`・`fp_gen_reg`、R/M = 0 の ea は `reserved`（000000）、R/M = 0 は `size: x` で `.x` を付ける、オペランドが 1 つの書き方は行を分けない）。オペランドが 1 つの書き方「.X FPn」がある命令（FCOSH、FETOX、FETOXM1、FGETEXP、FGETMAN、FINT、FINTRZ、FLOG10）は、どれも Destination Register field に「If the single register syntax is used, Motorola assemblers set the source and destination fields to the same value.」がある（p.335、p.344、p.347、p.350、p.353、p.356、p.359、p.362）。
- **重なり**（テストは走らせていない）: `fpu` の算術の行の 2 ワード目のビット 6〜0 は、0000001 FINT、0000011 FINTRZ、0001000 FETOXM1、0001010 FATAN、0001100 FASIN、0001101 FATANH、0010000 FETOX、0010101 FLOG10、0011000 FABS、0011001 FCOSH、0011100 FACOS、0011101 FCOS、0011110 FGETEXP、0011111 FGETMAN、0100000 FDIV、0100010 FADD、0111000 FCMP で、どれも違う。

## S17（FLOG2、FLOGN、FLOGNP1、FMOD）

読んだページ: p.363〜374、p.586、p.588、p.589（PDF のページ番号）

- 命令の形の一覧の図は、FLOG2・FLOGN が p.588、FLOGNP1 が p.586、FMOD が p.589。これらのページのほかの命令（p.586 の FETOXM1・FTANH・FATAN・FASIN、p.588 の FLOG10・FCOSH・FACOS・FCOS、p.589 の FGETEXP・FGETMAN・FSGLDIV・FREM・FSCALE）は書いていない（書き直してもいない）。

書いたもの（どれも `instructions/fpu.yaml`。どれも 2 行。R/M = 1・0）:

- `flog2`（0010110）、`flogn`（0010100）、`flognp1`（0000110）、`fmod`（0101101。下）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。読んだページの Source Specifier field（p.365、p.368、p.371、p.374）は、どれも `fp_format` と同じ 7 つの値（000 L、001 S、010 X、011 P、100 W、101 D、110 B）で、新しいサイズの字は無い（`p` は S15 のまま `pending`）。書かずに残した命令は、このセッションでは無い。

### 食い違い: FMOD の 2 ワード目のビット 6〜0

- 命令のページの図（p.373）: `0101101`（ビット 6〜0 が 0 1 0 1 1 0 1）。
- 命令の形の一覧の図（p.589）: `0100001`。
- ほかのビットは、p.373 と p.589 で同じ。命令のページの文（p.372〜374）には Opmode の値が無いので、命令のページの中の食い違いにはならない。
- BRIEF.md の決まりのとおり、命令のページの図（p.373）の `0101101` で書いた。`0101101` は `fpu` のほかの行（S12〜S17 のすべての行）とビット列が同じにならないので、一覧の図に書き直す決まりには当たらない。
- まだ書いていない命令（たとえば p.589 の FSGLDIV `0100100`、FREM `0100101`、FSCALE `0100110` など、一覧で読めたもの）のどれかと、命令のページの図の値が同じかどうかは、このセッションでは確かめていない。あとのセッションでぶつかったら、決まりで比べ直すことになる。
- 正誤表の E2 は、決まりのとおり当てていない。

### 食い違いと、気づいたこと

- **FMOD の Dn の脚注**: p.374 のモードの表は Dn に「*」が無く（「Dn」）、表の下に脚注「*Only if < fmt > is byte, word, long, or single.」だけがある。FABS・FADD（S14）と同じく、どの行にも当てず、Dn を条件なしで `modes` に書いた。そのため、FMOD では `fmt` が x・p・d でも Dn を受け付ける。FLOG2（p.364）・FLOGN（p.367）・FLOGNP1（p.371）は「Dn*」で、`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。
- **FMOD の Destination Register field（p.374）**: 「Specifies the destination floating- point data register.」だけで、ほかの命令にある R/M = 0 で欄が等しいときの文とアセンブラーの 1 つの書き方の文は無い。Assembler Syntax（p.372）にもオペランドが 1 つの書き方は無い。
- **FMOD の行き先**: Operation「Modulo Remainder of (FPn ÷ Source) → FPn」（p.372）から、FADD・FDIV と同じく `dst` を `rw` に上書きした。
- **FMOD の quotient byte**: 商の符号と下位 7 ビットを FPSR の quotient byte に入れる（p.372〜373）。表には関係しないので `note` に書いた。
- **FMOD の Instruction Fields の Coprocessor ID field**: p.373 にある。FLOG2（p.364）・FLOGN（p.367）・FLOGNP1（p.370）にもある。どれも `cpid: {kind: unsigned}`。
- **Packed の印と脚注**: 4 つの命令の Source Specifier field（p.365、p.368、p.371、p.374）は、どれも「011 — Packed-Decimal Real (P)」に印も脚注も無い。
- **FLOGNP1 の Operation Table（p.369）**: Infinity の「–」の欄が「NAN²3」と、注の番号 2 と 3 が続けて印刷されているように見える。値には関係しない。
- **FMOD の Operation Table（p.372）**: Source の見出しが「Zero#」で、「#」に当たる注がページに無い。値には関係しない。
- 見出しの CPU は、4 つとも MC6888X, M68040FPSP。

### 書き方で選んだこと（確かめてほしいこと）

- 書き方はどれも S14・S16 と同じ（ワードの型 `fp_gen_ea`・`fp_gen_reg`、R/M = 0 の ea は `reserved`（000000）、R/M = 0 は `size: x` で `.x` を付ける、オペランドが 1 つの書き方は行を分けない）。オペランドが 1 つの書き方「.X FPn」がある FLOG2・FLOGN・FLOGNP1 は、Destination Register field に「If the single register syntax is used, Motorola assemblers set the source and destination fields to the same value.」がある（p.365、p.368、p.371）。
- **重なり**（テストは走らせていない）: S16 の一覧に、0000110 FLOGNP1、0010100 FLOGN、0010110 FLOG2、0101101 FMOD を足しても、どれも違う。

## S18（FMOVE、FMOVECR）

読んだページ: p.375〜386、p.585、p.591、p.592（PDF のページ番号）

- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.585 の TBLS・TBLSN・LPSTOP・FINT・FSINH・FINTRZ、p.591 の FDIV・FMUL・FNEG・FSQRT・FSUB、p.592 の FMOVEM・cpGEN）は書いていない（書き直してもいない）。

書いたもの:

- `instructions/fpu.yaml`:
  - `fmove` 6 行: < EA > TO REGISTER の R/M = 1（1 行）、REGISTER—TO—MEMORY（3 行。パック以外、P{#k}、P{Dn}）、System Control Register（2 行。dr = 0・1）
  - `fmovecr` 1 行
- `encodings.yaml`: `fp_dest_format`（Destination Format のパック以外の 6 つ。p.380）、`fp_control_register`（Register Select の 100 fpcr だけ。p.382、p.384）を足した

サイズの表・ワードの型・モードの表には、足したものは無い。p.378 の Source Specifier field は `fp_format` と同じ 7 つの値。p.380 の Destination Format field の字（L・S・X・P・W・D・B）は、どれもサイズの表にある（`p` は S15 のまま `pending`）。

### 書かずに残したもの

- **FMOVE の R/M = 0（register to register）**: 符号は読める（p.377 の図で R/M = 0、p.377「If R/M = 0, this field is unused and should be all zeros.」、p.378「If R/M = 0, specifies the source floating-point data register.」）。しかし p.375 の Assembler Syntax は「FMOVE.<fmt> <ea>,FPn」「FMOVE.<fmt> FPm,<ea>」「FMOVE.P FPm,<ea>{Dn}」「FMOVE.P FPm,<ea>{k}」（と 68040 だけの「*FrMOVE」）で、レジスターからレジスターへの書き方が無い。ほかの命令の R/M = 0 の行は「.X FPm,FPn」の書き方から `fmove.x {src},{dst}` のように書いてきたが、FMOVE ではその名前の後ろの字（`.x` か）とオペランドの書き方が読んだページで確かめられないので、行を書いていない。今の表では、FMOVE のレジスター間のワードは未定義になる。
- **FMOVE（System Control Register）の FPSR と FPIAR**: Register Select field（p.384）は 100 Floating-Point Control Register、010 Floating-Point Status Register、001 Floating-Point Instruction Address Register の 3 つ。Assembler Syntax（p.382）には「FPCR」しか無く、FPSR・FPIAR に当たる略称（出力する字）が読んだページ（p.375〜386）に無い。値の表 `fp_control_register` には 100 `fpcr` だけを書いた。010・001 のワードは今は未定義。
  - 同じわけで、モードの表（p.383）の「An*」（脚注「*Only if the source register is the floating-point instruction address register.」）は、FPIAR の字が無いので `modes` に書いていない（今の表では、FPCR のとき An は使えない、という脚注と同じ結果になる）。FPIAR を足すときに `{mode: an, when: {rs: [字]}}` を足すことになる。

### 食い違い: FMOVE の REGISTER—TO—MEMORY の 1 ワード目

- 命令のページの図（p.380）: `1 1 1 COPROCESSOR ID(12〜10) 1 0 0 0 EFFECTIVE ADDRESS`。
- 命令の形の一覧の図（p.592、「DATA REGISTER, REGISTER TO MEMORY」）: `1 1 1 1 0 0 1 0 0 0 EFFECTIVE ADDRESS`（COPROCESSOR ID の欄が無く、ビット 11〜9 が `001`）。
- 命令のページの文（p.380〜381）には Coprocessor ID field の文が無いので、命令のページの中の食い違いにはならない。
- BRIEF.md の決まりのとおり、命令のページの図（p.380）の `111 cpid:3 1 000 ea:6` で書いた。2 ワード目のビット 15〜13 が `011` で、`fpu` のほかの行（2 ワード目が `010`・`000`・`10x`、FMOVECR の `010111`）と分かれるので、`fpu` の中でビット列が同じになる行は無く、一覧の図に書き直す決まりには当たらない。
- **気をつけてほしいこと**: このとおりだと、`cpid` のビット 12 が 0 のワード（たとえば ID = 1 なら 1 ワード目は `1110 0110 00xx xxxx`）は 1110 の行（`base` の ASL・ASR などのシフトの行）の 1 ワード目と重なる。違うブロックなので BRIEF.md の決まりの対象ではないが、core_68030 は `base` と `fpu` を並べるので、重なりのテストで見つかるはず。正誤表の E3（「コプロセッサー ID はビット 9〜11、ビット 12 は 1」）は、決まりのとおり当てていない。
- 2 ワード目の欄の位置は p.380 と p.592 で同じ。欄の名前だけが違う（p.380 は「DESTINATION FORMAT」「SOURCE REGISTER」、p.592 は「SOURCE SPECIFIER」「DESTINATION REGISTER」）。p.380〜381 の文（Destination Format field、Source Register field）に合わせて読んだ。

### 食い違いと、気づいたこと

- **FMOVE の静的 k-factor の書き方**: Assembler Syntax（p.375）は「FMOVE.P FPm, < ea > {k}」、Destination Format field（p.380）は「011 — Packed-Decimal Real with Static k-Factor (P{#k})」で、`#` の有無が違う。`asm` は Assembler Syntax に合わせて `fmove.p {src},{ea}{{{k}}}`（`#` なし）とした。出力の字の違いだけで、符号には関係しない。
- **FMOVE（System Control Register）の An* の脚注**: p.383 の上の表は Memory-to-Register（dr = 0。制御レジスターは行き先）だが、脚注は「Only if the source register is the floating-point instruction address register.」と「source」になっている（下の表と同じ文）。上のとおり An は書いていないので、値には関係しない。
- **FMOVE の Opmode（p.378）**: 1000000 FSMOVE・1000100 FDMOVE は Opmode の表には「MC68040 only」の印が無いが、p.375 の「*FrMOVE ... *Supported by MC68040 only」と modeled-scope.md の X3 から書いていない。
- **FMOVE の Memory-to-Register and Register-to-Register Operation（p.375）**: 「MOVE will round the result to the precision selected in the floating-point control register」と、「FMOVE」が「MOVE」と印刷されている。値には関係しない。
- **FMOVE の Packed の脚注**: Source Specifier field（p.378）の「011 — Packed-Decimal Real (P)*」と Destination Format field（p.380）の 011・111 に「*This encoding ... unimplemented data type exception ... MC68040 ...」がある。68040 の話で、値には関係しない。
- **FMOVECR の ROM Offset field（p.386）**: 表にある 22 個（$00、$0B〜$0F、$30〜$3F）のほかの値は「The values contained at offsets other than those defined above are reserved for the use of Motorola and may be different on various mask sets」「These undefined values yield the value 0.0 in the M68040FPSP」。オフセットの値そのものが Reserved とされたのではなく、そこにある定数の値が決まっていない、と読んだ。命令としては実行されるので、modeled-scope.md D3 には当てず、値の表にせず `unsigned` の欄にした（`asm` は `#` に続けて数を出す）。表の 22 個だけに限るべきなら、値の表にして直してほしい。
- **FMOVECR の表の字（p.386）**: $30・$31 の定数が「1n(2)」「1n(10)」と、ln が「1n」に見える字で印刷されている。値の表にしていないので、関係しない。
- 見出しの CPU は、FMOVE（p.375〜384）が MC6888X, MC68040、FMOVECR（p.385〜386）が MC6888X, M68040FPSP。
- FMOVECR と FMOVE（System Control Register）は、命令のページと一覧の図が同じだった（FMOVECR は p.385 と p.585、System Control Register は p.382 と p.592）。FMOVE の < EA > TO REGISTER も、p.377 と p.591 で同じ。

### 書き方で選んだこと（確かめてほしいこと）

- **REGISTER—TO—MEMORY の行の分け方**: Destination Format の 011（静的 k-factor）と 111（動的 k-factor）は、k-factor の欄の読み方（2 の補数の数か、`rrr0000` のデータレジスターか）とオペランドが変わるので、table-format.md「行の分け方」に従って固定のビットにし、別の行にした。ほかの 6 つの形式は、p.381「For any other destination format, this field should be set to all zeros.」から k-factor を `reserved`（`0000000`）にした（PRM が値を書いているので D4 によるものではない）。動的の `rrr0000` の `0000` は、PRM が書いた値なので固定のビットにした。
- **P の行のサイズ**: `size: p`（`sizes.yaml` の `pending`）。P の行の `modes` に即値は無いので、長さは使わない。P の行は、Dn* の脚注（byte・word・long・single のときだけ）から Dn を `modes` に入れていない。
- **ea の access**: < EA > TO REGISTER は `r`、REGISTER—TO—MEMORY は `w`、System Control Register は dr = 0 が `r`、dr = 1 が `w`。動的 k-factor のデータレジスターは `r`（p.381「the number of the main processor data register that contains the k-factor value」）。
- **System Control Register の 2 ワード目**: 図（p.382、p.592）でビット 9〜0 が 0 と決まっているので固定のビット。dr（ビット 13）はオペランドの並びを変えるので固定のビットにして 2 行（`100 rs:3 ...`、`101 rs:3 ...`）。
- **FMOVECR の 1 ワード目のビット 5〜0**: 図（p.385、p.585）で EFFECTIVE ADDRESS の欄ではなく 0 と書かれているので、固定のビット `000000` にした。
- **重なり**（テストは走らせていない）: `fpu` の中で、FMOVE の R/M = 1（`010 fmt 3 dst 0000000`）は S14〜S17 の算術の行（ビット 6〜0 がどれも違う）と分かれる。FMOVECR の 2 ワード目 `010111...` は、算術の行の R/M = 1 で Source Specifier が `111` のワードに当たるが、`fp_format` に `111` が無いので重ならない。System Control Register の 2 ワード目 `10x...` と、REGISTER—TO—MEMORY の 2 ワード目 `011...` は、ほかのどの行の 2 ワード目とも分かれる。`base` との重なりは、上の「食い違い」のとおり。

## S19（FMOVEM、FMUL、FNEG、FNOP）

読んだページ: p.387〜405、p.591、p.592、p.595（PDF のページ番号）

- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.591 の FDIV・FMOVE・FSQRT・FSUB、p.592 の FMOVE・cpGEN、p.595 の cpTRAPcc）は書いていない（書き直してもいない）。

書いたもの（どれも `instructions/fpu.yaml`）:

- `fmovem`（Move Multiple Floating-Point Data Registers）6 行: dr = 1 で Mode = 00・01・10・11、dr = 0 で Mode = 10・11
- `fmul`（2 行。R/M = 1・0。Opmode 0100011）
- `fneg`（2 行。R/M = 1・0。Opmode 0011010）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。FMUL（p.398）・FNEG（p.402）の Source Specifier field は `fp_format` と同じ 7 つの値で、FMOVEM の Attributes「Format = (Extended)」（p.387）の字 X も、サイズの表にある。

書かずに残した命令: FMOVEM（Move Multiple Floating-Point Control Registers）、FNOP（下）。

### 書かずに残したもの

- **FMOVEM（Control Registers、p.393〜395）をすべて**:
  - Register List field（p.395）の表は、ビット 12 Floating-Point Control Register、11 Floating-Point Status Register、10 Floating-Point Instruction Address Register と、名前を略さずに書くだけ。p.393〜395 には略称（出力する字）が無いので、`register_list` の `files` に書くレジスターの名前を決められない（S18 で FPSR・FPIAR を書かなかったのと同じわけ）。
  - p.393「Note that if a single register is selected, the opcode generated is the same as for the FMOVE single system control register instruction.」。図（p.394）の 2 ワード目 `1 0 dr REGISTER LIST(12〜10) 0000000000` は、S18 の FMOVE（System Control Register）の行（`100 rs:3 0000000000`、`101 rs:3 0000000000`）と同じ並びで、リストが 100（FPCR だけ）のワードは、すでにある FMOVE の行にも当たる。書くときは、1 つだけ選んだリストを FMOVEM の側から除くか、FMOVE の行と合わせるかを決める必要がある。
  - ほかに読めたこと（書くときに使う）: 図は p.394 と p.592 で同じ並び。欄の名前だけが違う（p.394 は「REGISTER LIST」、p.592 は「REGISTER SELECT」）。p.395「At least one register must be specified.」。Assembler Syntax「FMOVEM.L < list > , < ea >」「FMOVEM.L < ea > , < list >」、Attributes「Size = (Long)」（p.393）。
  - 命令のページの中の食い違い（書くときに数えることになる）:
    - p.394 の Memory-to-Register の文は「Only control addressing modes or the postincrement addressing mode can be used」だが、同じページの表では -(An)（100）と #<data>（111 100）にも値が書かれていて、Dn*（000）・An**（001）もある。
    - Dn の脚注が表によって違う。p.394（Memory-to-Register）は「*Only if a single floating-point instruction address register, floating-point status register, or floating-point control register is selected.」、p.395（Register-to-Memory）は「*Only if a single floating-point control register is selected.」。p.393 の Description は「If a single system control register is selected, the data register direct addressing mode may be used」。
    - p.395 の Register-to-Memory の文も「Only control alterable addressing modes or the predecrement addressing mode」だが、表には Dn*・An** がある。
- **FNOP（p.404〜405）をすべて**: 図（p.405、p.595）は同じ並び（1 ワード目 `1111 ID 010 000000`、2 ワード目 `0000000000000000`）で、命令のページと一覧に食い違いは無い。しかし、1 ワード目は `fb{cc}` の行（S15。`1111 cpid:3 01 size:1 cc:6`）の SIZE = 0（w）、CONDITIONAL PREDICATE = 000000（f）に当たり、2 ワード目は FBcc の 16 ビットの変位（値 0）に当たる。p.405 の NOTE も「FNOP uses the same opcode as the FBcc.W < label > instruction, with cc = F (nontrapping false) and < label > = + 2 (which results in a displacement of 0).」。
  - FNOP のビット列は、すべて `fb{cc}` の行にも当たる（`fb{cc}` のほうが広いので、ビット列が「まったく同じ」行どうしではない）。table-format.md「1 つの行に当たるビット列が、ほかの行にも当たってはいけません」に反するので、書式で書けない形として残した。
  - BRIEF.md の「同じブロックのほかの行とビット列がまったく同じになる」ときの決まりは、まったく同じではないので使っていない。この決まりで扱うべきなら、FBcc の図（p.326 と p.593。S15 で CONDITIONAL PREDICATE の枠の食い違いを書き留めた）を比べ直すことになるが、このセッションでは p.326・p.593 を読んでいない。
  - p.404〜405 で読めたこと: Assembler Syntax「FNOP」、Attributes「Unsized」、Operation「None」。Coprocessor ID field の文がある（p.405）。

### FMOVEM（Data Registers）の行の分け方と、使えるモード

- **図**: 命令のページ（p.388）と命令の形の一覧（p.592 の DATA REGISTERS）は同じ並び（1 ワード目 `1111 ID 000 EA`、2 ワード目 `1 1 dr MODE(12〜11) 0 0 0 REGISTER LIST(7〜0)`）。
- **dr**（p.390）: 0 = memory → FPU、1 = FPU → memory。オペランドの並びを変えるので固定のビットにした。
- **Mode field**（p.390）: 00 Static, predecrement、01 Dynamic, predecrement、10 Static, postincrement or control、11 Dynamic, postincrement or control。
  - 上のビット（静的か動的か）は REGISTER LIST の読み方（マスクか、データレジスターの番号か）を変え、下のビットはマスクの向き（p.390 の表で、Static, –(An) は FP7〜FP0、Static, (An)+, or Control は FP0〜FP7）と使えるモードを変える。table-format.md「行の分け方」に従い、Mode の 2 ビットをどちらも固定のビットにした。`reverse_when` でマスクの向きを ea のモードから決める書き方もできるが、PRM は向きを Mode field で決めているので、Mode field で分けた。
  - Mode field の文（「predecrement addressing mode」「postincrement or control addressing mode」）から、各行の `modes` を、dr ごとの表（p.389）で値が書かれている行のうち Mode field に合うものだけにした。Mode field と ea のモードが合わないワード（たとえば Mode = 10 で ea が -(An)）は未定義になる。PRM にその組の定めは無い。
- **dr = 0 で Mode = 00・01**: p.388「If the effective address is the predecrement mode, only a register- to-memory operation is allowed.」と、p.389 の Memory-to-Register の表で -(An) が「—」なので、行を書いていない（未定義）。
- **使えるモード**:
  - dr = 1、Mode = 0x: `predecrement` だけ。
  - dr = 1、Mode = 1x: p.389 の Register-to-Memory の表で値が書かれている行から -(An) を除いたもの（(An)、(d16,An)、an_index、(xxx).W、(xxx).L）。(An)+ と PC の行は表で「—」。
  - dr = 0、Mode = 1x: p.389 の Memory-to-Register の表で値が書かれている行（(An)、(An)+、(d16,An)、an_index、(xxx).W、(xxx).L、(d16,PC)、pc_index）。Dn・An・-(An)・#<data> は「—」。
  - p.389 の 2 つの表には脚注も印も無い。
- **動的のリスト**: p.390 の表の Dynamic の行「0 r r r 0 0 0 0」から、REGISTER LIST の 8 ビットを `0 kreg:3 0000` にした（0 は PRM が書いた値なので固定のビット）。`kreg` は「the integer data register number」（p.390）で、`file: d`。マスクを持つレジスターとして読むだけなので `access: r`。マスクの形は「the same as for the static list」「in the least significant eight bits」（p.390）で、表には関係しない。
- **静的のリスト**: `register_list` の `files` は、p.390 の表の左（ビット 7）から右（ビット 0）の順。Static, –(An) は `[fp7 … fp0]`、Static, (An)+, or Control は `[fp0 … fp7]`。レジスターの名前 `fp0`〜`fp7` は、表の「FP0」〜「FP7」を小文字にした（レジスターの種類 `fp`、S14）。
- **名前とサイズ**: Assembler Syntax（p.387）「FMOVEM.X < list > , < ea >」「FMOVEM.X Dn, < ea >」「FMOVEM.X < ea > , < list >」「FMOVEM.X < ea > ,Dn」と Attributes「Format = (Extended)」から、`size: x`、`asm` は `fmovem.x {list},{ea}`、`fmovem.x {kreg},{ea}` など。Assembler Syntax の 3 行目は「FMOVEM.X < ea > , < list > FMOVEM.X < ea > ,Dn」と、2 つの書き方が 1 行に続けて印刷されている。
- **ea の access**: dr = 1 は `w`、dr = 0 は `r`（Operation「Register List → Destination」「Source → Register List」、p.387）。
- 静的のリストが 00000000（レジスターを 1 つも選ばない）のワードの定めは、データレジスターのページ（p.387〜392）には無い（Control Registers の p.395 には「At least one register must be specified.」がある）。今の行では未定義にしていない。

### 食い違いと、気づいたこと

- **FMUL・FNEG の図**: 命令のページの図（p.397、p.401）と命令の形の一覧（p.591）は同じ並びで、OPMODE は 7 ビットの欄。Opmode の値は文（p.399、p.403）にある: FMUL 0100011、FNEG 0011010。どちらも `fpu` のほかの行の Opmode と違う（下の「重なり」）。
- **FSMUL・FDMUL、FSNEG・FDNEG**: Opmode の表（p.399、p.403）に値があるが、Assembler Syntax の「*Supported by MC68040 only」（p.396、p.400）と modeled-scope.md の X3 から書いていない。
- **Dn の脚注**: FMUL（p.398）・FNEG（p.402）の表は「Dn*」で、脚注「*Only if < fmt > is byte, word, long, or single.」がある。`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。An だけ「—」。
- **Coprocessor ID field の文**: FMUL（p.398〜399）・FNEG（p.402〜403）・FMOVEM（p.389〜390、p.394〜395）の Instruction Fields には無い（FNOP の p.405 にはある）。図には欄があるので、`cpid: {kind: unsigned}` で書いた。
- **Packed の脚注**: FMUL（p.398）は「*This encoding will cause an unimplemented data type exception in the MC68040 to allow emulation in software.」、FNEG（p.402）は「*This encoding will cause an unimplemented data type exception to allow emulation in software.」（CPU が書かれていない。S14 の FADD と同じ）。値には関係しない。
- **FMUL の行き先**: Operation「Source x FPn → FPn」（p.396）から、FADD と同じく `dst` を `rw` に上書きした。Assembler Syntax（p.396）にオペランドが 1 つの書き方は無く、Destination Register field（p.399）も「Specifies the destination floating- point data register.」だけ。
- **FNEG のオペランドが 1 つの書き方**: 「FNEG.X FPn」（p.400）。p.403 の Destination Register field に「If the single register syntax is used, Motorola assemblers set the source and destination fields to the same value.」があるので、S14 の FACOS などと同じく行は分けていない。
- **FMOVEM の Description（p.387、p.393）**: 「connot generate a new exception」と印刷されている。p.394 の Floating-Point Status Register は「thedestinationlist」と空白が抜けている。値には関係しない。
- **FMOVEM の p.388**: postincrement の段落で「After each register is stored, the address register is incremented by 12」と、読み込みの話なのに「stored」と書かれている。値には関係しない。
- **FMUL の Assembler Syntax（p.396）**: 「*FrMUL < fmt > < ea > ,FPn」と、< fmt > の前の「.」が抜けている。68040 だけの書き方で、書いていない。

### 書き方で選んだこと（確かめてほしいこと）

- FMUL・FNEG の書き方は S14〜S17 と同じ（ワードの型 `fp_gen_ea`・`fp_gen_reg`、R/M = 0 の ea は `reserved`（000000。p.398・p.402「If R/M = 0, this field is unused and should be all zeros.」）、R/M = 0 は `size: x` で `.x` を付ける）。
- FMOVEM の Mode field で行を分け、各行の `modes` を Mode field に合わせて狭めたこと（上）。Mode field と ea のモードが合わないワードを未定義にしてよいか、確かめてほしい。
- **重なり**（テストは走らせていない）: FMOVEM の 2 ワード目は `11...` で始まり、`fpu` のほかの行の 2 ワード目（`010`・`000`・`011`・`10x`）と分かれる。FMOVEM の 6 行どうしは、2 ワード目のビット 13〜11（dr と Mode）で分かれる。FMUL（0100011）・FNEG（0011010）を S16〜S18 の Opmode の一覧（0000000 FMOVE を含む）に足しても、どれも違う。

## S20（FREM、FSCALE、FScc、FSGLDIV、FSGLMUL、FSIN）

読んだページ: p.406〜422、p.587、p.589、p.590、p.593、p.102（PDF のページ番号）

- p.102（表 3-23）は、FScc の Description「as described in Table 3-23 Floating-Point Conditional Tests」（p.412）から読み足した。値は、すでにある値の表 `fp_condition`（S15）と同じ 32 個だった。
- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.587 の FATANH・FTAN・FETOX・FTWOTOX・FTENTOX、p.589 の FGETEXP・FGETMAN・FMOD、p.590 の FSINCOS・FCMP・FTST・FABS・FADD、p.593 の cpScc・FBcc・cpBcc・cpSAVE・FSAVE）は書いていない（書き直してもいない）。

書いたもの（どれも `instructions/fpu.yaml`）:

- `frem`（2 行。R/M = 1・0。ビット 6〜0 は 0100101）
- `fscale`（2 行。R/M = 1・0。0100110）
- `fs{cc}`（1 行）
- `fsgldiv`（2 行。R/M = 1・0。0100100）
- `fsglmul`（2 行。R/M = 1・0。0100111）
- `fsin`（2 行。R/M = 1・0。0001110）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。FREM・FSCALE・FSGLDIV・FSGLMUL・FSIN の Source Specifier field（p.408、p.411、p.416、p.419、p.422）は `fp_format` と同じ 7 つの値。FScc の Conditional Predicate は `fp_condition`、Attributes「Size = (Byte)」（p.412）の字 b はサイズの表にある。

書かずに残した命令: 無い。

### 食い違い: FScc の 2 ワード目の CONDITIONAL PREDICATE

- 命令のページの図（p.413）は、2 ワード目のビット 15〜6 が 0、ビット 5〜0 が 1 つの枠「CONDITIONAL PREDICATE」。
- 命令の形の一覧の図（p.593）は、「CONDITIONAL PREDICATE」の字がビット 5〜2 のあたりに寄っていて、ビット 1 とビット 0 の下に縦線で区切った空の枠があるように見える（どこまでが欄か、ビット 1・0 が何かが読み取れない）。S15 で書き留めた FBcc の p.593 の図（CONDITIONAL PREDICATE の枠がビット 5〜1 で、ビット 0 の枠が無いように見える）と似た崩れ方。
- 決まりのとおり命令のページの図（p.413）で、`0000000000 cc:6` と書いた。このとおり書いても `fpu` のほかの行とビット列が同じにならない（1 ワード目のビット 8〜6 が 001 の行は、ほかに無い）。
- p.413 の Conditional Predicate field の文は「Specifies one of 32 conditional tests as defined in 3.6.2 Conditional Testing.」、p.412 の Description は「any one of the 32 floating-point conditional tests as described in Table 3-23」。32 個は 6 ビットの欄と合う。

### 食い違いと、気づいたこと

- **FREM・FSCALE・FSGLDIV・FSGLMUL・FSIN の図**: 命令のページの図（p.407、p.410、p.415、p.418、p.421）と命令の形の一覧（p.589、p.589、p.589、p.590、p.587）は、どれも同じ並びで、ビット 6〜0 の値も同じ。
- **Dn の脚注**: 5 つの命令の表（p.408、p.411、p.416、p.419、p.422）は、どれも「Dn*」で、脚注「*Only if < fmt > is byte, word, long, or single.」がある。`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。An だけ「—」。
- **FScc の使えるモード**: p.413 の表で値が書かれている行は Dn、(An)、(An)+、-(An)、(d16,An)、(d8,An,Xn) などモード 110 の 4 行、(xxx).W、(xxx).L。An・#<data>・PC の 4 行は「—」。表に脚注は無い。文は「Only data alterable addressing modes can be used」（p.413）で、表と合う。
- **FScc の 1 ワード目**: `1111 cpid 001 ea` で、`fpu` のほかの行（ビット 8〜6 が 000、01x、100、101）と分かれる。FDBcc（S15 で書かずに残した。このセッションでは p.337 を読んでいないので、1 ワード目の並びは確かめていない）や、これから書く命令で 1 ワード目のビット 8〜6 が 001 になるものがあれば、FScc の `modes`（An＝モード 001 も、モード 111 の 010・011・100 も入っていない）と重なるかを確かめる必要がある。今の FScc の `modes` には、どちらも入っていない。
- **オペランドが 1 つの書き方**: FSIN だけ「FSIN.X FPn」（p.420）があり、p.422 の Destination Register field に「If the single register syntax is used, Motorola assemblers set the source and destination fields to the same value.」がある。S14 の FACOS などと同じく行は分けていない。FREM・FSCALE・FSGLDIV・FSGLMUL の Assembler Syntax（p.406、p.409、p.414、p.417）は `<ea>,FPn` と `FPm,FPn` の 2 つだけ。
- **行き先の access**: Operation から、FREM「IEEE Remainder of (FPn ÷ Source) → FPn」（p.406）、FSCALE「FPn x INT(2Source) → FPn」（p.409）、FSGLDIV「FPn ÷ Source → FPn」（p.414）、FSGLMUL「Source x FPn → FPn」（p.417）は `dst` を `rw` に上書きした。FSIN「Sine of Source → FPn」（p.420）は型の既定の `w`。
- **FSCALE の Operation（p.409）**: 「FPn x INT(2Source) → FPn」と印刷されていて、2 の上付きの Source が並んで見える（Description は「multiplying the destination by 2^Source」）。値には関係しない。
- **FScc の flow**: BSUN の例外（p.412「Set if the NAN condition code is set and the condition selected is an IEEE nonaware test」、p.413 の NOTE）は条件の検査の結果なので `next` にした。
- **FREM・FSGLDIV・FSGLMUL の 68040 の形**: 見出しは MC6888X, M68040FPSP（FREM）と MC6888X, MC68040（FSGLDIV・FSGLMUL）。3 つとも、命令のページに FSxxx・FDxxx の Opmode や「*Supported by MC68040 only」の書き方は無い。
- **誤植**（値には関係しない）: p.407「qotient」、p.414「trancated」、p.417「multipliction」。FREM の Operation Table（p.406）の右下は「NAN†2」と、注の印に「†」が付いて見える（注は 1〜3 の数だけ）。FREM の注 3 は表のどこにも番号が付いていないように見える。

### 書き方で選んだこと（確かめてほしいこと）

- FREM・FSCALE・FSGLDIV・FSGLMUL・FSIN の書き方は S14〜S19 と同じ（ワードの型 `fp_gen_ea`・`fp_gen_reg`、R/M = 0 の ea は `reserved`（000000。各命令の Effective Address field「If R/M = 0, this field is unused and should be all zeros.」）、R/M = 0 は `size: x` で `.x` を付ける）。
- FScc は、S15 の FBcc と同じく `name: "fs{cc}"` で、Conditional Predicate を `fp_condition` で引いた。2 ワード目のビット 15〜6 は図で 0 と決まっているので固定のビットにした。`asm` は Assembler Syntax「FScc. < size > < ea >」と Attributes「Size = (Byte)」から `fs{cc}.b {ea}`。`size: b`（モードに即値は無いので、長さには使わない）。
- **重なり**（テストは走らせていない）: 新しい Opmode（0100101 FREM、0100110 FSCALE、0100100 FSGLDIV、0100111 FSGLMUL、0001110 FSIN）は、S14〜S19 の Opmode（0000000、0000001、0000011、0000110、0001000、0001010、0001100、0001101、0010000、0010100、0010101、0010110、0011000、0011001、0011010、0011100、0011101、0011110、0011111、0100000、0100010、0100011、0101101、0111000）のどれとも違う。

## S21（FSINCOS、FSINH、FSQRT、FSUB、FTAN）

読んだページ: p.423〜440、p.585、p.587、p.590、p.591（PDF のページ番号）

- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.585 の TBLS・TBLSN・LPSTOP・FMOVECR・FINT・FINTRZ、p.587 の FATANH・FSIN・FETOX・FTWOTOX・FTENTOX、p.590 の FSGLMUL・FCMP・FTST・FABS・FADD、p.591 の FDIV・FMOVE・FMUL・FNEG）は書いていない（書き直してもいない）。

書いたもの（どれも `instructions/fpu.yaml`）:

- `fsincos`（2 行。R/M = 1・0。2 ワード目のビット 6〜3 は 0110、ビット 2〜0 は FPc）
- `fsinh`（2 行。R/M = 1・0。ビット 6〜0 は 0000010）
- `fsqrt`（2 行。R/M = 1・0。0000100）
- `fsub`（2 行。R/M = 1・0。0101000）
- `ftan`（2 行。R/M = 1・0。0001111）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。5 つの命令の Source Specifier field（p.425、p.429、p.432、p.436、p.440）は `fp_format` と同じ 7 つの値で、字（L・S・X・P・W・D・B）もすでにサイズの表（values か pending）にある。

書かずに残した命令: 無い。

### 食い違いと、気づいたこと

- **図**: 5 つの命令とも、命令のページの図（p.424、p.428、p.431、p.435、p.439）と命令の形の一覧（p.590、p.585、p.591、p.591、p.587）は同じ並びで、ビット 6〜0（FSQRT・FSUB は OPMODE の欄、ほかは固定の値）も同じ。FSQRT・FSUB の OPMODE の値は Opmode field（p.433、p.437）から取った。
- **FSINCOS の図の欄の名前**: 命令のページ（p.424）は「DESTINATION REGISTER, FPs」と「DESTINATION REGISTER FPc」、一覧（p.590）は「DESTINATION REGISTER」と「DESTINATION REGISTER, FPc」で、「,」の位置と FPs の字の有無が違う。欄の位置と幅は同じなので、値には関係しない。
- **Dn の脚注**: 5 つの命令の表（p.425、p.428、p.432、p.436、p.440）は、どれも「Dn*」で、脚注「*Only if < fmt > is byte, word, long, or single.」がある。`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。An だけ「—」。
- **FSQRT・FSUB の Source Specifier の 011（P）**: 「Packed-Decimal Real (P)*」で、脚注「*This encoding will cause an unimplemented data type exception in the MC68040 to allow emulation in software.」（p.432、p.436）。68040 の話（X3）なので、表には当てていない（`fp_format` の注と同じ）。
- **FSQRT・FSUB の 68040 の形**: Opmode field の 1000001 FSSQRT・1000101 FDSQRT（p.433）、1101000 FSSUB・1101100 FDSUB（p.437）と、Assembler Syntax の「*FrSQRT」「*FrSUB」（*Supported by MC68040 only、p.430、p.434）は範囲外（X3）で書いていない。
- **FTAN の見出しの CPU**: 「MC6888X/004SW」（p.438〜440）で、ほかの命令（FSIN・FSINH・FSINCOS など）の「MC6888X, M68040FPSP」と書き方が違う。MC6888X の命令なので I3 に入ると読んで書いた（範囲に入るかで迷った命令として残す）。
- **FSINCOS の FPc と FPs が同じとき**: p.423「If FPs and FPc are specified to be the same register, the cosine result is first loaded into the register and then is overwritten with the sine result.」、p.426「If FPc and FPs specify the same floating-point data register, the sine result is stored in the register, and the cosine result is discarded.」。名前もオペランドの数も並びも変わらないので、`equal_fields` で行を分けず、`note` に書いた。
- **FSINCOS の R/M = 0 で、ソースが行き先のどちらかと同じとき**: p.426「If R/M = 0 and the source register field is equal to either of the destination register fields, the input operand is taken from the specified floating-point data register, and the appropriate result is written into the same register.」。これも書き方は変わらないので行は分けていない。
- **FSINCOS の Description（p.423）**: 「Loads the sine and cosine results into the destination floating-point data register.」と単数で書かれているが、Operation と図は FPs・FPc の 2 つ。値には関係しない。
- **FSQRT の Description（p.430）**: 「FSFSQRT and FDFSQRT will round the result ...」と書かれていて、Opmode field（p.433）の名前「FSSQRT」「FDSQRT」と違う（誤植と見える）。範囲外の 68040 の形の名前なので、値には関係しない。また「register.Operation Table:」と、Operation Table の見出しが文に続いて印刷されている。
- **FSUB の Destination Register field（p.437）**: オペランドが 1 つの書き方の文は無く、Assembler Syntax（p.434）も `<ea>,FPn` と `FPm,FPn` の 2 つだけ。

### 書き方で選んだこと（確かめてほしいこと）

- **FSINCOS はワードの型を使わず、2 ワード目を直接書いた**。`fp_gen_ea`・`fp_gen_reg` はビット 6〜0 を 1 つの欄 `op:7` として持ち、`fix` で欄の一部だけを固定することはできないため（ビット 2〜0 が FPc の欄）。R/M = 1 は `"010 fmt:3 fps:3 0110 fpc:3"`、R/M = 0 は `"000 src:3 fps:3 0110 fpc:3"`。欄の読み方（`fmt` は `fp_format`、レジスターは `file: fp`）はワードの型と同じにした。
- **FSINCOS の asm**: Assembler Syntax「FSINCOS. < fmt > < ea > ,FPc,FPs」「FSINCOS.X FPm,FPc,FPs」（p.423）の並びのとおり、`fsincos.{fmt} {ea},{fpc},{fps}` と `fsincos.x {src},{fpc},{fps}`。FPs・FPc の access は、Operation「Sine of Source → FPs」「Cosine of Source → FPc」（p.423）から、どちらも `w`。
- **行き先の access**: FSUB は Operation「FPn – Source → FPn」（p.434）から `dst` を `rw` に上書きした。FSINH「Hyperbolic Sine of Source → FPn」（p.427）、FSQRT「Square Root of Source → FPn」（p.430）、FTAN「Tangent of Source → FPn」（p.438）は型の既定の `w`。
- **オペランドが 1 つの書き方**: FSINH・FSQRT・FTAN の「.X FPn」（p.427、p.430、p.438）は、S14 の FACOS と同じく Destination Register field の文（p.429、p.433、p.440）から、2 つの欄が等しいワードと同じと読み、行は分けていない。
- **重なり**（テストは走らせていない）: 新しい Opmode（0000010 FSINH、0000100 FSQRT、0101000 FSUB、0001111 FTAN）と、FSINCOS の 0110000〜0110111（ビット 6〜3 が 0110）は、S14〜S20 の Opmode（0000000、0000001、0000011、0000110、0001000、0001010、0001100、0001101、0001110、0010000、0010100、0010101、0010110、0011000、0011001、0011010、0011100、0011101、0011110、0011111、0100000、0100010、0100011、0100100、0100101、0100110、0100111、0101101、0111000）のどれとも重ならない。

## S22（FTANH、FTENTOX、FTRAPcc、FTST、FTWOTOX）

読んだページ: p.441〜454、p.586、p.587、p.590、p.594、p.102（PDF のページ番号）

- p.102（表 3-23）は、FTRAPcc の Conditional Predicate field「Specifies one of 32 conditional tests as described in 3.6.2 Conditional Testing.」（p.448）と Description（p.447）から読み足した（S15 の FBcc、S20 の FScc と同じ）。値は、すでにある値の表 `fp_condition` と同じ 32 個だった。FTRAPcc の行の `source` に入れた。
- 命令の形の一覧のページのうち、このセッションの命令ではないもの（p.586 の FLOGNP1・FETOXM1・FATAN・FASIN、p.587 の FATANH・FSIN・FTAN・FETOX、p.590 の FSGLMUL・FSINCOS・FCMP・FABS・FADD、p.594 の cpRESTORE・FRESTORE・FDBcc・cpDBcc）は書いていない（書き直してもいない）。

書いたもの（どれも `instructions/fpu.yaml`）:

- `ftanh`（2 行。R/M = 1・0。ビット 6〜0 は 0001001）
- `ftentox`（2 行。R/M = 1・0。0010010）
- `ftrap{cc}`（3 行。Mode 010・011・100）
- `ftst`（2 行。R/M = 1・0。0111010）
- `ftwotox`（2 行。R/M = 1・0。0010001）

値の表・サイズの表・ワードの型・モードの表には、足したものは無い。4 つの命令の Source Specifier field（p.443、p.446、p.451、p.454）は `fp_format` と同じ 7 つの値で、字（L・S・X・P・W・D・B）もすでにサイズの表（values か pending）にある。FTRAPcc の Conditional Predicate は `fp_condition`、Attributes「Size = (Word, Long)」（p.447）の字 w・l はサイズの表にある。

書かずに残した命令: 無い。

### 食い違いと、気づいたこと

- **図**: 5 つの命令とも、命令のページの図（p.442、p.445、p.448、p.450、p.453）と命令の形の一覧（p.586、p.587、p.594、p.590、p.587）は同じ並びで、ビット 6〜0（FTRAPcc は 1 ワード目のビット 5〜3 の 111 と MODE、2 ワード目のビット 15〜6 の 0）も同じ。
- **Dn の脚注**: FTANH・FTENTOX・FTST・FTWOTOX の表（p.442、p.445、p.450、p.453）は、どれも「Dn*」で、脚注「*Only if < fmt > is byte, word, long, or single.」がある。`{mode: dn, when: {fmt: [b, w, l, s]}}` で書いた。An だけ「—」。FTST の文「Only data addressing modes can be used」（p.450）も表と合う。
- **FTST の Source Specifier の 011（P）**: 「Packed-Decimal Real (P)*」で、脚注「*This encoding will cause an unimplemented data type exception in the MC68040 to allow emulation in software.」（p.451）。68040 の話（X3）なので、表には当てていない。
- **FTRAPcc の Attributes とサイズの無い形**: Attributes は「Size = (Word, Long)」（p.447）だけだが、Assembler Syntax には「FTRAPcc」（サイズの字なし）もあり、Mode 100「The instruction has no operand.」（p.448）に当たる。Mode 100 の行には `size` キーを書かず、`asm` は `ftrap{cc}`（S10 の TRAPcc の 100 の行と同じ書き方）。
- **FTRAPcc の図の続くワードの書き方**: p.448 は「16-BIT OPERAND OR MOST SIGNIFICANT WORD OF 32-BIT OPERAND (IFNEEDED)」「LEAST SIGNIFICANT WORD OR 32-BIT OPERAND (IF NEEDED)」、p.594 は 1 行目が「(IF NEEDED)」。2 行目の「OR 32-BIT」は「OF 32-BIT」の誤植と見える。続くワードの数（1 ワードか 2 ワード）は Mode field（p.448）と Description「placed in the word(s) following the conditional predicate word」（p.447）から取ったので、値には関係しない。
- **FTRAPcc と FScc の 1 ワード目**: FTRAPcc の 1 ワード目（`1111 cpid 001 111 mmm`、mmm は 010・011・100）は、FScc（S20、`1111 cpid 001 ea`）の ea が 111・010〜100 のワードと同じビット列だが、FScc の `modes` に pc_displacement・pc_index・immediate は無いので重ならない。p.594 の FDBcc（`1111 cpid 001 001 rrr`。S15 で書かずに残した）も、モード 001 なので FTRAPcc とは分かれる。
- **FTRAPcc の flow**: Operation「If Condition True Then TRAP」、Description「If the selected condition is not true, there is no operation performed and execution continues with the next instruction」（p.447）から、S10 の TRAPcc と同じく `trap` にした。BSUN の例外（p.447〜448）は条件の検査の結果。
- **p.594 の cpRESTORE と FRESTORE**: どちらも 1 ワード目のビット 8〜6 が 101 の同じ図。このセッションの命令ではないので、見ただけで何もしていない。
- **Operation Table の値**（表の値には関係しない）: FTENTOX（p.444）と FTWOTOX（p.452）の Infinity の「–」の欄は「+ 0.0」。
- **誤植**（値には関係しない）: p.449「differfromtheother」（空白が抜けている）。

### 書き方で選んだこと（確かめてほしいこと）

- **FTST の Destination Register**: p.451「this field is treated in the same manner for FTST as for the other arithmetic instructions, even though the destination register is not modified. This field should be set to zero to maintain compatibility with future devices; however, the floating-point unit does not signal an illegal instruction trap if it is not zero.」。Assembler Syntax（p.449「FTST. < fmt > < ea >」「FTST.X FPm」）にオペランドとして出ず、PRM は 0 にするべきとだけ書いて、0 でないときの意味（オペランドかどうか）を定めていないと読み、modeled-scope.md の D4 のとおり `reserved`（000）にした。ワードの型 `fp_gen_ea`・`fp_gen_reg` の `dst` を、行の `fields` の `dst: {kind: reserved, value: "000"}` で上書きした。ただし PRM は「0 でなくても illegal instruction にならない」とはっきり書いているので、0 でないワードを未定義にするのが D4 の意図どおりかは確かめてほしい。
- **FTST の asm**: `ftst.{fmt} {ea}` と `ftst.x {src}`（Assembler Syntax の FPm は Source Specifier の欄、p.451「If R/M = 0, specifies the source floating-point data register.」）。
- **FTRAPcc の行の分け方**: S10 の TRAPcc と同じく、Mode を固定のビットにして 3 行。即値は `{kind: immediate, bits: 16, words: 1}` と `{kind: immediate, bits: 32, words: 2}`。名前は `"ftrap{cc}"`、`asm` は `ftrap{cc}.w #{data}`・`ftrap{cc}.l #{data}`・`ftrap{cc}`。ほかの Mode の値（000・001・101〜111）は未定義。
- **行き先の access**: FTANH「Hyperbolic Tangent of Source → FPn」（p.441）、FTENTOX「10^Source → FPn」（p.444）、FTWOTOX「2^Source → FPn」（p.452）は型の既定の `w`。
- **オペランドが 1 つの書き方**: FTANH・FTENTOX・FTWOTOX の「.X FPn」（p.441、p.444、p.452）は、S14 の FACOS と同じく Destination Register field の文（p.443、p.446、p.454）から、2 つの欄が等しいワードと同じと読み、行は分けていない。
- **重なり**（テストは走らせていない）: 新しい Opmode（0001001 FTANH、0010010 FTENTOX、0111010 FTST、0010001 FTWOTOX）は、S14〜S21 の Opmode（0000000、0000001、0000010、0000011、0000100、0000110、0001000、0001010、0001100、0001101、0001110、0001111、0010000、0010100、0010101、0010110、0011000、0011001、0011010、0011100、0011101、0011110、0011111、0100000、0100010、0100011、0100100、0100101、0100110、0100111、0101000、0101101、0110000〜0110111、0111000）のどれとも重ならない。

## S00e（モード: displacement の欄の address）

読んだページ: p.42〜71（PDF のページ番号）

- 変えた 2 つのモード（`pc_displacement`、`pc_index`）の `source` のページは、どれも p.42〜71 の中なので、読み足したページは無い。

書いたもの: `modes.yaml` の次の 2 つの欄に `address: true` を足した。`source` は変えていない。命令の行は書いていない。書かずに残したものは無い。

- **pc_displacement の `disp`**（displacement、base: extension、16 ビット）: 2.2.11（p.54）「The address of the operand is the sum of the address in the program counter (PC) and the sign-extended 16-bit displacement integer in the extension word.」、GENERATION「EA = (PC) + d16」。起点（PC = 拡張ワードのアドレス）と変位の和だけでアドレスが決まる。
- **pc_index の `({bd},pc)` の形の `bd`**（BS = 0、IS = 1、I/IS = 000）: 2.5.1 の表（p.65）で BR = PC、Xn = S、bd = A の組は「PC Relative with Constant Index」。2.5（p.63）「When an element is suppressed, it has an effective value of zero」から、実効アドレスは PC（最初の拡張ワードのアドレス、p.56・p.63）と bd の和だけ。

### 書かなかった欄（address に当たらないと読んだもの）

- **pc_index の短い拡張ワードの 2 つの形の `disp`**: PC と disp の和に、索引（Xn.SIZE*SCALE）が足される（p.55「the sum of the address in the PC, the sign-extended displacement integer ..., and the sized, scaled, and sign-extended index operand」）。
- **pc_index の BS = 0 で IS = 0、I/IS = 000 の形の `bd`**（`({bd},pc,{xr}.{xs}*{scale})`）: 和に Xn が足される（p.56、p.65 の「PC Relative with Constant and Variable Index」）。
- **pc_index の BS = 0 のメモリー間接の形の `bd`**（`([{bd},pc,...])`、`([{bd},pc],...)` など 6 つ）: PC と bd（と Xn）の和は中間のポインター（IMP）のアドレスで、オペランドのアドレスは IMP の中身（と Xn・od）から決まる（p.57〜58、p.66〜68）。table-format.md の「その和の所のメモリーを読んでアドレスを決める形」に当たる。
- `displacement` の欄がほかのモードには無い（`an_displacement`・`an_index` の変位は `signed`、BS = 1（ZPC）の `bd` と `od` は `signed`。S00c・S00d のまま）。

### 確かめてほしいこと

- **pc_index の `({bd},pc)`**: S00d の `({bd})`・`({bd},zpc)` と同じく、2.2.13（p.56）の GENERATION「EA = (PC) + (Xn) + bd」はモード全体の式で、この形での和は p.65 の表と p.63 の「抑止された要素の値は 0」から読んだ。形ごとに見る（table-format.md「どれも、モード全体の計算の式ではなく、形ごとに見ます」）ので書いたが、S00d の件を外すなら、こちらも同じ扱いにしてほしい。
- **BS = 0、BD SIZE = Null（01）の `(pc)` の形**（p.65 の「PC Relative」）: オペランドのアドレスは最初の拡張ワードのアドレスそのものだが、変位の欄が無いので `address` を書ける欄が無い（S00c の「書式について確かめたいこと」と同じ件）。そのまま残した。

## S00f（規則の表: 読み方の size）

読んだページ: p.90、129、130、159、163、164、572（PDF のページ番号）

- 規則は `bcc_displacement` の 1 つだけ。規則の `source` は p.129、130。
- この規則を使う行は `base.yaml` の `b{cc}`（source: 90、129、130、572）、`bra`（source: 159、572）、`bsr`（source: 163、164、572）の 3 つ。

書いたもの: `rules.yaml` の `bcc_displacement` のバージョン `mc68020` の 2 つの読み方に `size` を足した。

- **`"00000000"`（extension: 16）に `size: w`**: Attributes「Size = (Byte, Word, Long*)」（p.129）と、Description「If the 8-bit displacement field in the instruction word is zero, a 16-bit displacement (the word immediately following the instruction) is used.」（p.129）。
- **`"11111111"`（extension: 32）に `size: l`**: 同じ Attributes の Long*（脚注「*(MC68020, MC68030, and MC68040 only)」）と、Description「If the 8-bit displacement field in the instruction word is all ones ($FF), the 32-bit displacement (long word immediately following the instruction) is used.」（p.129）。
- 構文の行（Assembler Syntax「Bcc < label >」）にサイズの字は無い。table-format.md の「構文の行には字が無く、命令の属性のサイズと文とで読み方ごとに決まっている」場合として読んだ。Byte は欄の値をそのまま使う読み方（規則の表に無い値）に当たり、規則の表には書く所が無い（出力でも字を付けない）。
- BRA（p.159）と BSR（p.163）の Attributes「Size = (Byte, Word, Long*)」「*(MC68020, MC68030, MC68040 only)」と Description の 16 ビット（the word）・32 ビット（long word）の文も Bcc と同じで、3 つの行で読み方ごとのサイズは食い違わない。この 2 ページを字を決めるのに使ったので、規則の `source` に p.159、163 を足した（[129, 130, 159, 163]）。
- p.130・164（Instruction Fields と NOTE）、p.572（命令の形の一覧の図）、p.90（表 3-19）は読んだが、サイズを定める字や文は無いので `source` には足していない。p.130・164・572 の図と文の 16 ビット・32 ビットの位置は、p.129・159・163 と合っている。
- サイズの表（`sizes.yaml`）で、`w` は bits 16・words 1、`l` は bits 32・words 2。`extension: 16`（16 / 16 を切り上げて 1 ワード）、`extension: 32`（2 ワード）と合う。字と Word・Long の対応は、サイズの表の字（その `source` の p.59、64）に従った。このセッションでは p.59、60、64 は読んでいない。
- 3 つの行の `asm`（`"b{cc} {disp}"`、`"bra {disp}"`、`"bsr {disp}"`）は、名前にサイズの字が無いので、この `size` が出力に使われる行に当たる。

書かなかったもの: 無い（規則の読み方は 2 つとも、PRM がサイズを定めていた）。68000 のバージョンは S03 のとおり書いていない（今回の対象外。`size` とは関係しない）。ほかの行や表は変えていない。

## S00g（例外ベクターの表）

読んだページ: p.628、p.629（PDF のページ番号）。ほかに `sizes.yaml`（サイズの字を選ぶため）。

書いたもの: `vectors.yaml`（新しいファイル）。表 B-1（p.629）の 39 行すべて。ほかの表は変えていない。書かずに残した行は無い。

- **`source` は [629] だけ**: p.628（B.1 の文）は、表の前の文として `holds` を決めるために読んだが、ベクターの中身（何が入るか）を書いた文は無く、表の値はどれも p.629 から取った。p.628 から入れた値は無いので、`source` には並べていない。p.628 の文は、下の CPU ごとの注にだけ使った。

### 決めたこと（確かめてほしいこと）

- **`size: l`**: 表のオフセットが、番号 1 つにつき 4 バイトずつ増える（000、004、008、…、0E8）。サイズの表で 32 ビット（4 バイト）の字は `l` と `s`。`s` は浮動小数点の単精度（`sizes.yaml` のコメント、p.309 の (S)）なので、`l` を選んだ。読んだページには、ベクターの中身が long word だと書いた文は無い。字を決めたのは、オフセットの差だけ。
- **`holds`**:
  - ベクター 0「Reset Initial Interrupt Stack Pointer」は `stack`（割り当ての字から）。
  - ベクター 1「Reset Initial Program Counter」は `code`（割り当ての字から。リセットのとき実行を始めるアドレス）。
  - 「(Unassigned, Reserved)」の 3 行（12、16〜23、59〜63）は `reserved`。
  - ほかの行（例外の名前の行と、64〜255「User Defined Vectors (192)」）は `code`。p.628・p.629 には、ベクターに例外の処理を始めるアドレスが入るとは書いていない。table-format.md の `code` の意味（その例外のとき実行を始めるアドレス）を、例外の名前が割り当てられた行に当てた。とくに 64〜255 は、割り当てが「User Defined」で、何の例外に使うかも中身も読んだページに無い。予約ではないので `code` にしたが、決め直す場合は直してほしい。
- **59〜63 と 64〜255 のオフセット**: 表には「0ECD0FC」「100D3FC」と印刷されている。番号の欄が範囲（59–63、64–255）で、ほかの範囲の行（16–23 の「040–05C」、32–47 の「080–0BC」）が「最初–最後」なので、「D」を範囲の区切り（–）が化けた字と読み、0x0EC〜0x0FC、0x100〜0x3FC とした。どちらも、ほかの行と同じく「番号 × 4」になっている（59 × 4 = 0x0EC、63 × 4 = 0x0FC、64 × 4 = 0x100、255 × 4 = 0x3FC）。
- **`assignment` の字は、表に印刷されたとおり**にした。次の 2 つは、字が化けているか、空白が入っているように見えるが、直していない。
  - 32〜47「TRAP #0 D 15 Instruction Vectors」: 「D」は、上と同じく「–」が化けた字（TRAP #0–15）に見える。
  - 10「Line 1010 Emulator (Unimplemented A- Line Opcode)」: 「A- Line」の間に空白がある（11 は「F-Line」）。
  - 出力のコメントに使うので、直すかどうかは決めてほしい。

### CPU ごとの注（`assignment` に含めていないもの）

- **55**: 表（p.629）は「FP Unimplemented Data Type (Defined for MC68040)」。table-format.md の決まりで、「(Defined for MC68040)」は `assignment` に含めず、「FP Unimplemented Data Type」とした。
- **13**: p.628 の文が「vector 13, the coprocessor protocol violation vector, only applies to the MC68020, MC68EC020, MC68030, and MC68EC030」と書いている。表には注が無いので、`assignment` はそのまま。p.628 は、ほかにも「Many of these vector assignments are processor specific」「Refer to the appropriate user's manual to determine which exception type is applicable to a specific processor」と書くだけで、どのベクターをどの CPU が使うかは、13 と 55 のほかは読んだページに無い。
