import json,re,sys,collections,random
sys.path.insert(0,'..');sys.path.insert(0,'.')
from topic import ans,topic,D
from fillers import F
import importlib.util
spec=importlib.util.spec_from_file_location('ry','../rapyomi.py')
src=open('../rapyomi.py',encoding='utf-8').read()
ns={};exec(src[:src.index('res={}')],ns)   # REP, speech, kana, vow, h
kana,vow,h,speech=ns['kana'],ns['vow'],ns['h'],ns['speech']
STRONG=r'(誤って|誤り|含まれない|みられない|認められない|適切でない|正しくない|必要性が低い|関連が低い|関係がない|該当しない|可能性が低い|行わない|有用でない|頻度が低い|必要でない|でないのは)'
def askw(stem,tp):
    rest=re.sub(r'\s+','',stem)
    rest=rest[rest.find(tp)+len(tp):] if tp in rest else rest
    for k,w in [(r'誤|正しくない|適切でない|不適切','誤りは'),(r'(関連|関係|因果).{0,4}(低|弱|な|薄)','関係が薄いのは'),(r'頻度が低|まれ','まれなのは'),(r'必要(性)?が低|必要でな|不要','要らないのは'),(r'含まれな|該当しな|みられな|認められな|でない|ではない|あてはまらな|当てはまらな','当てはまらないのは'),(r'行わな|しない|すべきでな','やらないのは'),(r'可能性が低','可能性が低いのは'),(r'有用でな|有効でな','役立たないのは'),(r'禁忌','禁忌は'),]:
        if re.search(k,rest): return w
    for k,w in [(r'最も考えられる|疑われる疾患|診断名|診断はどれ','診断は'),(r'原因(となる|として|菌|は)|病原体','原因は'),(r'行うべき検査|検査として|有用な検査|検査はどれ','検査は'),(r'治療として|治療で適切|治療薬|投与すべき|第一選択','治療は')]:
        if re.search(k,stem): return w
    return '答えは'
SUBJ_KW={
 "循環器":r'心筋梗塞|狭心症|心不全|不整脈|心房細動|心室|心電図|弁膜|弁狭窄|弁閉鎖|大動脈|心膜|心筋|冠動脈|心エコー|心雑音|期外収縮|房室ブロック|頻拍|徐脈|血圧',
 "呼吸器":r'肺炎|肺癌|肺気腫|間質性|喘息|気管支|胸膜|胸水|気胸|COPD|呼吸機能|喀痰|喀血|縦隔|肺動脈|胸部エックス線|咳嗽|呼吸',
 "消化器":r'胃|十二指腸|食道|小腸|大腸|結腸|直腸|肝|胆|膵|腹痛|黄疸|吐血|下血|血便|腸閉塞|虫垂|腹水|内視鏡|腸',
 "腎・泌尿器":r'腎|尿|膀胱|前立腺|ネフローゼ|透析|糸球体|カリウム|ナトリウム|アシドーシス|アルカローシス|血尿|尿管|陰嚢|精巣',
 "内分泌・代謝":r'甲状腺|副腎|下垂体|糖尿病|インスリン|HbA1c|Cushing|Basedow|副甲状腺|アルドステロン|褐色細胞腫|脂質異常|痛風|骨粗鬆症|低血糖|ホルモン|ビタミン',
 "血液":r'貧血|白血病|リンパ腫|骨髄|血小板|凝固|DIC|血友病|輸血|ヘモグロビン|紫斑|多発性骨髄腫|好中球|赤血球|白血球',
 "神経":r'脳梗塞|脳出血|くも膜下|髄膜|けいれん|てんかん|麻痺|Parkinson|脊髄|筋力低下|しびれ|頭痛|意識障害|神経|筋萎縮|眼振|失語|髄液|脳',
 "感染症":r'感染|ウイルス|細菌|抗菌薬|結核|HIV|梅毒|ワクチン|マラリア|真菌|寄生虫|敗血症|培養|伝染|菌',
 "小児":r'男児|女児|乳児|新生児|生後|小児|幼児|学童|予防接種|発達|児',
 "産婦人科":r'妊娠|妊婦|分娩|子宮|卵巣|月経|胎児|胎盤|産褥|不妊|帝王切開|羊水|乳汁|閉経|母体',
 "精神":r'うつ|統合失調|不安|せん妄|認知症|アルコール|躁|パニック|精神|睡眠|幻覚|妄想|自殺|強迫|摂食|依存',
 "公衆衛生":r'法律|法で|法に|法に基づ|制度|保険|統計|率|疫学|届出|労働|検診|保健所|介護|医療法|感度|特異度|コホート|人口|死因|医療費|倫理|研究|調査'}
W={"小児":3,"産婦人科":2,"公衆衛生":1}
def classify(q):
    if q['s']=='必修': return '必修'
    t=(q.get('case') or '')+q['q']+' '+' '.join(q['c']);best,bs='公衆衛生',0
    for s,re_ in SUBJ_KW.items():
        sc=len(re.findall(re_,t))*W.get(s,1)
        if sc>bs: best,bs=s,sc
    return best
def tail(y,k=2):
    y=''.join(chr(ord(c)+0x60) if 'ぁ'<=c<='ゖ' else c for c in y)
    v=vow(y.replace(' ','')); v=v.replace('n','N')
    return v[-k:]
# 決めフレーズの語尾
FT=[]
for f in F:
    y=h(kana(f.replace(' ','、'))).replace('、',' ')
    FT.append((f,y,tail(y,2),tail(y,1)))
idx=json.load(open(D+'/index.json'));qs=[]
for y in idx['years']: qs+=json.load(open(D+'/'+y['file']))['questions']
out=collections.defaultdict(list);used=collections.Counter();mt=collections.Counter();random.seed(7)
for q in qs:
    if q.get('chk') or q.get('img') or q.get('case') or re.match(r'^\d+\s*(歳|か月|日|週)',q['q']): continue
    a=ans(q)
    if not a or len(a)>18 or re.search(r'[①-⑳（図「」]',a) or len(a)<2: continue
    tp=topic(q['q'])
    if not (4<=len(tp)<=22): continue
    aw=askw(q['q'],tp)
    l1=f"{tp}／{aw}【{a}】"
    ya=h(kana(speech(a)))
    t2,t1=tail(ya,2),tail(ya,1)
    c2=[x for x in FT if x[2]==t2];c1=[x for x in FT if x[3]==t1];cand=c2 or c1 or FT;mt['2' if c2 else '1' if c1 else '0']+=1
    f=min(cand,key=lambda x:(used[x[0]],random.random()));used[f[0]]+=1
    n=str(q['id'])[:3]
    front=random.choice([f'第{n}回に出た',f'第{n}回の問題',f'くり返せ【{a}】'] if aw in ('答えは','原因は','治療は','検査は','診断は') else [f'第{n}回に出た',f'第{n}回の問題','引っかけ注意'])
    l2=f"{front}／{f[0]}"
    out[classify(q)].append({'id':q['id'],'l':[l1,l2]})
print({k:len(v) for k,v in out.items()},sum(len(v) for v in out.values()))
json.dump(out,open('gen_raw.json','w'),ensure_ascii=False)
for k in ['循環器','公衆衛生']:
    for x in out[k][:4]: print(x)
print(mt,used.most_common(3),len([f for f in F if used[f]==0]),'unused fillers')
