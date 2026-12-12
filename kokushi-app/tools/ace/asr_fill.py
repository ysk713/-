"""asr_transcribe.py の聞き取りで、歌詞のある時間なのに1語も聞き取れていない所（Whisper が前奏のあとの歌を「声なし」と
判断して飛ばすことがある）だけを、区間を指定して聞き取り直し、asr/<曲>.json に足す（2026-12-12）。
実行: ~/AIworkplace/tools-ext/whisper-env/bin/python tools/ace/asr_fill.py"""
import json, os, time, mlx_whisper
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', '..')
songs = json.load(open(os.path.join(APP, 'songs', 'songs.json'), encoding='utf-8'))['songs']
for s in songs:
    n = s['file'][:-4]; f = os.path.join(HERE, 'asr', n + '.json')
    if not os.path.exists(f): continue
    a = json.load(open(f, encoding='utf-8'))
    if a.get('filled'): continue
    words = [w for sg in a['segs'] for w in sg['w']]
    L = s['lines']; spans = []
    for i, l in enumerate(L):
        t0 = l[0]; t1 = L[i + 1][0] if i + 1 < len(L) else s['dur']
        if any(t0 - 0.4 <= (w[0] + w[1]) / 2 < t1 + 0.4 for w in words): continue
        if spans and abs(spans[-1][1] - t0) < 0.01: spans[-1][1] = t1
        else: spans.append([t0, t1])
    t = time.time(); add = 0
    for s0, s1 in spans:
        r = mlx_whisper.transcribe(os.path.join(APP, 'songs', s['file']), path_or_hf_repo='mlx-community/whisper-large-v3-turbo',
                                   language='ja', word_timestamps=True, condition_on_previous_text=False, verbose=None,
                                   no_speech_threshold=None, clip_timestamps=[max(0, s0 - 0.5), min(s['dur'], s1 + 0.5)])
        for sg in r['segments']:
            a['segs'].append({'s': round(sg['start'], 2), 'e': round(sg['end'], 2), 't': sg['text'], 'fill': 1,
                              'w': [[round(w['start'], 2), round(w['end'], 2), w['word']] for w in sg.get('words', [])]})
            add += 1
    a['filled'] = True
    json.dump(a, open(f, 'w'), ensure_ascii=False)
    if spans: print(n, '聞き直し', len(spans), '区間', add, '段', f'{time.time() - t:.0f}s', flush=True)
