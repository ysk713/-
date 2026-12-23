"""頻用薬に、ケレンディアと、購送実績のある薬（kousou/python/kousou/drug_master.json）で足りなかったものを足す
（利用者 2026-12-23「ケレンディア　ヒンヨウヤクに入れたい。…そのほか購送実績があるものは、ヒンヨウヤクに入れて。」）。
規格は薬価基準（kousou/data/yakka.json、2026-04 版）と医薬品マスターによる。商品名の行と一般名の行（K列に○）を入れる。
メトレート錠は薬価基準・医薬品マスターとも無い（一般名のメトトレキサート錠は入っている）ため入れない。何度かけても同じになる。
"""
import re
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
H = wb["頻用薬"]
NC = 14
G = "○"
INH = "吸入薬（ガス不使用・喘息用）"


def row(name, specs, unit="錠", form="錠剤", gen=None, yoho=None, yoryo=None):
    s = list(specs) + [None] * (5 - len(specs))
    return [name, None, *s, unit, form, None, gen, yoho, yoryo, None]


def pair(brand, generic, specs, unit="錠", form="錠剤", short=None, **k):
    """商品名（一般名）と 一般名（商品名）の2行"""
    return [row(f"{brand}（{generic}）", specs, unit, form, **k), row(f"{generic}（{short or brand}）", specs, unit, form, gen=G, **k)]


C = "カプセル"
ADD = [
    *pair("ケレンディア錠", "フィネレノン錠", ["10mg", "20mg"], short="ケレンディア"),
    *pair("ペルサンチン錠", "ジピリダモール錠", ["12.5mg", "25mg", "100mg"], short="ペルサンチン"),
    *pair("ジセレカ錠", "フィルゴチニブマレイン酸塩錠", ["100mg", "200mg"], short="ジセレカ"),
    *pair("リパクレオンカプセル", "パンクレリパーゼカプセル", ["150mg"], C, C, short="リパクレオン"),
    *pair("リパクレオン顆粒", "パンクレリパーゼ顆粒", ["300mg"], "包", "顆粒", short="リパクレオン"),
    *pair("エフメノカプセル", "プロゲステロンカプセル", ["100mg"], C, C, short="エフメノ"),
    *pair("ガスロンN錠", "イルソグラジンマレイン酸塩錠", ["2mg", "4mg"], short="ガスロンN"),
    row("ガスロンN・OD錠（イルソグラジンマレイン酸塩OD錠）", ["2mg", "4mg"]),
    *pair("オラセフ錠", "セフロキシムアキセチル錠", ["250mg"], short="オラセフ"),
    *pair("サラゾピリン錠", "サラゾスルファピリジン錠", ["500mg"], short="サラゾピリン"),
    row("プロマックD錠（ポラプレジンクOD錠）", ["75mg"]),
    row("ラックビー錠（ビフィズス菌製剤）", []),
    row("ラックビー微粒N（ビフィズス菌製剤）", ["1%"], "g", "粉末"),
    row("バッサミン配合錠A81（アスピリン・ダイアルミネート配合錠）", ["81mg"]),
    row("バファリン配合錠A81（アスピリン・ダイアルミネート配合錠）", ["81mg"]),
    row("アスピリン・ダイアルミネート配合錠（バファリン配合錠A81／バッサミン配合錠A81）", ["81mg"], gen=G),
    row("ジルムロ配合錠LD（アジルサルタン・アムロジピン配合錠）", ["配合"], gen=G),
    row("ジルムロ配合錠HD（アジルサルタン・アムロジピン配合錠）", ["配合"], gen=G),
    row("ロサルヒド配合錠LD（ロサルタン・ヒドロクロロチアジド配合錠）", ["配合"], gen=G),
    row("ロサルヒド配合錠HD（ロサルタン・ヒドロクロロチアジド配合錠）", ["配合"], gen=G),
    row("ネオファーゲンC配合錠（グリチルリチン酸配合錠）", ["配合"]),
    row("ブデホル吸入粉末剤30吸入（ブデソニド・ホルモテロール配合）", ["配合"], "吸入", INH, gen=G, yoho="1日2回", yoryo=1),
    row("ブデホル吸入粉末剤60吸入（ブデソニド・ホルモテロール配合）", ["配合"], "吸入", INH, gen=G, yoho="1日2回", yoryo=1),
]
# いまある行の規格の足りない分（薬価基準にある規格）
SPEC = {
    "ミニリンメルト口腔内崩壊錠（デスモプレシン酢酸塩水和物口腔内崩壊錠）": ["25μg", "50μg", "60μg", "120μg", "240μg"],
    "デスモプレシン酢酸塩水和物口腔内崩壊錠（ミニリンメルト）": ["25μg", "50μg", "60μg", "120μg", "240μg"],
    "エフィエント錠（プラスグレル塩酸塩錠）": ["2.5mg", "3.75mg", "5mg"],
    "プラスグレル塩酸塩錠（エフィエント）": ["2.5mg", "3.75mg", "5mg", "20mg"],
}
last = max(i for i in range(2, 2501) if H.cell(i, 1).value not in (None, ""))
names = {H.cell(i, 1).value for i in range(2, last + 1)}
for i in range(2, last + 1):
    for k, v in enumerate(SPEC.get(H.cell(i, 1).value, [])):
        H.cell(i, 3 + k).value = v
add = [v for v in ADD if v[0] not in names]
if not add:
    print("すでに足してあります")
    sys.exit()
rows = [[H.cell(i, c).value for c in range(1, NC + 1)] for i in range(2, last + 1) if H.cell(i, 1).value not in (None, "")] + add


def key(nm):
    k1 = 1 if ("配合" in nm.split("（")[0] or "・" in nm.split("（")[0]) else 0
    m = re.search(r"（ツムラ(\d+)番", nm)
    if nm.startswith("ツムラ") and m:
        return (k1, "ツムラ%03d" % int(m.group(1)) + nm)
    return (k1, nm.replace("OD錠", "錠￿"))


rows.sort(key=lambda v: key(v[0]))
for i, v in enumerate(rows):
    for c in range(1, NC + 1):
        H.cell(2 + i, c).value = v[c - 1]
wb.save(SRC)
print(f"頻用薬に{len(add)}行足しました（全部で{len(rows)}行）")
