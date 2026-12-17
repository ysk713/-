"""2026-12-13 毎晩の試用 第4回で見つかったものを直す。

1. 用量に「0」と入れても④がOKで、診断書・指示書に「1回0錠（1日0錠）」と印刷された
   → 用量が0以下のときは④で「用量が0（1回に使う量を入れる）」と知らせる。
2. ④で空欄の欄を「剤形・」のように名前だけで並べていたため、続く知らせとつながって
   「剤形・同じ薬・同じ含有量・同じ用法の行がほかにもある」「剤形・薬品名の規格と含有量の欄が違う」
   と読めた → 空欄の欄は「剤形（空欄）・」のように（空欄）を付ける（含有量・用法・用量・単位・剤形）。
   あわせて、抜けが多い行を「未入力の欄が多い（n か所）」とまとめる判定（AD列）では「（空欄）」の字数を数えない。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
done = 0
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    # 1. 用量0
    anchor = '"用量が数字として読めない（例：1、0.5、1/2）・","")'
    add = f'&IF(AND(AE{r}="",Y{r}=0,ISNUMBER(U{r}),N(U{r})<=0),"用量が0（1回に使う量を入れる）・","")'
    if add not in ac:
        assert ac.count(anchor) == 1, (r, "用量0")
        ac = ac.replace(anchor, anchor + add); done += 1
    # 2. 空欄の欄に（空欄）
    for w in ["含有量", "用法", "用量", "単位", "剤形"]:
        o = f'"{w}・",""'
        n = f'"{w}（空欄）・",""'
        if n not in ac:
            assert ac.count(o) == 1, (r, w)
            ac = ac.replace(o, n); done += 1
    ws[f"AC{r}"] = ac
    ad = ws[f"AD{r}"].value
    o = f'LEN(AC{r})<=5*'
    n = f'LEN(SUBSTITUTE(AC{r},"（空欄）",""))<=5*'
    if n not in ad:
        assert ad.count(o) == 1, (r, "AD")
        ws[f"AD{r}"] = ad.replace(o, n); done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
