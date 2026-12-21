"""週末の厳しいチェック 第6回（2026-12-20）で見つかったものを直す。何度かけても同じ結果になる。

1. 薬品名の途中の空白（第3回の続き）：「ビラノア OD錠 20mg」「アムロジピン 錠「サワイ」」のように、空白のうしろに
   規格や会社名が続くと頻用薬が見つからなかった。→ 「錠」「カプセル」までの名前で頻用薬を探して決める。
2. 後発品によくある「〜Na錠」「〜Naテープ」（例：ロキソプロフェンNaテープ）は、頻用薬の「〜ナトリウム〜」として探す
   （印刷は書いたとおり「Na」のまま）。
3. 含有量の JAU：全角「１０，０００ＪＡＵ」、コンマなし「5000JAU」、小文字「2,000jau」も、
   印刷は「10,000 JAU」の形にそろえ、④で「規格にない」と言わない。
4. 「印刷で3行になる」の知らせの中の【後発品変更不可】を、【会社変更不可】のときにも合う言い方に直す。
"""
import openpyxl

SRC = "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
L = "頻用薬!$A$2:$A$2500"
n = 0


def g(x):
    return (f'(COUNTIF({L},{x}&"*")+COUNTIF({L},"?*"&{x}&"*")'
            f'+IFERROR(COUNTIF({L},LEFT({x},FIND("錠",{x}))&"*"),0)'
            f'+IFERROR(COUNTIF({L},LEFT({x},FIND("カプセル",{x})+3)&"*"),0)'
            f'+IFERROR(COUNTIF({L},LEFT({x},FIND("テープ",{x})+2)&"*"),0))')


for r in range(24, 34):
    t = f'TRIM(SUBSTITUTE(CLEAN(入力値!DH{r}&""),"　"," "))'
    ns = f'SUBSTITUTE({t}," ","")'
    nat = f'SUBSTITUTE({t},"Na","ナトリウム")'
    nan = f'SUBSTITUTE({ns},"Na","ナトリウム")'
    new = (f'=IF({t}="","",IF({g(t)}>0,{t},IF({g(ns)}>0,{ns},IF({g(nat)}>0,{nat},IF({g(nan)}>0,{nan},{t})))))')
    assert len(new) < 8000, len(new)
    v = ws[f"AY{r}"].value
    if v != new:
        assert v.startswith('=IF(OR(ISERROR(FIND(" ",TRIM(SUBSTITUTE(CLEAN(入力値!DH'), (r, v[:80])
        ws[f"AY{r}"] = new
        n += 1

    # 3. 含有量の確かめ（CD）：JAU は数字にして「#,##0JAU」の形でも比べる
    c = f'SUBSTITUTE(UPPER(ASC(TRIM(入力値!C{r})))," ","")'
    num = f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({c},"JAU",""),",",""),"，","")'
    add = f'+IFERROR(IF(RIGHT({c},3)="JAU",COUNTIF(OFFSET(頻用薬!$C$1,CA{r},0,1,5),TEXT(--{num},"#,##0")&"JAU"),0),0)'
    v = ws[f"CD{r}"].value
    if add not in v:
        key = '&"（*")>0,"","含有量（"'
        assert v.count(key) == 1, (r, v)
        ws[f"CD{r}"] = v.replace(key, '&"（*")' + add + '>0,"","含有量（"')
        n += 1

    # 4. 知らせの言い回し
    v = ws[f"EY{r}"].value
    old = "12字くらいまで（変更不可の行は【後発品変更不可】で1行使う）"
    if old in v:
        ws[f"EY{r}"] = v.replace(old, "12字くらいまで（変更不可の行は【…変更不可】の表示で1行使う）")
        n += 1

sj = wb["指示書"]
for r in range(13, 21):
    x = f'TRIM(CLEAN(INDEX(入力値!$C$24:$C$33,入力!$DB${r + 11})))'
    old = f'IF(AND(RIGHT({x},3)="JAU",ISERROR(FIND(" ",{x}))),SUBSTITUTE({x},"JAU"," JAU"),{x})'
    u = f'SUBSTITUTE(UPPER(ASC({x}))," ","")'
    num = f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({u},"JAU",""),",",""),"，","")'
    new = f'IF(RIGHT({u},3)="JAU",IFERROR(TEXT(--{num},"#,##0")&" JAU",{x}),{x})'
    v = sj[f"C{r}"].value
    if new in v:
        continue
    assert v.count(old) == 1, (r, v[:300])
    sj[f"C{r}"] = v.replace(old, new)
    assert len(sj[f"C{r}"].value) < 8000
    n += 1

if n:
    wb.save(SRC)
print(f"第6回の直し：{n}か所")
