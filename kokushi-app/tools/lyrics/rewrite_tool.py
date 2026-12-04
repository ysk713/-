"""自動の組の歌詞を手で書き直すための道具。
  python rewrite_tool.py dump <分野> [開始] [件数]   … 書き直す組（症例の組と書き直し済みを除く）と、元の問題・選択肢・正答を表示する
  python rewrite_tool.py dumpcase <分野> [開始] [件数] … 2行の症例の組（所見なしで答えに飛ぶ組）を、症例の文を長めにつけて表示する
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
def answer(g): return next(re.search(r'【.*】', l[0]).group(0) for l in g if '【' in l[0])
# 2行の症例の組（「35歳／妊婦健康診査」「答えは／【…】」のように、所見なしで答えに飛ぶ組）も書き直す
shortcase = lambda g: iscase(g) and len(g) == 2 and len(g[0]) <= 5
cmd = sys.argv[1]
if cmd in ('dump', 'dumpcase'):
    case = cmd == 'dumpcase'
    R, Q = load(); sub = sys.argv[2]
    gs = [g for g in R[sub] if (shortcase(g) if case else not iscase(g)) and len(g[0]) <= 5]
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 0; n = int(sys.argv[4]) if len(sys.argv) > 4 else len(gs)
    for g in gs[s:s + n]:
        q = Q[g[0][4]]; a = answer(g); y = line_yomi('x／' + a)[2]
        print(f"{g[0][4]} | 今: {' ｜ '.join(l[0] for l in g)} | 答え{a} 読み[{y}] 母音末尾[{vow(y)[-5:]}]")
        print('   問:', re.sub(r'\s+', '', q['q'])[:400 if case else 120], '| 選:', ' / '.join(re.sub(r'\s+', '', c) for c in q['c']), '| 正:', q['a'])
    print('件数', len(gs[s:s + n]), '/', len(gs))
elif cmd in ('check', 'fill'):
    R, Q = load()
    A = {g[0][4]: answer(g) for s, a in R.items() if s != '_hot' for g in a}
    N = json.load(open(sys.argv[2], encoding='utf-8')); out = {}; short = 0
    for qid, ls in N.items():
        if qid not in A: print(qid, '番号が見つからない'); continue
        # 2行：1行目に答え、2行目の終わりで韻。4行（症例）：3行目に答え、4行目の終わりで韻（1・2行目の終わりどうしも韻を踏むとよい）
        ai = 0 if len(ls) == 2 else 2
        ls = [l.replace('{A}', A[qid]) for l in ls]
        ys = [line_yomi(l) for l in ls]
        r = rl(ys[ai][2], ys[ai + 1][2])
        bad = [y for yy in ys for y in yy[1:] if re.search(r'[一-龯々A-Za-z0-9]', y)]
        prob = []
        if len(ls) not in (2, 4): prob.append('行の数は2か4')
        if any(l.count('／') != 1 for l in ls): prob.append('「／」は各行に1つ')
        if A[qid] not in ls[ai]: prob.append(f'答えが{ai + 1}行目にない')
        if any('【' in l for k, l in enumerate(ls) if k != ai): prob.append('【】は答えの行だけ')
        if r < 3: prob.append(f'韻が短い({r})'); short += 1
        if bad: prob.append('読みに漢字・英数字が残る:' + ' '.join(bad))
        if len(ls) == 4:
            if not re.match(r'^\d+(歳|か月|日)', ls[0]): prob.append('1行目は年齢から')
            long_ = [h for l in ls for h in l.split('／') if len(h.replace(' ', '')) > 16]
            if long_: prob.append('半分が長い(16字まで):' + ' '.join(long_))
        if cmd == 'check':
            r12 = f' 1・2行目{rl(ys[0][2], ys[1][2])}' if len(ls) == 4 else ''
            print(f"{qid} 行末{r}{r12} {'  <-- ' + ' / '.join(prob) if prob else ''}")
            for l, y in zip(ls, ys): print(f"   {l} [{y[0]}]")
        out[qid] = ls
    print('組', len(N), '韻が短い', short)
    if cmd == 'fill':
        p = os.path.join(HERE, 'rewrite', sys.argv[3] + '.json')
        cur = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        cur.update(out); json.dump(cur, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(p, 'に', len(out), '組（合計', len(cur), '）')
