"""症例の問題文から「決め手の所見」を選ぶ（症例の組の2行目に使う）。
pick(q, a, k=2) … 短くした所見を最大 k 個（問題文の順）。決め手らしいものを優先する。
- 「〜を認める」「〜陽性」「〜を触知する」「〜を聴取する」など、あるものを言う文だけを使う（「認めない」「異常なし」は使わない）
- 体温・血圧・脈拍・SpO2 は、はずれた値のときだけ使う
- 答えや「診断」を言ってしまう文、検査値の羅列は使わない
- 1つ12字まで（2小節で歌える長さ）"""
import re
MAXLEN = 12
IMG = {'超音波': '超音波', 'エコー': 'エコー', 'CT': 'CT', 'MRI': 'MRI', '内視鏡': '内視鏡', 'エックス線': 'X線', 'X線': 'X線',
       '心電図': '心電図', '造影': '造影', '生検': '生検', '髄液': '髄液', '尿検査': '尿', '眼底': '眼底'}
DROP = ('軽度の', 'わずかに', 'やや', 'ごく', '明らかな', 'いずれも', 'ともに', 'とともに', 'および')

def _clean(s):
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[（(][^）)]*[）)]', '', s)
    for w in DROP: s = s.replace(w, '')
    return s.strip('、，,')

def _vitals(t):
    out = []
    m = re.search(r'体温\s*(\d+(?:\.\d)?)\s*℃', t)
    if m and (float(m.group(1)) >= 38.0 or float(m.group(1)) < 35.5): out.append((f'体温{m.group(1)}℃', 1.5 if float(m.group(1)) >= 39 else 1.1))
    m = re.search(r'血圧\s*(\d+)/(\d+)\s*mmHg', t)
    if m and (int(m.group(1)) < 90 or int(m.group(1)) >= 170): out.append((f'血圧{m.group(1)}', 1.6))   # 上の値だけ（「/」は歌詞の区切りとまぎれるため）
    m = re.search(r'脈拍\s*(\d+)/分(、\s*(不整))?', t)
    if m and (int(m.group(1)) >= 120 or int(m.group(1)) < 50): out.append((f'脈拍{m.group(1)}', 1.2))
    elif m and m.group(3): out.append(('脈拍不整', 1.5))
    m = re.search(r'SpO2\s*(\d+)\s*%', t)
    if m and int(m.group(1)) <= 92: out.append((f'SpO2 {m.group(1)}%', 1.5))
    return out

def _shorten(sent):
    """1文 → 短い所見（作れなければ None）"""
    s = _clean(sent)
    if re.search(r'認めない|認めず|異常はない|異常を|ではない|しない|なかった|ない$|正常|陰性|診断|疑|既往|以前|歳時|年前|か月前|週間前|日前|服用|内服|投与|処方|喫煙|飲酒|家族|手術を受け|切除し', s): return None
    if re.search(r'[：:]', s): return None   # 検査値の羅列（陽性の項目は _labs で拾う）
    s = re.sub(r'(最大径|直径|長径|径)?[0-9.〜~\-]+\s*(個|cm|mm|か所|箇所|本)の?', '', s)   # 数の言い方は外す
    mod = ''
    for k, v in IMG.items():
        if k in s: mod = v; break
    m = re.search(r'(?:^|[、で])([^、。で]{2,20}?)(を認める|を認めた|を認め|が見られる|がみられる|を触知する|を触れる|を聴取する|を聴取した|が陽性|陽性)$', s)
    if not m:
        return None
    body, tail = m.group(1), m.group(2)
    if '陽性' in tail: body = body + '陽性'
    elif '触' in tail: body = body + 'を触知'
    elif '聴取' in tail: body = body + 'を聴取'
    body = re.sub(r'^(検査で|検査では|では|で|は|も|が|を|の|に)', '', body)
    body = re.sub(r'(と|や|など)$', '', body).replace('での', 'で')
    if re.search(r'次第に|徐々に|縮小|改善|悪化|消失|所見$|の(左|右)側に|^(左|右)側の', body): return None
    if mod and mod not in body and len(mod) + 1 + len(body) <= MAXLEN: body = f'{mod}で{body}'
    for w in ('高度の', '著明な', '多数の', '多発する', '散在する', '広範な', '不整な'):
        if len(body) <= MAXLEN: break
        body = body.replace(w, '')
    if len(body) > MAXLEN or len(body) < 2: return None
    if re.search(r'[0-9０-９]', body) and not re.search(r'℃', body): return None   # 数字入りは歌いにくい
    return body

def _labs(s):
    """「免疫血清学所見：HBs抗原陽性、…」の陽性の項目"""
    s = re.sub(r'\s+', '', s)
    if not re.search(r'[：:]', s): return []
    s = re.sub(r'[（(][^）)]*[）)]', '', s)
    return [x for x in re.findall(r'(?:^|[：:、，])([^：:、，]{1,10}陽性)', s) if not re.search(r'[0-9]', x)]

def pick(q, a, k=2):
    t = q['q']
    sents = [x for x in re.split(r'。', t) if x]
    last = len(sents) - 1
    cands = []   # (所見, 点, 順)
    for i, s in enumerate(sents[1:last], 1):
        if a and a.replace(' ', '') in re.sub(r'\s+', '', s): continue   # 答えを言ってしまう文
        for f in _labs(s):
            if not (a and a.replace(' ', '') in f): cands.append((f, 1.8, i))
        f = _shorten(s)
        if not f: continue
        sc = 1.0
        if any(k_ in s for k_ in IMG): sc += 1.0      # 画像・検査の所見は決め手になりやすい
        if re.search(r'陽性|著明|高度|多発|腫瘤|狭窄|拡張|浮腫|黄染|紅斑|雑音|圧痛|硬結|結節|出血|石灰化|空洞|陰影|欠損', f): sc += 0.5
        cands.append((f, sc, i))
    for f, sc in _vitals(t): cands.append((f, sc, 0.5))
    # 同じ言葉の重なりは1つに
    seen, uniq = set(), []
    for c in sorted(cands, key=lambda c: (-c[1], c[2])):
        if c[0] in seen: continue
        seen.add(c[0]); uniq.append(c)
    top = sorted(uniq[:k], key=lambda c: c[2])
    return [c[0] for c in top]
