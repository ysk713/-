"""フリガナの欄（E6・H6）を直そうとしたとき、自動入力の式が見えないようにする（利用者 2026-12-23
「かんじゃのふりがなを直すときに式がでてくる」）。セルの保護の「表示しない」を付ける（ロックは外したままなので打ち直せる）。
シートの保護がかかっているあいだだけ効く。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
if not ws.protection.sheet:
    raise SystemExit("入力シートが保護されていない（「表示しない」が効かない）")
n = 0
for a in ("E6", "H6"):
    c = ws[a]
    if c.protection.locked or not c.protection.hidden:
        p = copy(c.protection); p.locked = False; p.hidden = True
        c.protection = p
        n += 1
hint = "氏名を打つと自動で入ります（違うときは欄を選び、はじめから打ち直す。ひらがなでも可）"
if ws["J6"].value != hint:
    ws["J6"].value = hint
    n += 1
if n:
    wb.save(SRC)
print(f"{n}か所を直しました" if n else "すでに直してあります")
