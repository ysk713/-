"""前奏・間奏・後奏を10秒以内にする（2026-12-31 利用者「前奏後奏は長くても10秒にすること。間奏も。」）
・前奏が10秒を超える：歌い出しの約6秒前から始め、頭0.4秒を小さい音から入れる
・間奏が10秒を超える：小節の倍数で抜く。抜く長さは、前後の音がいちばんよく重なる所を波形で探し、つなぎ目を0.08秒重ねる
・後奏が10秒を超える：歌い終わりの8秒後で切り、最後の2.5秒で音を小さくする
cut(元の音, 出す音, voice, bpm) → 時刻の移し方 m(t) と、したこと。voice={'start':歌い出し,'end':歌い終わり,'gaps':[[声の終わり,次の声の始まり],…]}（元の秒）。元の音は変えない"""
import subprocess,numpy as np,json,sys
SR=48000;LIM=10.0
def load(p):return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True,check=True).stdout,np.float32).reshape(-1,2).copy()
def save(p,x):subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ac','2','-ar',str(SR),'-i','-']+(['-b:a','320k'] if p.endswith('.mp3') else [])+[p],input=x.astype(np.float32).tobytes(),check=True)
def env(x):   # 0.01秒ごとの、低・中・高の強さの立ち上がり
    m=x.mean(1);h=SR//100;n=len(m)//h;F=np.abs(np.fft.rfft(m[:n*h].reshape(n,h)*np.hanning(h),axis=1));f=np.fft.rfftfreq(h,1/SR);e=np.log1p(20*np.stack([F[:,(f>=a)&(f<b)].mean(1) for a,b in((0,250),(250,2000),(2000,12000))],1));d=np.diff(e,axis=0,prepend=e[:1]);return np.concatenate([e-e.mean(0),2*np.maximum(d,0)],1)
def sim(a,b):
    a,b=a-a.mean(0),b-b.mean(0);return float((a*b).sum()/(np.sqrt((a*a).sum()*(b*b).sum())+1e-9))
def splice(x,z,q,bpm):   # z 声の終わり、q 次の声。残す間奏が4〜9秒になる小節数で、いちばん自然な所を選ぶ
    E=env(x);bar=240/bpm;best=None
    for n in range(1,int((q-z)/bar)+1):
        left=(q-z)-n*bar
        if not 3.5<=left<=9:continue
        for a in np.arange(z+1.2,q-n*bar-1.2,bar/8):
            for L in np.arange(n*bar-.12,n*bar+.121,.01):
                i,j,w=int(a*100),int((a+L)*100),100
                s=sim(E[i-w:i+w],E[j-w:j+w])
                if best is None or s>best[0]:best=(s,float(a),float(L))
    if not best:raise SystemExit(f'間奏 {z}-{q} を縮められない')
    s,a,L=best;i=int(a*SR);c=int(.02*SR);k=int(.08*SR)   # 波形で最後の合わせ
    r=x[i:i+k].mean(1);js=range(int((a+L)*SR)-c,int((a+L)*SR)+c,8);j=max(js,key=lambda j:float((r*x[j:j+k].mean(1)).sum()/(np.linalg.norm(x[j:j+k].mean(1))+1e-6)))
    return i,j,k,s
def cut(src,dst,v,bpm):
    x=load(src);D=len(x)/SR;did=[];seg=[];pos=0
    a=max(0,v['start']-6) if v['start']>LIM else 0
    b=min(D,v['end']+8) if D-v['end']>LIM else D
    if a:did.append(['前奏',round(v['start'],1),round(v['start']-a,1)])
    J=[]
    for z,q in v.get('gaps',[]):
        if q-z>LIM:i,j,k,s=splice(x,z,q,bpm);J.append((i,j,k));did.append(['間奏',round(q-z,1),round(q-z-(j-i)/SR,1),f'つなぎ目 {i/SR:.2f}秒、合い方 {s:.2f}'])
    if b<D:did.append(['後奏',round(D-v['end'],1),round(b-v['end'],1)])
    if not did:return (lambda t:t),did
    A,B=int(a*SR),int(b*SR);y=x[A:J[0][0]] if J else x[A:B]
    for n,(i,j,k) in enumerate(J):
        e=J[n+1][0] if n+1<len(J) else B;r=np.linspace(0,1,k)[:,None];mix=x[i:i+k]*np.cos(r*np.pi/2)+x[j:j+k]*np.sin(r*np.pi/2)
        if sim(x[i:i+k],x[j:j+k])>.6:mix=x[i:i+k]*(1-r)+x[j:j+k]*r   # よく似た波形なら、足して大きくならない重ね方
        y=np.concatenate([y,mix,x[j+k:e]])
    y=y.copy()
    if a:n=int(.4*SR);y[:n]*=(np.linspace(0,1,n)**2)[:,None]
    if b<D:n=int(2.5*SR);y[-n:]*=(np.cos(np.linspace(0,np.pi/2,n))**1.5)[:,None]
    save(dst,y);T=[(i/SR,(j-i)/SR) for i,j,_ in J]
    return (lambda t:round(max(0,t-a-sum(L for i,L in T if t>i)),2)),did
def joins(src,m,v,dst):   # つなぎ目の音の段差：つなぎ目の0.02秒の跳びが、まわり2秒のふつうの跳びの何倍か
    y=load(dst).mean(1);o=[]
    for z,q in v.get('gaps',[]):
        if q-z>LIM:
            t0,t1=int((m(z))*SR),int(m(q)*SR);d=np.abs(np.diff(y[t0:t1]));o.append(round(float(d.max()/(np.percentile(d,99.9)+1e-9)),2))
    return o
