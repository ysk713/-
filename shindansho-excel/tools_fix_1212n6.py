"""2026-12-12 毎晩の試用 第6回で見つかったものを直す。

1. 含有量の欄を Delete で空にした行（含有量は薬品名から自動で取る）で、42行目に
   「ℹ 薬品名と含有量の欄の両方に同じ規格」と出ていた（両方には書いていない）
   → 含有量の欄に実際に何か書いてあるときだけ知らせる。
2. 「不眠時」「けいれん時」のように「頓」の字を使わない頓服（診断書は「10回分」になる）で、
   1日の上限回数が空でも42行目の「ℹ 頓服の1日の最大回数が書かれていません」が出なかった
   → 1日合計の欄の「1日3回まで」と同じ見分け方（「頓」を含む、または回数で数える行）にそろえる。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
done = 0
for r in range(24, 34):
    ec = ws[f"EC{r}"].value
    g1 = f'TRIM(入力!C{r}&"")<>"",'
    if g1 not in ec:
        old = f'AE{r}="",'
        assert ec.count(old) == 1, (r, "EC")
        ws[f"EC{r}"] = ec.replace(old, old + g1)
        done += 1
    dl = ws[f"DL{r}"].value
    old = f'ISNUMBER(SEARCH("頓",AL{r}&"")),DM{r}=""'
    new = (f'OR(ISNUMBER(SEARCH("頓",AL{r}&"")),AND(T{r}=0,NOT(ISNUMBER(SEARCH("週",AL{r}&""))),'
           f'NOT(ISNUMBER(SEARCH("隔日",AL{r}&""))),NOT(ISNUMBER(SEARCH("月",AL{r}&""))))),DM{r}=""')
    if new not in dl:
        assert dl.count(old) == 1, (r, "DL")
        ws[f"DL{r}"] = dl.replace(old, new)
        done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
