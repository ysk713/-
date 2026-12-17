"""2026-12-12 毎晩の試用 第4回で見つかったものを直す。

1. 「レボノルゲストレル錠1.5mg」（緊急避妊薬）が、薬品名のあいまい一致で
   「レボノルゲストレル・エチニルエストラジオール錠（ジェミーナ配合錠）」と取り違えられ、
   指示書の含有量に「配合」と印刷されていた → あいまい一致（塩の名前などを間に挟む一致）で
   見つけた候補の名前に「・」（配合剤）があり、入れた名前に「・」が無ければ一致としない。
2. 自由通信欄に病名（「高血圧症のため継続処方」）を書いても知らせがなく、病名が指示書に
   印刷されていた → ③で「自由通信欄に病名「…」（指示書にも印刷される）」と知らせる。
3. 用法に「2週ごとに1錠ずつ減量」と書くと、第3回の知らせに加えて「期間が約1260日分」と
   見当違いの知らせも出ていた → 用法に減量・増量・漸減・漸増があるときは期間の知らせを出さない。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if "自由通信欄に病名" in str(ws["E38"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

A = "頻用薬!$A$2:$A$2500"
for r in range(24, 34):
    ca = ws[f"CA{r}"].value
    head = f'=IF(DK{r}="",0,IFERROR(MATCH(DK{r},{A},0),IFERROR(MATCH(DK{r}&"（*",{A},0),'
    assert ca.startswith(head) and ca.endswith(")))"), r
    fz = ca[len(head):-3]
    cand = f"INDEX({A},{fz})"
    new_fz = (f'IF({fz}=0,0,IF(AND(NOT(ISNUMBER(FIND("・",DK{r}))),'
              f'ISNUMBER(FIND("・",LEFT({cand},IFERROR(FIND("（",{cand}),999))))),0,{fz}))')
    ws[f"CA{r}"] = head + new_fz + ")))"

    ac = ws[f"AC{r}"].value
    old = f'IF(AND(ISNUMBER(DW{r}),N(DW{r})>100),"期間が約"'
    assert ac.count(old) == 1, r
    al = f'ASC(AL{r}&"")'
    taper = "OR(" + ",".join(f'ISNUMBER(SEARCH("{k}",{al}))' for k in ("減量", "増量", "漸減", "漸増")) + ")"
    ws[f"AC{r}"] = ac.replace(old, f'IF(AND(ISNUMBER(DW{r}),N(DW{r})>100,NOT({taper})),"期間が約"')

cells = [f"{c}{r}" for r in (18, 19) for c in "DFHKO"]
free = 'TRIM(CLEAN(入力!D34&""))'
hit = lambda c: f'AND(LEN(TRIM({c}&""))>=2,LEFT({c}&"",2)<>"例：",ISNUMBER(FIND(TRIM({c}&""),{free})))'
expr = '"OK"'
for c in reversed(cells):
    expr = f'IF({hit("入力!" + c)},"自由通信欄に病名「"&TRIM(入力!{c}&"")&"」（指示書にも印刷されます。病名は書かない）",{expr})'
e38 = ws["E38"].value
assert e38.endswith(',"OK"))'), e38[-30:]
ws["E38"] = e38[:-len('"OK"))')] + expr + "))"

wb.save(DST)
print("直しました：", DST)
