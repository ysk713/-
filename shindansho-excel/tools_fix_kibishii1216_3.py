"""12/16 厳しい試用 第3回で見つかったものを直す（何度かけても同じになる）。
1. 21行目「全部の薬に同じ」を使っているのに、行の欄（用法・用量・単位・日数）を Delete で消したため一括の値が入らない行は、④で戻し方を出す
2. 名前に「うがい」「トローチ」「ガーグル」「含嗽」がある薬は⑤（購送できない、口の中に使う薬）に入れる（規格を付けた名前だとマスターで見つからず漏れていた）
3. 用法の「分3」「QD」を印刷では「1日3回」「1日1回」に
4. 用法の「QD」を1日1回と読む
    python3 shindansho-excel/tools_fix_kibishii1216_3.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []
HINT = "空欄。21行目の値は、この欄を消すと入らない→ほかの行の同じ欄をコピーして貼ると戻る"


def rep(cell, old, new, tag):
    v = ws[cell].value
    if new in v:
        return
    assert v.count(old) == 1, (cell, old, v.count(old))
    ws[cell] = v.replace(old, new)
    done.append(f"{tag} {cell}")


for r in range(24, 34):
    n = r - 23
    # 1
    rep(f"EW{r}", f'IF(AL{r}="","用法（空欄）・","")',
        f'IF(AL{r}="",IF(入力値!$D$21<>"","用法（{HINT}）・","用法（空欄）・"),"")', "1")
    rep(f"EW{r}", f'"用量（空欄）・",""',
        f'IF(入力値!$E$21<>"","用量（{HINT}）・","用量（空欄）・"),""', "1")
    rep(f"EW{r}", f'IF(入力値!F{r}="","単位（空欄）・","")',
        f'IF(入力値!F{r}="",IF(入力値!$F$21<>"","単位（{HINT}）・","単位（空欄）・"),"")', "1")
    cell = next(c for c in ("EW", "EX", "EY") if '"日数（1以上の数字）・"' in ws[f"{c}{r}"].value or "日数（空欄。21行目" in ws[f"{c}{r}"].value)
    rep(f"{cell}{r}", '"日数（1以上の数字）・"',
        f'IF(AND(入力値!$J$21<>"",入力値!J{r}="",T{r}<>0),"日数（{HINT}）・","日数（1以上の数字）・")', "1")
    # 2
    kuchi = f'"（{n}）名前から口の中に使う薬（うがい薬・トローチ）　"'
    if kuchi not in ws[f"AE{r}"].value:
        old = f'"（{n}）名前からシロップ（液体）　",'
        v = ws[f"AE{r}"].value
        assert v.count(old) == 1
        cond = "OR(" + ",".join(f'ISNUMBER(SEARCH("{w}",入力値!B{r}))' for w in ("うがい", "ウガイ", "ｳｶﾞｲ", "ガーグル", "含嗽", "トローチ")) + ")"
        tail = '・ガスを使う吸入薬など）　","")'
        assert v.count(tail) == 1
        v = v.replace(old, old + f"IF({cond},{kuchi},").replace(tail, tail + ")")
        ws[f"AE{r}"] = v
        done.append(f"2 AE{r}")
    # 3
    eg = ws[f"EG{r}"].value
    head = f'=IF(TRIM(AL{r}&"")="","",'
    U = f'UPPER(ASC(TRIM(AL{r}&"")))'
    if '"分"' not in eg:
        assert eg.startswith(head)
        inner = eg[len(head):-1]
        qd = (f'IF(AND(LEFT({U},2)="QD",OR(LEN({U})=2,MID({U},3,1)=" ")),"1日1回"&IF(TRIM(MID(TRIM(AL{r}&""),3,999))="",""," "&TRIM(MID(TRIM(AL{r}&""),3,999))),'
              f'IF(AND(LEFT(TRIM(AL{r}&""),1)="分",ISNUMBER(-MID({U},2,1)),NOT(ISNUMBER(-MID({U},3,1)))),"1日"&MID({U},2,1)&"回"&IF(TRIM(MID(TRIM(AL{r}&""),3,999))="",""," "&TRIM(MID(TRIM(AL{r}&""),3,999))),')
        ws[f"EG{r}"] = head + qd + inner + "))" + ")"
        done.append(f"3 EG{r}")
    # 4
    w = ws[f"W{r}"].value
    if '"QD"' not in w:
        X = 'SUBSTITUTE(SUBSTITUTE(ASC(DZ%d),"　"," "),"晩","夕")' % r
        old = f'IF(ISNUMBER(SEARCH("BID",{X})),2,NA())'
        assert w.count(old) == 1, w.count(old)
        ws[f"W{r}"] = w.replace(old, f'IF(ISNUMBER(SEARCH("BID",{X})),2,IF(ISNUMBER(SEARCH("QD",{X})),1,NA()))')
        done.append(f"4 W{r}")

if done:
    wb.save(SRC)
    print(f"直しました（{len(done)}か所）")
else:
    print("すでに直してあります")
