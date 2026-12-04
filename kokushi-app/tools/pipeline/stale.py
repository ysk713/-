import os
"""今の歌詞（current.json）と、録音・歌声を作ったときの読みを比べて、足りない・古いものの一覧を作る"""
import json,sys,os,zlib
sys.path.insert(0,os.environ.get('VV_DIR','voicevox'));from singmel import score
S=os.environ.get('KOKUSHI_WORK','work');V=os.environ.get('VV_DIR','voicevox');A=os.environ.get('KOKUSHI_APP','kokushi-app')
C=json.load(open(S+'/current.json'))
import re
CASE={x['id'][:-2] for x in C if x['id'].endswith(('_0','_4')) and re.match(r'^\d+(歳|か月|日)',x['t'])}  # 症例の組（1行を2小節に収める。4行の組は _4〜_7）
sp=json.load(open(S+'/speechrec.json'))
# 録り直しの一覧のうち、実際に録音ファイルがあるものだけを「録音済み」とする
for f,d in [('job_rec.json','rec2'),('job_mrec.json','rec2'),('job_rec3.json','rec4'),('job_mrec3.json','rec4'),('job_rec4.json','rec5'),('job_mrec4.json','rec5')]:
    if os.path.exists(S+'/'+f):
        for r in json.load(open(S+'/'+f)):
            if os.path.exists(f'{V}/{d}/{r["id"]}.mp3'): sp[r['id']]=r['speech']
# 歌声：最後に作ったときの歌詞（モーラ列）
made={}
import subprocess
for f,log in [('singjobs.json','singlog.txt'),('resingjobs.json','singlog2.txt'),('msingjobs.json','singlog3.txt'),('job_sing.json','singlog4.txt'),('job_sing3.json','singlog6.txt'),('job_sing4.json','singlog7.txt')]:
    p=V+'/'+f
    if os.path.exists(p) and os.path.exists(V+'/'+log):
        done=set(l.split()[2] for l in open(V+'/'+log) if l[:1].isdigit())
        for j in json.load(open(p)):
            if j['id'] in done: made[j['id']]=[n[2] for n in j['notes']]
M=json.load(open(V+'/singmeta.json'));rec=[];sing=[]
# 歌声が裏返っていたメッセージの組（app.html の MFLIP と同じ）。作り直す
MFLIP=set()  # 2026-12-04 に作り直し済み
BASE=json.load(open(S+'/singbase.json'))  # 声を入れ替えた時点の読み（ここと同じなら歌声は新しい）
for x in C:
    k=x['id']
    for h,v in (('a',x['a']),('b',x['b'])):
        if sp.get(k+h)!=v: rec.append({'id':k+h,'speech':v,'m':k[0]=='M'})
    sid='s'+k;n,lead,bars=score(x['a'],x['b'],zlib.crc32(sid.encode()),'_h_' in k,k[:-2] in CASE,k[0]=='M')  # M（メッセージ・男性の声）は裏返らない音域だけで歌う
    fresh=(BASE.get(k)==[x['a'],x['b']] or made.get(sid)==[e[2] for e in n]) and not (k[0]=='M' and int(k[1:k.index('_')]) in MFLIP)
    if not fresh or not (os.path.exists(f'{V}/singout/{sid}.mp3') or os.path.exists(f'{A}/voice/{sid}.mp3')):
        if k[0]=='M':
            for e in n:
                if e[0] is not None: e[0]-=12
            sing.append({'id':sid,'notes':n,'sp':3081})
        else: sing.append({'id':sid,'notes':n})
        M[sid]=[round(lead,4),bars]
json.dump([r for r in rec if not r['m']],open(S+'/job_rec3.json','w'),ensure_ascii=False)
json.dump([r for r in rec if r['m']],open(S+'/job_mrec3.json','w'),ensure_ascii=False)
json.dump(sing,open(V+'/job_sing3.json','w'),ensure_ascii=False);json.dump(M,open(V+'/singmeta.json','w'))
print('stale speech',len(rec),'stale sing',len(sing))
