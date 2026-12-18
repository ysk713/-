"""提案25〜28を直す（利用者「全部直す」2026-12-18）。何度かけても同じになる。
25. 病名の欄で全角の空白で区切った病名も、1つずつの病名として扱う（改行と同じ扱い。診断書には「、」でつなぐ）。
26. 入力シートの「チェック結果」の説明を短く1行にし、欄の高さをそろえる（詳しい中身は入力ガイドへ）。
    入力ガイドの「（1）〜（10）」を8行版に合わせて「（1）〜（8）」に。
27. 入力シートの「剤形」の欄を広げ（12→17。長い剤形が2行に収まる）、薬品名の欄を少し狭く（32→30）。
28. 診断書・指示書の薬の表で、文字と罫線のあいだにすき間（字下げ1）をあける。
見た目のチェック（同日）：入力シートの「頓服の上限」の欄（J24:J33）を、ほかの数字の欄と同じく中央そろえに。
"""
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []

# 25
c = ws["AK20"]
if 'SUBSTITUTE(AK19,"　",CHAR(10))' not in c.value:
    assert c.value.count("SUBSTITUTE(AK19,") == 1
    c.value = c.value.replace("SUBSTITUTE(AK19,", 'SUBSTITUTE(SUBSTITUTE(AK19,"　",CHAR(10)),')
    done.append("AK20")
for col, ref in zip(["EM", "EN", "EO", "EP", "ER", "ES", "ET", "EU"], ["D18", "F18", "H18", "K18", "D19", "F19", "H19", "K19"]):
    c = ws[f"{col}18"]
    new = f'SUBSTITUTE({ref}&"","　",CHAR(10))'
    if new not in c.value:
        c.value = c.value.replace(f'{ref}&""', new)
        assert len(c.value) <= 8192
        done.append(c.coordinate)

# 26
LABELS = {36: "チェック1　基本情報（氏名・生年月日・所属・病名など）", 37: "チェック2　発行日", 38: "チェック3　服用薬（1件以上）",
          39: "チェック4　薬の入力漏れ・不整合", 40: "チェック5　購送できない薬"}
HEIGHTS = {36: 22, 37: 22, 38: 22, 39: 48, 40: 32}
for r, t in LABELS.items():
    if ws[f"A{r}"].value != t:
        ws[f"A{r}"].value = t
        done.append(f"A{r}")
    if ws.row_dimensions[r].height != HEIGHTS[r]:
        ws.row_dimensions[r].height = HEIGHTS[r]
        done.append(f"行{r}の高さ")
g = wb["入力ガイド"]
v = g["B13"].value
if "（1）〜（10）" in v:
    v = v.replace("（1）〜（10）", "（1）〜（8）")
    done.append("ガイドB13（8行）")
ADD = ("チェックの中身：チェック1＝患者氏名・フリガナ・生年月日・職員コード・所属・発行日・病名（家族のときは職員氏名）、"
       "チェック2＝発行日、チェック3＝服用薬が1件以上、チェック4＝入力済みの薬の含有量・用法・用量・単位・剤形・日数の抜けや食い違い、"
       "チェック5＝購送できないもの（麻薬・覚醒剤原料、液体・軟膏・スプレー式・坐薬・冷所品、トローチ・うがい薬、単位がmLの薬）。")
if "チェックの中身：" not in v:
    v = v + ADD
    done.append("ガイドB13（チェックの中身）")
g["B13"].value = v

# 27
if ws.column_dimensions["G"].width != 17:
    ws.column_dimensions["G"].width = 17
    ws.column_dimensions["B"].width = 30
    done.append("剤形の幅")

# 28
for sn, rows in (("診断書", range(15, 25)), ("指示書", range(13, 23))):
    s = wb[sn]
    for r in rows:
        for col in "BCDEF":
            cell = s[f"{col}{r}"]
            if cell.alignment.horizontal == "left" and cell.alignment.indent != 1:
                a = copy(cell.alignment); a.indent = 1; cell.alignment = a
                done.append(f"{sn}!{col}{r}")
for r in range(24, 34):
    cell = ws[f"J{r}"]
    if cell.alignment.horizontal != "center":
        a = copy(cell.alignment); a.horizontal = "center"; cell.alignment = a
        done.append(cell.coordinate)
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
