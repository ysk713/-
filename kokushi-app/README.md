# 医師国試ドリル

医師国家試験の学習用アプリです。問題演習・復習と、分野×音楽で作る「暗記ソング」が使えます。ブラウザだけで動きます。

- 公開URL（GitHub Pages）: https://ysk713.github.io/-/kokushi-app/
- claude.ai 版: https://claude.ai/artifact/Vrqcr3xgQCx1hyEBDPzT4D

## できること

| 画面 | 内容 |
|---|---|
| ホーム | 試験日までの日数、通算・必修の正答率、分野別の正答率 |
| 演習 | 分野別、ミニ模試10問、禁忌肢ドリル、復習（間違えた問題と、1→3→7→14→30日の間隔で出し直す問題） |
| ソング | 分野×ジャンル（20種類）×ムード×楽器（イラスト付き。ジャンルごとのおすすめ付き）で暗記ソングを作って再生。ボーカルは VOICEVOX・合成の歌声・コーラス・読み上げ・ラップから選ぶ |
| 成績 | 分野別の成績、学習記録の消去、PC保存版の保存（Pages 版のみ） |

## 3つの版の違い

| | claude.ai 版 | GitHub Pages 版 | PC保存版 |
|---|---|---|---|
| 開き方 | claude.ai のリンク | 公開URL | Pages 版の「成績」→「PC保存版を保存」で作ったファイルをダブルクリック |
| Claude の声（読み上げ・ラップ）／Claude に作詞 | 使える | 使えない（読み上げはブラウザの声） | 使えない（同左） |
| VOICEVOX が直接歌う | 使えない | 使える | 使える |
| インターネット | 必要 | 必要（最初の読み込み） | 不要 |
| 学習記録 | それぞれのブラウザ内に別々に保存（版をまたいで引き継がれない） | 〃 | 〃 |

## VOICEVOX が直接歌う（Pages 版・PC保存版）

同じPCで起動している VOICEVOX（http://127.0.0.1:50021）に楽譜を送り、歌声を作ってもらいます。PCの外には何も送りません。

はじめに1回だけ、VOICEVOX の設定画面（http://127.0.0.1:50021/setting）の「Allow Origin」に次を入れ、VOICEVOX を再起動します。

- Pages 版: `https://ysk713.github.io`
- PC保存版: `null`

両方使う場合は半角スペースで区切って両方入れます。ブラウザが「ローカルネットワークへのアクセス」を聞いてきたら「許可」を押します。

## ファイル構成と作り方

- `src/app.html` … 本体（claude.ai 版とそのまま共通）
- `index.html` … Pages 版。`python3 kokushi-app/build.py` で `src/app.html` から作る（直接編集しない）
- `snd/` … 楽器の録音サンプル（MP3）と `meta.json`。GeneralUser GS（S. Christian Collins 作。改変・同梱自由。`snd/LICENSE-GeneralUser-GS.txt`）から書き出したもの

Pages 版の Content-Security-Policy は外部への通信を禁止しています。例外は同じフォルダの `snd/` と、同じPCの VOICEVOX（127.0.0.1 / localhost のポート50021）だけです。

## 注意

- 収録問題（30問）と解説はオリジナルで、過去問ではありません。医学的内容は利用者も確認してください。
- 厚生労働省の過去問はリポジトリに入れていません（Pages は誰でも見られるため）。
- VOICEVOX の歌声を人に聞かせる・公開するときは「VOICEVOX:キャラクター名」の表記が必要です。
