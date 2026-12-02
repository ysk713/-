"""過去問の組の2行目の決めフレーズを、1行目の答えと母音が長くそろう言葉に作り直す（倒置法で韻の言葉を行末に置く）。
使い方: python rerhyme.py <rapgen.json>"""
import json, sys, os, random, collections
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'yomi'))
from rhymewords import WORDS, PRE, PREW
from yomi2 import part, line_yomi
V = {}
for r, v in [("あかさたなはまやらわがざだばぱぁゃゎ", "a"), ("いきしちにひみりぎじぢびぴぃ", "i"), ("うくすつぬふむゆるぐずづぶぷぅゅゔ", "u"), ("えけせてねへめれげぜでべぺぇ", "e"), ("おこそとのほもよろをごぞどぼぽぉょ", "o")]:
    for c in r: V[c] = v
def vow(y):
    r = []
    for c in y:
        if c in 'ゃゅょぁぃぅぇぉ' and r: r[-1] = V[c]; continue
        if c == 'う' and r and r[-1] in 'ou': r.append(r[-1]); continue  # おう・うう は伸ばす音
        if c == 'い' and r and r[-1] == 'e': r.append('e'); continue  # えい は伸ばす音
        if c in V: r.append(V[c])
        elif c == 'ー' and r: r.append(r[-1])
        elif c == 'ん': r.append('N')
        elif c == 'っ': r.append('Q')
    return ''.join(r)
def rl(a, b):
    a, b = vow(a), vow(b); n = 0
    while n < min(len(a), len(b)) and a[-1 - n] == b[-1 - n]: n += 1
    return n
R = json.load(open(sys.argv[1], encoding='utf-8')); random.seed(11)
Y = {w: part(w).replace(' ', '') for w in WORDS}
used = collections.Counter(); usedp = collections.Counter(); stat = collections.Counter(); changed = []
ONLY_HOT = os.environ.get('HOT') == '1'
for sub, arr in R.items():
    if (sub == '_hot') != ONLY_HOT: continue
    for g in arr:
        l1, l2 = g[0], g[1]
        ans = l1[3]                      # 1行目後半の読み（答え）
        old = rl(ans, l2[3])
        pool = [w for w in Y if not ONLY_HOT or WORDS[w] in ('heart', 'people', 'road', 'goal', 'symbol')]
        cand = sorted(pool, key=lambda w: (-min(rl(ans, Y[w]), 5), used[w], random.random()))
        w = cand[0]; n = rl(ans, Y[w])
        if w in g[0][0]: w = cand[1]; n = rl(ans, Y[w])  # 答えと同じ言葉は避ける
        if (n <= old or n < 3) and not l2[0].endswith('／覚えておけ'): stat[min(old, 5)] += 1; continue
        used[w] += 1
        p = min(PREW.get(w, PRE[WORDS[w]]), key=lambda x: (usedp[x], random.random())); usedp[p] += 1
        front = l2[0].split('／')[0]
        t = f"{front}／{p} {w}"
        y, a, b = line_yomi(t)
        g[1] = [t, y, a, b] + l2[4:]; changed.append(g[0][4] if len(g[0]) > 4 else None); stat[min(rl(ans, b), 5)] += 1
json.dump(R, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('changed', len(changed), 'rhyme length', sorted(stat.items()))
json.dump(changed, open(os.environ.get('CHANGED', '/dev/null'), 'w'))
