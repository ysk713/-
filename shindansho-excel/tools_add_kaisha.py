"""入力シートの服用薬の表に「会社名（空欄可）」の列を作る（P列の右に見えている空き列 DG）。
2026-12-09 利用者の希望「会社名を入れる列を作る。（空欄可）にして」。薬品名の欄に会社名を書き足すのは
▼（候補）とぶつかって編集しにくいため。入れた会社名は薬品名の後ろに「サワイ」のように付けて印刷し、
これまでの「名前に「」で会社名を書いた」場合と同じ扱い（一般名＋会社名なら【会社変更不可】）になる。
本体に直接かける（すでにあれば何もしない）。
    python3 shindansho-excel/tools_add_kaisha.py   → そのあと python3 shindansho-excel/tools_build.py
"""
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Protection

DST = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws, iv = wb["入力"], wb["入力値"]
if ws["DG22"].value:
    raise SystemExit("すでに会社名の列があります（何もしませんでした）")


def style(dst, src):
    for a in ("font", "fill", "border", "alignment", "protection", "number_format"):
        setattr(dst, a, copy(getattr(src, a)))


ws.column_dimensions["DG"].width = 12
ws.column_dimensions["DG"].hidden = False
style(ws["DG22"], ws["J22"]); style(ws["DG23"], ws["J23"])
ws.merge_cells("DG22:DG23")
ws["DG22"] = "会社名\n（空欄可）"
ws["DG22"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
for r in range(24, 34):
    c = ws[f"DG{r}"]
    style(c, ws[f"B{r}"])
    c.protection = Protection(locked=False)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
# 会社名は 入力値 の薬品名（B列：表記をそろえたあとの最終の名前）の後ろに「」付きで足す（会社名はひらがなもそのまま）。
# 「」を自分で付けても二重にしない。薬品名が空なら足さない
for i, r in enumerate(range(24, 34), 1):
    old = iv[f"B{r}"].value
    assert old.startswith("=") and "入力!$DG" not in old
    k = f'SUBSTITUTE(SUBSTITUTE(TRIM(SUBSTITUTE(INDEX(入力!$DG$24:$DG$33,{i})&"","　"," ")),"「",""),"」","")'
    iv[f"B{r}"] = f'=IF(OR({k}="",TRIM(({old[1:]})&"")=""),{old[1:]},({old[1:]})&"「"&{k}&"」")'
wb.save(DST)
print("会社名の列を作りました。続けて tools_build.py を実行してください")
