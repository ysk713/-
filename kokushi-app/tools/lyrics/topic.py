import json,re
import os;D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data')
NEG=r'(誤って|誤り|含まれない|みられない|認められない|適切でない|正しくない|必要性が低い|関連が低い|関係がない|該当しない|可能性が低い|行わない|禁忌|有用でない|頻度が低い|ないのは|ないもの)'
def ans(q):
    if q.get('num') is not None: return None
    a=q.get('a') or [];c=[q['c'][i].strip().rstrip('。') for i in a if i<len(q['c'])]
    return 'と'.join(re.sub(r'\s+',' ',x) for x in c)
def ask(t):
    if re.search(NEG,t): return '違うのは'
    for k,w in [(r'診断|考えられる疾患|疑われる','診断は'),(r'原因|起因|病原体','原因は'),(r'検査','検査は'),(r'治療|投与|処方|薬','治療は'),(r'所見|症状','所見は'),(r'届出|届け出','届け出は')]:
        if re.search(k,t): return w
    return '答えは'
def topic(stem):
    t=re.sub(r'\s+','',stem)
    t=re.sub(r'[0-9０-９一二三]つ選べ。?','',t)
    t=re.sub(r'どれか。?$','',t)
    for _ in range(4):
        t=re.sub(r'(のは|ものは|もの|の)$','',t)
        t=re.sub(r'(最も|まず|直ちに|特に)?(正しい|誤っている|誤り|適切な|適切でない|正しくない|考えられる|有用な|有用でない|重要な|特徴的な|特徴的|典型的な|有効な|妥当な|妥当でない|可能性が低い|みられない|認められない|必要性が低い|頻度が低い|関連が低い|関連性が低い|関係がない|含まれない|該当しない|行わない)$','',t)
        t=re.sub(r'(について|に関して|に関する記述で|に関する説明で|の説明で|の記述で|として|では|で|に|は|を|が|と|、)$','',t)
    return t
if __name__=='__main__':
    idx=json.load(open(D+'/index.json'));qs=[]
    for y in idx['years']: qs+=json.load(open(D+'/'+y['file']))['questions']
    out=[]
    for q in qs:
        if q.get('chk') or q.get('img') or q.get('case') or re.match(r'^\d+\s*(歳|か月|日|週)',q['q']): continue
        a=ans(q)
        if not a or len(a)>18 or re.search(r'[①-⑳（図]',a): continue
        tp=topic(q['q'])
        if not (4<=len(tp)<=24): continue
        out.append((q['id'],tp,ask(q['q']),a))
    print(len(out))
    import random;random.seed(1)
    for x in random.sample(out,30): print(x)
