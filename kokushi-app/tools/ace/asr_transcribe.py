"""完成曲（kokushi-app/songs/*.m4a）を Whisper（mlx-whisper large-v3-turbo）で聞き取り、tools/ace/asr/<曲>.json に保存する（済みは飛ばす）。
歌い飛ばし・読み違いを探すため（2026-12-12）。聞き取りの結果は asr_check.py で歌詞と比べる。
実行: ~/AIworkplace/tools-ext/whisper-env/bin/python tools/ace/asr_transcribe.py [曲名…]（kokushi-app で）"""
import json, os, sys, time, mlx_whisper
HERE = os.path.dirname(os.path.abspath(__file__))
SONGS = os.path.join(HERE, '..', '..', 'songs'); OUT = os.path.join(HERE, 'asr')
os.makedirs(OUT, exist_ok=True)
names = sys.argv[1:] or sorted(f[:-4] for f in os.listdir(SONGS) if f.endswith('.m4a'))
for i, n in enumerate(names):
    out = os.path.join(OUT, n + '.json')
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(SONGS, n + '.m4a')): continue
    t = time.time()
    r = mlx_whisper.transcribe(os.path.join(SONGS, n + '.m4a'), path_or_hf_repo='mlx-community/whisper-large-v3-turbo',
                               language='ja', word_timestamps=True, condition_on_previous_text=False, verbose=None)
    segs = [{'s': round(s['start'], 2), 'e': round(s['end'], 2), 't': s['text'],
             'w': [[round(w['start'], 2), round(w['end'], 2), w['word']] for w in s.get('words', [])]} for s in r['segments']]
    json.dump({'text': r['text'], 'segs': segs}, open(out, 'w'), ensure_ascii=False)
    print(f'{i + 1}/{len(names)} {n} {time.time() - t:.0f}s', flush=True)
