"""症例の過去問（「65歳の男性。胸痛を主訴に来院した。…」）から、歌詞の組を作って data/rapgen.json に入れる。

4行の組（決め手の所見が2つ選べたとき。2026-12-04 から）
  1行目「年齢・性別／主訴」、2行目「決め手の所見／決め手の所見」、3行目「問い（〜／診断は 等）」、4行目「合いの言葉／【答え】」
  答えは最後の行の終わりに来る。歌声は各行2小節に収める（singmel.py の fit2）。
  アプリでは4行の組の行は _4〜_7 の番号で声を探す（2行のときの _0・_1 の声と混ざらないように）。
2行の組（所見が選べないとき。主訴だけで答えにつながる組）
  1行目「年齢・性別／主訴」、2行目「診断は／【答え】」

使い方: python gencase.py <rapgen.json>
  すでに入っている症例の組も作り直す（4行にできるものは4行に。否定の問い「考えにくいのは」などは外す）。"""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'yomi'))
from topic import ans, D
from yomi2 import line_yomi
from findings import pick
src = open(os.path.join(os.path.dirname(__file__), 'gen.py'), encoding='utf-8').read()
ns = {'re': re}; exec(src[src.index('def askw'):src.index('def tail')], ns); askw, classify = ns['askw'], ns['classify']
idx = json.load(open(D + '/index.json')); qs = []
for y in idx['years']: qs += json.load(open(D + '/' + y['file']))['questions']
Q = {q['id']: q for q in qs}
R = json.load(open(sys.argv[1], encoding='utf-8'))
AGE = r'^(\d+)\s*(歳|か月|日)の?(男性|女性|男児|女児|初産婦|経産婦|妊婦|褥婦|新生児|乳児)?'
NEG = r'でない|ではない|誤って|誤り|ないのは|適切でない|不適切|しない|禁忌|可能性が低|頻度が低|含まれない|みられない|認められない|関連が|考えにく|生じにく|起こりにく|少ないのは|低いのは'
# 4行目の前半（答えの前に入れる言葉）。組ごとに順に使う
LEAD4 = ['迷わず言え', '胸張って', '決めろ一発', 'ここで即答', '声に出せ', '覚えとけ']
# 問いの言葉（後半）→ 前半に入れる言葉（問題文から作れないとき）
HEADS = [('最も考えられる診断', '最も考えられる', '診断は'), ('疾患', '考えられる', '疾患は'), ('診断', '考えられる', '診断は'),
         ('治療薬', '選ぶべき', '治療薬は'), ('治療方針', '選ぶべき', '治療方針は'), ('治療', '選ぶべき', '治療は'), ('薬剤', '選ぶべき', '薬剤は'), ('薬', '選ぶべき', '薬は'),
         ('検査所見', 'みられる', '検査所見は'), ('検査', '次に行う', '検査は'), ('原因菌', '考えられる', '原因菌は'), ('病原体', '考えられる', '病原体は'),
         ('原因', '考えられる', '原因は'), ('対応', 'まずやるべき', '対応は'), ('処置', 'まずやるべき', '処置は'), ('合併症', '考えられる', '合併症は'),
         ('部位', '考えられる', '部位は'), ('所見', 'みられる', '所見は')]

def question(q):
    """問いの文 → None（使わない）か (種類の言葉, 3行目)"""
    last = q['q'].rstrip('。').split('。')[-1]
    if re.search(NEG, last): return None   # 否定の問いは使わない
    aw = '答えは'  # 問いの種類がはっきりしているときだけ「診断は」などにする
    for pat, w in [(r'考えられる(疾患|診断)|診断はどれ|疑われる疾患|最も考えられる診断', '診断は'), (r'原因菌|起炎菌|病原体はどれ', '原因は'), (r'治療として|治療薬|投与すべき|投与する薬', '治療は'), (r'検査として|行うべき検査|有用な検査|検査はどれ', '検査は')]:
        if re.search(pat, last): aw = w; break
    l3 = 'さあ考えろ／答えは'
    s = re.sub(r'\s+', '', last)
    m = re.search(r'([^、。]*?)はどれか', s)
    if m:
        x = re.sub(r'(として|で|に)?(最も)?(適切|正しい|妥当|有用|重要)なの$|なの$|の$', '', m.group(1))
        for key, lead, head in HEADS:
            if x.endswith(key): l3 = f'{lead}／{head}'; break
        if re.search(r'診断(に|のため|のために)(最も)?(有用|必要|行う)', s): l3 = '診断に役立つ／検査は'
    return aw, l3

# 前に作った読み（手で直したものを含む）。同じ歌詞ならこちらを使う（pyopenjtalk の版で読みが変わることがあるため）
YOMI = {}
for _s, _a in R.items():
    for _g in _a:
        for _x in _g: YOMI.setdefault(_x[0], _x[1:4])
def line(t, qid=None):
    x = [t] + (YOMI.get(t) or line_yomi(t))
    return x + [qid] if qid else x
# 3行目・4行目の決まった言葉の読み（手で書いたもの）
FIXED = {'迷わず言え': 'まよわずいえ', '胸張って': 'むねはって', '決めろ一発': 'きめろいっぱつ', 'ここで即答': 'ここでそくとー', '声に出せ': 'こえにだせ', '覚えとけ': 'おぼえとけ',
         '最も考えられる': 'もっともかんがえられる', '考えられる': 'かんがえられる', '選ぶべき': 'えらぶべき', 'みられる': 'みられる', '次に行う': 'つぎにおこなう',
         'まずやるべき': 'まずやるべき', '診断に役立つ': 'しんだんにやくだつ', 'さあ考えろ': 'さーかんがえろ',
         '診断は': 'しんだんわ', '疾患は': 'しっかんわ', '治療薬は': 'ちりょーやくわ', '治療方針は': 'ちりょーほーしんわ', '治療は': 'ちりょーわ', '薬剤は': 'やくざいわ',
         '薬は': 'くすりわ', '検査所見は': 'けんさしょけんわ', '検査は': 'けんさわ', '原因菌は': 'げんいんきんわ', '病原体は': 'びょーげんたいわ', '原因は': 'げんいんわ',
         '対応は': 'たいおーわ', '処置は': 'しょちわ', '合併症は': 'がっぺーしょーわ', '部位は': 'ぶいわ', '所見は': 'しょけんわ', '答えは': 'こたえわ'}
# 読み上げの道具で直せない読み（前半・後半ごとに手で書く）
HALF = {'エコーで左室壁肥厚': 'えこーでさしつへきひこー', '【Gram 染色】': 'ぐらむせんしょく', '【成人 Still 病】': 'せーじんすてぃるびょー'}
def fixhalf(x):
    ha, hb = (x[0].split('／') + [''])[:2]
    ya, yb = HALF.get(ha, x[2]), HALF.get(hb, x[3])
    return [x[0], f'{ya} ／ {yb}', ya, yb] + x[4:]
def line2(t, ya=None, yb=None):
    """前半・後半の読みを指定できる行（指定しないほうは読みを作る）"""
    ha, hb = t.split('／')
    ya = ya or FIXED.get(ha) or (YOMI.get(t) or line_yomi(t))[1]
    yb = yb or FIXED.get(hb) or (YOMI.get(t) or line_yomi(t))[2]
    return [t, f'{ya} ／ {yb}', ya, yb]
def ans_yomi(q, a):
    """前に作った2行の組の「答えは／【答え】」の読みから、答えの読みを取る（手で直した読みを生かす）"""
    for t in (f'{w}／【{a}】' for w in ('答えは', '診断は', '原因は', '治療は', '検査は')):
        if t in YOMI: return YOMI[t][2]
    return None

def make(q, k):
    """過去問 → 組（作れなければ None）"""
    m = re.match(AGE, q['q'])
    if not m: return None
    a = ans(q)
    if not a or len(a) > 12 or len(a) < 2 or re.search(r'[①-⑳（図「」]', a): return None
    cc = re.search(r'(?<=[。、])([^。、]{2,14}?)(を主訴に|のため|で来院|を訴えて|を自覚して)', q['q'])
    if not cc: return None
    c = re.sub(r'(こと|の精査|に関する相談)$', '', cc.group(1))
    if c.endswith('と') or len(c) < 2 or re.search(r'[0-9０-９〈]', c) or c in ('精査','加療','治療','受診','相談','検診','精密検査','検査','手術','入院','紹介','健診','経過観察'): return None
    qq = question(q)
    if not qq: return None
    aw, l3 = qq
    age = m.group(1) + m.group(2) + (m.group(3) or '')
    l1 = f"{age}／{c}"
    fs = [f for f in pick(q, a) if (len(f) >= 3 or re.search(r'℃|/', f)) and not re.search(r'[a-z](?![a-zA-Z])[^\x00-\x7f]|[^\x00-\x7f][a-z]', f)]
    if len(fs) == 2:
        return [fixhalf(x) for x in (line(l1, q['id']), line(f'{fs[0]}／{fs[1]}'), line2(l3), line2(f'{LEAD4[k % len(LEAD4)]}／【{a}】'))]
    # 2行で、答えが4小節目（2行目の後半）に来るようにする
    return [line(l1, q['id']), line(f"{aw}／【{a}】")]

iscase = lambda g: bool(re.match(r'^\d+(歳|か月|日)', g[0][0]))
n = {'4行': 0, '2行': 0, '外した': 0}
k = 0
# すでに入っている症例の組を作り直す
for sub in [s for s in R if s != '_hot']:
    out = []
    for g in R[sub]:
        if not iscase(g): out.append(g); continue
        ng = make(Q[g[0][4]], k)
        if not ng: n['外した'] += 1; continue
        k += 1; n['4行' if len(ng) == 4 else '2行'] += 1; out.append(ng)
    R[sub] = out
# まだ入っていない過去問から足す
used = {g[0][4] for s, a in R.items() if s != '_hot' for g in a}
for q in qs:
    if q['id'] in used or q.get('chk') or q.get('img') or q.get('case'): continue
    ng = make(q, k)
    if not ng: continue
    k += 1; n['4行' if len(ng) == 4 else '2行'] += 1
    R.setdefault(classify(q), []).append(ng)
json.dump(R, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(n)
