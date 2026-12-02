"""行の読み（ひらがな2つ：前半・後半）から、歌のメロディ（VOICEVOX の楽譜）を作る。
テンポ96、ハ長調（=イ短調）のペンタトニック。1モーラ=16分音符、半分の終わりは4分音符のばす。"""
import random
BPM = 96; FPS = 93.75; STEP = 60 / BPM / 4  # 16分音符の秒
LEAD_STEPS = 4  # 頭の休み（1拍）
SMALL = set('ゃゅょぁぃぅぇぉゎ')
TRANSPOSE = -3  # 歌声の高さ（2026-12-02 に3半音下げた：ハ長調→イ長調）
PENTA = [m + TRANSPOSE for m in [57, 60, 62, 64, 67, 69, 72, 74, 76]]  # もとは A3 C4 D4 E4 G4 A4 C5 D5 E5
VOW = {}
for row in ['あかさたなはまやらわがざだばぱ', 'いきしちにひみ り ぎじぢびぴ', 'うくすつぬふむゆる ぐずづぶぷ', 'えけせてねへめ れ げぜでべぺ', 'おこそとのほもよろをごぞどぼぽ']:
    pass
def vowel(k):
    import unicodedata
    for v, s in (('a','あかさたなはまやらわがざだばぱぁゃゎ'),('i','いきしちにひみりぎじぢびぴぃ'),('u','うくすつぬふむゆるぐずづぶぷぅゅゔ'),('e','えけせてねへめれげぜでべぺぇ'),('o','おこそとのほもよろをごぞどぼぽぉょ')):
        if k[-1] in s: return v
    return None
VK = {'a': 'ア', 'i': 'イ', 'u': 'ウ', 'e': 'エ', 'o': 'オ'}
def kata(s): return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in s)
def morae(h):
    out = []
    for c in h:
        if c in SMALL and out and out[-1] not in ('ー', 'っ', 'ん'): out[-1] += c
        elif 'ぁ' <= c <= 'ゖ' or c == 'ー': out.append(c)
    # ー は前の母音に、を→オ、は通常どおり
    res = []; last = 'a'
    for m in out:
        if m == 'ー': res.append(VK[last]); continue
        v = vowel(m)
        if v: last = v
        res.append(kata(m).replace('ヲ', 'オ').replace('ヂ', 'ジ').replace('ヅ', 'ズ'))
    return res
def phrase(ms, rng, lo, hi, end_choices, start):
    """山なりの輪郭（上がって下りる）＋ときどき隣の音へ。終わりは決めた音に着地"""
    import math
    n = len(ms); notes = []; idx = start; peak = rng.choice([2, 2, 3])
    for i, m in enumerate(ms):
        if i == n - 1:
            cand = [PENTA.index(p) for p in end_choices if lo <= PENTA.index(p) <= hi]
            idx = min(cand, key=lambda c: abs(c - idx))
        else:
            base = start + round(peak * math.sin(math.pi * (i + .5) / max(2, n - 1)))
            if i % 2 == 0 or rng.random() < .3:
                idx = base + rng.choice([-1, 0, 0, 1])
            idx = max(lo, min(hi, idx))
        notes.append([PENTA[idx], m])
    return notes, idx
LET = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'えー びー しー でぃー いー えふ じー えいち あい じぇー けー える えむ えぬ おー ぴー きゅー あーる えす てぃー ゆー ぶい だぶりゅー えっくす わい ぜっと'.split()))
def clean(h):
    import re, unicodedata
    h = re.sub(r'[〈（(][^〉）)]*[〉）)]', '', h)
    h = unicodedata.normalize('NFKC', h).replace('/', 'ぱー')
    h = ''.join(LET.get(c.upper(), c) for c in h)
    return ''.join(c for c in h if 'ぁ' <= c <= 'ゖ' or c == 'ー')
def score(hA, hB, seed, chorus=False, fit2=False, male=False):
    """返り値: notes([[midi|None, frames, lyric]]), lead秒, bars"""
    rng = random.Random(seed)
    mA, mB = morae(clean(hA)), morae(clean(hB))
    lo, hi = (3, 8) if chorus else (2, 7)
    if male: lo, hi = 3, 6   # 男性の声（1オクターブ下で歌う）は楽に出せる音域（約140〜220Hz）だけを使う（声が裏返るのを防ぐ）
    A, idx = phrase(mA, rng, lo, hi, [m + TRANSPOSE for m in (67, 64, 74)], 4 if male else (5 if chorus else 4))
    B, _ = phrase(mB, rng, lo, hi, [m + TRANSPOSE for m in (60, 72, 69)], idx)
    hold = 4
    la = len(A) - 1 + hold; lb = len(B) - 1 + hold
    half = -(-(max(la, lb) + 1) // 8) * 8   # 半小節(8ステップ)単位 → 1行は小節単位
    lens = None
    if fit2 and la + 1 + lb <= 32:
        # 症例の組：1行を2小節（32ステップ）に収め、後半の終わりを2小節目の終わりにそろえる
        sb = max(la + 1, 32 - lb); lens = (sb, 32 - sb)
    total = sum(lens) if lens else half * 2
    # 楽譜（ステップ単位）→ フレーム（累積で丸めてズレを防ぐ）
    ev = [(None, LEAD_STEPS, '')]
    for part, L in zip((A, B), lens or (half, half)):
        used = 0
        for i, (p, m) in enumerate(part):
            d = hold if i == len(part) - 1 else 1
            ev.append((p, d, m)); used += d
        if L - used > 0: ev.append((None, L - used, ''))
    ev.append((None, 2, ''))
    notes = []; acc = 0.0; fr = 0
    for p, d, m in ev:
        acc += d * STEP; f = round(acc * FPS) - fr; fr += f
        notes.append([p, f, m])
    lead = round(LEAD_STEPS * STEP * FPS) / FPS
    return notes, lead, total // 16
if __name__ == '__main__':
    n, l, b = score('いがんにともなうしょーかかんせんこーによるはんぱつせいふくまくえんのちりょー', 'ちりょーわきんきゅーしゅじゅつ', 1)
    print(l, b, n[:8], len(n))
