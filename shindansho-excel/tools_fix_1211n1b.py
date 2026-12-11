"""第1回の2の手直し：「1〜2錠」のような幅のある用量（頓服でよく使う。夜5で決めたとおり印刷する）には
「用量が数字として読めない」を出さない。"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if 'FIND("〜",入力値!E24&"")' in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    a = f'IF(AND(AE{r}="",入力値!E{r}&""<>"",Y{r}=0,NOT(ISNUMBER(U{r})),'
    assert ac.count(a) == 1, r
    rng = f'NOT(OR(ISNUMBER(FIND("〜",入力値!E{r}&"")),ISNUMBER(FIND("～",入力値!E{r}&"")),ISNUMBER(FIND("~",入力値!E{r}&"")))),'
    ws[f"AC{r}"] = ac.replace(a, a + rng)
wb.save(DST)
print("直しました：", DST)
