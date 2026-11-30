"""厚生労働省の医師国家試験 問題PDF（文字を取り出せる年）を、アプリ用の JSON にする。
使い方: python3 parse_all.py 107 108 ... （txt/ と pages.txt がある場所で）"""
import re, json, sys, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PAGES = dict(l.split() for l in open(os.path.join(HERE, 'pages.txt')))
ZL = 'ａｂｃｄｅｆｇｈｉｊｋ'
AL = 'ABCDEFGHIJK'
ERA = {101: '平成19年', 106: '平成24年', 102: '平成20年', 103: '平成21年', 104: '平成22年', 105: '平成23年', 107: '平成25年', 108: '平成26年', 109: '平成27年', 110: '平成28年', 111: '平成29年', 112: '平成30年', 113: '平成31年', 114: '令和2年', 115: '令和3年', 116: '令和4年', 117: '令和5年', 118: '令和6年', 119: '令和7年', 120: '令和8年'}

def clean(s, pair=False):
    s = re.sub(r'\s*\S*\.smd\s+Page\s+\d+\s+\d+/\d+/\d+\s+\d+:\d+\s+v[\d.]+', '', s)
    s = re.sub(r'\s+[A-Za-z]{3,}[A-Za-z0-9]*-[A-Za-z0-9０-９\-]+(\s+[A-Za-z]{3,}[A-Za-z0-9]*-[A-Za-z0-9０-９\-]+)*\s*$', '', s)
    s = re.sub(r'\s+\d{1,3}\s*$', '', s) if re.search(r'[ぁ-んァ-ン一-龥]\s+\d{1,3}\s*$', s) and not re.search(r'(〜|-|以上|以下|基準)\s*\d{1,3}\s*$', s) else s
    toks = s.split()
    if 2 <= len(toks) <= 8 and all(len(t) == 1 and not t.isascii() for t in toks):
        return ''.join(toks)
    if pair:
        s = re.sub(r'(?<=[^\x00-\x7f]) {2,}(?=[^\x00-\x7f])', '\u3000', s)
    s = re.sub(r'[ \t]+', ' ', s).strip()
    s = re.sub(r'\s*[―－-]\s*\d{1,3}\s*[―－-]\s*$', '', s)
    s = re.sub(r'(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])', '', s)
    return s

def junk(l):
    return (re.search(r'\.indd|\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}', l)
            or re.match(r'^\s*[A-Za-z][A-Za-z0-9]{2,}-[A-Za-z0-9０-９\-]+\s*$', l)
            or re.match(r'^\s*[A-Z][A-Z0-9]{2,}[\-A-Z0-9]*\s*$', l)
            or re.match(r'^\s*\d+(\s+\d+)*\s*$', l)
            or re.match(r'^\s*([0-9]\s+){2,}[0-9]?\s*$', l) or re.match(r'^\s*[0-9]{1,3}\s*$', l)
            or re.match(r'^\s*[①-⑨]\s+[①-⑨]?\s*$', l))

def parse_block(path, blk):
    FOOT = re.compile(r'\s*\d{0,3}\s*(?:DKIX|HAP\d*doc)[\-0-9０-９A-Za-z]*-\s*\d{1,3}')
    raw = [l.replace('\f', '') for l in open(path, encoding='utf-8').read().split('\n')]
    lines = []
    for l in raw:
        if FOOT.search(l):
            l2 = FOOT.sub('', l)
            lines.append(('\x00' if l2.strip() else '') + l2.strip() if l2.strip() else '')
        else:
            lines.append(l)
    lines = [l for l in lines if not junk(l)]
    start = None
    for i, l in enumerate(lines):
        near = ''.join(lines[max(0, i - 3):i + 2])
        if re.match(r'^ {0,22}1\s+\S', l) and i > 5 and not re.search(r'選び|問題の数|解答方法|マーク', l) \
                and not re.search(r'（\s*例|例\s*\d\s*）|\(\s*例', near) and not re.match(r'^ {0,22}1\s+[0-9]\s', l) \
                and any(re.match(r'^\s*ａ\s', x) for x in lines[i + 1:i + 60]):
            start = i; break
    if start is None:
        return []
    out = []; nxt = 1; cur = None; case = None; rng = None; mode = None
    for l in lines[start:]:
        if not l.strip():
            continue
        m = re.search(r'次の文を読み、\s*([\d\s、,〜～]+?)\s*の問いに答えよ。?(.*)$', l)
        if m:
            nums = [int(x) for x in re.findall(r'\d+', m.group(1))]
            if nums:
                case = m.group(2); rng = (min(nums), max(nums)); mode = 'case'; continue
        m = re.match(r'^(?: {0,22}|\x00)(\d{1,3})\s+(\S.*)$', l)
        l = l.replace('\x00', '')
        if m and int(m.group(1)) == nxt:
            cur = {'blk': blk, 'n': nxt, 'q': m.group(2), 'c': [], 'case': case if rng and rng[0] <= nxt <= rng[1] else None}
            out.append(cur); nxt += 1; mode = 'q'; continue
        if mode == 'case':
            case += ' ' + l.strip(); continue
        if cur is None:
            continue
        m = re.match(r'^\s*([ａ-ｋ])\s+(.*)$', l)
        if m and ZL.index(m.group(1)) == len(cur['c']):
            cur['c'].append(m.group(2)); mode = 'c'; continue
        st = l.strip()
        if len(st) <= 4 and not re.search(r'[。、）)]$', st) and not re.match(r'^[0-9.,]+$', st):
            cur.setdefault('frag', []).append(st)
        if mode == 'c' and cur['c']:
            cur['c'][-1] += ' ' + l.strip()
        else:
            cur['q'] += ' ' + l.strip()
    return out

def answers(n):
    t = open(os.path.join(HERE, 'txt', f'{n}_ans.txt'), encoding='utf-8').read()
    return dict(re.findall(r'([A-I]\d{3})\s+([A-K]{1,5}|\d+)\b', t))

def build(n):
    ans = answers(n); res = []
    blocks = sorted(set(k[0] for k in ans))
    for blk in blocks:
        p = os.path.join(HERE, 'txt', f'{n}_{blk}.txt')
        if not os.path.exists(p):
            continue
        for q in parse_block(p, blk):
            key = f"{blk}{q['n']:03d}"; a = ans.get(key)
            it = {'id': f'{n}{key}', 'blk': blk, 'n': q['n'], 'q': clean(q['q']), 'c': [clean(x, True) for x in q['c']]}
            if q.get('case'): it['case'] = clean(q['case'])
            it['q'] = re.sub(r'ａｂｃｄｅ.*$', '', it['q']).strip()
            it['q'] = re.sub(r'[\s\u3000]*別[\s\u3000]*冊([\s\u3000]*No\.[\s\dA-ZＡ-Ｚ、,・〜①-⑩]*)?\s*$', '', it['q']).strip()
            if it['c']:
                it['c'][-1] = re.sub(r'[\s\u3000]*別[\s\u3000]*冊([\s\u3000]*No\.[\s\dA-ZＡ-Ｚ、,・〜①-⑩]*)?\s*$', '', it['c'][-1]).strip()
                it['c'] = ['t' + c[:-2].strip() if re.match(r'^（.*） t$', c) else c for c in it['c']]
            if it.get('case'):
                it['case'] = re.sub(r'[\s\u3000]*別[\s\u3000]*冊([\s\u3000]*No\.[\s\dA-ZＡ-Ｚ、,・〜①-⑩]*)?\s*$', '', it['case']).strip()
            if re.search(r'別[\s\u3000]*冊', it['q'] + it.get('case', '')): it['img'] = True
            if a and re.fullmatch(r'[A-K]{1,5}', a):
                it['a'] = [AL.index(x) for x in a]
            elif a:
                it['num'] = a
                m = re.search(r'解答：\s*([①②③④]+)\s*([^0-9\s]*)', it['q'])
                it['unit'] = m.group(2) if m else ''
                it['q'] = re.sub(r'解答：.*$', '', it['q']).strip()
            if not it['c'] and 'num' not in it:
                k = max(5, max(it.get('a', [4])) + 1)
                it['c'] = [f'（図{ZL[i]}）' for i in range(k)]; it['img'] = True; it['figc'] = True
            numc = sum(1 for c in it['c'] if len(re.findall(r'\d+(?:\.\d+)?', c)) >= 3 and not re.search(r'[ぁ-ん]{3}', c))
            if numc >= 3:
                m = re.search(r'(どれか。|求めよ。)(.+)$', it['q'])
                if m: it['th'] = m.group(2).strip(); it['q'] = it['q'][:m.end(1)]
                it['table'] = True
            # 取り出しが怪しいものは「要確認」（最初は出さない）
            bad = []
            if q.get('frag'): bad.append('frag')
            if 'a' in it and any(x >= len(it['c']) for x in it['a']): bad.append('ans')
            if 'num' not in it and not it.get('figc') and len(it['c']) < 4: bad.append('few')
            if len(it['q']) < 6: bad.append('short')
            if 'a' not in it and 'num' not in it: bad.append('noans')
            if any(len(c) > 160 for c in it['c']): bad.append('long')
            if any(re.search(r'どれか|[ａ-ｅ][\s\u3000]\S+[ａ-ｅ][\s\u3000]', c) for c in it['c']): bad.append('mix')
            if res and 'mix' in res[-1].get('chk', []) and res[-1]['blk'] == blk: bad.append('afterm')
            if re.search(r'(?<![0-9０-９.数半約])\s?(週間?前|日前|か月前|年前|時間前)', re.sub(r'(\d)\s+', r'\1', it.get('case', '') + it['q'])): bad.append('digit')
            if bad: it['chk'] = bad
            it['s'] = '必修' if (n >= 112 and blk in 'BE') or (n < 112 and blk in 'CFH') else ('臨床' if (it.get('case') or re.match(r'^\d+\s*(歳|か月|日|週)', it['q'])) else '一般')
            res.append(it)
    # 〈 〉が回ごとに別の記号の組（Í…Ö、Î…×、~…\x8b など。第113回は J…O も）に化けているのを戻す。
    # 英字の略語を囲んでいる記号の組をその回の本文から見つけ、その組だけを〈 〉にする
    if n == 113:
        for it in res:
            for k in ('q', 'case'):
                if it.get(k): it[k] = re.sub(r'(?<=[下大])[ü\x9d]', '腿', it[k])
            it['c'] = [re.sub(r'(?<=[下大])[ü\x9d]', '腿', c) for c in it['c']]
    KJ = lambda t: re.sub(r'(?<=末)[\u0080-\u02ff](?=[血神優])', '梢', re.sub(r'[\u0080-\u02ff](?=怠)', '倦', t))
    for it in res:  # 外字の倦・梢が記号になっているのを戻す
        it['q'] = KJ(it['q']); it['c'] = [KJ(c) for c in it['c']]
        if it.get('case'): it['case'] = KJ(it['case'])
    alltxt = ' '.join(it['q'] + ' ' + it.get('case', '') + ' ' + ' '.join(it['c']) for it in res)
    pc = Counter((m.group(1), m.group(3)) for m in re.finditer(r'([\u0080-\u02ff~])([a-z]?[A-Z][A-Za-z0-9\-]*)([\u0080-\u02ff])', alltxt))
    pairs = [p for p, k in pc.items() if k >= 2 and p[0] != p[1]] + ([('J', 'O')] if n == 113 else [])
    def fx(t):
        for a, b in pairs:
            t = re.sub(re.escape(a) + r'([^"' + re.escape(a + b) + r']{1,40}?)' + re.escape(b), r'〈\1〉', t)
        return t
    for it in res:
        it['q'] = fx(it['q']); it['c'] = [fx(c) for c in it['c']]
        if it.get('case'): it['case'] = fx(it['case'])
    if n == 119:  # 第119回は原本と照らした手直しを当てる
        src_ = open('/tmp/claude-0/-home-user/4d9f67a0-258b-5ed1-a1f9-6baf307d23d5/scratchpad/mhlw/parse.py', encoding='utf-8').read()
        ns = {}; exec(src_[src_.index('FIX = {'):src_.index('# 仕上げ')], ns)
        for it in res:
            for a, b in ns['FIX'].get(it['id'], []):
                if a in it['q']: it['q'] = it['q'].replace(a, b)
                else: print('  手直しを当てられない', it['id'], a[:20])
            if it.get('case'):
                for a, b in ns['CASEFIX']: it['case'] = it['case'].replace(a, b)
    title = f'第{n}回医師国家試験（{ERA.get(n, "")}）'
    src = PAGES[str(n)]
    json.dump({'title': title, 'year': n, 'source': src, 'questions': res},
              open(os.path.join(HERE, 'out', f'kokushi{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    got = Counter(r['blk'] for r in res); want = Counter(k[0] for k in ans)
    miss = {b: want[b] - got.get(b, 0) for b in want if want[b] != got.get(b, 0)}
    chk = sum(1 for r in res if r.get('chk')); img = sum(1 for r in res if r.get('img')); cs = sum(1 for r in res if r.get('case'))
    print(f'{n}: {len(res)}/{len(ans)}問  不足{miss or "なし"}  要確認{chk}  画像{img}  連問{cs}')

os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
for a in sys.argv[1:]:
    build(int(a))
