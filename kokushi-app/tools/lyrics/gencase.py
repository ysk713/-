"""症例の過去問（「65歳の男性。胸痛を主訴に来院した。…」）から、歌詞の組を作って data/rapgen.json に足す。
1行目＝「年齢・性別／主訴」、2行目＝「診断は／【答え】」（1行2小節で、答えが4小節目に来る。歌声も2小節に収める）。
使い方: python gencase.py <rapgen.json>"""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'yomi'))
from topic import ans, D
from yomi2 import line_yomi
src = open(os.path.join(os.path.dirname(__file__), 'gen.py'), encoding='utf-8').read()
ns = {'re': re}; exec(src[src.index('def askw'):src.index('def tail')], ns); askw, classify = ns['askw'], ns['classify']
idx = json.load(open(D + '/index.json')); qs = []
for y in idx['years']: qs += json.load(open(D + '/' + y['file']))['questions']
R = json.load(open(sys.argv[1], encoding='utf-8'))
used = {g[0][4] for s, a in R.items() if s != '_hot' for g in a}
POS = ('答えは', '原因は', '治療は', '検査は', '診断は', '対応は', '所見は')
n = 0
for q in qs:
    if q['id'] in used or q.get('chk') or q.get('img') or q.get('case'): continue
    m = re.match(r'^(\d+)\s*(歳|か月|日)の?(男性|女性|男児|女児|初産婦|経産婦|妊婦|褥婦|新生児|乳児)?', q['q'])
    if not m: continue
    a = ans(q)
    if not a or len(a) > 12 or len(a) < 2 or re.search(r'[①-⑳（図「」]', a): continue
    cc = re.search(r'(?<=[。、])([^。、]{2,14}?)(を主訴に|のため|で来院|を訴えて|を自覚して)', q['q'])
    if not cc: continue
    c = re.sub(r'(こと|の精査|に関する相談)$', '', cc.group(1))
    if c.endswith('と') or len(c) < 2 or re.search(r'[0-9０-９〈]', c) or c in ('精査','加療','治療','受診','相談','検診','精密検査','検査','手術','入院','紹介','健診','経過観察'): continue
    last = q['q'].rstrip('。').split('。')[-1]
    if re.search(r'でない|ではない|誤って|誤り|ないのは|適切でない|不適切|しない|禁忌|可能性が低|頻度が低|含まれない|みられない|認められない|関連が', last): continue  # 否定の問いは使わない
    aw = '答えは'  # 問いの種類がはっきりしているときだけ「診断は」などにする
    for pat, w in [(r'考えられる(疾患|診断)|診断はどれ|疑われる疾患|最も考えられる診断', '診断は'), (r'原因菌|起炎菌|病原体はどれ', '原因は'), (r'治療として|治療薬|投与すべき|投与する薬', '治療は'), (r'検査として|行うべき検査|有用な検査|検査はどれ', '検査は')]:
        if re.search(pat, last): aw = w; break
    age = m.group(1) + m.group(2) + (m.group(3) or '')
    # 2行で、答えが4小節目（2行目の後半）に来るようにする
    l1 = f"{age}／{c}"
    l2 = f"{aw}／【{a}】"
    sub = classify(q)
    R.setdefault(sub, []).append([[l1] + line_yomi(l1) + [q['id']], [l2] + line_yomi(l2)])
    n += 1
json.dump(R, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('added', n)
