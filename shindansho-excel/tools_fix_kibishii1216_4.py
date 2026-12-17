"""12/16 厳しい試用 第4回で見つかったものを直す（何度かけても同じになる）。
1. 電子カルテから貼った薬品名の頭の「Rp1)」「Rp2.」などを外す（診断書・指示書に「Rp1) アムロジピン錠5mg」と印刷され、含有量の欄も空になっていた）
2. 用量「半分」を0.5として読む（「半錠」は読めていたが「半分」は「数字として読めない」になっていた）
3. 名前に「インスリン」がある薬は⑤（購送できない、注射薬）に入れる（「インスリン グラルギン」のように商品名でも「注」でもない書き方だと漏れていた）
4. 「ドライシロップ」「DS」の付いた名前も医薬品マスターで探せるようにする（「プロカテロール塩酸塩ドライシロップ0.01%」が「見つからない」と出ていた）
    python3 shindansho-excel/tools_fix_kibishii1216_4.py && python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
wv = wb["入力値"]
done = []


def rep(sheet, cell, old, new, tag, count=1):
    v = sheet[cell].value
    if new in v:
        return
    assert v.count(old) == count, (cell, old, v.count(old))
    sheet[cell] = v.replace(old, new)
    assert len(sheet[cell].value) < 8000, (cell, len(sheet[cell].value))
    done.append(f"{tag} {cell}")


SEP = '{")","）",".",":"," "}'
for r in range(24, 34):
    # 1 入力値!AJ：全角を半角にしたあとの名前（V列）から、頭の「Rp1)」などを外す
    x = f"V{r}"
    p = f'MIN(FIND({SEP},{x}&")）.: "))'
    strip = f'IF(AND(UPPER(LEFT({x},2))="RP",ISNUMBER(-MID({x},3,{p}-3))),TRIM(MID({x},{p}+1,999)),{x})'
    rep(wv, f"AJ{r}", f'(V{r},"ａ","a")', f'({strip},"ａ","a")', "1")
    # 2 入力!U：用量の「半分」を「半」に
    v = ws[f"U{r}"].value
    if '"半分","半"' not in v:
        n = v.count(f"ASC(入力値!E{r})")
        assert n >= 1
        rep(ws, f"U{r}", f"ASC(入力値!E{r})", f'SUBSTITUTE(ASC(入力値!E{r}),"半分","半")', "2", count=n)
    # 3 入力!AE：名前に「インスリン」
    rep(ws, f"AE{r}", f'ISNUMBER(SEARCH("ランタス",入力値!B{r})),',
        f'ISNUMBER(SEARCH("ランタス",入力値!B{r})),ISNUMBER(SEARCH("インスリン",入力値!B{r})),', "3")
    # 4 入力!CK：名前の頭（剤形の前まで）で探すときの区切りに「ドライシロップ」「DS」を足す
    rep(ws, f"CK{r}", '"シロップ","（"}', '"シロップ","ドライシロップ","DS","（"}', "4", count=2)
    rep(ws, f"CK{r}", 'シロップ（"))', 'シロップドライシロップDS（"))', "4", count=2)

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
