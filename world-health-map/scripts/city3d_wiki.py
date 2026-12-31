#!/usr/bin/env python3
"""3Dの街の名所の候補を Wikidata（CC0）から取る。city3d_world.py の都市だけ。

使い方: python3 scripts/city3d_wiki.py <生データのフォルダ> [都市]   → <都市>_wiki.json
中心から1.3km の中で、各国語版 Wikipedia の記事が多い順に、名前・説明・場所・種類を残す。
Wikidata は混んでいると1分に1回までと断るので、8都市ずつまとめて1分おきに聞く。
"""
import json, os, sys, time, urllib.parse, urllib.request
from city3d_world import WORLD

STEP = 8


def query(cities):
    pts = " ".join(f'("{c}" "Point({WORLD[c]["c"][1]} {WORLD[c]["c"][0]})"^^geo:wktLiteral)' for c in cities)
    lab = lambda v, p, l: f'OPTIONAL {{ ?i {p} ?{v}_. FILTER(LANG(?{v}_)="{l}") }}'
    q = f"""SELECT ?k ?i (SAMPLE(?c) AS ?p) (MAX(?n) AS ?s) (GROUP_CONCAT(DISTINCT ?tl;separator="|") AS ?ts) (SAMPLE(?ja_) AS ?ja) (SAMPLE(?en_) AS ?en) (SAMPLE(?mul_) AS ?mul) (SAMPLE(?dja_) AS ?dja) (SAMPLE(?den_) AS ?den) WHERE {{
VALUES (?k ?m) {{ {pts} }}
SERVICE wikibase:around {{ ?i wdt:P625 ?c. bd:serviceParam wikibase:center ?m; wikibase:radius "1.28". }}
?i wikibase:sitelinks ?n. FILTER(?n>2) FILTER NOT EXISTS {{ ?i wdt:P576 ?gone }}
OPTIONAL {{ ?i wdt:P31 ?t. ?t rdfs:label ?tl. FILTER(LANG(?tl)="en") }}
{lab('ja', 'rdfs:label', 'ja')} {lab('en', 'rdfs:label', 'en')} {lab('mul', 'rdfs:label', 'mul')} {lab('dja', 'schema:description', 'ja')} {lab('den', 'schema:description', 'en')} }} GROUP BY ?k ?i"""
    for k in range(6):
        try:
            req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q}).encode(), headers={"User-Agent": "osm-3d-city-builder/1.0", "Accept": "application/sparql-results+json"})
            rows = json.load(urllib.request.urlopen(req, timeout=90))["results"]["bindings"]
            break
        except Exception as e:  # noqa: BLE001
            print("  やり直し", str(e)[:100], flush=True)
            time.sleep(66)
    else:
        return None
    by = {c: [] for c in cities}
    for r in rows:
        g = lambda f: r.get(f, {}).get("value", "")
        x, y = map(float, g("p")[6:-1].split())
        by[g("k")].append({"q": g("i").rsplit("/", 1)[1], "lat": y, "lon": x, "n": int(g("s")), "t": g("ts").split("|"), "ja": g("ja"), "en": g("en") or g("mul"), "dja": g("dja"), "den": g("den")})
    return by


if __name__ == "__main__":
    out = sys.argv[1]
    where = lambda c: os.path.join(out, c + "_wiki.json")
    todo = [c for c in sys.argv[2:] or WORLD if not os.path.exists(where(c))]
    for k in range(0, len(todo), STEP):
        t = time.time()
        for c, xs in (query(todo[k:k + STEP]) or {}).items():
            json.dump(sorted(xs, key=lambda x: -x["n"])[:120], open(where(c), "w"), ensure_ascii=False)
            print(c, len(xs), "件", flush=True)
        if k + STEP < len(todo):
            time.sleep(max(0, 66 - (time.time() - t)))
