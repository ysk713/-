"""増やす160曲の、ジャンル・声・歌い方（2026-12-30 利用者の希望：歌も入れる、声は男女問わず、掛け合いも入れる、
ビートのジャンルは幅広く、アコースティック・カントリー・ジャズ・ファンク・レゲエも）。
ラップだけの曲は作らない。曲のキーで決まるので、作り直しても同じになる。
歌い方：
  mix   1人が、問題をラップ、答えと解説を歌で
  duet  男女の掛け合い。片方が問題（ラップか歌）、もう片方が答えと解説（歌）
  sing  1人が全部を歌で
実行: python3 new_styles.py  → 曲ごとの一覧と、内訳を出す
"""
import json, os, random
HERE = os.path.dirname(os.path.abspath(__file__))
# 名前: (画面の名前, 伴奏, テンポ, 調)
G = {
    "acoustic": ("acoustic", "acoustic pop, fingerpicked acoustic guitar, soft cajon, warm and intimate", 88, "G major"),
    "country":  ("country", "country pop, acoustic guitar strumming, banjo, pedal steel guitar, fiddle, steady drums", 100, "D major"),
    "jazz2":    ("jazz", "swing jazz, upright bass, brushed drums, piano trio, smooth saxophone", 96, "F major"),
    "funk2":    ("funk", "funk, slap bass, clean guitar cutting, tight drums, brass hits", 100, "E minor"),
    "reggae2":  ("reggae", "reggae, offbeat guitar skank, deep bass, organ bubble, one drop drums", 84, "A major"),
    "bossa":    ("bossa nova", "bossa nova, nylon string guitar, soft shaker, light percussion, mellow piano", 92, "D major"),
    "soul":     ("soul", "neo soul, warm rhodes piano, deep bass, laid back drums", 84, "A minor"),
    "ska":      ("ska", "bright ska pop, offbeat guitar, walking bass, horn section, lively drums", 108, "C major"),
    "latin":    ("latin pop", "latin pop, congas, nylon guitar, piano montuno, brass", 100, "A minor"),
    "gospel":   ("gospel pop", "gospel pop, piano, organ, hand claps, uplifting drums", 88, "C major"),
    "folkrock": ("folk rock", "folk rock, acoustic guitar, harmonica, driving but light drums", 100, "G major"),
    "hiphop2":  ("hip hop", "boom bap hip hop, punchy drums, warm bass, mellow piano", 92, "A major"),
    "lofi2":    ("lo-fi hip hop", "lofi hip hop, dusty drums, warm rhodes piano, vinyl crackle", 84, "F major"),
    "jpop2":    ("J-pop", "upbeat J-pop, bright synths, piano, punchy drums, catchy melody", 108, "C major"),
    "citypop2": ("city pop", "city pop, 80s style, smooth electric piano, groovy bass", 100, "F major"),
    "wa2":      ("Japanese fusion", "Japanese traditional fusion, koto, shamisen, taiko drums", 92, "A minor"),
    "rock2":    ("pop rock", "bright pop rock, electric guitars, driving drums", 108, "A major"),
    "edm2":     ("EDM pop", "EDM pop, four on the floor kick, bright synths", 112, "A minor"),
}
ASKED = ["acoustic", "country", "jazz2", "funk2", "reggae2"]   # 利用者が名前をあげたジャンル。10曲足す分野では必ず1曲ずつ
WAYS = ["mix", "duet", "sing", "duet", "mix"]
EN = {"f": "female", "m": "male"}
CLEAR = "clear articulate Japanese vocals, every word easy to understand"


def table():
    keys = [k for f in ("new_songs.json", "new_lyrics.json") for k in json.load(open(os.path.join(HERE, f), encoding="utf-8"))]
    by = {}
    for k in keys:
        by.setdefault(k.split("#")[0], set()).add(int(k.split("#")[1]))
    out, cnt = {}, {}
    rest = [g for g in G if g not in ASKED]
    for si, (sub, ts) in enumerate(sorted(by.items())):
        rng = random.Random("new-style-" + sub)
        ts = sorted(ts)
        a, b = (ASKED[:], 5) if len(ts) >= 10 else ([ASKED[(si + i) % 5] for i in range(3)], 2)
        gs = a + [rest[(si * 5 + i) % len(rest)] for i in range(max(b, len(ts) - len(a)))]
        rng.shuffle(gs)
        ways = (WAYS * 2)[:max(5, len(ts))]
        rng.shuffle(ways)
        for t, g, way in zip(ts, gs, ways):
            n = cnt[way] = cnt.get(way, -1) + 1   # 歌い方ごとに、先に歌う側を女性・男性で交互にする
            v = "fm"[n % 2]
            first = "sing" if way == "sing" or way == "duet" and n % 4 > 1 else "rap"
            out[f"{sub}#{t}"] = {"genre": g, "way": way, "lead": v, "first": first}
    return out


_T = None


def style(key):
    """増やす曲なら {genre, voice, tags, caption, bpm, keyscale}、それ以外は None"""
    global _T
    _T = _T or table()
    s = _T.get(key)
    if not s:
        return None
    _, band, bpm, ks = G[s["genre"]]
    a, other = s["lead"], "m" if s["lead"] == "f" else "f"
    A, B = EN[a], EN[other]
    if s["way"] == "sing":
        who, tags, voice = f"expressive {A} singer, melodic singing in Japanese", ("[Verse]", "[Chorus]"), a
    elif s["way"] == "mix":
        who, tags, voice = f"one {A} vocalist, rhythmic rap verses and melodic sung choruses in Japanese", ("[Verse - rap]", "[Chorus - melodic singing]"), a
    else:
        how = "raps" if s["first"] == "rap" else "sings"
        who = f"duet, call and response, {A} vocalist {how} the questions, {B} singer answers with melodic singing in Japanese"
        tags, voice = (f"[Verse - {A} {'rap' if how == 'raps' else 'vocal'}]", f"[Chorus - {B} vocal, melodic]"), "mf"
    return {"genre": s["genre"], "voice": voice, "tags": tags, "caption": f"{band}, {who}, {CLEAR}", "bpm": bpm, "keyscale": ks}


def sections(lines, tags):
    """各行がどちらの区切りか（tags の番号）。過去問ごとに、答え【…】の行から後（無ければ最後の2行）を歌の側にする。心得など過去問でない行も歌の側"""
    out, i = [], 0
    while i < len(lines):
        j = i
        while j < len(lines) and lines[j]["qid"] == lines[i]["qid"]:
            j += 1
        if lines[i]["qid"] is None:
            cut = i
        else:
            cut = next((k for k in range(i + 1, j) if "【" in lines[k]["text"]), max(i + 1, j - 2))
        out += [0] * (cut - i) + [1] * (j - cut)
        i = j
    return out


if __name__ == "__main__":
    import collections, ace_song as A
    c = collections.Counter(); run = collections.Counter()
    for k in table():
        s = style(k); t = _T[k]; ls = A.pick_lines(k.split("#")[0], 6, int(k.split("#")[1])); sec = sections(ls, s["tags"])
        assert len(sec) == len(ls) == 24 and set(sec) == {0, 1}, k
        c["声 " + s["voice"]] += 1; c["歌い方 " + t["way"] + "/" + t["first"]] += 1; c["ジャンル " + G[t["genre"]][0]] += 1; run[sum(sec)] += 1
        print(k, G[t["genre"]][0], t["way"], t["first"], s["voice"], s["bpm"])
    print(sum(run.values()), sorted(c.items())); print("24行のうち歌の行の数", sorted(run.items()))
