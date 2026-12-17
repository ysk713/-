"""会社名の列（DG）に書いた会社名が、薬品名の候補さがし（▼の一覧）や麻薬・向精神薬などの照合にまで
付いてしまい、候補が出ず一覧が頭（TS-1…）から全部出る不具合を直す（2026-12-09 利用者の報告
「アムロジピンがでてこない」）。
  入力値!DH = 会社名を付ける前の薬品名（候補さがし・照合用）
  入力値!B  = DH ＋「会社名」（印刷用。これまでどおり）
  入力!AY   = 候補さがし・照合のもと → 入力値!DH から作る（会社名なし）
  入力!DT   = 会社名つきの名前（DP列＝「先発品＋会社名」の判定だけはこちらを使う）
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_kaisha_search.py   → そのあと python3 shindansho-excel/tools_build.py
"""
from pathlib import Path
import openpyxl

DST = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws, iv = wb["入力"], wb["入力値"]
if iv["DH24"].value:
    raise SystemExit("すでに直してあります（何もしませんでした）")
for r in range(24, 34):
    k = f'SUBSTITUTE(SUBSTITUTE(TRIM(SUBSTITUTE(DG{r}&"","　"," ")),"「",""),"」","")'
    b = iv[f"B{r}"].value
    head = f'=IF(OR({k}="",TRIM(('
    tail_mark = ')&"")=""),'
    assert b.startswith(head), r
    old = b[len(head):b.index(tail_mark)]
    assert b == f'{head}{old}{tail_mark}{old},({old})&"「"&{k}&"」")', r
    iv[f"DH{r}"] = "=" + old
    iv[f"B{r}"] = f'=IF(OR({k}="",TRIM(DH{r}&"")=""),DH{r},DH{r}&"「"&{k}&"」")'
    ay = ws[f"AY{r}"].value
    assert ay == f'=TRIM(SUBSTITUTE(CLEAN(入力値!B{r}&""),"　"," "))', ay
    ws[f"DT{r}"] = ay
    ws[f"AY{r}"] = f'=TRIM(SUBSTITUTE(CLEAN(入力値!DH{r}&""),"　"," "))'
    dp = ws[f"DP{r}"].value
    ws[f"DP{r}"] = dp.replace(f"AY{r}", f"DT{r}")
ws.column_dimensions["DT"].hidden = True
iv.column_dimensions["DH"].hidden = True
wb.save(DST)
print("直しました。続けて tools_build.py を実行してください")
