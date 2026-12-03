import json,sys,re
sys.path.insert(0,'..')
src=open('../rapyomi.py',encoding='utf-8').read()
ns={};exec(src[:src.index('res={}')],ns);kana,h,speech=ns['kana'],ns['h'],ns['speech']
from hot import HOT
def line(t):
    parts=t.split('／');ys=[h(kana(p)).replace('、',' ').replace('’','') for p in parts]
    ys=[re.sub(r'\s+',' ',y).strip() for y in ys]
    return [t,' ／ '.join(ys),ys[0].replace(' ',''),ys[1].replace(' ','') if len(ys)>1 else '']
raw=json.load(open('gen_raw.json'));out={}
for sub,v in raw.items():
    out[sub]=[[line(x['l'][0])+[x['id']],line(x['l'][1])] for x in v]
out['_hot']=[[line(a),line(b)] for a,b in HOT]
json.dump(out,open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..','..','data','rapgen.json'),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
n=sum(len(v) for v in out.values());print(n,'couplets',n*2,'lines')
