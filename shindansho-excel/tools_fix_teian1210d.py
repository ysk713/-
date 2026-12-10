"""提案12/10の2の手直し：「薬品名が途中まで」の知らせを、名前のあとが数字の候補（「シムビコートタービュヘイラー30吸入」など）でも出さない。"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if '"水和物*","0*"' in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

DIGITS = ',"0*","1*","2*","3*","4*","5*","6*","7*","8*","9*","(*","（*"'
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    old = '"水和物*"}'
    assert ac.count(old) == 2, (r, ac.count(old))
    ws[f"AC{r}"] = ac.replace(old, '"水和物*"' + DIGITS + "}")

wb.save(DST)
print("直しました：", DST)
