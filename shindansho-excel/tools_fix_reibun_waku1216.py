"""12/16：例文（「例：…」）を Delete で消しても例が分かるよう、欄を選んだときの説明の枠（入力時メッセージ）に例を出す。
マクロなしでは、空になった欄に例文をもう一度出せないため。枠の説明は24字以内（長いと Excel で切れる）。
    python3 shindansho-excel/tools_fix_reibun_waku1216.py && python3 shindansho-excel/tools_build.py
"""
import copy
from pathlib import Path
import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import range_boundaries

SRC = Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC)
ws = wb["入力"]
DVS = ws.data_validations

# 欄（範囲） → （枠の見出し, 枠の説明）
WAKU = {
    "E5": ("患者の姓", "例：外務"), "H5": ("患者の名", "例：花子"),
    "E6": ("セイ（フリガナ）", "例：ガイム（ひらがなでも可）"), "H6": ("メイ（フリガナ）", "例：ハナコ（ひらがなでも可）"),
    "E8": ("職員コード", "例：A01234"),
    "H8": ("続柄", "本人以外は▼で選ぶ（例：配偶者）"),
    "E9": ("職員の姓（家族のとき）", "例：外務"), "H9": ("職員の名（家族のとき）", "例：一郎"),
    "D11": ("患者所属：在外公館コード", "例：612A または タイ（▼でも可）"),
    "D12": ("医務官所属：在外公館コード", "例：612A または タイ（▼でも可）"),
    "D14": ("公館の代表者（空欄可）", "例：特命全権大使　外務　一郎"),
    "E15": ("医務官の姓", "例：医務"), "H15": ("医務官の名", "例：太郎"),
    "D18:E18": ("病名（途中まで入れてEnter→▼で候補）", "例：高血圧症"),
    "F18:G18": ("病名（途中まで入れてEnter→▼で候補）", "例：2型糖尿病"),
    "H18:J18": ("病名（途中まで入れてEnter→▼で候補）", "例：脂質異常症"),
    "K18:N18": ("病名（途中まで入れてEnter→▼で候補）", "例：気管支喘息"),
    "O18:P18": ("病名（途中まで入れてEnter→▼で候補）", "例：骨粗鬆症"),
    "D19:E19": ("病名（途中まで入れてEnter→▼で候補）", "例：不眠症"),
    "F19:G19": ("病名（途中まで入れてEnter→▼で候補）", "例：緑内障"),
    "H19:J19": ("病名（途中まで入れてEnter→▼で候補）", "例：花粉症"),
    "K19:N19": ("病名（途中まで入れてEnter→▼で候補）", "例：逆流性食道炎"),
    "O19:P19": ("病名（途中まで入れてEnter→▼で候補）", "例：前立腺肥大症"),
    "D21": ("全部の薬に同じ：用法", "例：朝夕食後"),
    "E21": ("全部の薬に同じ：用量（1回）", "例：1"),
    "F21": ("全部の薬に同じ：単位", "例：錠"),
    "G21": ("全部の薬に同じ：剤形", "例：錠剤（錠・カプセルは空でよい）"),
    "H21": ("全部の薬に同じ：日数", "例：90"),
    "B24:B33": ("薬品名（直すときは上の数式バーかF2で）", "途中まで入れてEnter→▼（例：アムロ）"),
    "C24:C33": ("含有量", "例：5mg（▼で規格を選べる・1つなら自動）"),
    "E24:E33": ("用量（1回の量）", "例：1（1回の量。1日の量ではない）"),
    "F24:F33": ("単位", "例：錠・カプセル・包・g・枚"),
    "G24:G33": ("剤形", "例：錠剤（錠・カプセルは空でよい）"),
    "H24:H33": ("日数", "例：90（3か月なら90）"),
    "K24:N33": ("朝・昼・夕・寝る前", "量が時間帯で違うときだけ（例：2）"),
}


def cells(rng):
    a, b, c, d = range_boundaries(rng)
    return {(r, col) for r in range(b, d + 1) for col in range(a, c + 1)}


def find(rng):
    want = cells(rng)
    for dv in DVS.dataValidation:
        for part in str(dv.sqref).split():
            if want <= cells(part):
                return dv, part
    return None, None


done = []
for rng, (title, prompt) in WAKU.items():
    assert len(prompt) <= 24, (rng, prompt, len(prompt))
    assert len(title) <= 32, (rng, title)
    dv, part = find(rng)
    if dv is None:  # 入力規則のない欄：何でも入れられる規則に枠だけ付ける
        dv = DataValidation(allow_blank=True)
        dv.add(rng)
        DVS.append(dv)
    elif part != rng or len(str(dv.sqref).split()) > 1:  # 「E6 H6」のように2つの欄をまとめた規則は分ける
        if str(dv.sqref) != rng:
            rest = [p for p in str(dv.sqref).split() if p != part]
            if part != rng:
                raise SystemExit(f"{rng} は {part} の一部です。手で確かめてください")
            new = copy.copy(dv)
            new.sqref = openpyxl.worksheet.cell_range.MultiCellRange(rng)
            dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(" ".join(rest))
            DVS.append(new)
            dv = new
    if (dv.promptTitle, dv.prompt, dv.showInputMessage) != (title, prompt, True):
        dv.promptTitle, dv.prompt, dv.showInputMessage = title, prompt, True
        done.append(rng)

# 各行の用法（D24:D33）には枠を出さない（2026-11-16 利用者の判断「用法の欄の吹き出しは出さない」）
for dv in DVS.dataValidation:
    if str(dv.sqref) == "D24:D33" and (dv.showInputMessage or dv.prompt or dv.promptTitle):
        dv.promptTitle, dv.prompt, dv.showInputMessage = None, None, False
        done.append("D24:D33（枠を外す）")

if done:
    wb.save(SRC)
    print(f"説明の枠を付けました（{len(done)}か所）：" + "、".join(done))
else:
    print("すでに付けてあります")
