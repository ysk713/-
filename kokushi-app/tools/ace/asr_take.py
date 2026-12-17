"""ace_song.py から呼ぶ：できた曲を6秒ずつ区切って Whisper で聞き取り、区切りごとの聞き取りを JSON で返す（2026-12-13）。
曲を丸ごと聞かせると前奏のあとを「音楽」と書いて飛ばし、歌詞の時刻（LRC）で区切ると時刻のずれで隣の行が混ざるため、決まった長さで区切る。
実行: ~/AIworkplace/tools-ext/whisper-env/bin/python asr_take.py 曲.mp3"""
import json, sys, subprocess
import numpy as np, mlx_whisper
src = sys.argv[1]
SR = 16000
pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
out = []
W = 6.0
for k in range(int(len(x) / SR // W) + 1):
    a = k * W; b = min(len(x) / SR, a + W)
    if b - a < 0.5: break
    r = mlx_whisper.transcribe(x[int(a * SR):int(b * SR)], path_or_hf_repo='mlx-community/whisper-large-v3-turbo',
                               language='ja', condition_on_previous_text=False, no_speech_threshold=None, verbose=None)
    out.append(r['text'])
print(json.dumps(out, ensure_ascii=False))
