"""会社名の列の薄い記入例に「例：日医工」を足す（「例：サワイ」の下の欄。利用者 2026-12-18「日医工を例示にいれて、サワイの下に」）。
吹き出しの例にも日医工を足す。何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
assert ws["DG24"].value == "例：サワイ"
if ws["DG25"].value in (None, ""):
    ws["DG25"] = "例：日医工"
for d in ws.data_validations.dataValidation:
    if "DG24" in str(d.sqref) and d.prompt == "製薬会社を指定する場合だけ記入（例：サワイ）":
        d.prompt = "製薬会社の指定時だけ記入（例：サワイ、日医工）"
wb.save(SRC)
print("会社名の記入例に日医工を足しました")
