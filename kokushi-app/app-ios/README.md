# ラップで国試 iPhone アプリ版

Pages 版（`kokushi-app/index.html`）を [Capacitor](https://capacitorjs.com/) で包んだ iPhone アプリです。
世界医療情報マップと同じく、GitHub の Mac（GitHub Actions）で組み立てて App Store Connect に送ります。

## アプリ版の違い

- 楽器の音源・録音した人の声（VOICEVOX:ずんだもん）・過去問をすべてアプリに入れてあり、**電波がなくても動く**。
- 読み上げ・ラップのうち、録音のない歌詞は iPhone の日本語の声で読む（設定 → アクセシビリティ → 読み上げコンテンツ → 声 で「拡張」「プレミアム」の声を入れるとより自然）。
- **マナーモード（消音スイッチ）でも音が鳴る**（`AppDelegate.swift` で音の扱いを「再生」に設定）。
- パソコン向けの機能（VOICEVOX につなぐ・声の一括録音・PC保存版・ZIP保存）は出さない。
- アプリの ID: `io.github.ysk713.kokushi`、ホーム画面の名前: 「ラップで国試」、App Store の名前: 「ラップで国試」（App Store Connect 側の名前は手で変更する）。

## ファイル

| ファイル | 内容 |
|---|---|
| `build-www.mjs` | Pages 版から、アプリに入れるファイル一式（`www/`）を作る |
| `capacitor.config.json` | アプリの ID と名前 |
| `ios/` | Xcode のプロジェクト（世界医療情報マップのものを元に、通知・位置情報を外し、ID・名前・アイコン・起動画面を変えた） |
| `resources/icon.svg` | アイコンの元の絵（聴診器のチューブが音符になっている） |
| `../../.github/workflows/kokushi-app-ios.yml` | GitHub の Mac で組み立てる手順 |

アプリの中身を変えたいときは、`kokushi-app/src/app.html` を直して `python3 kokushi-app/build.py` で Pages 版を作り直す（アプリはそこから作られる）。

## TestFlight に送るには

1. GitHub のリポジトリ → **Actions** → 左の一覧から **kokushi-app-ios** を選ぶ
2. 右の **Run workflow** → 「App Store Connect（TestFlight）に送る」に印を付けて **Run workflow**
3. 30分ほどで App Store Connect の「ラップで国試」（旧名「医師国試ドリル」）→ TestFlight に届く（Apple の処理にさらに数十分かかることがある）

署名に使う鍵（シークレット）は世界医療情報マップと共通です。
