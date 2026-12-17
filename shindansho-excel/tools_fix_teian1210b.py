"""提案12/10の5の手直し：「（日数の欄に回数を）」は期間が1年（366日）を超えるときだけ出す。

100日では「4週ごと 4回（16週）」「2ヶ月ごと 2回（4か月）」のような正しい入力まで止めてしまったため。
「週1回 91」（91回＝91週）のように日数を回数の欄に入れた誤りは1年を超えるので引き続き知らせる。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "N(DW24)>366" in str(ws["S24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    s = ws[f"S{r}"].value
    old = f"N(DW{r})>100),\"（日数の欄に回数を）\""
    assert old in s, r
    ws[f"S{r}"] = s.replace(old, f"N(DW{r})>366),\"（日数の欄に回数を）\"")

wb.save(DST)
print("直しました：", DST)
