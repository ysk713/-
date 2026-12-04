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
- **症例問題の4行の組の歌声を作る**（2026-12-04 に歌詞まで済み。106組・424行）：
  `tools/lyrics/gencase.py` で data/rapgen.json の症例の組を作り直した（4行の組は声の番号 `_4`〜`_7`）。上の手順2（dumpall → stale → sing → merge_sing）で歌声を作れば曲に出るようになる（それまではアプリが4行の組を選ばない）。
  stale.py は `_4` で始まる症例の組も2小節に収める（fit2）。
- Mac の pyopenjtalk（0.4.1）は読み違いが多い。gencase.py は前に作った読みを優先して使い、新しい言葉は `tools/yomi/yomi2.py` の KFIX に足して直した。歌声を作る前に、新しい行の読みを一度見ること。
- 前からある2行の組の答えにも読み違いがある（例：膀胱瘻造設→「ぞーしつらえ」、飛沫→「しぶき」、呼吸筋→「こきゅーすじ」）。直すと歌声も作り直しになる。

- **2行の症例の組（所見なしで答えに飛ぶ組）を4行に書き直した**（2026-12-04、401組）：`rewrite_tool.py dumpcase` で見て、4行の JSON を `rewrite/<分野>.json` に入れ、`apply_rewrite.py` で入れる（声の番号は _4〜_7）。症例の組は全部4行になった（507組）。2行の症例の組と、歌声が裏返るメッセージ44組（`MFLIP`）は曲に出さない。**歌声を作るまで、曲は約30行に短くなる**。
- **自動の組の歌詞の書き直し**（利用者の要望、2026-12-04）：全13分野・1315組を済ませた（`tools/lyrics/rewrite/<分野>.json`。どの組も行末の韻が3音以上）。直すときは `python3 tools/lyrics/rewrite_tool.py check <JSON>` で韻と読みを確かめる。書いたら韻の長さ（行末の母音が答えと何音そろうか）と読みを確かめ、`python3 tools/lyrics/apply_rewrite.py data/rapgen.json <分野>` で入れる。歌声は上の手順2で作る（声の番号 `_2`・`_3`）。

- **2026-12-04 にこの Mac で歌声を全部作った**（4746行：自動の組 2630・症例の組 2028・メッセージ 88）。曲は 54〜58行に戻り、MFLIP は空にした。
  - 置き場所：`~/voicevox/`（`env.sh` に環境変数。`source ~/voicevox/env.sh`）。VOICEVOX CORE 0.17.1、モデルは `~/voicevox/core/models/vvms/`（s0.vvm に歌い方と、ずんだもん・青山龍星の声が入っている）
  - 歌詞の書き出しはブラウザなしの `python3 tools/pipeline/dumpgen.py $KOKUSHI_WORK/current.json` でよい（RAPGEN の組だけ。手で書いた P の組は変わらないので不要）
  - `sing.py` は、お手本の声の高さを楽譜の音に近いオクターブへ戻してから声にする（お手本は低い音で1〜2オクターブ上に跳ね、男性の声が裏返る原因だった）。できた声を測って、まだ跳ねるときは低い音を1オクターブ上げて作り直す。推論に失敗したら頭の休みを2つに分けて作り直す
  - 速さ：3つ並べて約35分（Mac mini、TH=4 ×3）

- **熱いメッセージ（_hot、M の組）は歌わず、青山龍星の話し声で語る**（2026-12-04 利用者の希望）。話し声は `voice/M{k}_{行}a/b.mp3`（M60〜M115 は `rec_nat.py` で足した。速さ 1.12・抑揚 1.2）。アプリは速さを変えずに行の頭から流し、1行に2小節（足りなければ4小節）とる（`isMsg`・`clipBars`）。歌声 `sM…` は残っているが使っていない
- **Mac で音を鳴らさない**（利用者の希望）。確かめるときは再生を押さず、歌声ファイルの高さを測るなどする

## 4. 利用者とのやりとりの決まり
- 日本語。返信の最初に日付入りの題名。アプリを直したら最後に GitHub Pages の URL（https://ysk713.github.io/-/kokushi-app/）。claude.ai 版の URL は案内しない（2026-12-02 から更新しない）
- 受け取った書類（PDF など）は消す前に必ず確認
- コミットの最後に Co-Authored-By と Claude-Session の行（会話の指示に従う）
- 画面はわかりやすい日本語。歌うだけ（ラップ・合いの手・ムード・穴埋め等のボタンは外した）
