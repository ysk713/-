"""入力シートのチェック1（36行）の高さを広げる（利用者 2026-12-19 の画面写真）。何度かけても同じ結果になる。

未入力の項目が多いときや「病名に略語…」の知らせが重なると、チェック1の文が2〜3行になり、
高さ22ポイントでは上下が切れていた（Excel は式の結果に合わせて行の高さを自動では変えない。Mac でも Windows でも同じ）。
→ 3行が入る 40 ポイントにする。
"""
import openpyxl

SRC = "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
h = ws.row_dimensions[36].height
if h != 40:
    assert h == 22, h
    ws.row_dimensions[36].height = 40
    wb.save(SRC)
    print("チェック1の行の高さを 22 → 40 にしました")
else:
    print("チェック1の行の高さはもう 40 です")
