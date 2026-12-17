"""周期で飲む薬（低用量ピル・TS-1など）と、週1・月1・隔日の薬の「期間」をわかりやすくし、
購送できる期間（最大100日分）を超えたら④で知らせる（2026-12-09 利用者の希望・決定）。
  A：用法に「（21日服用・7日休薬）」のように書くと、指示書の日数は「3周期（63錠）」と印刷する。
     日数の欄は「飲む日の合計」（例：63）を入れる。期間＝周期数×（服用日＋休薬日）。
  B：週1回・週2回・2週に1回・1ヶ月に1回・隔日などは「13回分（13週）」「3回分（3か月）」
     「45回分（90日）」のように期間を添える（1か月は30日として数える）。
  共通：期間が100日を超えたら④に「期間が約○日分で100日を超える」と出す。
入力シートの作業列（見えない列）：DU＝服用日数、DV＝休薬日数、DW＝期間（日）、DX＝期間の種類、DY＝用法を半角にそろえたもの。
本体に直接かける（すでにあれば何もしない）。
    python3 shindansho-excel/tools_add_kikan.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
if ws["DW24"].value:
    raise SystemExit("すでに期間の計算があります（何もしませんでした）")

# 用法の選択肢に周期の用法を足す（1日4回のあと）。A列だけ下へずらす（D・E列は別の表なので動かさない）
m = wb["用法用量マスタ"]
vals = [m.cell(r, 1).value for r in range(2, 61)]
vals = [v for v in vals if v]
NEW = ["1日1回（21日服用・7日休薬）", "1日2回（28日服用・14日休薬）", "1日2回（14日服用・7日休薬）"]
i = vals.index("1日4回") + 1
vals = vals[:i] + NEW + vals[i:]
assert len(vals) <= 59
for r in range(2, 61):
    m.cell(r, 1).value = vals[r - 2] if r - 2 < len(vals) else None


def num_before(s, key):
    """s の中の key の直前の数字（1〜3けた）。なければ 0"""
    left = f'LEFT({s},FIND("{key}",{s})-1)'
    return (f'IF(ISERROR(FIND("{key}",{s})),0,IFERROR(VALUE(RIGHT({left},3)),IFERROR(VALUE(RIGHT({left},2)),'
            f'IFERROR(VALUE(RIGHT({left},1)),0))))')


for r in range(24, 34):
    # 用法を半角にそろえた文字（「ヶ月」「か月」などは「箇月」に。ASCでカタカナが半角になるのを避ける）
    ws[f"DY{r}"] = (f'=SUBSTITUTE(SUBSTITUTE(ASC(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(AL{r}&"",'
                    f'"ヶ月","箇月"),"か月","箇月"),"カ月","箇月"),"ヵ月","箇月"),"ケ月","箇月")),"　","")," ","")')
    s = f'DY{r}'
    ws[f"DU{r}"] = "=" + num_before(s, "日服用")
    ws[f"DV{r}"] = "=" + num_before(s, "日休薬")
    ok = f'AND(入力値!B{r}<>"",ISNUMBER(V{r}),N(V{r})>0)'
    has = lambda k: f'ISNUMBER(SEARCH("{k}",{s}))'
    # 期間の種類
    ws[f"DX{r}"] = (f'=IF(NOT({ok}),"",IF(AND(T{r}=1,DU{r}>0),"周期",IF(T{r}=1,"",'
                    f'IF({has("週")},"週",IF(OR({has("月")}),"月",'
                    f'IF(OR({has("隔日")},{has("おき")},{has("日に")},{has("日ごと")}),"日",""))))))')
    # 何週（何か月・何日）に1回か、または週（月）に何回か
    wk_per = num_before(s, "週に")            # 2週に1回 → 2
    wk_per2 = num_before(s, "週間に")         # 2週間に1回 → 2
    per_wk = f'IFERROR(VALUE(MID({s},FIND("週",{s})+1,1)),1)'   # 週2回 → 2（毎週・週1 → 1）
    mo_per = num_before(s, "箇月に")
    per_mo = f'IFERROR(VALUE(MID({s},FIND("月",{s})+1,1)),1)'   # 月2回 → 2
    day_per = f'MAX({num_before(s, "日に")},{num_before(s, "日ごと")},{num_before(s, "日おき")}+IF({has("日おき")},1,0))'
    ws[f"DW{r}"] = (f'=IF(DX{r}="",IF(AND({ok},T{r}=1),V{r},""),IF(DX{r}="周期",ROUNDUP(V{r}/DU{r},0)*(DU{r}+DV{r}),'
                    f'IF(DX{r}="週",IF(MAX({wk_per},{wk_per2})>0,V{r}*MAX({wk_per},{wk_per2})*7,ROUNDUP(V{r}/MAX(1,{per_wk}),0)*7),'
                    f'IF(DX{r}="月",IF({mo_per}>0,V{r}*{mo_per}*30,ROUNDUP(V{r}/MAX(1,{per_mo}),0)*30),'
                    f'IF({has("隔日")},V{r}*2,V{r}*MAX(2,{day_per}))))))')
    # 日数の表示（指示書の日数欄・入力シートの日数欄のもと）
    old = ws[f"S{r}"].value
    assert old == f'=IF(OR(入力値!B{r}="",NOT(ISNUMBER(V{r})),IFERROR(V{r}<=0,TRUE)),"",V{r}&IF(T{r}=1,"日分","回分"))', old
    ws[f"S{r}"] = (f'=IF(OR(入力値!B{r}="",NOT(ISNUMBER(V{r})),IFERROR(V{r}<=0,TRUE)),"",'
                   f'IF(AND(DX{r}="周期",IFERROR(MOD(V{r},DU{r})=0,FALSE),ISNUMBER(AW{r})),V{r}/DU{r}&"周期（"&ROUND(AW{r},2)&AA{r}&"）",'
                   f'V{r}&IF(T{r}=1,"日分","回分")&IF(DX{r}="週","（"&DW{r}/7&"週）",IF(DX{r}="月","（"&DW{r}/30&"か月）",IF(DX{r}="日","（"&DW{r}&"日）","")))))')
    # ④：周期の半端・100日超え
    ac = ws[f"AC{r}"].value
    assert ac.endswith(")")
    add = (f'&IF(AND(DX{r}="周期",ISNUMBER(V{r}),IFERROR(MOD(V{r},DU{r})<>0,FALSE)),"日数"&V{r}&"が服用日数"&DU{r}&"の倍数でない（周期で飲む薬は日数の欄に飲む日の合計を。例："&DU{r}*3&"＝3周期）・","")'
           f'&IF(AND(ISNUMBER(DW{r}),N(DW{r})>100),"期間が約"&DW{r}&"日分で100日を超える（購送は最大100日分まで）・","")')
    ws[f"AC{r}"] = ac[:-1] + add + ")"
for col in ("DU", "DV", "DW", "DX", "DY"):
    ws.column_dimensions[col].hidden = True

# 指示書の日数欄：「3周期（63錠）」「13回分（13週）」を2行に折り返して印刷
sj = wb["指示書"]
for r in range(13, 23):
    c = sj[f"G{r}"]
    v = c.value
    assert v.startswith("=") and "CHAR(10)" not in v
    c.value = f'=SUBSTITUTE({v[1:]},"（",CHAR(10)&"（")'
    al = copy(c.alignment); al.wrap_text = True; al.shrink_to_fit = False; al.horizontal = "center"
    c.alignment = al
# 日数の欄（G）は幅8で「（63錠）」が3行に割れるので、含有量・用法・用量・1日分の列（同じ幅）から少しずつ回して11にする（表の幅は同じ）
assert sj.column_dimensions["G"].width == 8
for col, w in (("C", 11.75), ("D", 11.75), ("E", 11.75), ("F", 11.75), ("G", 11)):
    sj.column_dimensions[col].width = w
for r in range(13, 23):
    f = copy(sj[f"G{r}"].font); f.sz = 10; sj[f"G{r}"].font = f
# 用法の欄：「1日1回（21日服用・7日休薬）」が縮小で読めないほど小さくなるので、折り返しにして「（」の前と「・」で改行（3行）
for name, rows in (("指示書", range(13, 23)), ("診断書", range(15, 25))):
    sh = wb[name]
    for r in rows:
        c = sh[f"D{r}"]
        v = c.value
        assert v.startswith("=IF(") and "休薬" not in v
        c.value = f'=IF(ISNUMBER(FIND("休薬",{v[1:]})),SUBSTITUTE(SUBSTITUTE({v[1:]},"（",CHAR(10)&"（"),"・",CHAR(10)),{v[1:]})'
        al = copy(c.alignment); al.wrap_text = True; al.shrink_to_fit = False
        c.alignment = al
# 入力ガイドに書き方を足す
g = wb["入力ガイド"]
GUIDE = ("周期で飲む薬（低用量ピル・TS-1など）は、用法を「1日1回（21日服用・7日休薬）」のように選び（書き）、日数の欄に飲む日の合計"
         "（3周期なら63）を入れると、指示書の日数に「3周期（63錠）」と出ます。週1回・週2回・2週に1回・1ヶ月に1回・隔日1回などは回数を入れると、"
         "「13回分（13週）」「3回分（3か月）」「45回分（90日）」のように期間が添えられます（1か月は30日で数えます）。購送できるのは最大100日分までで、"
         "超えると④で知らせます。")
assert "周期" not in g["B12"].value
g["B12"] = g["B12"].value + GUIDE
g.row_dimensions[12].height = (g.row_dimensions[12].height or 60) + 30
wb.save(DST)
print("期間の計算を入れました。続けて tools_build.py を実行してください")
