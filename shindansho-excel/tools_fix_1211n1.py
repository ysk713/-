"""2026-12-11 毎晩の試用 第1回で見つかったものを直す。

1. 用量の「½」「¼」「¾」を 1/2・1/4・3/4 として読む（「½」は診断書にそのまま出て、指示書の量が空、知らせもなかった）。
2. 用量が数字として読めないとき（「1錠半」など）は④で知らせる（知らせなしに量が空で印刷されていた）。
3. 用法に「朝1錠夕2錠」のように量を2つ以上書いたときは④で知らせる
   （用量の3を1回量とみなし「1回3錠（1日6錠）」と誤って印刷されていた）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
if "用量が数字として読めない" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    i = r - 23
    # 1. ½ など
    v = wv[f"E{r}"].value
    x = f"INDEX(入力!$E$24:$E$33,{i})"
    a = f"TRIM(CLEAN({x}))"
    assert v.count(a) == 1, r
    wv[f"E{r}"] = v.replace(a, f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({a},"½","1/2"),"¼","1/4"),"¾","3/4")')

    ac = ws[f"AC{r}"].value
    assert ac.endswith(")"), r
    e = f'ASC(入力値!E{r}&"")'
    al = f'(AL{r}&"")'
    msg2 = (f'&IF(AND(AE{r}="",入力値!E{r}&""<>"",Y{r}=0,NOT(ISNUMBER(U{r})),'
            f'NOT(OR(ISNUMBER(SEARCH("mg",{e})),ISNUMBER(SEARCH("μg",{e})),ISNUMBER(SEARCH("mcg",{e})))),'
            f'(LEN({e})-LEN(SUBSTITUTE({e},"-","")))<2),'
            f'"用量が数字として読めない（例：1、0.5、1/2）・","")')
    msg3 = (f'&IF(AND(AE{r}="",OR((LEN({al})-LEN(SUBSTITUTE({al},"錠","")))>=2,'
            f'(LEN({al})-LEN(SUBSTITUTE({al},"包","")))>=2,'
            f'(LEN({al})-LEN(SUBSTITUTE({al},"カプセル","")))>=8)),'
            f'"用法に量が2つ以上（「朝2錠・夕1錠」のように量が違うときは朝・昼・夕・寝る前の欄に。用法は「朝夕食後」）・","")')
    ws[f"AC{r}"] = ac[:-1] + msg2 + msg3 + ")"

wb.save(DST)
print("直しました：", DST)
