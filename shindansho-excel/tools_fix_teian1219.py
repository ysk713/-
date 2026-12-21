"""提案29・30・31を直す（利用者 2026-12-19「29,30,31を直す」）。何度かけても同じになる。
29：診断書と指示書の赤い注意書きを、どちらも表題のすぐ上の中央・同じ大きさ（13pt・太字）・下線なしにそろえる。
30：病名を略語（HT・DM・BPH など）だけで書いたら、チェック1で正式な病名で書くよう知らせる。
31：診断書の通信欄と、その下の結びの文のあいだを少しあける（通信欄の行を高くする）。
"""
import sys
from pathlib import Path
import openpyxl
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)

# --- 29 ---
D = wb["診断書"]
NOTE = "（原本は医薬品購送申込時に本省へ送付、写しは患者保管）"
if "D1:G1" in [str(m) for m in D.merged_cells.ranges]:
    D.unmerge_cells("D1:G1")
    D["D1"].value = None
if "A1:G1" not in [str(m) for m in D.merged_cells.ranges]:
    D.merge_cells("A1:G1")
D["A1"].value = NOTE
D["A1"].font = Font(name="游ゴシック", sz=13, b=True, color="FFE02020")
D["A1"].alignment = Alignment(horizontal="center", vertical="center")

S = wb["指示書"]
v = S["A1"].value
if isinstance(v, CellRichText):
    blocks = []
    for b in v:
        f = b.font
        nf = InlineFont(rFont=f.rFont, b=f.b, i=f.i, color=f.color, sz=f.sz)  # 下線をはずす
        blocks.append(TextBlock(nf, b.text))
    S["A1"].value = CellRichText(*blocks)

# --- 30 ---
I = wb["入力"]
ABBR = ["HT", "HTN", "DM", "T1DM", "T2DM", "DL", "DLP", "HL", "HLP", "HU", "HUA", "BPH", "OAB", "CKD", "COPD",
        "BA", "GERD", "RE", "AF", "PAF", "CHF", "HF", "IHD", "AP", "OMI", "CI", "RA", "OA", "AR", "AD", "SAS", "OSAS",
        "IBS", "UC", "CD", "DVT", "GU", "DU", "LC", "MDD", "GAD", "PD", "BD", "ADHD", "ASD", "SLE", "HBV", "HCV", "HIV",
        "MS", "MG", "PMS", "PMDD", "OP"]
arr = "{" + ",".join('"%s"' % a for a in ABBR) + "}"
norm = 'CHAR(10)&ASC(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(AK20,"、",CHAR(10)),",",CHAR(10)),"，",CHAR(10)),"　",CHAR(10))," ",CHAR(10)),"・",CHAR(10)))&CHAR(10)'
MSG = "病名に略語（本省で分からないことがあるので、HT→高血圧症、DM→2型糖尿病のように正式な病名で）／"
ADD = '&IF(AK20="","",IF(SUMPRODUCT(--ISNUMBER(SEARCH(CHAR(10)&' + arr + '&CHAR(10),' + norm + ')))>0,"' + MSG + '",""))'
f = I["AK5"].value
if MSG not in f:
    I["AK5"].value = f + ADD
assert I["AK5"].value.count(MSG) == 1 and len(I["AK5"].value) < 8000

G = wb["入力ガイド"]
for row in G.iter_rows():
    for c in row:
        if isinstance(c.value, str) and "略語" in c.value:
            print("入力ガイドに略語の説明あり：", c.coordinate)

# --- 31 ---
if (D.row_dimensions[25].height or 0) < 40.6:  # 第4回（12/20）で 46 に広げたので、それより低いときだけ
    D.row_dimensions[25].height = 40.6
assert D["A25"].alignment.vertical == "top"

wb.save(SRC)
print("提案29・30・31を直しました")
