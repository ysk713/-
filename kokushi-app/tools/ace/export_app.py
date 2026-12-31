"""ACE-Step で作った完成曲（songs-raw/）を、アプリで聞けるように kokushi-app/songs/ に書き出す。

実行:  python3 kokushi-app/tools/ace/export_app.py
出力:  kokushi-app/songs/<分野の番号>_<曲の番号>.m4a（AAC 80kbps。Pages と iPhone アプリの容量を抑えるため）
       kokushi-app/songs/songs.json（アプリが読む一覧。曲ごとの分野・ジャンル・声・歌詞と、各行が歌われる秒）
曲を作り直したら、もう一度実行する（m4a は作り直した曲だけ書き直す）。
"""
import json, os, subprocess
import new_styles

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(HERE, "songs-raw")
OUT = os.path.join(APP, "songs")
SUBJECTS = ["必修", "循環器", "呼吸器", "消化器", "腎・泌尿器", "内分泌・代謝", "血液", "神経", "感染症", "小児",
            "産婦人科", "精神", "公衆衛生", "整形外科", "眼科", "耳鼻咽喉科", "皮膚科",
            "画像問題"]   # 画像問題（別冊の画像を見て解く問題）。ファイル名の番号を決めるためだけの分野で、画面では topics の分野に並ぶ
GENRE_NAME = {"hiphop": "hip hop", "lofi": "lo-fi hip hop", "trap": "trap", "jazz": "jazz hip hop", "wa": "Japanese fusion hip hop", "jpop": "J-pop", "rock": "rock", "edm": "EDM pop", "reggae": "reggae", "funk": "funk pop", "citypop": "city pop", "duet": "duet (rap × ballad)"}   # 画面のジャンル名は英語（2026-12-09 利用者の希望）
GENRE_NAME.update({k: v[0] for k, v in new_styles.G.items()})


def fill(marks, n, dur):
    """歌い出しの秒が取れなかった行（None）は、前後の行から割り振る"""
    m = list(marks[:n]) + [None] * max(0, n - len(marks))
    for i in range(n):
        if m[i] is None:
            a = next(((j, m[j]) for j in range(i - 1, -1, -1) if m[j] is not None), (-1, 0.0))
            b = next(((j, m[j]) for j in range(i + 1, n) if m[j] is not None), (n, float(dur) - 4))
            m[i] = round(a[1] + (b[1] - a[1]) * (i - a[0]) / (b[0] - a[0]), 2)
    return m


def trim_af(c):
    """trim.json の1曲分 → ffmpeg の -af（前奏は start 秒まで切り、後奏は cut 秒で小さくして終わる）"""
    if not c:
        return []
    a = c.get("start", 0)
    f = ["atrim=" + ":".join(([f"start={a}"] if a else []) + ([f"end={c['cut']}"] if c.get("cut") else []))]
    if a:
        f += ["asetpts=PTS-STARTPTS", "afade=t=in:d=0.03"]
    if c.get("cut"):
        f += [f"afade=t=out:st={c['cut'] - a - 2.5:.2f}:d=2.5:curve=hsin"]
    return ["-af", ",".join(f)]


def main():
    meta = json.load(open(os.path.join(RAW, "songs.json"), encoding="utf-8"))
    sp = os.path.join(HERE, "sync.json")   # asr_sync.py が Whisper の聞き取りで合わせた各行の秒
    sync = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    tp = os.path.join(HERE, "trim.json")   # 前奏と後奏を10秒以内に切る所（2026-12-31 利用者「前奏後奏は長くても10秒」）。元の音は切らずに残し、書き出すときに切る。曲を作り直したら（元の音の大きさが変わったら）使わない
    trim = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else {}
    os.makedirs(OUT, exist_ok=True)
    songs, keep = [], set()
    for key, v in sorted(meta.items(), key=lambda kv: (SUBJECTS.index(kv[1]["sub"]), kv[1]["take"])):
        name = f"{SUBJECTS.index(v['sub']) + 1:02d}_{v['take']:02d}.m4a"
        src, dst = os.path.join(RAW, v["file"]), os.path.join(OUT, name)
        keep.add(name)
        c = trim.get(name)
        c = c if c and c.get("src") == v["file"] and c.get("size") == os.path.getsize(src) else {}
        a = c.get("start", 0)   # 前奏を切る秒。行の秒も同じだけ早くする
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            af = trim_af(c)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-map_metadata", "-1", *af, "-ac", "2", "-ar", "44100",
                            "-c:a", "aac", "-b:a", "80k", "-movflags", "+faststart", dst], check=True)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst],
                                   capture_output=True, text=True).stdout.strip() or v["dur"])
        ls = v["lines"]
        ts = fill(v.get("marks") or [], len(ls), dur)
        st = sync.get(name)
        if st and len(st) == len(ls) and os.path.getmtime(sp) > os.path.getmtime(dst):
            ts = st   # 曲を作り直したあとの古い合わせ方は使わない（asr_transcribe と asr_sync をやり直す）
        if a:
            ts = [round(t - a, 2) for t in c["first"] + list(ts[2:])]   # first：測り直した1行目と2行目の秒（切る前の秒）
        songs.append({"sub": v["sub"], "take": v["take"], "genre": GENRE_NAME.get(v["genre"], v["genre"]),
                      "voice": {"f": "女性", "m": "男性", "mf": "男女"}.get(v["voice"], "男性"), "file": name, "dur": round(dur, 1),
                      "lines": [[t, l["text"], l["qid"]] for t, l in zip(ts, ls)],
                      **({"topics": v["topics"]} if v.get("topics") else {})})   # topics：画像問題の曲に入っている分野（曲の一覧に出す）
    for f in os.listdir(OUT):
        if f.endswith(".m4a") and f not in keep:
            os.remove(os.path.join(OUT, f))
    json.dump({"songs": songs}, open(os.path.join(OUT, "songs.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    size = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print(f"kokushi-app/songs/ に {len(songs)} 曲を書き出しました（{size / 1e6:.1f} MB）")


if __name__ == "__main__":
    main()
