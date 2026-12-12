"""asr_take.py の聞き取りと歌詞の読みを比べ、行ごとの「読みのうち聞き取れた割合」を返す（2026-12-13）。
実行: python3 asr_score.py 入力.json  （{"yomi": [行の読み…], "heard": [6秒ごとの聞き取り…]}）"""
import json, re, sys, difflib
import pyopenjtalk
BAD = re.compile(r'ご視聴|ありがとうございました|おやすみ|どうぞ|^(me)+$|^[んあぁ嗚呼唄\s]*$|音楽|字幕')

def ph(s):
    s = re.sub(r'[\s、。「」【】・!?！？…／]', '', s)
    return [p.lower() for p in pyopenjtalk.g2p(s).split() if p not in ('pau', 'cl', 'N')] if s else []

d = json.load(open(sys.argv[1], encoding='utf-8'))
# 区切りごとの聞き取りをつなげ（決まり文句の区切りは除く）、曲全体で歌詞の読みと突き合わせる
H = [p for h in d['heard'] if not (BAD.search((h or '').strip()) or len((h or '').strip()) <= 1) for p in ph(h)]
P, span = [], []
for y in d['yomi']:
    q = ph(y); span.append((len(P), len(P) + len(q))); P += q
hit = [False] * len(P)
for b in difflib.SequenceMatcher(None, P, H, autojunk=False).get_matching_blocks():
    for k in range(b.size): hit[b.a + k] = True
print(json.dumps([round(sum(hit[a:b]) / (b - a), 2) if b > a else None for a, b in span]))
