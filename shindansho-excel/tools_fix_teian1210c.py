"""提案12/10の7の手直し：「分n」だけの用法の知らせ。

・知らせに実際に書いた「分1」「分2」などを出す（いつも「分3」と出ていたため）。
・⑤で購送できない行（注射薬など）には出さない（含有量の知らせと同じ扱い）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if '"用法が「"&LEFT(' in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    al = f'TRIM(ASC(AL{r}&""))'
    old1 = f'IF(AND(LEFT({al},1)="分",'
    old2 = '"用法が「分3」だけ（「毎食後」「1日3回食後」のように）・"'
    assert ac.count(old1) == 1 and ac.count(old2) == 1, r
    ac = ac.replace(old1, f'IF(AND(AE{r}="",LEFT({al},1)="分",')
    ac = ac.replace(old2, f'"用法が「"&LEFT({al},2)&"」だけ（「毎食後」「1日3回食後」のように）・"')
    ws[f"AC{r}"] = ac

wb.save(DST)
print("直しました：", DST)
