"""書き直した歌詞（tools/lyrics/rewrite/<分野>.json：{過去問の番号: [1行目, 2行目]}）を data/rapgen.json に入れる。
書き直した組は、1行目の6つ目に 2 を入れ、声の番号を _2・_3 にする（前の歌詞の声 _0・_1 と混ざらないように）。
4行の組（2行だった症例の組を書き直したもの）は 6つ目を入れず、ふつうの4行の症例の組と同じ _4〜_7。
アプリは、声ができるまで書き直した組を曲に出さない。
使い方: python apply_rewrite.py <rapgen.json> <分野>  （例: 循環器）"""
import json, sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'yomi'))
from yomi2 import line_yomi
# 読み上げの道具で直せない読み（読みの文字を置きかえる）
YFIX = [('くしゅっりつ', 'くしゅつりつ')]
def line(t):
    y = line_yomi(t)
    for a, b in YFIX: y = [x.replace(a, b) for x in y]
    return [t] + y
R = json.load(open(sys.argv[1], encoding='utf-8')); sub = sys.argv[2]
N = json.load(open(os.path.join(os.path.dirname(__file__), 'rewrite', sub + '.json'), encoding='utf-8'))
n = 0
for k, g in enumerate(R[sub]):
    qid = g[0][4]
    if qid not in N: continue
    ls = N[qid]
    assert all('／' in l for l in ls) and sum(l.count('【') for l in ls) == 1, qid
    if len(ls) == 2: R[sub][k] = [line(ls[0]) + [qid, 2], line(ls[1])]
    else: R[sub][k] = [line(ls[0]) + [qid]] + [line(l) for l in ls[1:]]   # 4行の症例の組：声の番号は _4〜_7（2行のときの _0・_1 と混ざらない）
    n += 1
json.dump(R, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(sub, '書き直し', n, '/', len(N))
