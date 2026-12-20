"""印刷される診断書・指示書の薬の表を、どの欄も2行までに収める（利用者 2026-12-18
「印刷される書類は、最高でも２行までにしたい。用法が三行になってしまう。」）。何度かけても同じになる。
1. 用法の欄を広げ、そのぶん薬品名の欄を狭く（合計の幅は同じ）。
   診断書 B 46.5→41・D 36→41.5、指示書 B 39.5→35.5・D 34→38。
2. ④の用法の長さの知らせを「全角36字くらいまで」→「全角26字くらいまで」（2行に収まる長さ）に。
3. ④に薬品名の長さの知らせを足す（全角25字くらいまで。変更不可の行は【後発品変更不可】で1行使うので12字くらいまで）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
done = []
for sn, w in (("診断書", {"B": 41, "D": 41.5}), ("指示書", {"B": 35.5, "D": 38})):
    s = wb[sn]
    for col, v in w.items():
        if s.column_dimensions[col].width != v:
            s.column_dimensions[col].width = v
            done.append(f"{sn}!{col}列の幅")
ws = wb["入力"]
DIG = '{"0","1","2","3","4","5","6","7","8","9"," ","/",".","-","(",")"}'
def wlen(ref):
    return f'(LEN(ASC({ref}&""))-SUMPRODUCT(LEN(ASC({ref}&""))-LEN(SUBSTITUTE(ASC({ref}&""),{DIG},"")))/2)'
def wlen2(ref):
    return f'(LEN({ref}&"")-SUMPRODUCT(LEN({ref}&"")-LEN(SUBSTITUTE({ref}&"",{DIG},"")))/2)'
for r in range(24, 34):
    c = ws[f"EY{r}"]
    v = c.value
    old = f'{wlen(f"AL{r}")}>36),"用法が長く印刷で欄からはみ出す（全角36字くらいまで。いま"'
    if old in v:
        v = v.replace(old, f'{wlen(f"AL{r}")}>26),"用法が長く、印刷で3行になる（2行までに。全角26字くらいまで。いま"')
        done.append(f"EY{r}（用法26字）")
    if "薬品名が長く、印刷で3行になる" not in v:
        add = (f'IF(AND(AE{r}="",入力値!B{r}&""<>"",{wlen(f"EL{r}")}>IF(AJ{r}=1,12,25)),'
               f'"薬品名が長く、印刷で3行になる（2行までに。全角"&IF(AJ{r}=1,"12字くらいまで（変更不可の行は【後発品変更不可】で1行使う）","25字くらいまで")'
               f'&"。いま"&ROUND({wlen(f"EL{r}")},0)&"字ぶん。規格は含有量の欄へ、名前は一般名か商品名のどちらかに）・","")&')
        head = f'=IF(入力値!B{r}="","",'
        assert v.startswith(head)
        v = head + add + v[len(head):]
        done.append(f"EY{r}（薬品名）")
    # 長さは ASC をかけずに数える（ASC はカタカナを半角にし、濁音を2字に数えてしまう）
    for ref in (f"AL{r}", f"EL{r}"):
        if wlen(ref) in v:
            v = v.replace(wlen(ref), wlen2(ref))
            done.append(f"EY{r}（{ref}の数え方）")
    assert len(v) <= 8192
    c.value = v
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
