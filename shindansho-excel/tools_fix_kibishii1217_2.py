"""厳しいチェック第2回（2026-12-17）の直し。何度かけても同じになる。
1. 病名の5列目（灰色の O18・O19）に貼り付けられた病名は使わない（診断書の病名・結び・候補に出さない）。チェック1で知らせる。
2. 9・10件目の薬（隠れた行。印刷されない）を診断書の結びの番号（（１）〜（８））に入れない。
3. 用法の「月経」を「月1回」の「月」と読まない（「月経痛時」が月1回あつかいで「約600日分」になっていた）。
4. 用法の「同じ時刻」「同時に」の「時」を頓服（「疼痛時」など）と読まない（ピル「1日1回 同じ時刻」・「レボドパと同時に1日5回」が頓服あつかいになっていた）。
5. 用法が「起床時・10時・13時・16時・19時」のように時刻の並びなら、その数を1日の回数にする（1日1回あつかいで量が足りなくなっていた）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []


def setf(cell, new):
    if cell.value != new:
        cell.value = new
        done.append(f"{cell.parent.title}!{cell.coordinate}")


# 1. O18・O19 を使わない
v = ws["DQ18"].value
for a in ("O18", "O19"):
    v = v.replace(f'&IF(OR(TRIM({a}&"")="",LEFT({a}&"",2)="例："),"","、"&TRIM({a}&""))', "")
setf(ws["DQ18"], v)
v = ws["DS18"].value
v = v.replace('&IF(OR(病名一覧!S1,病名一覧!S2),"","「"&TRIM(O18&"")&"」")', "")
v = v.replace('&IF(OR(病名一覧!AC1,病名一覧!AC2),"","「"&TRIM(O19&"")&"」")', "")
setf(ws["DS18"], v)
setf(ws["EQ18"], '=""')
setf(ws["EV18"], '=""')
setf(wb["病名一覧"]["R1"], '=""')
setf(wb["病名一覧"]["AB1"], '=""')
GRAY = 'AND(TRIM(O18&"")&TRIM(O19&"")<>"",LEFT(TRIM(O18&"")&TRIM(O19&""),2)<>"例：")'
setf(ws["E36"], f'=IF(AND(AK5="",NOT({GRAY})),"OK","未入力・誤りあり："&IF(AK5="","",LEFT(AK5,LEN(AK5)-1))'
     f'&IF({GRAY},IF(AK5="","","、")&"病名の5列目（灰色の欄）は使えません（病名は8個まで。灰色の欄の病名は印刷されません。左の8つの欄に入れ直してください）",""))')

# 2. 結びの番号に9・10件目を入れない
for addr in ("AU1", "AU2", "AU3", "AK3"):
    v = ws[addr].value
    for r in (32, 33):
        for kind in ("服用", "吸入", "貼付"):
            v = v.replace(f'DE{r}="{kind}"', "FALSE")
        v = v.replace(f'DF{r}<>""', "FALSE")
    setf(ws[addr], v)
for col in range(1, ws.max_column + 1):  # ほかの剤形の結び（AU4 以降など）も同じ形なら直す
    for row in (1, 2, 3, 4, 5, 6):
        c = ws.cell(row, col)
        if isinstance(c.value, str) and c.value.startswith("=") and "〜（１）" in c.value:
            v = c.value
            for r in (32, 33):
                v = v.replace(f'DF{r}<>""', "FALSE")
                for k in ("服用", "吸入", "貼付", "点眼", "注射", "使用"):
                    v = v.replace(f'DE{r}="{k}"', "FALSE")
            setf(c, v)

for r in range(24, 34):
    # 3. 「月経」の「月」を月1回と読まない
    for addr in (f"DL{r}", f"DM{r}", f"EA{r}", f"EW{r}", f"EX{r}", f"EY{r}", f"DX{r}", f"S{r}"):
        c = ws[addr]
        if not isinstance(c.value, str):
            continue
        v = c.value
        v = v.replace(f'SEARCH("月",AL{r}&"")', f'SEARCH("月",SUBSTITUTE(AL{r}&"","月経",""))')
        v = v.replace(f'SEARCH("月",ASC(AL{r}&""))', f'SEARCH("月",SUBSTITUTE(ASC(AL{r}&""),"月経",""))')
        setf(c, v)
    c = ws[f"DY{r}"]
    old = f'SUBSTITUTE(AL{r}&"","ヶ月","箇月")'
    if old in c.value and "月経" not in c.value:
        setf(c, c.value.replace(old, f'SUBSTITUTE(SUBSTITUTE(AL{r}&"","月経",""),"ヶ月","箇月")'))
    # 4. 「時刻」「同時」の「時」を頓服と読まない
    c = ws[f"W{r}"]
    v = c.value
    old = f'SUBSTITUTE(SUBSTITUTE(ASC(DZ{r}),"　"," "),"晩","夕"),"時間","")'
    new = f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(ASC(DZ{r}),"時刻",""),"同時",""),"　"," "),"晩","夕"),"時間","")'
    if old in v:
        v = v.replace(old, new)
    # 5. 時刻の並び（2つ以上の「○時」）なら、その数＋起床時・就寝時・寝る前を1日の回数に
    if "{0,1,2,3,4,5,6,7,8,9}" not in v:
        x = f'ASC(DZ{r}&"")'
        n = f'SUMPRODUCT((LEN({x})-LEN(SUBSTITUTE({x},{{0,1,2,3,4,5,6,7,8,9}}&"時","")))/2)'
        extra = (f'+ISNUMBER(SEARCH("起床",{x}))+ISNUMBER(SEARCH("就寝",{x}))+ISNUMBER(SEARCH("寝る前",{x}))')
        body = v[1:]
        v = (f'=IF(AND(DZ{r}<>"",NOT(ISNUMBER(SEARCH("頓",DZ{r}&""))),NOT(ISNUMBER(SEARCH("回",DZ{r}&""))),{n}>=2),'
             f'{n}{extra},{body})')
    setf(c, v)

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
