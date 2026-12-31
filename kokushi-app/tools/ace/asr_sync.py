"""完成曲の歌詞の時刻（各行が光る秒）を、Whisper の聞き取り（asr/<曲>.json の単語ごとの秒）に合わせて直す（2026-12-13）。
ACE-Step の LRC は前奏を数えずに曲の頭から数えることがあり、行が歌より数秒〜10秒ほど早く光る曲があったため。

やり方: 歌詞の読みと聞き取りの読みを曲全体で突き合わせ、歌い出しが聞き取れた行は「LRC の秒とのずれ」を求める。
各行は前後1行（足りなければ3行）のずれの中央値だけ動かす（聞き取りの誤りに引っぱられないように）。聞き取れた行がない所は近い行のずれを使う。
結果は tools/ace/sync.json（{曲のファイル名: [各行の秒…]}）に書き、export_app.py が songs.json に入れる。

実行: /opt/anaconda3/bin/python3 tools/ace/asr_sync.py   （kokushi-app で。pyopenjtalk のある python で）
先に asr_transcribe.py で聞き取りを作っておく（曲を作り直したら聞き取りも作り直す）。"""
import json, os, re, difflib, statistics as st
import pyopenjtalk

HERE = os.path.dirname(os.path.abspath(__file__))
SONGS = os.path.join(HERE, '..', '..', 'songs')
ASR = os.path.join(HERE, 'asr')
OUT = os.path.join(HERE, 'sync.json')


def ph(s):
    s = re.sub(r'（[^）]*）', '', s)   # （T4）のような、画面に出すだけで歌わない字
    s = re.sub(r'[\s、。「」【】・!?！？…／]', '', s)
    try:
        return [p.lower() for p in pyopenjtalk.g2p(s).split() if p not in ('pau', 'cl', 'N')] if s else []
    except Exception:
        return []


def sync(song, asr):
    H, T = [], []
    for g in asr['segs']:
        for a, b, w in g['w']:
            for p in ph(w):
                H.append(p); T.append(a)
    P, span = [], []
    for l in song['lines']:
        span.append(len(P)); P += ph(l[1])
    span.append(len(P))
    m = {}
    for bl in difflib.SequenceMatcher(None, P, H, autojunk=False).get_matching_blocks():
        for k in range(bl.size):
            m[bl.a + k] = T[bl.b + k]
    n = len(song['lines'])
    off = [None] * n
    for i, l in enumerate(song['lines']):
        a, b = span[i], span[i + 1]
        head = [k for k in range(a, min(b, a + 6)) if k in m]
        if len(head) >= 2 and sum(k in m for k in range(a, b)) >= (b - a) * .4:
            off[i] = m[head[0]] - (head[0] - a) * .08 - l[0]   # 頭の音が聞き取れていなければ1音0.08秒で戻す
    known = [i for i in range(n) if off[i] is not None]
    if len(known) < max(4, n * .3):
        return None, len(known)
    ts = []
    for i, l in enumerate(song['lines']):
        near = [off[j] for j in range(i - 1, i + 2) if 0 <= j < n and off[j] is not None]
        if len(near) < 2:
            near = [off[j] for j in range(i - 3, i + 4) if 0 <= j < n and off[j] is not None]
        if not near:
            j = min(known, key=lambda j: abs(j - i)); near = [off[j]]
        ts.append(max(0.0, round(l[0] + st.median(near), 2)))
    for i in range(1, n):   # 順番が入れ替わらないように
        ts[i] = max(ts[i], ts[i - 1] + .3)
    return ts, len(known)


def raw_times():
    """export_app.py と同じ並べ方で、曲のファイル名ごとに LRC の秒（直す前）を返す"""
    from export_app import RAW, SUBJECTS, fill
    meta = json.load(open(os.path.join(RAW, 'songs.json'), encoding='utf-8'))
    out = {}
    for v in meta.values():
        name = f"{SUBJECTS.index(v['sub']) + 1:02d}_{v['take']:02d}.m4a"
        out[name] = fill(v.get('marks') or [], len(v['lines']), v['dur'])
    return out


def main():
    songs = json.load(open(os.path.join(SONGS, 'songs.json'), encoding='utf-8'))['songs']
    raw = raw_times()
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    res, big = {}, []
    for s in songs:
        f = s['file']; a = os.path.join(ASR, f[:-4] + '.json')
        if not os.path.exists(a) or os.path.getmtime(a) < os.path.getmtime(os.path.join(SONGS, f)):
            print(f'{f}: 聞き取りが古いか無いので飛ばす'); continue
        # songs.json には直した秒が入っているので、もとの LRC の秒から直す
        base = dict(s, lines=[[t, l[1], l[2]] for t, l in zip(raw[f], s['lines'])])
        ts, k = sync(base, json.load(open(a, encoding='utf-8')))
        if ts is None:
            print(f'{f}: 聞き取れた行が少ない（{k}行）ので直さない'); continue
        res[f] = ts
        d = st.median(t - l[0] for t, l in zip(ts, base['lines']))
        if abs(d) > .5: big.append((f, round(d, 1)))
    old.update(res)
    json.dump(old, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'{len(res)} 曲の時刻を合わせました。大きくずれていた曲: {big}')


if __name__ == '__main__':
    main()
