#!/usr/bin/env python3
"""OpenStreetMap の生データ（fetch_city3d.py）を、3Dの街（実際の建物）の小さなファイルにまとめる。

使い方: python3 scripts/build_city3d.py <生データのフォルダ>
できるもの: data/city3d/<都市>.dat（gzip。中身は 4バイトの長さ + JSON の見出し + 可変長の整数の列）
地図データ © OpenStreetMap contributors（ODbL）。
"""
import gzip, json, math, os, random, re, struct, sys
from city3d_more import BASE as MORE_BASE
from city3d_names import KIND, names
from city3d_world import WORLD
from fetch_city3d import CITIES, RADIUS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "city3d")
# 専用の形で描く名所（緯度, 経度, 外す半径 m）。この中の建物は入れない
LANDMARKS = {"tokyo": [(35.65858, 139.74544, 48)], "paris": [(48.85826, 2.2945, 78), (48.87379, 2.29504, 36)], "nairobi": []}
FLOOR = {"tokyo": 3.6, "paris": 3.3, "nairobi": 3.5, "newyork": 3.7, "dubai": 3.7}
# 高さの登録がない建物の見積もり（小さい建物の高さ, 広さによる増え方）
BASE = {"tokyo": (7, 4.2), "paris": (9, 3), "nairobi": (3.6, 2.4), "beijing": (3.6, 2.3), "bangkok": (6, 2.4), "delhi": (5, 2.6), "singapore": (8, 4), "london": (9, 3), "rome": (12, 2.2),
        "newyork": (12, 6), "saopaulo": (6, 3.5), "dubai": (5, 4), "cairo": (10, 3.6), **MORE_BASE, **{k: v["base"] for k, v in WORLD.items()}}
MAX_TREES = 4500
ROADS = {"motorway": (0, 15), "motorway_link": (0, 8), "trunk": (1, 20), "trunk_link": (1, 8), "primary": (1, 18), "primary_link": (1, 8), "secondary": (1, 15),
         "tertiary": (2, 11), "residential": (2, 7), "unclassified": (2, 7), "living_street": (2, 6), "pedestrian": (2, 7)}


def num(s):
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(s or ""))
    return float(m.group(1)) if m else None


def area(r):
    return sum(r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1] for i in range(len(r))) / 2


def centre(r):
    return sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)


def inside(p, r):
    c = False
    for i in range(len(r)):
        a, b = r[i], r[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def near(a, b):
    return abs(a[0] - b[0]) < .05 and abs(a[1] - b[1]) < .05


def thin(p, e):
    """線の細かすぎる点を間引く（Douglas-Peucker）"""
    if len(p) < 3:
        return p
    keep, st = {0, len(p) - 1}, [(0, len(p) - 1)]
    while st:
        a, b = st.pop()
        dx, dy = p[b][0] - p[a][0], p[b][1] - p[a][1]
        n = math.hypot(dx, dy)
        m, k = 0, -1
        for i in range(a + 1, b):
            ex, ey = p[i][0] - p[a][0], p[i][1] - p[a][1]
            d = math.hypot(ex, ey) if n < .01 else abs(ex * dy - ey * dx) / n
            if d > m:
                m, k = d, i
        if m > e:
            keep.add(k)
            st += [(a, k), (k, b)]
    return [p[i] for i in sorted(keep)]


def thin_ring(r, e):
    if len(r) < 5:
        return r
    k = max(range(len(r)), key=lambda i: math.hypot(r[i][0] - r[0][0], r[i][1] - r[0][1]))
    q = thin(r[:k + 1], e)[:-1] + thin(r[k:] + [r[0]], e)[:-1]
    return q if len(q) > 2 else r


def stitch(ws):
    ws, out = [list(w) for w in ws if len(w) > 1], []
    while ws:
        c, go = ws.pop(), True
        while go and not near(c[0], c[-1]):
            go = False
            for i, w in enumerate(ws):
                if near(w[0], c[-1]):
                    c += w[1:]
                elif near(w[-1], c[-1]):
                    c += w[::-1][1:]
                else:
                    continue
                ws.pop(i)
                go = True
                break
        out.append(c)
    return out


def clip(r, s):
    """四角い範囲で切り取る"""
    for ax, lim, sg in ((0, -s, 1), (0, s, -1), (1, -s, 1), (1, s, -1)):
        o = []
        for i in range(len(r)):
            a, b = r[i], r[(i + 1) % len(r)]
            ia, ib = (a[ax] - lim) * sg >= 0, (b[ax] - lim) * sg >= 0
            if ia:
                o.append(a)
            if ia != ib:
                k = (lim - a[ax]) / (b[ax] - a[ax])
                o.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
        r = o
        if len(r) < 3:
            return []
    return r


def sea(ways, s):
    """海岸線（進む向きの右側が海）から、四角い範囲 ±s の中の海の形を作る。返すのは [(外形, [島])]"""
    ws = [[(x, -z) for x, z in w] for w in ways if len(w) > 1]   # 北を上にする
    chains = []
    while ws:
        c, go = ws.pop(), True
        while go and not near(c[0], c[-1]):
            go = False
            for i, w in enumerate(ws):
                if near(w[0], c[-1]):
                    c = c + w[1:]
                elif near(w[-1], c[0]):
                    c = w + c[1:]
                else:
                    continue
                ws.pop(i)
                go = True
                break
        chains.append(c)
    ok = lambda p: max(abs(p[0]), abs(p[1])) < s

    def cross(a, b):
        """線分 a-b と枠の交点（a からの割合の順）"""
        o = []
        for ax in (0, 1):
            for lim in (-s, s):
                if (a[ax] - lim) * (b[ax] - lim) < 0:
                    k = (lim - a[ax]) / (b[ax] - a[ax])
                    p = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]
                    p[ax] = lim
                    if abs(p[1 - ax]) <= s:
                        o.append((k, tuple(p)))
        return [p for _, p in sorted(o)]

    runs, islands, pools = [], [], []
    for c in chains:
        closed = near(c[0], c[-1])
        if closed and all(map(ok, c)):
            (islands if area(c[:-1]) > 0 else pools).append(c[:-1])
            continue
        if closed and ok(c[0]):   # 枠の外の点から始める
            k = next(i for i, p in enumerate(c) if not ok(p))
            c = c[k:-1] + c[:k + 1]
        run, entered = [c[0]] if ok(c[0]) else [], not ok(c[0])
        for a, b in zip(c, c[1:]):
            x = cross(a, b)
            if ok(a) and not ok(b):
                if entered and x:
                    runs.append(run + [x[0]])
                run, entered = [], True
            elif not ok(a) and ok(b):
                run = [x[-1], b] if x else [b]
            elif ok(a) and ok(b):
                run.append(b)
            elif len(x) == 2:
                runs.append(x)
        if run and len(run) > 1:
            print("  海岸線が途中で切れています", len(run))

    def t(p):   # 枠の上の位置（左上から時計回り）
        x, y = p
        return x + s if y == s else 2 * s + s - y if x == s else 4 * s + s - x if y == -s else 6 * s + y + s

    corners = [(2 * s, (s, s)), (4 * s, (s, -s)), (6 * s, (-s, -s)), (8 * s, (-s, s))]
    out, left = [], runs[:]
    while left:
        first = left.pop()
        ring, cur = list(first), first
        while True:
            e = t(cur[-1])
            gap = lambda r: (t(r[0]) - e) % (8 * s)
            nxt = min(left + [first], key=gap)
            g = gap(nxt)
            ring += [p for _, p in sorted((((k - e) % (8 * s)), p) for k, p in corners if 0 < (k - e) % (8 * s) < g)]
            if nxt is first:
                break
            left.remove(nxt)
            ring += nxt
            cur = nxt
        out.append((ring, [i for i in islands if inside(i[0], ring)]))
    out += [(p, [i for i in islands if inside(i[0], p)]) for p in pools]
    if islands and not out:   # 島だけの都市（マレなど）は、まわりが全部海
        out = [([q for _, q in corners], islands)]
    return [([(x, -y) for x, y in o], [[(x, -y) for x, y in h] for h in hs]) for o, hs in out]


class Out:
    def __init__(self):
        self.b = bytearray()

    def u(self, v):
        while v > 127:
            self.b.append(v & 127 | 128)
            v >>= 7
        self.b.append(v)

    def s(self, v):
        self.u(-v * 2 - 1 if v < 0 else v * 2)

    def path(self, pts, q, last):
        for p in pts:
            x, z = round(p[0] * q), round(p[1] * q)
            self.s(x - last[0])
            self.s(z - last[1])
            last[0], last[1] = x, z


def build(city, src):
    rng = random.Random(7)
    lat0, lon0 = CITIES[city]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    xy = lambda p: ((p["lon"] - lon0) * kx, -(p["lat"] - lat0) * ky)
    els = json.load(open(os.path.join(src, city + ".json")))["elements"]
    cut = [((lo - lon0) * kx, -(la - lat0) * ky, r) for la, lo, r in LANDMARKS.get(city, [])]

    def rings(e):
        if e["type"] == "way":
            g = [xy(p) for p in e.get("geometry", []) if p]
            return [(g[:-1], [])] if len(g) > 3 and near(g[0], g[-1]) else []
        get = lambda hole: [c[:-1] for c in stitch([[xy(p) for p in m["geometry"] if p] for m in e.get("members", [])
                            if m["type"] == "way" and m.get("geometry") and (m.get("role") == "inner") == hole and m.get("role") != "part"]) if len(c) > 3 and near(c[0], c[-1])]
        outer = [(o, []) for o in get(False)]
        for h in get(True):
            for o, hs in outer:
                if inside(h[0], o):
                    hs.append(h)
                    break
        return outer

    B, water, green, lines, trees, coast = [], [], [], [], [], []
    for e in els:
        t = e.get("tags", {})
        if e["type"] == "node":
            if t.get("natural") == "tree":
                trees.append(xy(e))
            continue
        if "building" in t or "building:part" in t:
            if t.get("location") == "underground" or (num(t.get("layer")) or 0) < 0 or t.get("building") == "no" or t.get("building:part") == "no":
                continue
            lv, ml = num(t.get("building:levels")), num(t.get("building:min_level"))
            h = num(t.get("height"))
            if h is None and lv:
                h = lv * FLOOR.get(city, 3.4) + 1.5
            lo = max(0, num(t.get("min_height")) or (ml or 0) * FLOOR.get(city, 3.4))
            for o, hs in rings(e):
                a = abs(area(o))
                c = centre(o)
                if a < 14 or math.hypot(*c) > RADIUS - 12 or any(math.hypot(c[0] - x, c[1] - z) < r for x, z, r in cut):
                    continue
                far, wide = max(math.hypot(*p) for p in o), max(max(p[k] for p in o) - min(p[k] for p in o) for k in (0, 1))
                if city in WORLD and (far > RADIUS + 150 or (wide > 700 and (h or 0) > 30)):   # 街を横切る板のような、登録の間違い・台からはみ出す建物は入れない
                    print("  外した大きな形", e["type"], e["id"], round(wide), "m 高さ", h, t.get("name", ""))
                    continue
                if city == "sydney":
                    if math.hypot(c[0] - 399, c[1] + 413) < 110:   # オペラハウス: 土台だけ残し、屋根は city3d.js で形を作る
                        if t.get("name") != "Sydney Opera House":
                            continue
                        h = 12
                    if h == 89:   # ハーバーブリッジの柱: つながった土台を低くして、2本ずつの塔にする
                        h, lo = (h, 0) if lo else (20, 0)
                B.append({"o": o, "h": hs, "a": a, "c": c, "top": h, "lo": lo, "part": "building:part" in t and "building" not in t, "t": t, "est": h is None})
        elif "highway" in t or "railway" in t:
            if t.get("tunnel", "no") != "no" or (num(t.get("layer")) or 0) < 0 or t.get("area") == "yes":
                continue
            cls, w = ROADS.get(t.get("highway"), (3, 4))
            if t.get("highway") and t.get("lanes"):
                w = max(w * .7, min(30, num(t["lanes"]) * 3.4 + 2))
            high = t.get("bridge", "no") != "no"
            lines.append((cls, round(w), high, [xy(p) for p in e.get("geometry", []) if p]))
        elif t.get("natural") == "water" or t.get("waterway") == "riverbank":
            water += rings(e)
        elif t.get("natural") == "coastline":
            coast.append([xy(p) for p in e.get("geometry", []) if p])
        else:
            green += [(o, hs, t) for o, hs in rings(e)]

    if coast:
        water += sea(coast, RADIUS + 20)
    # 部分ごとの形があるもの・街区ぜんたいの枠は、外枠を描かない
    grid = {}
    cell = lambda c: (int(c[0] // 60), int(c[1] // 60))
    for b in B:
        grid.setdefault(cell(b["c"]), []).append(b)
    for b in B:
        if b["part"]:
            continue
        xs, zs = [p[0] for p in b["o"]], [p[1] for p in b["o"]]
        parts = 0
        for gx in range(int(min(xs) // 60), int(max(xs) // 60) + 1):
            for gz in range(int(min(zs) // 60), int(max(zs) // 60) + 1):
                parts += sum(o["a"] for o in grid.get((gx, gz), []) if o["part"] and o["a"] <= b["a"] * 1.02 and inside(o["c"], b["o"]))
        b["skip"] = parts > b["a"] * .3
    # 高さの登録がない建物: 広さと、まわりの登録済みの高さから見積もる
    known = {}
    for b in B:
        if not b["est"] and not b["part"] and b["a"] > 40:
            known.setdefault((int(b["c"][0] // 200), int(b["c"][1] // 200)), []).append(b)
    for b in B:
        if not b["est"]:
            continue
        a, kind = b["a"], b["t"].get("building") or b["t"].get("building:part")
        s = w = 0
        gx, gz = int(b["c"][0] // 200), int(b["c"][1] // 200)
        for i in range(gx - 1, gx + 2):
            for j in range(gz - 1, gz + 2):
                for o in known.get((i, j), []):
                    k = math.exp(-abs(math.log(o["a"] / a)) * 1.6 - ((o["c"][0] - b["c"][0]) ** 2 + (o["c"][1] - b["c"][1]) ** 2) / 30000)
                    s += k * min(o["top"], 45)
                    w += k
        base = BASE[city][0] + BASE[city][1] * math.log(max(a, 40) / 40)
        h = base * rng.uniform(.75, 1.25)
        if w > .15:
            h = h * .4 + s / w * .6 * rng.uniform(.85, 1.15)
        cap = {"roof": 6, "house": 8, "hut": 4, "shed": 4, "garage": 4, "kiosk": 4, "school": 14, "temple": 15, "shrine": 11, "church": 18, "mosque": 12, "train_station": 13, "warehouse": 12, "industrial": 12, "toilets": 4, "greenhouse": 5}
        b["top"] = max(3, min(h, cap.get(kind, 60)))
    keep = [b for b in B if not b.get("skip") and b["top"] > b["lo"]]
    # 支えになる建物が登録されていない「上の階だけ」の形は、地面から建てる（宙に浮いて見えるため）
    n_fix = 0
    for b in keep:
        if b["lo"] > 12 and not any(o is not b and o["lo"] < b["lo"] and o["top"] > b["lo"] * .7 and math.hypot(o["c"][0] - b["c"][0], o["c"][1] - b["c"][1]) < math.sqrt(b["a"]) + math.sqrt(o["a"]) for o in keep):
            b["lo"], n_fix = 0, n_fix + 1
    if n_fix:
        print(f"  {city}: 浮いていた部分を地面につけた {n_fix}")
    keep.sort(key=lambda b: (b["c"][0] // 150, b["c"][1] * (1 if int(b["c"][0] // 150) % 2 else -1)))

    w, last = Out(), [0, 0]
    w.u(len(keep))
    for b in keep:
        t = b["t"]
        kind, shape = t.get("building") or t.get("building:part"), t.get("roof:shape")
        hs = [h for h in b["h"] if abs(area(h)) > 20]
        rf = 1 if shape in ("pyramidal", "cone", "hipped", "gabled") and not hs and b["a"] < 1500 else 2 if shape in ("dome", "onion", "round") and not hs else 0
        blind = kind in ("roof", "train_station", "warehouse", "industrial", "stadium", "hangar", "church", "temple", "shrine", "mosque", "triumphal_arch") or b["top"] - b["lo"] < 3
        lo = b["lo"]
        if kind == "roof" and not lo:
            lo = max(0, b["top"] - 1.2)
        w.u(int(b["est"]) | bool(lo) << 1 | bool(hs) << 2 | rf << 3 | int(blind) << 5)
        w.u(round(b["top"] * 2))
        if lo:
            w.u(round(lo * 2))
        if rf:
            rh = num(t.get("roof:height")) or min((b["top"] - lo) * .4, math.sqrt(b["a"]) * .35)
            w.u(max(0, round(min(rh, b["top"] - lo) * 2)))
        if hs:
            w.u(len(hs))
        for r in [b["o"]] + hs:
            r = thin_ring(r, .45)
            w.u(len(r))
            w.path(r, 4, last)
    size_b = len(w.b)

    S = RADIUS + 20

    def polys(ps, e, least):
        out = []
        for o, hs in ps:
            o = clip(o, S)
            if len(o) < 3 or abs(area(o)) < least:
                continue
            o = thin_ring(o, e)
            out.append([o] + [thin_ring(h, e) for h in (clip(h, S) for h in hs) if len(h) > 2 and abs(area(h)) > least / 2])
        w.u(len(out))
        for rs in out:
            w.u(len(rs))
            for r in rs:
                w.u(len(r))
                w.path(r, 2, last)
        return out

    wp = polys(water, 1.2, 60)
    gp = polys([(o, hs) for o, hs, _ in green], 1.2, 120)
    keep_l = []
    for cls, wd, high, g in lines:
        run = []
        for p in g:
            if math.hypot(*p) < S:
                run.append(p)
            elif run:
                keep_l.append((cls, wd, high, run))
                run = []
        keep_l.append((cls, wd, high, run))
    keep_l = [(c, wd, hi, thin(g, .7)) for c, wd, hi, g in keep_l if len(g) > 1]
    w.u(len(keep_l))
    for c, wd, hi, g in keep_l:
        w.u(c | int(hi) << 2)
        w.u(wd)
        w.u(len(g))
        w.path(g, 2, last)

    # 木: 登録された木に、森・公園の中の見つくろった木を足す
    def built(p):
        gx, gz = cell(p)
        return any(inside(p, b["o"]) for i in (-1, 0, 1) for j in (-1, 0, 1) for b in grid.get((gx + i, gz + j), []) if not b.get("skip"))

    trees = [p for p in trees if math.hypot(*p) < RADIUS - 8]
    have = {(round(p[0] / 12), round(p[1] / 12)) for p in trees}
    extra = []
    for o, hs, t in green:
        step = 14 if t.get("natural") == "wood" or t.get("landuse") == "forest" else 26
        xs, zs = [p[0] for p in o], [p[1] for p in o]
        if abs(area(o)) < 200:
            continue
        x = max(min(xs), -S)
        while x < min(max(xs), S):
            z = max(min(zs), -S)
            while z < min(max(zs), S):
                p = (x + rng.random() * step, z + rng.random() * step)
                k = (round(p[0] / 12), round(p[1] / 12))
                if k not in have and math.hypot(*p) < RADIUS - 8 and inside(p, o) and not any(inside(p, h) for h in hs) and not any(inside(p, rs[0]) and not any(inside(p, h) for h in rs[1:]) for rs in wp) and not built(p):
                    have.add(k)
                    extra.append(p)
                z += step
            x += step
    allt = trees + extra
    real = len(trees)
    rng.shuffle(allt)
    allt = [p for p in allt if not any(math.hypot(p[0] - x, p[1] - z) < r * .8 for x, z, r in cut)][:MAX_TREES]
    allt.sort(key=lambda p: (p[0] // 60, p[1]))
    w.u(len(allt))
    w.path(allt, 1, last)

    head = {"lat": lat0, "lon": lon0, "r": RADIUS, "n": len(keep), "known": sum(not b["est"] for b in keep), "date": "2026-12-30" if city in ("tokyo", "paris", "nairobi") else "2026-12-31",
            "kinds": KIND, "names": names(city, src, keep, lat0, lon0, RADIUS - 2, inside)}
    hj = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode()
    gz = gzip.compress(struct.pack("<I", len(hj)) + hj + bytes(w.b), 9, mtime=0)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, city + ".dat"), "wb") as f:
        f.write(gz)
    print(f"{city}: {len(gz)/1024:.0f} KB  建物 {len(keep)}（高さの登録あり {head['known']}） 水 {len(wp)} 緑 {len(gp)} 道 {len(keep_l)} 木 {len(allt)}（登録 {real}・見つくろい {len(extra)}） 建物の部分 {size_b//1024} KB")


if __name__ == "__main__":
    for c in sys.argv[2:] or CITIES:
        build(c, sys.argv[1])
