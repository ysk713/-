"""日本の在外公館（大使館・総領事館・領事事務所・領事館・政府代表部）の一覧と位置・ホームページを作る（data/missions.json）。

- Wikidata（CC0）から、運営者が日本（Q17）の大使館・総領事館などを取る。外務省のサイトは自動の読み取りを断るため使わない。
- 位置は Wikidata の座標 → 所在都市の座標 → 名前の都市を data/places で探す → 大使館は首都、の順で決める。
- ホームページがない大使館は、在外公館のアドレスの決まり（https://www.{国コード}.emb-japan.go.jp/）で補う。
- 政府代表部（国連など）は Wikidata にほとんどないので、下の表で足す。

使い方: python3 scripts/build_missions.py （ふだんの収集では使わない。公館が増えたときなどに手で実行する）
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "world-health-map/1.0 (https://ysk713.github.io/-/world-health-map/)"
TYPES = {"Q3917681": "embassy", "Q372690": "consulate_general", "Q24868622": "consular_office", "Q7843791": "consulate", "Q2737008": "legation"}
QUERY = """
SELECT ?m ?type ?ja ?en ?cc ?coord ?site ?cityEn ?cityJa ?cityCoord WHERE {
  VALUES ?type { %s }
  ?m wdt:P137 wd:Q17 ; wdt:P31 ?type .
  FILTER NOT EXISTS { ?m wdt:P576 ?end }
  FILTER NOT EXISTS { ?m wdt:P582 ?end2 }
  OPTIONAL { ?m rdfs:label ?ja FILTER(lang(?ja)="ja") }
  OPTIONAL { ?m rdfs:label ?en FILTER(lang(?en)="en") }
  OPTIONAL { ?m wdt:P17 ?c . ?c wdt:P297 ?cc }
  OPTIONAL { ?m wdt:P625 ?coord }
  OPTIONAL { ?m wdt:P856 ?site }
  OPTIONAL { ?m wdt:P131 ?city .
    OPTIONAL { ?city rdfs:label ?cityEn FILTER(lang(?cityEn)="en") }
    OPTIONAL { ?city rdfs:label ?cityJa FILTER(lang(?cityJa)="ja") }
    OPTIONAL { ?city wdt:P625 ?cityCoord } }
}""" % " ".join(f"wd:{q}" for q in TYPES)
# 大使館のアドレスで、国コードと違う決まりの国
EMB_HOST = {"GB": "uk", "SA": "ksa", "AE": "uae", "IQ": "iraq"}
# Wikidata に位置がなく、data/places の都市にもない公館の位置（緯度, 経度, 国）
CITY_POS = {"ヌメア": (-22.27, 166.45, "NC"), "サンタクルス": (-17.78, -63.18, "BO"), "香港": (22.28, 114.16, "HK"),
            "ハガッニャ": (13.48, 144.75, "GU"), "ユジノサハリンスク": (46.96, 142.73, "RU"), "ハバロフスク": (48.48, 135.08, "RU"),
            "ジュネーブ": (46.20, 6.14, "CH"), "サイパン": (15.18, 145.75, "MP")}
# Wikidata にホームページがない総領事館（在外公館のアドレスの決まりから）
# 首都以外にある大使館で、地名データにない都市
EMB_POS = {"Kolonia": (6.96, 158.21)}
# 首都でない都市の日本語名（地名データは英語名だけのことが多い）
CITY_JA = {"Tel Aviv": "テルアビブ", "Abidjan": "アビジャン", "Dar es Salaam": "ダルエスサラーム", "Yangon": "ヤンゴン", "Cotonou": "コトヌー",
           "The Hague": "ハーグ", "Kolonia": "コロニア", "Koror": "コロール", "Oslo": "オスロ", "La Paz": "ラパス",
           "Tarawa": "タラワ", "Nur-Sultan": "アスタナ", "Ulan Bator": "ウランバートル", "Kota Kinabalu": "コタキナバル", "Nuku‘alofa": "ヌクアロファ", "Nukuʻalofa": "ヌクアロファ", "D.C.": "ワシントンD.C."}
SITE_FIX = {"在ドバイ日本国総領事館": "https://www.dubai.uae.emb-japan.go.jp/", "在ジッダ日本国総領事館": "https://www.jeddah.ksa.emb-japan.go.jp/"}
JA_KIND = {"embassy": "大使館", "consulate_general": "総領事館", "consulate": "領事館", "consular_office": "領事事務所", "legation": "公使館"}
# 政府代表部（国際機関）
MISSIONS = [
    ("国際連合日本政府代表部", "Permanent Mission of Japan to the United Nations", "US", "New York", "ニューヨーク", 40.752, -73.968, "https://www.un.emb-japan.go.jp/"),
    ("ジュネーブ国際機関日本政府代表部", "Permanent Mission of Japan to the International Organizations in Geneva", "CH", "Geneva", "ジュネーブ", 46.223, 6.139, "https://www.geneve-mission.emb-japan.go.jp/"),
    ("ウィーン国際機関日本政府代表部", "Permanent Mission of Japan to the International Organizations in Vienna", "AT", "Vienna", "ウィーン", 48.208, 16.373, "https://www.vie-mission.emb-japan.go.jp/"),
    ("経済協力開発機構日本政府代表部", "Permanent Delegation of Japan to the OECD", "FR", "Paris", "パリ", 48.861, 2.271, "https://www.oecd.emb-japan.go.jp/"),
    ("欧州連合日本政府代表部", "Mission of Japan to the European Union", "BE", "Brussels", "ブリュッセル", 50.840, 4.378, "https://www.eu.emb-japan.go.jp/"),
    ("東南アジア諸国連合日本政府代表部", "Mission of Japan to ASEAN", "ID", "Jakarta", "ジャカルタ", -6.208, 106.823, "https://www.asean.emb-japan.go.jp/"),
]

# Wikidata から取れない公館（2026-12-31 に Wikipedia「日本の在外公館の一覧」と照らし合わせて足した）
EXTRA = [
    ("在ニジェール日本国大使館", "Embassy of Japan, Niamey", "embassy", "NE", "Niamey", "ニアメ", 13.51, 2.11, ""),
    ("在ポルトアレグレ領事事務所", "Consular Office of Japan, Porto Alegre", "consular_office", "BR", "Porto Alegre", "ポルトアレグレ", -30.03, -51.23, ""),
    ("在シェムリアップ領事事務所", "Consular Office of Japan, Siem Reap", "consular_office", "KH", "Siem Reap", "シェムリアップ", 13.36, 103.86, ""),
]
# Wikidata に日本語名が無い公館
JA_FIX = {"Embassy of Japan, Belmopan": "在ベリーズ日本国大使館", "Embassy of Japan, Sanaa": "在イエメン日本国大使館", "Consular Office of Japan, Kota Kinabalu": "在コタキナバル領事事務所"}
# Wikidata の所在地が省・州までしかなく、別の都市に置かれてしまう公館の位置
POS_FIX = {"Dalian": (38.92, 121.64), "Qingdao": (36.07, 120.38), "Nashville": (36.16, -86.78)}


def point(s: str | None):
    m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", s or "")
    return (round(float(m.group(2)), 4), round(float(m.group(1)), 4)) if m else None


CAP_QUERY = """SELECT ?a2 ?ja ?en WHERE { ?c wdt:P297 ?a2; wdt:P36 ?cap.
  ?cap rdfs:label ?ja FILTER(lang(?ja)="ja"). ?cap rdfs:label ?en FILTER(lang(?en)="en") }"""


def fold(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if ch.isalpha())


def capital_ja(final: list) -> None:
    """都市名が英語のままの公館（首都の大使館など）に、Wikidata の首都の日本語名を入れる"""
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": CAP_QUERY})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    rows = None
    for attempt in range(4):
        try:
            rows = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
            break
        except Exception as e:   # 混んでいるときは1分待つ。取れなくても公館の一覧はそのまま使う
            print(f"  首都の日本語名を取れませんでした（{attempt + 1}回目）: {e}", file=sys.stderr)
            time.sleep(65)
    if rows is None:
        return
    caps: dict[str, list] = {}
    for r in rows:
        caps.setdefault(r["a2"]["value"], []).append((r["en"]["value"], r["ja"]["value"]))
    for m in final:
        if m["city_en"] in CITY_JA:
            m["city_ja"] = CITY_JA[m["city_en"]]
            continue
        if m["city_ja"] and not re.match(r"^[A-Za-z]", m["city_ja"]):
            continue
        cands = caps.get(m["a2"], [])
        key = fold(m["city_en"] or m["city_ja"])
        hit = next((ja for en, ja in cands if key and (fold(en) == key or fold(en).startswith(key) or key.startswith(fold(en)))), None)
        hit = hit or CITY_JA.get(m["city_en"])
        if not hit and m["type"] == "embassy" and len(cands) == 1 and not m["city_en"]:
            hit = cands[0][1]
        if hit:
            m["city_ja"] = re.sub(r"(都|市)$", "", hit) if m["a2"] == "JP" else hit


def main() -> None:
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUERY})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(5):   # Wikidata は混んでいると「1分に1回まで」と断るので、待ってからやり直す
        try:
            rows = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            print("  Wikidata が混んでいるので1分待ちます", file=sys.stderr)
            time.sleep(65)
    countries = json.loads((ROOT / "data/countries.json").read_text())
    by_ja = sorted(((c["ja"], c["a2"]) for c in countries), key=lambda x: -len(x[0]))

    items: dict[str, dict] = {}
    for r in rows:
        o = items.setdefault(r["m"]["value"], {})
        for k, v in r.items():
            o.setdefault(k, v["value"])

    def places(a2):
        p = ROOT / "data/places" / f"{a2}.json"
        return json.loads(p.read_text()) if p.exists() else None

    out, missing = [], []
    for o in items.values():
        kind = TYPES[o["type"].rsplit("/", 1)[1]]
        ja, en = o.get("ja") or o.get("en") or "", o.get("en") or o.get("ja") or ""
        a2 = o.get("cc")
        if not a2:   # 国が入っていないとき（「在オランダ日本国大使館」）は名前から
            a2 = next((code for name, code in by_ja if name in ja), None)
        if not a2:
            missing.append(ja)
            continue
        # 都市の名前（所在地、なければ名前の「在○○」「, ○○」「in ○○」から）
        city_en = o.get("cityEn") or (re.search(r"(?:,| in) ([^,]+)$", en) or [None, None])[1]
        city_ja = o.get("cityJa") or (re.search(r"^在(.+?)(?:日本国)?(?:総領事館|領事事務所|領事館|出張駐在官事務所)", ja) or [None, None])[1]
        pos = point(o.get("coord")) or point(o.get("cityCoord"))
        gaz = places(a2)
        if not pos and gaz:
            names = {x.lower() for x in [city_en, city_ja] if x}
            hit = next((p for p in gaz["places"] if {p["en"].lower(), p["ja"].lower(), *map(str.lower, p["aliases_en"] + p["aliases_ja"])} & names), None)
            if kind == "embassy" and hit:   # 首都以外にある大使館（テルアビブ、ハーグなど）は名前の都市に置く
                pos = (hit["lat"], hit["lon"])
            elif kind == "embassy" and city_en in EMB_POS:
                pos = EMB_POS[city_en]
            elif kind == "embassy":   # 都市がわからないときは首都に置く
                home = next((p for p in gaz["places"] if p["id"] == gaz["home"]), gaz["places"][0])
                pos, city_en, city_ja = (home["lat"], home["lon"]), home["en"], home["ja"]
            else:
                names = {x.lower() for x in [city_en, city_ja] if x}
                hit = next((p for p in gaz["places"] if {p["en"].lower(), p["ja"].lower(), *map(str.lower, p["aliases_en"] + p["aliases_ja"])} & names), None)
                if hit:
                    pos = (hit["lat"], hit["lon"])
        if not pos and city_ja in CITY_POS:
            lat, lon, a2_fix = CITY_POS[city_ja]
            pos, a2 = (lat, lon), a2 if a2 in ("RU", "CH") else a2_fix
        if not pos:
            missing.append(ja)
            continue
        if not o.get("ja") and city_ja:   # 日本語の名前がないとき（英語だけ）は「在○○日本国総領事館」の形で作る
            ja = f"在{city_ja}日本国{JA_KIND[kind]}"
        site = SITE_FIX.get(ja) or o.get("site") or (f"https://www.{EMB_HOST.get(a2, a2.lower())}.emb-japan.go.jp/" if kind == "embassy" else "")
        out.append({"ja": ja, "en": en, "type": kind, "a2": a2, "lat": pos[0], "lon": pos[1],
                    "city_en": city_en or "", "city_ja": city_ja or "", "site": site, "wd": o["m"].rsplit("/", 1)[1]})
    for ja, en, a2, cen, cja, lat, lon, site in MISSIONS:
        out.append({"ja": ja, "en": en, "type": "permanent_mission", "a2": a2, "lat": lat, "lon": lon, "city_en": cen, "city_ja": cja, "site": site, "wd": ""})
    for ja, en, kind, a2, cen, cja, lat, lon, site in EXTRA:
        if not any(m["city_en"] == cen and m["type"] == kind for m in out):
            out.append({"ja": ja, "en": en, "type": kind, "a2": a2, "lat": lat, "lon": lon, "city_en": cen, "city_ja": cja, "site": site, "wd": ""})
    for m in out:
        m["ja"] = JA_FIX.get(m["ja"], m["ja"])
        if m["city_en"] in POS_FIX:
            m["lat"], m["lon"] = POS_FIX[m["city_en"]]
    # 同じ国の大使館が2つあるとき（古い項目など）は、ホームページのある方を残す
    seen, final = {}, []
    for m in sorted(out, key=lambda m: (m["type"] != "embassy", not m["site"].endswith("emb-japan.go.jp/") and "emb-japan" not in m["site"])):
        key = (m["type"], m["a2"]) if m["type"] == "embassy" else m["ja"]
        if key in seen:
            continue
        seen[key] = True
        final.append(m)
    final.sort(key=lambda m: (m["a2"], m["type"] != "embassy", m["ja"]))
    capital_ja(final)
    data = {"source": "Wikidata (CC0) + 政府代表部は手で追加", "missions": final}
    (ROOT / "data/missions.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    kinds = {}
    for m in final:
        kinds[m["type"]] = kinds.get(m["type"], 0) + 1
    print(f"wrote {len(final)} missions {kinds}; no position: {missing}", file=sys.stderr)


if __name__ == "__main__":
    main()
