"""2026-12-10 毎晩の試用 第4回で見つかったものを直す。

1. 曜日の用法の知らせ（第2回）を、「土日のみ」「水曜と土曜」「月曜朝」のような書き方にも出す（「週」がないとき）。
2. 入力ガイドの古い説明を直す：
   - 用法・用量：「補足（自由記載）」の欄はなくしたので、頓服の上限は「頓服の1日上限（回）」の欄へ、と書き直す。
   - 服用薬：湿布は「28枚の倍数」ではなく7枚（1袋）の倍数・1回63枚まで。
     週1回の日に何回か飲む薬の「13週分（計39カプセル）」、隔週、曜日で飲む薬の書き方を足す。
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
g = wb["入力ガイド"]
if 'SEARCH("曜",' in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

for r in range(24, 34):
    ac = ws[f"AC{r}"].value
    al = f'(AL{r}&"")'
    cnt = f'LEN({al})-LEN(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({al},"火",""),"水",""),"木",""),"金",""),"土",""))>=2'
    old = f'IF(AND(NOT(ISNUMBER(SEARCH("週",{al}))),{cnt}),'
    assert ac.count(old) == 1, r
    ws[f"AC{r}"] = ac.replace(old, f'IF(AND(NOT(ISNUMBER(SEARCH("週",{al}))),OR({cnt},ISNUMBER(SEARCH("曜",{al})),ISNUMBER(SEARCH("土日",{al})))),')

b11 = g["B11"].value
a = "頓服の条件や飲み方の注意（例：1日3回まで、4時間以上あけて、38.5℃以上のとき）は、服用薬の表の「補足（自由記載）」に書くと、診断書・指示書の用法・用量のあとに印刷されます。"
assert a in b11
g["B11"] = b11.replace(a, "頓服の1日の上限・間隔は、服用薬の表の「頓服の1日上限（回）」の欄に入れます（例：3、間隔もなら 3回4時間）。38.5℃以上のときなどの条件は、用法の欄に書きます（例：頓服（38.5℃以上の発熱時））。")

b12 = g["B12"].value
a = "湿布（テープ・パップ）は28枚の倍数か確かめます。"
assert a in b12
b12 = b12.replace(a, "湿布（テープ・パップ）は7枚（1袋）の倍数か、1回の処方で63枚までかを確かめます。")
a = "（1か月は30日で数えます）。"
assert a in b12
b12 = b12.replace(a, "（1か月は30日で数えます。「隔週」は2週に1回）。週1回の日に何回か飲む薬（例：週1回 月曜朝夕・火曜朝）は、総量も添えて「13週分（計39カプセル）」と出ます。曜日で飲む薬は「週3回（月水金）」のように「週」と回数を書き、日数の欄に回数を入れます（「月水金」だけだと「月」を月1回と読むため、④で知らせます）。")
g["B12"] = b12

wb.save(DST)
print("直しました：", DST)
