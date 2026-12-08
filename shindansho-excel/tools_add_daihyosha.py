"""入力シートに「公館の代表者」の欄（14行目）を作り、共済公信の表紙の公館名の下（D10）に入るようにする。
2026-12-08 利用者の指摘「（共済公信の代表者の）名前を入れる欄がない」。大使・総領事・臨時代理大使などの氏名を入れる。空欄可。
14行目はもともと高さ6の空白行（数式の列は使っていない）なので、行を挿入せずに使う。本体に直接かける（すでにあれば何もしない）。
    python3 shindansho-excel/tools_add_daihyosha.py   → そのあと python3 shindansho-excel/tools_build.py
"""
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Protection, Font

DST = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws, iv = wb["入力"], wb["入力値"]
if ws["A14"].value:
    raise SystemExit("すでに公館の代表者の欄があります（何もしませんでした）")


def style(dst, src):
    for a in ("font", "fill", "border", "alignment", "protection", "number_format"):
        setattr(dst, a, copy(getattr(src, a)))


ws.row_dimensions[14].height = 30
ws.row_dimensions[14].hidden = False   # もとの空白行は隠してあった
for col in "ABC":
    style(ws[f"{col}14"], ws[f"{col}15"])
ws.merge_cells("A14:C14")
ws["A14"] = "公館の代表者（共済公信の表紙に入ります・空欄可）"
for col in "DEFGHI":
    style(ws[f"{col}14"], ws["E15"])
    ws[f"{col}14"].protection = Protection(locked=False)
ws.merge_cells("D14:I14")
ws["D14"] = "例：特命全権大使　外務　一郎"
for col in "JKLMNOP":
    style(ws[f"{col}14"], ws["J15"])
ws.merge_cells("J14:P14")
ws["J14"] = "大使・総領事・臨時代理大使などの職名と氏名"
ws["J14"].font = Font(name=ws["J15"].font.name, size=9, color="FF8C8C8C")
# 「例：…」は薄い字（ほかの欄と同じ条件付き書式）
for cf in ws.conditional_formatting:
    if str(cf.sqref) == "E15":
        r = cf.rules[0]
        ws.conditional_formatting.add("D14", Rule(type="expression", dxf=copy(r.dxf), formula=['LEFT(D14&"",2)="例："']))
        break
iv["D14"] = '=IF(入力!D14="","",IF(LEFT(入力!D14&"",2)="例：","",入力!D14))'
kk = wb["共済公信"]
kk["D10"] = "=入力値!D14"
wb.save(DST)
print("公館の代表者の欄を作りました。続けて tools_build.py を実行してください")
