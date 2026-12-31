"""Wikidata の候補（city3d_wiki.py）から、全体を見ているときに出す名所（段階1）を選ぶ。city3d_names.py から使う。

場所は、地図（OpenStreetMap）の側に同じ Wikidata 番号があればその位置を使う。無いときは Wikidata の座標が細かいものだけ使う。
日本語の名前が無い・おかしいものは city3d_ja.py の表（番号: 日本語 または (日本語, 英語)、None は出さない）で決める。
"""
import json, math, os, re
from city3d_ja import JA, MUST, POS

KINDS = [("worship", r"\b(church|cathedral|mosque|temple|synagogue|chapel|basilica|monastery|abbey|pagoda|shrine|stupa|vihara|wat|gurdwara|convent)\b"),
         ("museum", r"museum|art gallery|aquarium|planetarium"), ("theatre", r"theat(re|er) (building|hall)|\btheat(re|er)$|opera house|concert hall|performing arts cent|cultural cent"),
         ("station", r"(railway|metro|underground|train|subway|union|central) station"), ("library", r"library"), ("school", r"\buniversity\b|\bcollege\b"),
         ("sight", r"castle|palace|bridge|monument|memorial|\bgate\b|city gate|fort|citadel|square|plaza|fountain|lighthouse|statue|sculpture|market|bazaar|clock|tower|arch\b|triumphal|mausoleum|tomb|ruins|archaeolog|obelisk|pyramid|souq|observation|ferris|pier|cemetery|city wall|medina|historic (site|district)|world heritage|amphitheat|casino|landmark"),
         ("park", r"\bpark\b|garden|stadium|arena|\bzoo\b|beach"), ("public", r"city hall|town hall|seat of|parliament building|government building|capitol|courthouse|official residence|presidential|custom house"),
         ("hotel", r"\bhotel\b"), ("building", r"skyscraper|office building|high-rise|\bbuilding\b|shopping|department store|convention cent|architectural structure")]
NO = re.compile(r"\bcity\b(?! (hall|gate|wall|center))|municipality|college and university system|association|attack|bombing|battle|murder|massacre|assassination|protest|riot|festival|event|company|enterprise|former|destroyed|planned|proposed|demolished|diplomatic|embassy|television (station|channel)|airport|airline|airbase|human settlement|capital city|railway line|rapid transit|street|avenue|road|prison|concentration|military unit|disaster|fire|accident|explosion|earthquake|siege|record label|orchestra|sports (club|team)|football club|crime|school district|diocese|parish$|river|lake|bay|hill|mountain|island|quarter$|suburb|bus station|university (campus|hospital)", re.I)
CAP = {"worship": 4, "museum": 3, "theatre": 2, "station": 1, "library": 1, "school": 1, "sight": 8, "park": 2, "public": 2, "hotel": 1, "building": 3}


def kind_of(t):
    for k, r in KINDS:   # 「正教会の建物」などもあるので、種類ごとに名前全部を見る
        if any(re.search(r, x) for x in t):
            return k
    return None


def pick(city, src, osm, xy, limit, n=11):
    """osm: {Wikidata番号: (x, z)}。返すのは [(番号, 種類, 日本語, 英語, 日本語の説明, 英語の説明, x, z)]"""
    p = os.path.join(src, city + "_wiki.json")
    out, use = [], {}
    for w in sorted(json.load(open(p)) if os.path.exists(p) else [], key=lambda w: w["q"] not in MUST):
        fix = JA.get(w["q"], "")
        if fix is None:
            continue
        t = [x for x in w["t"] if x]
        k = kind_of(t)
        if fix and not k:
            k = "sight"
        if not k or (not fix and (NO.search(" | ".join(t)) or re.search(r"attack|bombing|massacre|embassy|assassination|\b(19|20)\d\d\b", w["en"], re.I))):
            continue
        if w["q"] in POS:
            x, z = xy(*POS[w["q"]])
        elif w["q"] in osm:
            x, z = osm[w["q"]]
        elif min(len(str(w[a]).split(".")[-1]) for a in ("lat", "lon")) >= 4:
            x, z = xy(w["lat"], w["lon"])
        else:
            continue
        ja, en = (fix if isinstance(fix, tuple) else (fix, w["en"])) if fix else (w["ja"], w["en"])
        ja, en = re.sub(r"\s*[（(].*?[)）]$", "", ja) if not fix else ja, re.sub(r"\s*\(.*?\)$|, [A-Z][\w' ]+$", "", en)
        if len(out) >= 6 and not re.search("[ぁ-んァ-ヶ一-龠]", ja):   # 日本語の名前が無いものは、名所が少ない都市だけ
            continue
        if not (ja or en) or math.hypot(x, z) > limit or any(math.hypot(x - o[6], z - o[7]) < 60 for o in out) or (use.get(k, 0) >= CAP[k] and w["q"] not in MUST):
            continue
        use[k] = use.get(k, 0) + 1
        den = w["den"][:1].upper() + w["den"][1:] if w["den"] and len(w["den"]) < 110 else ""
        dja = w["dja"] if w["dja"] and len(w["dja"]) < 60 and not re.search("ウィキ|曖昧", w["dja"]) else ""
        out.append((w["q"], k, ja or en, en or ja, dja, den, x, z))
        n += w["q"] in MUST
        if len(out) >= n:
            break
    return out
