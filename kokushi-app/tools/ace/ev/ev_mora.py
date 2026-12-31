"""全部の行：1字ずつの化け・続いた語の抜け・1語の抜け（ひらがなと漢字の文）・2字以上の崩れ（ここまで mora_check.py と同じ）、歌い直し（参考）、行だけの聞き取り、曲の終わりの切れ"""
from ev_common import *
import subprocess,time,re,numpy as np,mora_check as C,mlx_whisper;S=C.S
for f in takes():
    b=f[:-4];t0=time.time()
    if os.path.exists(b+'.ev.json'):continue
    L=lines(b);y=json.load(open(b+'.sync.json'));t=y['t'];x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True,check=True).stdout,np.float32);o=[]
    for i,l in enumerate(L):
        a,e,h=t[i]-.3,t[i+1]+.2 if i+1<len(t) else min(len(x)/16000,t[i]+7.5),S.sing_text0(l['yomi'],l['text']);z=x[int(max(0,a)*16000):int(e*16000)];w=h.translate(S.K2H).split()
        V=[''.join(w)]+[''.join(w[:q+1]+w[q:]) for q in range(len(w))];s=C.scores(C.enc(z),V)-C.scores(C.SIL,V);ag=min((round(float(s[0]-v),1),k) for v,k in zip(s[1:],w))
        hr=mlx_whisper.transcribe(z,path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='ja',condition_on_previous_text=False,no_speech_threshold=None)['text']
        q=sorted(C.line(x,a,e,h)+C.drops(x,a,e,h)+C.kobun(x,t,i,h,l['text']))
        o.append({'n':i+1,'text':l['text'],'t':t[i],'bad':[v for v in q if v[0]<=-3][:4],'min':q[0] if q else None,'weak':[v[1:3] for v in q if '弱い' in v[2]],'again':ag,'heard':hr[:60]})
    r=[float(np.sqrt((x[max(0,len(x)-int((k+1)*8000)):len(x)-int(k*8000)]**2).mean())) for k in range(12)]
    json.dump({'lines':o,'dur':y['dur'],'last':t[-1],'synced':y.get('synced',True),'tail':[round(v,3) for v in r[::-1]]},open(b+'.ev.json','w'),ensure_ascii=False,indent=1);print(os.path.basename(b),f'{time.time()-t0:.0f}秒',flush=True)
