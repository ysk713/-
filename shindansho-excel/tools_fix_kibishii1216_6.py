"""12/16 厳しい試用 第6回で見つかったものを直す（何度かけても同じになる）。
1. 薬品名の頭の「Rp.1 」「Ｒｐ２）」「Rp 3)」も外す（第4回の直しでは「Rp1)」「rp3 」だけ外れ、
   「Rp.」や全角の小文字「ｐ」だと診断書・指示書に「Rp.1 」が残り、含有量の欄も空になっていた）
    python3 shindansho-excel/tools_fix_kibishii1216_6.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
wv = wb["入力値"]
SEP = '{")","）",".",":"," "}'
done = []

for r in range(24, 34):
    x = f"V{r}"
    p_old = f'MIN(FIND({SEP},{x}&")）.: "))'
    old = f'IF(AND(UPPER(LEFT({x},2))="RP",ISNUMBER(-MID({x},3,{p_old}-3))),TRIM(MID({x},{p_old}+1,999)),{x})'
    # 「Rp」のあとの「.」や空白を1つ飛ばしてから番号を読む（判定は ASC した文字で。全角でも同じ位置）
    s = f'(3+(MID(ASC({x}),3,1)=".")+(MID(ASC({x}),3,1)=" "))'
    t = f'ASC(MID({x},{s},99))'
    p = f'MIN(FIND({SEP},{t}&")）.: "))'
    new = f'IF(AND(UPPER(ASC(LEFT({x},2)))="RP",ISNUMBER(-LEFT({t},{p}-1))),TRIM(MID({x},{s}+{p},999)),{x})'
    v = wv[f"AJ{r}"].value
    if new in v:
        continue
    assert v.count(old) == 1, (r, v.count(old))
    wv[f"AJ{r}"] = v.replace(old, new)
    assert len(wv[f"AJ{r}"].value) < 8000
    done.append(f"1 入力値!AJ{r}")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
