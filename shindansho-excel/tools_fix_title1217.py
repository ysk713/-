"""診断書・指示書の表題「診　断　書」「指　示　書」を2ポイント大きくする（利用者 2026-12-17「「診断書」「指示書」はあと２ポイント大きく」）。
18pt → 20pt。行の高さも字に合わせて 29.5 → 33 にする。何度かけても同じになる。
"""
import copy
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
done = []
for name, addr, row in (("診断書", "A2", 2), ("指示書", "A1", 1)):
    ws = wb[name]
    c = ws[addr]
    if c.font.sz < 20:
        f = copy.copy(c.font)
        f.sz = 20
        c.font = f
        done.append(f"{name}!{addr}")
    if (ws.row_dimensions[row].height or 0) < 33:
        ws.row_dimensions[row].height = 33
        done.append(f"{name}!行{row}")
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
