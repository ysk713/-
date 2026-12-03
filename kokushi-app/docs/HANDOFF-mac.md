# Mac で「ラップで国試」の作業を続けるための引き継ぎ（2026-12-03）

## 1. はじめに（Mac の準備）
1. リポジトリを取ってくる
   ```
   git clone https://github.com/ysk713/-.git kokushi && cd kokushi
   git checkout claude/kokushi-app
   ```
   ※ GitHub Pages に出るのは `claude/magical-cori-brrhwd`。変更は両方のブランチに送っている（kokushi-app に push → magical-cori に載せ替えて push）。
2. 必要なもの（Homebrew で入れる）：`brew install ffmpeg node python@3.12`
3. 歌声を作る道具：VOICEVOX CORE（Python 版）
   - https://github.com/VOICEVOX/voicevox_core/releases から macOS 用の wheel とダウンローダーを取る
   - ダウンローダーで `voicevox_onnxruntime` と音声モデル（`0.vvm` 話し声、`15.vvm` 青山龍星、`s0.vvm` 歌声）を入れる
   - 環境変数：`VV_ORT`（libvoicevox_onnxruntime のパス）、`VV_SING_VVM`（s0.vvm のパス）、`VV_VVM_DIR`（vvm のフォルダ）、`VV_DIR`（作業用フォルダ。歌声の出力 `singlow/` と `singmeta.json` を置く）、`KOKUSHI_WORK`（一時ファイルのフォルダ）、`KOKUSHI_APP`（kokushi-app のパス）
   - `pip install pyopenjtalk numpy` も必要（読みの計算）
4. 動作確認：`cd kokushi-app && python3 build.py && python3 -m http.server 8765` → http://localhost:8765/

## 2. 歌詞を直したあと、歌声を作り直す手順（`tools/pipeline/`）
1. `python3 build.py`（index.html を作る）
2. `node tools/pipeline/dumpall.js $KOKUSHI_WORK/current.json`（今の全歌詞と読みを書き出す。http://localhost:8765 で表示しておく）
3. `python3 tools/pipeline/stale.py`（歌声が古い・ない行の一覧 `$VV_DIR/job_sing3.json` を作る。`tools/pipeline/singbase.json`（2026-12-03 にそろえた時点の読み）と `speechrec.json` を `$KOKUSHI_WORK` に写してから使う）
4. `python3 tools/sing/sing.py $VV_DIR/job_sing3.json $VV_DIR/singlow`（歌声を作る。1行1〜2秒）
5. `python3 tools/pipeline/merge_sing.py`（voice/ に入れ、clips.json の sing を更新）
6. 公開前の確認：全行で「画面の歌詞」と「歌声を作った言葉」が一致すること（2026-12-02 の不具合の再発防止）
7. iPhone 版：`cd app-ios && node build-www.mjs`（歌声だけを入れて約190MB）。GitHub Actions「kokushi-app-ios」→ Run workflow
- 歌声のメロディ：`tools/sing/singmel.py`（テンポ96、イ長調＝TRANSPOSE −3、症例の組は fit2 で2小節、男性は male で約140〜220Hz）
- 読み：`tools/yomi/yomi2.py`（英字 `latin.py`、医学用語 `KFIX`）。声は漢字まじりの文から作る
- 韻：`tools/lyrics/rerhyme.py`・`rhymewords.py`、韻の辞書 `tools/pipeline/rfind.py`

## 3. 次にやること
- **症例問題を4行にする**（利用者の希望、2026-12-03）：
  1行目「年齢・性別／主訴」、2行目「決め手の所見／決め手の所見」、3行目「問い（診断は 等）」、4行目「【答え】」。
  所見は問題文（data/kokushi1xx.json の q）から「〜を認める」「〜陽性」「体温」「血圧」などを選ぶ。主訴だけで答えにつながる組は2行のままでもよい（必要に応じて）。
  作り方は `tools/lyrics/gencase.py` を直し、上の手順2で歌声を作る。
- 症例問題の組の歌声は2小節に収めている（`singmel.py` の fit2）。4行にしたら、答えが最後の行の終わりに来るように合わせる。

## 4. 利用者とのやりとりの決まり
- 日本語。返信の最初に日付入りの題名。アプリを直したら最後に GitHub Pages の URL（https://ysk713.github.io/-/kokushi-app/）。claude.ai 版の URL は案内しない（2026-12-02 から更新しない）
- 受け取った書類（PDF など）は消す前に必ず確認
- コミットの最後に Co-Authored-By と Claude-Session の行（会話の指示に従う）
- 画面はわかりやすい日本語。歌うだけ（ラップ・合いの手・ムード・穴埋め等のボタンは外した）
