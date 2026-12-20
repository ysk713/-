"""週末の厳しいチェック 第3回（2026-12-19）で見つかったものを直す。何度かけても同じ結果になる。

1. 薬品名の途中に空白があると（「ビラノア OD錠」「アムロジピン　錠」）、頻用薬が見つからず、
   単位・剤形が入らない。候補も出ない。→ 空白のままでは頻用薬に見つからず、空白を消すと見つかるときだけ、空白を消して探し、印刷でも空白を消す
   （「テノホビル アラフェナミド…」のように、正式な名前に空白がある薬はそのまま）。
2. 病名の「2型DM」「1型DM」も略語として知らせる（提案30の続き）。
3. 含有量「10,000JAU」（ミティキュア）が印刷で「10,000JA／U」と単位の途中で折り返される。
   → JAU で終わるときは「10,000 JAU」「5,000 JAU」と空白を入れ、数字と JAU のあいだで折り返すようにする（指示書・診断書・印刷用）。
"""
import openpyxl

SRC = "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]

n = 0
for r in range(24, 34):
    t = f'TRIM(SUBSTITUTE(CLEAN(入力値!DH{r}&""),"　"," "))'
    ns = f'SUBSTITUTE({t}," ","")'
    orig = "=" + t
    v1 = (f'=IF(OR(ISERROR(FIND(" ",{t})),COUNTIF(頻用薬!$A$2:$A$2500,{t}&"*")>0,'
          f'COUNTIF(頻用薬!$A$2:$A$2500,"?*"&{t}&"*")>0),{t},{ns})')
    new = (f'=IF(OR(ISERROR(FIND(" ",{t})),COUNTIF(頻用薬!$A$2:$A$2500,{t}&"*")>0,'
           f'COUNTIF(頻用薬!$A$2:$A$2500,"?*"&{t}&"*")>0,'
           f'COUNTIF(頻用薬!$A$2:$A$2500,{ns}&"*")+COUNTIF(頻用薬!$A$2:$A$2500,"?*"&{ns}&"*")=0),{t},{ns})')
    v = ws[f"AY{r}"].value
    if '"Na","ナトリウム"' in v:  # 第6回（12/20）でさらに直した形。そのままにする
        pass
    elif v in (orig, v1):
        ws[f"AY{r}"] = new
        n += 1
    else:
        assert v == new, (r, v)
    # 印刷する名前（EL）：空白を消して頻用薬に見つかったときは、印刷でも空白を消す
    el = ws[f"EL{r}"].value
    mark = f'IF(AND(ISNUMBER(FIND(" ",{t})),ISERROR(FIND(" ",AY{r})),AY{r}<>""),SUBSTITUTE('
    if mark not in el:
        body = el[1:]
        ws[f"EL{r}"] = "=" + mark + body + '," ",""),' + body + ")"
        n += 1

sj = wb["指示書"]
for r in range(13, 21):
    x = f'TRIM(CLEAN(INDEX(入力値!$C$24:$C$33,入力!$DB${r + 11})))'
    v = sj[f"C{r}"].value
    old9 = f'IF(AND(LEN({x})>=9,RIGHT({x},3)="JAU",ISERROR(FIND(" ",{x}))),SUBSTITUTE({x},"JAU"," JAU"),{x})'
    new = f'IF(AND(RIGHT({x},3)="JAU",ISERROR(FIND(" ",{x}))),SUBSTITUTE({x},"JAU"," JAU"),{x})'
    if new in v or "TEXT(--" in v:  # 第6回（12/20）で数字の形にそろえる式に直した
        continue
    if old9 in v:
        v = v.replace(old9, x)
    assert v.count("<>\"\","+x+",") == 1, (r, v[:200])
    sj[f"C{r}"] = v.replace("<>\"\","+x+",", "<>\"\","+new+",", 1)
    n += 1
    assert len(sj[f"C{r}"].value) < 8000

s = ws["AK5"].value
if '"2型DM"' not in s:
    assert s.count('{"HT","HTN","DM",') == 1
    s = s.replace('{"HT","HTN","DM",', '{"HT","HTN","DM","2型DM","1型DM",')
    ws["AK5"] = s
    n += 1
assert len(ws["AK5"].value) < 8000

wb.save(SRC)
print(f"第3回の直し：{n}か所")
