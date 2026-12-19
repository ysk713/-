"""週末の厳しいチェック 第2回（2026-12-19）。何度かけても同じになる。

1. 第1回で足した「発行日が3か月より前ならチェック1で知らせる」を取り消す。
   利用者の判断（2026-11-16「3か月以内は患者の申込書の問題」。decisions.md）に反していたため。
2. 入力ガイドの発行日の説明が古かった（「今日より後の発行日は知らせません」。12/17 から2週間以上先は知らせている）。
3. 用量に「朝2錠・夕1錠」と書くと④に「用量が数字として読めない（例：1、0.5、1/2）」とだけ出て、
   どこに書き直せばよいか分からない。右の「朝」「夕」の欄に数字で入れることを知らせに足す。
   入力ガイドの「そのまま印刷されます（自由記載…）」も、チェック4で知らせることに合わせる。
"""
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["入力"]
done = []

c = ws["AK5"]
added = ',IF(TODAY()-N(AK8)>92,"発行日（"&(TODAY()-N(AK8))&"日前の日付です。診断書・指示書の有効期限は3か月です）／",""))'
if added in c.value:
    c.value = c.value.replace(added, ',"")', 1)
    done.append("入力!AK5（3か月の知らせを取り消し）")
assert "日前の日付です" not in c.value

g = wb["入力ガイド"]["B9"]
old = "（今日より後の発行日は知らせません）"
new = "（今日より2週間以上先の発行日はチェック1で知らせます）"
if old in g.value:
    g.value = g.value.replace(old, new)
    done.append("入力ガイド!B9")

old3 = '"用量が数字として読めない（例：1、0.5、1/2）・"'
new3 = '"用量が数字として読めない（例：1、0.5、1/2。朝と夕で量が違うときは、右の「朝」「昼」「夕」「寝る前」の欄に数字で）・"'
for r in range(24, 34):
    c = ws[f"EX{r}"]
    if old3 in c.value:
        c.value = c.value.replace(old3, new3)
        assert len(c.value) < 8000
        done.append(f"入力!EX{r}")
g = wb["入力ガイド"]["B11"]
old4 = "用量に「朝2錠・夕1錠」などの文章を入れると、そのまま印刷されます（自由記載。1日分使用量は計算しません）。"
new4 = "用量に「朝2錠・夕1錠」などの文章を入れると、そのまま印刷されますが、1日分使用量を計算できないので、チェック4で知らせます。"
if old4 in g.value:
    g.value = g.value.replace(old4, new4)
    done.append("入力ガイド!B11")

wb.save(SRC)
print(f"{len(done)}か所を直しました" if done else "すでに直してあります")
