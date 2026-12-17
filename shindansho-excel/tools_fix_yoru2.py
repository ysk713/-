"""夜通しの試用 第2回（2026-12-09 夜）で見つかった問題を直す。
  ⑤で購送できないと分かった薬（注射・軟膏・坐薬・ガスを使う吸入薬など）にも、④で「剤形」を入れるよう求めていた
  （直しても購送できないので無駄な手間） → ⑤に当たった行では④の「剤形・」を出さない。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru2.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    old = f'IF(AND(入力値!I{r}="",NOT(OR('
    new = f'IF(AND(入力値!I{r}="",AE{r}="",NOT(OR('
    if new in ac:
        raise SystemExit("すでに直してあります（何もしませんでした）")
    assert ac.count(old) == 1 and '"剤形・"' in ac[ac.index(old):ac.index(old) + 400], r
    assert f"AC{r}" not in ws[f"AE{r}"].value and f"AD{r}" not in ws[f"AE{r}"].value
    ws[f"AC{r}"] = ac.replace(old, new)
wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
