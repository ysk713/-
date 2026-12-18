"""2026-12-17 厳しいチェック 第1回で見つかったものを直す（何度かけても同じになる）。

1. 用法の長さの知らせ（④）が「全角15字くらいまで」のままだった。12/17 から用法の欄は折り返して
   3行まで入るので、36字を超えたときだけ知らせる（東雲・獅子堂：20字の用法で「はみ出す」と出たが、印刷では収まっていた）。
2. 診断書・指示書の番号の列が狭く、「（10）」が薬品名にくっついて印刷された → 番号の列を広げ、薬品名の列をそのぶん狭くする（藍染）。
3. 薬品名（11pt）と指示書の日数（11pt）だけ、ほかの欄（12.5pt）より小さかった → 12pt にそろえる（藍染）。
4. 用量に「1日2錠」と書くと「用量が数字として読めない」とだけ出た → 「1日」があるときは
   「用量は1回の量を数字だけで（「1日2錠」を朝夕に分けるなら1）」と出す（鬼頭）。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
done = []

# 1
for r in range(24, 34):
    v = ws[f"EY{r}"].value
    if "全角15字くらいまで" in v:
        old_cond = '{"0","1","2","3","4","5","6","7","8","9"," ","/",".","-","(",")"},"")))/2)>15)'
        assert v.count(old_cond) == 1, r
        v = v.replace(old_cond, old_cond[:-3] + "36)").replace("全角15字くらいまで", "全角36字くらいまで")
        ws[f"EY{r}"] = v
        done.append(f"1 入力!EY{r}")

# 2・3
for name, rows, g in (("診断書", range(15, 25), False), ("指示書", range(13, 23), True)):
    sh = wb[name]
    if sh.column_dimensions["A"].width < 7.5 and not sh.row_dimensions[24 if name == "診断書" else 22].hidden:
        sh.column_dimensions["B"].width = sh.column_dimensions["B"].width - 1.5
        sh.column_dimensions["A"].width = 7.5
        done.append(f"2 {name}!A・B")
    for r in rows:
        for col in ("B",) + (("G",) if g else ()):
            c = sh[f"{col}{r}"]
            if c.font.sz < 12:  # 8行版（13pt）にしたあとは小さくしない
                f = c.font.copy(sz=12)
                c.font = f
                done.append(f"3 {name}!{col}{r}")

# 4
for r in range(24, 34):
    v = ws[f"EX{r}"].value
    old = '"用量が数字として読めない（例：1、0.5、1/2）・"'
    if old in v and "1回の量を数字だけで" not in v:
        v = v.replace(old, f'IF(ISNUMBER(FIND("1日",ASC(入力値!E{r}&""))),"用量は1回の量を数字だけで（「1日2錠」を朝夕に分けるなら1）・",{old})', 1)
        assert len(v) < 8000
        ws[f"EX{r}"] = v
        done.append(f"4 入力!EX{r}")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
