"""第5回の2の手直し：「用法から1日の回数が分からない」の新しい条件は、用法が空の行には出さない
（用法の抜けは「用法」として別に知らせ、抜けが多い行は「未入力の欄が多い」とまとめるため）。"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if 'AND(AL24&""<>"",AE24=""' in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    a = f'AND(AE{r}="",DX{r}="",Y{r}=0,NOT(OR('
    assert ac.count(a) == 1, r
    ws[f"AC{r}"] = ac.replace(a, f'AND(AL{r}&""<>"",AE{r}="",DX{r}="",Y{r}=0,NOT(OR(')
wb.save(DST)
print("直しました：", DST)
