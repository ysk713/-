"""ずんだもんの歌声（VOICEVOX 歌唱）を行ごとに作る。
使い方: python sing.py jobs.json outdir
jobs: [{"id":..., "notes":[[midi or null, frames, "ア"],...]}]"""
import json, sys, os, glob, subprocess, time, math
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
from voicevox_core import Score, Note
import pyopenjtalk
ort_lib = os.environ['VV_ORT']  # libvoicevox_onnxruntime.so のパス
dic = (pyopenjtalk.OPEN_JTALK_DICT_DIR.decode() if hasattr(pyopenjtalk, 'OPEN_JTALK_DICT_DIR') else os.path.join(os.path.dirname(pyopenjtalk.__file__), 'dictionary'))
syn = Synthesizer(Onnxruntime.load_once(filename=ort_lib), OpenJtalk(dic), cpu_num_threads=int(os.environ.get('TH','4')))
with VoiceModelFile.open(os.environ['VV_SING_VVM']) as m: syn.load_voice_model(m)  # s0.vvm（歌い方）
# s0.vvm に歌い方（波音リツ 6000）と声（ずんだもん 3003・青山龍星 3081）が入っている
TEACH, SING = 6000, 3068  # 歌い方は波音リツ、声は あいえるたん。2026-12-05 に No.7（3029、非商用のみ）から変えた（有料で売るため）
jobs = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
import io, wave
import numpy as np

def jump_run(wav):
    """できた声で、高さが前後より大きく跳ねている（裏返り）いちばん長い続きのフレーム数（10ms単位）"""
    w = wave.open(io.BytesIO(wav)); sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    N, H = int(sr * 0.04), int(sr * 0.01); lo, hi = sr // 900, sr // 70; f = []
    for k in range(0, len(x) - N, H):
        s = x[k:k + N]
        if np.sqrt((s * s).mean()) < 500: f.append(0); continue
        s = s - s.mean(); c = np.correlate(s, s, 'full')[N - 1:]
        m = lo + int(np.argmax(c[lo:hi])); f.append(sr / m if c[m] > 0.45 * c[0] else 0)
    v = [(k, a) for k, a in enumerate(f) if a > 0]; best = cur = 0; prev = -9
    for jx, (k, a) in enumerate(v):
        win = sorted(b for _, b in v[max(0, jx - 15):jx + 16]); med = win[len(win) // 2]
        if med * 1.7 < a < 900:
            cur = cur + 1 if k == prev + 1 else 1; prev = k; best = max(best, cur)
    return best

def synth(j, low=None):
    """楽譜どおりの高さに近いオクターブへ、お手本の声の高さを戻してから声にする。
    お手本（波音リツ）は低い音を出せず1〜2オクターブ上に跳ねることがあるため。
    low を指定すると、その高さより低い音は1オクターブ上で歌う（男性の声の一番低い音が裏返るとき）"""
    ks = [n[0] for n in j['notes']]
    male = j.get('sp') == 3081
    # 男性（青山龍星）：お手本（波音リツ）は低い音だと音程がふらつく。1オクターブ上で歌い方を作り、下の f0 の処理で高さだけ下げる（2026-12-06）
    up = 12 if male else 0
    sc = Score([Note(n[1], n[2] if n[0] is not None else '', key=(ks[x] + up if ks[x] is not None else None), id=str(x)) for x, n in enumerate(j['notes'])])
    q = syn.create_sing_frame_audio_query(sc, TEACH)
    q.volume_scale = 1.0
    f0 = list(q.f0); pos = 0; last = next(k for k in ks if k is not None)
    for ph in q.phonemes:
        k = ks[int(ph.note_id)] if ph.note_id is not None else None
        if k is None: k = last
        last = k
        if low is not None and k < low: k += 12
        t = 440 * 2 ** ((k - 69) / 12)
        for x in range(pos, pos + ph.frame_length):
            if f0[x] <= 0: continue
            while f0[x] > t * 1.414: f0[x] /= 2
            while f0[x] < t / 1.414: f0[x] *= 2
        # 音ごとの中心の高さを楽譜の音に寄せる（揺れは残す）。男性は 0.85、女性は TUNE で指定したときだけ（2026-12-06）
        tune = float(os.environ.get('TUNE', '0.85' if male else '0'))
        if tune and ph.frame_length > 3:
            seg = [x for x in range(pos, pos + ph.frame_length) if f0[x] > 0]
            if len(seg) > 3:
                med = sorted(math.log2(f0[x]) for x in seg)[len(seg) // 2]
                sh = (math.log2(t) - med) * tune
                for x in seg: f0[x] *= 2 ** sh
        pos += ph.frame_length
    q.f0 = f0
    return syn.frame_synthesis(q, j.get('sp', SING))

for i, j in enumerate(jobs):
    mp = os.path.join(out, j['id'] + '.mp3')
    if os.path.exists(mp): continue
    t = time.time()
    try:
      try: wav = synth(j)
      except Exception:
          # まれに推論に失敗する。頭の休みを2つに分ける（長さは同じ）と通る
          n0 = j['notes'][0]
          if n0[0] is not None or n0[1] < 2: raise
          j = dict(j, notes=[[None, n0[1] // 2, ''], [None, n0[1] - n0[1] // 2, '']] + j['notes'][1:])
          wav = synth(j)
      r = jump_run(wav)
      if r >= 4 and j.get('sp') != 3081:  # 男性（メッセージ）は1オクターブ上げると裏声に聞こえるので、上げない（2026-12-05）
          # まだ跳ねるときは、低い音を1オクターブ上げて作り直し、跳ねが少ないほうを使う
          for low in (52, 55):
              w2 = synth(j, low); r2 = jump_run(w2)
              if r2 < r: wav, r = w2, r2
              if r < 4: break
          print('  jump', j['id'], r, flush=True)
    except Exception as e:
      print('ERR', j['id'], e, flush=True); continue
    p = mp[:-4] + '.wav'; open(p, 'wb').write(wav)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',p,'-ac','1','-ar','24000','-b:a','48k',mp], check=True); os.remove(p)
    print(i+1, len(jobs), j['id'], round(time.time()-t,2), flush=True)
