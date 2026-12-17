"""完成曲を1行ずつ切り出して Whisper で聞き取り、asr/lines/<曲>.json（行ごとの聞き取り）に保存する（2026-12-12）。
曲を丸ごと聞かせると、前奏のあとの歌を「音楽」とだけ書いて飛ばすことが多いが、行ごとに切ると聞き取れる。
実行: ~/AIworkplace/tools-ext/whisper-env/bin/python tools/ace/asr_lines.py [曲名…]（kokushi-app で）"""
import json, os, sys, time, subprocess
import numpy as np, mlx_whisper
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', '..')
OUT = os.path.join(HERE, 'asr', 'lines'); os.makedirs(OUT, exist_ok=True)
songs = json.load(open(os.path.join(APP, 'songs', 'songs.json'), encoding='utf-8'))['songs']
want = set(sys.argv[1:])
SR = 16000
for k, s in enumerate(songs):
    n = s['file'][:-4]
    if want and n not in want: continue
    out = os.path.join(OUT, n + '.json'); src = os.path.join(APP, 'songs', s['file'])
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(src): continue
    t = time.time()
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    L = s['lines']; res = []
    for i, l in enumerate(L):
        a = max(0, l[0] - 0.3); b = min(len(x) / SR, (L[i + 1][0] if i + 1 < len(L) else s['dur']) + 0.3)
        r = mlx_whisper.transcribe(x[int(a * SR):int(b * SR)], path_or_hf_repo='mlx-community/whisper-large-v3-turbo',
                                   language='ja', condition_on_previous_text=False, no_speech_threshold=None, verbose=None)
        res.append(r['text'])
    json.dump(res, open(out, 'w'), ensure_ascii=False)
    print(f'{k + 1}/{len(songs)} {n} {time.time() - t:.0f}s', flush=True)
