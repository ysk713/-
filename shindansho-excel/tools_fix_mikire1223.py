"""入力シートで、計算で出る長い文が見切れないようにする（利用者 2026-12-23「病名の候補が多くなると、字が見切れる。
シート全体で、見切れそうなら、上下にうごくようにできないか」）。
Excel は、計算で出る文や結合した欄では行の高さを自動で変えない（マクロは使わない決まり）。そのため
1. 長くなる欄の行を、よく出る長さが入る高さにする。
2. それでも入りきらない長さのときは、途中で切って「…（続きあり…）」と出す（黙って見切れないように）。
3. 行の高さを手で変えられるようにする（シートの保護で「行の書式設定」を許す）。
何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
HEIGHTS = {1: 48, 11: 36, 12: 36, 17: 40, 22: 60, 36: 48, 38: 32, 39: 64, 40: 48, 42: 60}
LIMITS = {  # 欄：（入る字数、続きの知らせ）
    "A17": (125, "…（続きあり。ほかの欄も▼で候補が出ます）"),
    "A22": (135, "…（続きあり。その欄の▼で全部出ます）"),
    "E36": (160, "…（続きあり。上から直すと出ます）"),
    "E39": (220, "…（続きあり。上から直すと出ます）"),
    "E40": (160, "…（続きあり。上から直すと出ます）"),
    "A42": (205, "…（続きあり）"),
}
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
n = 0
for r, h in HEIGHTS.items():
    if (ws.row_dimensions[r].height or 0) < h:
        ws.row_dimensions[r].height = h
        n += 1
for a, (lim, tail) in LIMITS.items():
    c = ws[a]
    if "…（続きあり" not in c.value:
        f = c.value[1:]
        c.value = f'=IF(LEN({f})>{lim},LEFT({f},{lim})&"{tail}",{f})'
        if len(c.value) > 8000:
            raise SystemExit(f"{a} の式が長すぎる")
        n += 1
    if not c.alignment.wrap_text:
        al = copy(c.alignment); al.wrap_text = True
        c.alignment = al
        n += 1
if ws.protection.formatRows:  # True＝禁止
    ws.protection.formatRows = False
    n += 1
if n:
    wb.save(SRC)
print(f"{n}か所を直しました" if n else "すでに直してあります")
