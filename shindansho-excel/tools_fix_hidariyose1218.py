"""入力シートの入力欄（ロックしていない欄）の中央揃えを左揃えにする。
Mac 版 Excel では、中央揃えの欄に入力している間、入力枠が行の横いっぱいに広がって、となりの欄が消えたように見える
（利用者 2026-12-18 の画面写真：用量・変更不可の欄で広がり、左揃えの用法の欄では広がらない）。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
done = []
for row in ws.iter_rows():
    for c in row:
        if type(c).__name__ != "MergedCell" and not c.protection.locked and c.alignment.horizontal in ("center", "centerContinuous", "distributed"):
            al = copy(c.alignment); al.horizontal = "left"
            c.alignment = al
            done.append(c.coordinate)
wb.save(SRC)
print(f"{len(done)}か所を左揃えにしました" if done else "すでに直してあります")
