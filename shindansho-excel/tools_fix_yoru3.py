"""夜通しの試用 第3回（2026-12-10 夜）で見つかった問題を直す。
  1. 一般名＋会社名の欄（例：アピキサバン錠5mg ＋ サワイ）で変更不可に✓を付けても【会社変更不可】が印刷されず、
     「一般名には✓を付けません」と出ていた（12/09 に候補さがしを会社名なしの名前で行うようにした影響）
     → 会社名の欄に入っていれば「一般名」とみなさない（入力!CM）。
  （「モンテ」のような途中までの名前を④で知らせる案は、「ソリフェナシン」「アムロジピン」のような剤形を書かない
    一般名と見分けられないため入れなかった。提案として記録。）
  2. 単位に「T」「Tab」「C」「Cap」と書くと「1T」のまま印刷された → 錠・カプセルにそろえる（入力値!F。もとの値は入力値!DN）。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru3.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws, iv = wb["入力"], wb["入力値"]
if iv["DN24"].value:
    raise SystemExit("すでに直してあります（何もしませんでした）")
for r in range(24, 34):
    cm = ws[f"CM{r}"].value
    assert cm.startswith("=OR(") and "DG" not in cm
    ws[f"CM{r}"] = f'=AND(TRIM(入力値!DG{r}&"")="",{cm[1:]})'
    f = iv[f"F{r}"].value
    assert f.startswith("=")
    iv[f"DN{r}"] = f
    u = f'UPPER(TRIM(DN{r}&""))'
    iv[f"F{r}"] = (f'=IF(OR({u}="T",{u}="TAB",{u}="TAB.",{u}="TABLET"),"錠",'
                   f'IF(OR({u}="C",{u}="CAP",{u}="CAPS",{u}="CAPSULE"),"カプセル",DN{r}))')
iv.column_dimensions["DN"].hidden = True
wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
