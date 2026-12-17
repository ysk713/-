"""厳しいチェック第5回（2026-12-18）の直し。何度かけても同じになる。
1. 用法に「（症状が落ち着いたら主治医と相談のうえ減らす）」のような先の見通しの断り書きがあっても、
   毎日の薬を頓服あつかいにしない（「1日3回 毎食後（症状が落ち着いたら…）」が「90回分」になっていた）。
   1日の回数を読む列（DZ）で「症状が落ち着いたら」などを読み飛ばす。
2. 入力シート2行目の「使い方」の1行を読みやすく（9pt・斜体・薄い灰色 → 10pt・斜体なし・濃い灰色）。
3. 発行日の右の説明（J3）の文字色を、ほかの説明と同じ灰色に（薄すぎて読みにくかった）。
"""
import sys
from pathlib import Path
import openpyxl
from copy import copy

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
NEG = ["症状が落ち着いたら", "症状がおちついたら", "症状が安定したら", "症状が治まったら", "症状がおさまったら", "症状が改善したら", "症状が良くなったら"]
for r in range(24, 34):
    c = ws[f"DZ{r}"]
    if "症状が落ち着いたら" not in c.value:
        body = c.value[1:]
        for w in NEG:
            body = f'SUBSTITUTE({body},"{w}","")'
        c.value = "=" + body
        done.append(c.coordinate)
a2 = ws["A2"]
if a2.font.sz != 10 or a2.font.i:
    f = copy(a2.font); f.sz = 10; f.i = False; f.color = "FF595959"; a2.font = f
    done.append("A2")
j3 = ws["J3"]
if j3.font.color is not None and j3.font.color.type == "rgb" and j3.font.color.rgb == "FFA6A6A6":
    f = copy(j3.font); f.color = "FF808080"; j3.font = f
    done.append("J3")
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
