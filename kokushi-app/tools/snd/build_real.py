"""本物の楽器の録音から、アプリ用の音のまとめファイル（snd/<名前>.mp3）を作る。
使い方: python build_real.py <素材のフォルダの親> <出力フォルダ(snd)> [楽器名 ...]
素材: Salamander Grand Piano（CC BY 3.0）、VSCO 2 Community Edition（CC0）、jRhodes3d（CC BY）、Karoryfer Meatbass（CC0）"""
import sys, os, re, glob, json, subprocess, numpy as np
BASE, OUT = sys.argv[1], sys.argv[2]; ONLY = set(sys.argv[3:])
SR = 44100
NN = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
def midi(name, off=0):
    m = re.match(r'([A-Ga-g])([#b]?)(-?\d)', name)
    n = NN[m.group(1).upper()] + (1 if m.group(2) == '#' else -1 if m.group(2) == 'b' else 0)
    return 12 * (int(m.group(3)) + 1) + n + off
# 名前: (ファイルの場所, ファイル名から音名を取る正規表現, オクターブのずれ, 1つの音の長さ(秒), 鳴らす長さ, 音域, ステレオ)
INST = {
 'piano':   ('SalamanderGrandPiano/Samples/*v10.flac', r'^([A-G]#?\d)v', 0, 3.2, 2.4, (21, 108), True),
 'epiano':  ('jlearman.jRhodes3d/jRhodes3d-st/*_[34]-ST.flac', None, 0, 3.2, 2.4, (28, 100), True),
 'strings': ('VSCO-2-CE/Strings/*Section/sus[Vv]ib/*.wav', r'_([A-G]#?\d)_v', 0, 3.4, 2.6, (36, 96), True),
 'violin':  ('VSCO-2-CE/Strings/Solo Violin/Arco Vib/*_f.wav', r'_([A-G]#?\d)_f', 0, 3.0, 2.2, (55, 100), True),
 'cello':   ('VSCO-2-CE/Strings/Cello Section/susvib/*.wav', r'_([A-G]#?\d)_v', 0, 3.0, 2.2, (36, 76), True),
 'flute':   ('VSCO-2-CE/Woodwinds/Flute/susvib/*.wav', r'_([A-G]#?\d)_v', 0, 2.6, 2.0, (60, 98), True),
 'trumpet': ('VSCO-2-CE/Brass/Trumpet/susvib/*.wav', r'_([A-G]#?\d)_v', 0, 2.4, 1.8, (52, 86), True),
 'brass':   ('VSCO-2-CE/Brass/F Horn/sus/*.wav', r'_([A-G]#?\d)_v', 0, 2.4, 1.8, (34, 77), True),
 'harp':    ('VSCO-2-CE/Strings/Harp/*.wav', r'_([A-G]#?\d)_mf', 0, 2.6, 1.8, (24, 103), True),
 'marimba': ('VSCO-2-CE/Percussion/Marimba/*.wav', r'_([A-G]#?\d)_loud', 0, 1.6, 1.0, (36, 96), True),
 'bass_acoustic': ('karoryfer.meatbass/Samples/pizz/*.wav', r'^([a-g]b?\d)_', 0, 2.4, 1.8, (24, 60), False),
}
def f0(x):
    # 自己相関で基本周波数を推定（名前のオクターブ表記が素材ごとに違うため、実際の高さで確かめる）
    y = x.mean(axis=1); a = np.abs(y); s = int(np.argmax(a > a.max() * .1)) + int(.12 * SR)
    seg = y[s:s + int(.25 * SR)].astype(np.float64)
    if len(seg) < 2000: return None
    seg -= seg.mean(); n = len(seg); spec = np.fft.rfft(seg, 2 * n); ac = np.fft.irfft(spec * np.conj(spec))[:n]
    lo, hi = int(SR / 2200), int(SR / 25); k = lo + int(np.argmax(ac[lo:hi]))
    # 半分の周期にも同じくらいの山があれば高い方をとる
    while k // 2 >= lo and ac[k // 2] > .85 * ac[k]: k //= 2
    return SR / k
def fixoct(m, x):
    f = f0(x)
    if not f: return m
    est = 69 + 12 * np.log2(f / 440)
    return min((m - 12, m, m + 12), key=lambda c: abs(c - est))
def load(p, st):
    r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-f', 'f32le', '-ac', '2' if st else '1', '-ar', str(SR), '-'], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32); return x.reshape(-1, 2) if st else x.reshape(-1, 1)
TRUST = {'piano', 'epiano', 'bass_acoustic'}  # 名前どおりの高さ（確認済み）
for name, (pat, rx, off, slot, hold, (lo, hi), st) in INST.items():
    if ONLY and name not in ONLY: continue
    files = {}; raw = []
    for f in sorted(glob.glob(os.path.join(BASE, pat))):
        b = os.path.basename(f)
        if rx is None: m = int(re.match(r'A_(\d+)_', b).group(1))
        else:
            g = re.search(rx, b)
            if not g: continue
            m = midi(g.group(1), off)
        raw.append((m, f))
    # 名前のオクターブ表記のずれを、中音域の素材の実際の高さから楽器ごとに1つ決める
    votes = []
    if name not in TRUST:
        for m, f in raw:
            if 45 <= m <= 84: votes.append(fixoct(m, load(f, st)) - m)
    shift = max(set(votes), key=votes.count) if votes else 0
    print(name, 'shift', shift, votes.count(shift), '/', len(votes))
    for m, f in raw:
        m += shift
        if lo <= m <= hi and m not in files: files[m] = f
    # 3半音おきくらいに間引く
    keys = sorted(files); pick = []
    for k in keys:
        if not pick or k - pick[-1] >= 3: pick.append(k)
    L = int(slot * SR); ch = 2 if st else 1
    buf = np.zeros((L * len(pick), ch), np.float32)
    for i, k in enumerate(pick):
        x = load(files[k], st)
        a = np.abs(x).max(axis=1); th = a.max() * .02; s0 = max(0, int(np.argmax(a > th)) - 64)
        x = x[s0:s0 + L - int(.03 * SR)].copy(); x /= max(1e-6, np.abs(x).max()); x *= .85
        f = int(.3 * SR); n = len(x)
        if n > f: x[n - f:] *= np.linspace(1, 0, f)[:, None]
        buf[i * L:i * L + n] = x
    raw = os.path.join(OUT, name + '.f32'); buf.tofile(raw)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(ch), '-i', raw, '-b:a', '112k' if st else '80k', os.path.join(OUT, name + '.mp3')], check=True); os.remove(raw)
    json.dump({'notes': pick, 'slot': slot, 'hold': hold, 'drum': False}, open(os.path.join(OUT, name + '.json'), 'w'))
    print(name, pick, os.path.getsize(os.path.join(OUT, name + '.mp3')))
