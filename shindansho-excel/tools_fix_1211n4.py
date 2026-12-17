"""2026-12-11 毎晩の試用 第4回で見つかったものを直す。

1. 薬品名が錠・カプセルなのに単位が mg・g・μg・mL のときは④で知らせる
   （フェキソフェナジン錠60mg に用量60・単位mg と入れると、診断書が「1回60mg（1日120mg）」、
   指示書の1日使用量が「120mg」になり、それでも✅になっていた）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "錠・カプセルの薬は単位を" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    nb = f'入力値!B{r}&""'
    u = f'TRIM(ASC(AA{r}&""))'
    m = (f'&IF(AND(AE{r}="",OR(ISNUMBER(SEARCH("錠",{nb})),ISNUMBER(SEARCH("カプセル",{nb}))),'
         f'OR({u}="mg",{u}="g",{u}="μg",{u}="µg",{u}="mL",{u}="ml")),'
         f'"錠・カプセルの薬は単位を「錠」「カプセル」に（用量は1回の錠数）・","")')
    ws[f"AC{r}"] = ac[:-1] + m + ")"

wb.save(DST)
print("直しました：", DST)
