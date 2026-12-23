"""病名の8欄を、姓・名・旧姓の列の境目に合わせて、おおむね同じ大きさにする（利用者 2026-12-23
「病名の列を、患者氏名などの列と合わせて、おおむね８等分にして」）。
- 1段に4つ：D:F（姓の列）・G:I（名の列）・J:L（旧姓の列）・M:P（右の説明の列）。2段で8つ。
  元は D:E・F:G・H:J・K:N と、使わない灰色の欄 O:P。灰色の欄はなくした（使えない欄に貼る間違いも起きない）。
- 病名の並び順（1段目の左から、次に2段目）と「病名一覧」「入力値」シートの番地は変わらない。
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
NEW = {"F": "G", "H": "J", "K": "M"}
BOX = {"D": "DEF", "G": "GHI", "J": "JKL", "M": "MNOP"}
if "D18:F18" in [str(m) for m in ws.merged_cells.ranges]:
    print("すでに直してあります")
    sys.exit()
OWN = re.compile(r"(?<![!A-Za-z$\d:])(\$?)([FHK])(\$?1[89])(?![\d(:])")
FAR = re.compile(r"(入力!\$?)([FHK])(\$?1[89])(?![\d:])")


def shift(f, own):
    p = re.split(r'("[^"]*")', f)
    for i in range(0, len(p), 2):
        for rx in (FAR, OWN) if own else (FAR,):
            p[i] = rx.sub(lambda m: m[1] + NEW[m[2]] + m[3], p[i])
    return "".join(p)


n = 0
for sh in wb:
    for row in sh.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                v = shift(c.value, sh is ws)
                if v != c.value:
                    c.value = v
                    n += 1
st = {a: copy(getattr(ws["D18"], a)) for a in ("font", "fill", "border", "alignment", "protection", "number_format")}
for r in (18, 19):
    val = {NEW.get(c, c): ws[f"{c}{r}"].value for c in "DFHK"}
    for m in [str(m) for m in ws.merged_cells.ranges if m.min_row == r and m.min_col >= 4 and m.max_col <= 16]:
        ws.unmerge_cells(m)
    for c in "DEFGHIJKLMNOP":
        ws[f"{c}{r}"].value = val.get(c)
        for a, v in st.items():
            setattr(ws[f"{c}{r}"], a, copy(v))
    for c, w in BOX.items():
        ws.merge_cells(f"{c}{r}:{w[-1]}{r}")
old = ws.conditional_formatting
ws.conditional_formatting = ConditionalFormattingList()
for cf in old:
    sq = str(cf.sqref)
    if sq in ("O18", "O19"):
        continue
    if sq == "D18:O19":
        sq = "D18:P19"
    for r in cf.rules:
        r.formula = [shift(str(f), True) for f in r.formula]
        ws.conditional_formatting.add(re.sub(r"^([FHK])(1[89])$", lambda m: NEW[m[1]] + m[2], sq), r)
keep = []
for dv in ws.data_validations.dataValidation:
    sq = str(dv.sqref)
    if sq == "O18:P19":
        continue
    m = re.fullmatch(r"([DFHK])(1[89]):[A-Z]+\2", sq)
    if m:
        c = NEW.get(m[1], m[1])
        dv.sqref = MultiCellRange(f"{c}{m[2]}:{BOX[c][-1]}{m[2]}")
    keep.append(dv)
ws.data_validations.dataValidation = keep
wb.save(SRC)
print(f"病名の欄を姓・名・旧姓の列にそろえました（式の読み先の直し {n}か所）")
