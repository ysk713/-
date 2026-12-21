"""日数・回数の列（H21・H24:H33）は数字だけ入るようにする（入力規則：0より大きい数）。
Excel のオートコンプリートで、上の病名（例：2型糖尿病）が「2」と打ったときに候補に出て、そのまま Enter で入ってしまうのを止める
（利用者 2026-12-18「上の病名に反応して、下でも病名候補がでる。日数回数の列は数字だけしか入らないようにする。」）。
吹き出し・日本語入力オフ（半角英数）はそのまま。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
n = 0
for d in ws.data_validations.dataValidation:
    if str(d.sqref) in ("H21", "H24:H33"):
        d.type, d.operator, d.formula1, d.formula2 = "decimal", "greaterThan", "0", None
        d.allow_blank = True
        d.showErrorMessage, d.errorStyle = True, "stop"
        d.errorTitle = "日数・回数は数字だけ"
        d.error = "数字だけを入れてください（例：90）。病名などの候補が出たときは Esc を押して、数字を入れ直してください。"
        n += 1
assert n == 2, n
wb.save(SRC)
print("日数・回数の列を数字だけにしました")
