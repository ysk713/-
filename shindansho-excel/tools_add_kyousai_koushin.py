"""本体（shindansho-shijisho.xlsx）に「共済公信」（共済組合関係書類提出の公信の表紙）のタブを作る（作り直す）。
2026-12-08 利用者の希望：「共済公信の表紙も自動で作成したい。個人用医薬品関係書類、名前だけ入れる、それ以外は空白」。
様式は利用者から受け取った「共済組合関係書類送付用（公信）」に合わせた。入れるのは
  ・「下記の通り＊　　関係書類を…」の＊の欄：個人用医薬品
  ・組合員氏名（1行目）：申込書の申込者氏名（本人なら患者氏名、家族なら職員氏名）
と、公館名（患者の所属。2026-12-08 追加）。号・日付・件数・備考は空欄。表紙は全部ロックなし（自由に書き換えられる）。印刷は他の書類と別（このタブを選んで印刷）。
    python3 shindansho-excel/tools_add_kyousai_koushin.py   → そのあと python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Font, Border, Side, Protection
from openpyxl.worksheet.properties import PageSetupProperties

DST = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
NAME = "共済公信"

wb = openpyxl.load_workbook(DST)
if NAME in wb.sheetnames:
    del wb[NAME]
ws = wb.create_sheet(NAME, index=wb.sheetnames.index("委任状") + 1)
F = lambda sz, b=False: Font(name="ＭＳ 明朝", size=sz, bold=b)
for k, w in zip("ABCDEFGHI", (4, 12, 12, 12, 10, 12, 12, 10, 4)):
    ws.column_dimensions[k].width = w


def put(rng, val, sz=12, b=False, h="left", v="center", wrap=False, height=None):
    a = rng.split(":")[0]
    if ":" in rng:
        ws.merge_cells(rng)
    c = ws[a]
    c.value = val
    c.font = F(sz, b)
    c.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
    if height:
        ws.row_dimensions[c.row].height = height
    return c


thin = Side(style="thin")
put("E3:H3", "共　第　　　　　　　号", 11, height=20)
put("E4:H4", "令和　　　年　　　月　　　日", 11, height=20)
put("A7:F7", "外務省共済組合本部長殿", 15, height=30)
put("D9:H9", '=IF(OR(診断書!C8="",診断書!C8="該当コードなし"),"在",診断書!C8)', 14, h="right", height=30)   # 患者所属の公館名（大使館・総領事館など）
ws["D9"].alignment = Alignment(horizontal="right", vertical="center", shrink_to_fit=True)
# 公館名の下は代表者の氏名の欄（大使・総領事・臨時代理大使など。2026-12-08 利用者の希望）。入力シート14行目から入る。公館名と同じ字・行の高さ
put("D10:H10", "=入力値!D14", 14, h="right", height=30)   # 入力シートの「公館の代表者」
ws["D10"].alignment = Alignment(horizontal="right", vertical="center", shrink_to_fit=True)
put("B12:G12", "　共済組合関係書類提出", 15, height=34)
put("A15:C15", "下記の通り　＊", 14, height=30)
c = put("D15:F15", "個人用医薬品", 14, h="center")
for col in "DEF":
    ws[f"{col}15"].border = Border(bottom=thin)
put("G15:H15", "関係書類を別", 14)
put("A16:H16", "添提出するのでよろしくお取り計い願いたい。", 14, height=30)
put("A18:H18", "記", 16, h="center", height=34)

bd = Border(left=thin, right=thin, top=thin, bottom=thin)
put("B20:D20", "組　合　員　氏　名", 11, h="center", height=30)
put("E20", "件　数", 11, h="center")
put("F20:H20", "備　　　　考", 11, h="center")
for r in range(21, 28):
    ws.row_dimensions[r].height = 30
    if r == 21:
        put("B21:D21", "=申込書!F9", 13, h="center")   # 申込者氏名（本人なら患者、家族なら職員）
    else:
        ws.merge_cells(f"B{r}:D{r}")
    ws.merge_cells(f"F{r}:H{r}")
for r in range(20, 28):
    for col in "BCDEFGH":
        ws[f"{col}{r}"].border = bd

notes = [
    ("（注１）", "＊は療養費、貸付金、オアシス・マイペース、赴任者保険、書籍、個人用医薬品、人間・脳ドック助成願等を具体的に記入の上、それぞれ別公信とすること。"),
    ("（注２）", "療養費請求書には必ず医療機関等のオリジナルの領収書（訳文添付）及び支払明細書を添付のこと。"),
    ("（注３）", "赴任者保険請求には医療機関等の領収書の（写）を添付のこと。但し、縮てん不適用（キャッシュレスサービス等）に加入の場合は、オリジナルの領収書を添付のこと。"),
]
r = 29
for (lab, txt), hgt in zip(notes, (34, 30, 44)):
    put(f"A{r}:B{r}", lab, 10, h="right", v="top")
    put(f"C{r}:H{r}", txt, 10, v="top", wrap=True, height=hgt)
    r += 1
last = r - 1

# 2026-12-08 利用者の希望「この表紙は全部ロックをはずして自由記載に」：シートの保護をかけず、全部のセルを書き換えられるようにする
for row in ws.iter_rows(min_row=1, max_row=last, max_col=9):
    for c in row:
        c.protection = Protection(locked=False)
for r in range(21, 28):
    ws[f"E{r}"].font = F(12); ws[f"E{r}"].alignment = Alignment(horizontal="center", vertical="center")
    ws[f"F{r}"].font = F(11); ws[f"F{r}"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, shrink_to_fit=False)
    if r > 21:
        ws[f"B{r}"].font = F(13); ws[f"B{r}"].alignment = Alignment(horizontal="center", vertical="center")
ws.sheet_view.showGridLines = False
ws.print_area = f"A1:I{last}"
ws.page_setup.paperSize = 9
ws.page_setup.orientation = "portrait"
ws.page_setup.fitToWidth = 1
ws.page_setup.fitToHeight = 1
ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
ws.page_margins.left = ws.page_margins.right = 0.7
ws.page_margins.top = 0.9
ws.protection.sheet = False
wb.save(DST)
print("共済公信のタブを作りました。続けて tools_build.py を実行してください")
