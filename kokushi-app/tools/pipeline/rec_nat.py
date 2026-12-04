import os
"""話し声（ラップ）を読みを直した行だけ録り直す。アプリの録音キットと同じ設定（rap2: 速さ1.15・抑揚1.4）"""
import json, sys, os, subprocess
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
import pyopenjtalk
ort = os.environ['VV_ORT']
syn = Synthesizer(Onnxruntime.load_once(filename=ort), OpenJtalk((pyopenjtalk.OPEN_JTALK_DICT_DIR.decode() if hasattr(pyopenjtalk, 'OPEN_JTALK_DICT_DIR') else os.path.join(os.path.dirname(pyopenjtalk.__file__), 'dictionary'))), cpu_num_threads=int(os.environ.get('TH', '4')))
for f in ('0.vvm', '15.vvm'):
    with VoiceModelFile.open(os.environ.get('VV_VVM_DIR','voicevox_vvm/vvms')+'/' + f) as m: syn.load_voice_model(m)
SP = 3
clips = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
for i, c in enumerate(clips):
    mp = os.path.join(out, c['id'] + '.mp3')
    if os.path.exists(mp): continue
    sp = 81 if c.get('m') else SP
    q = syn.create_audio_query(c.get('text') or c['speech'], sp)
    q.speed_scale = 1.12; q.intonation_scale = 1.2; q.pre_phoneme_length = 0.03; q.post_phoneme_length = 0.08
    w = mp[:-4] + '.wav'; open(w, 'wb').write(syn.synthesis(q, sp))
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',w,'-af','loudnorm=I=-16:TP=-1.5:LRA=11','-ar','24000','-ac','1','-b:a','64k',mp], check=True); os.remove(w)
    print(i + 1, len(clips), c['id'], flush=True)
