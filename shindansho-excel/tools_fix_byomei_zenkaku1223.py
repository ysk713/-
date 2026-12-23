"""病名の候補を、全角の数字・英字で打っても出るようにする（利用者 2026-12-23「２型の２が全角だと、候補に2型糖尿病が出てこない。」）。
病名一覧の名前は半角（2型糖尿病・QT延長症候群・IgA腎症）なので、探す文字（J1・L1…）の全角の数字・英字・記号を半角の大文字にそろえる
（探し方は大文字・小文字を区別しない）。書き足した病名（1003行目から）が全角で書いてあっても見つかるよう、隠れたD列にもそろえた名前を足す。
何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
b = wb["病名一覧"]
if "SUBSTITUTE" in b["J1"].value:
    print("すでに直してあります")
    sys.exit()
Z = "０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ－"
Y = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-"


def half(x):
    x = f"UPPER({x})"
    for z, y in zip(Z, Y):
        x = f'SUBSTITUTE({x},"{z}","{y}")'
    return x


n = 0
for col in ("J", "L", "N", "P", "R", "T", "V", "X", "Z", "AB"):
    c, k = b[f"{col}1"], b.cell(2, openpyxl.utils.column_index_from_string(col) + 1)
    if "入力!" not in c.value:  # 使わない欄（5列目）
        continue
    raw = c.value[1:]
    c.value = "=" + half(raw)
    # 打った文字そのものが一覧にあるか（書き足した全角の病名）も見る
    assert k.value.endswith(">0"), k.value
    k.value = k.value[:-2] + f"+COUNTIF($A$3:$A$1400,{raw})+COUNTIF($AE$3:$AE$100,{raw})>0"
    n += 1
for r in range(1003, 1401):
    c = b[f"D{r}"]
    old = c.value[1:] if isinstance(c.value, str) and c.value.startswith("=") else '""'
    c.value = f'={old}&IF($A{r}="","","／"&{half(f"$A{r}")})'
wb.save(SRC)
print(f"全角の数字・英字でも候補が出るようにしました（{n}欄）")
