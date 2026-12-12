"""Whisper の聞き取り（asr/<曲>.json）と歌詞の読みを比べて、歌い飛ばし・読み違いの疑いがある行を一覧にする（2026-12-12）。
行ごとに、その行が歌われている時間（songs.json の行の時刻から次の行まで）に聞き取れた言葉を音素にし、
歌詞の読み（rapgen.json）の音素のうち聞き取れた割合と、続けて聞き取れなかったいちばん長い部分を出す。
Whisper は歌の聞き取りを間違えることも多いので、出てきた行は「疑い」。実行: python3 tools/ace/asr_check.py [出力.tsv]"""
import json, os, re, sys, difflib
import pyopenjtalk
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, '..', '..')
songs = json.load(open(os.path.join(APP, 'songs', 'songs.json'), encoding='utf-8'))['songs']
gen = json.load(open(os.path.join(APP, 'data', 'rapgen.json'), encoding='utf-8'))
Y = {}
for sub, gs in gen.items():
    if sub == '_hot': continue
    for g in gs:
        for l in g:
            t = l[0].split('／'); y = l[1].split('／')
            if len(t) == len(y):
                for a, b in zip(t, y): Y.setdefault(a.strip(), b.strip())

def ph(s):
    s = re.sub(r'[\s、。「」【】・!?！？…]', '', s)
    if not s: return []
    return [p.lower() for p in pyopenjtalk.g2p(s).split() if p not in ('pau', 'cl', 'N')] if s else []

def mora_text(phs, i, j):
    return ''.join(phs[i:j])

rows = []; LINES = {}
for s in songs:
    n = s['file'][:-4]; f = os.path.join(HERE, 'asr', n + '.json')
    if not os.path.exists(f): continue
    a = json.load(open(f, encoding='utf-8'))
    # Whisper が音楽だけの所に出しがちな決まり文句（「ご視聴ありがとうございました」など）は除く
    BAD = re.compile(r'ご視聴|ありがとうございました|チャンネル登録|^[\s]*音楽[\s]*$')
    words = sorted((w for sg in a['segs'] if not BAD.search(sg['t']) for w in sg['w']), key=lambda w: w[0])
    # 曲全体で、歌詞の読みの音素の並びと、聞き取りの音素の並びを突き合わせる（行の時刻のずれに左右されないように。2026-12-12）
    P, tag, info = [], [], []
    for i, (t0, text, qid) in enumerate(s['lines']):
        yomi = Y.get(text.strip())
        if not yomi: continue
        q = ph(yomi.replace(' ', ''))
        info.append((i, t0, text, yomi, len(P), len(P) + len(q))); P += q
    H, Ht = [], []
    for w in words:
        q = ph(w[2]); H += q; Ht += [w[0]] * len(q)
    sm = difflib.SequenceMatcher(None, P, H, autojunk=False)
    hit = [None] * len(P)
    for b in sm.get_matching_blocks():
        for k in range(b.size): hit[b.a + k] = b.b + k
    for i, t0, text, yomi, a0, a1 in info:
        seg = hit[a0:a1]
        got = sum(x is not None for x in seg)
        miss, run, rs = (0, a0, a0), 0, a0
        for k, x in enumerate(seg):
            if x is None:
                if run == 0: rs = a0 + k
                run += 1
                if run > miss[0]: miss = (run, rs, a0 + k + 1)
            else: run = 0
        hs = [x for x in seg if x is not None]
        heard = ''
        if hs:
            ws = [w for w in words if Ht[hs[0]] - 0.01 <= w[0] <= Ht[hs[-1]] + 0.01]
            heard = ''.join(w[2] for w in ws)
        # 1行ずつ切って聞き取った結果（asr_lines.py）があれば、それとも比べる。こちらを主に見る
        lr, lheard, lmiss = '', '', ''
        lf = os.path.join(HERE, 'asr', 'lines', n + '.json')
        if os.path.exists(lf):
            LT = LINES.setdefault(n, json.load(open(lf, encoding='utf-8')))
            lheard = LT[i] if i < len(LT) else ''
            Q = P[a0:a1]; sm2 = difflib.SequenceMatcher(None, Q, ph(lheard), autojunk=False)
            lr = round(sum(b.size for b in sm2.get_matching_blocks()) / max(1, len(Q)), 2)
            m2, last = (0, 0, 0), 0
            for b in sm2.get_matching_blocks():
                if b.a - last > m2[0]: m2 = (b.a - last, last, b.a)
                last = b.a + b.size
            lmiss = ' '.join(Q[m2[1]:m2[2]])
        rows.append((round(got / max(1, a1 - a0), 2), miss[0], s['sub'], n, i, round(t0, 1), text, yomi, heard, ' '.join(P[miss[1]:miss[2]]), lr, lheard, lmiss))
# 前後の行がよく聞き取れているのに、その行だけ聞き取れていない＝Whisper の不調ではなく歌い飛ばしの疑いが強い
for k, r in enumerate(rows):
    prev = rows[k - 1] if k and rows[k - 1][3] == r[3] else None
    nxt = rows[k + 1] if k + 1 < len(rows) and rows[k + 1][3] == r[3] else None
    rows[k] = r[:10] + (int(all(x is None or x[0] >= .7 for x in (prev, nxt)) and any(x is not None for x in (prev, nxt))),) + r[10:]
rows.sort(key=lambda r: (r[11] if r[11] != '' else 9, r[0], -r[1]))
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'asr', 'check.tsv')
with open(out, 'w', encoding='utf-8') as fo:
    fo.write('聞き取れた割合\t続けて抜けた音素\t分野\t曲\t行\t秒\t歌詞\t読み\t聞き取り\t抜けた部分\t前後は聞き取れている\t1行ずつの割合\t1行ずつの聞き取り\t1行ずつで抜けた部分\n')
    for r in rows: fo.write('\t'.join(map(str, r)) + '\n')
print(len(rows), '行', '前後よし＋割合0.6未満', sum(r[10] and r[0] < .6 for r in rows), '割合0.5未満', sum(r[0] < .5 for r in rows), '抜け8音素以上', sum(r[1] >= 8 for r in rows))
