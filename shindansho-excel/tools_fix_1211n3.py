"""2026-12-11 毎晩の試用 第3回で見つかったものを直す。

1. 薬品名に頻用薬と違う規格（「2.5mg」など）が書いてあるときは、頻用薬シートの規格（1つだけのもの。「配合」は除く）を
   含有量に自動で入れない（含有量を空けたのに「レボセチリジン錠2.5mg5mg」と印刷され、
   ④の「薬品名の規格と含有量の欄が違う」と、ℹの「両方に同じ規格」が、入れていない含有量について出ていた）。
2. 日数に小数（「30.5」）を入れたときは④で知らせる（「30.5日分」とそのまま印刷されていた）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "日数は整数で" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

pats = [f"{d}{u}" for d in range(10) for u in ("mg", "g", "μg", "µg", "mcg", "%")]
arr = "{" + ",".join(f'"{p}"' for p in pats) + "}"
for r in range(24, 34):
    cb = ws[f"CB{r}"].value
    assert cb.startswith(f'=IF(CA{r}=0,"",'), r
    has = f'SUMPRODUCT(--ISNUMBER(SEARCH({arr},SUBSTITUTE(ASC(入力!B{r}&"")," ",""))))>0'
    cbv = f'SUBSTITUTE(ASC(INDEX(頻用薬!$C$2:$C$2500,CA{r})&"")," ","")'
    nm = f'SUBSTITUTE(ASC(入力!B{r}&"")," ","")'
    # 名前に頻用薬の規格がそのまま入っているか（「2.5mg」の中の「5mg」は別の規格とみなす）
    inname = (f'IF(ISNUMBER(SEARCH({cbv},{nm})),IF(SEARCH({cbv},{nm})=1,TRUE,'
              f'NOT(ISNUMBER(FIND(MID({nm},SEARCH({cbv},{nm})-1,1),"0123456789.")))),FALSE)')
    ws[f"CB{r}"] = f'=IF(CA{r}=0,"",IF(AND({has},INDEX(頻用薬!$C$2:$C$2500,CA{r})&""<>"配合",NOT({inname})),"",' + cb[len(f'=IF(CA{r}=0,"",'):] + ")"
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    j = f"入力値!J{r}"
    ws[f"AC{r}"] = ac[:-1] + f'&IF(AND(AE{r}="",ISNUMBER({j})),IF(AND(N({j})>0,ROUND(N({j}),0)<>N({j})),"日数は整数で（例：30）・",""),"")' + ")"

wb.save(DST)
print("直しました：", DST)
