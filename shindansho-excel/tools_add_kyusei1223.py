"""患者氏名・職員氏名の右に「旧姓」の欄を足す（利用者 2026-12-23「患者名と職員氏名の横に旧姓欄を設ける（）で併記になると注意書き。」）。
- 入力シート：J5・J9 に見出し「旧姓」、K5:N5・K9:N9 に入力欄（空欄可）、O5:P5・O9:P9 に注意書き。
- 書類では、姓のすぐうしろに「外務（鈴木）　花子」の形で併記する（診断書・指示書・印刷用・申込書。委任状・共済公信は申込書の氏名を写しているので同じになる）。
- フリガナには旧姓を付けない。旧姓が空なら今までと同じ印刷。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.formatting.rule import Rule
from openpyxl.worksheet.datavalidation import DataValidation

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws, wv = wb["入力"], wb["入力値"]
if ws["J5"].value == "旧姓":
    print("すでに直してあります")
    sys.exit()


def look(dst, src):
    for a in ("font", "fill", "border", "alignment", "protection", "number_format"):
        setattr(dst, a, copy(getattr(src, a)))


note_style = {a: copy(getattr(ws["J8"], a)) for a in ("font", "fill", "alignment", "protection")}
gray_rule = next(r for cf in ws.conditional_formatting if str(cf.sqref) == "E5" for r in cf.rules)
for r, note in ((5, "（ ）で併記になります\n空欄可"), (9, "（ ）で併記になります\n空欄可")):
    ws.unmerge_cells(f"J{r}:P{r}")
    for col in "JKLMNOP":
        look(ws[f"{col}{r}"], ws[f"G{r}"] if col == "J" else ws[f"H{r}"] if col in "KLMN" else ws["J8"])
    ws.merge_cells(f"K{r}:N{r}")
    ws.merge_cells(f"O{r}:P{r}")
    ws[f"J{r}"].value = "旧姓"
    ws[f"K{r}"].value = "例：鈴木"
    n = ws[f"O{r}"]
    n.value = note
    for a, v in note_style.items():
        setattr(n, a, copy(v))
    al = copy(n.alignment); al.wrap_text = True; n.alignment = al
    ws.conditional_formatting.add(f"K{r}", Rule(type="expression", dxf=copy(gray_rule.dxf), formula=[f'LEFT(K{r}&"",2)="例："'], stopIfTrue=gray_rule.stopIfTrue))
    dv = DataValidation(allow_blank=True, showInputMessage=True, promptTitle=("患者" if r == 5 else "職員") + "の旧姓（空欄可）", prompt="例：鈴木（かっこは要らない）")
    dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(f"K{r}")
    ws.data_validations.append(dv)
    # 書類に出す形「（鈴木）」。例のまま・空欄なら空。かっこや空白を付けて入れても二重にしない
    raw = f'入力!K{r}&""'
    x = raw
    for ch in ("（", "）", "(", ")"):
        x = f'SUBSTITUTE({x},"{ch}","")'
    x = f'TRIM(SUBSTITUTE({x},"　"," "))'
    wv[f"K{r}"].value = f'=IF(OR(LEFT({raw},2)="例：",{x}=""),"","（"&{x}&"）")'
ws["A9"].value = "職員氏名\n（家族の書類のときだけ）"
al = copy(ws["A9"].alignment); al.wrap_text = True; ws["A9"].alignment = al
n = 0
for sn in ("診断書", "指示書", "印刷用", "申込書"):
    for row in wb[sn].iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                v = c.value
                for r in (5, 9):
                    v = v.replace(f'入力値!E{r}&"　"&入力値!H{r}', f'入力値!E{r}&入力値!K{r}&"　"&入力値!H{r}')
                if v != c.value:
                    c.value = v
                    n += 1
if n != 6:
    raise SystemExit(f"氏名を出す欄の数が想定と違います：{n}")
g = wb["入力ガイド"]["B16"]
g.value = g.value.replace("家族の場合、申込者氏名は「職員氏名」が入ります。", "家族の場合、申込者氏名は「職員氏名」が入ります。「旧姓」の欄に入れると、どの書類でも氏名が「外務（鈴木）　花子」のように併記になります（フリガナには付きません）。")
wb.save(SRC)
print(f"旧姓の欄を足しました（氏名を出す欄 {n}か所）")
