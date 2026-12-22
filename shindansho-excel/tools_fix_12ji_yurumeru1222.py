"""④「薬品名が長く、印刷で3行になる」の境目を、変更不可の行だけ 12字 → 14字 にゆるめる（提案32。利用者 2026-12-22「ゆるめる」）。
ブロチゾラムOD錠「サワイ」（14字ぶん）＋【会社変更不可】は、利用者の Excel の印刷で2行に収まった。
試し刷りでは、幅の狭い指示書で14字までが2行、15字は3行になるため、14字にした。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
n = 0
for r in range(24, 34):
    c = ws[f"EY{r}"]
    v = c.value.replace(f">IF(AJ{r}=1,12,25)", f">IF(AJ{r}=1,14,25)").replace('"12字くらいまで（変更不可', '"14字くらいまで（変更不可')
    if f">IF(AJ{r}=1,14,25)" not in v or '"14字くらいまで（変更不可' not in v:
        raise SystemExit(f"EY{r} の式が想定と違います")
    if v != c.value:
        c.value = v
        n += 1
if n:
    wb.save(SRC)
print(f"{n}か所を直しました" if n else "すでに直してあります")
