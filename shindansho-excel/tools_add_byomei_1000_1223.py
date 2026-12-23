"""病名一覧を500件 → 1000件にする（利用者 2026-12-23「高脂血症が病名にない。病名を今の倍にできるか？」）。
足す病名は byomei_tsuika1223.txt。分類ごとに、いまの病名のうしろへ入れる（高脂血症は脂質異常症のすぐ下）。
一覧の範囲を 3〜800行 → 3〜1400行に広げ、書き足す黄色い欄は 503行から → 1003行からに移す（398行）。
利用者が書き足した病名があれば、黄色い欄の先頭へ移す。何度かけても同じになる。
"""
import re
import sys
from copy import copy
from pathlib import Path
import openpyxl

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "shindansho-shijisho.xlsx"
OLD_LAST, OLD_END, LAST, END = 502, 800, 1002, 1400
kata = lambda s: "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)

wb = openpyxl.load_workbook(SRC, rich_text=True)
b = wb["病名一覧"]
if "1000件" in str(b["A1"].value):
    print("すでに直してあります")
    sys.exit()

rows = [[b.cell(r, c).value for c in range(1, 5)] for r in range(3, OLD_LAST + 1)]
extra = [[b.cell(r, c).value for c in (1, 3)] for r in range(OLD_LAST + 1, OLD_END + 1) if b.cell(r, 1).value or b.cell(r, 3).value]
cat, new = None, {}
for line in (HERE / "byomei_tsuika1223.txt").read_text(encoding="utf-8").splitlines():
    if line.startswith("["):
        cat = line.strip()[1:-1]
    elif line and line[0] != "#":
        for t in line.split():
            n, y = t.split(":")
            new.setdefault(cat, []).append([n, cat, y, kata(y)])
for r in rows:
    r[0] = r[0].replace("へバーデン", "ヘバーデン")  # 頭がひらがなの「へ」になっていた
out = []
for i, r in enumerate(rows):
    out.append(r)
    if r[0] == "脂質異常症":
        k = next(j for j, x in enumerate(new[r[1]]) if x[0] == "高脂血症")
        out.append(new[r[1]].pop(k))
    if i + 1 == len(rows) or rows[i + 1][1] != r[1]:
        out += new.pop(r[1], [])
if new or len(out) != 1000 or len({x[0] for x in out}) != 1000:
    raise SystemExit(f"件数・分類・重複が想定と違います：{len(out)}件 {list(new)}")

# 書式の手本（登録済みの行・書き足す行）
style = lambda r: {c: [copy(getattr(b.cell(r, c), a)) for a in ("font", "fill", "border", "alignment", "protection", "number_format")] for c in range(1, 5)}
done, free, marker = style(OLD_LAST), style(OLD_LAST + 2), style(OLD_LAST + 1)
marker_text = b.cell(OLD_LAST + 1, 2).value
for r in range(3, END + 1):
    st = done if r <= LAST else marker if r == LAST + 1 else free
    v = out[r - 3] if r <= LAST else [None] * 4
    for c in range(1, 5):
        cell = b.cell(r, c)
        cell.value = v[c - 1]
        cell.font, cell.fill, cell.border, cell.alignment, cell.protection, cell.number_format = [copy(x) for x in st[c]]
b.cell(LAST + 1, 2).value = marker_text
for i, (n, y) in enumerate(extra):
    b.cell(LAST + 1 + i, 1).value, b.cell(LAST + 1 + i, 3).value = n, y

# 候補をしぼる式（J〜AC列）：範囲を広げ、801行目からの式を足す
for col in range(10, 30):
    c0 = b.cell(OLD_END, col)
    if not isinstance(c0.value, str):
        continue
    L = c0.column_letter
    base = c0.value
    for r in range(OLD_END + 1, END + 1):
        v = re.sub(rf"\${OLD_END}\b", "＄", base)      # 範囲の終わりは別に直す
        v = re.sub(rf"(\$[A-D]){OLD_END}\b", rf"\g<1>{r}", v)
        v = re.sub(rf"\b{L}{OLD_END - 1}\b", f"{L}{r - 1}", v)
        v = re.sub(rf"\b{OLD_END - 2}>", f"{r - 2}>", v)
        v = re.sub(rf"MATCH\({OLD_END - 3},", f"MATCH({r - 3},", v)
        cell = b.cell(r, col)
        cell.value = v.replace("＄", f"${OLD_END}")
        cell._style = copy(c0._style)
n = 0
for sh in wb:
    for row in sh.iter_rows():
        for c in row:
            v = c.value
            if not isinstance(v, str) or not v.startswith("="):
                continue
            if sh is b:
                w = re.sub(rf"(\$[A-Z]+\$){OLD_END}\b", rf"\g<1>{END}", v)
                w = re.sub(rf"^=([A-Z]+){OLD_END}$", rf"=\g<1>{END}", w) if c.row == 2 else w
            else:
                w = re.sub(rf"(病名一覧!\$?[A-Z]+\$?\d+:\$?[A-Z]+\$?){OLD_END}\b", rf"\g<1>{END}", v)
            if w != v:
                c.value = w
                n += 1
    for dv in sh.data_validations.dataValidation:
        if "病名一覧" in str(dv.formula1):
            dv.formula1 = dv.formula1.replace(f"${OLD_END}", f"${END}")
            n += 1
b["A1"].value = b["A1"].value.replace("500件", "1000件")
wb.save(SRC)
print(f"病名を{len(out)}件にしました（式の範囲の直し {n}か所、書き足されていた病名 {len(extra)}件）")
