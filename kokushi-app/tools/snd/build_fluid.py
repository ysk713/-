"""FluidR3 GM（midi-js-soundfonts で書き出し済みの音、CC BY 3.0）から、アプリ用の音のまとめファイルを作る。
本物の楽器の録音（build_real.py）を使っていない楽器だけを置き換える。
使い方: python build_fluid.py <midi-js-soundfonts/FluidR3_GM> <snd フォルダ>"""
import sys, os, json, subprocess, numpy as np
SRC, OUT = sys.argv[1], sys.argv[2]; SR = 44100
MAP = {'distguitar': 'distortion_guitar', 'synth': 'lead_2_sawtooth', 'pad': 'pad_2_warm', 'choir': 'choir_aahs', 'oohs': 'voice_oohs',
       'shamisen': 'shamisen', 'koto': 'koto', 'shakuhachi': 'shakuhachi', 'steeldrum': 'steel_drums', 'taiko': 'taiko_drum', 'banjo': 'banjo',
       'clavinet': 'clavinet', 'accordion': 'accordion', 'harmonica': 'harmonica', 'vibraphone': 'vibraphone', 'harpsichord': 'harpsichord',
       'bass_slap': 'slap_bass_1', 'bass_synth': 'synth_bass_1'}
NAMES = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
fn = lambda m: f"{NAMES[m % 12]}{m // 12 - 1}.mp3"
meta = json.load(open(os.path.join(OUT, 'meta.json')))
for app, gm in MAP.items():
    info = meta['instruments'].get(app)
    if not info: continue
    notes = [m for m in info['notes'] if os.path.exists(os.path.join(SRC, gm + '-mp3', fn(m)))]
    L = int(info['slot'] * SR); buf = np.zeros(L * len(notes), np.float32)
    for i, m in enumerate(notes):
        r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', os.path.join(SRC, gm + '-mp3', fn(m)), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True)
        x = np.frombuffer(r.stdout, np.float32).copy()
        a = np.abs(x); s0 = max(0, int(np.argmax(a > a.max() * .02)) - 64); x = x[s0:s0 + L - int(.03 * SR)]
        x /= max(1e-6, np.abs(x).max()); x *= .85; f = int(.3 * SR); n = len(x)
        if n > f: x[n - f:] *= np.linspace(1, 0, f)
        buf[i * L:i * L + n] = x
    raw = os.path.join(OUT, app + '.f32'); buf.tofile(raw)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', raw, '-b:a', '96k', os.path.join(OUT, app + '.mp3')], check=True); os.remove(raw)
    info['notes'] = notes; print(app, gm, len(notes))
json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
