"""週末の厳しいチェック 第1回（2026-12-19）で見つかった問題を直す。何度かけても同じになる。

1. 発行日が3か月より前（診断書・指示書の有効期限は3か月）でも何も知らせなかった。
   チェック1で「発行日（○日前の日付です。診断書・指示書の有効期限は3か月です）」と知らせる。
2. 会社名の欄に「東和薬品株式会社」「（DSEP）」と書くと、そのまま「アムロジピン錠「東和薬品株式会社」」と印刷された。
   会社名から「株式会社」「（株）」「㈱」とかっこを除いて印刷する（「東和薬品」「DSEP」）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
iv = wb["入力値"]
done = []

# 1. 古い発行日
c = ws["AK5"]
old = 'IF(N(AK8)-TODAY()>=14,"発行日（今日より"&(N(AK8)-TODAY())&"日先の日付になっています。年月日を確かめてください）／","")'
new = ('IF(N(AK8)-TODAY()>=14,"発行日（今日より"&(N(AK8)-TODAY())&"日先の日付になっています。年月日を確かめてください）／",'
       'IF(TODAY()-N(AK8)>92,"発行日（"&(TODAY()-N(AK8))&"日前の日付です。診断書・指示書の有効期限は3か月です）／",""))')
if "日前の日付です" not in c.value:
    assert old in c.value, "AK5 の式が想定と違う"
    c.value = c.value.replace(old, new, 1)
    done.append("入力!AK5（古い発行日）")

# 2. 会社名から「株式会社」とかっこを除く
def clean(x):
    for s in ["株式会社", "（株）", "(株)", "㈱", "（", "）", "(", ")"]:
        x = f'SUBSTITUTE({x},"{s}","")'
    return x

for r in range(24, 34):
    cell = iv[f"DG{r}"]
    v = cell.value
    if "株式会社" in v:
        continue
    tail = f",DP{r})"
    assert v.endswith(tail), f"入力値!DG{r} の式が想定と違う"
    cell.value = v[: -len(tail)] + "," + clean(f"DP{r}") + ")"
    done.append(f"入力値!DG{r}")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
