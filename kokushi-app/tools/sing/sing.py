"""ずんだもんの歌声（VOICEVOX 歌唱）を行ごとに作る。
使い方: python sing.py jobs.json outdir
jobs: [{"id":..., "notes":[[midi or null, frames, "ア"],...]}]"""
import json, sys, os, glob, subprocess, time
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
from voicevox_core import Score, Note
import onnxruntime, pyopenjtalk
ort_lib = os.environ['VV_ORT']  # libvoicevox_onnxruntime.so のパス
dic = os.path.join(os.path.dirname(pyopenjtalk.__file__), 'dictionary')
syn = Synthesizer(Onnxruntime.load_once(filename=ort_lib), OpenJtalk(dic), cpu_num_threads=int(os.environ.get('TH','4')))
with VoiceModelFile.open(os.environ['VV_SING_VVM']) as m:  # s0.vvm のパス syn.load_voice_model(m)
TEACH, SING = 6000, 3003
jobs = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
for i, j in enumerate(jobs):
    mp = os.path.join(out, j['id'] + '.mp3')
    if os.path.exists(mp): continue
    t = time.time()
    try:
      sc = Score([Note(n[1], n[2] if n[0] is not None else '', key=n[0]) for n in j['notes']])
      q = syn.create_sing_frame_audio_query(sc, TEACH)
      q.volume_scale = 1.0
      # 声が裏返る（高さが一瞬1オクターブ近く跳ねる）ところを、前後の高さに合わせて戻す
      f0 = list(q.f0); n = len(f0); fixed = 0
      for i in range(n):
          if f0[i] <= 0: continue
          win = sorted(v for v in f0[max(0, i - 12):i + 13] if v > 0)
          med = win[len(win) // 2]
          if f0[i] > med * 1.45: f0[i] /= 2; fixed += 1
          elif f0[i] < med / 1.45: f0[i] *= 2; fixed += 1
      q.f0 = f0
      if fixed: print('  fixed', j['id'], fixed, flush=True)
      wav = syn.frame_synthesis(q, j.get('sp', SING))
    except Exception as e:
      print('ERR', j['id'], e, flush=True); continue
    p = mp[:-4] + '.wav'; open(p, 'wb').write(wav)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',p,'-ac','1','-ar','24000','-b:a','48k',mp], check=True); os.remove(p)
    print(i+1, len(jobs), j['id'], round(time.time()-t,2), flush=True)
