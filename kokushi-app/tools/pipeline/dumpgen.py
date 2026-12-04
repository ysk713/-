"""data/rapgen.json の自動・症例・メッセージの組の歌詞と読みを書き出す（dumpall.js の RAPGEN の部分と同じ形。ブラウザなしで使える）"""
import json,sys,os
A=os.environ.get('KOKUSHI_APP','kokushi-app')
R=json.load(open(A+'/data/rapgen.json',encoding='utf-8'));out=[]
for sub,gs in R.items():
    for k,g in enumerate(gs):
        base=f'M{k}' if sub=='_hot' else f'G{g[0][4]}'
        off=g[0][5] if len(g[0])>5 and g[0][5] is not None else (4 if len(g)>2 else 0)
        for li,x in enumerate(g): out.append({'id':f'{base}_{li+off}','t':x[0],'y':x[1],'a':x[2],'b':x[3]})
json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False);print(len(out))
