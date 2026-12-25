"""画像問題の曲（gazou_song.py で作って選んだ mp3）を、完成曲の一覧（songs-raw/songs.json）に「画像問題」として入れる（2026-12-16）。
各行の秒は Whisper の聞き取りから付ける（聞き取れない行は前後から割り振る）。
実行: /opt/anaconda3/bin/python3 tools/ace/gazou_add.py 曲の番号 mp3（kokushi-app で。曲の番号は gazou_draft.json の何曲目か）
そのあと export_app.py → asr_transcribe.py → asr_sync.py → export_app.py"""
import difflib, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asr_sync import ph
from export_app import fill

n, mp3 = int(sys.argv[1]), os.path.abspath(sys.argv[2])
s = json.load(open(os.path.join(HERE, "..", "lyrics", "gazou_draft.json"), encoding="utf-8"))[n - 1]
sp = lambda l, qid: [{"text": t.strip(), "yomi": y.strip(), "qid": qid} for x in l for t, y in zip(x[0].split("／"), x[1].split("／"))]
lines = [l for i, d in enumerate(s["q"]) for l in (sp(s["msg"], None) if i == 3 else []) + (sp(s["kokoro"], None) if i == 1 and s.get("kokoro") else []) + sp(d["l"], d["qid"])]
code = ("import json,sys,mlx_whisper;r=mlx_whisper.transcribe(sys.argv[1],path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='ja',"
        "word_timestamps=True,condition_on_previous_text=False,verbose=None);print(json.dumps([[float(w['start']),w['word']] for s in r['segments'] for w in s.get('words',[])]))")
ws = json.loads(subprocess.run([os.path.expanduser("~/AIworkplace/tools-ext/whisper-env/bin/python"), "-c", code, mp3],
                               capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
H = [(p, a) for a, w in ws for p in ph(w)]
P, span = [], []
for l in lines:
    span.append(len(P)); P += ph(l["text"])
span.append(len(P))
m = {b.a + k: H[b.b + k][1] for b in difflib.SequenceMatcher(None, P, [h[0] for h in H], autojunk=False).get_matching_blocks() for k in range(b.size)}
marks = []
for a, b in zip(span, span[1:]):
    head = [k for k in range(a, min(b, a + 6)) if k in m]
    ok = len(head) >= 2 and sum(k in m for k in range(a, b)) >= (b - a) * .4
    marks.append(round(max(0, m[head[0]] - (head[0] - a) * .08), 2) if ok else None)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout)
raw = os.path.join(HERE, "songs-raw"); fid = f"gazou_{n}.mp3"
shutil.copy(mp3, os.path.join(raw, fid))
mp = os.path.join(raw, "songs.json"); meta = json.load(open(mp, encoding="utf-8"))
meta["画像問題" + ("" if n == 1 else f"#{n}")] = {"sub": "画像問題", "take": n, "genre": "duet", "file": fid, "bpm": 96, "dur": dur, "voice": "mf",
    "topics": list(dict.fromkeys(d["sub"] for d in s["q"])), "lines": lines, "marks": fill(marks, len(lines), dur), "lrc": ""}
json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for l, a, b in zip(lines, marks, fill(marks, len(lines), dur)):
    print(b, "" if a is not None else "（割り振り）", l["text"])
