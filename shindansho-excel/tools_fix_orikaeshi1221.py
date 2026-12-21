"""入力シートの入力欄（ロックしていない欄）をすべて「折り返して全体を表示」にする。
Mac 版 Excel では、折り返しのない欄に入力している間、入力枠が右どなりの欄の上まで広がる
（利用者 2026-12-18・12-21 の画面写真：広がったのは用量 E・変更不可 I・含有量 C で、どれも折り返しなし。
折り返しのある用法 D は広がらなかった）。縮小表示を外す・左揃えにする、では直らなかったための3つ目の直し。
何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
done = []
for row in ws.iter_rows():
    for c in row:
        if type(c).__name__ != "MergedCell" and not c.protection.locked and not c.alignment.wrap_text:
            al = copy(c.alignment); al.wrap_text = True
            c.alignment = al
            done.append(c.coordinate)
# 折り返しにすると、灰色の例（「例：3回4時間」）が2行になって空の行まで高くなるので、頓服の上限の列だけ広げる（日数 H は氏名の欄と幅をそろえてあるので変えない）
for col, w in (("J", 12),):
    if (ws.column_dimensions[col].width or 0) < w:
        ws.column_dimensions[col].width = w
        done.append(col + "列の幅")
wb.save(SRC)
print(f"{len(done)}か所を折り返しにしました" if done else "すでに直してあります")
