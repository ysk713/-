"""ACE-Step 1.5（~/AIworkplace/tools-ext/ACE-Step-1.5、MIT。作った曲は商用にも使える）で、ジャンルごとの伴奏（歌なし）を作る。
歌声（あいえるたん）はテンポ96・イ長調のペンタトニックで作ってあるので、伴奏も 96 BPM・イ長調（短調の曲は嬰ヘ短調）で作る。
アプリでの調の上げ下げ（singShift）とテンポの変更は、アプリの側で伴奏ごと行う。

実行（ACE-Step の venv の python で。ほかに ACE-Step が動いていないときに。2つ同時だとメモリが足りず止まる）:
  ~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python kokushi-app/tools/ace/ace_beats.py [ジャンル ...] [--min] [--takes 2]
出力: kokushi-app/tools/ace/raw/<genre>-<scale>-<take>/*.wav（リポジトリには入れない。.gitignore）
次に ace_loops.py で4小節のループに切り出す。
この Mac では MLX の DiT と LM が止まる・落ちることがあるので、既定では切ってある（MLX=1 で使う）。
"""
import os, sys, time

ACE = os.path.expanduser("~/AIworkplace/tools-ext/ACE-Step-1.5")
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
BPM = 96                                   # 歌声のテンポ（src/app.html の SING_BPM）
DUR = float(os.environ.get("DUR", "30"))   # 30秒（12小節）作って、そこから4小節を切り出す
KEYS = {"maj": "A major", "min": "F# minor"}

# アプリの17ジャンル（src/app.html の GENRES のうち使っているもの）。歌を乗せる伴奏なので、
# 歌なし・メロディ控えめ・ドラムとベースがはっきり、を指示する
GENRES = {
    "lofi":    "lofi hip hop instrumental, soft dusty drums, warm rhodes electric piano chords, nylon guitar, mellow bass, tape saturation, vinyl crackle, relaxing, no vocals, loop",
    "hiphop":  "instrumental hip hop beat, 808 kick, crisp snare, warm synth bass, piano stabs, airy flute, no vocals, steady head-nodding groove, loop",
    "rock":    "rock instrumental, driving power chords on distorted electric guitar, punchy rock drums, picked bass, energetic, no vocals, loop",
    "edm":     "EDM instrumental, four on the floor kick, sidechain pumping synth pad, offbeat hi-hats, claps, sawtooth bass, festival energy, no vocals, loop",
    "jazz":    "swing jazz instrumental, ride cymbal, brushed snare, walking upright bass, rhodes comping, soft saxophone, cozy jazz club, no vocals, loop",
    "canon":   "Pachelbel canon chord progression instrumental, piano arpeggios, gentle strings, cello bass, soft room drums, warm and hopeful, no vocals, loop",
    "ballad":  "piano ballad instrumental, gentle piano arpeggios, soft strings, brushed drums, warm bass, emotional, no vocals, loop",
    "reggae":  "reggae one drop instrumental, offbeat guitar skank, organ bubble, deep round bass, rimshot, steel drum accents, laid back, no vocals, loop",
    "okinawa": "Okinawan folk pop instrumental, sanshin, nylon guitar, taiko and light percussion, bright island groove, no vocals, loop",
    "wa":      "traditional Japanese instrumental, koto arpeggios, shamisen, taiko drums, pentatonic, calm and elegant, no vocals, loop",
    "funk":    "funk instrumental, tight groove, ghost note snare, slap bass, clean funky guitar cutting, clavinet, brass hits, no vocals, loop",
    "bossa":   "bossa nova instrumental, nylon guitar comping, soft brushed drums, rimshot clave, upright bass, gentle, no vocals, loop",
    "metal":   "heavy metal instrumental, chugging palm muted distorted guitars, double kick drums, aggressive, tight, no vocals, loop",
    "punk":    "punk rock instrumental, fast power chords, driving eighth note bass, energetic drums, raw, no vocals, loop",
    "gospel":  "gospel instrumental, church organ, piano chords, choir pad, swing groove, uplifting, no vocals, loop",
    "house":   "house music instrumental, four on the floor kick, offbeat open hi-hat, piano chord stabs, deep bass, claps, groovy, no vocals, loop",
    "chip":    "chiptune 8-bit instrumental, square wave arpeggios, triangle bass, noise drums, retro video game style, upbeat, no vocals, loop",
}
MINOR_ONLY = {"metal"}      # アプリで短調だけの曲（forceMin）
MAJOR_ONLY = {"canon"}      # アプリで長調だけの曲（forceMaj）


def jobs(want, use_min, takes):
    out = []
    for g in want:
        scales = ["min"] if g in MINOR_ONLY else ["maj"] + (["min"] if use_min and g not in MAJOR_ONLY else [])
        for sc in scales:
            for t in range(1, takes + 1):
                out.append((g, sc, t))
    return out


def main():
    args = sys.argv[1:]
    use_min = "--min" in args
    takes = int(args[args.index("--takes") + 1]) if "--takes" in args else 2
    want = [a for a in args if a in GENRES] or list(GENRES)
    todo = []
    for g, sc, t in jobs(want, use_min, takes):
        save = os.path.join(RAW, f"{g}-{sc}-{t}")
        if os.path.isdir(save) and any(f.endswith(".wav") for f in os.listdir(save)):
            continue
        todo.append((g, sc, t, save))
    print(f"作る伴奏 {len(todo)} 本（{BPM} BPM, {DUR:.0f} 秒）", flush=True)
    if not todo:
        return
    sys.path.insert(0, ACE)
    os.chdir(ACE)
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    use_mlx = bool(os.environ.get("MLX"))
    t0 = time.time()
    dit = AceStepHandler()
    msg, ok = dit.initialize_service(project_root=ACE, config_path="acestep-v15-turbo", device="auto",
                                     offload_to_cpu=False, use_mlx_dit=use_mlx)
    if not ok:
        sys.exit("DiT の読み込みに失敗: " + msg)
    llm = None
    if use_mlx:
        llm = LLMHandler()
        msg, ok = llm.initialize(checkpoint_dir=os.path.join(ACE, "checkpoints"), lm_model_path="acestep-5Hz-lm-1.7B",
                                 backend="mlx", device="auto", offload_to_cpu=False, dtype=None)
        if not ok:
            print("LM の読み込みに失敗。LM なしで続ける:", msg, flush=True)
            llm = None
    print(f"読み込み {time.time() - t0:.0f} 秒", flush=True)
    os.makedirs(RAW, exist_ok=True)
    for g, sc, t, save in todo:
        t1 = time.time()
        params = GenerationParams(task_type="text2music", thinking=llm is not None, caption=GENRES[g], lyrics="[Instrumental]",
                                  instrumental=True, bpm=BPM, keyscale=KEYS[sc], timesignature="4", vocal_language="ja",
                                  duration=DUR, inference_steps=8, guidance_scale=1.0, seed=-1)
        cfg = GenerationConfig(batch_size=1, audio_format="wav")
        try:
            res = generate_music(dit, llm, params=params, config=cfg, save_dir=save)
        except Exception as e:
            print(f"✗ {g}-{sc}-{t}: {e}", flush=True)
            continue
        if res.success:
            print(f"✓ {g}-{sc}-{t}: {res.audios[0].get('path')}  ({time.time() - t1:.0f} 秒)", flush=True)
        else:
            print(f"✗ {g}-{sc}-{t}: {res.status_message}", flush=True)


if __name__ == "__main__":
    main()
