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
    out = {}
    for a2, o in sorted(by.items()):
        files = sorted(o["files"], key=lambda f: -score(f))
        files = [f for f in files if not f.lower().endswith((".mid", ".midi"))]
        if not files:
            continue
        out[a2] = {"ja": o["ja"] or o["en"], "en": o["en"] or o["ja"], **commons_urls(files[0])}
    data = {"source": "Wikidata (CC0) / 録音: Wikimedia Commons（ファイルごとのライセンスは各ページ）", "anthems": out}
    (ROOT / "data/anthems.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {len(out)} anthems", file=sys.stderr)


if __name__ == "__main__":
    main()
