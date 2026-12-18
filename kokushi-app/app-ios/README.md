# ラップで国試 iPhone アプリ版

Pages 版（`kokushi-app/index.html`）を [Capacitor](https://capacitorjs.com/) で包んだ iPhone アプリです。
世界医療情報マップと同じく、GitHub の Mac（GitHub Actions）で組み立てて App Store Connect に送ります。

## アプリ版の違い

- 楽器の音源・歌声（VOICEVOX:あいえるたん・青山龍星など）・過去問をすべてアプリに入れてあり、**電波がなくても動く**。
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

## App Store に出すまで（2026-12-05 から準備）

1. **審査に出す版を作る**：上の「TestFlight に送るには」と同じ。TestFlight で一通り動くことを確かめる（電波を切っても歌声が出るか、過去問が開くか）。
2. **App Store Connect に文面と画像を入れる**（下の文面をそのまま使える。スクリーンショットは `store/screenshots-6.3/` の6枚（1206×2622。いまの App Store Connect の iPhone 欄「medium display」用）。`store/screenshots/` は同じ6枚の6.9インチ用 1320×2868）
3. **「App のプライバシー」**は「データを収集しない」を選ぶ。
4. **年齢区分**：「医療または治療に関する情報」は「まれ／軽度」、ほかはすべて「なし」。
5. **価格**：アプリは**無料**で、**App 内課金（買い切り 500円）**で必修以外の16分野が使えるようにする（2026-12-06 利用者が決定。下の「App 内課金」）。先に「ビジネス」で有料 App の契約・銀行口座・税金の情報を入れる（App 内課金にもこの契約が要る）。使っている声・音源・過去問はどれも有料でも使える（下の「権利の確認」）。**配信は日本だけ**（EU で売ると、登録した住所・電話がストアに出るため）。**Mac（Apple シリコン）での配信はしない**（「価格および配信状況」の「Make this app available」のチェックを外す）。
6. 「審査用メモ」に下の文を貼り、ビルドと App 内課金を選んで「審査に提出」。

### App 内課金（2026-12-06 から）
- **無料**：必修（約470組）。**購入後**：ほかの16分野も全部。1回買えばずっと使える（非消耗型）。購入の画面に「購入を復元」ボタンがある（Apple の決まり）。
- **Pages 版（ブラウザ）**はこれまでどおり全分野無料のまま。アプリの中には Pages 版への案内を出さない（Apple の決まりで、アプリの外の購入・無料版へ誘う案内は出せない）。
- しくみ：`ios/App/App/KokushiStore.swift`（StoreKit 2）が購入・復元・購入済みかの確認を行い、画面（`src/app.html` の `STORE`・`LOCKED()`）は結果だけを受け取る。支払いや Apple ID はページを通らない。
- **App Store Connect での作り方**：アプリ →「収益化」→「App 内課金」→「＋」→ 種類 **非消耗型**、参照名「全分野」、**製品 ID `io.github.ysk713.kokushi.full`**（`KokushiStore.swift` と同じにする）。価格 **¥500**、配信は日本。ローカリゼーション（日本語）：表示名「すべての分野」、説明「必修以外の16分野が使えるようになります（買い切り）」。審査用のスクリーンショットは `store/iap-review.png`、審査メモは「アプリの分野の欄で鍵の付いた分野を押すと、購入の案内が出ます」。
- 初めての App 内課金は、**アプリのバージョンと一緒に審査に出す**（バージョンのページの「App 内課金とサブスクリプション」で選ぶ）。
- **試し方**：TestFlight 版では、購入しても実際にはお金がかからない（サンドボックス）。鍵の分野を押す →「すべての分野を使えるようにする」→ 購入 → 鍵が外れる。アプリを消して入れ直し →「購入を復元」で鍵が外れることも確かめる。

### 権利の確認（2026-12-05）
- **VOICEVOX**：商用・非商用とも使える。VOICEVOX を使ったとわかるクレジットが要る（アプリの下の「クレジット」と privacy.html に書いてある）。
- **あいえるたん**（歌）：クレジット「VOICEVOX:あいえるたん」を書けば商用・非商用で使える。用途の例に「ゲーム、アプリ」が明記されている。禁止は、成人向け・公式と誤解させる使い方など（https://www.infiniteloop.co.jp/special/iltan/terms/）。有料で売るため、2026-12-05 に No.7（非商用のみ）から替えた。
- **青山龍星**（メッセージ）：クレジットを書けば商用・非商用で使える。企業が携わる形のときは事前確認が要る。
- **ずんだもん**：クレジットを書けば商用・非商用で使える。アプリでは「少し探せばわかる場所」にクレジットを書く。
- **波音リツ**（歌い方のお手本）：クレジットを書けば商用・非商用で使える。
- **過去問**：厚生労働省ホームページは公共データ利用規約（PDL1.0）。「出典：厚生労働省ホームページ …を加工して作成」と書き、厚生労働省が作ったように見せない（アプリ内に書いてある）。

## App Store の文面（そのまま使える）

**名前**: ラップで国試
**サブタイトル**（30字まで）: 医師国家試験の過去問を歌で覚える
**カテゴリ**: 教育（Education）／ 2つ目: ミュージック（Music）。医療（Medical）は審査が厳しくなるため使わない
**プライバシーポリシー URL**: https://ysk713.github.io/-/kokushi-app/privacy.html
**サポート URL**: https://github.com/ysk713/-/issues
**著作権**: 2026 ysk713
**キーワード**（100字まで）: 医学生,医学部,国家試験,暗記,聞き流し,語呂合わせ,ゴロ,覚え方,勉強,問題集,一問一答,必修,画像問題,韻,ヒップホップ,歌詞,音楽,試験対策,公衆衛生,循環器,小児科,産婦人科,マイナー科
（2026-12-18 見直し。名前とサブタイトルの言葉〈ラップ・国試・医師国家試験・過去問・歌・覚える〉は自動で検索に入るので、ここには書かない。使っていない CBT は外した。キーワードは審査に出すときにしか変えられないので、次の版で入れる。1.1・1.2 は旧版のまま）

**プロモーション用テキスト**（170字まで。審査なしで変えられる）
```
医師国家試験の過去問を、韻を踏んだ歌で覚える。17分野・200曲あまりの曲を聴きながら、歌詞に出てきた過去問をその場で解けます。新しく、別冊の写真を使う画像問題の曲も加わりました。必修は無料。電波がなくても使えます。
```
（2026-12-18 見直し。いまの中心の「完成曲を聴いて、その場で解く」と 1.2 の画像問題を入れた。画像問題は 1.2 からなので、1.2 が公開されてから App Store Connect に入れる。それまでの文：「医師国家試験の過去問を、韻を踏んだ歌で覚える。分野とジャンルを選ぶだけで、毎回ちがう暗記ソングができます。必修は無料。電波がなくても使えます。」）

**説明**
```
医師国家試験（第106〜120回）の過去問を、韻を踏んだ歌詞にして歌で覚えるアプリです。
必修は無料で使えます。ほかの16分野は、App 内課金（1回の購入、買い切り）で使えるようになります。月ごとの支払いはありません。

・分野を選ぶだけで作曲：必修・循環器・呼吸器・消化器・腎泌尿器・内分泌代謝・血液・神経・感染症・小児・産婦人科・精神・公衆衛生・整形外科・眼科・耳鼻咽喉科・皮膚科の17分野から選ぶと、過去問から作った歌詞で1曲できあがります。
・音楽のジャンル：Lo-fi、ヒップホップ、ロック、EDM、ジャズ、バラード、レゲエ、沖縄、和風など17種類。
・症例問題は4行で：年齢と主訴、決め手の所見、問い、答えと覚え方の流れで歌います。
・その場で解ける：歌詞に出てきた過去問は、タップするとその場で1問解けます（約6,600問）。
・覚えた行に印：覚えた歌詞に印を付けて、残りを重点的に復習できます。
・画像問題の曲：CT・MRI・心電図・眼底・皮膚などの別冊の画像を見て解く過去問も、歌で覚えられます。「解く」の画面に画像が出て、二本の指で大きくできます。
・穴埋め：歌詞の【答え】を隠して、覚えたか確かめられます。歌詞の行を押すと、その行から歌い直します。
・熱いメッセージ：ときどき曲の合間に、医師をめざす人への熱いメッセージが入ります。
・電波がなくても使える：歌声・楽器の音・過去問はすべてアプリに入っています。
・文字の大きさと着せ替えを選べます。

このアプリは学習用です。実際の診療や医学的な判断には使わないでください。歌詞の一部は過去問から自動で作っているため、誤りやぎこちない言い回しがあります。教科書や公式の資料で確認してください。
過去問の出典：厚生労働省ホームページ「医師国家試験問題および正答について」を加工して作成。このアプリは厚生労働省が作成したものではありません。
音声：VOICEVOX:あいえるたん、VOICEVOX:青山龍星、VOICEVOX:ずんだもん、VOICEVOX:波音リツ
```

**このバージョンの新機能（1.2）**（1.1 は 2026-12-17 に公開中を確認。1.2 は画像問題の曲が中心）
```
・画像問題の曲を18曲追加しました。CT・MRI・エックス線・眼底・皮膚などの画像を見て解く過去問90問を、歌で覚えられます。
・「解く」の画面に、問題の画像が出るようになりました。画像を押して、二本の指で広げると大きくなります。
・完成曲に「前奏を飛ばす」ボタンを付けました。
・言葉が聞き取りにくかった曲を作り直しました。
・画面の拡大を、二本の指で行う形にそろえました。
```

**審査用メモ（App Review Information → Notes）**
```
This is a study app for the Japanese national medical licensing examination. It turns past exam questions into rhyming lyrics and plays them as songs with sung vocals and instruments, so students can memorize them.

All content is bundled in the app and works offline: about 19,000 pre-generated voice clips (made with the VOICEVOX speech synthesis software, used under each voice's terms with credit), sampled instruments, and about 6,600 past exam questions (published by the Ministry of Health, Labour and Welfare of Japan, reused with attribution under its Public Data License). Tapping a question link in the lyrics opens the question so the user can answer it on the spot.

In-app purchase: the app is free. The 必修 (essential) subject is free; a one-time non-consumable purchase ("io.github.ysk713.kokushi.full") unlocks the other 16 subjects. Tap a locked subject (with a lock icon) in the 分野 (subject) list to see the purchase panel, which has a "購入を復元" (Restore Purchases) button.

How to try: choose a subject and a music genre, tap "かんたん作詞で作曲" (make a song), then tap "再生" (play). Tap "▸解く" next to a lyric line to answer that exam question.

The app does not give medical advice or diagnose, and states that it is for study only. No account or login is required. No data is collected; settings are stored only on the device.
```

### 気をつけること
- 「Web ページを包んだだけ」（ガイドライン 4.2）と言われたら、全部の歌声・楽器・過去問がアプリに入っていて電波なしで動くこと、マナーモードでも音が鳴ることを説明する。
- 断られたら、理由を見て直してから再提出する。
