"""テンプレートを直したあとに実行する：印刷用シートを作り直し、見本（架空のデータ入り）とテンプレート形式（.xltx）を作る。
    python3 shindansho-excel/tools_build.py
"""
import shutil
from pathlib import Path
import openpyxl
import tools_make_print_sheet as PS

D = Path(__file__).resolve().parent
SRC = D / "shindansho-shijisho.xlsx"
SAMPLE = {"D3": "2026/11/20", "E5": "試験", "H5": "花子", "E7": "シケン", "H7": "ハナコ", "D8": "1980/4/1", "E9": "A01234", "H9": "配偶者", "E10": "試験", "H10": "太郎",
          "D12": "タイ", "D13": "タイ", "D14": "特命全権大使　見本　一郎", "E15": "見本", "H15": "医務官", "D18": "高血圧症", "F18": "2型糖尿病", "H18": "気管支喘息", "K18": "腰痛症", "D19": "月経困難症", "D21": "朝食後", "E21": 1, "F21": "錠", "H21": 90,
          "B24": "ノルバスク錠", "C24": "5mg", "I24": "✓", "B25": "メトホルミン錠", "C25": "250mg", "D25": "朝夕食後", "K25": 2, "M25": 1,
          "B26": "ロスバスタチン錠", "C26": "2.5mg", "D26": "夕食後", "J26": None,  # 毎日の薬の行に頓服の例を残さない
          "B27": "シムビコートタービュヘイラー30吸入", "C27": "配合", "D27": "1日2回", "E27": 2, "F27": "吸入", "G27": "吸入薬（ガス不使用・喘息用）", "H27": 30,
          "B28": "ロキソプロフェン錠", "C28": "60mg", "D28": "疼痛時", "H28": 20, "J28": 3,
          "B29": "ロキソプロフェンテープ", "C29": "100mg", "D29": "1日1回", "F29": "枚", "H29": 28,
          "B30": "フリウェル配合錠LD", "D30": "就寝前", "E30": 1, "F30": "錠", "H30": 63}

wb = openpyxl.load_workbook(SRC, rich_text=True)  # 指示書の注意書き（書式つきの字）を保つ
PS.build(wb)
wb.save(SRC)

wb = openpyxl.load_workbook(SRC, rich_text=True)  # 指示書の注意書き（書式つきの字）を保つ
for k, v in SAMPLE.items():
    wb["入力"][k] = v
a1 = wb["入力"]["A1"].value
wb["入力"]["A1"] = ('="【見本・架空のデータ】"&' + a1[1:]) if str(a1).startswith("=") else "【見本・架空のデータ】" + a1
wb.calculation.fullCalcOnLoad = True
wb.properties.title = "購送書類アシスタント Excel版 見本（架空のデータ）"
wb.save(D / "shindansho-shijisho_mihon.xlsx")

wb = openpyxl.load_workbook(SRC, rich_text=True)  # 指示書の注意書き（書式つきの字）を保つ
wb.template = True          # 開くたびに新しいブックになる（原本を上書きしない）
wb.save(D / "shindansho-shijisho.xltx")
print("印刷用シート・見本・テンプレート形式（.xltx）を作り直しました")
