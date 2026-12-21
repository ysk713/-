"""週末の厳しいチェック 第1回（2026-12-19）で見つかった問題を直す。何度かけても同じになる。

1. （取り消し）発行日が3か月より前なら知らせる → 利用者の判断（2026-11-16）でやめているので、第2回で取り消した。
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

# 1. 古い発行日の知らせは、利用者の判断（2026-11-16「3か月以内は患者の申込書の問題」）でやめているので足さない（第2回で取り消し。tools_fix_kibishii1219_2.py）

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
