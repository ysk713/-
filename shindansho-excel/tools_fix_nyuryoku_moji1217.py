"""入力シートの文字を少し大きく見せる（利用者 2026-12-17「入力の文字も少し大きく」）。
入力シートの表示倍率を 85% から 100% にする（字の大きさや列幅は変えないので、欄の並びや印刷は変わらない）。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
sv = wb["入力"].sheet_view
if sv.zoomScale != 100:
    sv.zoomScale = 100
    sv.zoomScaleNormal = 100
    wb.save(SRC)
    print("入力シートの表示倍率を100%にしました")
else:
    print("すでに直してあります")
