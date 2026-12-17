"""2026-12-12 毎晩の試用 第5回で見つかったものを直す。

配合剤を添付文書どおりの正式な販売名（「ミカムロ配合錠AP」「ザクラス配合錠HD」「カデュエット配合錠4番」）で
入れると、頻用薬の候補（「ミカムロAP配合錠」の順で登録）に見つからず、含有量の欄が空のまま、
候補にも出なかった → 頻用薬シートに正式な販売名の順の名前を書き足す（含有量は「配合」。ほかの列は元の行と同じ）。
"""
import re
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
h = wb["頻用薬"]
names = {h.cell(i, 1).value for i in range(2, 2501)}
last = max(i for i in range(2, 2501) if h.cell(i, 1).value not in (None, ""))
ncol = 14
add = []
for i in range(2, last + 1):
    a = h.cell(i, 1).value
    m = re.match(r"^([ァ-ヶー]+)([A-Z]{2})配合錠（(.+)）$", a or "")
    if m:
        add.append((f"{m.group(1)}配合錠{m.group(2)}（{m.group(3)}）", i, "配合"))
    m = re.match(r"^(カデュエット配合錠)（(.+)）$", a or "")
    if m:
        for k in (1, 2, 3, 4):
            add.append((f"{m.group(1)}{k}番（{m.group(2)}）", i, "配合"))
add = [x for x in add if x[0] not in names]
rows = [[h.cell(i, c).value for c in range(1, ncol + 1)] for i in range(2, last + 1) if h.cell(i, 1).value not in (None, "")]
for name, src, st in add:
    v = [h.cell(src, c).value for c in range(1, ncol + 1)]
    v[0] = name
    v[2] = st
    v[3:7] = [None] * 4
    rows.append(v)


def key(n):
    # 単剤が先、合剤は後。ツムラは番号順。OD錠は同じ名前の錠のあと（テストの並び順と同じ）
    k1 = 1 if ("配合" in n.split("（")[0] or "・" in n.split("（")[0]) else 0
    m = re.search(r"（ツムラ(\d+)番", n)
    if n.startswith("ツムラ") and m:
        return (k1, "ツムラ%03d" % int(m.group(1)) + n)
    return (k1, n.replace("OD錠", "錠\uffff"))


srt = sorted(rows, key=lambda v: key(v[0]))
if not add and srt == rows:
    raise SystemExit("すでに直してあります（何もしませんでした）")
# 頻用薬の並び順（単剤が先、合剤は後）を保つため、書き足したあと全体を並べ直す
for i in range(2, last + len(add) + 1):
    for c in range(1, ncol + 1):
        h.cell(i, c).value = None
for k, v in enumerate(srt):
    for c in range(1, ncol + 1):
        h.cell(2 + k, c).value = v[c - 1]
wb.save(DST)
print(f"直しました（{len(add)}件を書き足し、並び順を整えました）：", DST)
