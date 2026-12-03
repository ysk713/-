"""自動の組の歌詞を手で書き直すための道具。
  python rewrite_tool.py dump <分野> [開始] [件数]   … 書き直す組（症例の組と書き直し済みを除く）と、元の問題・選択肢・正答を表示する
  python rewrite_tool.py check <書き直しのJSON>      … 韻の長さ（行末の母音が答えと何音そろうか）と読みを確かめる
  python rewrite_tool.py fill <書き直しのJSON> <分野> … {A} を元の答え（【】つき）に置きかえ、tools/lyrics/rewrite/<分野>.json に足す
書き直しのJSON: {"過去問の番号": ["1行目（{A} が答えの場所）", "2行目"]}
決まり: 1行目＝問い（短く）／{A}、2行目＝理由や引っかけの選択肢／答えと韻を踏む言葉。各行に「／」が1つ。
2行目の終わりの母音を、答えの終わりと3音以上そろえる（check の「行末」が3以上）。"""
import json, sys, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'yomi'))
from yomi2 import line_yomi
D = os.path.join(HERE, '..', '..', 'data')
V = {}
for r, v in [("あかさたなはまやらわがざだばぱぁゃゎ", "a"), ("いきしちにひみりぎじぢびぴぃ", "i"), ("うくすつぬふむゆるぐずづぶぷぅゅゔ", "u"), ("えけせてねへめれげぜでべぺぇ", "e"), ("おこそとのほもよろをごぞどぼぽぉょ", "o")]:
    for c in r: V[c] = v
def vow(y):
    r = []
    for c in y:
        if c in 'ゃゅょぁぃぅぇぉ' and r: r[-1] = V[c]; continue
        if c == 'う' and r and r[-1] in 'ou': r.append(r[-1]); continue
        if c == 'い' and r and r[-1] == 'e': r.append('e'); continue
        if c in V: r.append(V[c])
        elif c == 'ー' and r: r.append(r[-1])
        elif c == 'ん': r.append('N')
        elif c == 'っ': r.append('Q')
    return ''.join(r)
def rl(a, b):
    a, b = vow(a), vow(b); n = 0
    while n < min(len(a), len(b)) and a[-1 - n] == b[-1 - n]: n += 1
    return n
def load():
    R = json.load(open(os.path.join(D, 'rapgen.json'), encoding='utf-8'))
    idx = json.load(open(os.path.join(D, 'index.json'))); Q = {}
    for y in idx['years']:
        for q in json.load(open(os.path.join(D, y['file'])))['questions']: Q[q['id']] = q
    return R, Q
iscase = lambda g: bool(re.match(r'^\d+(歳|か月|日)', g[0][0]))
def answer(g): return re.search(r'【.*】', g[0][0]).group(0)
cmd = sys.argv[1]
if cmd == 'dump':
    R, Q = load(); sub = sys.argv[2]
    gs = [g for g in R[sub] if not iscase(g) and len(g[0]) <= 5]
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 0; n = int(sys.argv[4]) if len(sys.argv) > 4 else len(gs)
    for g in gs[s:s + n]:
        q = Q[g[0][4]]; a = answer(g); y = line_yomi('x／' + a)[2]
        print(f"{g[0][4]} | 今: {g[0][0]} | 答え{a} 読み[{y}] 母音末尾[{vow(y)[-5:]}]")
        print('   問:', re.sub(r'\s+', '', q['q'])[:120], '| 選:', ' / '.join(re.sub(r'\s+', '', c) for c in q['c']), '| 正:', q['a'])
    print('件数', len(gs[s:s + n]), '/', len(gs))
elif cmd in ('check', 'fill'):
    R, Q = load()
    A = {g[0][4]: answer(g) for s, a in R.items() if s != '_hot' for g in a if not iscase(g)}
    N = json.load(open(sys.argv[2], encoding='utf-8')); out = {}; short = 0
    for qid, (l1, l2) in N.items():
        if qid not in A: print(qid, '番号が見つからない'); continue
        l1 = l1.replace('{A}', A[qid])
        y1, y2 = line_yomi(l1), line_yomi(l2)
        r = rl(y1[2], y2[2])
        bad = [y for y in y1[1:] + y2[1:] if re.search(r'[一-龯々A-Za-z0-9]', y)]
        prob = []
        if l1.count('／') != 1 or l2.count('／') != 1: prob.append('「／」は各行に1つ')
        if A[qid] not in l1: prob.append('答えが1行目にない')
        if r < 3: prob.append(f'韻が短い({r})'); short += 1
        if bad: prob.append('読みに漢字・英数字が残る:' + ' '.join(bad))
        if cmd == 'check':
            print(f"{qid} 行末{r} {'  <-- ' + ' / '.join(prob) if prob else ''}\n   {l1} [{y1[0]}]\n   {l2} [{y2[0]}]")
        out[qid] = [l1, l2]
    print('組', len(N), '韻が短い', short)
    if cmd == 'fill':
        p = os.path.join(HERE, 'rewrite', sys.argv[3] + '.json')
        cur = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        cur.update(out); json.dump(cur, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(p, 'に', len(out), '組（合計', len(cur), '）')
