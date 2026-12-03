import os
"""ずんだもんの歌声（$VV_DIR/singlow）を voice/ に入れ、voice/clips.json の sing（頭の休みの秒数と小節数）を書く"""
import json,subprocess,base64,re,os
from concurrent.futures import ThreadPoolExecutor
S=os.environ.get('KOKUSHI_WORK','work')
V=os.environ.get('KOKUSHI_APP','kokushi-app')+'/voice';O=os.environ.get('VV_DIR','voicevox')+'/singlow'
meta=json.load(open(os.environ.get('VV_DIR','voicevox')+'/singmeta.json'))
man=json.load(open(V+'/clips.json',encoding='utf-8'));art=json.load(open(S+'/artpack/voice/clips.json',encoding='utf-8'))
def packname(cid):
    m=re.match(r'sP(\d+)_',cid)
    if m: return f'spack{m.group(1)}.json'
    m=re.match(r'sG(\d{3})',cid)
    if m: return f'sg{m.group(1)}.json'
    return 'smsg.json'
ids=[f[:-4] for f in os.listdir(O) if f.endswith('.mp3') and f[:-4] in meta]
def conv(cid):
    # アプリ（Pages・iPhone）用。音量をそろえて -q:a 7
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',f'{O}/{cid}.mp3','-af','loudnorm=I=-16:TP=-1.5:LRA=11','-ar','24000','-ac','1','-q:a','7',f'{V}/{cid}.mp3'],check=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(conv,ids))
man.setdefault('sing',{})
for cid in sorted(ids):
    man['clips'][cid]=cid+'.mp3';man['sing'][cid]=meta[cid]
json.dump(man,open(V+'/clips.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print('sing',len(ids))
