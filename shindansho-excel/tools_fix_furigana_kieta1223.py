"""フリガナの欄を消してしまっても、氏名のよみで印刷する（利用者 2026-12-23「ふりがなの欄を一度消去すると次回からは、ふりがなが自動ででないのはしかたないのか？」）。
欄を消すと中の式も消え、マクロなしでは欄に戻せない。そこで「入力値」シートで、欄が空なら氏名の欄のよみ（PHONETIC）を使う。
何が印刷されるかは、フリガナの右（M7）に「空欄の分は「…」で印刷します」と出す。よみが漢字のままなら、今までどおりチェック1で知らせる。
何度かけても同じになる。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws, wv = wb["入力"], wb["入力値"]
if "PHONETIC" in wv["E6"].value:
    print("すでに直してあります")
    sys.exit()
for a, k, s in (("E6", "E7", "E5"), ("H6", "H7", "H5")):
    head = f'=IF(入力!{k}="","",'
    assert wv[a].value.startswith(head), wv[a].value
    wv[a].value = f'=IF(入力!{k}="",IF(入力値!{s}="","",IFERROR(PHONETIC(入力!{s}),"")),' + wv[a].value[len(head):]
assert '入力!K7&""' in wv["K6"].value
wv["K6"].value = wv["K6"].value.replace('入力!K7&""', 'IF(入力!K7="",IFERROR(PHONETIC(入力!K5),""),入力!K7&"")')
part = "&".join(f'IF(AND({k}="",入力値!{v}<>""),入力値!{v}&" ","")' for k, v in (("E7", "E6"), ("H7", "H6"), ("K7", "K6")))
c = ws["M7"]
c.value = f'=IF(TRIM({part})="","","空欄の分は「"&TRIM({part})&"」で印刷します")'
for a in ("font", "alignment"):
    setattr(c, a, copy(getattr(ws["M5"], a)))
al = copy(c.alignment); al.wrap_text = True; c.alignment = al
wb.save(SRC)
print("フリガナの欄が空でも、氏名のよみで印刷するようにしました")
