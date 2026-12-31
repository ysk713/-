"""完成曲を、iPhone で聞くための1分野1ファイル（その分野の曲を続けて入れた m4a）にする。
実行: python3 kokushi-app/tools/ace/ace_m4a.py [分野 ...]  → kokushi-app/tools/ace/preview/kamoku/（リポジトリには入れない）"""
import json, os, sys, subprocess, glob
import ace_song as A
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "songs-raw"); OUT = os.path.join(HERE, "preview", "kamoku")
GJ = {"hiphop": "ヒップホップ", "lofi": "Lo-fi", "trap": "トラップ", "jazz": "ジャズ", "wa": "和風", "jpop": "J-POP", "rock": "ロック",
      "edm": "EDM", "reggae": "レゲエ", "funk": "ファンク", "citypop": "シティポップ"}
os.makedirs(OUT, exist_ok=True)
meta = json.load(open(os.path.join(RAW, "songs.json"), encoding="utf-8"))
for i, sub in enumerate(A.SUBJECTS, 1):
    if sys.argv[1:] and sub not in sys.argv[1:]:
        continue
    ks = [k for k in [sub] + [f"{sub}#{t}" for t in range(2, 30)] if k in meta]
    gs = [GJ.get(meta[k].get("genre", "hiphop"), A.new_styles.G.get(meta[k].get("genre"), ("",))[0]) for k in ks]
    stem = f"{i:02d}_{sub.replace('・', '')}_{'・'.join(gs)}"
    for old in glob.glob(os.path.join(OUT, f"{i:02d}_*.m4a")):
        os.remove(old)
    ins = sum([["-i", os.path.join(RAW, meta[k]["file"])] for k in ks], [])
    fl = "".join(f"[{j}:a]" for j in range(len(ks))) + f"concat=n={len(ks)}:v=0:a=1[a]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", fl, "-map", "[a]", "-c:a", "aac", "-b:a", "96k",
                    "-metadata", f"title={stem}", os.path.join(OUT, stem + ".m4a")], check=True)
    starts, t = [], 0.0
    for k in ks:
        starts.append(f"{int(t // 60)}:{int(t % 60):02d}"); t += meta[k]["dur"]
    print(stem + ".m4a", "曲の始まり:", " / ".join(starts))
