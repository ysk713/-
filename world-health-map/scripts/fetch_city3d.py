#!/usr/bin/env python3
"""3Dの街（実際の建物）の元データを OpenStreetMap から取る。

使い方: python3 scripts/fetch_city3d.py <生データを置くフォルダ>
続けて:  python3 scripts/build_city3d.py <同じフォルダ>
生データは大きいのでコミットしない。
"""
import gzip, json, math, os, sys, time, urllib.parse, urllib.request

RADIUS = 1300  # m
# 中心（緯度, 経度）: 名所が入るように選んだ
CITIES = {"tokyo": (35.6600, 139.7470), "paris": (48.8655, 2.2965), "nairobi": (-1.2875, 36.8215)}


def fetch(city, out):
    path = os.path.join(out, city + ".json")
    if os.path.exists(path):
        return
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
    for c in CITIES:
        fetch(c, sys.argv[1])
