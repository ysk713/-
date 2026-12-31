#!/usr/bin/env python3
"""app.js の CITY3D_WORLD（3Dで見られる都市の一覧）を、city3d_world.py と、できている data/city3d/*.dat から書き直す。"""
import os, re
from city3d_world import WORLD

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "app.js")
rows = [f"{k}|{v['a2']}|{v['ja']}|{v['en']}|{v['style']}|{v['key'] if v['key'] != v['en'] else ''}" for k, v in WORLD.items() if os.path.exists(os.path.join(HERE, "..", "data", "city3d", k + ".dat"))]
s = open(APP).read()
s, n = re.subn(r"const CITY3D_WORLD = `[^`]*`;", lambda m: "const CITY3D_WORLD = `\n" + "\n".join(rows) + "\n`;", s)
assert n == 1
open(APP, "w").write(s)
print(len(rows), "都市")
