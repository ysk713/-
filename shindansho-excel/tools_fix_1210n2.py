"""2026-12-10 毎晩の試用 第2回で見つかったものを直す。

1. 「隔週」を2週に1回として数える（これまで週1回とみなし「7回分（7週）」になっていた。正しくは14週）。
2. 頓服の上限に「1日3回まで」と書くと「1日1回まで」と印刷されていた。頭の「1日」を外して回数を読む。
3. 同じ薬・同じ含有量の行の知らせは、用法も同じときだけ（漸減で「最初の14日」「15日目から」と分けた行は知らせない）。
4. ④のまとめ「未入力の欄が多い」は、抜けた欄の名前（含有量・用法など）が4つ以上のときだけ出す
   （「・」を含む長い知らせが1つでも「未入力の欄が多い（4か所）」と出ていた）。
5. 用法に曜日（月水金・火木土日など）を並べて「週」がないときは④で知らせる
   （「月」を月1回、「火木土日」を毎日と読んでしまうため）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "曜日で飲む薬" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    # 1. 隔週
    dw = ws[f"DW{r}"].value
    a = f'ROUNDUP(V{r}/MAX(1,IFERROR(VALUE(MID(DY{r},FIND("週",DY{r})+1,1)),1)),0)*7'
    assert dw.count(a) == 1, r
    ws[f"DW{r}"] = dw.replace(a, f'IF(ISNUMBER(FIND("隔週",DY{r})),V{r}*14,{a})')

    # 2. 頓服の上限「1日3回まで」
    dn = ws[f"DN{r}"].value
    t = f'SUBSTITUTE(ASC(TRIM(入力値!L{r}&""))," ","")'
    assert dn.count(t) == 4, r
    ws[f"DN{r}"] = dn.replace(t, f'IF(LEFT({t},2)="1日",MID({t},3,99),{t})')

    # 3・5. 同じ薬の知らせは用法も同じとき、曜日の知らせ
    ac = ws[f"AC{r}"].value
    a = f'IF(SUMPRODUCT((入力値!$B$24:$B$33=入力値!B{r})*(入力値!$C$24:$C$33&""=入力値!C{r}&""))>1,"同じ薬・同じ含有量の行がほかにもある（1行にまとめる）・","")'
    assert ac.count(a) == 1, r
    al = f'(AL{r}&"")'
    wd = (f'IF(AND(NOT(ISNUMBER(SEARCH("週",{al}))),LEN({al})-LEN(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({al},"火",""),"水",""),"木",""),"金",""),"土",""))>=2),'
          f'"曜日で飲む薬は「週3回（月水金）」のように書き、日数の欄に回数を・","")')
    b = (f'IF(SUMPRODUCT((入力値!$B$24:$B$33=入力値!B{r})*(入力値!$C$24:$C$33&""=入力値!C{r}&"")*($AL$24:$AL$33&""=AL{r}&""))>1,'
         f'"同じ薬・同じ含有量・同じ用法の行がほかにもある（1行にまとめる）・","")&' + wd)
    ws[f"AC{r}"] = ac.replace(a, b)

    # 4. 未入力の欄が多い
    ad = ws[f"AD{r}"].value
    n = f'(LEN(AC{r})-LEN(SUBSTITUTE(AC{r},"・","")))'
    a = f'IF({n}>=4,'
    assert ad.count(a) == 1, r
    ws[f"AD{r}"] = ad.replace(a, f'IF(AND({n}>=4,LEN(AC{r})<=5*{n}),')

wb.save(DST)
print("直しました：", DST)
