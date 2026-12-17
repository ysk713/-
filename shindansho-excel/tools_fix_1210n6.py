"""2026-12-10 毎晩の試用 第6回で見つかったものを直す。

用法の中の「週」「か月」が期間の説明（「朝食後（最初の4週）」「（5週目から）」「（最初の1か月）」「1日1回（2週間）」）のときは、
週1回・月1回の薬とみなさず、毎日の薬として数える。週1回などとみなすのは
「週1回」「週に」「毎週」「隔週」「4週ごと」「週毎」「週一回」「週おき」、「月1回」「月に」「毎月」「か月ごと」などの書き方だけ
（これまで「最初の4週」が週1回の薬として「28回分（28週）」と印刷されていた）。
用法を読み直した値は補助列 EE に置き、1日の回数の計算（DZ）で使う。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if ws["EE24"].value is not None:
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    a = f'AL{r}&""'
    t = f'ASC({a})'
    wk = "OR(" + ",".join([f'ISNUMBER(SEARCH("{w}",{t}))' for w in ["週に", "毎週", "隔週", "週ごと", "週毎", "週一", "週二", "週三", "週おき"]]
                          + [f'IFERROR(ISNUMBER(-MID({t},FIND("週",{t})+1,1)),FALSE)']) + ")"
    dur = "OR(" + ",".join([f'ISNUMBER(SEARCH("{w}",{a}))' for w in ["か月", "ヶ月", "カ月", "ケ月", "ヵ月", "箇月"]]) + ")"
    mo = "OR(" + ",".join([f'ISNUMBER(SEARCH("{w}",{t}))' for w in ["月に", "毎月", "月ごと", "月毎"]]
                          + [f'IFERROR(ISNUMBER(-MID({t},FIND("月",{t})+1,1)),FALSE)']) + ")"
    x = f'IF({wk},{a},SUBSTITUTE({a},"週","ｗ"))'
    ws[f"EE{r}"] = f'=IF(AND({dur},NOT({mo})),SUBSTITUTE({x},"月","ｍ"),{x})'
    dz = ws[f"DZ{r}"].value
    old = f',{a}),"1日おき","隔日")'
    assert dz.count(old) == 1, r
    ws[f"DZ{r}"] = dz.replace(old, f',EE{r}),"1日おき","隔日")')

ws.column_dimensions["EE"].hidden = True
wb.save(DST)
print("直しました：", DST)
