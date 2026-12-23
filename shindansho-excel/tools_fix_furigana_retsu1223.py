"""フリガナの欄を氏名と違う列にずらし、旧姓のフリガナの欄を足す（利用者 2026-12-23「候補が出てきてしまい、エンターをおすと
漢字がえらばれてしまう。旧姓にもふりがなが必要。」）。
原因：Excel のオートコンプリートは、同じ列の続いた欄の文字を読みでも探す。フリガナに「あ」と打つと、すぐ上の氏名「曙」が補われた。
ファイルの側では止められないので、同じ列に氏名が来ないようにする。
- 6行目：セイ D:F｜G　メイ H:I｜J:K　旧姓 L:M｜N:O（元は セイ E:F、メイ H:I）。
- 「姓名旧姓のセルの大きさはそろえたい」（同日）：氏名・職員氏名の3欄は幅12（旧姓を K:N → K:L）、フリガナの3欄は幅18（G列を17→18）にそろえる。
  右の説明は見出し A6 と入力時の吹き出しに移す。
- 旧姓のフリガナ：旧姓を打つと自動で入る。書類には「ガイム（スズキ）　ハナコ」と出す（指示書・印刷用・申込書）。旧姓だけ入れてフリガナがなければチェック1で知らせる。
何度かけても同じになる。
"""
import re
import sys
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.formatting.rule import Rule
from openpyxl.worksheet.cell_range import MultiCellRange
from openpyxl.worksheet.datavalidation import DataValidation

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws, wv = wb["入力"], wb["入力値"]
if ws["N6"].value:
    print("すでに直してあります")
    sys.exit()
ATTR = ("font", "fill", "border", "alignment", "protection", "number_format")
label = {a: copy(getattr(ws["D6"], a)) for a in ATTR}
inp = {a: copy(getattr(ws["E6"], a)) for a in ATTR}
note = {a: copy(getattr(ws["J6"], a)) for a in ATTR}
gray = next(r for cf in ws.conditional_formatting if str(cf.sqref) == "E6" for r in cf.rules)
for m in ("E6:F6", "H6:I6", "J6:P6"):
    ws.unmerge_cells(m)
for c in ws["D6:P6"][0]:
    c.value = None
    for a, v in (note if c.column_letter == "P" else inp if c.column_letter in "GJKNO" else label).items():
        setattr(c, a, copy(v))
for m in ("D6:F6", "H6:I6", "J6:K6", "L6:M6", "N6:O6"):
    ws.merge_cells(m)
ws["A6"].value = "フリガナ（自動で入ります）\n違うときは、欄を選んで打ち直す"
al = copy(ws["A6"].alignment); al.wrap_text = True; ws["A6"].alignment = al
ws["D6"].value, ws["H6"].value, ws["L6"].value = "セイ", "メイ", "旧姓\nフリガナ"
for a, src, ex in (("G6", "E5", "ガイム"), ("J6", "H5", "ハナコ"), ("N6", "K5", "スズキ")):
    ws[a].value = f'=IF(入力値!{src}="","例：{ex}",IFERROR(PHONETIC({src}),""))'
# 姓・名・旧姓の大きさをそろえる
ws.column_dimensions["G"].width = 18
for r in (5, 9):
    text = ws[f"O{r}"].value
    st = {a: copy(getattr(ws[f"O{r}"], a)) for a in ATTR}
    ws.unmerge_cells(f"K{r}:N{r}")
    ws.unmerge_cells(f"O{r}:P{r}")
    ws[f"O{r}"].value = None
    for c in ws[f"M{r}:P{r}"][0]:
        for a, v in st.items():
            setattr(c, a, copy(v))
    ws[f"M{r}"].value = text.replace("\n", "（空欄可）").replace("（空欄可）空欄可", "（空欄可）")
    ws.merge_cells(f"K{r}:L{r}")
    ws.merge_cells(f"M{r}:P{r}")
# 色分け・吹き出しを新しい欄へ
for cf in [cf for cf in ws.conditional_formatting if str(cf.sqref) in ("E6", "H6")]:
    del ws.conditional_formatting[str(cf.sqref)]
for a in ("G6", "J6", "N6"):
    ws.conditional_formatting.add(a, Rule(type="expression", dxf=copy(gray.dxf), formula=[f'LEFT({a}&"",2)="例："'], stopIfTrue=gray.stopIfTrue))
for dv in ws.data_validations.dataValidation:
    if str(dv.sqref) in ("E6", "H6"):
        dv.sqref = MultiCellRange("G6" if str(dv.sqref) == "E6" else "J6")
dv = DataValidation(allow_blank=True, showInputMessage=True, promptTitle="旧姓（フリガナ）", prompt="例：スズキ（ひらがなでも可）", imeMode="fullKatakana")
dv.sqref = MultiCellRange("N6")
ws.data_validations.append(dv)
# 入力値シート：E6・H6 は番地をそのままにし、読みに行く先だけ変える
for a, new in (("E6", "G6"), ("H6", "J6")):
    wv[a].value = wv[a].value.replace(f"入力!{a}", f"入力!{new}")
raw = '入力!N6&""'
x = raw
for ch in "（）()":
    x = f'SUBSTITUTE({x},"{ch}","")'
wv["K6"].value = f'=IF(OR(入力値!K5="",LEFT({raw},2)="例："),"",TRIM({x}))'
# セイの「全角カタカナに直す」「カタカナ以外が残るか」の式を、旧姓用に写す
done, col = {}, [2]
ref = re.compile(r"(?:(入力値|入力)!)?\$?([A-Z]{1,3})\$?(\d+)(?![\d(\"])")


def clone(sheet, addr):
    if (sheet, addr) == ("入力値", "E6"):
        return "入力値!$K$6"
    if (sheet, addr) in done:
        return done[sheet, addr]
    f = re.split(r'("[^"]*")', wb[sheet][addr].value)
    for i in range(0, len(f), 2):
        f[i] = ref.sub(lambda m: clone(m[1] or sheet, m[2] + m[3]), f[i])
    cell = wv.cell(40, col[0]); col[0] += 1
    assert cell.value is None
    cell.value = "".join(f)
    done[sheet, addr] = f"入力値!${cell.column_letter}${cell.row}"
    return done[sheet, addr]


kana, rest = clone("入力", "AK10"), clone("入力値", "AG6")
k5 = ws["AK5"].value
mark = '&IF(AK7<>"",IF(AND(AK8<>""'
assert k5.count(mark) == 1
ws["AK5"].value = k5.replace(mark, f'&IF(AND(入力値!K5<>"",OR(入力値!K6="",{rest}<>"")),"旧姓のフリガナ（カタカナで）／","")' + mark)
for sn, a, old, k in (("印刷用", "E50", "入力!AK10", kana), ("指示書", "D7", "入力!AK10", kana), ("申込書", "D11", '入力値!E6&"', "入力値!K6")):
    c = wb[sn][a]
    add = f'{old.rstrip(chr(34)).rstrip("&")}&IF({k}="","","（"&{k}&"）")'
    new = c.value.replace(old, add + ('&"' if old.endswith('"') else ""))
    assert new != c.value
    c.value = new
g = wb["入力ガイド"]["B16"]
g.value = g.value.replace("（フリガナには付きません）", "（フリガナも「ガイム（スズキ）　ハナコ」になります）")
wb.save(SRC)
print(f"フリガナの列をずらし、旧姓のフリガナを足しました（写した式 {len(done)}個）")
