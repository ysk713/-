"""薬は8件まで・病名は8個までにし、空いたぶん診断書・指示書の文字をもう1ポイント大きくする
（利用者 2026-12-17「八行にする病名も8個にする」。1ポイントと2ポイントの見本を見たうえで）。何度かけても同じになる。

- 入力：9・10行目の薬（24〜33行のうち32・33行）を隠す。そこに薬が入っていたら（貼り付けなど）チェック4で知らせる。
  病名の5列目（O18・O19）は使えないようにする（灰色。入れようとすると「病名は8個まで」）。見出しの「最大10件／10個」を8に。
- 診断書（薬の行15〜24のうち23・24）・指示書（13〜22のうち21・22）の（9）（10）の行を隠す。
- 診断書・指示書の文字を全体にもう1ポイント大きくし、文字のある行を字の大きさの割合だけ高くする（薬の行は診断書70・指示書74。指示書の用量・日数の欄を少し広げる）。
    python3 shindansho-excel/tools_fix_8gyou1217.py && python3 shindansho-excel/tools_build.py
"""
import copy
import sys
from pathlib import Path
import openpyxl
from openpyxl.styles import PatternFill, Font
from openpyxl.worksheet.datavalidation import DataValidation

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
done = []
ws = wb["入力"]

# 入力：9・10行目の薬を隠す
for r in (32, 33):
    if not ws.row_dimensions[r].hidden:
        ws.row_dimensions[r].hidden = True
        done.append(f"入力!行{r}を隠す")

# 見出し
for a, old, new in (("A18", "最大10個", "最大8個"), ("A22", "最大10件", "最大8件")):
    v = ws[a].value
    if old in v:
        ws[a] = v.replace(old, new)
        done.append(f"入力!{a}")
g = wb["入力ガイド"]
if "最大10件" in str(g["A12"].value):
    g["A12"] = g["A12"].value.replace("最大10件", "最大8件")
    done.append("入力ガイド!A12")

# チェック4：9・10件目に薬が入っていたら知らせる
v = ws["E39"].value
if "9件以上" not in v:
    assert v.startswith('=IF(AD24&'), v[:40]
    ads = "AD24&AD25&AD26&AD27&AD28&AD29&AD30&AD31&AD32&AD33"
    extra = '入力値!B32&入力値!B33'
    ws["E39"] = (f'=IF(AND({ads}="",{extra}=""),"OK","入力漏れ・不整合あり："'
                 f'&IF({extra}<>"","薬が9件以上（8件まで。9・10件目は隠れた行で、印刷されません）　","")&{ads})')
    done.append("入力!E39")

# 病名の5列目を使えないようにする
gray = PatternFill("solid", fgColor="FFD9D9D9")
for a, rng in (("O18", "O18:P18"), ("O19", "O19:P19")):
    c = ws[a]
    if c.value is not None or c.fill.fgColor.rgb != "FFD9D9D9":
        c.value = None
        for row in ws[rng]:
            for cc in row:
                cc.fill = gray
        done.append(f"入力!{a}")
keep = []
for dv in ws.data_validations.dataValidation:
    rs = str(dv.sqref).split()
    rest = [x for x in rs if x not in ("O18:P18", "O19:P19", "O18", "O19")]
    if rest != rs:
        done.append(f"入力規則 {dv.sqref} から病名の5列目を外す")
        if not rest:
            continue
        dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(" ".join(rest))
    keep.append(dv)
ws.data_validations.dataValidation = keep
if not any("O18" in str(dv.sqref) for dv in keep):
    dv = DataValidation(type="custom", formula1='LEN(O18)=0', allow_blank=False, showErrorMessage=True,
                        errorTitle="病名は8個まで", error="病名は8個までです（左の8つの欄に入れてください）。",
                        showInputMessage=True, promptTitle="使いません", prompt="病名は8個までです")
    dv.add("O18:P19")
    ws.data_validations.append(dv)
    done.append("入力!O18:P19 に入力規則")

# 診断書・指示書：（9）（10）の行を隠す
for name, rows in (("診断書", (23, 24)), ("指示書", (21, 22))):
    sh = wb[name]
    for r in rows:
        if not sh.row_dimensions[r].hidden:
            sh.row_dimensions[r].hidden = True
            done.append(f"{name}!行{r}を隠す")

# 文字をもう1ポイント大きく（薬品名が12ptのときだけ）
SHEETS = {"診断書": (42, range(15, 23)), "指示書": (36, range(13, 21))}
if wb["診断書"]["B15"].font.sz < 13:
    for name, (last, drug_rows) in SHEETS.items():
        sh = wb[name]
        for r in range(1, last + 1):
            sizes = []
            for c in range(1, 8):
                cell = sh.cell(r, c)
                if cell.font is not None and cell.font.sz:
                    f = copy.copy(cell.font)
                    if cell.value is not None:
                        sizes.append(f.sz)
                    f.sz = f.sz + 1
                    cell.font = f
            h = sh.row_dimensions[r].height
            if r in drug_rows:
                sh.row_dimensions[r].height = 70
            elif h and h > 8 and sizes and not sh.row_dimensions[r].hidden:
                s = max(sizes)
                sh.row_dimensions[r].height = round(h * (s + 1) / s + 0.4, 1)
    done.append("診断書・指示書の文字を1ポイント大きく")

# 指示書の用量・日数の欄を少し広げ（インスリンの「朝6単位・昼6単位・夕8単位・寝る前10単位」、「13週分（計52錠）」）、
# 薬の行を高くする（8行にして空いたぶん）。薬品名の欄をそのぶん狭くする
sh = wb["指示書"]
if sh.column_dimensions["E"].width < 16.5:
    sh.column_dimensions["E"].width = 16.5
    sh.column_dimensions["G"].width = 13.5
    sh.column_dimensions["B"].width = sh.column_dimensions["B"].width - 3
    done.append("指示書の列幅")
for name, rows, h in (("診断書", range(15, 23), 70), ("指示書", range(13, 21), 74)):
    for r in rows:
        if wb[name].row_dimensions[r].height != h:
            wb[name].row_dimensions[r].height = h
            done.append(f"{name}!行{r}の高さ")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
for d in done[:40]:
    print(" ", d)
