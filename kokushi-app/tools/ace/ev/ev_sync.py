from ev_common import *
import subprocess
from asr_sync import sync;from export_app import fill
for f in takes():
    b=f[:-4]
    if os.path.exists(b+'.sync.json'):continue
    L=lines(b);d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f],capture_output=True,text=True).stdout)
    mk=json.load(open(b+'.json'))['marks'] if os.path.exists(b+'.json') else []   # 時刻が取れなかった回は等分で始め、聞き取りで合わせる
    m=fill(mk,len(L),d);ts,k=sync({'lines':[[t,l['text'],l['qid']] for t,l in zip(m,L)]},json.load(open(b+'.asr.json')))
    json.dump({'t':ts or m,'dur':d,'known':k,'synced':bool(ts)},open(b+'.sync.json','w'))
