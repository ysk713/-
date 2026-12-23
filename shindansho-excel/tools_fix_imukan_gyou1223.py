"""医務官氏名の上に、何も入れない細い行（14行目）を入れる（利用者 2026-12-23「医務官氏名の上にも細い行を挿入して。」）。
下の表の番地を動かさないため、生年月日（8行目）と職員コード・続柄（9行目）を1行（8行目）にまとめて1行あけ、
10〜14行目を1行ずつ上げた。15行目（医務官氏名）から下は動かない。
- 8行目：生年月日 D:F ／ 職員コード G｜H:I ／ 続柄 J｜K:L（姓・名・旧姓の欄と縦がそろう）
- 「入力値」シートの番地は動かさず、読みに行く先だけ直す。何度かけても同じになる。
"""
import re
import sys
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.worksheet.cell_range import CellRange, MultiCellRange

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
if ws["J8"].value == "続柄":
    print("すでに直してあります")
    sys.exit()
ATTR = ("font", "fill", "border", "alignment", "protection", "number_format")
COLS = "ABCDEFGHIJKLMNOP"
CODE = {"E9": "H8", "H9": "K8"}


def new(col, row):
    a = CODE.get(f"{col}{row}")
    return a or (f"{col}{row - 1}" if 10 <= row <= 14 else f"{col}{row}")


def sub(m):
    d1, col, d2, row = m[2], m[3], m[4], int(m[5])
    t = re.fullmatch(r"([A-P])(\d+)", new(col, row))
    return f"{m[1]}{d1}{t[1]}{d2}{t[2]}"


OWN = re.compile(r"(?<![!A-Za-z$\d])()(\$?)([A-P])(\$?)(9|1[0-4])(?![\d(])")
FAR = re.compile(r"(入力!)(\$?)([A-P])(\$?)(9|1[0-4])(?!\d)")


def shift(f, own):
    p = re.split(r'("[^"]*")', f)
    for i in range(0, len(p), 2):
        p[i] = FAR.sub(sub, p[i])
        if own:
            p[i] = OWN.sub(sub, p[i])
    return "".join(p)


def area(sq):
    out = []
    for r in str(sq).split():
        a = CellRange(r)
        if a.max_col <= 16 and 9 <= a.min_row <= 14:
            assert a.max_row <= 14, r
            if a.min_row == 9:
                r = {"E9": "H8", "E9:F9": "H8:I8", "H9": "K8", "H9:I9": "K8:L8"}[r]
            else:
                a.shift(row_shift=-1)
                r = a.coord
        else:
            assert a.min_col > 16 or a.max_row < 9 or a.min_row > 14, r
            if r == "D8:I8":
                r = "D8:F8"
        out.append(r)
    return " ".join(out)


n = 0
for sh in wb:
    for row in sh.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                v = shift(c.value, sh is ws)
                if v != c.value:
                    c.value = v
                    n += 1
merges = [str(m) for m in ws.merged_cells.ranges if 8 <= m.min_row <= 14 and m.max_col <= 16]
for m in merges:
    ws.unmerge_cells(m)


def look(dst, src):
    for a in ATTR:
        setattr(ws[dst], a, copy(src[a]))


st = {k: {a: copy(getattr(ws[k], a)) for a in ATTR} for k in ("G9", "D8", "E9", "F9", "H9", "I9", "J9", "P9")}
val = {k: ws[k].value for k in ("E9", "H9")}
# 8行目
ws["A8"].value = "生年月日（西暦）\n例：1980/4/1、S55.4.1"
for c in "GJ":
    ws[f"{c}8"].value = None
    look(f"{c}8", st["G9"])
ws["G8"].value, ws["J8"].value = "職員コード", "続柄"
for c, s in (("H", "E9"), ("I", "F9"), ("K", "H9"), ("L", "I9"), ("M", "J9"), ("N", "J9"), ("O", "J9"), ("P", "P9")):
    ws[f"{c}8"].value = None
    look(f"{c}8", st[s])
ws["H8"].value, ws["K8"].value, ws["M8"].value = val["E9"], val["H9"], "続柄は、家族のときだけ選ぶ"
ws.row_dimensions[8].height = 30
for m in ("A8:C8", "D8:F8", "H8:I8", "K8:L8", "M8:P8"):
    ws.merge_cells(m)
# 10〜14行目 → 9〜13行目
for r in range(10, 15):
    for c in COLS:
        ws[f"{c}{r - 1}"].value = ws[f"{c}{r}"].value
        look(f"{c}{r - 1}", {a: getattr(ws[f"{c}{r}"], a) for a in ATTR})
    ws.row_dimensions[r - 1].height = ws.row_dimensions[r].height
for m in merges:
    if CellRange(m).min_row >= 10:
        ws.merge_cells(area(m))
for c in COLS:
    ws[f"{c}14"].value = None
    look(f"{c}14", {a: getattr(ws[f"{c}6"], a) for a in ATTR})
ws.row_dimensions[14].height = 4
old = ws.conditional_formatting
ws.conditional_formatting = ConditionalFormattingList()
for cf in old:
    for r in cf.rules:
        r.formula = [shift(str(f), True) for f in r.formula]
        ws.conditional_formatting.add(area(cf.sqref), r)
for dv in ws.data_validations.dataValidation:
    dv.sqref = MultiCellRange(area(dv.sqref))
    for k in ("formula1", "formula2"):
        if getattr(dv, k):
            setattr(dv, k, shift(str(getattr(dv, k)), True))
wb.save(SRC)
print(f"医務官氏名の上に細い行を入れました（式の読み先の直し {n}か所）")
