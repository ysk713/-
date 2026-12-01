"""社会保険診療報酬支払基金の「医薬品マスター」（y_YYYYMMDD.csv、Shift_JIS）から、
麻薬・覚醒剤原料・向精神薬の一覧（kousou/data/kisei.json）を作る。

  python tools/make_kisei.py y_20260317.csv

使う列：5 漢字名称、14 麻薬・毒薬・覚醒剤原料・向精神薬（1 麻薬・2 毒薬・3 覚醒剤原料・5 向精神薬）、
28 剤形（1 内用・6 外用。注射などは購送の対象外なので使わない）、35 基本漢字名称、38 一般名処方の標準的な記載。
同じ名前で区分が分かれるもの（コデインリン酸塩散1%と10% など）は、決められないので入れない（診断書アプリの規制薬リストで判定する）。"""
import csv
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

FORM = r"(od錠|口腔内崩壊錠|徐放錠|腸溶錠|配合錠|錠|カプセル|細粒|顆粒|散|ドライシロップ|シロップ|テープ|パップ|貼付剤|内用液|液|末|原末|坐剤)$"
LAW = {"1": "麻薬及び向精神薬取締法（麻薬）", "3": "覚醒剤取締法（覚醒剤原料）", "5": "麻薬及び向精神薬取締法（向精神薬）"}
EXCEPT = {"5": ["エスゾピクロン", "ルネスタ"]}  # 「ゾピクロン」を含むが向精神薬ではない


def family(name):
    s = unicodedata.normalize("NFKC", name or "").replace(" ", "").replace("　", "").lower()
    s = re.sub(r"「.*?」|『.*?』|\(.*?\)|（.*?）|〈.*?〉|【.*?】", "", s)
    s = re.sub(r"[0-9.]+(mg|μg|µg|g|%|ml|単位).*$", "", s)
    for _ in range(2):
        s = re.sub(FORM, "", s)
        s = re.sub(r"[0-9.]+$", "", s)
    return s


def main(src):
    rows = list(csv.reader(open(src, encoding="cp932", errors="replace")))
    flags = collections.defaultdict(set)
    for r in rows:
        if len(r) < 38 or r[27] not in ("1", "6"):
            continue
        f = r[13] if r[13] in LAW else "0"
        for k in {family(r[4]), family(r[34]), family(r[37])}:
            if len(k) >= 3:
                flags[k].add(f)
    laws = collections.defaultdict(list)
    for k, s in flags.items():
        fs = s - {"0"}
        if len(fs) == 1 and "0" not in s:
            laws[fs.pop()].append(k)
    date = re.search(r"(\d{8})", Path(src).name)
    out = {"source": f"社会保険診療報酬支払基金 医薬品マスター（{date.group(1) if date else '日付不明'}）の麻薬・覚醒剤原料・向精神薬の区分（内用・外用のみ）",
           "laws": {f: {"law": LAW[f], "stems": sorted(v), "except": EXCEPT.get(f, [])} for f, v in sorted(laws.items())}}
    dst = Path(__file__).resolve().parent.parent / "data" / "kisei.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst, {f: len(v["stems"]) for f, v in out["laws"].items()})


if __name__ == "__main__":
    main(sys.argv[1])
