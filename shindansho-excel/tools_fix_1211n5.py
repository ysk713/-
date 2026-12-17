"""2026-12-11 毎晩の試用 第5回で見つかったものを直す。

1. 用法に「（夕は半錠）」「半分」と書いたときは④で知らせる
   （「朝夕食後（夕は半錠）」・用量1 で「1回1錠（1日2錠）」と、用法と合わない量が✅のまま印刷されていた）。
2. 用法に「7日間」「30日分」と書き、その日数が日数の欄と違う（または日数が空）ときは④で知らせる
   （「1日3回 7日間」・日数30 で、診断書に「1日3回 7日間 … 30日分」と食い違ったまま✅になっていた）。
   「21日間服用後7日間休薬」のような周期の用法は対象外。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "用法に「半錠」" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    al = f'ASC(AL{r}&"")'
    m1 = (f'&IF(AND(AE{r}="",OR(ISNUMBER(SEARCH("半錠",{al})),ISNUMBER(SEARCH("半分",{al}))),'
          f'(LEN({al})-LEN(SUBSTITUTE({al},"錠","")))<2),'
          f'"用法に「半錠」など量の違い（量が違うときは朝・昼・夕・寝る前の欄に。用法は「朝夕食後」）・","")')
    m2 = ""
    for k in ("日間", "日分"):
        p = f'SEARCH("{k}",{al})'
        n = (f'IFERROR(--MID({al},{p}-3,3),IFERROR(--MID({al},{p}-2,2),--MID({al},{p}-1,1)))')
        m2 += (f'&IFERROR(IF(AND(AE{r}="",ISNUMBER({p}),NOT(ISNUMBER(SEARCH("休薬",{al}))),'
               f'NOT(ISNUMBER(SEARCH("服用後",{al}))),{n}>1,{n}<>N(V{r})),'
               f'"用法の「"&{n}&"{k}」と日数の欄が違う（日数は日数の欄に。用法は「1日3回」のように回数だけ）・",""),"")')
    ws[f"AC{r}"] = ac[:-1] + m1 + m2 + ")"

wb.save(DST)
print("直しました：", DST)
