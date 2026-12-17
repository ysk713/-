"""2026-12-10 毎晩の試用 第1回で見つかったものを直す。

1. 週1回・月1回・隔日の薬で1回に何回か飲む（MTX「週1回 月曜朝夕・火曜朝」など）ときは、
   指示書の日数の欄を「13週分（計39カプセル）」とする。
   これまで「用量 1カプセル／13回分」だけで、13カプセルと読まれるおそれがあった。
2. 「薬品名と含有量の欄の両方に同じ規格」の参考（42行目）に、⑤で購送できない行（注射薬など）は出さない。
3. 職員コードの途中の空白（「AB 12C」）を取り除く。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
if "\"（計\"" in str(ws["S24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    s = ws[f"S{r}"].value
    tail = (f'V{r}&IF(T{r}=1,"日分","回分")&IF(DX{r}="週","（"&DW{r}/7&"週）",IF(DX{r}="月","（"&DW{r}/30&"か月）",'
            f'IF(DX{r}="日","（"&DW{r}&"日）","")))')
    assert s.count(tail) == 1, r
    multi = (f'IF(AND(N(EA{r})>1,OR(DX{r}="週",DX{r}="月",DX{r}="日")),'
             f'IF(DX{r}="週",DW{r}/7&"週分",IF(DX{r}="月",DW{r}/30&"か月分",DW{r}&"日分"))&"（計"&ROUND(AW{r},2)&AA{r}&"）",')
    ws[f"S{r}"] = s.replace(tail, multi + tail + ")")

    ec = ws[f"EC{r}"].value
    a = f'=IF(AND(入力値!B{r}<>"",'
    assert ec.startswith(a), r
    ws[f"EC{r}"] = f'=IF(AND(AE{r}="",入力値!B{r}<>"",' + ec[len(a):]

e8 = wv["E8"].value
a = '(Y8,"ａ","a")'
assert e8.count(a) == 1
wv["E8"] = e8.replace(a, '(SUBSTITUTE(SUBSTITUTE(Y8," ",""),"　",""),"ａ","a")')

wb.save(DST)
print("直しました：", DST)
