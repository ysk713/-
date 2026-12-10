"""2026-12-10 毎晩の試用 第5回で見つかったものを直す。

1. 日数・用量の欄に、ほかの書類から貼り付けた改行・タブ・前後の空白がついていても数字として読む
   （「90」＋改行で「日数（1以上の数字）」と出ていた）。
2. 用法から1日の回数が分からず、頓服らしい言葉（頓・時・適宜・必要）もないときも④で知らせる
   （英語の「1 tablet daily」が知らせなしに頓服扱いで「90回分」になっていた）。
3. 朝昼夕寝る前の欄に文字を入れたときの知らせに、なくした「補足」の列の案内が残っていたのを直す。
4. 「両方に同じ規格」の参考に出す薬品名から、貼り付けの改行・タブを除く。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
if "頓服なら「疼痛時」" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    i = r - 23
    # 1. 日数・用量
    for col, src in [("J", "H"), ("E", "E")]:
        v = wv[f"{col}{r}"].value
        x = f"INDEX(入力!${src}$24:${src}$33,{i})"
        tail = f',"",{x}))'
        assert v.endswith(tail), (r, col)
        wv[f"{col}{r}"] = v[: -len(tail)] + f',"",IF(ISTEXT({x}),TRIM(CLEAN({x})),{x})))'

    ac = ws[f"AC{r}"].value
    # 2. 用法から回数が分からない
    al = f'AL{r}&""'
    old = (f'IF(AND(入力値!B{r}<>"",W{r}="",ISNUMBER(SEARCH("食",{al})),NOT(OR(ISNUMBER(SEARCH("隔日",{al})),ISNUMBER(SEARCH("おき",{al})),ISNUMBER(SEARCH("週",{al}))))),'
           f'"用法から1日の回数が分からない（「毎食後」「朝夕食後」「1日3回食直前」のように）・","")')
    assert ac.count(old) == 1, r
    prn = "".join(f'ISNUMBER(SEARCH("{w}",{al})),' for w in ["頓", "時", "適宜", "必要", "屯"])[:-1]
    new = (f'IF(AND(入力値!B{r}<>"",W{r}="",OR(ISNUMBER(SEARCH("食",{al})),AND(AE{r}="",DX{r}="",Y{r}=0,NOT(OR({prn})))),'
           f'NOT(OR(ISNUMBER(SEARCH("隔日",{al})),ISNUMBER(SEARCH("おき",{al})),ISNUMBER(SEARCH("週",{al}))))),'
           f'"用法から1日の回数が分からない（「毎食後」「朝夕食後」「1日1回」のように。頓服なら「疼痛時」「頓服」）・","")')
    ac = ac.replace(old, new)
    # 3. 補足の案内
    a = "朝昼夕寝る前の欄に文字（補足は「補足」の列へ。ここは数字だけ）・"
    assert ac.count(a) == 1, r
    ac = ac.replace(a, "朝昼夕寝る前の欄に文字（ここは数字だけ。条件などは用法の欄へ）・")
    ws[f"AC{r}"] = ac

    # 4. 両方に同じ規格の表示
    ec = ws[f"EC{r}"].value
    a = f'"（{i}）"&入力値!B{r}&"　"'
    assert ec.count(a) == 1, r
    ws[f"EC{r}"] = ec.replace(a, f'"（{i}）"&TRIM(CLEAN(入力値!B{r}))&"　"')

wb.save(DST)
print("直しました：", DST)
