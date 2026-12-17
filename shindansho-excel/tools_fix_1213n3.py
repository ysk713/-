"""2026-12-13 毎晩の試用 第3回で見つかったものを直す。

1. 薬品名をひらがなで入れても医薬品マスター（カタカナ）と照らせるよう、名前のひらがなをカタカナに変えているが、
   かっこの中の書き添え（「レベチラセタム錠500mg（イーケプラ錠500mgの後発品）」）まで変わり、
   診断書・指示書に「…500mgノ後発品」と印刷されていた → ひらがなをカタカナに変えるのは、
   最初の「（」「(」「「」より前（薬の名前の部分）だけにする。
2. 生年月日に「1900/1/1」のような年を入れても①がOKのままだった → 120歳を超えるときは①で知らせる。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
iv = wb["入力値"]
done = 0
for r in range(24, 34):
    P = f'MIN(FIND("（",AN{r}&"（"),FIND("(",AN{r}&"("),FIND("「",AN{r}&"「"))'
    for col, src, first, last in (("AK", f"AN{r}", '"ぁ","ァ")', '"に","ニ")'), ("AL", f"AK{r}", '"ぬ","ヌ")', '"ゖ","ヶ")')):
        v = iv[f"{col}{r}"].value
        if "&MID(" in v:
            continue
        o1 = f"({src},{first}"
        o2 = f"{last},{src})"
        assert v.count(o1) == 1 and v.endswith(o2), (col, r)
        v = v.replace(o1, f"(LEFT({src},{P}-1),{first}")
        v = v[: -len(o2)] + f"{last}&MID({src},{P},999),{src})"
        iv[f"{col}{r}"] = v
        done += 1
ws = wb["入力"]
v = ws["AK5"].value
if "120歳を超えて" not in v:
    o = '"生年月日（発行日より後になっています）／","")'
    assert v.count(o) == 1
    ws["AK5"] = v.replace(o, '"生年月日（発行日より後になっています）／",IF(AND(AK8<>"",AK8-AK7>43830),"生年月日（120歳を超えています。年を確かめてください）／",""))')
    done += 1
if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{done}か所）：", DST)
