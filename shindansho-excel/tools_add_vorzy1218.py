"""頻用薬に ボルズィ錠（ボルノレキサント錠）を足す（利用者 2026-12-18「ボルズィを頻用薬に登録」）。
規格は薬価基準（kousou/data/yakka.json：ボルズィ錠2.5mg・5mg・10mg、ボルノレキサント水和物）による。
商品名・一般名の2行を、これまでと同じ並べ方で入れる。何度かけても同じになる。
"""
import re
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
H = wb["頻用薬"]
NC = 14
ADD = [
    ["ボルズィ錠（ボルノレキサント錠）", None, "2.5mg", "5mg", "10mg", None, None, "錠", "錠剤", None, None, None, None, None],
    ["ボルノレキサント錠（ボルズィ）", None, "2.5mg", "5mg", "10mg", None, None, "錠", "錠剤", None, "○", None, None, None],
]
last = max(i for i in range(2, 2501) if H.cell(i, 1).value not in (None, ""))
names = {H.cell(i, 1).value for i in range(2, last + 1)}
add_rows = [v for v in ADD if v[0] not in names]
if add_rows:
    rows = [[H.cell(i, c).value for c in range(1, NC + 1)] for i in range(2, last + 1) if H.cell(i, 1).value not in (None, "")]
    rows += add_rows

    def key(nm):
        k1 = 1 if ("配合" in nm.split("（")[0] or "・" in nm.split("（")[0]) else 0
        m = re.search(r"（ツムラ(\d+)番", nm)
        if nm.startswith("ツムラ") and m:
            return (k1, "ツムラ%03d" % int(m.group(1)) + nm)
        return (k1, nm.replace("OD錠", "錠￿"))
    rows.sort(key=lambda v: key(v[0]))
    for k_, v in enumerate(rows):
        for c in range(1, NC + 1):
            H.cell(2 + k_, c).value = v[c - 1]
wb.save(SRC)
print(f"頻用薬に{len(add_rows)}件足しました" if add_rows else "すでに入っています")
