"""画像問題の歌詞（tools/lyrics/gazou_draft.json の10問）で、試しに5問ずつ2曲作る（2026-12-16）。安心メッセージを1曲に1つ入れる。男性のラップ（所見と診断）と女性のバラード（覚え方）の掛け合い。
TRIES 回（既定6）作り、Whisper で聞き取れない行が最も少ないものを songN_best.mp3 にする。アプリの曲は変えない。
実行: ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python tools/ace/gazou_song.py 出力フォルダ [曲の番号…] [--dry]（kokushi-app で）"""
import json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ace_song as A

out_dir = os.path.abspath(sys.argv[1]); os.makedirs(out_dir, exist_ok=True)
SONGS = []
for s in json.load(open(os.path.join(HERE, "..", "lyrics", "gazou_draft.json"), encoding="utf-8")):
    def sp(l, qid):
        return [{"text": t.strip(), "yomi": y.strip(), "qid": qid} for x in l for t, y in zip(x[0].split("／"), x[1].split("／"))]
    lines = [l for i, d in enumerate(s["q"]) for l in (sp(s["msg"], None) if i == 3 else []) + (sp(s["kokoro"], None) if i == 1 and s.get("kokoro") else []) + sp(d["l"], d["qid"])]   # 安心メッセージは3問目のあと
    mora = sum(len(re.sub(r"[\s／【】、。・]", "", l["yomi"])) for l in lines)
    SONGS.append((s["name"], lines, A.lyrics_for(lines, "duet"), round(max(len(lines) * 3.6, mora / 5.2) + 6)))
ONLY = {int(x) for x in sys.argv[2:] if x.isdigit()}   # 作る曲の番号（書かなければ全部）
if "--dry" in sys.argv:
    for name, lines, ly, dur in SONGS:
        print(name, len(lines), "行", dur, "秒"); print(ly)
    sys.exit()
sys.path.insert(0, A.ACE); os.chdir(A.ACE)
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
dit, llm = AceStepHandler(), LLMHandler()
dit.initialize_service(project_root=A.ACE, config_path="acestep-v15-turbo", device="mps")
llm.initialize(checkpoint_dir=os.path.join(A.ACE, "checkpoints"), lm_model_path="acestep-5Hz-lm-1.7B", backend="mlx", device="mps")
for n, (name, lines, ly, dur) in enumerate(SONGS, 1):
    if ONLY and n not in ONLY: continue
    print(name, len(lines), "行", dur, "秒", flush=True)
    best = None
    for tr in range(int(os.environ.get("TRIES", "6"))):
        try:
            import gc, torch; gc.collect(); torch.mps.empty_cache()
        except Exception:
            pass
        try:
            p = GenerationParams(task_type="text2music", caption=A.DUET_CAPTION, lyrics=ly, vocal_language="ja", bpm=A.BPM, keyscale="A major",
                                 duration=dur, thinking=True, use_cot_caption=False, use_cot_language=False, shift=3.0)
            r = generate_music(dit, llm, p, GenerationConfig(batch_size=1, audio_format="mp3"), save_dir=os.path.join(out_dir, "tmp"))
            if not r.success:
                print("✗", r.error, flush=True); continue
            dst = os.path.join(out_dir, f"song{n}_try{tr + 1}.mp3"); os.replace(r.audios[0]["path"], dst)
            heard = json.loads(subprocess.run([os.path.expanduser("~/AIworkplace/tools-ext/whisper-env/bin/python"), os.path.join(HERE, "asr_take.py"), dst],
                                              capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
            wf = tempfile.mktemp(suffix=".json")
            json.dump({"yomi": [l["yomi"] for l in lines], "heard": heard}, open(wf, "w"), ensure_ascii=False)
            rr = json.loads(subprocess.run(["/opt/anaconda3/bin/python3", os.path.join(HERE, "asr_score.py"), wf], capture_output=True, text=True, check=True).stdout)
        except Exception as e:
            print("✗", tr + 1, e, flush=True); continue
        bad = [i for i, x in enumerate(rr) if x is not None and x < .5]
        ok = [x for x in rr if x is not None]
        print(f"{tr + 1} 回目: 聞き取れた割合 {sum(ok) / len(ok):.2f}  聞き取れない行 {len(bad)}/{len(lines)} {[lines[i]['text'] for i in bad]}", flush=True)
        must = [w for w in os.environ.get("MUST", "").split(",") if w]   # 利用者が「歌えていない」と言った言葉。その行が聞き取れなければ10行ぶんに数える（2026-12-25）
        mbad = [i for i, x in enumerate(rr) if x is not None and x < .7 and any(w in lines[i]["text"] for w in must)]
        k = (sum(3 if "【" in lines[i]["text"] else 1 for i in bad) + 10 * len(mbad), -sum(ok))   # 答えの病名が聞き取れないのは3行ぶんに数える
        if best is None or k < best:
            best = k; shutil.copy(dst, os.path.join(out_dir, f"song{n}_best.mp3")); print("  ↑ best", flush=True)
