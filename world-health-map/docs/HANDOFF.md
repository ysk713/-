# 世界医療情報マップ 引き継ぎメモ（2026-12-03 時点）

クラウドの Claude Code で開発してきた分を、Mac での開発に引き継ぐためのメモ。
作業の前に `git pull`（毎朝の自動収集がこのブランチにデータを入れるため）。

## 基本
- 開発ブランチ: `claude/magical-cori-brrhwd`（push はこのブランチだけ）
- 公開: GitHub Pages https://ysk713.github.io/-/world-health-map/ ／ iPhone アプリ（TestFlight。Bundle ID `io.github.ysk713.worldhealthmap`、表示名 Health Map）
- 月報くん（geppou）とは完全に別のアプリとして扱う（利用者の指示）。触らない
- 「ラップで国試」（kokushi-app）は別の会話で開発中。このアプリの作業では触らない
- 画面は英語が基本で日本語に切り替え（端末が日本語なら最初から日本語）。文言は `L("日本語", "English")`
- 動かし方・Mac での開発手順は `../README.md`、iPhone アプリは `../app-ios/README.md`

## iPhone アプリの組み立て（GitHub Actions: `.github/workflows/world-health-map-ios.yml`）
- push すると Mac で組み立てて確認だけ。コミットの説明に `[testflight]` を書いて push すると TestFlight に送る（利用者の了承済み）。Actions の「Run workflow」（upload）でも送れる
- 組み立て（archive）は署名なし、書き出し（export）のときに Apple 管理の配布用証明書で署名する。こうしないと開発用証明書が増えて上限エラーになった
- 通知の部品の名前は `CapacitorBackgroundRunner`（`BackgroundRunner` ではない。間違えると登録ボタンが出ない）
- 通知の見張り役は `app-ios/runners/news-alert.js`。組み立て時に `scripts/diseases.json` と sources.json の種類の見分け方が先頭に書き込まれる
- アプリ版は `data/news/*`・`data/vaccines.json`・`data/anthems.json` を公開サイトから読む（アプリを入れ直さなくても最新）

## 最近入れた主な機能
- 通知（アプリ版）: 国・都市を最大10か所。地図の国のカードや通知の欄で登録、地図に印と名前、ニュースの種類と時間帯を選べる、Google ニュースの最新見出しを見張り役が直接見に行く、登録した場所の新着（医療を先に）
- ツアー: 世界・地域・病気・国内・登録した場所。1か所約30秒、カードに ◀ ⏸ 次の国へ ▶
- 国歌: 国のカードとツアーで「国歌を聞く」。ツアー中は次の国でも自動で流し、フェードイン・アウト。一覧は `scripts/build_anthems.py`（Wikidata＋Commons）、毎日の収集で録音のない国を探し直す
- 欄の折りたたみ（見出しを押す。状態を覚える）、地図をたたむ、文字の大きさ（小・標準・大・特大、ふだんは大）
- 国の画面のニュースは種類ごとの横タブ、記事に「公的機関／報道」「今日・N日前」「自動翻訳」
- 横長の地図（拡大していないときは上下に動かない）、地図を動かし始めたらカードを消す、スマホは地図の左右の端でスクロール
- 初回の使い方案内（? ボタン）、凡例をたためる
- 在外公館の位置とカード（`scripts/build_missions.py`、首都以外の大使館の位置も直した）

## 残っていること・確かめたいこと
- 国歌の録音がまだ見つからない国: CD EH KP MN TG TT（2026-12-04 に Mac から探して 13 か国を足した。自動の検索で見つからない録音は `scripts/build_anthems.py` の MANUAL に手で書く。Wikidata の録音より優先する。セネガルは Wikidata の録音が文化協定の朗読だったので直した。グアム・ニューカレドニア・仏領ポリネシア・オーランドは SOVEREIGN で米・仏・フィンランドの国歌を使う）
- 公的機関の集め先を足した結果（2026-12-04 確認）: 公的機関の記事 10件（11/29）→ 1,783件（12/02）、224か国に。WHO・UNICEF が大半。UKHSA・厚労省・FORTH は数件、JIHS は 0件（国に結びつく見出しが少ないため）
- iPhone 実機で未確認: 通知が実際に届くか（時間帯・種類）、国歌が鳴るか、2本指の拡大でカードが消えるか、地図の端のスクロール
- 通知が届かなかった原因（2026-12-07 修正）: @capacitor/background-runner 3 の CapacitorNotifications.schedule は scheduleAt（日時）が必須で、渡していなかったため毎回例外になっていた。`runners/news-alert.js` の notify() で数秒後の日時を付ける（今や過去だと部品の中で 0 秒の通知になり失敗する）。登録の欄に「🔔 通知のテスト」と「最後に確かめた時刻」を足した
- claude.ai 版（https://claude.ai/artifact/59HVkhC9x6A1m681bXLshk）は 2026-12-04 に Pages 版（12/03 のデータ）にそろえた。データは毎朝は変わらないので、ときどき `python3 scripts/build_artifact.py` で `artifact/` を作り、中身を publish_files（mode replace、slug は UUID `218cabb0-b7db-4fcc-8689-75471dcff0db`）で出し直す。claude.ai では外の音声・画像・動画の埋め込みが使えないため、国歌のボタンは出ず、動画は YouTube へのリンクになる。空気の質のその場の取得（Open-Meteo）もできない（毎朝の aqi.json は出る）
- Android 版は未着手（AI 意見調査で要望あり）

## 試験のしかた（クラウドでやっていた方法）
Playwright でローカルのサーバーを開き、d3・topojson・地図データは `app-ios/node_modules` から差し替えて動かした。アプリ版は `window.WHM_NATIVE = true` と `window.Capacitor = { Plugins: { CapacitorBackgroundRunner: … } }` を仮に用意して試す。
