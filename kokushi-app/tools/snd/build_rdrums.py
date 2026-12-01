"""本物のドラム（Virtuosity Drums, CC0）から、強弱3段階×交互打ちのドラム音のまとめファイル（snd/rdrum_*.mp3）を作る。
使い方: python build_rdrums.py <Virtuosity Drums の Samples フォルダ> <出力フォルダ(snd)>"""
import sys, os, json, subprocess, numpy as np
SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100; SLOT = 2.0
MICS = ['kickmic', 'snaremic', 'oh', 'room', 'mid']
# キット＝マイクの混ぜ方
KITS = {
 'std':   {'kickmic': .9, 'snaremic': .75, 'oh': .55, 'room': .35, 'mid': .2, 'comp': False},
 'power': {'kickmic': 1.0, 'snaremic': .9, 'oh': .45, 'room': .8, 'mid': .2, 'comp': True},
 'jazz':  {'kickmic': .45, 'snaremic': .35, 'oh': 1.0, 'room': .45, 'mid': .3, 'comp': False},
}
def F(folder, name): return (folder, name)
# GM番号: [(強弱0..2, [ファイル名(マイク名抜き) ...交互打ち])]
def rr4(base, vls): return [(i, [f'{base}_vl{v}_rr{r}' for r in (1, 2)]) for i, v in enumerate(vls)]
def lin(base, picks): return [(i, [f'{base}_vl{v}' for v in pair]) for i, pair in enumerate(picks)]
HITS = {
 36: ('kick', rr4('kick_snon', [1, 3, 4])),
 38: ('snare', lin('snare_center', [(9, 11), (21, 23), (33, 35)])),
 37: ('snare', lin('snare_crossstick', [(6, 7), (11, 12), (15, 16)])),
 39: ('snare', lin('snare_rimshot', [(4, 5), (8, 9), (11, 12)])),
 40: ('snare', lin('snare_offcenter', [(9, 11), (21, 23), (33, 35)])),
 42: ('hh', rr4('hh_closed', [1, 2, 4])),
 44: ('hh', rr4('hh_pedal', [1, 2, 3])),
 46: ('hh', rr4('hh_open', [1, 3, 4])),
 49: ('crash', rr4('crash_crash', [1, 2, 3])),
 51: ('ride', rr4('ride_ride', [1, 2, 3])),
 53: ('ride', rr4('ride_bell', [1, 2, 3])),
 48: ('htom', lin('htom_center', [(5, 6), (10, 11), (15, 16)])),
 41: ('ltom', lin('ltom_center', [(5, 6), (10, 11), (15, 16)])),
}
def load(path):
    r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)
def hit(folder, name, mix):
    acc = None
    for mic in MICS:
        p = os.path.join(SRC, mic, folder, f'{mic}_{name}.flac')
        if not os.path.exists(p) or not mix.get(mic): continue
        x = load(p) * mix[mic]
        if acc is None: acc = x
        else:
            n = max(len(acc), len(x)); a = np.zeros((n, 2), np.float32); a[:len(acc)] += acc; a[:len(x)] += x; acc = a
    return acc
for kit, mix in KITS.items():
    notes, vl, slots = [], [], []
    for gm, (folder, layers) in HITS.items():
        for v, names in layers:
            for nm in names:
                x = hit(folder, nm, mix)
                if x is None: print('missing', kit, nm); continue
                notes.append(gm); vl.append(v); slots.append(x)
    TG = [.5, .7, .89]  # 強弱ごとの音の大きさ（ピーク）
    L = int(SLOT * SR); buf = np.zeros((L * len(slots), 2), np.float32)
    for i, s in enumerate(slots):
        s = s[:L - int(.03 * SR)] / max(1e-6, np.abs(s).max()) * TG[vl[i]]
        f = int(.25 * SR); s = s.copy(); n = len(s)
        if n > f: s[n - f:] *= np.linspace(1, 0, f)[:, None]
        buf[i * L:i * L + n] = s
    raw = os.path.join(OUT, f'rdrum_{kit}.f32')
    buf.tofile(raw)
    af = ['acompressor=threshold=0.25:ratio=3:attack=5:release=80:makeup=1.6'] if mix['comp'] else []
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', raw] + (['-af', ','.join(af)] if af else []) + ['-b:a', '112k', os.path.join(OUT, f'rdrum_{kit}.mp3')]
    subprocess.run(cmd, check=True); os.remove(raw)
    json.dump({'notes': notes, 'vl': vl, 'slot': SLOT, 'hold': 1.0, 'drum': True}, open(os.path.join(OUT, f'rdrum_{kit}.json'), 'w'))
    print(kit, len(slots), os.path.getsize(os.path.join(OUT, f'rdrum_{kit}.mp3')))
