"""2026-12-12 毎晩の試用 第3回で見つかったものを直す。

1. ステロイドの漸減（4錠を14日→3錠を14日→2錠を62日）を量ごとに行を分けて書くと、
   ④で「同じ薬・同じ含有量・同じ用法の行がほかにもある（1行にまとめる）」と出て、
   まとめようがないのに⚠が消えなかった → 1日量が違う行どうしなら、量を変える予定を
   自由通信欄に書くよう案内し、自由通信欄に「減量」「増量」などがあれば知らせない。
   （1日量も同じ行がほかにあるときは、これまでどおり「1行にまとめる」。）
2. 用法に「朝食後（2週ごとに1錠ずつ減量）」と書くと「2週ごと」を2週に1回の薬と読み、
   「期間が約1260日分」「日数の欄に回数を」と見当違いの知らせになっていた
   → 用法に減量・増量・漸減・漸増があれば④で「量ごとに行を分け、予定は自由通信欄へ」と知らせる。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "量を変える予定" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

FREE = 'ASC(入力!$D$34&"")'
free_ok = "OR(" + ",".join(f'ISNUMBER(SEARCH("{k}",{FREE}))' for k in ("減量", "増量", "漸減", "漸増", "減ら", "増や")) + ")"
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    same = f'(入力値!$B$24:$B$33=入力値!B{r})*(入力値!$C$24:$C$33&""=入力値!C{r}&"")*($AL$24:$AL$33&""=AL{r}&"")'
    old = f'IF(SUMPRODUCT({same})>1,"同じ薬・同じ含有量・同じ用法の行がほかにもある（1行にまとめる）・","")'
    assert ac.count(old) == 1, r
    new = (f'IF(SUMPRODUCT({same})>1,IF(SUMPRODUCT({same}*($O$24:$O$33&""=O{r}&""))>1,'
           f'"同じ薬・同じ含有量・同じ用法の行がほかにもある（1行にまとめる）・",'
           f'IF({free_ok},"","同じ薬・同じ用法で1日量の違う行がある（途中で量を変える予定なら、自由通信欄に「2週ごとに1錠ずつ減量」のように書く）・")),"")')
    ac = ac.replace(old, new)
    al = f'ASC(AL{r}&"")'
    taper = "OR(" + ",".join(f'ISNUMBER(SEARCH("{k}",{al}))' for k in ("減量", "増量", "漸減", "漸増")) + ")"
    m = (f'&IF(AND(AE{r}="",入力値!B{r}&""<>"",{taper}),'
         f'"用法に量を変える予定（用法に書くと期間を正しく計算できない。量ごとに行を分け、予定は自由通信欄へ）・","")')
    assert ac.endswith(")"), r
    ws[f"AC{r}"] = ac[:-1] + m + ")"

wb.save(DST)
print("直しました：", DST)
