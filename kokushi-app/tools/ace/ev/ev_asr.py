from ev_common import *
import mlx_whisper
for f in takes():
    if os.path.exists(f[:-4]+'.asr.json'):continue
    r=mlx_whisper.transcribe(f,path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='ja',word_timestamps=True,condition_on_previous_text=False,verbose=None)
    json.dump({'text':r['text'],'segs':[{'s':round(s['start'],2),'e':round(s['end'],2),'t':s['text'],'w':[[round(w['start'],2),round(w['end'],2),w['word']] for w in s.get('words',[])]} for s in r['segments']]},open(f[:-4]+'.asr.json','w'),ensure_ascii=False)
