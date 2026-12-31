#!/usr/bin/env python3
"""国歌の名前と録音（Wikimedia Commons）の一覧 data/anthems.json を作る。

Wikidata（CC0）で国（ISO 2文字）→ 国歌（P85）→ 録音ファイル（P51）をたどる。
録音は Commons にある自由に使えるもの（多くは米海軍軍楽隊の演奏などパブリックドメイン）。
iPhone でも鳴るよう、Commons が用意する MP3 版の URL も入れておく。
使い方: python3 world-health-map/scripts/build_anthems.py
"""
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "world-health-map-build/1.0 (https://ysk713.github.io/-/world-health-map/)"
QUERY = """SELECT ?a2 ?anthem ?audio ?ja ?en WHERE {
  ?c wdt:P297 ?a2; wdt:P85 ?anthem.
  OPTIONAL { ?anthem wdt:P51 ?audio. }
  OPTIONAL { ?anthem rdfs:label ?ja FILTER(lang(?ja)="ja") }
  OPTIONAL { ?anthem rdfs:label ?en FILTER(lang(?en)="en") }
}"""


def commons_urls(filename: str) -> dict:
    name = filename.replace(" ", "_")
    h = hashlib.md5(name.encode()).hexdigest()
    q = urllib.parse.quote(name)
    orig = f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{q}"
    out = {"file": filename, "page": f"https://commons.wikimedia.org/wiki/File:{q}", "src": orig}
    if not name.lower().endswith(".mp3"):
        out["mp3"] = f"https://upload.wikimedia.org/wikipedia/commons/transcoded/{h[0]}/{h[:2]}/{q}/{q}.mp3"
    return out


# Wikidata に録音のない国は、Commons で国歌の名前（英語）や「National anthem of 国名」で探す。
# 人の住まない地域は探さない。英国の海外領土などは英国の国歌（God Save the King）を使う
SKIP = {"AQ", "HM", "GS", "TF", "IO", "BV", "UM"}
SEARCH_EXTRA = {"GB": ["God Save the King", "God Save the Queen"], "CN": ["March of the Volunteers"], "ES": ["Marcha Real"],
                "PT": ["A Portuguesa"], "UA": ["Shche ne vmerla Ukrainy"], "KP": ["Aegukka"], "HK": ["March of the Volunteers"], "MO": ["March of the Volunteers"]}
UK_TERRITORIES = {"AI", "BM", "FK", "GG", "JE", "KY", "MS", "PN", "SH", "TC", "VG", "IM", "GI"}
# 英国以外の国の海外領土・自治地域は、その国の国歌を使う（地域の歌の録音が Commons にないため）
SOVEREIGN = {"GU": "US", "NC": "FR", "PF": "FR", "AX": "FI"}
# 自動の検索では見つからない（ファイル名に国名の英語がない等）か、Wikidata の録音がまちがっている国で、
# Commons で今の国歌の録音だと確かめたもの（2026-12-04）。Wikidata の録音より優先する
MANUAL = {
    "BF": "National anthem of Burkina Faso.oga",                        # Une Seule Nuit
    "BI": "Burundi Bwacu instrumental.ogg",
    "GW": "Anthem of Guinea Bissau.webm",                               # Esta é a Nossa Pátria Bem Amada（カーボベルデの旧国歌と同じ曲）
    "KI": "Kiribati Anthem Performed by US Navy Band.oga",
    "MD": "Imnul Republicii Moldova US NAVY.ogg",                       # Limba noastră
    "MK": "North Macedonia's National Anthem.ogg",                      # Denes nad Makedonija
    "PG": "O Arise, All You Sons (instrumental).ogg",
    "UA": "Ukrainian National Anthem played by U.S. Navy Band.mp3",
    "WS": "Samoa Tulaʻi.ogg",                                           # The Banner of Freedom
    "SN": "National Anthem of Senegal.ogg",                             # Le Lion rouge（Wikidata の録音は文化協定の朗読だった）
    "GB": "U.S. Navy Band - God Save the King.oga",                     # Wikidata の録音は 1907〜11 年ごろのレコードで雑音が多い（2026-12-13）
    "BD": "Amar Sonar Bangla instrumental by US Navy Band.oga",          # Wikidata の録音は歌入り。演奏だけのものにする（2026-12-13）
    # 以下は古いレコード（1900〜60年代）で雑音が多いか、音の幅が狭い（5kHz 前後で切れる）もの。米海軍軍楽隊や政府の演奏に替えた（2026-12-13）。
    # 中国・香港・マカオは、Wikidata の録音が国歌でない別の曲（ラーコーツィ行進曲のオルガン）だった
    "CN": "March of the Volunteers instrumental.ogg",
    "HK": "March of the Volunteers instrumental.ogg",
    "MO": "March of the Volunteers instrumental.ogg",
    "ES": "Marcha Real-Royal March by US Navy Band.ogg",
    "HU": "Hungarian national anthem, performed by the United States Navy Band (May 1997 arrangement).oga",
    "LI": "Oben am jungen Rhein, by the U.S. Navy Band.ogg",
    "CZ": "Kde domov můj.ogg",
    "EE": "National Anthem of Estonia - Official Instrumental Version.ogg",
    "IS": "Lofsöngur.ogg",
    "AU": "U.S. Navy Band, Advance Australia Fair (abridged).oga",
    "NF": "U.S. Navy Band, Advance Australia Fair (abridged).oga",
    "TH": "Thai National Anthem - US Navy Band.ogg",
    "IE": "Irish national anthem, performed by the United States Navy Band.wav",
    "CU": "Cuban national anthem (abridged version), performed by the U.S. Navy Band.oga",
    "CF": "Central African Republic Anthem played by the US Navy Band.ogg",
    "MT": "Malta National Anthem.ogg",
    "AZ": "National Anthem of the Republic of Azerbaijan instrumental.ogg",
    "IR": "Sorude Melliye Jomhuriye Eslâmiye Irân (Instrumental).wav",
    "CW": "National Anthem Curaçao - Himno di Kòrsou (Instrumental).ogg",
    "IT": "National anthem of Italy - U.S. Navy Band (long version).ogg",
    # 前は単語の発音（1秒）を国歌とまちがえていたか、録音が Commons から消えた国（2026-12-31）
    "PT": "A Portuguesa - Banda do Batalhão da Guarda Presidencial, 2025.ogg",
    "BT": "National Anthem of Bhutan “Druk tsendhen”.ogg",
    "GL": "Nuna Asiilasooq.wav",
}
# Wikidata から名前が取れない国の、国歌の名前
NAMES = {"PT": ("ア・ポルトゥゲーザ", "A Portuguesa")}
MIN_SECONDS = 20   # これより短い録音は国歌ではない（国名の発音など）
# 今の国歌の録音が Commons にない国（Wikidata の録音が昔の国歌だった）。ボタンを出さない
NO_RECORDING = {"BA"}   # ボスニア・ヘルツェゴビナ: 1999 年までの国歌 Jedna si jedina しかない（2026-12-13）


def commons_search(q: str) -> list[str] | None:
    """録音のファイル名の一覧。混んでいて探せなかったときは None（「見つからない」と区別する）"""
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "generator": "search", "gsrnamespace": 6, "gsrlimit": 15, "format": "json",
         "gsrsearch": f"{q} filetype:audio", "prop": "imageinfo", "iiprop": "size"})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            data = json.loads(urllib.request.urlopen(req, timeout=60).read())
            time.sleep(3)   # Commons に負担をかけないよう、ゆっくり探す
            if "error" not in data:
                pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda x: x.get("index", 0))
                return [x["title"].split(":", 1)[1] for x in pages
                        if (x.get("imageinfo") or [{}])[0].get("duration", 0) >= MIN_SECONDS]
        except (urllib.error.URLError, TimeoutError):
            pass
        if attempt < 3:
            time.sleep(20)
    print(f"  Commons が混んでいて探せませんでした（{q}）", file=sys.stderr)
    return None


def score(filename: str) -> int:
    """演奏だけ（歌なし）・軍楽隊の録音を先に選ぶ"""
    f = filename.lower()
    return (("instrumental" in f) * 3 + ("navy band" in f or "band" in f) * 2 + f.endswith((".ogg", ".oga", ".mp3", ".wav"))
            - ("vocal" in f) - (".mid" in f) * 5)


def main() -> None:
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUERY})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(5):   # 混んでいるときは1分待ってやり直す
        try:
            rows = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            print("  Wikidata が混んでいるので1分待ちます", file=sys.stderr)
            time.sleep(65)
    by: dict[str, dict] = {}
    for r in rows:
        a2 = r["a2"]["value"]
        o = by.setdefault(a2, {"ja": "", "en": "", "files": set()})
        o["ja"] = o["ja"] or r.get("ja", {}).get("value", "")
        o["en"] = o["en"] or r.get("en", {}).get("value", "")
        if "audio" in r:
            o["files"].add(urllib.parse.unquote(r["audio"]["value"].rsplit("/", 1)[1]))
    countries = {c["a2"]: c for c in json.loads((ROOT / "data/countries.json").read_text(encoding="utf-8"))}
    old_path = ROOT / "data/anthems.json"
    old = json.loads(old_path.read_text(encoding="utf-8"))["anthems"] if old_path.exists() else {}
    out = {}
    missing = []
    for a2 in sorted(set(by) | set(countries)):
        if a2 in SKIP or a2 in NO_RECORDING or a2 not in countries:
            continue
        o = by.get(a2, {"ja": "", "en": "", "files": set()})
        if a2 in NAMES and not (o["ja"] or o["en"]):
            o["ja"], o["en"] = NAMES[a2]
        files = [f for f in sorted(o["files"], key=lambda f: -score(f)) if not f.lower().endswith((".mid", ".midi"))]
        if a2 in MANUAL:
            files = [MANUAL[a2]]
        if not files and a2 not in UK_TERRITORIES and a2 not in SOVEREIGN:
            # Commons で探す（国歌の名前 → 「National anthem of 国名」の順）
            names = SEARCH_EXTRA.get(a2, []) + ([o["en"]] if o["en"] else []) + [f"National anthem of {countries[a2]['en']}"]
            failed = False
            for q in names:
                found = commons_search(q)
                if found is None:
                    failed = True
                    continue
                hits = [f for f in found if not f.lower().endswith((".mid", ".midi"))]
                key = q.lower().replace("national anthem of ", "")
                hits = [f for f in hits if key.split()[0] in f.lower() or countries[a2]["en"].lower().split()[0] in f.lower()]
                if hits:
                    files = sorted(hits, key=lambda f: -score(f))
                    break
            if not files and failed and a2 in old:   # 探せなかっただけなら、前回の分を残す
                out[a2] = old[a2]
                continue
        if not files:
            missing.append(a2)
            continue
        out[a2] = {"ja": o["ja"] or o["en"], "en": o["en"] or o["ja"], **commons_urls(files[0])}
    # 英国の海外領土・王室属領は英国の国歌を使う
    for a2 in sorted(UK_TERRITORIES & set(countries)):
        if a2 not in out and "GB" in out:
            out[a2] = {**out["GB"], "note": "uk"}
            if a2 in missing:
                missing.remove(a2)
    for a2, sov in sorted(SOVEREIGN.items()):
        if a2 in countries and a2 not in out and sov in out:
            out[a2] = {**out[sov], "note": sov.lower()}
            if a2 in missing:
                missing.remove(a2)
    print(f"  録音が見つからない国: {', '.join(missing) or 'なし'}", file=sys.stderr)
    data = {"source": "Wikidata (CC0) / 録音: Wikimedia Commons（ファイルごとのライセンスは各ページ）", "anthems": out}
    (ROOT / "data/anthems.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {len(out)} anthems", file=sys.stderr)


if __name__ == "__main__":
    main()
