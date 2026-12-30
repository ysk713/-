"""3Dの街（実際の建物）に出す名前を選ぶ。build_city3d.py から使う。

段階1: 全体を見ているときに出す場所。種類が偏らないように手で選んだもの（TOP）
段階2: 少し近づくと出る。病院・大使館・駅・寺社や教会・美術館・公園など
段階3: もっと近づくと出る。ビル・ホテル・店など名前のある建物
個人の住まい（マンション・アパート・大使公邸など）の名前は入れない。
"""
import json, math, os, re

# 種類: (日本語の説明, 英語の説明)
CHECK = ("診療しているかどうかは、公式の情報で確かめてください。", "Please check official information for current services.")
KIND = {"hospital": ("病院。" + CHECK[0], "Hospital. " + CHECK[1]), "clinic": ("診療所。" + CHECK[0], "Clinic. " + CHECK[1]), "embassy": ("大使館・領事館など", "Diplomatic mission"),
        "station": ("駅", "Station"), "worship": ("寺社・教会など", "Place of worship"), "museum": ("美術館・博物館", "Museum or gallery"), "theatre": ("劇場・ホール", "Theatre or hall"),
        "park": ("公園・庭園", "Park or garden"), "school": ("大学・学校", "University or school"), "library": ("図書館", "Library"), "public": ("役所・公共の建物", "Public building"),
        "sight": ("見どころ", "Sight"), "hotel": ("ホテル", "Hotel"), "building": ("ビル・施設", "Building")}

# (元の名前, 種類, 日本語, 英語, 日本語の説明, 英語の説明[, 高さ m, 緯度, 経度])
TOP = {
    "tokyo": [
        ("東京タワー", "sight", "東京タワー", "Tokyo Tower", "1958年に完成した高さ333メートルの電波塔。", "A 333 m broadcasting tower completed in 1958.", 333, 35.65858, 139.74544),
        ("増上寺", "worship", "増上寺", "Zojo-ji", "徳川将軍家の墓所があるお寺。", "A temple holding the graves of Tokugawa shoguns."),
        ("愛宕神社", "worship", "愛宕神社", "Atago Shrine", "愛宕山の上にある神社。急な石段で知られる。", "A hilltop shrine known for its steep stone steps."),
        ("旧芝離宮恩賜庭園", "park", "旧芝離宮恩賜庭園", "Kyu-Shiba-rikyu Gardens", "江戸時代の大名庭園を受け継ぐ、池のある庭園。", "A pond garden that began as a feudal lord's garden in the Edo period."),
        ("芝公園", "park", "芝公園", "Shiba Park", "1873年に開かれた、日本で最も古い公園の一つ。", "Opened in 1873, one of Japan's oldest public parks."),
        ("サントリーホール", "theatre", "サントリーホール", "Suntory Hall", "1986年に開館したコンサートホール。", "A concert hall opened in 1986."),
        ("大倉集古館", "museum", "大倉集古館", "Okura Museum of Art", "日本や東洋の古美術を集めた美術館。", "A museum of Japanese and other Asian antiquities."),
        ("虎の門病院", "hospital", "虎の門病院", "Toranomon Hospital", None, None),
        ("東京都済生会中央病院", "hospital", "東京都済生会中央病院", "Tokyo Saiseikai Central Hospital", None, None),
        ("新橋", "station", "新橋駅", "Shimbashi Station", "JR・地下鉄・ゆりかもめが集まる駅。", "A hub for JR, subway and Yurikamome lines."),
    ],
    "paris": [
        ("Tour Eiffel", "sight", "エッフェル塔", "Eiffel Tower", "1889年の万国博覧会のために建てられた。高さ330メートル。", "Built for the 1889 World's Fair. 330 m tall.", 330, 48.85826, 2.2945),
        ("Arc de Triomphe", "sight", "凱旋門", "Arc de Triomphe", "1836年に完成。12本の大通りがここから広がる。", "Completed in 1836; twelve avenues radiate from it.", 50, 48.87379, 2.29504),
        ("Palais de Chaillot", "sight", "シャイヨー宮（トロカデロ）", "Palais de Chaillot (Trocadéro)", "1937年の万国博覧会のときに建てられた。エッフェル塔の正面にある。", "Built for the 1937 exposition, facing the Eiffel Tower.", 34, 48.8622, 2.2884),
        ("Grand Palais", "museum", "グラン・パレ", "Grand Palais", "1900年の万国博覧会のために建てられた、ガラス屋根の展示館。", "A glass-roofed exhibition hall built for the 1900 exposition."),
        ("Musée Guimet", "museum", "ギメ東洋美術館", "Guimet Museum", "アジアの美術を集めた国立の美術館。", "The national museum of Asian arts."),
        ("Palais de Tokyo", "museum", "パレ・ド・トーキョー", "Palais de Tokyo", "1937年の万国博覧会のときに建てられた。今は現代美術の展示館。", "Built for the 1937 exposition; now a contemporary art centre."),
        ("Cathédrale américaine de Paris", "worship", "アメリカ大聖堂", "American Cathedral in Paris", "19世紀に建てられた、とがった塔のある教会。", "A 19th-century church with a tall spire."),
        ("Théâtre des Champs-Elysées", "theatre", "シャンゼリゼ劇場", "Théâtre des Champs-Élysées", "1913年に開場。同じ年に「春の祭典」が初演された。", "Opened in 1913, the year \"The Rite of Spring\" premiered here."),
        ("Clinique Bizet", "hospital", "ビゼ病院（Clinique Bizet）", "Clinique Bizet", None, None),
        ("Champ de Mars", "park", "シャン・ド・マルス公園", "Champ de Mars", "エッフェル塔の足もとに広がる公園。", "The park stretching from the foot of the Eiffel Tower."),
    ],
    "nairobi": [
        ("Embassy of Japan", "embassy", "在ケニア日本国大使館", "Embassy of Japan", "日本の大使館。行くときは、公式サイトで場所と受付時間を確かめてください。", "Check the official website for the address and opening hours before visiting."),
        ("KICC", "sight", "ケニヤッタ国際会議場（KICC）", "KICC", "1973年に完成した、丸い塔が目印の会議場。", "The conference centre completed in 1973, known for its round tower.", 106, -1.28872, 36.82305),
        ("Jamia Mosque", "worship", "ジャミア・モスク", "Jamia Mosque", "街の中心にある、丸屋根と塔のモスク。", "A domed mosque with minarets in the city centre."),
        ("Holy Family Basilica", "worship", "ホーリー・ファミリー大聖堂", "Holy Family Basilica", "カトリックのナイロビ大司教区の聖堂。", "The cathedral church of the Catholic Archdiocese of Nairobi."),
        ("Kenya National Archives", "museum", "ケニア国立公文書館", "Kenya National Archives", "もとは銀行だった建物。公文書のほか、美術品や民具も展示する。", "A former bank building that also displays art and artefacts."),
        ("Uhuru Park", "park", "ウフル公園", "Uhuru Park", "「ウフル」はスワヒリ語で自由という意味。街の中心にある公園。", "The park in the city centre; \"uhuru\" is Swahili for freedom."),
        ("Nairobi Central Railway Station", "station", "ナイロビ中央駅", "Nairobi Central Railway Station", "街の南東にある、古くからの鉄道の駅。", "The city's historic railway station."),
        ("Nairobi Railway Museum", "museum", "ナイロビ鉄道博物館", "Nairobi Railway Museum", "蒸気機関車などを展示する博物館。", "A museum displaying steam locomotives and more."),
        ("Kenya National Theatre", "theatre", "ケニア国立劇場", "Kenya National Theatre", "1952年に開場した劇場。", "A theatre opened in 1952."),
        ("August 7th Memorial Park", "park", "8月7日記念公園", "August 7th Memorial Park", "1998年の米国大使館爆破事件の跡地にある、追悼の公園。", "A memorial on the site of the 1998 US embassy bombing."),
    ],
}
# 日本語の呼び名が決まっている場所（段階2・3）
JA = {"Charles de Gaulle-Étoile": "シャルル・ド・ゴール＝エトワール駅", "Charles de Gaulle — Étoile": "シャルル・ド・ゴール＝エトワール駅", "Trocadéro": "トロカデロ駅", "Musée du quai Branly": "ケ・ブランリ美術館", "Maison de la Culture du Japon": "パリ日本文化会館",
      "Musée d'Art Moderne de Paris": "パリ市立近代美術館", "Times Tower": "タイムズタワー", "Teleposta Towers": "テレポスタタワー", "Jeevanjee Gardens": "ジーバンジー・ガーデン", "Central Park": "セントラルパーク", "Nairobi City Hall": "ナイロビ市庁舎", "University of Nairobi - Main Campus": "ナイロビ大学"}

HOME = re.compile(r"マンション|アパート|ハイツ|ハウス|コーポ|レジデン|メゾン|パレス|ハイム|コート|住宅|社宅|寮|宿舎|公邸|邸$|宅$|荘$|仮称|工事|résidence|residence|apartment|\bflats?\b|hostel", re.I)
OFFICE = re.compile(r"ビル|タワー|センター|会館|ホール|ホテル|プラザ|ヒルズ|庁|局|署|銀行|本社|学校|学園|大学|図書館|郵便|百貨店|building|tower|cent(er|re)|plaza|hall|bank|hotel|house$|mall|office|school|university|library", re.I)
MEDICAL = re.compile(r"clini|health|medic|hospital|dispensary|centre|center|irm|radiolog|クリニック|診療所|病院|医院|メディカル", re.I)
WORK = {"commercial", "office", "hotel", "retail", "public", "government", "government_office", "civic", "school", "university", "college", "hospital", "train_station", "museum", "church", "cathedral", "chapel", "mosque", "temple", "shrine", "industrial", "warehouse", "transportation", "palace"}


def kind_of(t):
    a, b, tr = t.get("amenity"), t.get("building"), t.get("tourism")
    if t.get("office") == "diplomatic":
        return "embassy", 2
    if a in ("hospital", "clinic"):
        return (a, 2 if a == "hospital" else 3) if a == "hospital" or MEDICAL.search(t["name"]) else None
    if t.get("railway") in ("station", "halt"):
        return "station", 2
    if tr in ("museum", "gallery", "aquarium"):
        return "museum", 2 if tr != "gallery" else 3
    if a in ("theatre", "arts_centre"):
        return "theatre", 2
    if a in ("university", "college", "library"):
        return ("library" if a == "library" else "school"), 2 if "wikidata" in t else 3
    if a == "townhall":
        return "public", 2
    if a == "place_of_worship" or b in ("church", "cathedral", "chapel", "mosque", "temple", "shrine"):
        return "worship", 2 if "wikidata" in t else 3
    if t.get("leisure") in ("park", "garden", "stadium"):
        return "park", 2 if "wikidata" in t else 3
    if tr == "attraction" and "wikidata" in t:
        return "sight", 2
    if b and b not in ("apartments", "residential", "house", "detached", "terrace", "dormitory", "construction", "roof", "boat", "service", "shed", "no"):
        if tr == "hotel" or b == "hotel":
            return "hotel", 3
        if b in WORK or OFFICE.search(t["name"]):
            return ("public" if b in ("public", "government", "government_office", "civic") else "building"), 3
    return None


def names(city, src, buildings, lat0, lon0, limit, inside):
    """buildings: [{"o": 外形, "top": 高さ, "c": 中心}]。返すのは見出しに入れる名前の一覧"""
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    xy = lambda la, lo: ((lo - lon0) * kx, -(la - lat0) * ky)
    here = os.path.dirname(os.path.abspath(__file__))
    land = {c["a2"]: (c["ja"], c["en"]) for c in json.load(open(os.path.join(here, "..", "data", "countries.json")))}
    cells = {}
    for b in buildings:
        xs, zs = [p[0] for p in b["o"]], [p[1] for p in b["o"]]
        for i in range(int(min(xs) // 50), int(max(xs) // 50) + 1):
            for j in range(int(min(zs) // 50), int(max(zs) // 50) + 1):
                cells.setdefault((i, j), []).append(b)

    def at(x, z):
        return [b for b in cells.get((int(x // 50), int(z // 50)), []) if inside((x, z), b["o"])]

    def height(x, z):
        return max((b["top"] for b in at(x, z)), default=3)

    got = []   # (t, x, z)
    for f, whole in ((city + "_poi.json", False), (city + ".json", True)):
        for e in json.load(open(os.path.join(src, f)))["elements"]:
            t = e.get("tags", {})
            if not t.get("name") or (whole and "building" not in t):
                continue
            if whole:
                g = [p for p in (e.get("geometry") or [p for m in e.get("members", []) for p in (m.get("geometry") or [])]) if p]
                if not g:
                    continue
                la, lo = [(min(p[k] for p in g) + max(p[k] for p in g)) / 2 for k in ("lat", "lon")]
            else:
                p = e.get("center") or e
                la, lo = p["lat"], p["lon"]
            x, z = xy(la, lo)
            if math.hypot(x, z) < limit:
                got.append((t, x, z))
    out, used = [], []   # used: (名前, x, z)
    same = lambda a: re.sub(r"[\s・　]|駅$", "", a).lower()

    def add(x, z, h, tier, kind, ja, en, dja, den):
        out.append([round(x), round(z), round(h), tier, kind, ja, "" if en == ja else en] + ([dja, den] if dja else []))
        used.append((same(ja), x, z))
        used.append((same(en), x, z))

    for raw, kind, ja, en, dja, den, *fix in TOP[city]:
        if fix:
            h, (x, z) = fix[0], xy(fix[1], fix[2])
        else:
            c = [(x, z) for t, x, z in got if t["name"] == raw and (kind_of(t) or [kind])[0] == kind]
            if not c:
                raise SystemExit(f"{city}: 「{raw}」が見つかりません")
            x, z = c[0]
            h = height(x, z)
        add(x, z, h, 1, kind, ja, en, dja, den)
        used.append((same(raw), x, z))
    if city == "nairobi":
        used += [(same(a), 180, 130) for a in ("Kenyatta International Convention Centre", "KICC Amphitheater")]
    found = []
    for t, x, z in got:
        k = kind_of(t)
        if not k or HOME.search(t["name"]) or len(t["name"]) >= 45:
            continue
        tier, kind = k[1], k[0]
        if kind == "worship" and re.search("稲荷|大明神", t["name"]):
            tier = 3
        if kind == "building":
            if re.search("hospital|hôpital|病院", t["name"], re.I):   # 昔の病院の名前が建物に残っていることがある
                continue
            big = at(x, z)
            tall = max((b["top"] for b in big), default=0)
            if t["building"] == "yes" and tall < 28 and max((b["a"] for b in big), default=0) < 450:   # 小さな雑居ビル（名字だけの名前が多い）は出さない
                continue
            if tall >= 180:
                tier = 2
        found.append((tier, kind, t, x, z))
    hosp = [f[2]["name"] for f in found if f[1] == "hospital"] + [x[0] for x in TOP[city] if x[1] == "hospital"]
    found = [f for f in found if not (f[1] == "hospital" and any(f[2]["name"] != h and f[2]["name"] in h for h in hosp))]
    found.sort(key=lambda f: (f[0], "wikidata" not in f[2]))
    for tier, kind, t, x, z in found:
        n = re.sub(r"\s*;\s*", "・", t["name"].strip(" ,"))
        ja = t.get("name:ja") or JA.get(n) or n
        en = t.get("name:en") or n
        dja = den = None
        c = land.get(t.get("country"))
        if kind == "embassy" and c and city != "tokyo" and re.match(r"(Ambassade|Embassy|High Commission|British High|.*\b(Embassy|High Commission)$)", n):
            ja = c[0] + ("高等弁務官事務所" if "High Commission" in n else "大使館")
        if kind == "station" and re.search(r"[ぁ-んァ-ヶ一-龠]", ja) and not ja.endswith("駅"):
            ja += "駅"
        near = 350 if kind in ("station", "park") else 9999 if kind == "embassy" else 120
        if any(a in (same(ja), same(n), same(en)) and math.hypot(u - x, v - z) < near for a, u, v in used):
            continue
        h = height(x, z)
        if not dja and h >= 100 and kind in ("building", "hotel", "public"):
            dja, den = f"高さ約{round(h)}メートル（地図データの登録または推定）。", f"About {round(h)} m tall (recorded or estimated in the map data)."
        add(x, z, h, tier, kind, ja, en, dja, den)
        used.append((same(n), x, z))
    n = [sum(o[3] == k for o in out) for k in (1, 2, 3)]
    print(f"  名前: 段階1 {n[0]}・段階2 {n[1]}・段階3 {n[2]}")
    return out
