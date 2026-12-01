# 「歌う」の歌声の作り方

1. `node dumpsing.js singlines.json`（ローカルで Pages 版を http://localhost:8765/ に出しておく）… 全行の読み（前半・後半）を書き出す
2. `singmel.py` の `score()` で各行の楽譜（テンポ96、1モーラ=16分音符、半分の終わりは4分音符）を作り、`sing.py jobs.json outdir` で VOICEVOX（歌唱：波音リツ〔ソング〕の歌い方、声：ずんだもん）で合成する
   - VOICEVOX CORE（Python）、`s0.vvm`、`voicevox_onnxruntime` が必要
3. 音量をそろえて `voice/s….mp3` に置き、`voice/clips.json` の `sing` に `[頭の休み(秒), 小節数]` を書く
