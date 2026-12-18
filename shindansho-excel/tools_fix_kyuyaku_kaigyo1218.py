"""診断書・指示書の用法の欄で、休薬のある用法（例：1日1回（21日服用・7日休薬））に
わざと入れていた改行（「（」の前・「・」のところ）をやめ、ほかの用法と同じく欄の幅で折り返す
（利用者 2026-12-18「入力のような折り返しはいらないのでは」）。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
done = []
PRE = '=IF(ISNUMBER(FIND("休薬",'
for sn in ("診断書", "指示書"):
    ws = wb[sn]
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if not (isinstance(v, str) and v.startswith(PRE)):
                continue
            const = len(PRE) + len(')),SUBSTITUTE(SUBSTITUTE(') + len(',"（",CHAR(10)&"（"),"・",CHAR(10)),') + len(')')
            n = (len(v) - const) // 3
            x = v[len(PRE):len(PRE) + n]
            assert v == f'{PRE}{x})),SUBSTITUTE(SUBSTITUTE({x},"（",CHAR(10)&"（"),"・",CHAR(10)),{x})', c.coordinate
            c.value = "=" + x
            done.append(f"{sn}!{c.coordinate}")
wb.save(SRC)
print(f"{len(done)}か所を直しました：" + "、".join(done) if done else "すでに直してあります")
