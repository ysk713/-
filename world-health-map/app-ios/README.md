# 世界医療情報マップ iPhone アプリ版

Web 版（`world-health-map/`）を [Capacitor](https://capacitorjs.com/) で包んだ iPhone アプリです。
Mac がなくても、GitHub の Mac（GitHub Actions）で組み立てて App Store Connect に送れます。

## アプリ版だけの機能

- **感染症ニュースの通知**: 今いる国（📍 今いる国を登録）や、国の画面で「🔔 通知」を押した国に、病名の付いた新しいニュースが出たら知らせる。
  - サーバーは使わない。iPhone がアプリを閉じている間にときどき（目安は数時間おき。時刻は iPhone が決める）データを読み、端末の中で通知を出す（`runners/news-alert.js`）。
  - 低電力モードのときや、アプリを上にスワイプして終了したあとは、確認が遅れたり止まったりする。
- **電波がなくても見られる**: 一度読んだ国のデータは端末に取っておき、電波がないときはそれを表示する。
- **共有**: 国の画面の「↗ 共有」で、その国のページ（Web 版）を共有メニューから送れる。
- 動画は YouTube アプリ（または Safari）で開く。地図・国・空港のデータはアプリに入っていて、毎朝の収集データだけを公開サイトから読む。

## ファイル

| ファイル | 内容 |
|---|---|
| `build-www.mjs` | Web 版からアプリに入れるファイル一式（`www/`）を作る |
| `runners/news-alert.js` | 通知の見張り役（Background Runner） |
| `capacitor.config.json` | アプリの ID（`io.github.ysk713.worldhealthmap`）・見張り役の設定 |
| `ios/` | Xcode のプロジェクト（`npx cap add ios` で作ったもの。アイコン・通知・位置情報の設定を足してある） |
| `resources/icon.svg` | アイコンの元の絵 |
| `store/screenshots/` | App Store 用のスクリーンショット（6.9インチ、1320×2868。英語 `en-*`、日本語 `ja-*`） |
| `../../.github/workflows/world-health-map-ios.yml` | GitHub の Mac で組み立てる手順 |

手元で `www/` を作り直すとき: `npm ci && npm run sync`（Web 版の app.js などを直したら、これでアプリにも入る）

## App Store に出すまでの手順

### 1. Apple Developer Program に登録する（あなたの作業）
- https://developer.apple.com/programs/enroll/ から登録（年額 99 米ドル。日本では円で表示）。個人なら本名が販売者として表示される。
- 登録が終わったら、https://developer.apple.com/account の「メンバーシップの詳細」にある **チーム ID**（英数字10文字）を控える。

### 2. App Store Connect にアプリを作る（あなたの作業）
- https://appstoreconnect.apple.com → 「アプリ」→「＋」→「新規アプリ」
  - プラットフォーム: iOS / 名前: `World Health News Map`（使われていれば少し変える）/ 主言語: 英語
  - バンドル ID: `io.github.ysk713.worldhealthmap`（一覧になければ、Certificates, Identifiers & Profiles の Identifiers で同じ ID を登録してから選ぶ）
  - SKU: `world-health-map`（自由な文字列）

### 3. GitHub から送れるように API キーを作る（あなたの作業）
- App Store Connect →「ユーザとアクセス」→「統合」→「App Store Connect API」→「チームキー」で、アクセス権 **Admin** のキーを作る（証明書を自動で作るために Admin が要る）。
- **キー ID**・**発行者 ID（Issuer ID）** を控え、`.p8` ファイルをダウンロードする（一度しかダウンロードできない）。
- GitHub のリポジトリ →「Settings」→「Secrets and variables」→「Actions」→「New repository secret」で 4つ登録する:

| 名前 | 中身 |
|---|---|
| `APPLE_TEAM_ID` | チーム ID |
| `ASC_KEY_ID` | キー ID |
| `ASC_ISSUER_ID` | 発行者 ID |
| `ASC_KEY_P8` | `.p8` ファイルをテキストで開いた中身すべて（`-----BEGIN PRIVATE KEY-----` から最後の行まで） |

### 4. 組み立てて TestFlight に送る
- GitHub の「Actions」→「world-health-map-ios」→「Run workflow」→「App Store Connect（TestFlight）に送る」に印を付けて実行（20〜30分）。
- 終わると App Store Connect の「TestFlight」にビルドが出る（処理に十数分）。iPhone に TestFlight アプリを入れると、自分で試せる。

### 5. 審査に出す（あなたの作業。文面は下にある）
- App Store Connect のアプリのページで、説明文・キーワード・スクリーンショット（`store/screenshots/`）・サポート URL・プライバシーポリシー URL を入れる。
  - スクリーンショットは「iPhone 6.9インチ」の欄に、英語（en-US）は `en-1`〜`en-5`、日本語（ja）は `ja-1`〜`ja-5` を番号順に入れる（1 地球儀 → 2 国の画面 → 3 空気の質とワクチン → 4 ツアー → 5 空港と路線）。6.9インチを入れれば、ほかの大きさは自動で使われる。App Store Connect が「iPhone with Dynamic Island（medium display）」の欄しか出さないときは、`store/screenshots/6.3inch/`（1206×2622）を入れる。どちらも透明度なしの PNG（透明度があるとはじかれる）。
  - 日本語の欄を作るときは、右上の言語メニューから「日本語」を追加し、下の日本語の名前・説明を入れる。
- 「App のプライバシー」は「データを収集しない」を選ぶ。
- 年齢区分の質問に答え、「審査用メモ」に下の文を貼り、ビルドを選んで「審査に提出」。

## App Store の文面（そのまま使える）

**名前**: World Health News Map（日本語の欄: 世界医療情報マップ）
**サブタイトル**（30字まで）: Outbreak news on a 3D globe（日本語の欄: 地球儀で見る世界の感染症ニュース）
**プロモーション用テキスト**（170字まで。審査なしで後から変えられる）: Today's health and outbreak news from every country, on a globe you can spin. Air quality, vaccine guides and flight tours included.
（日本語: 世界中の医療・感染症ニュースを、回せる地球儀で。空気の質、ワクチンガイド、飛行機で巡るツアーも。）
**カテゴリ**: ニュース（News）／ 2つ目: 医療（Medical）は審査が厳しくなるため、旅行（Travel）を推奨
**プライバシーポリシー URL**: https://ysk713.github.io/-/world-health-map/privacy.html
**サポート URL**: https://github.com/ysk713/-
**キーワード**: outbreak,disease,health news,travel health,epidemic,WHO,infection,globe,map,alert

**説明（英語）**
```
Spin the globe and tap any country to see the latest health and outbreak news, videos and official links – updated every morning.

• Outbreak alerts: register where you are (or any country or city) and get a notification when new disease news appears there. A test button lets you check that alerts reach your phone.
• Disease map: pick a disease to see which countries it is being reported in.
• Air quality: current AQI and PM2.5 for the main cities of each country.
• Vaccine guide: a plain summary of the CDC and UK TravelHealthPro travel-vaccine advice for each country, with links to the original pages.
• Tours: fly around the world, a region or a single country to catch today's highlights, with pause, skip and the national anthem if you like.
• News types: health first, plus diplomacy, politics, economy, culture, society and sports.
• Airports & routes: see airports worldwide and the great-circle distance and typical flight time between two of them.
• Works offline with the news you already opened. English and Japanese.

News is collected automatically from media outlets and public-health agencies (WHO, CDC, ECDC and others) and may contain errors. This app is not medical advice and is not affiliated with any government or health organization. Always check official sources before making travel or medical decisions.
```

**説明（日本語。日本語の情報も付けるとき）**
```
地球儀を回して国をタップすると、その国の最新の医療・感染症ニュース、動画、公的機関の情報が見られます。毎朝自動で更新します。

・感染症ニュースの通知：今いる国や気になる国・都市を登録すると、新しい感染症のニュースが出たときに通知します。「通知のテスト」で届くか確かめられます。
・病気の分布：病名を選ぶと、どの国で報道されているかを地図で表示します。
・空気の質：各国の主な都市の、いまの AQI と PM2.5 を表示します。
・ワクチンガイド：米国 CDC と英国 TravelHealthPro の渡航ワクチンの勧めを国ごとにわかりやすくまとめ、元のページへのリンクを付けています。
・ツアー：世界・地域・国内を飛行機で巡りながら、今日のハイライトを紹介します。一時停止・次の国へ・国歌の再生もできます。
・ニュースの種類：医療に加えて、外交・政治・経済・文化・社会・スポーツも選べます。
・空港・航空路線：世界の空港を地図に表示し、2つの空港の間の距離と飛行時間の目安を出します。
・一度開いたニュースは電波がなくても見られます。英語と日本語に対応。

ニュースは報道機関や公的機関（WHO、CDC、ECDC など）から自動で集めたもので、誤りを含むことがあります。医療上の助言ではなく、政府や保健機関とは関係ありません。渡航や受診の判断は、必ず公的機関の情報を確認してください。
```

**App Review Information（審査に必要な情報）の欄**
- サインインが必要: **いいえ**（チェックを外す。ログインもアカウントもない）
- 連絡先（姓・名・電話番号・メール）: 審査担当から連絡を受ける人を入れる（個人情報なのでこのファイルには書かない）
- 添付ファイル: なし
- メモ: 下の文を貼る（2026-12-13 更新。ここへ行く・旅の予約サイトへのリンク・日本の在外公館の地図を足した）

**審査用メモ（App Review Information → Notes）**
```
This app shows publicly available news headlines about health and disease outbreaks by country. Headlines are collected daily from public RSS feeds of news outlets and public-health agencies (WHO, CDC, ECDC) and from the YouTube Data API, and are only shown as headlines with links to the original sources. The app does not give medical advice, does not diagnose, and states clearly that it is unofficial and that users must check official sources.

Native features: local notifications for new outbreak news in countries the user registers (checked with a background task, no server, no personal data), optional one-time location to find the user's country (never stored or sent), offline viewing of downloaded news, and the iOS share sheet.

How to try the notifications: tap any country → "Register for alerts" and allow notifications. Then close the country (×) and scroll down below the globe to "News alerts for your places", and tap "Send a test alert". A test notification appears within a few seconds. Real alerts are checked in the background by iOS (Background App Refresh), so their timing depends on the system.

Other content sources: air quality from Open-Meteo (Copernicus CAMS, CC BY 4.0); vaccine guide summarised from the public CDC Yellow Book / TravelHealthPro pages with links to them (general travel information, not individual advice); national anthem recordings streamed from Wikimedia Commons (public domain or free licences); airport data from OurAirports (public domain); map data from Natural Earth; locations of Japanese embassies and consulates from the public website of the Ministry of Foreign Affairs of Japan.

Travel links: on a country or embassy card, "Go here" picks the nearest airport and opens the "Airports & routes" tab. That tab shows plain search links to public flight and hotel sites (Google Flights, Skyscanner, Booking.com, Expedia, Agoda, Google Hotels, etc.) that open in Safari. There are no in-app purchases, no bookings or payments inside the app, and no affiliate or referral links.

No account or login is required. No data is collected.
```

## 気をつけること

- 審査では、医療・感染症の情報アプリとして説明を求められることがある。上の審査用メモと、アプリ内の注意書き・プライバシーポリシーで答える。断られたら、理由を見て直してから再提出する。
- Web 版の画面を直したら、アプリにも反映するには 4. をもう一度実行して新しいビルドを審査に出す（ニュースのデータは毎朝自動で新しくなるので、再提出は要らない）。
- 地図の国境・名称は Natural Earth（world-atlas）のデータによる。
