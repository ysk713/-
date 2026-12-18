"""入力シートの発行日を、ほかの欄と同じ見た目にする（利用者 2026-12-17「発行日を赤く囲わなくて赤い文字じゃなくてもよい」「（最初に入力）も不要」）。
見出しは「① 発行日」だけにする。
見出し「① 発行日（最初に入力）」を赤い字から黒い字に、発行日の欄（D3:I3）の赤い太枠をほかの欄と同じ灰色の細い枠にする。何度かけても同じになる。
"""
import copy
import sys
from pathlib import Path
import openpyxl
from openpyxl.styles import Border, Side

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
c = ws["A3"]
if c.font.color is not None and c.font.color.rgb == "FFC00000":
    f = copy.copy(c.font)
    f.color = None
    c.font = f
    done.append("入力!A3 の字を黒に")
if c.value != "① 発行日":
    c.value = "① 発行日"
    done.append("入力!A3 の見出しを「① 発行日」に")
thin = Side(style="thin", color="FF808080")
for col in "DEFGHI":
    cell = ws[f"{col}3"]
    b = cell.border
    want = Border(left=thin if col == "D" else b.left, right=thin if col == "I" else b.right, top=thin, bottom=thin)
    if any(s.color is not None and s.color.rgb == "FFC00000" for s in (b.left, b.right, b.top, b.bottom)):
        cell.border = want
        done.append(f"入力!{col}3 の枠")
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
