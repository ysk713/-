"""2026-12-11 毎晩の試用 第2回で見つかったものを直す。

1. 含有量の「mcg」「µ」（マイクロ記号）を「μg」「μ」にそろえる
   （「0.75mcg」が頻用薬の規格「0.75μg」と別物とみなされ、④で止まっていた）。
2. 単位の半角「ｶﾌﾟｾﾙ」を「カプセル」と読む（「1ｶﾌﾟｾﾙ」と印刷され、④に意味の分からない「剤形」と出ていた）。
3. 薬品名が錠なのに単位がカプセル（またはその逆）のときは④で知らせる
   （OD錠に「C」と入れると指示書が「1カプセル」になっていた）。
4. 含有量が数字だけ（「9」）のときは④で単位を書くよう知らせる。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
if "単位が薬品名と合わない" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    # 1. mcg・µ
    c = wv[f"C{r}"].value
    a = f'IF(ISTEXT(W{r}),'
    b = f',"－","-"),W{r})'
    assert c.count(a) == 1 and c.count(b) == 1, r
    c = c.replace(a, a + "SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(").replace(b, f',"－","-"),"mcg","μg"),"MCG","μg"),"µ","μ"),W{r})')
    wv[f"C{r}"] = c
    # 2. ｶﾌﾟｾﾙ
    f = wv[f"F{r}"].value
    t = f',DN{r}))'
    assert f.endswith(t), r
    dn = f'TRIM(DN{r}&"")'
    wv[f"F{r}"] = f[: -len(t)] + f',IF(OR({dn}="ｶﾌﾟｾﾙ",{dn}="ｶﾌﾟ",{dn}="カプ"),"カプセル",DN{r})))'
    # 3・4
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    nb = f'入力値!B{r}&""'
    m3 = (f'&IF(AND(AE{r}="",OR(AND(ISNUMBER(SEARCH("錠",{nb})),NOT(ISNUMBER(SEARCH("カプセル",{nb}))),TRIM(AA{r}&"")="カプセル"),'
          f'AND(ISNUMBER(SEARCH("カプセル",{nb})),NOT(ISNUMBER(SEARCH("錠",{nb}))),TRIM(AA{r}&"")="錠"))),'
          f'"単位が薬品名と合わない（錠とカプセル）・","")')
    m4 = (f'&IF(AND(AE{r}="",TRIM(入力値!C{r}&"")<>"",ISNUMBER(IFERROR(VALUE(TRIM(入力値!C{r}&"")),""))),'
          f'"含有量に単位（例：9mg）・","")')
    ws[f"AC{r}"] = ac[:-1] + m3 + m4 + ")"

wb.save(DST)
print("直しました：", DST)
