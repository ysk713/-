#!/usr/bin/env python3
"""3Dの街（実際の建物）の元データを OpenStreetMap から取る。

使い方: python3 scripts/fetch_city3d.py <生データを置くフォルダ> [都市]
続けて:  python3 scripts/build_city3d.py <同じフォルダ>
生データは大きいのでコミットしない。
"""
import gzip, json, math, os, sys, time, urllib.parse, urllib.request

RADIUS = 1300  # m
# 中心（緯度, 経度）: 名所が入るように選んだ
CITIES = {"tokyo": (35.6600, 139.7470), "paris": (48.8655, 2.2965), "nairobi": (-1.2875, 36.8215),
          "beijing": (39.9120, 116.3970), "bangkok": (13.7500, 100.4940), "delhi": (28.6222, 77.2235), "singapore": (1.2865, 103.8555),
          "london": (51.5035, -0.1235), "rome": (41.8950, 12.4845), "newyork": (40.7530, -73.9790), "saopaulo": (-23.5610, -46.6580),
          "dubai": (25.1980, 55.2760), "cairo": (30.0445, 31.2310)}


def fetch(city, out):
    lat, lon = CITIES[city]
    r = RADIUS + 60
    dy, dx = r / 110950, r / (111320 * math.cos(math.radians(lat)))
    q = f"""[out:json][timeout:240][maxsize:700000000][bbox:{lat-dy:.5f},{lon-dx:.5f},{lat+dy:.5f},{lon+dx:.5f}];
(way[building];relation[building][type=multipolygon];way["building:part"];relation["building:part"][type=multipolygon];
way[highway~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|living_street|pedestrian|motorway_link|trunk_link|primary_link)$"];
way[railway~"^(rail|light_rail|monorail)$"];
way[natural~"^(water|wood|coastline)$"];relation[natural=water];way[waterway=riverbank];
way[leisure~"^(park|garden)$"];relation[leisure~"^(park|garden)$"];way[landuse~"^(grass|forest|cemetery|recreation_ground)$"];
node[natural=tree];);out body geom;"""
    get(city, q, os.path.join(out, city + ".json"))
    # 名前を出す場所（病院・大使館・駅・寺社や教会・美術館・公園など）
    a = f"(around:{RADIUS + 20},{lat},{lon})[name]"
    get(city + " の名前", f"""[out:json][timeout:120];
(nwr{a}[amenity~"^(hospital|clinic|place_of_worship|theatre|university|college|library|townhall|arts_centre)$"];nwr{a}[office=diplomatic];
nwr{a}[tourism~"^(museum|attraction|gallery|aquarium)$"];nwr{a}[railway~"^(station|halt)$"];nwr{a}[leisure~"^(park|garden|stadium)$"];);out center tags;""", os.path.join(out, city + "_poi.json"))


def get(city, q, path):
    if os.path.exists(path):
        return
    for k in range(6):
        try:
            req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"Accept-Encoding": "gzip", "User-Agent": "osm-3d-city-builder/1.0"})
            b = urllib.request.urlopen(req, timeout=300).read()
            if b[:2] == b"\x1f\x8b":
                b = gzip.decompress(b)
            d = json.loads(b)
            if "error" in d.get("remark", ""):
                raise RuntimeError(d["remark"])
            with open(path, "wb") as f:
                f.write(b)
            print(city, len(b) // 1000, "KB", len(d["elements"]), "件", flush=True)
            time.sleep(4)
            return
        except Exception as e:  # noqa: BLE001 混雑しているときは待ってやり直す
            print(city, "やり直し", str(e)[:120], flush=True)
            time.sleep(20 + 15 * k)
    sys.exit(f"{city} を取れませんでした")


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    for c in sys.argv[2:] or CITIES:
        fetch(c, sys.argv[1])
