"""フリガナの欄を氏名の真下にそろえる（利用者 2026-12-23「縦はそろえたほうがよい。」）。
Excel のオートコンプリートは「同じ列で、空白をはさまずに続いている欄」だけを探す（Microsoft の Range.AutoComplete の説明）。
そこで氏名（5行目）とフリガナの間に、何も入れない細い行（6行目）をはさむ。フリガナと職員氏名の間は生年月日の行（E・H・K列が空）で切れる。
- 6〜12行目（A〜P列）を1行ずつ下げ、もとの細いすき間（13行目）を使う。14行目から下は動かない。
- 入力値シートの番地・右の計算用の列は動かさず、読みに行く先だけ直す。
何度かけても同じになる。
"""
import re
import sys
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.worksheet.cell_range import MultiCellRange

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
if ws["A7"].value and "フリガナ" in str(ws["A7"].value):
    print("すでに直してあります")
    sys.exit()
ATTR = ("font", "fill", "border", "alignment", "protection", "number_format")
COLS = "ABCDEFGHIJKLMNOP"


def down(m):
    return f"{m[1]}{int(m[2]) + 1}"


OWN = re.compile(r"(?<![!A-Za-z$\d])(\$?[A-P]\$?)(6|7|8|9|10|11|12)(?![\d(])")  # 入力シートの中の書き方
FAR = re.compile(r"(入力!\$?[A-P]\$?)(6|7|8|9|10|11|12)(?!\d)")


def shift(f, own):
    p = re.split(r'("[^"]*")', f)
    for i in range(0, len(p), 2):
        p[i] = FAR.sub(down, p[i])
        if own:
            p[i] = OWN.sub(down, p[i])
    return "".join(p)


def area(sq):  # 範囲（A〜P列・6〜12行に収まるものだけ動かす）
    out = []
    for r in str(sq).split():
        a = openpyxl.worksheet.cell_range.CellRange(r)
        if a.max_col <= 16 and 6 <= a.min_row <= 12:
            assert a.max_row <= 12, r
            a.shift(row_shift=1)
        else:
            assert a.min_col > 16 or a.max_row < 6 or a.min_row > 12, r
        out.append(a.coord)
    return " ".join(out)


# 1) 式の読みに行く先
n = 0
for sh in wb:
    for row in sh.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                v = shift(c.value, sh is ws)
                if v != c.value:
                    c.value = v
                    n += 1
# 2) 欄そのもの
merges = [str(m) for m in ws.merged_cells.ranges if 6 <= m.min_row <= 13 and m.max_col <= 16]
for m in merges:
    ws.unmerge_cells(m)
gap = {c: {a: copy(getattr(ws[f"{c}13"], a)) for a in ATTR} for c in COLS}
for r in range(12, 5, -1):
    for c in COLS:
        ws[f"{c}{r + 1}"].value = ws[f"{c}{r}"].value
        for a in ATTR:
            setattr(ws[f"{c}{r + 1}"], a, copy(getattr(ws[f"{c}{r}"], a)))
    ws.row_dimensions[r + 1].height = ws.row_dimensions[r].height
for c in COLS:
    ws[f"{c}6"].value = None
    for a in ATTR:
        setattr(ws[f"{c}6"], a, gap[c][a])
ws.row_dimensions[6].height = 4
for m in merges:
    if m[1:3] != "13":
        ws.merge_cells(area(m))
# 3) 色分け・入力規則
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
# 4) フリガナ（7行目）を氏名（5行目）と同じ並びにする
kana = {k: ws[f"{o}7"].value for k, o in (("E", "G"), ("H", "J"), ("K", "N"))}
for m in ("D7:F7", "H7:I7", "J7:K7", "L7:M7", "N7:O7"):
    ws.unmerge_cells(m)
box, lab = ({a: copy(getattr(ws[x], a)) for a in ATTR} for x in ("G7", "D7"))
for c in "DEFGHIJKLMNOP":
    ws[f"{c}7"].value = None
    for a, v in (lab if c in "DGJ" else box if c in "EFHIKL" else {a: getattr(ws[f"{c}5"], a) for a in ATTR}).items():
        setattr(ws[f"{c}7"], a, copy(v))
for m in ("E7:F7", "H7:I7", "K7:L7", "M7:P7"):
    ws.merge_cells(m)
ws["D7"].value, ws["G7"].value, ws["J7"].value = "セイ", "メイ", "旧姓\nフリガナ"
for c, v in kana.items():
    ws[f"{c}7"].value = v
ws.column_dimensions["G"].width = 17
MOVE = {"G7": "E7", "J7": "H7", "N7": "K7"}
for a, src in (("E6", "G7"), ("H6", "J7"), ("K6", "N7")):
    c = wb["入力値"][a]
    assert src in c.value, (a, c.value)
    c.value = c.value.replace(f"入力!{src}", f"入力!{MOVE[src]}")
old = ws.conditional_formatting
ws.conditional_formatting = ConditionalFormattingList()
for cf in old:
    a = str(cf.sqref)
    for r in cf.rules:
        if a in MOVE:
            r.formula = [f.replace(a, MOVE[a]) for f in r.formula]
        ws.conditional_formatting.add(MOVE.get(a, a), r)
for dv in ws.data_validations.dataValidation:
    if str(dv.sqref) in MOVE:
        dv.sqref = MultiCellRange(MOVE[str(dv.sqref)])
wb.save(SRC)
print(f"フリガナを氏名の真下にそろえました（式の読み先の直し {n}か所）", ws.freeze_panes, ws.print_area, list(wb.defined_names)[:5])
