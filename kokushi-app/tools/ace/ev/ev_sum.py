"""テイクごとの点と、渡し方（今／古文式）ごとのまとめ。点＝疑いの行の数＋大きさ/10＋（必ず見る言葉の行が疑いなら +3）＋（最後の行が終わり3秒以内に始まる・時刻が合わせられない なら +10）。少ないほどよい"""
from ev_common import *
import statistics as st
W=[w for w in os.environ.get('EV_WORDS','').split(',') if w];R={}
for f in takes():
    b=f[:-4];n=os.path.basename(b)
    if not os.path.exists(b+'.ev.json'):continue
    e=json.load(open(b+'.ev.json'));L=e['lines'];bad=[l for l in L if l['bad']];pen=sum(min(-l['bad'][0][0],15) for l in bad);key=[l['n'] for l in bad if any(w in l['text'] for w in W)];late=e['dur']-e['last']<3 or not e['synced']
    j=json.load(open(b+'.json')) if os.path.exists(b+'.json') else {};R[n]={'sing':j.get('sing','前の版' if n=='t0' and OLD else '?'),'bad':len(bad),'pen':round(pen,1),'key':key,'late':late,'score':round(len(bad)+pen/10+3*len(key)+10*late,1),'lines':[l['n'] for l in bad]}
    print('##',KEY,n,R[n],'最後の行から終わり',round(e['dur']-e['last'],1),'終わりの音量',e['tail'][-6:])
    print('    ','疑い',[(l['n'],l['text'],*l['bad'][0][:3]) for l in bad]);print('    ','（参考）歌い直し',[(l['n'],*l['again']) for l in L if l['again'][0]<=-10],'弱い語のある行',[l['n'] for l in L if l['weak']])
    for l in L:
        if any(w in l['text'] for w in W):print('     必ず見る',l['n'],l['text'],l['min'],'|',l['heard'])
new={k:v for k,v in R.items() if not(k=='t0' and OLD)};best=min(new,key=lambda k:new[k]['score']) if new else None
by={s:{'本数':len(v),'平均の点':round(st.mean(v),1),'一番よい点':min(v)} for s in {r['sing'] for r in new.values()} for v in [[r['score'] for r in new.values() if r['sing']==s]]}
json.dump({'takes':R,'best':best,'by':by},open(T+'/sum.json','w'),ensure_ascii=False,indent=1);print('== 渡し方ごと',by,'一番よい回',best,R.get(best))
if OLD and 't0' in R:
    ok=[k for k,v in new.items() if not v['key'] and not v['late'] and v['bad']<R['t0']['bad']];print('基準に届いた回',ok);sys.exit(0 if ok else 3)
