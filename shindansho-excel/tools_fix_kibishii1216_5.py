"""12/16 厳しい試用 第5回で見つかったものを直す（何度かけても同じになる）。
1. 用法が「1日おき」「毎週日曜」などの薬に「頓服の1日の最大回数が書かれていません」の ℹ を出さない（頓服ではない）
2. 朝・昼・夕・寝る前の欄の「半分」を0.5として読む（1日量に入らず、④で「欄に文字」になっていた）
3. 医薬品マスターで名前の頭で探すときの区切りに「口腔内崩壊」「腸溶」「・」を足す（よくある一般名・配合錠が「見つからない」と出すぎていた）
    python3 shindansho-excel/tools_fix_kibishii1216_5.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []


def rep(cell, old, new, tag, count=1):
    v = ws[cell].value
    if new in v:
        return
    assert v.count(old) == count, (cell, old, v.count(old))
    ws[cell] = v.replace(old, new)
    assert len(ws[cell].value) < 8000, (cell, len(ws[cell].value))
    done.append(f"{tag} {cell}")


for r in range(24, 34):
    # 1
    rep(f"DL{r}", f'NOT(ISNUMBER(SEARCH("隔日",AL{r}&""))),',
        f'NOT(ISNUMBER(SEARCH("隔日",AL{r}&""))),NOT(ISNUMBER(SEARCH("おき",AL{r}&""))),NOT(ISNUMBER(SEARCH("曜",AL{r}&""))),', "1")
    # 2
    for col, src in (("AF", "M"), ("AG", "N"), ("AH", "O"), ("AI", "P")):
        v = ws[f"{col}{r}"].value
        if '"半分","半"' in v:
            continue
        old = f"ASC(入力値!{src}{r})"
        rep(f"{col}{r}", old, f'SUBSTITUTE({old},"半分","半")', "2", count=v.count(old))
    # 3
    rep(f"CK{r}", '"ドライシロップ","DS","（"}', '"ドライシロップ","DS","口腔内崩壊","腸溶","・","（"}', "3", count=2)
    rep(f"CK{r}", 'ドライシロップDS（"))', 'ドライシロップDS口腔内崩壊腸溶・（"))', "3", count=2)

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
