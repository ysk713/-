"""医学用語の読みの点検。data/rapgen.json の歌詞から、読み違いのおそれがある言葉を拾い出す（直しはしない）。

実行:  python3 kokushi-app/tools/yomi/check_yomi.py > 候補.tsv
拾うもの:
  ・漢字が続く言葉を pyopenjtalk が細かく分けて読み、その一部が1字の訓読み（膿→うみ、洞→ほら、溝→みぞ など）になっているもの
  ・pyopenjtalk の辞書に無く、1字ずつ読んでいるもの
ただし KFIX（yomi2.py）に読みが入っている言葉は除く。その読みが歌詞の読みに実際に入っているものだけ出す。
出力: 言葉 / 疑わしい読み / 出てくる行数 / 例（分野・歌詞）。人が見て、直すものを yomi2.py の KFIX に足す。
"""
import json, os, re, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yomi2 import KFIX
import pyopenjtalk

# 訓読みでも正しいことが多いもの（右眼、2週前、拡張型 など）
OKKUN = {'前=まえ', '右=みぎ', '左=ひだり', '型=がた', '耳=みみ', '膝=ひざ', '胸=むね', '主=ぬし', '手=て', '足=あし', '目=め', '口=くち', '首=くび', '腕=うで', '指=ゆび', '腰=こし', '肩=かた', '頃=ころ', '後=あと', '時=とき', '方=かた', '毎=ごと', '中=なか', '上=うえ', '下=した', '内=うち', '外=そと', '物=もの', '日=ひ', '月=つき'}
APP = os.path.dirname(os.path.dirname(HERE))
KAN = re.compile(r'[一-龯々]')
def hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)
def norm(s):   # 歌詞の読みは長音を「ー」で書くので、そろえる
    s = hira(s)
    s = re.sub(r'([おこそとのほもよろごぞどぼぽょ])う', r'\1ー', s)
    s = re.sub(r'([えけせてねへめれげぜでべぺ])い', r'\1ー', s)
    s = re.sub(r'([うくすつぬふむゆるぐずづぶぷゅ])う', r'\1ー', s)
    return s.replace('づ', 'ず').replace('を', 'を')

def runs(text):
    """KFIX に無い、漢字を含む連続（漢字・カナのひと続き）"""
    keys = sorted((k for k in KFIX if KAN.search(k)), key=len, reverse=True)
    t = text
    for k in keys:
        if k in t: t = t.replace(k, '　')
    return re.findall(r'[一-龯々ァ-ヶー]*[一-龯々][一-龯々ァ-ヶー]*', t)

def main():
    gen = json.load(open(os.path.join(APP, 'data', 'rapgen.json'), encoding='utf-8'))
    hits = defaultdict(list)
    for sub, gs in gen.items():
        if sub == '_hot': continue
        for g in gs:
            for l in g:
                text, yomi = l[0], l[1].replace(' ', '')
                for r in runs(text):
                    if len(r) < 2: continue
                    toks = pyopenjtalk.run_frontend(r)
                    if len(toks) < 2: continue
                    bad = []
                    for f in toks:
                        s, rd = f['string'], f['read']
                        # 1字の漢字を訓読み（2モーラ以上のかな、音読みらしくないもの）で読んでいる
                        if len(s) == 1 and KAN.match(s) and len(rd) >= 2 and not re.search(r'[ンウイツクキチャュョ]$|ョウ$|ュウ$|ャク$', rd) \
                                and f'{s}={hira(rd)}' not in OKKUN:
                            bad.append(f'{s}={hira(rd)}')
                        # 辞書に無く、1字ずつ読んでいる（品詞が「名詞」でも読みが1字分しかない）
                    if bad:
                        whole = norm(''.join(f['read'] for f in toks))
                        if whole and whole in norm(yomi):
                            hits[(r, ' '.join(bad), hira(''.join(f['read'] for f in toks)))].append((sub, text))
    rows = sorted(hits.items(), key=lambda kv: -len(kv[1]))
    print('言葉\t疑わしい字\t今の読み\t行数\t分野\t例')
    for (r, bad, rd), ex in rows:
        print(f'{r}\t{bad}\t{rd}\t{len(ex)}\t{ex[0][0]}\t{ex[0][1]}')
    print(f'# 候補 {len(rows)} 語', file=sys.stderr)

if __name__ == '__main__':
    main()
