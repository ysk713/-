"""2026-12-13 毎晩の試用 第6回で見つかったものを直す。

1. 発行日を空にすると、①が「#VALUE!」になった（第3回で足した「120歳を超えています」の判定で、
   空の発行日から生年月日を引いていた。Excel の AND は全部の条件を計算するため）
   → 発行日・生年月日が日付のときだけ引き算する（N() で空を0にし、どちらかが空なら判定しない）。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
done = 0
v = ws["AK5"].value
o = 'IF(AND(AK8<>"",AK8-AK7>43830),'
n = 'IF(AND(N(AK8)>0,N(AK7)>0,N(AK8)-N(AK7)>43830),'
if n not in v:
    assert v.count(o) == 1
    ws["AK5"] = v.replace(o, n); done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
