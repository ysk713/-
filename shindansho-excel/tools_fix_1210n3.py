"""2026-12-10 毎晩の試用 第3回で見つかったものを直す。
（発行日の先の日付・3か月の知らせは、利用者の判断（2026-11-16）でやめているので入れない。）

1. 湿布の包装単位の倍数の知らせは63枚（保険の上限）以内の倍数をすすめる
   （90枚で「91にするなら日数91」と、上限を超える数をすすめていた）。湿布かどうかは補助列 ED に。
"""
import sys
from pathlib import Path
import openpyxl
from openpyxl.utils import column_index_from_string

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if ws["ED24"].value is not None:
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    i = ac.find("湿布は1回の処方で63枚まで")
    j = ac.rfind(f'IF(AND(AT{r}="貼付",', 0, i)
    k = ac.find(f",ISNUMBER(AW{r}),AW{r}>63)", j)
    assert i > 0 and j > 0 and 0 < k < i, r
    ws[f"ED{r}"] = "=AND(" + ac[j + len("IF(AND("):k] + ")"
    up = f"ROUNDUP(AW{r}/AV{r},0)"
    day = f"IF(Y{r}>0,Y{r},W{r}*U{r})"
    old = (f"IFERROR(IF(AND(T{r}=1,DX{r}=\"\",AV{r}*{up}/{day}>100,INT(100*{day}/AV{r})>=1),"
           f"INT(100*{day}/AV{r}),{up}),{up})")
    assert ac.count(old) == 3, r
    ws[f"AC{r}"] = ac.replace(old, f"IF(AND(ED{r},AV{r}*{up}>63,INT(63/AV{r})>=1),INT(63/AV{r}),{old})")

# 補助列は隠す（DZ と同じ）
ws.column_dimensions["ED"].hidden = True
wb.save(DST)
print("直しました：", DST)
