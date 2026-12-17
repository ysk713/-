"""ACE に渡す歌詞の書き方（全部ひらがな／全部カタカナ／ひらがな＋苦手な所だけカタカナ）で、歌い崩しの少なさを比べる（2026-12-15）。
同じ曲を書き方ごとに数回ずつ作り、Whisper で聞き取れた読みの割合を比べる。作った曲は OUT に置く（アプリの曲は変えない）。
実行: ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python tools/ace/kana_test.py 出力フォルダ 曲 [曲…]（kokushi-app で）
環境変数: TRIES（書き方ごとに作る回数。既定2）"""
import json, os, re, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ace_song as A

out_dir, keys = os.path.abspath(sys.argv[1]), sys.argv[2:]
os.makedirs(out_dir, exist_ok=True)
MODES = ["hira", "kata", "mix"]
meta = json.load(open(os.path.join(A.OUT, "songs.json"), encoding="utf-8"))
sys.path.insert(0, A.ACE); os.chdir(A.ACE)
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
dit, llm = AceStepHandler(), LLMHandler()
dit.initialize_service(project_root=A.ACE, config_path="acestep-v15-turbo", device="mps")
llm.initialize(checkpoint_dir=os.path.join(A.ACE, "checkpoints"), lm_model_path="acestep-5Hz-lm-1.7B", backend="mlx", device="mps")
res = []
for key in keys:
    v = meta[key]; sub = key.split("#")[0]
    lines = [dict(l, yomi=A.new_yomi(sub, l)) for l in v["lines"]]
    genre, voice = v["genre"], v["voice"]
    rap, cap = (True, A.CAPTION[voice]) if genre == "hiphop" else (A.SONG_GENRES[genre][0], A.SONG_GENRES[genre][1].format(v="female" if voice == "f" else "male"))
    mora = sum(len(re.sub(r"[\s／【】、。・]", "", l["yomi"] or l["text"])) for l in lines)
    dur = round(max(len(lines) * 3.6, mora / 5.2) + 6)
    for mode in MODES:
        os.environ["KANA_MODE"] = mode
        ly = A.lyrics_for(lines, rap)
        for tr in range(int(os.environ.get("TRIES", "2"))):
            try:
                import gc, torch; gc.collect(); torch.mps.empty_cache()
            except Exception:
                pass
            p = GenerationParams(task_type="text2music", caption=cap, lyrics=ly, vocal_language="ja", bpm=A.BPM, keyscale="A major",
                                 duration=dur, thinking=True, use_cot_caption=False, use_cot_language=False, shift=3.0)
            r = generate_music(dit, llm, p, GenerationConfig(batch_size=1, audio_format="mp3"), save_dir=os.path.join(out_dir, "tmp"))
            if not r.success:
                print("✗", key, mode, r.error, flush=True); continue
            name = f"{key.replace('#', '_')}_{mode}_{tr + 1}.mp3"
            dst = os.path.join(out_dir, name); os.replace(r.audios[0]["path"], dst)
            heard = json.loads(subprocess.run([os.path.expanduser("~/AIworkplace/tools-ext/whisper-env/bin/python"), os.path.join(HERE, "asr_take.py"), dst],
                                              capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
            wf = tempfile.mktemp(suffix=".json")
            json.dump({"yomi": [l["yomi"] or l["text"] for l in lines], "heard": heard}, open(wf, "w"), ensure_ascii=False)
            rr = json.loads(subprocess.run(["/opt/anaconda3/bin/python3", os.path.join(HERE, "asr_score.py"), wf], capture_output=True, text=True, check=True).stdout)
            ok = [x for x in rr if x is not None]
            row = {"key": key, "mode": mode, "try": tr + 1, "file": name, "mean": round(sum(ok) / len(ok), 3), "bad": sum(x < .5 for x in ok), "lines": len(ok), "ratios": rr}
            res.append(row)
            print(f"{key} {mode} {tr + 1}: 聞き取れた割合 {row['mean']:.2f}  聞き取れない行 {row['bad']}/{row['lines']}", flush=True)
            json.dump(res, open(os.path.join(out_dir, "result.json"), "w"), ensure_ascii=False, indent=1)
print("まとめ（書き方ごとの平均）")
for mode in MODES:
    rs = [r for r in res if r["mode"] == mode]
    if rs:
        print(f"  {mode}: 聞き取れた割合 {sum(r['mean'] for r in rs) / len(rs):.3f}  聞き取れない行 {sum(r['bad'] for r in rs) / len(rs):.1f}（{len(rs)} 回）")
