"""ace_beats.py で作った伴奏（raw/<genre>-<scale>-<take>/*.wav）から、アプリ用の4小節ループ（96 BPM ちょうど）を切り出す。
切り出し方は englishrap-project/tools/cut_loops.py と同じ（音の立ち上がりからテンポと1拍目を求め、抜けの無い16拍を選び、
継ぎ目をクロスフェードでつなぎ、BPM ちょうどの長さにそろえ、音量を約 -17 dBFS にそろえる）。
実行（ACE-Step の venv の python で。numpy / scipy / soundfile が要る）:
  ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python kokushi-app/tools/ace/ace_loops.py [--pick lofi-maj=2 ...]
出力: kokushi-app/snd/loops/<genre>-<scale>.m4a と loops.json（{genre:{maj:秒,min:秒}}）、
      試聴用に kokushi-app/tools/ace/loops-preview.m4a（ジャンルごとに2回ずつ。リポジトリには入れない）
"""
import os, sys, glob, json, subprocess, tempfile
import numpy as np
import soundfile as sf
from scipy.signal import resample, stft

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "snd", "loops")
sys.path.insert(0, HERE)
from ace_beats import GENRES, BPM

HOP = 0.01


def envelopes(x, sr):
    m = x.mean(axis=1)
    n = int(sr * HOP)
    f, t, Z = stft(m, sr, nperseg=2048, noverlap=2048 - n, boundary=None, padded=False)
    S = np.log1p(np.abs(Z) * 100)
    d = np.maximum(0, np.diff(S, axis=1))
    flux = d.sum(axis=0)
    low = d[f < 150].sum(axis=0)
    snare = d[(f > 1500) & (f < 6000)].sum(axis=0)
    # 音の高さの分布（クロマ）：和音が変わる所＝小節の頭を見つけるのに使う
    A = np.abs(Z); sel = (f > 60) & (f < 2000)
    pc = np.round(12 * np.log2(f[sel] / 440.0)).astype(int) % 12
    chroma = np.zeros((12, A.shape[1]))
    for k in range(12):
        chroma[k] = A[sel][pc == k].sum(axis=0)
    off = (2048 / 2) / sr          # フレームの中心
    return flux, low, snare, chroma, off


def at(env, off, times):
    idx = np.round((np.asarray(times) - off) / HOP).astype(int)
    ok = (idx >= 0) & (idx < len(env))
    v = np.zeros(len(idx)); v[ok] = env[idx[ok]]
    # ±20ms の最大（拍の位置の誤差を吸収）
    for d in (-2, -1, 1, 2):
        j = idx + d; ok = (j >= 0) & (j < len(env)); w = np.zeros(len(idx)); w[ok] = env[j[ok]]; v = np.maximum(v, w)
    return v


def analyze(path, bpm, genre):
    x, sr = sf.read(path, always_2d=True)
    dur = len(x) / sr
    flux, low, snare, chroma, off = envelopes(x, sr)
    flux = flux / (flux.max() + 1e-9)
    best = (-1, None, None)
    T0 = 60 / bpm
    for T in np.linspace(T0 * 0.97, T0 * 1.03, 61):         # テンポ（要求どおりかを確かめる）
        for ph in np.arange(0, T, 0.005):
            beats = np.arange(ph, dur - 0.05, T)
            s = at(flux, off, beats).mean()
            if s > best[0]:
                best = (s, T, ph)
    _, T, ph = best
    beats = np.arange(ph, dur - 0.05, T)
    lo = at(low, off, beats)
    score4 = [lo[k::4].mean() for k in range(4)]
    down = int(np.argmax(score4))
    if genre == "reggae":
        down = (down + 2) % 4                                   # キック（とリム）は3拍目
    else:
        # スネアは2・4拍目。残りの2つ（1・3拍目の候補）のうち、和音が変わる方を1拍目にする
        sn = at(snare, off, beats); sn4 = [sn[k::4].mean() for k in range(4)]
        pair = (1, 3) if sn4[0] + sn4[2] > sn4[1] + sn4[3] else (0, 2)
        fr = lambda t: min(chroma.shape[1] - 1, max(0, int(round((t - off) / HOP))))
        cb = np.array([chroma[:, fr(t):fr(t + T)].mean(axis=1) if fr(t + T) > fr(t) else np.zeros(12) for t in beats])
        cb /= np.linalg.norm(cb, axis=1, keepdims=True) + 1e-9
        nov = np.r_[0, 1 - (cb[1:] * cb[:-1]).sum(axis=1)]
        nv = [nov[k::4][1:].mean() for k in range(4)]
        down = max(pair, key=lambda k: (nv[k], score4[k]))
        print(f"    snare {np.round(sn4,1)} chroma変化 {np.round(nv,3)} low {np.round(score4,1)} → 1拍目 {down}")
    # 拍ごとの音量（抜けの検出）
    rms = np.array([np.sqrt(np.mean(x[int(b * sr):int((b + T) * sr)] ** 2) + 1e-12) for b in beats])
    med = np.median(rms)
    q = rms < med * 0.35                                         # 1拍だけ静かなのはブレイク（曲の一部）なので可
    bad = (rms < med * 0.12) | (q & (np.roll(q, 1) | np.roll(q, -1)))
    xf = int(0.06 * sr)
    cands = []
    for i in range(down, len(beats) - 16, 4):
        s0 = beats[i]
        if s0 < 0.2 or s0 + 16 * T + xf / sr + 0.05 > dur:
            continue
        if bad[i:i + 17].any():
            continue
        r = rms[i:i + 16]
        cands.append((float(r.min() / med), float(-np.std(np.log(r))), i))
    return dict(path=path, x=x, sr=sr, T=T, ph=ph, beats=beats, down=down, bad=int(bad.sum()), cands=cands,
                bpm_est=60 / T, dur=dur)


def make_loop(a, bpm):
    x, sr, T = a["x"], a["sr"], a["T"]
    c = max(a["cands"], key=lambda c: (c[1], c[0]))      # 抜けが無く、音量のむらが少ない区間
    s0 = int(round(a["beats"][c[2]] * sr))
    L = int(round(16 * T * sr)); X = int(0.06 * sr)
    seg = x[s0:s0 + L + X].copy()
    loop = seg[:L].copy()
    fi = np.sin(np.linspace(0, np.pi / 2, X))[:, None]; fo = np.cos(np.linspace(0, np.pi / 2, X))[:, None]
    loop[:X] = seg[:X] * fi + seg[L:L + X] * fo
    N = int(round(16 * 60 / bpm * sr))                             # BPM ちょうどの長さに（周期信号として FFT で伸縮）
    if N != L:
        loop = resample(loop, N, axis=0)
    rms = np.sqrt(np.mean(loop ** 2))
    loop *= 10 ** (-17 / 20) / rms                                 # 音量をそろえる（約 -17 dBFS RMS）
    pk = np.abs(loop).max()
    if pk > 0.95:
        loop *= 0.95 / pk
    return loop.astype(np.float32), c


def encode(y, sr, dst):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp = f.name
    sf.write(tmp, y, sr, subtype="PCM_16")
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", tmp, dst], check=True)
    os.unlink(tmp)


def main():
    picks = {}
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--pick":
            k, v = args[i + 1].split("="); picks[k] = int(v)
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "loops.json")
    loops = json.load(open(mp)) if os.path.exists(mp) else {}
    preview, psr = [], 44100
    for g in GENRES:
        for sc in ("maj", "min"):
            takes = []
            for d in sorted(glob.glob(os.path.join(RAW, f"{g}-{sc}-*"))):
                w = glob.glob(os.path.join(d, "*.wav"))
                if not w:
                    continue
                a = analyze(w[0], BPM, g); a["take"] = int(d.rsplit("-", 1)[1])
                takes.append(a)
                print(f"{g}-{sc}-{a['take']}: 推定 {a['bpm_est']:.1f} BPM, 抜け {a['bad']} 拍, 使える区間 {len(a['cands'])}", flush=True)
            if not takes:
                continue
            ok = [a for a in takes if a["cands"] and abs(a["bpm_est"] - BPM) < BPM * 0.04]
            if f"{g}-{sc}" in picks:
                ok = [a for a in takes if a["take"] == picks[f"{g}-{sc}"] and a["cands"]]
            if not ok:
                print(f"  → {g}-{sc}: 使えるループなし（テンポがずれている・音が抜けている）")
                continue
            a = max(ok, key=lambda a: max((c[1], c[0]) for c in a["cands"]))
            y, c = make_loop(a, BPM)
            encode(y, a["sr"], os.path.join(OUT, f"{g}-{sc}.m4a"))
            loops.setdefault(g, {})[sc] = round(len(y) / a["sr"], 4)
            print(f"  → {g}-{sc}: take {a['take']}（{a['beats'][c[2]]:.2f} 秒から）", flush=True)
            preview += [y, y, np.zeros((int(a["sr"] * 0.6), y.shape[1]), np.float32)]
            psr = a["sr"]
    if preview:
        encode(np.concatenate(preview), psr, os.path.join(HERE, "loops-preview.m4a"))
    json.dump(loops, open(mp, "w"), ensure_ascii=False, indent=1)
    print("loops.json:", loops)


if __name__ == "__main__":
    main()
