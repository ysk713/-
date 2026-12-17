"""夜通しの試用 第5回（2026-12-10 夜）で見つかった問題を直す。
  1. 用法「1日おき 朝」が毎日の薬として「1回1錠（1日1錠）　45日分」と印刷されていた（「隔日」「一日おき」は回数で正しい）
     → 1日の回数を読むとき（入力!DZ）「1日おき」を「隔日」と読む。「45回分（90日）」になる。
  2. 用量の欄に「2-1-0」（朝・昼・夕）と書くと「1回2-1-0錠」と印刷され、1日分使用量も空のまま何も言われなかった
     → ④で「用量に「2-1-0」のような書き方（朝・昼・夕・寝る前の欄に分けて）」と知らせる。
  3. 頓服の行で「頓服の上限」のつもりで「昼」の欄に3と入れると「1日3錠（昼3錠）　30日分」と印刷され、
     ④は「用量と不均等の両方に入力」としか言わなかった
     → 1日の回数のない用法（頓服・〜時）の行で朝・昼・夕・寝る前に数字があれば、
       ④で「頓服の行に朝・昼・夕・寝る前の数字（1日の上限は「頓服の上限」の欄へ）」と知らせる。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru5.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "1日おき" in str(ws["DZ24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    dz = ws[f"DZ{r}"].value
    old = f'=IF(ISNUMBER(FIND("休薬",AL{r}&"")),SUBSTITUTE(SUBSTITUTE(AL{r}&"","週","ｗ"),"月","ｍ"),AL{r})'
    assert dz == old, r
    ws[f"DZ{r}"] = (f'=SUBSTITUTE(SUBSTITUTE(IF(ISNUMBER(FIND("休薬",AL{r}&"")),SUBSTITUTE(SUBSTITUTE(AL{r}&"","週","ｗ"),"月","ｍ"),AL{r}&""),'
                    f'"1日おき","隔日"),"１日おき","隔日")')

    ac = ws[f"AC{r}"].value
    key = f'IF(AND(入力値!E{r}<>"",Y{r}>0),"用量と不均等の両方に入力（どちらか一方に）・","")'
    assert key in ac, r
    e = f'ASC(入力値!E{r}&"")'
    add = (f'&IF((LEN({e})-LEN(SUBSTITUTE({e},"-","")))>=2,"用量に「2-1-0」のような書き方（朝・昼・夕・寝る前の欄に分けて）・","")'
           f'&IF(AND(Y{r}>0,W{r}="",AL{r}<>"",NOT(OR(ISNUMBER(SEARCH("週",AL{r}&"")),ISNUMBER(SEARCH("月",AL{r}&"")),'
           f'ISNUMBER(SEARCH("隔日",AL{r}&"")),ISNUMBER(SEARCH("おき",AL{r}&""))))),'
           f'"頓服の行に朝・昼・夕・寝る前の数字（1日の上限は「頓服の上限」の欄へ）・","")')
    ws[f"AC{r}"] = ac.replace(key, key + add, 1)

wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
