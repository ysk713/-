"""ACE-Step 1.5 で、歌声つきの完成曲（伴奏＋ラップ）を作る。1分野1曲の試作（2026-12-06）。
やり方は statrap-project/tools/ace_song.py と同じ（ACE-Step が歌詞を歌い、歌詞の各行の歌い出し時刻（LRC）も出す）。
歌詞は data/rapgen.json の過去問の組（2行の組）から、分野ごとに決まった順で選ぶ。歌わせるのは読み（ひらがな）で、
漢字の読み間違いを防ぐ。医学用語を正しく歌えているかは、1曲ずつ聞いて確かめること。

実行（ACE-Step の venv の python で。ほかに ACE-Step が動いていないときに）:
  ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python kokushi-app/tools/ace/ace_song.py [分野 ...] [--groups 6] [--male] [--redo]
出力: kokushi-app/tools/ace/songs-raw/<id>.mp3、songs.json {分野:{file,bpm,dur,lines:[{text,yomi,qid}],marks,lrc}}、
      確認用の歌詞 songs-raw/<id>.txt（リポジトリには入れない）
"""
import json, os, re, sys, random, hashlib, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "songs-raw")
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
os.environ.setdefault("ACESTEP_LM_BACKEND", "mlx")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def pick_lines(sub, n_groups):
    """分野の2行の組から n_groups 組を選ぶ（分野名で決まる順。毎回同じ組になる）。1行を前半・後半の2行に分けて歌う"""
    gen = json.load(open(os.path.join(APP, "data", "rapgen.json"), encoding="utf-8"))
    groups = [g for g in gen.get(sub, []) if len(g) == 2]
    rng = random.Random("ace-" + sub)
    rng.shuffle(groups)
    lines = []
    for g in groups[:n_groups]:
        qid = g[0][4]
        for x in g:
            text = [t.strip() for t in x[0].split("／")]
            yomi = [t.strip() for t in x[1].split("／")]
            if len(text) != 2 or len(yomi) != 2:
                text, yomi = [x[0]], [x[1].replace("／", " ")]
            for t, y in zip(text, yomi):
                lines.append({"text": t, "yomi": y, "qid": qid})
    return lines


def lyrics_for(lines):
    out = ["[Intro]", ""]
    for i in range(0, len(lines), 8):
        out.append("[Verse %d - rap]" % (i // 8 + 1))
        out += [l["yomi"] for l in lines[i:i + 8]]
        out.append("")
    out.append("[Outro]")
    return "\n".join(out)


def parse_lrc(lrc):
    res = []
    for ln in lrc.splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)", ln.strip())
        if m:
            res.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3).strip()))
    return res


def norm(s):
    return re.sub(r"[\s、。「」]", "", s)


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
    args = sys.argv[1:]
    n_groups = int(args[args.index("--groups") + 1]) if "--groups" in args else 6
    voice = "m" if "--male" in args else "f"
    names = [a for a in args if a in SUBJECTS] or SUBJECTS
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "songs.json")
    meta = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    todo = [s for s in names if "--redo" in args or s not in meta]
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
    for sub in todo:
        lines = pick_lines(sub, n_groups)
        if not lines:
            print("✗", sub, "歌詞なし", flush=True); continue
        ly = lyrics_for(lines)
        dur = round(len(lines) * 8 * 60 / BPM + 14)
        t1 = time.time()
        params = GenerationParams(task_type="text2music", caption=CAPTION[voice], lyrics=ly, vocal_language="ja",
                                  bpm=BPM, keyscale="A major", duration=dur, thinking=True, use_cot_caption=False,
                                  use_cot_language=False, shift=3.0)
        cfg = GenerationConfig(batch_size=1, audio_format="mp3")
        try:
            r = generate_music(dit, llm, params, cfg, save_dir=os.path.join(OUT, "tmp"))
        except Exception as e:
            print("✗", sub, e, flush=True); continue
        if not r.success:
            print("✗", sub, r.error, flush=True); continue
        a, x, lrc = r.audios[0], r.extra_outputs, ""
        try:
            ts = dit.get_lyric_timestamp(pred_latent=x["pred_latents"][0:1], encoder_hidden_states=x["encoder_hidden_states"][0:1],
                                         encoder_attention_mask=x["encoder_attention_mask"][0:1], context_latents=x["context_latents"][0:1],
                                         lyric_token_ids=x["lyric_token_idss"][0:1], total_duration_seconds=float(dur),
                                         vocal_language="ja", inference_steps=8, seed=42)
            lrc = ts.get("lrc_text", "") if ts.get("success") else ""
        except Exception as e:
            print("  LRC 失敗:", e, flush=True)
        fid = "k" + hashlib.sha1(sub.encode()).hexdigest()[:10]
        os.replace(a["path"], os.path.join(OUT, fid + ".mp3"))
        marks = marks_for([l["yomi"] for l in lines], lrc) if lrc else []
        meta[sub] = {"file": fid + ".mp3", "bpm": BPM, "dur": dur, "voice": voice, "lines": lines, "marks": marks, "lrc": lrc}
        json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        with open(os.path.join(OUT, fid + ".txt"), "w", encoding="utf-8") as f:
            f.write(f"{sub}（{fid}.mp3）\n\n")
            for i, l in enumerate(lines):
                m = marks[i] if i < len(marks) and marks[i] is not None else None
                f.write(f"{'%6.1f' % m if m is not None else '     -'}  {l['text']}　（{l['yomi']}）  [{l['qid']}]\n")
        print(f"✓ {sub}  {time.time() - t1:.0f} 秒  marks {sum(m is not None for m in marks)}/{len(lines)}", flush=True)


if __name__ == "__main__":
    main()
