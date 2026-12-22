"""頻用薬に見つからない薬でも、薬品名から単位と剤形を自動で入れる（利用者 2026-12-22「単位も自動で入力できるか」）。
頻用薬に見つかった薬は今までどおり頻用薬の単位・剤形を使う。見つからないとき（会社名を「」で続けて書いたとき、
頻用薬にない薬のとき）だけ、名前に含まれる言葉で決める：
  カプセル → カプセル／カプセル、錠 → 錠／錠剤、顆粒 → 包／顆粒、テープ・パップ → 枚（剤形は決めない）
薬品名の欄に用法・日数まで1行で貼ったとき（空白が2つ以上）は入れない。
自動で入った単位・剤形は、欄に打ち直せばそちらが使われる。何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
done = []
for r in range(24, 34):
    n = f"入力値!B{r}"
    def has(w): return f'ISNUMBER(FIND("{w}",{n}))'
    tani = f'IF({has("カプセル")},"カプセル",IF({has("錠")},"錠",IF({has("顆粒")},"包",IF(OR({has("テープ")},{has("パップ")}),"枚",""))))'
    zai = f'IF({has("カプセル")},"カプセル",IF({has("錠")},"錠剤",IF({has("顆粒")},"顆粒","")))'
    # 薬品名の欄に用法・日数まで1行で貼ったとき（空白が2つ以上）は自動で入れない（④の「欄ごとに分けて入力」の案内を残す）
    t = f'TRIM(SUBSTITUTE({n},"　"," "))'
    pasted = f'LEN({t})-LEN(SUBSTITUTE({t}," ",""))>=2'
    for col, lst, fb in (("CE", "H", tani), ("CF", "I", zai)):
        old = f'=IF(CA{r}=0,"",INDEX(頻用薬!${lst}$2:${lst}$2500,CA{r})&"")'
        old2 = f'=IF(CA{r}=0,{fb},INDEX(頻用薬!${lst}$2:${lst}$2500,CA{r})&"")'
        new = f'=IF(CA{r}=0,IF({pasted},"",{fb}),INDEX(頻用薬!${lst}$2:${lst}$2500,CA{r})&"")'
        c = ws[f"{col}{r}"]
        if c.value in (old, old2):
            c.value = new
            done.append(c.coordinate)
        elif c.value != new:
            raise SystemExit(f"{c.coordinate} の式が想定と違います")
wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
