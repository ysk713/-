# このリポジトリでの作業のしかた

在外公館の医務官業務などで使うブラウザアプリを置いているリポジトリです。各アプリはフォルダごとに分かれ、GitHub Pages（https://ysk713.github.io/-/）で公開しています。

## 会話のルール

- やりとりは日本語で行う。
- アプリを作ったり直したりしたときは、**返信の最後にそのアプリのURLを付ける**（GitHub Pages のURL。claude.ai 版があればそのURLも）。
- 利用者から送られた実際の書類（PDF など）は、作業が終わっても**消す前に必ず利用者に確認する**（「消してよいですか」と聞き、返事をもらってから消す）。続けて PDF の作成などを頼まれることがあるため。
- アプリは、必要に応じて Claude につないでよい（claude.ai 版の「Claudeに質問」機能など）。ただし原稿など職場の文書を送る機能は、送る前に必ず画面で確認を出し、何が送られるかを利用者に示す。

## アプリづくりの決まり

- 職場PCにはソフトをインストールできない。**ブラウザだけで動く**こと（Edge／Chrome）。
- GitHub Pages 版は、ページの Content-Security-Policy で**外部への通信を禁止**する（読み込んだファイルがPCの外に出ないようにするため）。ライブラリはHTMLに埋め込む。
- 医務官名・職員の個人情報・実際の原稿などは**リポジトリに入れない**（GitHub Pages は誰でも見られる）。宛先データ等は各自のブラウザ内に保存する。
- 画面の文言は、IT の専門家でない利用者（医務官・事務担当）にわかる日本語で書く。

## アプリ一覧

| フォルダ | アプリ | 補足 |
|---|---|---|
| `sekai-check/` | 世界の医療事情 原稿チェッカー | 本体は `src/checker.html`。`python3 sekai-check/build.py` で `index.html`（Pages版）を作る。claude.ai 版：https://claude.ai/artifact/DUD5HnvRYf4v5jevpQHaQh |
| `kousou/` | 購送書類 審査 | 実際の束を会話で審査するときは `kousou/docs/審査の手順.md` に従う。審査した束に出てきた薬で、薬品マスタ（`python/kousou/drug_master.json`。アプリは診断書アプリの薬品リストとあわせて使う）に無いものは、そのつど一般名・商品名・規格・1日最大量・保険適応を添付文書の範囲で足す（利用者の方針、2026-12-02） |
| `shindansho/` | 購送書類アシスタント（診断書・指示書の作成） | ブラウザ版。Excel版とは別管理 |
| `shindansho-excel/` | 購送書類アシスタント Excel版（診断書・指示書）【ベータ版】 | 2026-11-06 にブラウザ版から分離。仮の医師による使用テストで継続的に改良（記録は `docs/daily/`） |
| `geppou/` `geppou-app/` | 医務官月報 取りまとめ | |
| `kinkyu-isou/` | 緊急移送症例 取りまとめ | 本体は `src/`。`python3 kinkyu-isou/build.py` で `index.html` を作る |
| `world-health-map/` | 世界医療情報マップ | iPhone アプリ版は `world-health-map/app-ios/`（Capacitor。GitHub Actions の Mac で組み立てる） |
| `tokyo-3d/` | 東京3D（都心の街を実在の地図データから3Dで再現） | 本体は `src/`。`node tokyo-3d/build.mjs` で `index.html` を作る。地図データは OpenStreetMap（© の表示を消さない） |
| `shihou-app/` | 司法試験 合格ノート | |
| `mental-health-app/` | メンタルヘルス・マネジメント検定 問題集 | |
| `kokushi-app/` | ラップで国試（過去問を韻を踏んだラップで覚える。歌詞に出た過去問だけその場で解ける） | 本体は `src/app.html`（claude.ai 版と共通）。`python3 kokushi-app/build.py` で `index.html`（Pages版）を作る。Pages 版の CSP は例外として同じPCの VOICEVOX（127.0.0.1:50021）への接続だけ許可。iPhone アプリ版は `kokushi-app/app-ios/`（Capacitor。GitHub Actions の Mac で組み立てる）。iPhone 版は無料＋App 内課金（必修は無料、ほかの16分野は買い切り500円。Pages 版は全部無料のまま。2026-12-06 決定）。claude.ai 版（https://claude.ai/artifact/Vrqcr3xgQCx1hyEBDPzT4D）は 2026-12-02 から更新しない（利用者の希望。URL も案内しない） |

詳しくは各フォルダの README を参照。
