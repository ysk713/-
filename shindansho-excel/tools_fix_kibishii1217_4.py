"""厳しいチェック第4回（2026-12-18）の直し。何度かけても同じになる。
1. 用法に「（血圧が100未満のときは飲まない）」「（食事をとらないときは飲まない）」のような
   「飲まないとき」の断り書きがあっても、毎日の薬を頓服あつかいにしない
   （「1日1回 朝食後（…のときは飲まない）」が「90回分」になり、「1日の回数が分からない」と出ていた）。
   1日の回数を読む列（DZ）で、断り書きの「〜ときは飲まない」などを読み飛ばす。
2. 隔日・週ごとに減らす薬など、期間の読み方が決まっている行（DX）には
   「毎日使う分と発作時など頓用の分が1行に」を出さない（「1日1回 隔日」で出ていた）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
NEG = ["のときは飲まない", "ときは飲まない", "時は飲まない", "のときは服用しない", "ときは服用しない", "時は服用しない",
       "のときは中止", "ときは中止", "時は中止", "のときは休む", "ときは休む", "時は休む"]
for r in range(24, 34):
    c = ws[f"DZ{r}"]
    v = c.value
    if "ときは飲まない" not in v:
        body = v[1:]
        for w in NEG:
            body = f'SUBSTITUTE({body},"{w}","")'
        c.value = "=" + body
        done.append(c.coordinate)
    c = ws[f"EY{r}"]
    old = f'IF(AND(AE{r}="",入力値!B{r}&""<>"",T{r}=0,OR('
    if old in c.value and c.value.count(old) == 1:
        c.value = c.value.replace(old, f'IF(AND(AE{r}="",入力値!B{r}&""<>"",T{r}=0,DX{r}="",OR(')
        done.append(c.coordinate)
    assert len(c.value) <= 8192, c.coordinate
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
