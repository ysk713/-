"""診断書・指示書の文字を全体に1ポイント大きくする（利用者 2026-12-17「１ポイント文字を全体的に大きくできるか？」）。
文字が欄からはみ出さないよう、文字のある行は字の大きさの割合だけ高くする。何度かけても同じになる。
    python3 shindansho-excel/tools_fix_moji1217.py && python3 shindansho-excel/tools_build.py
"""
import copy
from pathlib import Path
import openpyxl

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
SHEETS = {"診断書": (42, range(15, 25)), "指示書": (36, range(13, 23))}
DRUG_ROW = 60

# 「1日3回まで」を8ポイントに縮める条件付き書式は、欄を広げたのでやめる（印刷で小さすぎた）
from openpyxl.formatting.formatting import ConditionalFormattingList
removed = 0
for name in SHEETS:
    ws = wb[name]
    keep = ConditionalFormattingList()
    for cf in ws.conditional_formatting:
        for rule in cf.rules:
            if rule.dxf and rule.dxf.font and rule.dxf.font.sz and "回まで" in "".join(rule.formula or []):
                removed += 1
                continue
            keep.add(str(cf.sqref), rule)
    ws.conditional_formatting = keep
if removed:
    print(f"小さくする条件付き書式を{removed}つやめました")

if wb["診断書"]["B15"].font.sz >= 11:
    wb.save(SRC)
    print("字の大きさはすでに直してあります")
    raise SystemExit
n = 0
for name, (last, drug_rows) in SHEETS.items():
    ws = wb[name]
    for r in range(1, last + 1):
        sizes = []
        for c in range(1, 8):
            cell = ws.cell(r, c)
            if cell.font is not None and cell.font.sz:
                f = copy.copy(cell.font)
                if cell.value is not None:
                    sizes.append(f.sz)
                f.sz = f.sz + 1
                cell.font = f
                n += 1
        h = ws.row_dimensions[r].height
        if r in drug_rows:
            ws.row_dimensions[r].height = DRUG_ROW
        elif h and h > 8 and sizes:
            s = max(sizes)
            ws.row_dimensions[r].height = round(h * (s + 1) / s + 0.4, 1)
wb.save(SRC)
print(f"{n}か所の字を大きくしました")
