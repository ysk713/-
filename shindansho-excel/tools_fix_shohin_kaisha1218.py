"""商品名（先発品の名前）で書いた薬には、会社名の欄に書いてあっても会社名を印刷しない
（利用者 2026-12-18「商品名で記載しているのに、会社名が印刷で出てきてしまう」）。
  入力!FA = 商品名かどうか（頻用薬の一覧で当てはまる名前の「一般名」（K列）に○が付いていない）
  入力値!B = 印刷する薬品名。商品名のときは会社名を付けない
一般名（○が付いている名前）や、一覧にない名前は、これまでどおり会社名を付ける。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws, iv = wb["入力"], wb["入力値"]
n = 0
for r in range(24, 34):
    ws[f"FA{r}"] = (f'=AND(TRIM(入力値!DH{r}&"")<>"",OR(AND(CA{r}>0,INDEX(頻用薬!$K$2:$K$2500,MAX(CA{r},1))&""<>"○"),'
                    f'AND(CA{r}=0,LEN(DK{r})>=3,COUNTIF(頻用薬!$A$2:$A$2500,DK{r}&"*")>0,COUNTIFS(頻用薬!$A$2:$A$2500,DK{r}&"*",頻用薬!$K$2:$K$2500,"○")=0)))')
    b = iv[f"B{r}"].value
    head = "=IF(OR("
    assert b.startswith(head), r
    if f"入力!FA{r}" not in b:
        iv[f"B{r}"] = f"{head}入力!FA{r},{b[len(head):]}"
        n += 1
ws.column_dimensions["FA"].hidden = True
wb.save(SRC)
print(f"{n}行を直しました" if n else "すでに直してあります")
