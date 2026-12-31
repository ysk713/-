"""ACE-Step 1.5 で、歌声つきの完成曲（伴奏＋ラップ）を作る。1分野1曲の試作（2026-12-06）。
やり方は statrap-project/tools/ace_song.py と同じ（ACE-Step が歌詞を歌い、歌詞の各行の歌い出し時刻（LRC）も出す）。
歌詞は data/rapgen.json の過去問の組（2行の組）から、分野ごとに決まった順で選ぶ。歌わせるのは読み（ひらがな）で、
漢字の読み間違いを防ぐ。医学用語を正しく歌えているかは、1曲ずつ聞いて確かめること。

実行（ACE-Step の venv の python で。ほかに ACE-Step が動いていないときに）:
  ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python kokushi-app/tools/ace/ace_song.py [分野 ...] [--groups 6] [--male] [--takes 3] [--redo] [--fix]
  --fix は分野を直したあと、その分野に無い過去問が入った曲だけ作り直す（ジャンルと声はそのまま）
  --takes 3 で1分野3曲（2曲目・3曲目はランダムなジャンルと声、歌詞は別の過去問）
出力: kokushi-app/tools/ace/songs-raw/<id>.mp3、songs.json {分野:{file,bpm,dur,lines:[{text,yomi,qid}],marks,lrc}}、
      確認用の歌詞 songs-raw/<id>.txt（リポジトリには入れない）
"""
import json, os, re, sys, random, hashlib, time
import new_styles   # 増やす160曲のジャンル・声・歌い方（2026-12-30）

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
OUT = os.environ.get("ACE_OUT") or os.path.join(HERE, "songs-raw")   # ACE_OUT：増やす曲を、いまの曲と混ざらない別の場所に作る（2026-12-30）
ACE = os.path.expanduser("~/AIworkplace/tools-ext/ACE-Step-1.5")
BPM = 96
SUBJECTS = ["必修", "循環器", "呼吸器", "消化器", "腎・泌尿器", "内分泌・代謝", "血液", "神経", "感染症", "小児",
            "産婦人科", "精神", "公衆衛生", "整形外科", "眼科", "耳鼻咽喉科", "皮膚科"]
CAPTION = {
    "f": ("Japanese hip hop, boom bap beat, confident female rapper, clear articulate Japanese rap vocals, "
          "rhythmic flow, punchy drums, warm bass, mellow piano, educational rap"),
    "m": ("Japanese hip hop, boom bap beat, confident male rapper, clear articulate Japanese rap vocals, "
          "rhythmic flow, punchy drums, deep bass, vinyl texture, educational rap"),
}
# 1分野3曲（--takes 3）のときの2曲目・3曲目のジャンル。分野ごとにランダムに2つ選ぶ（分野名で決まるので、作り直しても同じ）。
# rap=True はラップ、False はメロディで歌う。{v} に female / male が入る
SONG_GENRES = {
    "lofi":    (True,  "Japanese lofi hip hop, chill {v} rapper, relaxed laid back flow, dusty drums, warm rhodes piano, vinyl crackle, clear Japanese vocals"),
    "trap":    (True,  "Japanese trap, heavy 808 bass, fast hi-hat rolls, dark synths, confident {v} rapper, clear Japanese rap vocals"),
    "jazz":    (True,  "jazz hip hop, upright bass, smooth saxophone, swing drums, smooth {v} rapper, clear Japanese rap vocals"),
    "wa":      (True,  "Japanese traditional fusion hip hop, koto, shamisen, taiko drums, {v} rapper, clear Japanese rap vocals"),
    "jpop":    (False, "upbeat J-pop, bright synths, punchy drums, catchy melody, energetic {v} vocals singing in Japanese"),
    "rock":    (False, "Japanese rock, energetic distorted electric guitars, driving drums, powerful {v} vocals singing in Japanese"),
    "edm":     (False, "Japanese EDM pop, four on the floor kick, sidechain synths, energetic {v} vocals singing in Japanese"),
    "reggae":  (False, "Japanese reggae, offbeat guitar skank, deep bass, laid back {v} vocals singing in Japanese"),
    "funk":    (False, "funky Japanese pop, slap bass, clean guitar cutting, brass hits, groovy {v} vocals singing in Japanese"),
    "citypop": (False, "Japanese city pop, 80s style, smooth electric piano, groovy bass, smooth {v} vocals singing in Japanese"),
}
# 男女の掛け合い（2026-12-15 利用者の希望）：男性がラップ、女性がバラードで歌う。問題と答えの2行は男性のラップ、解説の行は女性の歌。
# 作り直すときに DUET=<曲の一覧の JSON> で指定した曲だけこのジャンルにする（声は "mf"）
DUET_CAPTION = ("Japanese hip hop duet, male rapper and female singer trading parts, the male raps the verses with a clear confident flow, "
                "the female sings soft emotional ballad melodies, piano and strings, punchy drums, clear Japanese vocals")


SONGS_PER = {s: 20 for s in SUBJECTS}   # 1分野3曲のときも、全分野20曲にする（2026-12-30 利用者の希望。それまでは10曲）
SONGS_PER.update({"必修": 25, "公衆衛生": 25})   # 必修と公衆衛生は25曲（2026-12-30 利用者の希望。それまでは20曲）
NEW = os.path.join(HERE, "new_songs.json")   # 増やした曲の過去問の割り当て（new_songs.py で作る）
NEW_LY = os.path.join(HERE, "new_lyrics.json")   # 使える歌詞が足りない22曲のために新しく書いた歌詞 {曲のキー: [{text, yomi, qid}…]}（2026-12-30。行の終わりの母音をそろえて韻を踏む）


def plan(sub, takes):
    """分野の曲の一覧 [(key, take, genre, voice)]。1曲目はこれまでのヒップホップ（女性）、2曲目からはランダムなジャンルと声"""
    if takes > 1:
        takes = max(takes, SONGS_PER.get(sub, 0))
    rng = random.Random("genre-" + sub)
    gs = rng.sample(sorted(SONG_GENRES), min(len(SONG_GENRES) - 1, max(0, takes - 1)))
    out = [(sub, 1, "hiphop", "f")]
    for t, g in enumerate(gs, 2):
        out.append((f"{sub}#{t}", t, g, rng.choice("fm")))
    # 11曲目からは、ヒップホップも入れた全ジャンルからもう一度選ぶ（10曲目までは前と同じ並びのまま）
    rng2 = random.Random("genre2-" + sub)
    t = len(out)
    while t < takes:
        for g in rng2.sample(["hiphop"] + sorted(SONG_GENRES), len(SONG_GENRES) + 1):
            t += 1
            out.append((f"{sub}#{t}", t, g, rng2.choice("fm")))
    return out[:takes]


os.environ.setdefault("ACESTEP_LM_BACKEND", "mlx")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def with_rhyme(g):
    """韻を踏んでいない組（「さあ考えろ／答えは」「声に出せ／【答え】」で終わる症例など）の最後を、new_rhyme.json の韻を踏んだ解説に入れかえる（2026-12-30 利用者の希望：韻を大事に）"""
    p = os.path.join(HERE, "new_rhyme.json")
    r = (json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}).get(str(g[0][4]))
    if not r:
        return g
    g = [list(x) for x in g]
    if r["q"]:   # 「問い／【答え】」の1行にまとめ、空いた行に解説を入れる
        g[-2][0], g[-2][1] = r["q"] + "／" + g[-1][0].split("／")[1].strip(), r["qy"] + " ／ " + g[-1][1].split("／")[1].strip()
    g[-1][0], g[-1][1] = "／".join(r["e"]), " ／ ".join(r["ey"])
    return g


def pick_lines(sub, n_groups, take=1, avoid=None):
    """分野の2行の組から n_groups 組を選ぶ（分野名で決まる順。毎回同じ組になる）。1行を前半・後半の2行に分けて歌う。
    take 曲目は、その順の次の n_groups 組（曲ごとに別の過去問になる）"""
    gen = json.load(open(os.path.join(APP, "data", "rapgen.json"), encoding="utf-8"))
    if avoid is None and os.path.exists(NEW_LY):   # 新しく書いた歌詞だけで作る曲
        ly = json.load(open(NEW_LY, encoding="utf-8")).get(f"{sub}#{take}")
        if ly:
            return [dict(l) for l in ly]
    want = (json.load(open(NEW, encoding="utf-8")) if os.path.exists(NEW) else {}).get(f"{sub}#{take}")
    if avoid is None and want is None and take > (20 if sub in ("必修", "公衆衛生") else 10):
        return []   # 増やす曲で、まだ過去問を割り当てていないもの（歌詞が足りない）は作らない
    groups = [g for g in gen.get(sub, []) if len(g) == 2]
    rng = random.Random("ace-" + sub)
    rng.shuffle(groups)
    lines = []
    if avoid is not None:   # 作り直し（--fix）：同じ分野のほかの曲で使っている過去問を避けて、先頭から選ぶ
        groups = [g for g in groups if str(g[0][4]) not in avoid]
        take = 1
    # 過去問の組が足りない分野（10曲×6組＝60組に満たない）は、最初の組に戻って使う（別のジャンルでもう一度歌う）
    if groups and n_groups * take > len(groups):
        pick = [groups[(n_groups * (take - 1) + i) % len(groups)] for i in range(min(n_groups, len(groups)))]
    else:
        pick = groups[n_groups * (take - 1):n_groups * take]
    if avoid is None and want is not None:   # 割り当てた過去問の順に使う（4行の症例の組も使う）
        by = {str(g[0][4]): g for g in gen.get(sub, [])}
        pick = [with_rhyme(by[q]) for q in want]
    for g in pick:
        qid = g[0][4]
        for x in g:
            text = [t.strip() for t in x[0].split("／")]
            yomi = [t.strip() for t in x[1].split("／")]
            if len(text) != 2 or len(yomi) != 2:
                text, yomi = [x[0]], [x[1].replace("／", " ")]
            for t, y in zip(text, yomi):
                lines.append({"text": t, "yomi": y, "qid": qid})
    return shorten(lines) if avoid is None and want is not None else lines


def shorten(lines):
    """増やす曲の長すぎる行を、new_short.json {過去問の番号: {元の行: [短い行, 読み]}} の短い言い方に替える（2027-01-01。詰めて歌うと言葉が抜けるため。目安は18拍まで）"""
    p = os.path.join(HERE, "new_short.json")
    short = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    for l in lines:
        s = short.get(str(l["qid"]), {}).get(l["text"])
        if s:
            l["text"], l["yomi"] = s
    return lines


def new_yomi(sub, l):
    """曲の1行（text, yomi, qid）の読みを、今の rapgen.json から取り直す（見つからなければ元のまま）"""
    gen = json.load(open(os.path.join(APP, "data", "rapgen.json"), encoding="utf-8"))
    for g in gen.get(sub, []):
        if str(g[0][4]) != str(l["qid"]):
            continue
        for x in g:
            text = [t.strip() for t in x[0].split("／")]
            yomi = [t.strip() for t in x[1].split("／")]
            if len(text) != 2 or len(yomi) != 2:
                text, yomi = [x[0]], [x[1].replace("／", " ")]
            for t, y in zip(text, yomi):
                if t == l["text"]:
                    return y
    return l["yomi"]


def add_calm(lines, key, meta):
    """作り直す曲の途中（過去問の組と組の間のどこか1か所）に、試験前の不安を和らげるメッセージ（calm.json）を1組（短い4行）入れる。もう入っている曲はそのまま。
    過去問ではないので qid は None（アプリでは「解く」ボタンが出ない）。CALM=0 で入れない（2026-12-16 利用者の希望。医師の心得は入れない）"""
    if os.environ.get("CALM") == "0" or any(l.get("calm") is not None for l in lines):
        return lines
    calm = json.load(open(os.path.join(HERE, "calm.json"), encoding="utf-8"))
    used = [l["calm"] for m in meta.values() for l in m["lines"] if l.get("calm") is not None]
    rng = random.Random("calm-" + key)
    pool = range(int(os.environ.get("CALM_FROM", "0")), len(calm))   # CALM_FROM：この番号より後の（新しく書いた）ものだけから選ぶ
    few = min(used.count(i) for i in pool)   # ほかの曲で使っていないものから選ぶ
    c = rng.choice([i for i in pool if used.count(i) == few])
    x = calm[c]
    new = [{"text": t, "yomi": y, "qid": None, "calm": c} for a, b in ((0, 1), (2, 3)) for t, y in zip(x[a].split("／"), x[b].split("／"))]
    cuts = [i for i in range(1, len(lines)) if lines[i]["qid"] != lines[i - 1]["qid"]]
    cuts = cuts[1:] or cuts or [len(lines)]   # 最初の1問のすぐあとは避ける
    at = rng.choice(cuts)
    return lines[:at] + new + lines[at:]


def add_kokoro(lines, key, meta):
    """KOKORO=1 のとき、作り直す曲の途中（過去問の組と組の間で、安心メッセージとは別の所）に、新しく書いた医師の心得（kokoro.json）を1組（短い4行）入れる（2026-12-25）。
    過去問ではないので qid は None。ほかの曲でまだ使っていないものから選ぶ。もう入っている曲はそのまま"""
    if os.environ.get("KOKORO") != "1" or any(l.get("kokoro") is not None for l in lines):
        return lines
    kk = json.load(open(os.path.join(HERE, "kokoro.json"), encoding="utf-8"))
    used = [l["kokoro"] for m in meta.values() for l in m["lines"] if l.get("kokoro") is not None]
    rng = random.Random("kokoro-" + key)
    pool = range(int(os.environ.get("KOKORO_FROM", "0")), len(kk))   # KOKORO_FROM：この番号より後の（新しく書いた）ものだけから選ぶ（2026-12-28。画像問題の曲で使った心得は meta に無いので、古いものが選ばれることがあった）
    few = min(used.count(i) for i in pool)
    c = rng.choice([i for i in pool if used.count(i) == few])
    x = kk[c]
    new = [{"text": t, "yomi": y, "qid": None, "kokoro": c} for a, b in ((0, 1), (2, 3)) for t, y in zip(x[a].split("／"), x[b].split("／"))]
    cuts = [i for i in range(1, len(lines)) if lines[i]["qid"] != lines[i - 1]["qid"] and lines[i]["qid"] is not None and lines[i - 1]["qid"] is not None]
    cuts = cuts[1:] or cuts or [len(lines)]
    at = rng.choice(cuts)
    return lines[:at] + new + lines[at:]


def lyrics_for(lines, rap=True):
    """前奏・間奏を短くするため（2026-12-07 利用者の希望）、[Intro] や区切りを付けず、全部の行を1つの歌の区切りにまとめる"""
    if rap == "duet":
        # 過去問ごとに、問題・答えの2行は男性のラップ、残りの行は女性のバラード
        out, prev, k = [], None, 0
        for l in lines:
            k = k + 1 if l["qid"] == prev else 0; prev = l["qid"]
            tag = "[Verse - male rap]" if k < 2 else "[Chorus - female vocal, ballad]"
            if not out or out[-1] != tag and (k == 0 or k == 2):
                out.append(tag)
            out.append(sing_text(l["yomi"], l["text"]))
        return "\n".join(out)
    if isinstance(rap, tuple):   # 増やす曲（new_styles.py）：問題の側と、答え・解説の側で区切りを変える
        out, prev = [], None
        for l, s in zip(lines, new_styles.sections(lines, rap)):
            if s != prev:
                out.append(rap[s]); prev = s
            out.append(sing_text(l["yomi"], l["text"]))
        return "\n".join(out)
    out = ["[Verse - rap]" if rap else "[Verse]"]
    out += [sing_text(l["yomi"], l["text"]) for l in lines]
    return "\n".join(out)


H2K = str.maketrans({chr(c): chr(c + 0x60) for c in range(0x3041, 0x3097)})
K2H = str.maketrans({chr(c + 0x60): chr(c) for c in range(0x3041, 0x3097)})


_TOK = None
VOWEL = {c: v for v, cs in {"あ": "あかさたなはまやらわがざだばぱゃぁ", "い": "いきしちにひみりぎじぢびぴぃ", "う": "うくすつぬふむゆるぐずづぶぷゅぅ",
                            "え": "えけせてねへめれげぜでべぺぇ", "お": "おこそとのほもよろをごぞどぼぽょぉ"}.items() for c in cs}


def broken(s):
    """ACE の歌詞トークン（Qwen3）に渡したとき、文字の途中で割れる数。割れた字は別の音に化けやすい（リドカイン→ヨドカイン。2026-12-30 予備試験で見つけ、国試でも確認）"""
    global _TOK
    if _TOK is None:
        from tokenizers import Tokenizer
        _TOK = Tokenizer.from_file(os.path.join(ACE, "checkpoints", "Qwen3-Embedding-0.6B", "tokenizer.json"))
    return sum("\ufffd" in _TOK.decode([i]) for i in _TOK.encode(s).ids)


def nobar(w):
    """のばす音「ー」を、前の字の母音の字に替える（音は同じ。シー→シイ）"""
    out = ""
    for c in w:
        v = VOWEL.get(out[-1:].translate(K2H)) if c == "ー" else None
        out += (v.translate(H2K) if "ァ" <= out[-1] <= "ヶ" else v) if v else c
    return out


PART = ("から", "まで", "には", "でわ", "なら", "わ", "お", "を", "え", "が", "の", "に", "と", "で", "も", "や")
_SP = {}


def spell_word(w):
    """1語を、文字の途中で割れない書き方にする（ひらがな・カタカナ・のばす音の書き方だけを変え、読みの音は変えない）。割れなければそのまま"""
    if w in _SP:
        return _SP[w]
    cand = [w]
    for x in (w, nobar(w)):
        h, k = x.translate(K2H), x.translate(H2K)
        cand.append(x)
        # 助詞を残して本体だけカタカナ → 全部カタカナ → 頭の1字だけカタカナ → 全部ひらがな（「は」は「わ」と歌われるのでカタカナのまま）
        cand += [k[:-len(p)] + h[-len(p):] for p in PART if h.endswith(p) and len(h) > len(p) + 1]
        cand += [k, k[:1] + h[1:].replace("は", "ハ"), h.replace("は", "ハ")]
        cand += [k[:i] + h[i:].replace("は", "ハ") for i in range(2, len(k))] + [h[:i].replace("は", "ハ") + k[i:] for i in range(1, len(k))]
    _SP[w] = min(cand, key=lambda c: broken("　" + c))   # 同じ数なら先のもの
    return _SP[w]


SING = "now"   # 渡し方。main が環境変数 SING（例 now,kobun＝1回ごとに替える）で切り替える


def sing_kobun(y):
    """古文式の渡し方（2026-12-31。kobun-project/docs/yomi-no-watashikata.md の sing() を国試の読みに合わせたもの。利用者「日本語の読み方は、ラップで古文が一番正確なのでそのやり方を学んで」）。
    全部ひらがな／「ー」は母音の字（え段は い、お段は う）／語の途中の「は」だけ「ハ」／空白のあとのラ行は前の語につなぐ（行の頭はそのまま）／「し」の後の ぎ・ぜ はカタカナ／助詞の「を」は「お」。
    区切りの空白は、字が割れにくい全角にする（古文は半角）"""
    out = ""
    for c in y.translate(K2H):
        v = VOWEL.get(out[-1:]) if c == "ー" else None
        out += {"え": "い", "お": "う"}.get(v, v) if v else c
    s = re.sub("[ 　]+", " ", out.replace("を", "お")).strip()
    s = re.sub(r" (?=[らりるれろ])", "", s)
    s = re.sub(r"(?<=[ぁ-ゖ])は", "ハ", s)
    s = s.replace("しぎ", "しギ").replace("しぜ", "しゼ").replace("まったく", "マッタク").replace("えいえん", "エイエン")
    s = re.sub(r"^むらさき", "むうらさき", re.sub(r" (?=むらさき)", "", s))
    return s.replace(" ", "　")


def sing_text(y, text=""):
    """ACE に渡す歌詞。語の間を全角空白にし（半角空白は次の字とくっついて割れる）、割れる語は書き方を変える（2026-12-30）。SPELL=0 で前の渡し方"""
    if SING == "kobun":
        return sing_kobun(y)
    s = sing_text0(y, text)
    return s if os.environ.get("SPELL") == "0" else "　".join(spell_word(w) for w in re.split("[ 　]+", s) if w)


def sing_text0(y, text=""):
    """ACE に渡す歌詞。助詞の「は」は読みで「わ」にしてあるので、残る「は」は語の中の「は」（肺炎・背部など）。
    ひらがなの「は」だと ACE が「わ」と歌うことがあるので、カタカナの「ハ」で渡す（2026-12-09）"""
    # KANA_MODE=hira：読みのひらがなをそのまま渡す。kata：全部カタカナで渡す。ほか（mix）：下の手直しをして渡す（2026-12-15 比べるため）
    mode = os.environ.get("KANA_MODE", "mix")
    if mode == "hira":
        return y
    if mode == "kata":
        return y.translate(H2K)
    # 「ください」は ACE が「くさい」と「だ」を飛ばすので、「くだ さい」と区切って渡す（2026-12-09）
    # 「りはびり」「りは」は「は」だけ「ハ」にすると ACE が頭の「り」を飛ばして「はびり」と歌うので、語ごとカタカナで渡す（2026-12-15 利用者の指摘）
    y = re.sub(r"りは(?=びり|で|わ|\s|$)", "リハ", y).replace("リハびり", "リハビリ")
    y = y.replace("ください", "くだ さい").replace("は", "ハ")
    # ACE が崩して歌う語は、その語を含む語ごとカタカナで渡す（語の途中だけカタカナにすると頭の音を飛ばすことがあるため）。2026-12-15 利用者の指摘：
    # りすく→よすく、ろーしゅつ→でっしゅつ、しひょー→しのう、るびー→のびー、かんそく→けんそく（逆の意味）、べっど→飛ばす、しぼー→しおう
    # 2026-12-30 利用者の指摘：「優先度が 低いのは」→「ゆうせん」の後が崩れて聞き取れない、「労働が」→「れーどうが」。歌詞では言いかえ（後で いい、働きすぎ）、出る曲は検査で必ず見る
    HARD = ("りすく", "ろーしゅつ", "しひょー", "るびー", "かんそく", "べっど", "しぼー", "ほハば")
    y = " ".join(w.translate(H2K) if any(h in w for h in HARD) else w for w in y.split(" "))
    # 「ふぁ」「てぃ」など小さい ぁぃぅぇぉ の入った外来語は、ひらがなだと「ふあ」と分けて歌うので、その語をカタカナで渡す（2026-12-09 セファゾリン）
    y = " ".join(w.translate(H2K) if re.search(r"[ぁぃぅぇぉ]", w) else w for w in y.split(" "))
    # ら行で始まる語は、ACE が頭の音を崩して歌うことが多い（りすく→よすく、るびー→のびー、れんぞく→やんぞく、れーせー→やせい、ろーしゅつ→でっしゅつ）。
    # 語ごとカタカナで渡す（語の途中だけカタカナにすると、リハびり→はびり のように頭を飛ばすため。2026-12-15 利用者の指摘）
    y = " ".join(w.translate(H2K) if re.match(r"[らりるれろラリルレロ]", w) else w for w in y.split(" "))
    # ひらがなの長音「ー」は ACE が崩して歌うことがある（れーせー→やせい、ろーしゅつ→でっしゅつ、しひょー→しのう）ので、
    # ふつうの書き方に戻して渡す：え段＋ー → い、お段＋ー → う（れいせい・ろうしゅつ。2026-12-15 利用者の指摘）
    y = re.sub(r"([えけげせぜてでねへべぺめれ])ー", r"\1い", y)
    y = re.sub(r"([おこごそぞとどのほぼぽもよろょ])ー", r"\1う", y)
    # 5音以下の短い行（「ぽりお」など答えだけの行）は、頭の音を飛ばしやすいので、全部カタカナで渡す（2026-12-09）
    # 答えだけの短い行（【収縮性心膜炎】など12音以下）も、途中を崩したり飛ばしたりするので全部カタカナで渡す（2026-12-15 利用者の指摘）
    n = len(re.sub(r"[\sゃゅょぁぃぅぇぉャュョァィゥェォ]", "", y))
    if n <= 5 or (re.fullmatch(r"\s*【[^】]*】\s*", text or "") and n <= 12):
        y = y.translate(H2K)
    return y


def parse_lrc(lrc):
    res = []
    for ln in lrc.splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)", ln.strip())
        if m:
            res.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3).strip()))
    return res


def norm(s):
    return re.sub(r"[\s、。「」]", "", s).translate(K2H)


def cram(lines, marks):
    """歌い飛ばしの目安：歌い出しの間隔に対して字数が多すぎる行（1秒8音超え）の、超えた分の合計。0なら詰め込みなし。歌い出しが取れないときは大きな値"""
    if not marks or sum(m is not None for m in marks) < len(lines) * .7:
        return 99.0
    sc = 0.0
    for i, l in enumerate(lines):
        nx = next((marks[j] for j in range(i + 1, len(marks)) if marks[j] is not None), None)
        if marks[i] is None or nx is None:
            continue
        n = len(re.sub(r"[\s／【】、。・]", "", l["yomi"] or l["text"]))
        if n >= 6:
            sc += max(0.0, n / max(nx - marks[i], .2) - 8)
    return sc


def marks_for(lines, lrc):
    """LRC の各行を歌詞の行に対応づける（文字の一致で前から順に）。見つからない行は前後から補間"""
    ents = [(t, norm(x)) for t, x in parse_lrc(lrc) if norm(x)]
    marks, j = [], 0
    for l in lines:
        key = norm(l)[:6]
        hit = None
        for k in range(j, min(j + 6, len(ents))):
            if ents[k][1][:6] == key or key[:4] in ents[k][1] or ents[k][1][:4] in norm(l):
                hit = k
                break
        if hit is None:
            marks.append(None)
        else:
            marks.append(round(ents[hit][0], 2)); j = hit + 1
    # 補間
    known = [(i, m) for i, m in enumerate(marks) if m is not None]
    for i, m in enumerate(marks):
        if m is None and known:
            prev = max([k for k in known if k[0] < i], default=None, key=lambda k: k[0])
            nxt = min([k for k in known if k[0] > i], default=None, key=lambda k: k[0])
            if prev and nxt:
                marks[i] = round(prev[1] + (nxt[1] - prev[1]) * (i - prev[0]) / (nxt[0] - prev[0]), 2)
            elif prev:
                marks[i] = round(prev[1] + 4 * (i - prev[0]), 2)
            elif nxt:
                marks[i] = max(0, round(nxt[1] - 4 * (nxt[0] - i), 2))
    return marks


def main():
    global SING
    styles = os.environ.get("SING", "now").split(",")
    args = sys.argv[1:]
    n_groups = int(args[args.index("--groups") + 1]) if "--groups" in args else 6
    voice = "m" if "--male" in args else "f"
    takes = int(args[args.index("--takes") + 1]) if "--takes" in args else 1
    names = [a for a in args if a in SUBJECTS] or SUBJECTS
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "songs.json")
    meta = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    todo = [p for s in names for p in plan(s, takes) if "--redo" in args or p[0] not in meta]
    avoid = {}
    if "--fix" in args:
        # 分野を直したあと（tools/lyrics/reclassify.py）：その分野にもう無い過去問が入っている曲だけ作り直す
        gen = json.load(open(os.path.join(APP, "data", "rapgen.json"), encoding="utf-8"))
        bad = []
        for k, m in meta.items():
            sub = k.split("#")[0]
            ok = {str(g[0][4]) for g in gen.get(sub, [])}
            if any(l["qid"] and str(l["qid"]) not in ok for l in m["lines"]):
                bad.append(k)
        for k in bad:
            sub = k.split("#")[0]
            avoid[k] = {str(l["qid"]) for k2, m in meta.items() if k2.split("#")[0] == sub and k2 not in bad for l in m["lines"]}
        # 同じ分野で2曲以上作り直すときに重ならないよう、順に使った過去問を足していく
        todo = [p for s in names for p in plan(s, 3) if p[0] in bad]
        print("作り直す曲:", bad, flush=True)
    relines = set()
    if "--relines" in args:
        # 読みを直したあと：指定した曲だけ、同じ過去問の行のまま、今の rapgen.json の読みで作り直す
        relines = set(json.load(open(args[args.index("--relines") + 1], encoding="utf-8")))
        todo = [p for s in names for p in plan(s, max(takes, 3)) if p[0] in relines]
    if "--only" in args:   # 決めた曲だけを、この順に作る（増やす曲。ACE_OUT の songs.json にもうある曲は作らない）
        only = json.load(open(args[args.index("--only") + 1], encoding="utf-8"))
        by = {p[0]: p for s in SUBJECTS for p in plan(s, 25)}
        todo = [by[k] for k in only if "--redo" in args or k not in meta]
    if takes == 1 and voice == "m":
        todo = [(k, t, g, "m") for k, t, g, v in todo]
    duet = set(json.load(open(os.environ["DUET"], encoding="utf-8"))) if os.environ.get("DUET") else set()
    print(f"作る曲 {len(todo)} 曲", flush=True)
    if not todo:
        return
    sys.path.insert(0, ACE)
    os.chdir(ACE)
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    ck = os.path.join(ACE, "checkpoints")
    dit, llm = AceStepHandler(), LLMHandler()
    print(dit.initialize_service(project_root=ACE, config_path="acestep-v15-turbo", device="mps")[0][:200], flush=True)
    print(llm.initialize(checkpoint_dir=ck, lm_model_path="acestep-5Hz-lm-1.7B", backend="mlx", device="mps")[0][:200], flush=True)
    for key, take, genre, voice in todo:
        sub = key.split("#")[0]
        if key in duet:
            genre, voice = "duet", "mf"
        bpm, ks, st = BPM, "A major", new_styles.style(key)
        if st:
            genre, voice, rap, cap, bpm, ks = st["genre"], st["voice"], st["tags"], st["caption"], st["bpm"], st["keyscale"]
        elif genre == "duet":
            rap, cap = "duet", DUET_CAPTION
        else:
            rap, cap = (True, CAPTION[voice]) if genre == "hiphop" else (SONG_GENRES[genre][0], SONG_GENRES[genre][1].format(v="female" if voice == "f" else "male"))
        if key in avoid:
            lines = pick_lines(sub, n_groups, avoid=avoid[key])
            for k2 in avoid:
                if k2 != key and k2.split("#")[0] == sub:
                    avoid[k2] |= {str(l["qid"]) for l in lines}
        elif key in relines and key in meta:
            lines = [dict(l, yomi=new_yomi(sub, l)) for l in meta[key]["lines"]]
        else:
            lines = pick_lines(sub, n_groups, take)
        if not lines:
            print("✗", sub, "歌詞なし", flush=True); continue
        lines = add_calm(lines, key, meta)
        lines = add_kokoro(lines, key, meta)
        ly = lyrics_for(lines, rap)
        # 曲の長さ：1行の歌はおよそ3.6秒。長さに余裕があると、前奏・間奏・後奏が長くなるので、ほぼ歌の分だけにする
        # ただし字数の多い歌詞は詰め込まれて歌い飛ばされるので、1秒あたり5.2音に収まる長さは取る（2026-12-09）
        mora = sum(len(re.sub(r"[\s／【】、。・]", "", l["yomi"] or l["text"])) for l in lines)
        dur = round(max(len(lines) * float(os.environ.get("LINE_SEC", "3.6")), mora / 5.2) + float(os.environ.get("PAD_SEC", "6")))
        # 1つの処理で何十曲も作ると Mac の GPU メモリが少しずつ埋まって作れなくなるので、1曲ごとに片づける（2026-12-10）
        try:
            import gc, torch
            gc.collect(); torch.mps.empty_cache()
        except Exception:
            pass
        t1 = time.time()
        best = None
        for tr in range(int(os.environ.get("TRIES", "4"))):
            SING = styles[tr % len(styles)]; ly = lyrics_for(lines, rap)
            params = GenerationParams(task_type="text2music", caption=cap, lyrics=ly, vocal_language="ja",
                                      bpm=bpm, keyscale=ks, duration=dur, thinking=True, use_cot_caption=False,
                                      use_cot_language=False, shift=3.0)
            cfg = GenerationConfig(batch_size=1, audio_format="mp3")
            try:
                r = generate_music(dit, llm, params, cfg, save_dir=os.path.join(OUT, "tmp"))
            except Exception as e:
                print("✗", key, e, flush=True); continue
            if not r.success:
                print("✗", key, r.error, flush=True); continue
            a, x, lrc = r.audios[0], r.extra_outputs, ""
            try:
                ts = dit.get_lyric_timestamp(pred_latent=x["pred_latents"][0:1], encoder_hidden_states=x["encoder_hidden_states"][0:1],
                                             encoder_attention_mask=x["encoder_attention_mask"][0:1], context_latents=x["context_latents"][0:1],
                                             lyric_token_ids=x["lyric_token_idss"][0:1], total_duration_seconds=float(dur),
                                             vocal_language="ja", inference_steps=8, seed=42)
                lrc = ts.get("lrc_text", "") if ts.get("success") else ""
            except Exception as e:
                print("  LRC 失敗:", e, flush=True)
            mk = marks_for([l["yomi"] for l in lines], lrc) if lrc else []
            sc = cram(lines, mk)
            note, nbad = "", None
            # ASR=1 のとき：できた曲を Whisper で6秒ずつ聞き取って歌詞と突き合わせ、半分も聞き取れない行（歌い飛ばしの疑い）1行につき1点（Whisper は歌の聞き取りの誤りが多いので軽く）、
            # 最後の行が曲の終わり4秒以内に始まる（歌い切れない）なら5点を足して、いちばん点の低いものを選ぶ（2026-12-13）
            if os.environ.get("ASR"):
                try:
                    import subprocess, tempfile
                    wf = tempfile.mktemp(suffix=".json")
                    heard = json.loads(subprocess.run([os.path.expanduser("~/AIworkplace/tools-ext/whisper-env/bin/python"), os.path.join(HERE, "asr_take.py"), a["path"]],
                                                      capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
                    json.dump({"yomi": [l["yomi"] or l["text"] for l in lines], "heard": heard}, open(wf, "w"), ensure_ascii=False)
                    rr = json.loads(subprocess.run(["/opt/anaconda3/bin/python3", os.path.join(HERE, "asr_score.py"), wf], capture_output=True, text=True, check=True).stdout)
                    bad = [i for i, r in enumerate(rr) if r is not None and r < .5]
                    # MUST：利用者が「歌えていない」と言った言葉（カンマ区切り）。その言葉の入った行が聞き取れなければ10点足す（2026-12-25）
                    must = [w for w in os.environ.get("MUST", "").split(",") if w]
                    mbad = [i for i, r in enumerate(rr) if r is not None and r < .7 and any(w in lines[i]["text"] for w in must)]
                    late = bool(mk) and mk[-1] is not None and mk[-1] > float(dur) - 4
                    nbad = len(bad)
                    sc += nbad * float(os.environ.get("ASR_W", "1")) + (5 if late else 0) + 10 * len(mbad)  # ASR_W：聞き取れない行1行の重み
                    note = f"  聞き取れない行 {len(bad)} {[lines[i]['text'][:12] for i in bad]}" + (f"  指摘の言葉が聞き取れない {[lines[i]['text'][:12] for i in mbad]}" if mbad else "") + ("  最後の行が終わりぎりぎり" if late else "")
                except Exception as e:
                    note = f"  聞き取り失敗 {e}"
            print(f"  {key} {tr + 1} 回目（{SING}）  点 {sc:.1f}{note}", flush=True)
            if best is None or sc < best[0]:
                if best: os.remove(best[1]["path"])
                best = (sc, a, lrc, mk, nbad, SING)
            else:
                os.remove(a["path"])
            if sc == 0 and len(styles) == 1:
                break
        if best is None:
            continue
        _, a, lrc, marks, nbad, sing = best
        fid = "k" + hashlib.sha1(key.encode()).hexdigest()[:10]
        os.replace(a["path"], os.path.join(OUT, fid + ".mp3"))
        meta[key] = {"sub": sub, "take": take, "genre": genre, "file": fid + ".mp3", "bpm": bpm, "dur": dur, "voice": voice, "sing": sing, "lines": lines, "marks": marks, "lrc": lrc}
        json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        with open(os.path.join(OUT, fid + ".txt"), "w", encoding="utf-8") as f:
            f.write(f"{key}（{genre}・{dict(f='女性', m='男性').get(voice, '男女')}、{fid}.mp3）\n\n")
            for i, l in enumerate(lines):
                m = marks[i] if i < len(marks) and marks[i] is not None else None
                f.write(f"{'%6.1f' % m if m is not None else '     -'}  {l['text']}　（{l['yomi']}）  [{l['qid']}]\n")
        print(f"✓ {key} {genre}/{voice}  {time.time() - t1:.0f} 秒  marks {sum(m is not None for m in marks)}/{len(lines)}  採用した曲の聞き取れない行 {nbad}/{len(lines)}", flush=True)


if __name__ == "__main__":
    main()
