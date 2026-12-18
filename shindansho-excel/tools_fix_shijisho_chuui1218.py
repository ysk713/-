"""指示書の表題の上に注意書きを2行入れる（利用者 2026-12-18「指示書の上にはこのような注意書きを書いて」）。
  ★写しを購送申込時に送付、
  ☆原本は療養費または赴任者保険請求時に提出
表題と同じ A1 の欄に、赤い下線つきの字で入れる（行を足すと下の行の番号がずれるため）。
書式つきの文字なので、このあと openpyxl で開くときは rich_text=True にすること（tools_build.py は対応済み）。
何度かけても同じになる。
"""
import sys
from pathlib import Path
import openpyxl
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
ws = wb["指示書"]
red = InlineFont(rFont="游ゴシック", sz=13, b=True, color="FFE02020", u="single")
title = InlineFont(rFont="游ゴシック", sz=20, b=True, color="FF000000", u="none")
ws["A1"].value = CellRichText([
    TextBlock(red, "★写しを購送申込時に送付、\n"),
    TextBlock(red, "☆原本は療養費または赴任者保険請求時に提出\n"),
    TextBlock(title, "指　　示　　書"),
])
ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
ws.row_dimensions[1].height = 75
wb.save(SRC)
print("指示書の表題の上に注意書きを入れました")
