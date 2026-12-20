"""週末の厳しいチェック 第4回（2026-12-20）で見つかったものを直す。何度かけても同じ結果になる。

1. アシテアダニ舌下錠の含有量を規格どおり「300単位（IR）」と入れても、④で「頻用薬の規格にない」と出る。
   （入力を半角にそろえてから比べるので、全角のかっこがある規格と合わなかった。）
   → かっこを全角にした形でも比べる。「300単位」とかっこの前までを書いた場合も合っているとみなす。
2. 診断書の通信欄が2行になると、下の結びの文とのあいだがほとんどなくなる（提案31は1行のときしか効いていなかった）。
   → 通信欄の行の高さを 40.6 → 46 にする（指示書のほうが縦に長いので、印刷用の縮小率は変わらない）。
"""
import openpyxl

SRC = "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
n = 0
for r in range(24, 34):
    rng = f"OFFSET(頻用薬!$C$1,CA{r},0,1,5)"
    a = f'SUBSTITUTE(ASC(TRIM(入力値!C{r}))," ","")'
    z = f'SUBSTITUTE(SUBSTITUTE({a},"(","（"),")","）")'
    old = f"COUNTIF({rng},{a})>0"
    new = f'COUNTIF({rng},{a})+COUNTIF({rng},{z})+COUNTIF({rng},{z}&"（*")>0'
    v = ws[f"CD{r}"].value
    if new in v or (new[:-2] in v and "JAU" in v):  # 第6回（12/20）で JAU の確かめを足した形もそのまま
        continue
    assert v.count(old) == 1, (r, v)
    ws[f"CD{r}"] = v.replace(old, new)
    n += 1
sd = wb["診断書"]
if sd.row_dimensions[25].height != 46:
    assert sd.row_dimensions[25].height == 40.6, sd.row_dimensions[25].height
    sd.row_dimensions[25].height = 46
    n += 1
if n:
    wb.save(SRC)
print(f"第4回の直し：{n}か所")
