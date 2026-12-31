"""1行の検査と、曲の終わりの音量（ev_mora.py と ev_fast.py が使う）"""
import sys,subprocess,numpy as np,mora_check as C,mlx_whisper;S=C.S
from mlx_whisper.transcribe import ModelHolder as _H;_H.model,_H.model_path=C.M,'mlx-community/whisper-large-v3-turbo'   # 同じ模型を2つ読み込まない（約1.6GB の節約）
C.mx.set_cache_limit(256<<20)
load=lambda f:np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True,check=True).stdout,np.float32)
def one(x,t,i,l):
    a,e,h=t[i]-.3,t[i+1]+.2 if i+1<len(t) else min(len(x)/16000,t[i]+7.5),S.sing_text0(l['yomi'],l['text']);z=x[int(max(0,a)*16000):int(e*16000)];w=h.translate(S.K2H).split()
    V=[''.join(w)]+[''.join(w[:q+1]+w[q:]) for q in range(len(w))];s=C.scores(C.enc(z),V)-C.scores(C.SIL,V);ag=min((round(float(s[0]-v),1),k) for v,k in zip(s[1:],w))
    hr=mlx_whisper.transcribe(z,path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='ja',condition_on_previous_text=False,no_speech_threshold=None,fp16=False)['text']
    q=sorted(C.line(x,a,e,h)+C.drops(x,a,e,h)+C.kobun(x,t,i,h,l['text']))
    return {'n':i+1,'text':l['text'],'t':t[i],'bad':[v for v in q if v[0]<=-3][:4],'min':q[0] if q else None,'weak':[v[1:3] for v in q if '弱い' in v[2]],'again':ag,'heard':hr[:60]}
def tail(x):return [round(v,3) for v in [float(np.sqrt((x[max(0,len(x)-int((k+1)*8000)):len(x)-int(k*8000)]**2).mean())) for k in range(12)][::-1]]
