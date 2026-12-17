"""別冊の画像（厚生労働省「医師国家試験問題および正答について」の別冊PDF）から、「解く」の画面に出す画像を切り出す（2026-12-16）。
利用条件：厚生労働省ホームページの利用規約（PDL1.0）。画面に出典と「切り出し・回転・縮小をした」ことを書く（src/app.html の bessatsuHTML）。
前もって別冊PDFのページを PNG にしておく（下の PAGES の名前。Mac の PDFKit で 200dpi）。
実行: /opt/anaconda3/bin/python3 tools/bessatsu_img.py PNGのフォルダ（kokushi-app で）→ img/<問題番号>_<n>.jpg"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage
D = sys.argv[1]; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "img"); os.makedirs(OUT, exist_ok=True)
# (PNG, 問題番号, 右に90度回すか, まとめて1枚にするか)
PAGES = [("120A048_32", 0, 0), ("120A048_33", 0, 0), ("120A043_24", 0, 0), ("117A023_12", 1, 1), ("117A023_13", 1, 1), ("119D002_5", 1, 1), ("119A021_9", 0, 0),
         ("118B044_14", 1, 1), ("114A056_38", 0, 0), ("114D023_10", 0, 0), ("118A042_24", 0, 0), ("120D051_30", 0, 0), ("120D051_31", 0, 0),
         # 消化器・呼吸器・循環器の画像の曲（2026-12-16）
         ("120D054_36", 0, 0), ("119D059_33", 0, 0), ("118D066_36", 0, 0), ("117A042_25", 0, 0), ("118D017_8", 1, 0),
         ("119F038_6", 0, 0), ("118D047_26", 0, 0), ("117D030_12", 0, 0), ("116A050_20", 0, 0), ("114C048_12", 0, 0), ("114C048_13", 0, 0),
         ("117A068_47", 0, 0), ("117A026_14", 0, 1), ("118B045_15", 1, 1), ("118B045_16", 0, 0), ("118B045_17", 0, 0), ("115E041_10", 1, 1), ("115E041_11", 1, 1), ("118D053_29", 0, 1),
         # 血液・産婦人科・皮膚科の画像の曲（2026-12-16）
         ("115B012_7", 1, 0), ("112A048_34", 0, 0), ("112A060_43", 0, 1), ("118D027_13", 0, 0), ("114A035_13", 0, 2),
         ("118A026_16", 0, 0), ("115D066_36", 0, 1), ("119D038_24", 0, 0), ("120A067_43", 0, 0), ("115D016_5", 0, 0),
         ("117D071_34", 0, 0), ("116D057_33", 1, 0), ("119D063_35", 0, 0), ("117A031_17", 0, 0), ("120D065_42", 0, 0)]
n = {}
for name, rot, one in PAGES:
    if not os.path.exists(os.path.join(D, name + ".png")): continue   # 渡したフォルダにあるページだけ作る
    q = name.split("_")[0]; im = Image.open(os.path.join(D, name + ".png")).convert("RGB"); W, H = im.size
    a = np.asarray(im.convert("L")) < 235
    x0, x1, y0, y1 = int(W * .12), int(W * .88), int(H * .13), int(H * .80)   # トンボ・ページ番号を除く
    m = np.zeros_like(a); m[y0:y1, x0:x1] = a[y0:y1, x0:x1]
    lab, k = ndimage.label(ndimage.binary_dilation(m, iterations=14 if one == 2 else 4))   # 2: 背景が白い標本（細胞がばらばらに分かれる）
    boxes = [(s[1].start, s[0].start, s[1].stop, s[0].stop) for s in ndimage.find_objects(lab)]
    big = [b for b in boxes if (b[2] - b[0]) * (b[3] - b[1]) > W * H * .03]
    if one:   # 線の図・何枚か並んだ図は、横の文字（拡張期・mmHg など）も入れて1枚にする。No. の見出し（左の列）は入れない
        gx0, gy0, gx1, gy1 = min(b[0] for b in big), min(b[1] for b in big), max(b[2] for b in big), max(b[3] for b in big)
        top = H * .05 if rot else 4   # 回さないページは、上の No. の見出しを入れない
        keep = [b for b in boxes if b[0] >= gx0 - 4 and b[2] <= gx1 + W * .08 and b[1] >= gy0 - top and b[3] <= gy1 + H * .05]
        big = [(min(b[0] for b in keep), min(b[1] for b in keep), max(b[2] for b in keep), max(b[3] for b in keep))]
    for b in sorted(big, key=lambda b: b[1]):
        pad = 14 if one == 2 else 0 if one else 5   # ふくらませた分を戻す
        c = im.crop((b[0] + pad, b[1] + pad, b[2] - pad, b[3] - pad))
        if rot: c = c.rotate(-90, expand=True)
        c.thumbnail((1200, 1200)); n[q] = n.get(q, 0) + 1
        f = os.path.join(OUT, f"{q}_{n[q]}.jpg"); c.save(f, quality=82, optimize=True)
        print(os.path.basename(f), c.size, os.path.getsize(f) // 1024, "KB")
