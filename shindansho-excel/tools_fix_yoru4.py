"""夜通しの試用 第4回（2026-12-10 夜）で見つかった問題を直す。
  1. 用法を「1日1回 21日間服用後7日間休薬」のように「日間」で書くと周期の薬と分からず「63日分」になっていた
     → 用法の読み取り（入力!DY）で「日間服用」「日間休薬」「日間投与」（週間も）を「日服用」などにそろえる。
  2. 用法が「21日服用7日休薬」だけ（1日の回数なし）だと「63回分」と印刷され、何も言われなかった
     → ④で「用法に1日の回数がない」と知らせる。
  3. 薬品名を空けたまま、含有量・用法・日数・会社名だけ入れた行は、何も言われず印刷にも出なかった
     → ④で「薬品名が空なのに、ほかの欄に入力がある」と知らせる。
  4. 週1回の薬の日数の欄に「90」と書くと「期間が約630日分で100日を超える」とだけ出て、何を直せばよいか分からなかった
     → 100日を超えるときの知らせに、直し方を添える（週・月の薬は回数、周期の薬は飲む日の合計）。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru4.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "日間服用" in str(ws["DY24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    n = r - 23
    # 1. 日間・週間をそろえる
    dy = ws[f"DY{r}"].value
    assert dy.startswith("=")
    inner = dy[1:]
    for a, b in [("日間服用", "日服用"), ("日間休薬", "日休薬"), ("日間投与", "日投与"),
                 ("週間服用", "週服用"), ("週間休薬", "週休薬"), ("週間投与", "週投与")]:
        inner = f'SUBSTITUTE({inner},"{a}","{b}")'
    ws[f"DY{r}"] = "=" + inner

    ac = ws[f"AC{r}"].value
    # 4. 100日の知らせに直し方を添える
    old = f'"期間が約"&DW{r}&"日分で100日を超える（購送は最大100日分まで）・"'
    assert old in ac, r
    new = (f'"期間が約"&DW{r}&"日分で100日を超える（購送は最大100日分まで"'
           f'&IF(OR(DX{r}="週",DX{r}="月",DX{r}="日"),"。週1回・月1回などの薬は日数の欄に回数を（13週なら13）",'
           f'IF(DX{r}="周期","。日数の欄は飲む日の合計（休薬の日は数えない）",""))&"）・"')
    ac = ac.replace(old, new)
    # 2. 休薬のある用法に1日の回数がない
    key = f'&IF(AND(ISNUMBER(DW{r}),N(DW{r})>100)'
    assert key in ac, r
    ac = ac.replace(key, f'&IF(AND(N(DU{r})>0,W{r}=""),"用法に1日の回数がない（例：1日1回（21日服用・7日休薬））・","")' + key, 1)
    ws[f"AC{r}"] = ac

    # 3. 薬品名が空なのに、ほかの欄に入力がある
    ad = ws[f"AD{r}"].value
    head = f'=IF(AC{r}="",IF(AND('
    assert ad.startswith(head), r
    filled = (f'SUMPRODUCT((LEN(入力!C{r}:H{r}&"")>0)*(LEFT(入力!C{r}:H{r}&"",2)<>"例："))'
              f'+AND(TRIM(入力!DG{r}&"")<>"",LEFT(入力!DG{r}&"",2)<>"例：")')
    ad = (f'=IF(AC{r}="",IF(AND(入力値!B{r}="",{filled}>0),"（{n}）薬品名が空なのに、ほかの欄に入力がある（薬品名を入れるか、その行を消す）　","")'
          f'&IF(AND(' + ad[len(head):])
    ws[f"AD{r}"] = ad

wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
