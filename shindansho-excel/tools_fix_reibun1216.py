"""12/16：「例：…」の色を直す（12/15に [Color15] にしたら、Excel では青く見えた）。
このファイルは色の一覧（パレット）がExcel標準から変えてあり、[Color15]＝青（#0066CC）、[Color16]＝ごく薄い灰（#D9D9D9）。
標準のままの [Color7]＝薄い灰（#C0C0C0）にする。文字の色ではなく表示形式の色のまま（入力中に灰色にならないため）。
    python3 shindansho-excel/tools_fix_reibun1216.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl
from openpyxl.styles.numbers import NumberFormat

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
for cf in ws.conditional_formatting:
    for r in cf.rules:
        f = r.dxf.numFmt.formatCode if r.dxf is not None and r.dxf.numFmt is not None else ""
        for old in ("[Color15]", "[Color16]"):
            if old in (f or ""):
                r.dxf.numFmt = NumberFormat(numFmtId=r.dxf.numFmt.numFmtId, formatCode=f.replace(old, "[Color7]"))
                done.append(str(cf.sqref))
if done:
    wb.save(SRC)
    print(f"直しました（{len(done)}か所）")
else:
    print("すでに直してあります")
