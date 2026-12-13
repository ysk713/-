"""2026-12-13 毎晩の試用 第1回で見つかったものを直す。

1. 病名の欄2つに同じ病名（「高血圧症」と「高血圧症」）を入れると、診断書の結びが「高血圧症、高血圧症にて…」と
   2回並んで印刷され、✅のままだった → ③で「病名「高血圧症」が2回（診断書に2回並びます。1つ消す）」と知らせる。
2. 第12/12-6回で広げた「ℹ 頓服の1日の最大回数が書かれていません」が、用法を空けた行（④で「用法」と出る）や、
   購送できない薬（⑤に出たエピペンなど）にも出ていた → 用法が書いてあり、⑤に出ていない行だけにする。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
done = 0
for r in range(24, 34):
    dl = ws[f"DL{r}"].value
    g = f'TRIM(AL{r}&"")<>"",AE{r}="",'
    if g not in dl:
        old = f'入力値!B{r}<>"",'
        assert dl.count(old) == 1, r
        ws[f"DL{r}"] = dl.replace(old, old + g)
        done += 1
e = ws["E38"].value
if "が2回（診断書に2回並びます" not in e:
    cells = ["D18", "F18", "H18", "K18", "O18", "D19", "F19", "H19", "K19", "O19"]
    dup = '"OK"'
    for c in reversed(cells):
        t = f'TRIM(入力!{c}&"")'
        dup = (f'IF(AND(LEN({t})>=1,LEFT({t},2)<>"例：",COUNTIF(入力!$D$18:$P$19,{t})>1),'
               f'"病名「"&{t}&"」が2回（診断書に2回並びます。1つ消す）",{dup})')
    assert e.endswith('"OK"' + ")" * 12), e[-40:]
    ws["E38"] = e[: -len('"OK"' + ")" * 12)] + dup + ")" * 12
    done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
