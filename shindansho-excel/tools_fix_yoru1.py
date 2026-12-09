"""夜通しの試用 第1回（2026-12-09 夜）で見つかった問題を直す。
  1. 「朝夕食後（2週投与1週休薬）」のように周期を週で書くと、用法の「週」で週1回の薬あつかいになり、
     1日の回数・総量・期間を誤っていた → 休薬のある用法は、1日の回数を数えるとき「週」「月」を見ない（入力!DZ）。
     周期の服用・休薬は「日服用／日投与／週服用／週投与」「日休薬／週休薬」を読む（週は×7）。
  2. 「4週ごと」「2週毎」「2ヶ月ごと」の期間を正しく数える（これまで「4週ごと」4回分を4週と表示）。
  3. 薬品名の字数の知らせ（12字・22字）が、12/09 に薬品名の欄を3行まで入るようにした後も古いままだった
     → 変更不可の行は30字、ほかは45字まで（指示書の幅で決まる）。
  4. 薬品名にすでに「」で会社名があるのに会社名の欄にも入れると「トーワ」「サワイ」と二重に印刷される
     → ④で知らせる。会社名を付けるとき薬品名の後ろの空白は詰める。
  5. 28錠のシート（偽薬入り）の薬に「21日服用・7日休薬」の用法を選ぶと、休薬が二重になる → ④で知らせる。
本体に直接かける（すでにあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru1.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws, iv = wb["入力"], wb["入力値"]
if ws["DZ24"].value:
    raise SystemExit("すでに直してあります（何もしませんでした）")


def num_before(s, key):
    left = f'LEFT({s},FIND("{key}",{s})-1)'
    return (f'IF(ISERROR(FIND("{key}",{s})),0,IFERROR(VALUE(RIGHT({left},3)),IFERROR(VALUE(RIGHT({left},2)),'
            f'IFERROR(VALUE(RIGHT({left},1)),0))))')


for r in range(24, 34):
    s = f"DY{r}"
    # 1. 1日の回数を数えるための用法（休薬があれば「週」「月」を見ない）
    ws[f"DZ{r}"] = f'=IF(ISNUMBER(FIND("休薬",AL{r}&"")),SUBSTITUTE(SUBSTITUTE(AL{r}&"","週","ｗ"),"月","ｍ"),AL{r})'
    w = ws[f"W{r}"].value
    assert w.count(f"AL{r}") > 10 and f"DZ{r}" not in w
    ws[f"W{r}"] = w.replace(f"AL{r}", f"DZ{r}")
    ws[f"DU{r}"] = (f'=MAX({num_before(s, "日服用")},{num_before(s, "日投与")},7*{num_before(s, "週服用")},'
                    f'7*{num_before(s, "週投与")})')
    ws[f"DV{r}"] = f'=MAX({num_before(s, "日休薬")},7*{num_before(s, "週休薬")})'
    # 2. 「N週ごと」「N週毎」「Nヶ月ごと」
    dw = ws[f"DW{r}"].value
    old_w = f'MAX({num_before(s, "週に")},{num_before(s, "週間に")})'
    new_w = f'MAX({num_before(s, "週に")},{num_before(s, "週間に")},{num_before(s, "週ごと")},{num_before(s, "週毎")})'
    assert dw.count(old_w) == 2, r
    dw = dw.replace(old_w, new_w)
    old_m = num_before(s, "箇月に")
    new_m = f'MAX({num_before(s, "箇月に")},{num_before(s, "箇月ごと")},{num_before(s, "箇月毎")})'
    assert dw.count(old_m) == 2, r
    dw = dw.replace(old_m, new_m)
    ws[f"DW{r}"] = dw
    ac = ws[f"AC{r}"].value
    # 3. 薬品名の字数
    old = (f'IF(OR(LEN(入力値!B{r})>22,AND(AJ{r}=1,LEN(入力値!B{r})>12)),"診断書の薬品名の欄に入りきらない（"&IF(AJ{r}=1,"変更不可の行は12字まで","22字まで")'
           f'&"。薬品名を短く、商品名で）・","")')
    new = (f'IF(OR(LEN(入力値!B{r})>45,AND(AJ{r}=1,LEN(入力値!B{r})>30)),"薬品名が長く診断書・指示書の欄に入りきらない（"&IF(AJ{r}=1,"変更不可の行は30字まで","45字まで")'
           f'&"。いま"&LEN(入力値!B{r})&"字。薬品名を短く、商品名で）・","")')
    assert old in ac, r
    ac = ac.replace(old, new)
    # 4・5
    assert ac.endswith(")")
    ac = ac[:-1] + (
        f'&IF(AND(TRIM(入力値!DG{r}&"")<>"",ISNUMBER(FIND("「",入力値!DH{r}&""))),"薬品名にすでに「」で会社名があり、会社名の欄にも入っている（どちらか一方に）・","")'
        f'&IF(AND(DX{r}="周期",N(AV{r})=28),"28錠のシート（偽薬入り）は休薬せず毎日飲むので、用法は「1日1回」に（3シートなら日数84）・","")'
        + ")")
    ws[f"AC{r}"] = ac
    b = iv[f"B{r}"].value
    assert b.count(f'DH{r}&"「"') == 1
    iv[f"B{r}"] = b.replace(f'DH{r}&"「"', f'TRIM(DH{r})&"「"')
ws.column_dimensions["DZ"].hidden = True
wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
