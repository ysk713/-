"""2026-12-13 毎晩の試用 第5回で見つかったものを直す。

1. 薬品名に「フェキソフェナジン塩酸塩錠60mg「サワイ」」と会社名まで書き、会社名の欄にも「サワイ」と入れると、
   診断書・指示書に「…60mg「サワイ」 「サワイ」」と会社名が2回印刷された
   → 薬品名にすでに同じ会社名の「」があれば、会社名の欄の分は付けない。④の「どちらか一方に」は、
   違う会社名が2つあるとき（どちらが正しいか分からないとき）だけ出す。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
iv = wb["入力値"]
done = 0
for r in range(24, 34):
    clean = f'SUBSTITUTE(SUBSTITUTE(TRIM(SUBSTITUTE(DG{r}&"","　"," ")),"「",""),"」","")'
    b = iv[f"B{r}"].value
    o = f'=IF(OR({clean}="",TRIM(DH{r}&"")=""),'
    n = f'=IF(OR({clean}="",TRIM(DH{r}&"")="",ISNUMBER(FIND("「"&{clean}&"」",DH{r}&""))),'
    if n not in b:
        assert b.startswith(o), (r, "B")
        iv[f"B{r}"] = n + b[len(o):]; done += 1
    ac = ws[f"AC{r}"].value
    cl2 = f'SUBSTITUTE(SUBSTITUTE(TRIM(SUBSTITUTE(入力値!DG{r}&"","　"," ")),"「",""),"」","")'
    o = f'IF(AND(TRIM(入力値!DG{r}&"")<>"",ISNUMBER(FIND("「",入力値!DH{r}&""))),'
    n = f'IF(AND(TRIM(入力値!DG{r}&"")<>"",ISNUMBER(FIND("「",入力値!DH{r}&"")),NOT(ISNUMBER(FIND("「"&{cl2}&"」",入力値!DH{r}&"")))),'
    if n not in ac:
        assert ac.count(o) == 1, (r, "AC")
        ws[f"AC{r}"] = ac.replace(o, n); done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
