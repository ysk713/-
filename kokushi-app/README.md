# ラップで国試

医師国家試験の過去問を、韻を踏んだラップで覚えるアプリです。歌が主役で、歌詞に出てきた過去問だけをその場で解けます（一般的な問題集の機能はありません）。ブラウザだけで動きます。

- 公開URL（GitHub Pages）: https://ysk713.github.io/-/kokushi-app/
- iPhone アプリ版: `app-ios/`（説明は [app-ios/README.md](app-ios/README.md)）
- claude.ai 版（https://claude.ai/artifact/Vrqcr3xgQCx1hyEBDPzT4D）は 2026-12-02 から更新していません（使うのは GitHub Pages 版と iPhone アプリ版）。

## できること

- **歌を聴く**：分野（1つ）×ジャンル（20種類）×ムードを選んで再生。開いたときは分野を問わない歌が自動で流れる準備ができている。一時停止・10秒戻る／進む・停止。
- **歌詞から過去問を解く**：歌詞の横の「第○回 ○-○ ▸解く」を押すと、その過去問が画面の上に開き、その場で答えて正解を確かめられる。過去問は厚生労働省が公開している第106〜120回（15回分・6,600問、`data/`）。
- **歌詞**：どのジャンルでも韻を踏んだラップ調。総数は約3,200行。手書きの国試ラップ（13分野×2行×20組＋サビ。`src/app.html` の `RAPLYR`）、過去問の一般問題から作った1,315組（`data/rapgen.json`、出典つき）、医者の心構え・医療倫理・患者第一の「熱いメッセージ」60組。1曲54行（手書き8組・過去問12組・熱いメッセージ4組・サビ3回）。作り方は `tools/lyrics/`。
- **韻の作り方**（日本語ラップの技法。Zeebra『日本語ラップメソッド』の考え方を参考にした）：
  - 韻＝言葉の母音をそろえること。2行1組で、行の終わり（脚韻）の母音を3文字以上そろえるのが目標（2〜3文字より長いほど面白い）。
  - 踏みたい言葉は、語順を入れ替えてでも行の最後に置く（倒置法）。例：「くり返せ【緊急手術】／取りに行け 復習」（きゅうしゅじゅつ／ふくしゅう）。
  - 過去問の組の2行目は `tools/lyrics/rerhyme.py` が、答えの読みと母音が長くそろう言葉を `tools/lyrics/rhymewords.py`（目標・力・心・学び・仲間・道・状態・動詞などの種類ごとに、意味が通る前置きつき）から選んで作る。母音の数え方は「おう」「えい」を伸ばす音として数える。
  - 2026-12-02 時点で、母音が3文字以上そろう組は 過去問の組 約87%、サビは全分野、メッセージは約半分。
- **覚えた歌詞**：各行の「✓ 覚えた」で2行1組ごとにチェック（このブラウザに保存）。チェックした組は次に作る曲から出ない（サビは対象外）。
- **2026-12-02 の変更**：ボーカルは「歌う」だけ（ラップの話し声は使わない）。熱いメッセージを100組に（1曲に4組）。症例の過去問から514組を追加（過去問の組は計1,829組、`tools/lyrics/gencase.py`）。ジャンルに「カノン進行」（I→V→vi→iii→IV→I→IV→V、ムードを変えても長調）。背景に心電図（拍の頭でR波）とイコライザ（再生中の音の強さ）をうっすら表示。着せ替え3種類（スタンダード・パステル・ポップ）。
- **声と楽器**：ボーカルは「歌う」「ラップ」の2つで、どちらも VOICEVOX:ずんだもんの声（`voice/` の録音。医学用語は確認済みの読み）。合いの手は、ラップの各行の最後の言葉（韻の言葉・答え）を横の人がくり返す形（ハイプマン。`e…`。行が終わった直後のすき間に入れ、入りきらない行には入れない。前奏だけ「ヨー！」`b0`）。合いの手と「熱いメッセージ」（`M…`・`sM…`。歌声は1オクターブ下）は VOICEVOX:青山龍星（熱血）。「ラップ」は話し声の録音（`P…a/b`・`G…a/b`・`M…a/b`）、「歌う」は VOICEVOX の歌声合成で作った歌声（`s…`。1行1本、テンポ96・ハ長調＝イ短調のペンタトニックのメロディ。`clips.json` の `sing` に頭の休みの秒数と小節数）。「歌う」のときは曲のテンポと調を歌声に合わせる。歌声の作り方は `tools/sing/`。楽器はジャンルに合う生楽器の音（`snd/`）を自動で選ぶ。
- 画面の下の「このアプリについて」に、注意書き・出典・クレジットを表示。

## 版の違い

| | claude.ai 版 | GitHub Pages 版 | iPhone アプリ版 |
|---|---|---|---|
| 開き方 | claude.ai のリンク | 公開URL | TestFlight／App Store |
| VOICEVOX が直接歌う | 使えない | 使える | 使えない |
| インターネット | 必要 | 必要（最初の読み込み） | 不要 |

以前あった「PC保存版」（オフラインで開くファイル）は、問題集の機能を外したときに無くしました。

## VOICEVOX が直接歌う（Pages 版）

同じPCで起動している VOICEVOX（http://127.0.0.1:50021）に楽譜を送り、歌声を作ってもらいます。PCの外には何も送りません。

はじめに1回だけ、VOICEVOX の設定画面（http://127.0.0.1:50021/setting）の「Allow Origin」に次を入れ、VOICEVOX を再起動します。

- Pages 版: `https://ysk713.github.io`

両方使う場合は半角スペースで区切って両方入れます。ブラウザが「ローカルネットワークへのアクセス」を聞いてきたら「許可」を押します。

## ファイル構成と作り方

- `src/app.html` … 本体（claude.ai 版とそのまま共通）
- `index.html` … Pages 版。`python3 kokushi-app/build.py` で `src/app.html` から作る（直接編集しない）
- `voice/` … VOICEVOX で録音した人の声（MP3）と `clips.json`（どの行の声か、クレジット）。読み上げ40・ラップ60、すべて VOICEVOX:ずんだもん。声を公開・配布するときはクレジット表記が必要
- `snd/` … 楽器の録音サンプル（MP3）と `meta.json`。作り方は `tools/snd/`（`build_real.py`・`build_rdrums.py`）。
  - ドラム（`rdrum_std`・`rdrum_power`・`rdrum_jazz`）：Virtuosity Drums（https://github.com/sfzinstruments/virtuosity_drums 、CC0）。本物のドラムセットの録音で、強弱3段階×交互打ち。マイクの混ぜ方を変えて3種類（ふつう・迫力・ジャズ）。
  - ピアノ：Salamander Grand Piano（Alexander Holm。https://github.com/sfzinstruments/SalamanderGrandPiano 、CC BY 3.0）。
  - エレピ：jRhodes3d（Jeff Learman。https://github.com/sfzinstruments/jlearman.jRhodes3d 、サンプルは CC BY）。
  - 弦楽合奏・バイオリン・チェロ・フルート・トランペット・ホルン（brass）・ハープ・マリンバ：VSCO 2 Community Edition（https://github.com/sgossner/VSCO-2-CE 、CC0）。
  - ウッドベース（bass_acoustic）：Karoryfer Meatbass（https://github.com/sfzinstruments/karoryfer.meatbass 、CC0）。
  - ひずみギター・シンセ・パッド・コーラス・三味線・琴・尺八・スチールドラム・和太鼓・バンジョー・クラビネット・アコーディオン・ハーモニカ・ビブラフォン・チェンバロ・スラップベース・シンセベース：FluidR3 GM（Frank Wen 作。midi-js-soundfonts〔https://github.com/gleitz/midi-js-soundfonts 〕で書き出された音、CC BY 3.0）。作り方は `tools/snd/build_fluid.py`。
  - ギター3種・エレキベース・サックス・オルガンは tonejs-instruments（Nicholas Brosowsky ほか。https://github.com/nbrosowsky/tonejs-instruments 、CC BY 3.0）。ドラムの808・ブラシは GeneralUser GS（S. Christian Collins 作。改変・同梱自由。`snd/LICENSE-GeneralUser-GS.txt`）から書き出したもの。

Pages 版の Content-Security-Policy は外部への通信を禁止しています。例外は同じフォルダの `snd/` と、同じPCの VOICEVOX（127.0.0.1 / localhost のポート50021）だけです。

## 注意

- 歌詞の医学的内容は利用者も確認してください。
- 過去問（`data/`）は、厚生労働省ホームページの各回「医師国家試験問題および正答について」（URL は `tools/pages.txt` とアプリ画面に表示）を加工して作成しました（問題文・選択肢の文字起こしと正答の付記。別冊の画像は含まない）。厚生労働省ホームページのコンテンツは「公共データ利用規約（第1.0版）」（PDL1.0）で利用でき、国家試験問題は例外（別紙）に入っていないことを確認しています（https://www.mhlw.go.jp/chosakuken/）。アプリ画面にも出典と「厚生労働省が作成したものではない」旨を表示しています。
- 取り出しの手順は `tools/parse_all.py`。第106・107・110〜116回は PDF の数字（1けたの数字）や外字が文字として取り出せなかったため、`tools/fixpdf.py`（埋め込みフォントの字形名を Adobe-Japan1 の表で Unicode に直す）と `tools/fix113.py`（第113回。字形を OCR して数字に直す）で直してから取り出した。〈 〉が別の記号に化けていたのも自動で戻した。それでも数字が抜けている疑いのある問題は「要確認」にして最初は出さない。第101〜105回は画像だけの PDF のため、第95〜100回は未対応のため、まだ入れていません。各回の公開ページは埼玉医科大学図書館の「医師国家試験問題」のページ（https://opac.saitama-med.ac.jp/drupal/ja/node/99 ）の一覧で確認した。
- 文字起こしは自動で行い、第119回は図のまわりで順番が崩れた7問を原本と照らして手で直しました（`tools/fixes119.py`）。細部が原本と異なる可能性があるため、気づいたら直してください。
- 声（`voice/`）は VOICEVOX:ずんだもん。音源利用規約（https://zunko.jp/con_ongen_kiyaku.html ）により、商用・非商用とも「VOICEVOX:ずんだもん」のクレジットを、アプリでは紹介画面など少し探せばわかる場所に書く必要がある（アプリの「このアプリについて」に表示。App Store の説明文にも書くこと）。VOICEVOX ソフトウェア利用規約（https://voicevox.hiroshiba.jp/term/ ）でも VOICEVOX を使ったことがわかるクレジットが必要。
- 合いの手と熱いメッセージの声は VOICEVOX:青山龍星。青山龍星の利用規約（https://www.virvoxproject.com/voicevoxの利用規約 ）では、個人が作った音声は「VOICEVOX:青山龍星」とクレジットを書けば商用・非商用で使える。企業が関わる形で使う場合は、ななはぴ（https://v.seventhh.com/contact/ ）に事前確認が必要。クレジットはアプリの「このアプリについて」に表示（App Store の説明文にも書くこと）。
- 「ずんだもん」は SSS合同会社の登録商標（ソフトウェア・教育娯楽の区分を含む）。アプリ名・ストアの名前には使わない。キャラクターのイラストは東北企業以外は商用利用できないので使わない。`voice/` の音声ファイルは、このアプリで使うためのもので、ほかの目的での利用を許すものではない（再許諾は規約で禁止）。
