"""完成曲の全部の字が、ほかの音に化けて（または抜けて）いないかを、音の近さで測る（2026-12-30）。ラップで予備試験の ha_wa.py・head_check.py・mora_check.py を国試のデータの形に合わせて1つにしたもの。音は出さない。
行ごとに「歌詞どおりの文」と「1字だけ変えた文」を Whisper に渡し、どちらが音に合うかを比べる（無音のときの差を引く）。値が低いほど化けている。目安は -3 以下。
実行: ~/AIworkplace/tools-ext/whisper-env/bin/python tools/ace/mora_check.py 出力.json 曲名…（例 01_15）
MORA_APP で別の場所の songs/ と tools/ace/songs-raw/ を見る。出力は {曲名: [[値, 行, 語, 化けた形, 語頭か], …]}（出力に済みの曲は飛ばす）"""
import json, os, re, subprocess, sys, time
import numpy as np, mlx.core as mx, mlx.nn as nn
from mlx_whisper.load_models import load_model
from mlx_whisper.audio import log_mel_spectrogram, pad_or_trim
from mlx_whisper.tokenizer import get_tokenizer
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ace_song as S
APP = os.environ.get("MORA_APP") or os.path.dirname(os.path.dirname(HERE))
mx.set_cache_limit(200 << 20)
M = load_model("mlx-community/whisper-large-v3-turbo")
tk = get_tokenizer(M.is_multilingual, num_languages=M.num_languages, language="ja", task="transcribe"); SOT = list(tk.sot_sequence_including_notimestamps)


def enc(x):
    e = M.embed_audio(pad_or_trim(log_mel_spectrogram(x, n_mels=M.dims.n_mels, padding=480000), 3000, axis=-2).astype(mx.float16)[None]); mx.eval(e); return e


SIL = enc(np.zeros(16000, np.float32))
R = {"あ": "あいうえお", "か": "かきくけこ", "が": "がぎぐげご", "さ": "さしすせそ", "ざ": "ざじずぜぞ", "た": "たちつてと", "だ": "だでど", "な": "なにぬねの", "は": "はひふへほ",
     "ば": "ばびぶべぼ", "ま": "まみむめも", "や": "やゆよ", "ら": "らりるれろ", "わ": "わ"}
V = {c: {"だ": "a", "で": "e", "ど": "o", "や": "a", "ゆ": "u", "よ": "o"}.get(c) or "aiueo"[s.index(c)] for s in R.values() for c in s}
ROW = {c: r for r, s in R.items() for c in s}
alts = lambda c: [d for d in V if d != c and (V[d] == V[c] or ROW[d] == ROW[c])]


def scores(e, ts):
    qs = [tk.encode(t) for t in ts]; o = []
    for s in range(0, len(qs), 48):
        q = qs[s:s + 48]; L = max(map(len, q)); a = mx.array([SOT + x + [tk.eot] * (L - len(x)) for x in q])
        lp = nn.log_softmax(M.logits(a, mx.broadcast_to(e, (len(q),) + e.shape[1:])).astype(mx.float32), axis=-1); n = len(SOT)
        g = np.array(mx.take_along_axis(lp[:, n - 1:n - 1 + L], mx.array([x + [0] * (L - len(x)) for x in q])[:, :, None], axis=2)[:, :, 0])
        o += [float(g[i, :len(x)].sum()) for i, x in enumerate(q)]
    return np.array(o)


def drops(x, a, b, h):
    """続いた語がまるごと抜けていないか（2026-12-30 利用者の指摘「乳首は T4 が読みを飛ばしてる」は -9.8 だった）"""
    w = h.translate(S.K2H).split(); ts = ["".join(w)]; ix = []
    for p in range(len(w)):
        for q in range(p + 1, len(w) + 1):
            if q - p < len(w):
                ts.append("".join(w[:p] + w[q:])); ix.append((p, q))
    if not ix:
        return []
    s = scores(enc(x[int(max(0, a) * 16000):int(b * 16000)]), ts) - scores(SIL, ts)
    v, (p, q) = min(zip((float(s[0] - z) for z in s[1:]), ix))
    return [[round(v, 1), " ".join(w[p:q]), "[語の抜け]", p == 0]]


W = {"ふしぎ": ["ふしご", "ふしげ", "ふし"], "えいえん": ["えんのいえ", "ええん", "いえん", "えん"], "しぜん": ["しぎょん", "しぎん", "しきん", "しえん"], "しぎ": ["しご", "しげ", "し", "しじ"],
     "まったく": ["ぶたく", "ばっちゃく", "くったく", "あったく"], "むらさき": ["みらさき", "れらさき", "うらさき"], "むす": ["れす", "ぬす", "うす"], "よる": ["いぇる", "える"], "よい": ["いぇい", "えい"]}


def kobun(x, t, i, y, text):
    """古文の miss_check.py・sound_check.py と同じ見方のうち、line・drops に無い分（2026-12-31）。
    1語だけ抜いた文との比べを、ひらがなの文と漢字の文の両方で（漢字の文の方だけに出る抜けがある）。W：2字以上が崩れる語。
    値は -3 以下が疑いになるようにそろえる：抜けは「差が0未満」、語の崩れは「差が-1.5未満」。[弱い] は参考（数えない）"""
    a = t[i] - (3 if i == 0 else .9); b = t[i + 1] + .3 if i + 1 < len(t) else min(len(x) / 16000, t[i] + 8)
    e = enc(x[int(max(0, a) * 16000):int(b * 16000)]); out = []; hs = re.sub("[ 　]+", " ", y.translate(S.K2H)).strip()
    for f, form in enumerate((hs, re.sub("（[^）]*）|[【】「」・]", "", text))):
        w = form.split()
        if len(w) < 2:
            continue
        c = ["".join(w)] + ["".join(w[:k] + w[k + 1:]) for k in range(len(w))]; s = scores(e, c) - scores(SIL, c)
        for k, ww in enumerate(w):
            d = float(s[0] - s[k + 1]); n = ("ひらがなの文", "漢字の文")[f]
            if d < 0:
                out.append([round(d - 3, 1), ww, f"[語の抜け・{n}]", k == 0])
            elif d < (8, 3)[f]:
                out.append([0, ww, f"[弱い・{n} {d:+.1f}]", k == 0])
    g = hs.replace(" ", ""); heads = {len("".join(hs.split()[:k])) for k in range(len(hs.split()))}
    for w, al in W.items():
        for m in re.finditer(w, g):
            if w in ("むす", "よる", "よい") and m.start() not in heads or w == "しぎ" and g[:m.start()].endswith("ふ"):
                continue
            c = [g] + [g[:m.start()] + z + g[m.end():] for z in al]; s = scores(e, c) - scores(SIL, c); k = int(np.argmax(s[1:])); d = float(s[0] - s[k + 1])
            if d < -1.5:
                out.append([round(d - 1.5, 1), w, "[" + al[k] + "]", m.start() in heads])
    return out


def line(x, a, b, h):
    h = re.sub("[ 　]+", " ", h.translate(S.K2H)).strip(); c = lambda s: s.replace(" ", ""); ts = [c(h)]; ix = []
    for p, ch in enumerate(h):
        if ch not in V:
            continue
        head = p == 0 or h[p - 1] == " "; last = p + 1 == len(h) or h[p + 1] == " "; pv = V.get(h[p - 1]) if p else None
        for d in alts(ch) + [""]:
            if (last and ch in "わおえ" and d and d in "はほへ") or (d == "" and ch in "うい" and not head):
                continue
            if d and ((d in "おう" and pv == "o" and ch in "うお") or (d in "えい" and pv == "e" and ch in "いえ")):
                continue
            ts.append(c(h[:p] + d + h[p + 1:])); ix.append((p, d))
    if not ix:
        return []
    s = scores(enc(x[int(max(0, a) * 16000):int(b * 16000)]), ts) - scores(SIL, ts); best = {}
    for (p, d), v in zip(ix, s[1:]):
        z = float(s[0] - v)
        if p not in best or z < best[p][0]:
            best[p] = (z, d)
    out = []
    for m in re.finditer("[^ ]+", h):
        q = [(best[p][0], p, best[p][1]) for p in range(m.start(), m.end()) if p in best]
        if q:
            v, p, d = min(q); out.append([round(v, 1), m.group(), h[m.start():p] + "[" + (d or "抜") + "]" + h[p + 1:m.end()], p == m.start()])
    return out


if __name__ == "__main__":
    out = sys.argv[1]; res = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
    raw = json.load(open(os.path.join(APP, "tools/ace/songs-raw/songs.json"), encoding="utf-8"))
    app = {s["file"][:-4]: s for s in json.load(open(os.path.join(APP, "songs/songs.json"), encoding="utf-8"))["songs"]}
    for n in sys.argv[2:]:
        if n in res:
            continue
        t = time.time(); s = app[n]; r = raw.get(f"{s['sub']}#{s['take']}") or raw[s["sub"]]; mk = [l[0] for l in s["lines"]]; o = []
        x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(APP, "songs", n + ".m4a"), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout, np.float32)
        for i, l in enumerate(r["lines"]):
            a, b, h = mk[i] - .3, mk[i + 1] + .2 if i + 1 < len(mk) else mk[i] + 7.5, S.sing_text0(l["yomi"], l["text"])
            o += [[q[0], i + 1] + q[1:] for q in line(x, a, b, h) + drops(x, a, b, h) + kobun(x, mk, i, h, l["text"])]
        res[n] = sorted(o); json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False)
        bad = [q for q in res[n] if q[0] <= -3]
        print(n, "語", len(o), "-3以下", len(bad), "行", len({q[1] for q in bad}), "/", len(mk), f"{time.time() - t:.0f}秒", bad[:8], flush=True)
