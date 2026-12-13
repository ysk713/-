"""2026-12-13 毎晩の試用 第2回で見つかったものを直す。

1. 用法の後ろに全角の空白が残っていると（「朝食後　」）、診断書が「朝食後　　1回1錠」と空白が2つ並び、
   指示書の用法の欄にも空白が残った → 用法の前後の空白を取り、途中の全角空白は半角1つにする。
（トローチ・うがい薬の⑤の説明は提案一覧の6で判断待ちなので、ここでは変えない。）
2. 購送できない薬（⑤に出た塗り薬など）の行で、④が「用量・日数」まで求めていた（行を消すしかないのに入力を求める）
   → ⑤に出た行では④で用量・日数を求めない（剤形は 12/09 夜2 から求めていない）。
"""
import re
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
iv = wb["入力値"]
done = 0
for k, r in enumerate(range(24, 34), start=1):
    # 1. 用法の空白
    x = iv[f"X{r}"].value
    src = f"INDEX(入力!$D$24:$D$33,{k})"
    old = f'SUBSTITUTE({src},"０","0")'
    new = f'SUBSTITUTE(TRIM(SUBSTITUTE({src},"　"," ")),"０","0")'
    if new not in x:
        assert x.count(old) == 1, r
        iv[f"X{r}"] = x.replace(old, new)
        done += 1
    # 2. ⑤の行では④で用量・日数を求めない
    ac = ws[f"AC{r}"].value
    o1 = f'IF(AND(入力値!E{r}="",Y{r}=0),"用量・"'
    n1 = f'IF(AND(AE{r}="",入力値!E{r}="",Y{r}=0),"用量・"'
    o2 = f'IF(IFERROR(V{r}*1,0)<=0,IF(AND(T{r}=0,'
    n2 = f'IF(AND(AE{r}="",IFERROR(V{r}*1,0)<=0),IF(AND(T{r}=0,'
    if n1 not in ac:
        assert ac.count(o1) == 1, (r, "用量")
        ac = ac.replace(o1, n1); done += 1
    if n2 not in ac:
        assert ac.count(o2) == 1, (r, "日数")
        ac = ac.replace(o2, n2); done += 1
    ws[f"AC{r}"] = ac
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
