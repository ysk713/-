"""提案一覧の21〜24を直す（利用者の判断 2026-12-17「４つともなおす」）。何度かけても同じになる。
21. 診断書の「用法」の欄を広げる。あわせて（利用者 2026-12-17「余白がおおきすぎるし、用法が入り切っていない」）
    診断書・指示書とも列を広げ、薬の行を低くし、余白を狭くして、紙いっぱいに大きく印刷する
22. 用量に幅（1〜2 など）があると、④で「指示書の1日分使用量が空になる」と知らせる（入力!EY）
23. 発行日が今日より14日以上先なら、チェック1で知らせる（入力!AK5）
24. 剤形の欄に数字（「10回」「2本」など）があると、④で「回数・日数は右の欄へ」と知らせる（入力!EY）
    python3 shindansho-excel/tools_fix_teian1217.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import copy
import openpyxl
from openpyxl.styles import Alignment

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []

# 21
LAYOUT = {
    # 列を広げて紙の幅いっぱいに。行の高さは前のまま（利用者「上下の幅を大きく」）
    "診断書": ({"A": 6, "B": 48, "C": 13, "D": 36, "E": 18, "F": 18}, range(15, 25), 60),  # 文字を1ポイント大きくしたあと（tools_fix_moji1217.py）は60
    "指示書": ({"A": 6, "B": 44, "C": 13, "D": 34, "E": 15, "F": 15, "G": 12}, range(13, 23), 60),  # 文字を1ポイント大きくしたあと（tools_fix_moji1217.py）は60
}
for name, (widths, rows, h) in LAYOUT.items():
    sh = wb[name]
    if wb["診断書"].row_dimensions[24].hidden:  # 8行版（tools_fix_8gyou1217.py）のあとは列幅・行の高さを戻さない
        widths, rows = {}, []
    for col, w in widths.items():
        if sh.column_dimensions[col].width != w:
            sh.column_dimensions[col].width = w
            done.append(f"21 {name}!{col}")
    for r in rows:
        if sh.row_dimensions[r].height != h:
            sh.row_dimensions[r].height = h
            done.append(f"21 {name}!行{r}")
    pm = sh.page_margins
    if (pm.left, pm.right, pm.top, pm.bottom) != (0.4, 0.4, 0.4, 0.4):
        pm.left = pm.right = 0.4
        pm.top = pm.bottom = 0.4
        pm.header = pm.footer = 0.2
        done.append(f"21 {name}!余白")

# 23
OLD23 = 'IF(AK8<>"","","発行日（実在する日付を 2026/11/9 のように）／")'
NEW23 = 'IF(AK8<>"",IF(N(AK8)-TODAY()>=14,"発行日（今日より"&(N(AK8)-TODAY())&"日先の日付になっています。年月日を確かめてください）／",""),"発行日（実在する日付を 2026/11/9 のように）／")'
v = ws["AK5"].value
if NEW23 not in v:
    assert v.count(OLD23) == 1
    ws["AK5"] = v.replace(OLD23, NEW23)
    done.append("23 入力!AK5")

# 21（印刷）：含有量・用量の欄も縮めず折り返す（縮めると「朝6単位・昼6単位…」が読めないほど小さくなっていた。利用者「必ずセルに収まるように」）
for name, rows, cols in (("診断書", range(15, 25), "CEG"), ("指示書", range(13, 23), "E")):
    sh = wb[name]
    for r in rows:
        for col in cols:
            c = sh[f"{col}{r}"]
            if not c.alignment.wrap_text or c.alignment.shrink_to_fit:
                a = c.alignment
                c.alignment = Alignment(horizontal=a.horizontal, vertical=a.vertical or "center", wrap_text=True, shrink_to_fit=False, indent=a.indent)
                done.append(f"21 {name}!{col}{r}")

# 21（入力シート）：用法の欄は縮めず折り返し、薬の行を高くする（利用者 2026-12-17）
for r in [21] + list(range(24, 34)):
    c = ws[f"D{r}"]
    if not c.alignment.wrap_text or c.alignment.shrink_to_fit:
        a = copy.copy(c.alignment)
        c.alignment = Alignment(horizontal=a.horizontal, vertical=a.vertical or "center", wrap_text=True, shrink_to_fit=False, indent=a.indent)
        done.append(f"21 入力!D{r}")
    # 行の高さは決めない（自動。長い用法・薬品名で行が広がる）

for r in range(24, 34):
    if ws.row_dimensions[r].height is not None:
        ws.row_dimensions[r].height = None
        done.append(f"21 入力!行{r}（自動の高さに戻す）")

# 22・24（EY の最後に足す）
for r in range(24, 34):
    e = f'ASC(入力値!E{r}&"")'
    add22 = (f'&IF(AND(AE{r}="",NOT(ISNUMBER(SEARCH("頓",AL{r}&""))),OR(ISNUMBER(FIND("~",{e})),ISNUMBER(FIND("〜",入力値!E{r}&"")))),'
             '"用量に幅があると指示書の1日分使用量が空になる（多いほうの量を入れるか、幅は自由通信欄へ）・","")')
    g = f'ASC(入力値!I{r}&"")'
    add24 = (f'&IF(AND(NOT(ISNUMBER(-{g})),SUMPRODUCT(--ISNUMBER(FIND({{"0","1","2","3","4","5","6","7","8","9"}},{g})))>0),'
             '"剤形の欄に数字がある（回数・日数は右の「日数・回数」の欄へ）・","")')
    v = ws[f"EY{r}"].value
    if "用量に幅があると" in v:
        # 前の版（頓服の行・剤形が数字だけのときも出していた）を外して足し直す
        if add22 in v:
            continue
        v = v[:v.index('&IF(AND(AE{r}="",'.replace('{r}', str(r)))] + ")"
    assert v.endswith("))"), r
    v = v[:-1] + add22 + add24 + ")"
    assert len(v) < 8000
    ws[f"EY{r}"] = v
    done.append(f"22・24 入力!EY{r}")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
