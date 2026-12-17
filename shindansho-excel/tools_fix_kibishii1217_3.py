"""厳しいチェック第3回（2026-12-18）の直し。何度かけても同じになる。
1. 1日の回数を読むところ（W列）でも「月経」の「月」を月1回と読まない
   （「1日2回 朝夕食後（月経開始日から）」が頓服あつかいの「90回分」になっていた）。
2. 漢方（包装単位42包）を単位 g・1回の量が1包と合わない量（例：5g）で入れたとき、
   g の総量を包の数とくらべた知らせ（「総量1350が42の倍数でない」）を出さず、単位を「包」にすると確かめられると知らせる。
3. 1件目の薬（24行）にだけ抜けていた「1回量が半端な包（gで量るなら単位をgに）」の知らせを足す（2件目以降と同じに）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
for r in range(24, 34):
    c = ws[f"W{r}"]
    old = f'SEARCH("月",SUBSTITUTE(SUBSTITUTE(ASC(DZ{r}),"　"," "),"晩","夕"))'
    if old in c.value:
        c.value = c.value.replace(old, f'SEARCH("月",SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(ASC(DZ{r}),"月経",""),"　"," "),"晩","夕"))')
        done.append(c.coordinate)
    c = ws[f"EX{r}"]
    KAMPO = f'AND(NOT(DH{r}),N(AV{r})=42,TRIM(ASC(入力値!F{r}&""))="g")'
    old = f'IF(AND(N(AV{r})>0,ISNUMBER(AW{r}),AW{r}>0),IF(MOD(ROUND(AW{r},3),AV{r})<>0,'
    if old in c.value:
        v = c.value.replace(old, f'IF(AND(N(AV{r})>0,ISNUMBER(AW{r}),AW{r}>0,NOT({KAMPO})),IF(MOD(ROUND(AW{r},3),AV{r})<>0,')
        head = f'=IF(入力値!B{r}="","",'
        assert v.startswith(head)
        v = (f'=IF(入力値!B{r}="","",IF({KAMPO},"漢方を g で入れると包装単位（42包）を確かめられません'
             f'（単位を「包」、用量を1回の包の数にすると確かめられます）・","")&' + v[len(f'=IF(入力値!B{r}="","",'):])
        c.value = v
        done.append(c.coordinate)
    c = ws[f"EX{r}"]
    if "1回量が半端な包" not in c.value:
        head = f'=IF(入力値!B{r}="","",'
        c.value = head + (f'IF(AND(TRIM(入力値!F{r}&"")="包",ISNUMBER(U{r}),IFERROR(MOD(U{r},1)<>0,FALSE)),'
                          f'"1回量が半端な包（gで量るなら単位をgに）・","")&') + c.value[len(head):]
        done.append(c.coordinate + "（半端な包）")
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
