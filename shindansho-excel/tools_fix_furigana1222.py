"""入力シートの氏名まわりの直し（利用者 2026-12-22）。何度かけても同じになる。
1. フリガナ（E6・H6）：氏名を打ったときの読みを Excel の PHONETIC で自動で入れる（全角カタカナ）。
   氏名が空のあいだは今までどおり灰色の例を出す。読みが違うときは、欄に打ち直せばそちらが使われる。
   （フリガナを手で打つと、上の氏名に反応して Excel の候補が出て入れづらい、という報告への対応）
2. 氏名・フリガナ・家族の氏名の行（5・6・9行目）の高さを 16.5 → 30 にする（折り返した長い名前が切れないように）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
done = []
for cell, name, rei in (("E6", "E5", "例：ガイム"), ("H6", "H5", "例：ハナコ")):
    f = f'=IF(入力値!{name}="","{rei}",IFERROR(PHONETIC({name}),""))'
    if ws[cell].value == rei:
        ws[cell].value = f
        done.append(cell)
hint = "氏名を打つと自動で入ります（違うときは打ち直す。ひらがなでも可）"
if not str(ws["J6"].value).startswith("氏名を打つと自動で入ります"):  # 12/23 の文に直したあとは戻さない
    ws["J6"].value = hint
    done.append("J6")
for r in (5, 6, 9):
    if (ws.row_dimensions[r].height or 0) < 30:
        ws.row_dimensions[r].height = 30
        done.append(f"{r}行目の高さ")
wb.save(SRC)
print(f"{len(done)}か所を直しました：{done}" if done else "すでに直してあります")
