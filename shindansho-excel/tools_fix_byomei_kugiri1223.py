"""病名の欄と服用薬の表の間に、何も入れない細い行を入れる（利用者 2026-12-23「数字の場合は、かなり上までさがすのか？
2型糖尿病などを病名にいれると、下で反応した。」）。
Excel のオートコンプリートが、日数などに「2」と打つと上の病名「2型糖尿病」を補っていた。間の20行目は、隠した古い案内の行で、空白の行ではなかった。
20行目の古い案内を消し、結合を外して、細い空白の行にする（どの式も20行目のA〜P列は見ていない）。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
if ws["A20"].value is None and not ws.row_dimensions[20].hidden:
    print("すでに直してあります")
    sys.exit()
for m in [str(m) for m in ws.merged_cells.ranges if m.min_row == m.max_row == 20 and m.max_col <= 16]:
    ws.unmerge_cells(m)
for c in "ABCDEFGHIJKLMNOP":
    ws[f"{c}20"].value = None
    for a in ("font", "fill", "border", "alignment", "protection", "number_format"):
        setattr(ws[f"{c}20"], a, copy(getattr(ws[f"{c}6"], a)))
ws.row_dimensions[20].hidden = False
ws.row_dimensions[20].height = 4
wb.save(SRC)
print("病名と服用薬の表の間を、空白の細い行にしました")
