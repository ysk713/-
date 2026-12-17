"""2026-12-12 毎晩の試用 第2回で見つかったものを直す。

1. 用法が長い（全角で15字くらいを超える）と、診断書・指示書の用法の欄に入りきらず、
   下の行に重なって印刷されていた → ④で知らせる（半角の数字・空白は半分と数える）。
2. 「1回2吸入 1日2回（発作時は1回1吸入追加…）」「1日2回 発作時追加」のように、毎日使う分と
   発作時など頓用の分を1行に書くと、頓服あつかいで「90回分」になり、毎日の量（1日4吸入×90日）の
   半分しか頼めない書類になっていた → ④で知らせる（「1日2回まで」「1日最大…」のような上限の書き方は対象外）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "用法が長く" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

HALF = '{"0","1","2","3","4","5","6","7","8","9"," ","/",".","-","(",")"}'
for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    al = f'ASC(AL{r}&"")'
    width = f'(LEN({al})-SUMPRODUCT(LEN({al})-LEN(SUBSTITUTE({al},{HALF},"")))/2)'
    m1 = (f'&IF(AND(AE{r}="",入力値!B{r}&""<>"",{width}>15),'
          f'"用法が長く印刷で欄からはみ出す（全角15字くらいまで。いま"&ROUND({width},0)&"字ぶん。補足は自由通信欄へ）・","")')
    conds = []
    for k in (1, 2, 3, 4):
        p = f'SEARCH("1日{k}回",{al})'
        conds.append(f'IFERROR(AND(NOT(OR(MID({al},{p}+4,2)="まで",MID({al},{p}+4,2)="以内",'
                     f'MID({al},{p}+4,2)="を限",MID({al},{p}+4,1)="迄")),'
                     f'IF({p}>2,MID({al},{p}-2,2)<>"最大",TRUE)),FALSE)')
    m2 = (f'&IF(AND(AE{r}="",入力値!B{r}&""<>"",T{r}=0,OR({",".join(conds)})),'
          f'"毎日使う分と発作時など頓用の分が1行に（頓服あつかいで毎日の量が足りなくなる。2行に分け、頓用の行は「発作時」だけに）・","")')
    ws[f"AC{r}"] = ac[:-1] + m1 + m2 + ")"

wb.save(DST)
print("直しました：", DST)
