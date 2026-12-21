"""入力シートの入力欄（ロックしていない欄）から「縮小して全体を表示」を外す。
Excel では、この設定と中央揃えが重なった欄に入力している間、入力枠が行の横いっぱいに広がって、
となりの欄が消えたように見える（利用者 2026-12-18「用量に数字を入れるとセルが横に広がる」）。
何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
for row in ws.iter_rows():
    for c in row:
        if c.alignment.shrink_to_fit and not c.protection.locked:
            al = copy(c.alignment); al.shrink_to_fit = False
            c.alignment = al
            done.append(c.coordinate)
wb.save(SRC)
print(f"{len(done)}か所の「縮小して全体を表示」を外しました" if done else "すでに直してあります")
