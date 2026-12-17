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
from openpyxl.formatting.rule import Rule
from openpyxl.worksheet.datavalidation import DataValidation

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
    iv[f"DG{r}"] = f'=IF(LEFT(入力!DG{r}&"",2)="例：","",入力!DG{r}&"")'   # 「例：サワイ」は空欄あつかい
    k = f'SUBSTITUTE(SUBSTITUTE(TRIM(SUBSTITUTE(DG{r},"　"," ")),"「",""),"」","")'
    iv[f"B{r}"] = f'=IF(OR({k}="",TRIM(({old[1:]})&"")=""),{old[1:]},({old[1:]})&"「"&{k}&"」")'
# 2026-12-09 利用者の希望：吹き出し「製薬会社を指定する場合だけ記入」と、薄い字の記入例
ws["DG24"] = "例：サワイ"
for cf in ws.conditional_formatting:
    if str(cf.sqref) == "E15":
        ws.conditional_formatting.add("DG24:DG33", Rule(type="expression", dxf=copy(cf.rules[0].dxf), formula=['LEFT(DG24&"",2)="例："']))
        break
dv = DataValidation(type="custom", formula1="TRUE", allow_blank=True, showErrorMessage=False, showInputMessage=True,
                    promptTitle="会社名（空欄可）", prompt="製薬会社を指定する場合だけ記入（例：サワイ）")
dv.add("DG24:DG33")
ws.add_data_validation(dv)
wb.save(DST)
print("会社名の列を作りました。続けて tools_build.py を実行してください")
