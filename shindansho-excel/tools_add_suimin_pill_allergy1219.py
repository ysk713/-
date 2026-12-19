"""頻用薬に、睡眠薬・ピル・抗アレルギー薬で足りなかったものを足す
（利用者 2026-12-19「睡眠薬と低用量ピルは新薬も含めて、頻用薬に入れる。」「抗アレルギー薬も。」）。
規格は薬価基準（kousou/data/yakka.json、2026-04 版）による。飲み薬・貼り薬・舌下錠だけ
（点眼薬・点鼻薬は購送できないので入れない。利用者 12/19）。
商品名の行と一般名の行（K列に○）を、これまでと同じ並べ方で入れる。何度かけても同じになる。
"""
import re
import sys
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(SRC, rich_text=True)
H = wb["頻用薬"]
NC = 14


def row(name, specs, unit="錠", form="錠剤", psy=None, gen=None, yoho=None, yoryo=None):
    s = list(specs) + [None] * (5 - len(specs))
    return [name, None, *s, unit, form, psy, gen, yoho, yoryo, None]


G = "○"
ADD = [
    # 睡眠薬
    row("メラトベル錠小児用（メラトニン錠）", ["1mg", "2mg"]),
    row("メラトニン錠（メラトベル錠小児用）", ["1mg", "2mg"], gen=G),
    row("ダルメートカプセル（フルラゼパム塩酸塩カプセル）", ["15mg"], "カプセル", "カプセル", psy=G),
    row("フルラゼパム塩酸塩カプセル（ダルメート）", ["15mg"], "カプセル", "カプセル", psy=G, gen=G),
    row("レンドルミンD錠（ブロチゾラムOD錠）", ["0.25mg"], psy=G),
    # ピル
    row("マルシロン配合錠（デソゲストレル・エチニルエストラジオール錠）", ["配合"], yoho="1日1回", yoryo=1),
    row("プラノバール配合錠（ノルゲストレル・エチニルエストラジオール錠）", ["配合"], yoho="1日1回", yoryo=1),
    row("ノルゲストレル・エチニルエストラジオール錠（プラノバール配合錠）", ["配合"], gen=G, yoho="1日1回", yoryo=1),
    # 抗アレルギー薬
    row("ビラノアOD錠（ビラスチンOD錠）", ["20mg"]),
    row("ビラスチンOD錠（ビラノア）", ["20mg"], gen=G),
    row("クラリチンレディタブ錠（ロラタジンOD錠）", ["10mg"]),
    row("レミカットカプセル（エメダスチンフマル酸塩カプセル）", ["1mg", "2mg"], "カプセル", "カプセル"),
    row("エメダスチンフマル酸塩カプセル（レミカット）", ["1mg", "2mg"], "カプセル", "カプセル", gen=G),
    row("アレサガテープ（エメダスチンフマル酸塩テープ）", ["4mg", "8mg"], "枚", "貼り薬（湿布薬）"),
    row("エメダスチンフマル酸塩テープ（アレサガテープ）", ["4mg", "8mg"], "枚", "貼り薬（湿布薬）", gen=G),
    row("アイピーディカプセル（スプラタストトシル酸塩カプセル）", ["50mg", "100mg"], "カプセル", "カプセル"),
    row("スプラタストトシル酸塩カプセル（アイピーディ）", ["50mg", "100mg"], "カプセル", "カプセル", gen=G),
    row("ペミラストン錠（ペミロラストカリウム錠）", ["5mg", "10mg"]),
    row("ペミロラストカリウム錠（ペミラストン）", ["5mg", "10mg"], gen=G),
    row("セレスタミン配合錠（ベタメタゾン・d-クロルフェニラミンマレイン酸塩配合錠）", ["配合"]),
    row("ベタメタゾン・d-クロルフェニラミンマレイン酸塩配合錠（セレスタミン配合錠）", ["配合"], gen=G),
    row("レスタミンコーワ錠（ジフェンヒドラミン塩酸塩錠）", ["10mg"]),
    row("ジフェンヒドラミン塩酸塩錠（レスタミンコーワ）", ["10mg"], gen=G),
    row("ヒベルナ糖衣錠（プロメタジン塩酸塩錠）", ["5mg", "25mg"]),
    row("ピレチア錠（プロメタジン塩酸塩錠）", ["5mg", "25mg"]),
    row("プロメタジン塩酸塩錠（ヒベルナ／ピレチア）", ["5mg", "25mg"], gen=G),
    row("シダキュアスギ花粉舌下錠（スギ花粉エキス舌下錠）", ["2,000JAU", "5,000JAU"], yoho="1日1回", yoryo=1),
    row("ミティキュアダニ舌下錠（ダニアレルゲンエキス舌下錠）", ["3,300JAU", "10,000JAU"], yoho="1日1回", yoryo=1),
    row("アシテアダニ舌下錠（ダニアレルゲンエキス舌下錠）", ["100単位（IR）", "300単位（IR）"], yoho="1日1回", yoryo=1),
]
# いまある行の規格の足りない分（薬価基準にある規格）
SPEC = {"レボセチリジン塩酸塩錠（ザイザル）": ["2.5mg", "5mg"]}

last = max(i for i in range(2, 2501) if H.cell(i, 1).value not in (None, ""))
changed = 0
for i in range(2, last + 1):
    nm = H.cell(i, 1).value
    if nm in SPEC:
        cur = [H.cell(i, c).value for c in range(3, 8)]
        new = SPEC[nm] + [None] * (5 - len(SPEC[nm]))
        if cur != new:
            for k_, v in enumerate(new):
                H.cell(i, 3 + k_).value = v
            changed += 1
names = {H.cell(i, 1).value for i in range(2, last + 1)}
add_rows = [v for v in ADD if v[0] not in names]
if add_rows:
    rows = [[H.cell(i, c).value for c in range(1, NC + 1)] for i in range(2, last + 1) if H.cell(i, 1).value not in (None, "")]
    rows += add_rows

    def key(nm):
        k1 = 1 if ("配合" in nm.split("（")[0] or "・" in nm.split("（")[0]) else 0
        m = re.search(r"（ツムラ(\d+)番", nm)
        if nm.startswith("ツムラ") and m:
            return (k1, "ツムラ%03d" % int(m.group(1)) + nm)
        return (k1, nm.replace("OD錠", "錠￿"))
    rows.sort(key=lambda v: key(v[0]))
    for k_, v in enumerate(rows):
        for c in range(1, NC + 1):
            H.cell(2 + k_, c).value = v[c - 1]
wb.save(SRC)
print(f"頻用薬に{len(add_rows)}件足しました・規格を{changed}件直しました")
