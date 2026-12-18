"""診断書のいちばん上「（原本は医薬品購送申込時に本省へ送付、写しは患者保管）」を赤い字・黄色いマーカーにする
（利用者 2026-12-18「診断書の、上の原本、写しを赤い文字にして」「全部文字は赤くして、黄色いマーカーにする」）。
黄色が文字の部分だけに付くよう、結合を A1:G1 から D1:G1（右寄せ）に狭める。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.styles import PatternFill

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["診断書"]
if "A1:G1" in [str(m) for m in ws.merged_cells.ranges]:
    a = ws["A1"]
    v, font, al = a.value, copy(a.font), copy(a.alignment)
    ws.unmerge_cells("A1:G1")
    a.value = None
    ws["D1"].value = v
    ws["D1"].font, ws["D1"].alignment = font, al
    ws.merge_cells("D1:G1")
c = ws["D1"]
assert "原本は医薬品購送申込時に本省へ送付、写しは患者保管" in str(c.value), c.value
f = copy(c.font); f.color = "FFE02020"; f.b = True
c.font = f
for col in "DEFG":
    ws[f"{col}1"].fill = PatternFill("solid", fgColor="FFFFFF00")
wb.save(SRC)
print("診断書の上の注意書きを赤い字・黄色いマーカーにしました")
