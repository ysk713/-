"""歌い出し・歌い終わり・長い間奏を、歌詞の出やすさで測る（聞き取りの時刻は、前奏や間奏のところで大きくずれるため）。
窓の頭（終わり）を少しずつ動かし、その行の歌詞の出やすさが落ち始める所を、声の始まり（終わり）とする。0.25秒きざみ。
使い方: ev_voice.py 仕事.json 出す.json   仕事=[{name,file,lines,t}]"""
import sys,os,json,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,next(d for d in(os.path.dirname(HERE),os.path.dirname(os.path.dirname(HERE)))if os.path.exists(d+'/ace_song.py')))
from ev_line import load,C,S
SR=16000
def sc(x,a,b,h):
    if b-a<.3:return -99.
    return float((C.scores(C.enc(x[int(max(0,a)*SR):int(b*SR)]),[h])-C.scores(C.SIL,[h]))[0])
def start(x,lo,hi,h):   # lo〜hi のどこかで h を歌い、hi までに終わる。声の始まり
    g=[k for k in np.arange(lo,hi-.5,1.0)];v=[sc(x,k,hi,h) for k in g];top=max(v);i=max(i for i,y in enumerate(v) if y>=top-3)
    for k in np.arange(g[i]+.25,g[i]+1,.25):
        if sc(x,k,hi,h)>=top-3:i0=k
        else:break
        g[i]=i0
    return float(g[i]),round(top,1)
def stop(x,lo,hi,h):
    g=[k for k in np.arange(lo+1,hi+.01,1.0)];v=[sc(x,lo,k,h) for k in g];top=max(v);i=min(i for i,y in enumerate(v) if y>=top-3);b=g[i]
    for k in np.arange(g[i]-.75,g[i],.25):
        if sc(x,lo,k,h)>=top-3:b=k;break
    return float(b),round(top,1)
def one(j):
    x=load(j['file']);D=len(x)/SR;t=j['t'];H=[''.join(S.sing_text0(l['yomi'],l['text']).translate(S.K2H).split()) for l in j['lines']]
    hi=min(D,max(t[1],t[0]+3.5)+.3);o={'dur':round(D,2)};o['start'],o['start_top']=start(x,max(0,hi-29),hi,H[0]);o['end'],o['end_top']=stop(x,max(0,t[-1]-.4),min(D,t[-1]+12),H[-1]);G=[]
    for i,(p,q) in enumerate(zip(t,t[1:])):
        if q-p<=8.5:continue
        r=t[i+2] if i+2<len(t) else min(D,q+7);z,_=stop(x,max(0,p-.4),min(q+.5,p+15),H[i]);s,_=start(x,max(z-.5,r-28),r+.3,H[i+1]);G.append([z,s,i+1])
    o['gaps']=G
    if D-o['end']>9:   # 長い後奏：歌い終わりの1秒後から終わりまでを聞き取って、歌が残っていないかを見る（ここでも最後の数行の歌詞の出やすさを測る）
        import mlx_whisper
        a=o['end']+1;o['tail']=[]
        while a<D-2:
            z=x[int(a*SR):int(min(D,a+12)*SR)];r=mlx_whisper.transcribe(z,path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='ja',condition_on_previous_text=False,no_speech_threshold=None,fp16=False);e=C.enc(z);v=C.scores(e,H)-C.scores(C.SIL,H);k=int(np.argmax(v))
            o['tail'].append([round(a,1),r['text'][:80],round(float(np.mean([g['no_speech_prob'] for g in r['segments']] or [1])),2),round(float(v[k]),1),j['lines'][k]['text']]);a+=11
    return o
if __name__=='__main__':
    import mlx.core as mx;mx.set_cache_limit(256<<20);n=0   # 使い終わったメモリをため込まない（2026-12-31 メモリ不足の警告）。10曲ごとに道具を閉じて開き直す（7で終わる）
    out=json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else {}
    for j in json.load(open(sys.argv[1])):
        if j['name'] in out:continue
        out[j['name']]=one(j);json.dump(out,open(sys.argv[2]+'.tmp','w'),ensure_ascii=False);os.replace(sys.argv[2]+'.tmp',sys.argv[2]);print(j['name'],out[j['name']],flush=True)
        n+=1;mx.clear_cache()
        if n>=10:sys.exit(7)
