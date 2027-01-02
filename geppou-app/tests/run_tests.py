"""ブラウザ版（geppou/）の自動テスト。

    python3 geppou-app/tests/run_tests.py          # すべて実行
    python3 geppou-app/tests/run_tests.py 集計     # 名前に「集計」を含むテストだけ

答えの分かっている見本の月報（fixtures.py、すべて架空）を実際のブラウザ（Chromium）で取り込み、
読み取り・集計・未提出・異動・AI用テキスト・PDF・バックアップの結果が答えと一致するかを確かめる。
あわせて、アプリが外部（インターネット）へ一切通信していないことも確かめる。
修正のたびに実行し、すべて ✓ になってから公開する。

必要なもの: Python の playwright（Chromium 入り）, pypdf, reportlab, openpyxl, python-docx, Pillow, IPAゴシック
"""
import base64
import functools
import http.server
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
import traceback
import unicodedata
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import fixtures  # noqa: E402

TESTS = []


def test(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


def eq(actual, expected, what=""):
    if actual != expected:
        raise AssertionError(f"{what}: {expected!r} のはずが {actual!r}")


def nfkc(pairs):
    # アプリは全角の記号・英数字を半角にそろえて読む（［かぜ］→[かぜ]）
    return [(unicodedata.normalize("NFKC", n), c) for n, c in pairs]


def ok(cond, what):
    if not cond:
        raise AssertionError(what)


# ----------------------------------------------------------------------- 準備

def start_server():
    handler = functools.partial(QuietHandler, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class App:
    """1つのブラウザ（保存領域つき）でアプリを開く。外部への通信はすべて止めて記録する"""

    def __init__(self, browser, base, query=""):
        self.base = base
        self.external = []
        self.errors = []
        # テストの道具（Playwright の wait_for_function）は文字列を JavaScript として評価するので、CSP を外して動かす（CSP そのものは t_security_basics で確かめる）
        self.ctx = browser.new_context(viewport={"width": 1300, "height": 900}, service_workers="block", accept_downloads=True, bypass_csp=True)
        self.ctx.route("**/*", self._route)
        # 月報のPDF・バックアップのパスワードは、利用者が最初に入れてこのPCに覚える（テストでは架空のパスワードを覚えた状態から始める）
        if not getattr(self, "no_pass", False):
            self.ctx.add_init_script(f"try {{ if (!sessionStorage.getItem('geppou.passInit')) {{ localStorage.setItem('geppou.pdfpass', {fixtures.PASSWORD!r}); sessionStorage.setItem('geppou.passInit', '1'); }} }} catch (e) {{}}")
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: self.errors.append(str(e) + (" @ " + (e.stack or "").split("\n")[1].strip() if getattr(e, "stack", None) and len((e.stack or "").split("\n")) > 1 else "")))
        self.open(query)

    def _route(self, route):
        u = urlparse(route.request.url)
        if u.scheme in ("http", "https") and u.netloc != urlparse(self.base).netloc:
            self.external.append(route.request.url)
            route.abort()
        else:
            route.continue_()

    def open(self, query=""):
        self.page.goto(f"{self.base}/geppou/{query}")
        self.page.wait_for_function("typeof state !== 'undefined' && !!document.querySelector('#tabs button') && (window.appReady === true || /pdfjob|tourtab/.test(location.search))")
        # 「詳しい分析」「詳細設定」はふだん閉じているが、テストでは中の部品を操作するので開いておく（閉じている既定は t_simplify で確かめる）
        self.page.evaluate("typeof savePref === 'function' && (savePref('advSettingsOpen', true), savePref('advStatsOpen', true), savePref('secDetOpen', true))")
        if self.page.evaluate("document.querySelector('#notice') && document.querySelector('#notice').open"):
            self.page.check("#noticeOk")
            self.page.click("#noticeBtn")
        self.page.wait_for_timeout(300)
        # サマリーのタブは、はじめは公館名の一覧だけを出す。テストでは全部のカードを表示しておく（サマリーの一覧そのものは専用のテストで確かめる）
        self.page.evaluate("() => { try { if (loadPrefs().sumShowAll === undefined) savePref('sumShowAll', true); } catch (e) {} }")

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg)

    def tab(self, name):
        # まとめたタブ（邦人対応・医務官の異動・推移・AI分析）は、まとめ先のタブを押してから中の切り替えで開く
        grp = self.page.evaluate(f"(GROUP_OF['{name}'] || '{name}')")
        self.page.click(f'#tabs button[data-page="{grp}"]')
        self.page.wait_for_timeout(200)
        if self.page.evaluate("page") != name:
            self.page.click(f'.subnav [data-sub="{name}"]')
        self.page.wait_for_timeout(400)

    def answer(self, accept=True, timeout=10000):
        """アプリの確認（押した場所のそばに出る .askpop）に答える。確認の文を返す"""
        self.page.wait_for_selector(".askpop", timeout=timeout)
        msg = self.page.inner_text(".askpop .askmsg")
        self.page.click(".askpop .askok" if accept else ".askpop .askno")
        return msg

    def close(self):
        self.ctx.close()


# ----------------------------------------------------------------------- 個々の読み取り（関数単位）

@test("公館名の正規化（表記ゆれ）")
def t_canonical(app):
    for raw, want in [("在ケニア日本国大使館", "ケニア"), ("在ケニア大使館", "ケニア"), ("ケニア", "ケニア"),
                      ("在フィリピン日本国大使館", "フィリピン"), ("在タイ大使館", "タイ")]:
        eq(app.js("(s) => canonical(s)", raw), want, raw)
    eq(app.js("canonical('在存在しない国大使館')"), None, "存在しない公館")


@test("ファイル名・本文から対象月を読む")
def t_month(app):
    for name, want in [("ケニア_202607_月報.pdf", "2026-07"), ("2026年8月_ウガンダ.docx", "2026-08"),
                       ("令和8年7月 ケニア.docx", "2026-07"), ("R8.7 ケニア.pdf", "2026-07"),
                       ("2026-08/ケニア.pdf", "2026-08"), ("ケニア.pdf", None), ("ケニア_202613.pdf", None)]:
        eq(app.js("(s) => monthFromName(s)", name), want, name)
    eq(app.js("detectMonth('受診者数等調査票\\n（2026年7月分）', 'x.pdf')"), "2026-07", "本文の年月")
    eq(app.js("detectMonth('令和8年9月', 'x.pdf')"), "2026-09", "本文の令和")
    eq(app.js("['月報_2025011.pdf', 'ケニア2025012.pdf', 'x/2025001/a.pdf'].map(monthFromName)"), ["2025-11", "2025-12", "2025-01"], "年4桁＋月3桁のファイル名")
    eq(app.js("['202511', '2025011', '2025/11', '2025-1', '2025年11月', 'R7.11', '令和7年11月', '202511年', '', '202513', 'abc'].map(parseMonthInput)"),
       ["2025-11", "2025-11", "2025-11", "2025-01", "2025-11", "2025-11", "2025-11", "2025-11", "", None, None], "手入力の年月")


@test("甲表（受診者数）の読み取り")
def t_kou(app):
    r = app.js("(t) => parseKou(t)", fixtures.pages_of("ケニア_202607_月報.pdf")[0])
    eq(r["embassy"], "在ケニア日本国大使館", "公館")
    eq(r["officer"], "架空 一郎", "医務官")
    eq(r["counts"], [10, 5, 3, 18], "受診者数")


@test("乙表（病名と件数）の読み取りと疾病分類")
def t_otsu(app):
    r = app.js("(t) => parseOtsu([t])", fixtures.pages_of("ケニア_202607_月報.pdf")[1])
    eq([(d["name"], d["count"]) for d in r], nfkc(fixtures.REPORTS["ケニア_202607_月報.pdf"][4]), "病名と件数")
    cats = app.js("['デング熱','胃腸炎','健康診断','湿疹'].map(classify)")
    ok(all(cats), f"分類できない病名がある: {cats}")
    eq(len(set(cats)), 4, "4つの病名が別々の分類になること")
    # 病名の欄が折り返して件数の数字がはさまったとき（「高尿酸 2 血症(2)」）はつなぐ。「血症」だけは病名にしない
    r = app.js("(t) => parseOtsu([t]).map(d => [d.name, d.count])", "E79 高尿酸 2 血症(2)\n糖尿病(3) 血症(1)")
    eq(r, [["高尿酸血症", 2], ["糖尿病", 3]], "折り返した病名・切れ端")
    # 分類の見出しやICDコードに病名の前半がくっついたとき（「内分泌，栄養及び代謝疾患高尿酸 血症(9)」）
    r = app.js("(t) => parseOtsu([t]).map(d => [d.name, d.count])", "内分泌，栄養及び代謝疾患高尿酸\n血症(9) プリン及びピリミジン代謝障害(5)\nE79高尿酸 血症(2)")
    eq(r, [["高尿酸血症", 9], ["プリン及びピリミジン代謝障害", 5], ["高尿酸血症", 2]], "見出し・コードにくっついた病名の前半")
    # 以前に作った自動のサマリーに「血症」が残っていても、作り直して載せない
    r = app.js("""(() => { const k = '2026-08|テスト国2'; state.reports[k] = {month: '2026-08', post: 'テスト国2', region: 'アジア・大洋州', total: 9, staff: 9, family: 0, other: 0, hei: '', summaryAuto: true,
        summary: '主な疾病：血症9件', diseases: [{name: '血症', count: 9}, {name: '感冒', count: 3}]}; clearCaches(); upgradeSummaries(true); const t = state.reports[k].summary; delete state.reports[k]; clearCaches(); return t; })()""")
    ok("血症" not in r and "かぜ" in r, "サマリーに血症が残る: " + r)
    # 以前に保存した検定・推定の結果（表と文）からも「血症」を除く
    r = app.js("""(() => { const keep = state.statNotes; state.statNotes = [{id: 't', title: '件数の異常な増加', text: ['うち、偶然とは言いにくいもの：フィリピンのインフルエンザ、インドネシアの血症、インドネシアのプリン及びピリミジン代謝障害。', '血症だけのもの：インドネシアの血症。'],
        head: ['公館', '病名', '今月'], rows: [['フィリピン', 'インフルエンザ', '10'], ['インドネシア', '血症', '9'], ['インドネシア', 'プリン及びピリミジン代謝障害', '5']]}];
        clearCaches(); const x = state.statNotes[0]; const out = [x.text, x.rows.map(r => r[1])]; state.statNotes = keep; return out; })()""")
    # まとめで付けた名前が標準のまとめの言い換えなら、標準のまとめに入れる（自分で付けた別の名前はそのまま）
    eq(app.js("""(() => { const keep = state.groups; state.groups = {'感染性胃腸炎（疑い）': '感染性胃腸炎（疑い）', '単純ヘルペスウイルス感染症': '単純ヘルペスウイルス感染症', 'X病': '自作のまとめ'};
        const r = ['感染性胃腸炎（疑い）', '胃腸炎（疑い）', '単純ヘルペスウイルス感染症', 'X病'].map(groupOf); state.groups = keep; return r; })()"""),
       ["胃腸炎・下痢症", "胃腸炎・下痢症", "単純ヘルペス", "自作のまとめ"], "胃腸炎（疑い）・ヘルペスのまとめ")
    eq(r, [["うち、偶然とは言いにくいもの：フィリピンのインフルエンザ、インドネシアのプリン及びピリミジン代謝障害。", "血症だけのもの：。"], ["インフルエンザ", "プリン及びピリミジン代謝障害"]], "保存した検定の結果から血症を除く")
    r = app.js("""(() => { const k = '2026-08|テスト国'; state.reports[k] = {month: '2026-08', post: 'テスト国', region: 'アフリカ', total: 1, diseases: [{name: '血症', count: 2}, {name: '貧血', count: 1}]};
        clearCaches(); const n = diseasesOf('2026-08').filter(d => d.post === 'テスト国').map(d => d.name); delete state.reports[k]; clearCaches(); return n; })()""")
    eq(r, ["貧血"], "保存済みの「血症」は載せない")


@test("配置表：同じ欄の2人（離任・着任）・印だけの空席・ふりがなで同じ人。医務官の異動に反映し、保存した配置表を見られる")
def t_roster_transfer(app):
    def sheet(rows):
        return "医 務 官 等 配 置 表\n(令和8年9月1日現在 在外公館定員104公館108名)\n" + "\n".join(rows)
    base = ["1 インド 架空 一郎 かくう いちろう R07.01.24 救急医学", "2 インドネシア 見本 二郎 みほん じろう R07.03.30 内科",
            "3 カンボジア 産 試作 三郎 しさく さぶろう R07.05.29 外科", "4 スリランカ 検証 四子 けんしょう よんこ R08.07.01 精神科"]
    tail = ["%d %s 例示 %s れいじ %s R07.01.01 内科" % (i, p, k, h) for i, (p, k, h) in enumerate([("ネパール", "七郎", "しちろう"), ("パキスタン", "八郎", "はちろう"),
            ("バングラデシュ", "九郎", "くろう"), ("フィリピン", "十郎", "じゅうろう"), ("ベトナム", "十一", "じゅういち"), ("ラオス", "十二", "じゅうに")], start=8)]
    aug = sheet(base + ["5 英国 広 試験 健 しけん たけし R04.10.25 内科", "6 タイ 広", "7 タイ メ 草案 潔 そうあん きよし R07.03.16 精神科", "8 マラウイ 下書 覚子 したがき さとこ R06.08.05 産婦人科"] + [l.replace(l.split()[0], str(int(l.split()[0]) + 1), 1) for l in tail])
    sep = sheet(base + ["5 英国 広 試験 健 しけん たけし R04.10.25 内科", "検証 寛治 けんしょう かんじ R08.09.22 内科",
                        "6 タイ 広 架空 志保 かくう しほ R08.08.31 外科", "7 タイ メ 草案 潔 そうあん きよし R07.03.16 精神科", "8 マラウイ 下書 寛子 したがき さとこ R06.08.05 産婦人科"] + [l.replace(l.split()[0], str(int(l.split()[0]) + 1), 1) for l in tail])
    r = app.js("""([a, b]) => { const keep = state.rosters; const ra = parseRosterText(a), rb = parseRosterText(b);
        const pick = (rs, p) => rs.find(x => x.post === p);
        const out = { uk: pick(rb, '英国'), thA: pick(ra, 'タイ'), thB: pick(rb, 'タイ') };
        state.rosters = {'2026-08': ra, '2026-09': rb}; clearCaches(); out.tr = transfers().filter(t => t.month === '2026-09').map(t => [t.month, t.post, t.before, t.after]);
        state.rosters = keep; clearCaches(); return out; }""", [aug, sep])
    eq(r["uk"]["officer"], "検証 寛治", "同じ欄の2人：発令の新しい方がいまの医務官")
    eq([(o["name"], bool(o.get("leaving"))) for o in r["uk"]["officers"]], [("試験 健", True), ("検証 寛治", False)], "離任・着任")
    eq([(o["name"], o["kana"], o["mental"]) for o in r["thB"]["officers"]], [("架空 志保", "かくう しほ", False), ("草案 潔", "そうあん きよし", True)], "2人体制の氏名とふりがな")
    ok(all(o["name"] != "広" for o in r["thA"]["officers"]), "印だけの欄を氏名にした: " + str(r["thA"]["officers"]))
    eq(r["tr"], [["2026-09", "英国", "試験 健", "検証 寛治"], ["2026-09", "タイ", "（空席）", "架空 志保"]], "異動（ふりがなが同じ人は同じ人）")
    # 保存した配置表の一覧
    app.js("(a) => { window._keepR = state.rosters; state.rosters = {'2026-09': parseRosterText(a)}; }", sep)
    app.tab("import")
    app.page.click("#rosterSaved details summary >> nth=0")
    app.page.wait_for_selector("#rosterSaved .rstbl table", timeout=5000)   # 中身の表は開いたときに作る
    t = app.page.inner_text("#rosterSaved")
    ok("2026年9月" in t and "検証 寛治（着任 2026/09/22）" in t, "保存した配置表が見られない: " + t[:300])
    app.js("state.rosters = window._keepR; clearCaches(); 0")


@test("病名の分類：ICD-10の分類名・表のごみ（罫線・コード・見出し）・ふりがな書きにも対応する")
def t_icd_names(app):
    cases = [("その他の家具からの転落", "外傷・中毒"), ("その他の膀胱障害", "腎尿路生殖器"), ("遺残胎盤及び遺残卵膜,出血を伴わないもの", "妊娠・出産"),
             ("既知の胎位異常又はその疑いのための母体ケア", "妊娠・出産"), ("硝子体の障害", "眼"), ("その他の単独のウイルス疾患に対する予防接種の必要性", "検診・予防接種等(Z)"),
             ("その他の感染病原体による肺炎,他に分類されないもの", "呼吸器"), ("頚部の骨折", "外傷・中毒"), ("アルコール性肝疾患", "消化器"),
             ("ビタミンB12欠乏性貧血", "血液"), ("そう<掻>痒症", "皮膚"), ("う<齲>蝕", "消化器"), ("ぎょう<蟯>虫症", "感染症"),
             ("その他の成人の人格及び行動の障害", "精神・行動"), ("ジストニー", "神経"), ("くも膜下出血", "循環器"), ("肢のその他の先天奇形", "分類不能"),
             ("他に分類される疾患における脳血管障害", "循環器"), ("アルツハイマー病の認知症", "精神・行動"), ("その他の明示された関節内障", "筋骨格")]
    r = app.js("(xs) => xs.map(n => shortCat(classify(n)))", [c[0] for c in cases])
    eq([(c[0], x) for c, x in zip(cases, r)], cases, "ICD-10の分類名の分類")
    names = [("|.|上剛革寺時ほぼポほぼ症状,徴候及び異常臨床所見・異|浮腫,他に分類されないもの", "浮腫,他に分類されないもの"), ("LO0-アトピー性皮膚炎", "アトピー性皮膚炎"),
             ("Dそう<搔>痒症", "そう<搔>痒症"), ("全集計用ムンプス", "ムンプス"), ("甲表はを翌月153日延べ件数、乙頭部の表在損傷", "頭部の表在損傷"),
             ("浮腫,他常検査所見で他に分類されないも|に分類されないもの", "浮腫,他に分類されないもの"), ("2型糖尿病", "2型糖尿病"), ("A型肝炎", "A型肝炎"),
             ("フォローアップ>検査", "治療後の経過観察<フォローアップ>検査")]
    eq(app.js("(xs) => xs.map(cleanDiseaseName)", [n[0] for n in names]), [n[1] for n in names], "病名のごみを取る")
    eq(app.js("['|に分類されないもの', '格及び行動の障害', 'の皮膚炎', 'いぼ<疣><疣贅>', 'のう<嚢>胞', '他に分類される疾患における肺炎', 'びまん性非ホジキンリンパ腫'].map(n => isNameFragment(cleanDiseaseName(n)))"),
       [True, True, True, False, False, False, False], "切れ端の見分け")
    eq(app.js("['呼吸器結核,細菌学的又は組織学的に確認されたもの', 'その他の非結核性抗酸菌による感染症', '風疹[ドイツ麻疹]', 'じんま<蕁麻>疹', '再発性心筋梗塞', 'サル痘'].map(groupOf)"),
       ["結核", "非結核性抗酸菌症", "風疹", "蕁麻疹", "心筋梗塞", "エムポックス"], "まとめ")


@test("病名の分類：辞書を広げ、乙表の分類の欄も手がかりにして「分類不能」を減らす")
def t_classify(app):
    want = {"急性気管支炎": "呼吸器", "花粉症": "呼吸器", "逆流性食道炎": "消化器", "虫歯": "消化器", "細菌性腸炎": "感染症", "とびひ": "皮膚",
            "溶連菌感染症": "感染症", "白癬": "感染症", "パニック障害": "精神・行動", "抑うつ状態": "精神・行動", "あせも": "皮膚", "蜂窩織炎": "皮膚",
            "ドライアイ": "眼", "ものもらい": "眼", "耳垢栓塞": "耳", "肩関節周囲炎": "筋骨格", "腰椎椎間板ヘルニア": "筋骨格", "足関節捻挫": "外傷・中毒",
            "切創": "外傷・中毒", "時差ぼけ": "神経", "月経困難症": "腎尿路生殖器", "前立腺肥大症": "腎尿路生殖器", "片頭痛": "神経",
            "顔面神経麻痺": "神経", "脂質異常症": "内分泌・代謝", "脱水症": "内分泌・代謝", "鉄欠乏性貧血": "血液", "本態性高血圧症": "循環器",
            "動悸": "症状・徴候", "つわり": "妊娠・出産", "大腸ポリープ": "消化器", "発熱": "症状・徴候", "健康相談": "検診・予防接種等(Z)",
            "黄熱ワクチン接種": "検診・予防接種等(Z)", "蕁麻疹": "皮膚"}
    got = app.js("(xs) => Object.fromEntries(xs.map(x => [x, shortCat(classify(x))]))", list(want))
    eq({k: v for k, v in got.items() if v != want[k]}, {}, "辞書で分類できない病名")
    # 辞書にない病名でも、乙表でその病名が書かれていた分類の欄から決める（病名の前の個別のICDコードを優先）
    otsu = ("疾病分類件数表\n在ケニア日本国大使館\n（2026年7月分）\n"
            "1 Ｊ００－Ｊ９９ 呼吸器系の疾患 5 ほげほげ症(3) ふがふが(2)\n"
            "2 Ｍ００－Ｍ９９ 筋骨格系及び結合組織の疾患 4 なぞの痛み(4)\n"
            "3 Ｌ００－Ｌ９９ 皮膚及び皮下組織の疾患 2 Ｈ１０ よくわからない病(2)\n報告者 医務官")
    r = app.js("(t) => parseOtsu([t]).map(d => [d.name, d.count, shortCat(classify(d.name, d.cat))])", otsu)
    eq(r, [["ほげほげ症", 3, "呼吸器"], ["ふがふが", 2, "呼吸器"], ["なぞの痛み", 4, "筋骨格"], ["よくわからない病", 2, "眼"]], "分類の欄からの分類")
    eq(app.js("shortCat(classify('ほげほげ症'))"), "分類不能", "手がかりのないときは分類不能のまま")


@test("丙表から感染症の流行・終息を読む")
def t_hei(app):
    r = app.js("heiDiseases('雨季入りに伴いデング熱が急増し、病床がひっ迫している。')")
    eq([(d["name"], d["trend"]) for d in r], [("デング熱", "流行・増加")], "急増")
    r = app.js("heiDiseases('コレラの新規報告は減少傾向にある。')")
    eq([(d["name"], d["trend"]) for d in r], [("コレラ", "減少・終息")], "減少")
    r = app.js("heiDiseases('鳥インフルエンザの症例が報告された。')")
    eq([d["name"] for d in r], ["鳥インフルエンザ"], "鳥インフルエンザをインフルエンザと二重に数えない")
    r = app.js("heiDiseases('館員が蕁麻疹で受診した。')")
    eq(r, [], "蕁麻疹は感染症（麻疹）にしない")


@test("丙表から巡回健診・緊急移送を読む")
def t_junkai_cases(app):
    j = app.js("detectJunkai('8月18日～21日 南スーダンへ巡回健診を実施し、館員12名を診察した。', 'ウガンダ')")
    eq([(x["from"], x["dest"], x["period"]) for x in j], [("ウガンダ", "南スーダン", "8/18〜8/21")], "巡回健診")
    c = app.js("detectCases('邦人旅行者1名が交通外傷で入院し、南アフリカの病院へ緊急移送した。手術を受け回復した。', 'ケニア')")
    evac = [x for x in c if x["type"] == "evac"]
    eq(len(evac), 1, "緊急移送の件数")
    eq((evac[0]["who"], evac[0]["dest"], evac[0]["outcome"]), ("邦人旅行者", "南アフリカ共和国", "回復・退院"), "移送の内容（転帰は次の文から）")
    eq(app.js("detectCases('邦人の移送は不要と判断した。', 'ケニア').filter(x => x.type === 'evac').length"), 0, "「移送は不要」は移送にしない")


# ----------------------------------------------------------------------- 取り込み → 集計（画面を通して）

def import_fixtures(app, folder):
    app.tab("import")
    app.page.check('input[name="mmode"][value="auto"]')
    files = [os.path.join(folder, f) for f in sorted(os.listdir(folder))]
    app.page.set_input_files("#files", files)
    app.page.wait_for_selector("[data-rsave]")
    app.page.click('[data-rsave="0"]')
    app.page.wait_for_function("Object.keys(state.rosters).length === 1")
    app.page.click("#start")
    app.page.wait_for_selector("#saveDrafts", timeout=60000)
    drafts = app.js("drafts.map(d => ({f: d.filename, w: d.warnings, post: d.post, month: d.month, format: d.format}))")
    app.page.click("#saveDrafts")
    app.page.wait_for_function("Object.keys(state.reports).length >= 6")
    return drafts


@test("取り込み：読み取り中に他のタブを開いても止まらない／要確認以外をすべて保存／同じ月報は上書きかスキップを確認")
def t_import_bg(browser, base):
    app = App(browser, base)
    try:
        folder = fixtures.build(tempfile.mkdtemp(prefix="geppou_bg_"))
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if not f.endswith(".xlsx")])
        app.js("window._toasts = []; const _t = toast; toast = (m, ...a) => { _toasts.push(m); return _t(m, ...a); }")
        app.page.click("#start")
        app.page.wait_for_function("importBusy")
        ok(app.js("document.querySelector('#tabs button[data-page=import]').classList.contains('busy')"), "読み取り中の印がタブに出ない")
        for name in ["dashboard", "stats", "map", "summary"]:
            app.tab(name)
        app.page.wait_for_function("!importBusy", timeout=60000)
        eq(app.js("drafts.length"), 6, "他のタブを開いた後の読み取り件数")
        ok(app.js("drafts.filter(d => /受診者数/.test(d.kou || '')).length") >= 5, "確認の詳細に甲表の文字がない")
        ok(app.js("!document.querySelector('#tabs button[data-page=import]').classList.contains('busy')"), "読み取り後も印が消えない")
        ok(any("読み取りが終わりました" in (m or "") for m in app.js("_toasts.map(String)")), "終わったお知らせが出ない")
        app.tab("import")
        ok(app.page.locator("#saveDrafts").count() == 1, "取り込みタブに戻っても確認の表が出ない")
        ok("6件を読み取りました" in app.js("document.querySelector('#progress').textContent"), "取り込みタブに結果の件数が出ない")
        # 対象月の欄に「202511」と入れると「2025年11月」になり、2025-11 として扱う（あとで元に戻す）
        f = app.page.locator('#drafts tr[data-i="0"] input[data-f="month"]')
        orig = f.input_value()
        f.fill("202511"); f.press("Tab")
        eq([f.input_value(), app.js("(syncDrafts(), drafts[0].month)")], ["2025年11月", "2025-11"], "対象月の手入力")
        f.fill(orig); f.press("Tab"); app.js("syncDrafts()")
        # 人数の欄：全角の数字で入れても半角に直り、計も自動で計算する
        row = '#drafts tr[data-i="0"] '
        keep = [app.page.input_value(row + f'input[data-f="{k}"]') for k in ("staff", "family", "other", "total")]
        app.page.fill(row + 'input[data-f="staff"]', "１２")
        app.page.fill(row + 'input[data-f="family"]', "３")
        app.page.fill(row + 'input[data-f="other"]', "0")
        eq([app.page.input_value(row + f'input[data-f="{k}"]') for k in ("staff", "family", "total")], ["12", "3", "15"], "全角の数字を半角に直す")
        for k, v in zip(("staff", "family", "other", "total"), keep): app.page.fill(row + f'input[data-f="{k}"]', v)
        app.js("syncDrafts()")
        # 「要確認以外をすべて保存」：警告のない5件だけ保存し、要確認のタイは表に残る
        ok("5件" in app.page.inner_text("#saveOkDrafts"), "ボタンの件数")
        app.page.click("#saveOkDrafts")
        app.page.wait_for_function("Object.keys(state.reports).length === 5 && drafts.length === 1")
        eq(app.js("drafts.map(d => d.filename)"), ["タイ_202607_月報.pdf"], "表に残った要確認の行")
        ok(app.page.locator("#saveDrafts").count() == 1 and app.page.locator("#saveOkDrafts").count() == 0, "残った行の確認の表")
        # 再読み込みしても、保存していない読み取り結果（直した内容も）は残る
        app.page.fill('#drafts tr[data-i="0"] input[data-f="officer"]', "直した 名前")
        app.page.set_input_files("#files", [os.path.join(folder, "ウガンダ_202607_月報.pdf")])
        app.page.wait_for_timeout(600)
        app.open()
        app.page.wait_for_selector("#saveDrafts")
        eq(app.js("[drafts.length, drafts[0].filename, drafts[0].officer, page]"), [1, "タイ_202607_月報.pdf", "直した 名前", "import"], "再読み込み後の確認の表")
        eq(app.js("pending.map(p => [p.file.name, p.file.size > 0])"), [["ウガンダ_202607_月報.pdf", True]], "再読み込み後の読み取る前のファイル")
        # 新しく入れたファイルは一覧の一番上に
        app.page.set_input_files("#files", [os.path.join(folder, "ケニア_202608_月報.pdf")])
        eq(app.js("pending.map(p => p.file.name)"), ["ケニア_202608_月報.pdf", "ウガンダ_202607_月報.pdf"], "新しいファイルが一番上にない")
        ok(app.js("pending[0].file.arrayBuffer().then(b => b.byteLength)") > 0, "戻したファイルを読めない")
        app.js("pending = []; persistDrafts()")
        app.js("window._toasts = []; const _t2 = toast; toast = (m, ...a) => { _toasts.push(m); return _t2(m, ...a); }")
        app.page.click("#saveDrafts")
        app.page.wait_for_function("Object.keys(state.reports).length === 6 && drafts.length === 0")
        # 同じファイルをもう一度：一覧には重ねて入らず、保存のときに上書き／スキップを聞く
        files = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.startswith("ケニア")]
        app.page.set_input_files("#files", files)
        app.page.set_input_files("#files", files)
        app.page.wait_for_function("_toasts.some(m => String(m).includes('重ねて追加しませんでした'))", timeout=10000)   # 中身を比べてから知らせる
        ok(any("重ねて追加しませんでした" in (m or "") for m in app.js("_toasts.map(String)")), "同じファイルを重ねて追加したお知らせがない")
        eq(app.js("pending.length"), 2, "一覧のファイル数")
        app.js("state.reports['2026-07|ケニア'].hei = '保存済みの内容'")
        app.page.click("#start")
        app.page.wait_for_selector("#saveDrafts", timeout=60000)
        app.page.click("#saveDrafts")
        app.page.wait_for_selector("dialog.dupdlg[open]")
        ok("2件" in app.page.inner_text("dialog.dupdlg"), "確認の件数")
        app.page.click('dialog.dupdlg [data-ans="skip"]')
        app.page.wait_for_function("drafts.length === 0")
        eq(app.js("state.reports['2026-07|ケニア'].hei"), "保存済みの内容", "スキップしたのに上書きされた")
        app.page.set_input_files("#files", files[:1])
        app.page.click("#start")
        app.page.wait_for_selector("#saveDrafts", timeout=60000)
        app.page.click("#saveDrafts")
        app.page.click('dialog.dupdlg [data-ans="overwrite"]')
        app.page.wait_for_function("drafts.length === 0")
        ok("コレラ" in app.js("state.reports['2026-07|ケニア'].hei"), "上書きされていない")
        eq(app.js("Object.keys(state.reports).length"), 6, "上書き後の件数")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("取り込み：別のフォルダの同じ名前・同じ大きさの月報（例：各国の「月報.docx」）も、中身が違えば両方入る")
def t_same_name_diff_content(app):
    app.tab("import")
    app.page.check('input[name="mmode"][value="auto"]')
    n = app.js("""async () => { const mk = (t) => new File([t], '月報.docx', { lastModified: 1 });
        const dt1 = new DataTransfer(); dt1.items.add(mk('AAAA')); const dt2 = new DataTransfer(); dt2.items.add(mk('BBBB'));
        const inp = document.querySelector('#files'); const before = pending.length;
        inp.files = dt1.files; inp.dispatchEvent(new Event('change')); await new Promise(r => setTimeout(r, 500));
        inp.files = dt2.files; inp.dispatchEvent(new Event('change')); await new Promise(r => setTimeout(r, 500));
        const added = pending.length - before; pending = pending.filter(p => p.file.name !== '月報.docx'); return added; }""")
    eq(n, 2, "同じ名前・大きさで中身の違う月報が落とされる")


@test("取り込み：1件ずつ読み取る・消去／選んだものだけ読み取る・保存")
def t_pick(browser, base):
    app = App(browser, base)
    try:
        folder = fixtures.build(tempfile.mkdtemp(prefix="geppou_pick_"))
        names = ["ケニア_202607_月報.pdf", "ケニア_202608_月報.pdf", "ウガンダ_202607_月報.pdf", "タイ_202607_月報.pdf"]
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [os.path.join(folder, n) for n in names])
        eq(app.page.locator("[data-pread]").count(), 4, "1件ずつの「読み取る」ボタン")
        # 一覧から1件消去 → 3件
        app.page.click('[data-rm="3"]')
        eq(app.js("pending.map(p => p.file.name)"), names[:3], "消去した後の一覧")
        # 1件のチェックを外す → 「選択した 2件を読み取る」
        app.page.uncheck('[data-psel="2"]')
        eq(app.page.inner_text("#start"), "選択した 2件を読み取る", "読み取りボタンの表示")
        app.page.click("#start")
        app.page.wait_for_selector("#saveDrafts", timeout=60000)
        eq(sorted(app.js("drafts.map(d => d.filename)")), sorted(names[:2]), "選んだ2件だけ読み取る")
        eq(app.js("pending.map(p => p.file.name)"), [names[2]], "選ばなかったファイルは一覧に残る")
        # 残った1件をその行の「読み取る」で → 表は3件に増える
        app.page.click('[data-pread="0"]')
        app.page.wait_for_function("!importBusy && drafts.length === 3", timeout=60000)
        eq(app.js("pending.length"), 0, "読み取った後の一覧")
        # 確認の表：1行消去 → 2件、1行だけ保存 → 1件保存・1件残る、選んで保存
        i = app.js("drafts.findIndex(d => d.filename === 'ケニア_202608_月報.pdf')")
        app.page.click(f'[data-ddel="{i}"]')
        eq(app.js("drafts.length"), 2, "表から消去した後の件数")
        i = app.js("drafts.findIndex(d => d.filename === 'ウガンダ_202607_月報.pdf')")
        app.page.fill(f'tr[data-i="{i}"] [data-f="officer"]', "直した 名前")
        # 公館の欄を押すと、名前が入っていても候補の一覧がすべて出る。文字を入れると絞り込み、押すと選べる
        app.page.click(f'tr[data-i="{i}"] [data-f="post"]')
        ok(app.js("document.querySelectorAll('.combo-list .combo-item').length") > 100, "欄を押しても候補の一覧が出ない")
        app.page.fill(f'tr[data-i="{i}"] [data-f="post"]', "ホンジ")
        eq(app.js("[...document.querySelectorAll('.combo-list .combo-item')].map(x => x.firstChild.textContent)"), ["ホンジュラス"], "入力で絞り込み")
        app.page.click(".combo-list .combo-item")
        eq(app.page.input_value(f'tr[data-i="{i}"] [data-f="post"]'), "ホンジュラス", "候補を押して選ぶ")
        eq(app.js("!!document.querySelector('.combo-list')"), False, "選んだら一覧が閉じる")
        # 公館名は入力して検索できる（英語名・都市名でもよい）。ホンジュラスも選べる
        eq(app.js("[...document.querySelectorAll('#postList option')].some(o => o.value === 'ホンジュラス')"), True, "候補にホンジュラスがない")
        app.page.fill(f'tr[data-i="{i}"] [data-f="post"]', "Honduras")
        app.page.dispatch_event(f'tr[data-i="{i}"] [data-f="post"]', "change")
        eq(app.page.input_value(f'tr[data-i="{i}"] [data-f="post"]'), "ホンジュラス", "英語名から公館名へ")
        app.page.fill(f'tr[data-i="{i}"] [data-f="post"]', "在ウガンダ日本国大使館")
        app.page.dispatch_event(f'tr[data-i="{i}"] [data-f="post"]', "change")
        eq(app.page.input_value(f'tr[data-i="{i}"] [data-f="post"]'), "ウガンダ", "正式名から公館名へ")
        # 職員・家族・その他を手で入れると計は自動で計算される
        app.page.fill(f'tr[data-i="{i}"] [data-f="staff"]', "8")
        app.page.fill(f'tr[data-i="{i}"] [data-f="family"]', "4")
        app.page.fill(f'tr[data-i="{i}"] [data-f="other"]', "")
        eq(app.page.input_value(f'tr[data-i="{i}"] [data-f="total"]'), "12", "計の自動計算")
        app.page.click(f'[data-dsave="{i}"]')
        app.page.wait_for_function("Object.keys(state.reports).length === 1 && drafts.length === 1")
        eq(app.js("state.reports['2026-07|ウガンダ'].officer"), "直した 名前", "表で直した内容で保存")
        eq(app.js("[state.reports['2026-07|ウガンダ'].staff, state.reports['2026-07|ウガンダ'].other, state.reports['2026-07|ウガンダ'].total]"), [8, None, 12], "自動計算した計で保存")
        eq(app.js("drafts.map(d => d.filename)"), ["ケニア_202607_月報.pdf"], "1件保存した後の表")
        app.page.click("#dselAll")
        ok(app.page.is_disabled("#saveSelDrafts"), "何も選んでいないのに保存ボタンが押せる")
        app.page.check(".dsel")
        app.page.click("#saveDrafts")
        app.page.wait_for_function("Object.keys(state.reports).length === 2 && drafts.length === 0")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("配置表：複数の配置表をまとめて読み取り、「すべて保存」で一度に保存する（古い月から並ぶ）")
def t_roster_bulk(browser, base):
    app = App(browser, base)
    try:
        d = tempfile.mkdtemp(prefix="geppou_rosterbulk_")
        paths = [os.path.join(d, f"医務官配置表_{ym}.pdf") for ym in ("202608", "202606", "202607")]
        for pth in paths: fixtures.make_roster_pdf(pth)
        app.tab("import")
        app.page.set_input_files("#roster", paths)
        app.page.wait_for_function("rosterDrafts.length === 3 && !!document.querySelector('#rosterSaveAll')", timeout=30000)
        eq(app.js("rosterDrafts.map(r => r.month)"), ["2026-06", "2026-07", "2026-08"], "古い月から並んでいない")
        ok("すべて保存（3件）" in app.page.inner_text("#rosterSaveAll"), "すべて保存のボタン")
        app.page.click("#rosterSaveAll")
        app.page.wait_for_function("rosterDrafts.length === 0", timeout=10000)
        ok(all(k in app.js("rosterKeys()") for k in ["2026-06", "2026-07", "2026-08"]), "まとめて保存されていない: " + str(app.js("rosterKeys()")))
        ok(app.page.locator("#pickRosterDir").count() == 1, "フォルダごと選ぶボタンがない")
    finally:
        app.close()


@test("配置表：PDFも読める（配置表の欄へのドロップ・月報と一緒に入れても振り分け）")
def t_roster_pdf(browser, base):
    app = App(browser, base)
    try:
        d = tempfile.mkdtemp(prefix="geppou_roster_")
        named, plain = os.path.join(d, "医務官配置表_202608.pdf"), os.path.join(d, "202608_一覧.pdf")
        fixtures.make_roster_pdf(named)
        fixtures.make_roster_pdf(plain)
        app.tab("import")
        want = [["ケニア", "見本 花子", "みほん はなこ", True], ["ウガンダ", "架空 一郎", "かくう いちろう", True], ["フィリピン", "検証 六子", "けんしょう むつこ", True],
                ["タイ", "試作 七美", "しさく ななみ", True], ["スーダン", "", "", False]]
        rows = "rosterDrafts.map(r => [r.month, r.rows.map(x => [x.post, x.officer, x.kana, x.staffed])])"
        # 1) 配置表の欄にドラッグ＆ドロップ
        app.page.evaluate("""async (b64) => {
            const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
            const dt = new DataTransfer(); dt.items.add(new File([u8], '医務官配置表_202608.pdf', {type: 'application/pdf'}));
            document.querySelector('#rosterDrop').dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true})); }""",
            base64.b64encode(open(named, "rb").read()).decode())
        app.page.wait_for_function("rosterDrafts.length === 1")
        eq(app.js(rows), [["2026-08", want]], "ドロップした PDF の配置表")
        eq(app.js("rosterDrafts[0].monthFrom"), "ファイル名", "適用月の読み取り元")
        app.js("rosterDrafts = []")
        # 2) 月報の欄に入れた PDF：名前に「配置」があれば配置表、なくても中身で振り分ける
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [named])
        app.page.wait_for_function("rosterDrafts.length === 1")
        eq(app.js("pending.length"), 0, "名前に「配置」がある PDF が月報の一覧に入った")
        app.js("rosterDrafts = []")
        app.page.set_input_files("#files", [plain])
        app.page.click("#start")
        app.page.wait_for_function("!importBusy && rosterDrafts.length === 1", timeout=60000)
        eq(app.js("drafts.length"), 0, "中身が配置表の PDF を月報として読んだ")
        eq(app.js(rows), [["2026-08", want]], "中身で振り分けた配置表")
        app.page.click('[data-rsave="0"]')
        app.page.wait_for_function("Object.keys(state.rosters).length === 1")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("配置表：公館の欄の「国名」は大使館、「◯◯総」は総領事館と読む")
def t_roster_abbrev(app):
    txt = "\n".join(["医務官配置表（2026年8月1日現在）", "No 地域 公館 氏名 ふりがな 備考", "1 アフリカ ケニア 見本 花子 みほん はなこ", "2 アジア 広州総 雛形 八郎",
                     "3 アジア 上海 総 試作 七美", "4 アジア 香港（総） 例示 三郎", "5 アジア 総瀋陽 原案 九子", "6 アジア 中国 草稿 十郎", "7 北米 ニューヨーク総 素案 一美",
                     "8 アフリカ スーダン 退避中", "9 在タイ日本国大使館 試作 七美"])
    r = app.js("(t) => parseRosterText(t).map(r => [r.post, r.officer, r.staffed])", txt)
    eq(r, [["ケニア", "見本 花子", True], ["広州総領事館", "雛形 八郎", True], ["上海総領事館", "試作 七美", True], ["香港総領事館", "例示 三郎", True],
           ["瀋陽総領事館", "原案 九子", True], ["中国", "草稿 十郎", True], ["ニューヨーク総領事館", "素案 一美", True], ["スーダン", "", False], ["タイ", "試作 七美", True]], "公館の読み取り")
    eq(app.js("rosterPostName('広州総')"), "広州総領事館", "Excelの欄でも同じ読み方")


@test("取り込み：6件すべて読めて、警告は合計不一致の1件だけ")
def t_import(app):
    drafts = {d["f"]: d for d in app.drafts}
    eq(len(drafts), 6, "読み取った件数")
    for f, d in drafts.items():
        if f.startswith("タイ"):
            ok(any("合計が一致しません" in w for w in d["w"]), f"{f}: 合計不一致の警告が出ない {d['w']}")
        else:
            eq(d["w"], [], f"{f} の警告")
    eq(drafts["フィリピン_202608_月報.pdf"]["post"], "フィリピン", "パスワード付きPDF（覚えたパスワード）が開ける")
    eq(drafts["2026年8月_ウガンダ.docx"]["month"], "2026-08", "Wordの対象月")
    eq(app.js("Object.keys(state.reports).sort()"),
       ["2026-07|ウガンダ", "2026-07|ケニア", "2026-07|タイ", "2026-08|ウガンダ", "2026-08|ケニア", "2026-08|フィリピン"], "保存された月報")


@test("集計：受診者数・病名の件数が見本と一致")
def t_totals(app):
    for fname, (_, officer, period, counts, dis, _) in fixtures.REPORTS.items():
        y, m = period.replace("月", "").split("年")
        post = app.js("(e) => canonical(e)", fixtures.REPORTS[fname][0])
        r = app.js("(k) => state.reports[k]", f"{y}-{int(m):02d}|{post}")
        eq([r["staff"], r["family"], r["other"], r["total"]], list(counts), f"{fname} の受診者数")
        eq(r["officer"], officer, f"{fname} の医務官")
        eq(sorted((d["name"], d["count"]) for d in r["diseases"]), sorted(nfkc(dis)), f"{fname} の乙表")
    eq(app.js("reportsOf('2026-08').reduce((s, r) => s + r.total, 0)"), 20 + 11 + 15, "8月の受診者数の合計")
    eq(app.js("diseasesOf('2026-08').filter(d => d.name === 'デング熱').reduce((s, d) => s + d.count, 0)"), 5, "8月のデング熱")


@test("未提出公館：配置表と突合してタイだけ")
def t_missing(app):
    eq(app.js("missingPosts('2026-08').map(r => r.post)"), ["タイ"], "8月の未提出")
    miss = app.js("submitMatrix(0).miss.map(x => x.month + ' ' + x.post)")
    ok("2026-08 タイ" in miss, f"提出状況の足りない月報: {miss}")
    # 古い月の配置表があっても、公館の顔ぶれは最新の配置表のものを全部の月に当てはめる
    eq(app.js("(() => { state.rosters['2026-06'] = [{post: 'ケニア', officer: 'x', staffed: true}]; const r = [...expectedPosts('2026-07')].sort(); delete state.rosters['2026-06']; return r; })()"),
       sorted(["ウガンダ", "ケニア", "スーダン", "タイ", "フィリピン"]), "過去の月にも最新の配置表の公館")
    # 配置表がないときは、公館一覧の医務官のいる公館すべてを基準にする（月報を出した公館だけだと「すべて提出」になってしまう）
    nr = app.js("(() => { const keep = state.rosters; state.rosters = {}; const r = submitMatrix(0).miss.map(x => x.month + ' ' + x.post); state.rosters = keep; return r; })()")
    ok(len(nr) > 100 and "2026-08 エジプト" in nr and "2026-08 ケニア" not in nr, f"配置表がないときの足りない月報 {len(nr)}件")
    app.tab("import")
    txt = app.page.inner_text("#submitCard")
    ok("足りない月報" in txt and "タイ" in txt and "未" in txt, "取り込みタブの提出状況")
    ok("ケニア" not in txt, f"そろっている公館は「足りない公館だけ」で隠れる: {txt}")
    app.page.uncheck("#sOnly")
    ok("ケニア" in app.page.inner_text("#submitCard"), "すべての公館の表示")
    app.page.check("#sOnly")
    app.tab("settings")
    rows = app.js("[...document.querySelectorAll('table.regdata tbody tr')].map(tr => tr.cells[0].textContent + '|' + tr.cells[3].textContent)")
    r8 = next(r for r in rows if r.startswith("2026年8月|"))
    r7 = next(r for r in rows if r.startswith("2026年7月|"))
    ok("タイ" in r8 and "ケニア" not in r8 and "フィリピン" not in r8 and "フィリピン" in r7 and "スーダン（退避中）" in r8 and "エジプト" not in r8, f"登録済みデータの未提出公館（配置表の公館だけ）: {r8[:80]}")


@test("配置表：番号つきの配置表PDFの文字（公館名が行から外れる形）を読み取れる")
def t_roster_numbered(app):
    # 架空の名前。結合したセルの公館（タイ・アメリカ合衆国・南アフリカ共和国）は行から外れて別の場所に出る
    txt = "\n".join([
        "駐在公館名広産氏　　　名ふりがな発令年月日専　     門",
        "1 インド架空　一郎かくう　いちろうR07.01.24 救急医学",
        "2 インドネシア見本　二郎みほん　じろうR07.03.30 内科",
        "3 スリランカ産試験　花子しけん　はなこR08.07.01 精神科",
        "4 広検証　三郎けんしょう　さぶろうR08.08.31 外科",
        "5 メ試作　四郎しさく　しろうR07.03.16 精神科",
        "6 中華人民共和国産仮名　五郎かめい　ごろうR06.07.15 内科",
        "7 広州総見本　六子みほん　むつこR08.04.01 外科",
        "8 ミクロネシア",
        "9 広産架空　七子かくう　ななこR06.07.05 内科",
        "10 メ",
        "11 ニューヨーク総産試験　八郎しけん　はちろうR08.07.20 麻酔科",
        "12 キューバ遠藤　ひろみえんどう　ひろみR08.03.02 内科",
        "13 トリニダード・トバゴ未配置",
        "14 フランス広産仮名　九郎かめい　くろうR07.01.31 内科",
        "15 メ産検証　十子けんしょう　とおこR07.03.30 精神科",
        "16 ユジノサハリンスク総",
        "17 アフガニスタンアメリカ合衆国医務官等配置表",
        "(令和８年１０月１日現在 在外公館定員１４公館１９名 (退避１公館、空席４公館、未配置１公館）)",
        "タイ",
        "18 イエメン退避中",
        "19 マリ見本　花江みほん　はなえR08.06.22 内科",
        "1 インド看護　師子かんご　しこR06.09.20 看護学",
        "出　向南アフリカ共和国",
    ])
    r = app.js("(t) => { const o = parseRosterText(t); return {rows: o.map(x => [x.post, x.officer, x.note || '', x.staffed]), month: o.sheetMonth, cap: o.capacity}; }", txt)
    rows = {x[0]: x for x in r["rows"]}
    eq(r["month"], "2026-10", "見出しの年月")
    eq(r["cap"], {"posts": 14, "slots": 19}, "定員")
    eq(sorted(rows), sorted(["インド", "インドネシア", "スリランカ", "タイ", "中国", "広州総領事館", "ミクロネシア", "アメリカ合衆国", "ニューヨーク総領事館",
        "キューバ", "トリニダード・トバゴ", "フランス", "ユジノサハリンスク総領事館", "アフガニスタン", "イエメン", "マリ"]), "読み取った公館")
    eq(rows["タイ"][1:], ["検証 三郎", "", True], "行から外れた公館名（タイ）")
    eq(rows["アメリカ合衆国"][1:], ["架空 七子", "", True], "行から外れた公館名（米国）")
    eq(rows["ミクロネシア"][1:], ["", "空席", False], "空席の公館")
    eq(rows["キューバ"][1], "遠藤 ひろみ", "名がひらがなの人")
    eq(rows["フランス"][1], "仮名 九郎", "1公館2人")
    eq(app.js("(t) => parseRosterText(t).filter(x => x.officers.length > 1).map(x => x.post + ':' + x.officers.map(o => o.mental ? 'メ' : '身').join(''))", txt),
       ["タイ:身メ", "アメリカ合衆国:身メ", "フランス:身メ"], "身体とメンタルの2人体制")
    eq([rows["トリニダード・トバゴ"][2], rows["イエメン"][2], rows["アフガニスタン"][2]], ["未配置", "退避中", "空席"], "未配置・退避中・空席")
    ok(rows["インド"][1] == "架空 一郎", "看護師の欄（番号が1に戻る）を医務官として読んだ")
    # 氏名の前の印（広＝広域担当・産＝産業医・メ＝メンタル）は氏名に入れない
    eq(app.js("['広産森谷 学', '産 井上 彩', 'メ産宮本 悦子', '広松田 直也', '広田 一郎', '広瀬 花子', '産岡 さおり', '見本 花子'].map(cleanOfficer)"),
       ["森谷 学", "井上 彩", "宮本 悦子", "松田 直也", "広田 一郎", "広瀬 花子", "岡 さおり", "見本 花子"], "印を取り除いた氏名")
    ok(not any(r[1] and r[1][0] in "広産メ" for r in r_rows) if (r_rows := r["rows"]) else True, "医務官名に印が残っている")
    eq(app.js("MENTAL_POSTS.length"), 5, "メンタルのいる公館")


@test("医務官の異動：配置表から ケニア → ウガンダ を検出し、月報の医務官名は使わない。医務官ごとの異動先の表")
def t_transfer(app):
    r = app.js("""() => { const keep = state.rosters;
        state.rosters = { '2026-07': [{ post: 'ケニア', officer: '架空 一郎', staffed: true }, { post: 'ウガンダ', officer: '試験 次郎', staffed: true }],
                          '2026-08': [{ post: 'ケニア', officer: '見本 花子', staffed: true }, { post: 'ウガンダ', officer: '架空 一郎', staffed: true }] };
        clearCaches();
        try { return { t: transfers().map(x => [x.post, x.before, x.after, x.from]), path: officerPaths().map(o => [o.name, o.posts.map(p => p.post)]) }; }
        finally { state.rosters = keep; clearCaches(); } }""")
    t = r["t"]
    ok(["ウガンダ", "試験 次郎", "架空 一郎", "ケニア"] in t, f"ウガンダの異動がない: {t}")
    ok(["ケニア", "架空 一郎", "見本 花子", None] in t, f"ケニアの交代がない: {t}")
    ok(["架空 一郎", ["ケニア", "ウガンダ"]] in r["path"], f"医務官ごとの異動先: {r['path']}")
    eq(app.js("(() => { const keep = state.rosters; state.rosters = {}; clearCaches(); try { return transfers().length; } finally { state.rosters = keep; clearCaches(); } })()"), 0, "配置表がないのに月報の医務官名から異動を出している")


@test("巡回健診・感染症・緊急移送が保存される")
def t_events(app):
    eq(app.js("state.junkai['2026-08'].map(j => [j.from, j.dest])"), [["ウガンダ", "南スーダン"]], "8月の巡回健診")
    ob = app.js("outbreaksOf('2026-08').map(o => [o.post, o.name, o.trend]).sort()")
    eq(ob, [["ケニア", "コレラ", "減少・終息"], ["フィリピン", "デング熱", "流行・増加"]], "8月の感染症")
    eq(app.js("casesOf('2026-07', 'evac').map(c => [c.post, c.dest])"), [["ケニア", "南アフリカ共和国"]], "7月の緊急移送")


@test("10行サマリー：医療事情を厚く（4行）、見本の内容どおりに作る／以前の自動作成は作り直す")
def t_summary(app):
    lines = app.js("ruleSummary('2026-08', 'ケニア')").split("\n")
    eq(len(lines), 10, "行数")
    eq(lines[0], "受診者数：20名（職員12名、家族6名、その他2名）で、前月（18名）から2名（11%）増加した。", "1行目")
    ok(lines[1].startswith("主な疾病：") and "6件" in lines[1] and lines[1].endswith("。"), f"2行目: {lines[1]}")
    eq(lines[3], "感染症の動向：コレラは減少・終息に向かっている。", "4行目")
    eq(lines[4], "感染症・公衆衛生：コレラの新規報告は減少傾向にある。", "5行目")
    ok("着任" in lines[8], f"9行目: {lines[8]}")
    ok(app.js("ruleSummary('2026-08', 'フィリピン').split('\\n')[0]").endswith("であった（前月の月報なし）。"), "前月がないとき")
    eq(app.js("ruleSummary('2026-07', 'ケニア').split('\\n')[7]"), "邦人保護・緊急対応：邦人旅行者1名が交通外傷で入院し、南アフリカの病院へ緊急移送した。手術を受け回復した。", "邦人保護の行（経過の文も続けて）")
    eq(app.js("ruleSummary('2026-07', 'ケニア').split('\\n')[5]"), "医療機関：特記なし", "事例の経過の文を医療機関の行に使わない")
    # 医療の記述が多い丙表：感染症・医療機関・医薬品がそれぞれの行に入り、キーワードのない医療の文も空き行を埋める
    hei = ("1. 医療事情\n市内の私立病院でICUの病床がひっ迫し、救急の受け入れを制限している。"
           "インスリンなど一部の医薬品が品薄で、館員に常備薬の確保を周知した。\n"
           "2. 感染症\n雨季に入りデング熱が急増、保健省が注意喚起を出した。\n3. 治安\n首都でデモが続いている。")
    med = app.js("""(h) => { state.reports['2026-09|ケニア'] = {month: '2026-09', post: 'ケニア', region: regionOf('ケニア'), total: 5, staff: 5, family: 0, other: 0, diseases: [], hei: h};
        const t = ruleSummary('2026-09', 'ケニア'); delete state.reports['2026-09|ケニア']; return t.split('\\n'); }""", hei)
    ok("デング熱" in med[4], f"感染症・公衆衛生: {med[4]}")
    ok("ICU" in med[5], f"医療機関: {med[5]}")
    ok("医薬品" in med[6], f"医薬品・医療体制: {med[6]}")
    ok("デモ" in med[9], f"治安: {med[9]}")
    hei2 = "1. 医療事情\n公立の医療は無償だが待ち時間が長い状況が続いている。\n2. その他\n特記事項なし。"
    med2 = app.js("""(h) => { state.reports['2026-09|ケニア'] = {month: '2026-09', post: 'ケニア', region: regionOf('ケニア'), total: 5, staff: 5, family: 0, other: 0, diseases: [], hei: h};
        const t = ruleSummary('2026-09', 'ケニア'); delete state.reports['2026-09|ケニア']; return t.split('\\n'); }""", hei2)
    ok("待ち時間" in "".join(med2[4:7]), f"医療の見出しの下の文が載らない: {med2[4:7]}")
    # 以前の自動作成（5行・10行）は作り直し、手で書いたものは残す
    # 自然な文：文末は「。」、矢印や「(件数)」の書き方を使わない
    for l in app.js("ruleSummary('2026-07', 'ケニア', 15)").split("\n"):
        body = l.split("：", 1)[1]
        ok(body == "特記なし" or body.endswith("。") or body.endswith("…"), f"文末が「。」でない: {l}")
        ok("↑" not in l and "↓" not in l and "→" not in l and not re.search(r"\(\d+\)", l), f"記号が残っている: {l}")
    ok("、" in app.js("ruleSummary('2026-07', 'ケニア', 15)").split("\n")[12] and "緊急移送し" in app.js("ruleSummary('2026-07', 'ケニア', 15)").split("\n")[12], "緊急移送の文")
    old5 = "受診者数 18名（職員10・家族5・その他3）\n主な疾病：かぜ(4)\n医療・感染症：特記なし\n邦人保護・緊急対応：特記なし\nその他：特記なし"
    old10 = "\n".join(f"{k}：x" for k in ["受診者数", "前月比", "主な疾病", "疾病分類", "検診・予防接種", "感染症の動向", "医療事情", "邦人保護・緊急対応", "巡回健診・医務官", "治安・災害・その他"])
    app.js("([a, b]) => { state.reports['2026-07|ケニア'].summary = a; state.reports['2026-08|ケニア'].summary = b; const t = state.reports['2026-07|タイ']; t.summary = '手で書いた要約'; t.summaryManual = true; }", [old5, old10])
    eq(app.js("upgradeSummaries()") >= 2, True, "作り直した件数")
    eq(app.js("state.reports['2026-07|ケニア'].summary"), app.js("ruleSummary('2026-07', 'ケニア')"), "5行の作り直し")
    eq(app.js("state.reports['2026-08|ケニア'].summary"), app.js("ruleSummary('2026-08', 'ケニア')"), "以前の10行の作り直し")
    eq(app.js("state.reports['2026-07|タイ'].summary"), "手で書いた要約", "手で書いた要約")
    app.js("const t = state.reports['2026-07|タイ']; t.summary = ruleSummary('2026-07', 'タイ'); t.summaryManual = false;")


@test("10行サマリー：「自動作成し直す」で書き換えた文が戻り、押したことが分かる")
def t_regen(app):
    app.js("refreshMonths('2026-08')")
    app.tab("summary")
    app.js("window._toasts = []; const _t = toast; toast = (m, ...a) => { _toasts.push(String(m)); return _t(m, ...a); }")
    ta = app.page.locator(".sumcard textarea").first
    auto = ta.input_value()
    ta.fill("手で書いた文")
    # 今の文が消えるときは確認が出る（やめると何も変わらない）
    msgs = []
    app.page.locator(".sumcard [data-act=regen]").first.click()
    msgs.append(app.answer(False))
    app.page.wait_for_timeout(300)
    ok(msgs and "消えて" in msgs[0], "書き直す前の確認が出ない")
    eq(ta.input_value(), "手で書いた文", "やめたのに書き直された")
    app.page.locator(".sumcard [data-act=regen]").first.click()
    app.answer(True)
    app.page.wait_for_function("_toasts.some(m => m.includes('自動作成し直しました'))")
    eq(ta.input_value(), auto, "作り直した文")
    app.page.locator(".sumcard [data-act=regen]").first.click()
    app.page.wait_for_function("_toasts.some(m => m.includes('今の文面と同じ'))")
    app.page.click("#regenAll")
    app.answer(True)
    app.page.wait_for_function("_toasts.some(m => m.includes('公館のサマリーを自動作成し直しました'))")


@test("サマリー：5行・10行・15行をその場で切り替え（手で書いたものは残す・PDFはPDFレポートで選んだ行数。はじめは5行）")
def t_sizes(app):
    app.js("refreshMonths('2026-08')")
    app.tab("summary")
    app.js("window._toasts = []; const _t = toast; toast = (m, ...a) => { _toasts.push(String(m)); return _t(m, ...a); }")
    app.js("const t = state.reports['2026-08|フィリピン']; t.summary = '手で書いた要約'; t.summaryManual = true;")
    for n in [5, 15, 10]:
        app.page.click(f'[data-slines="{n}"]')
        app.page.wait_for_function(f"_toasts.some(m => m.includes('{n}行にしました'))")
        eq(app.js("document.querySelector('main h2').textContent").startswith(f"公館別 {n}行サマリー"), True, f"{n}行の見出し")
        k = app.js("[...document.querySelectorAll('.sumcard')].findIndex(c => c.dataset.post === 'ケニア')")
        eq(len(app.page.locator(".sumcard textarea").nth(k).input_value().split("\n")), n, f"{n}行のときのケニア")
        eq(app.js("state.reports['2026-08|フィリピン'].summary"), "手で書いた要約", f"{n}行に変えても手で書いたものは残る")
        # PDFは画面の行数にかかわらず、PDFレポートで選んだ行数（はじめは5行。手で書いたものはその文のまま）
        text5 = app.js("async () => (await reportBlocks('2026-08', new Set(['summary']), {label: '', scope: '', sumLines: 5})).map(e => e.textContent).join('\\n')")
        ok("公館別サマリー" in text5 and "行サマリー" not in text5 and "受診者数の推移" not in text5, f"{n}行のときPDFが5行にならない")
        text = app.js("async () => (await reportBlocks('2026-08', new Set(['summary']), {label: '', scope: '', sumLines: 15})).map(e => e.textContent).join('\\n')")
        ok("公館別サマリー" in text and "受診者数の推移" in text, f"PDFで15行を選んだのに15行にならない")
        ok("特記なし" not in text, "PDFのサマリーに「特記なし」の行が載っている")
        ok("手で書いた要約" in text, "PDFに手で書いた要約が載らない")
        # 手で書いた・AIで作ったサマリーが10行でも、PDFで5行を選べば5行の項目で載せる（その項目の文は手で書いたものを使う）
        lines5 = app.js("""(() => { const r = state.reports['2026-08|ケニア'], keep = [r.summary, r.summaryManual];
            r.summary = summaryLabels(10).map(l => l + '：手で書いた' + l).join('\\n'); r.summaryManual = true;
            const out = pdfSummaryLines('2026-08', r, 5); r.summary = keep[0]; r.summaryManual = keep[1]; return out; })()""")
        eq([x.split("：")[0] for x in lines5], app.js("summaryLabels(5)"), "PDFの5行の項目")
        ok(lines5[0] == "受診者数：手で書いた受診者数" and lines5[1] == "主な疾病：手で書いた主な疾病", f"手で書いた文を使う: {lines5[:2]}")
    five = app.js("ruleSummary('2026-07', 'ケニア', 5)").split("\n")
    eq([l.split("：")[0] for l in five], ["受診者数", "主な疾病", "医療・感染症", "邦人保護・緊急対応", "その他"], "5行の項目")
    ok("コレラ" in five[2], f"5行の医療・感染症: {five[2]}")
    ft = app.js("ruleSummary('2026-08', 'ケニア', 15)").split("\n")
    eq(ft[10], "受診者数の推移：7月18名、8月20名と推移した。", "15行の推移")
    ok(app.js("ruleSummary('2026-07', 'ケニア', 15)").split("\n")[12].startswith("緊急移送：1件"), "15行の緊急移送")
    app.js("const t = state.reports['2026-08|フィリピン']; t.summary = ruleSummary('2026-08', 'フィリピン'); t.summaryManual = false;")


@test("サマリー：GaiXer／源内に渡す文章を作り、AIの回答を数値を確かめて取り込む")
def t_ai_summary(app):
    app.js("refreshMonths('2026-07')")
    app.tab("summary")
    app.js("state.reports['2026-07|ケニア']._hei = state.reports['2026-07|ケニア'].hei; state.reports['2026-07|ケニア'].hei += '\\n35歳の男性館員が受診した。連絡先 +254-20-1234567。'")
    ok(not app.js("document.querySelector('#aisum').open"), "最初から手順の欄が開いている")
    app.page.click("#aisum > summary"); app.page.wait_for_function("document.querySelector('#aisText').value.length > 0")
    ok(app.js("document.querySelector('#aisum').open"), "「AIでサマリーを作る」で手順の欄が開かない")
    t = app.page.input_value("#aisText")
    ok(t.startswith("【医務官月報の集計データ"), "冒頭の注意書き")
    for w in ["【ケニア】", "【タイ】", "【ウガンダ】", "乙表（病名と件数）", "丙表（報告事項）", "数値は公館データにあるものだけ"]:
        ok(w in t, f"AIに渡す文章に「{w}」がない")
    for w in ["35歳", "+254-20-1234567", "架空 一郎", "試作 七美"]:
        ok(w not in t, f"AIに渡す文章に個人情報「{w}」が残っている")
    # 個人情報の指摘：箇所を前後の文つきで示し、1件ずつ「この箇所へ」「伏せる」「問題なし」で片付ける
    orig = app.page.input_value("#aisText")
    app.page.fill("#aisText", orig + "\n山田様が受診した。35歳の男性。連絡は +81-3-1234-5678 へ。架空 一郎医務官が対応。")
    items = app.js("[...document.querySelectorAll('#aisCheck [data-pv]')].map(li => [li.querySelector('.badge').textContent, li.querySelector('mark').textContent])")
    eq(items, [["敬称（個人名の可能性）", "山田様"], ["年齢", "35歳"], ["電話番号", "+81-3-1234-5678"], ["医務官名", "架空 一郎"]], "指摘の箇所")
    app.page.click('#aisCheck [data-pv-go="1"]')
    eq(app.js("(() => { const t = document.querySelector('#aisText'); return t.value.slice(t.selectionStart, t.selectionEnd); })()"), "35歳", "「この箇所へ」で文章欄のその場所を選ぶ")
    app.page.click('#aisCheck [data-pv-fix="0"]')
    ok("（氏名）が受診した" in app.page.input_value("#aisText"), "「伏せる」で置き換わらない")
    eq(app.js("document.querySelectorAll('#aisCheck [data-pv]').length"), 3, "伏せた後の残り")
    app.page.click('#aisCheck [data-pv-ok="0"]')
    eq(app.js("document.querySelectorAll('#aisCheck [data-pv]').length"), 2, "「問題なし」の後の残り")
    ok(app.page.is_disabled('[data-ais-go="gaixer"]'), "指摘が残っているのに送れる")
    # 「すべて確認した・問題なし」：確認の上で、残りをまとめて問題なしにする（文章は書き換えない）
    before = app.page.input_value("#aisText")
    app.page.click("#aisCheck [data-pv-okall]")
    app.answer(True)
    ok("✓" in app.page.inner_text("#aisCheck") and app.page.input_value("#aisText") == before, "すべて問題なしにできない")
    app.page.fill("#aisText", before + "\n田中さんが受診。")
    app.page.click("#aisCheck [data-pv-fixall]")
    ok("✓" in app.page.inner_text("#aisCheck"), "すべて伏せた後に点検が通らない")
    app.page.fill("#aisText", orig)
    ok(app.page.is_disabled('[data-ais-go="gaixer"]'), "確認のチェック前に送れる")
    app.page.check("#aisOk")
    ok(not app.page.is_disabled('[data-ais-go="gaixer"]'), "確認後に送れない")
    answer = ("※この集計は外務省AI（MOFA GaiXer）・政府AI源内専用です。\n\n"
              "【ケニア】\n受診者数：18名（職員10名、家族5名、その他3名）であった。\n主な疾病：かぜ4件、胃腸炎3件が多かった。\n\n"
              "**【タイ】**\n- 受診者数：10名であった。\n- 主な疾病：便秘が99件であった。\n\n【架空国】\n受診者数：1名")
    app.page.fill("#aisAnswer", answer)
    app.page.click("#aisParse")
    rows = app.js("[...document.querySelectorAll('#aisPreview tr')].slice(1).map(tr => tr.innerText)")
    eq(len(rows), 2, "読み取った公館の数")
    ok("数値OK" in rows[0] and "要確認" in rows[1] and "99" in rows[1], f"数値の照合: {rows}")
    ok("架空国" in app.page.inner_text("#aisPreview"), "月報にない公館名の知らせ")
    app.page.uncheck('[data-ais-i="1"]')
    app.page.click("#aisApply")
    app.page.wait_for_function("!!state.reports['2026-07|ケニア'].summaryAI")
    eq(app.js("state.reports['2026-07|ケニア'].summary"), "受診者数：18名（職員10名、家族5名、その他3名）であった。\n主な疾病：かぜ4件、胃腸炎3件が多かった。", "取り込んだサマリー")
    eq(app.js("!!state.reports['2026-07|タイ'].summaryAI"), False, "選ばなかった公館を取り込んだ")
    app.page.wait_for_function("document.querySelector('#slist').innerText.includes('AI作成')", timeout=5000)
    eq(app.js("upgradeSummaries() >= 0 && state.reports['2026-07|ケニア'].summary.startsWith('受診者数：18名（職員10名')"), True, "AI作成のサマリーが自動作成で上書きされた")
    pdf = app.js("async () => (await reportBlocks('2026-07', new Set(['summary']))).map(e => e.textContent).join('\\n')")
    ok("かぜ4件、胃腸炎3件が多かった" in pdf, "PDFにAI作成のサマリーが載らない")
    k = app.js("[...document.querySelectorAll('.sumcard')].findIndex(c => c.dataset.post === 'ケニア')")
    app.page.locator(".sumcard [data-act=regen]").nth(k).click()
    app.answer(True)
    app.page.wait_for_function("!state.reports['2026-07|ケニア'].summaryAI")
    app.js("const r = state.reports['2026-07|ケニア']; r.hei = r._hei; delete r._hei; r.summary = ruleSummary('2026-07', 'ケニア');")


@test("統計：自由集計で好きなグラフ・記述統計・集計表を作れる")
def t_free_stats(app):
    app.js("refreshMonths('2026-08')")
    app.tab("stats")
    app.page.wait_for_selector("#fsCard")
    def setv(**kw):
        for k, v in kw.items(): app.page.select_option(f"#fs{k}", str(v))
        app.page.wait_for_timeout(200)
    setv(Span=0, Measure="total", Agg="sum", X="month", Color="", Chart="bar")
    rows = app.js("[...document.querySelectorAll('#fsStats table')[1].querySelectorAll('tbody tr')].map(tr => [...tr.cells].map(c => c.textContent))")
    eq(rows, [["2026年7月", "35"], ["2026年8月", "46"], ["合計", "81"]], "月ごとの受診者数の合計")
    setv(X="region", Chart="box")
    d = app.js("[...document.querySelectorAll('#fsStats table')[0].querySelectorAll('tbody tr')].map(tr => [tr.cells[0].textContent, tr.cells[1].textContent, tr.cells[2].textContent])")
    eq(d, [["アフリカ", "4", "56"], ["アジア", "2", "25"], ["全体", "6", "81"]], "地域ごとの記述統計（件数・合計）")
    setv(X="kind", Chart="pie")
    ok("受診者区分で分けたときの指標は受診者数" in app.page.inner_text("#fsMsg"), "受診者区分の説明")
    setv(X="month", Color="cat", Chart="stack100")
    app.js("document.querySelector('#fsPlot').scrollIntoView()")   # グラフは見える所に来たときに描く（詳しい分析はページの下）
    app.page.wait_for_function("document.querySelector('#fsPlot').data", timeout=10000)
    ok(app.js("document.querySelector('#fsPlot').data.length") >= 3, "疾病分類の100%積み上げ")
    setv(Chart="scatter", Measure="total", Measure2="real", X="post", Color="")
    ok("ピアソンの相関係数" in app.page.inner_text("#fsStats"), "散布図の相関")
    app.page.click('[data-fsreg="アフリカ"]')
    ok("月報4件" in app.page.inner_text("#fsMsg"), "地域で絞る")
    app.page.click('[data-fsreg=""]')
    app.page.click('[data-fsp="0"]')
    eq(app.page.input_value("#fsChart"), "line", "よく使う例")
    # 📌 レポートに入れる：グラフの画像と集計表を保存し、レポートの統計分析に入る
    keep = app.js("JSON.stringify(state.statNotes || [])")
    app.page.fill("#fsTitle", "テストの自由集計")
    app.page.click("#fsToReport")
    app.page.wait_for_function("(state.statNotes || []).some(x => x.kind === 'free')", timeout=15000)
    x = app.js("(() => { const x = state.statNotes.find(x => x.kind === 'free'); return { title: x.title, img: x.img.slice(0, 22), head: x.head, n: x.rows.length }; })()")
    ok(x["title"] == "テストの自由集計" and x["img"].startswith("data:image/png") and x["head"] and x["n"] >= 1, f"自由集計の保存: {x}")
    t = app.js("""async () => { const id = state.statNotes.find(x => x.kind === 'free').id;
        const bs = await reportBlocks('2026-08', new Set(['stats']), {label: '', scope: '', stats: ['infer'], statNotes: [id]});
        return { text: bs.map(e => e.textContent || '').join('\\n'), imgs: bs.filter(e => e.querySelector && e.querySelector('img') && e.querySelector('img').src.startsWith('data:image/png')).length }; }""")
    ok("自由集計の図表" in t["text"] and "テストの自由集計" in t["text"] and t["imgs"] >= 1, f"レポートに自由集計の図表が入らない: {t['text'][:200]}")
    app.js(f"state.statNotes = JSON.parse({json.dumps(keep)}); 0")
    eq(app.errors, [], "画面のエラー")


@test("統計：検定・推定（計算は SciPy と一致し、結果をレポートに入れられる）")
def t_inference(app):
    # 計算の正しさ（SciPy で求めた値と比べる）
    r = app.js("""(() => { const a = [12,15,9,20,17,14,11,13,19,16], b = [22,18,25,19,21,27,23,20,24], c = [14,16,15,18,13,17,19];
        return [ST.welch(a, b).t, ST.welch(a, b).p, ST.mannWhitney(a, b).p, ST.anova([a, b, c]).F, ST.kruskal([a, b, c]).H, ST.paired(a.slice(0, 9), b).p,
                ST.chisq([[30,12,8],[20,25,15],[10,9,21]]).x2, ST.poissonUpper(12, 5.3), ST.tQuantile(0.975, 7.3)]; })()""")
    ref = [-5.08313783, 9.329e-05, 0.00080644, 16.14731289, 14.79556819, 0.00299977, 22.61157773, 0.00840873, 2.34506674]
    for got, want in zip(r, ref):
        ok(abs(got - want) <= 1e-6 * max(1, abs(want)), f"計算が SciPy と違う: {got} / {want}")
    app.js("refreshMonths('2026-08')")
    app.tab("stats")
    app.page.wait_for_selector("#infCard")
    if not app.js("document.querySelector('#infDet').open"): app.page.click("#infDet > summary")
    app.page.select_option("#infSpan", "0"); app.page.select_option("#infType", "two")
    app.page.select_option("#infA", "アフリカ"); app.page.select_option("#infB", "アジア"); app.page.select_option("#infMeasure", "total")
    t = app.page.inner_text("#infOut")
    ok("アフリカの平均は14" in t and "アジアの平均は12.5" in t and "ウェルチのt検定" in t, f"2つの地域の比較: {t[:200]}")
    for typ, w in [("multi", "一元配置分散分析"), ("prev", "前月との比較"), ("chi", "カイ二乗検定"), ("prop", "割合の差"), ("excess", "通り（公館×病名）"), ("corr", "相関"), ("trend", "4か月以上のデータが必要")]:
        app.page.select_option("#infType", typ)
        if typ == "prev": app.page.select_option("#infSpan", "1")
        if typ == "corr": app.page.select_option("#infSpan", "0")  # 相関は4公館以上が必要（8月だけだと3公館）
        ok(w in app.page.inner_text("#infOut"), f"「{typ}」の結果に「{w}」がない: {app.page.inner_text('#infOut')[:160]}")
    eq(app.errors, [], "画面のエラー")
    # 保存してレポートへ
    app.page.select_option("#infType", "two"); app.page.select_option("#infSpan", "0")
    app.page.click("#infSave")
    app.page.wait_for_function("(state.statNotes || []).length === 1")
    rep = app.js("async () => (await reportBlocks('2026-08', new Set(['stats']), {label: reportLabel('2026-08'), scope: '全世界', stats: ['infer']})).map(e => e.textContent).join('\\n')")
    ok("検定・推定の結果" in rep and "アフリカ と アジア の比較" in rep and "ウェルチのt検定" in rep, "保存した結果がレポートに入らない")
    app.js("state.statNotes = []")


@test("再読み込みしてもデータが残る（ブラウザ内に保存）")
def t_persist(app):
    app.open()
    eq(app.js("Object.keys(state.reports).length"), 6, "再読み込み後の月報の件数")
    eq(app.js("Object.keys(state.rosters)"), ["2026-08"], "再読み込み後の配置表")


@test("2つのタブで開いたとき：片方で保存すると、もう片方も読み直す")
def t_two_tabs(app):
    # 新しく開いたタブは、すでに開いているタブがあれば自分を閉じる（タブが増えないように）
    dup = app.ctx.new_page()
    dup.goto(app.base + "/geppou/")
    dup.wait_for_timeout(2000)
    ok(dup.is_closed() or "すでに開いています" in dup.inner_text("body"), "2つ目のタブが閉じない・案内が出ない")
    if not dup.is_closed(): dup.close()
    # 「このタブで使う」を選んだタブは、そのまま使える
    other = app.ctx.new_page()
    other.add_init_script("try { sessionStorage.setItem('geppou.useThisTab', '1'); } catch (e) {}")
    other.goto(app.base + "/geppou/")
    other.wait_for_function("typeof state !== 'undefined' && Object.keys(state.reports).length === 6")
    app.js("state.groups['テスト病'] = 'テストまとめ'; saveState()")
    other.wait_for_function("state.groups['テスト病'] === 'テストまとめ'", timeout=10000)
    other.evaluate("delete state.groups['テスト病']; saveState()")
    app.page.wait_for_function("!state.groups['テスト病']", timeout=10000)
    other.close()
    eq(app.js("Object.keys(state.reports).length"), 6, "月報の件数")
    eq(app.js("[document.querySelector('#installBtn').hidden, document.querySelector('link[rel=manifest]') && 1]"), [False, 1], "デスクトップに置くボタン")


@test("すべてのタブがエラーなく表示できる")
def t_tabs(app):
    app.js("refreshMonths('2026-08')")
    for name in app.js("[...document.querySelectorAll('#tabs button[data-page]')].map(b => b.dataset.page)"):
        before = len(app.errors)
        app.tab(name)
        eq(app.errors[before:], [], f"「{name}」タブのエラー")
        ok(len(app.js("document.querySelector('main').innerText")) > 20, f"「{name}」タブが空")


# ----------------------------------------------------------------------- AI用テキスト・出力

@test("AI用テキスト：注意書き・管理番号が付き、氏名が入らない")
def t_ai(app):
    t = app.js("aiText('2026-08', new Set(['submit','visits','cats','top','events','hei','cases','quality']))")
    s = app.js("async (t) => { const n = (state.aiLog || []).length; const r = await stampAiText(t, 'テスト', {}); return [r.t, r.id, state.aiLog.length - n, state.aiLog[0].fp]; }", t)
    text, aid, added, fp = s
    ok(re.fullmatch(r"AI-\d{8}-[A-HJ-NP-Z2-9]{4}", aid), f"管理番号の形式: {aid}")
    ok(text.startswith("【医務官月報の集計データ（個人情報を除いた統計）】"), "冒頭の表示")
    ok(f"管理番号：{aid}" in text, "本文中の管理番号")
    ok("分析をお願いします" in text and "取扱注意" not in text and "履歴を削除" not in text and "AIへの指示" not in text, "冒頭が命令口調・警告調でない（AIが分析を断らないように）")
    eq(added, 1, "記録（aiLog）に1件追加")
    eq(app.js("(t) => textFingerprint(t.replace(/^管理番号：.*$/m, '管理番号：消された'))", text), fp, "番号を消しても指紋で照合できる")
    names = {o for _, o, *_ in fixtures.REPORTS.values()} | {n for _, n, _ in fixtures.ROSTER if n}
    for nm in names:
        ok(nm not in text and nm.replace(" ", "") not in text, f"氏名「{nm}」が入っている")
    ok("南アフリカ" not in app.js("(t) => privacyIssues(t).join()", text), "点検が誤検出していない")
    ok(app.js("privacyIssues('35歳の男児が受診').length") >= 2, "年齢・続柄を点検で見つける")
    for t in ["様式Aを提出した。", "前月と同様に推移。", "雨模様が続いた。", "多様な症例。", "氏名は記載しない。", "霰粒腫（さん粒）1件。", "さん粒腫。", "たくさんの受診があった。", "お子さんの発熱。", "患者さんが増えた。", "水様便が続いた。", "flu様症状の受診が多い。", "感冒様症状。", "お子様の受診。", "女性の受診が増えた。", "男性が多い。", "麦粒腫及びさん<霰>粒腫", "インフルエンザ様症状。", "デング様の発疹。"]:
        eq(app.js("(t) => privacyIssues(t)", t), [], f"「{t}」を敬称と誤検出")
    # 「〜様」が医学の語（水晶様汗疹・毛様体・原発性毛様細胞性〜・結節様病変）のときは敬称ではない
    for t in ["水晶様汗疹 2件。", "原発性毛様細胞性白血病の疑い。", "毛様体炎。", "結節様病変を認めた。", "インフルエンザ様疾患が増加。"]:
        eq(app.js("(t) => privacyIssues(t)", t), [], f"「{t}」を敬称と誤検出")
    for t in ["山田様が受診。", "田中さんが入院。", "佐藤氏に連絡。", "山田様の件。", "鈴木様宛に送付。"]:
        ok(any("敬称" in x for x in app.js("(t) => privacyIssues(t)", t)), f"「{t}」の敬称を見落とす")
    eq(app.js("aiUrls()"), {"gaixer": "https://mofa-ai.gaixer.com/general", "gennai": "https://d3j5pbzknc8vap.cloudfront.net/"}, "AIの送り先（既定）")


@test("設定：疾病分類をAIで決める（書き出し・回答の読み込み）／取り込み画面にパスワードを出さない")
def t_ai_classify(app):
    app.js("state.reports['2026-07|ケニア'].diseases.push({name: 'ほげほげ症', count: 2}); state.reports['2026-07|ケニア'].diseases.push({name: 'ナゾ熱', count: 1}); clearCaches();")
    app.tab("settings")
    t = app.js("clsPrompt(['ほげほげ症', 'ナゾ熱'], false)")
    ok(t.startswith("【医務官月報の集計データ") and "病名\t分類\t代表名" in t and "ほげほげ症" in t and "呼吸器系の疾患" in t, "AIに渡す依頼文")
    ok("ケニア" not in t, "依頼文に公館名が入っている")
    ans = "※この集計は外務省AI（MOFA GaiXer）・政府AI源内専用です。\n病名\t分類\t代表名\nほげほげ症\t呼吸器系の疾患\tほげ症候群\nナゾ熱（いまの分類：分類不能）\t感染症\t\n存在しない病名\t消化器系の疾患\t\nかぜ | 呼吸器"
    app.page.fill("#clsAns", ans)
    app.page.click("#clsParse")
    rows = app.js("[...document.querySelectorAll('#clsPreview tbody tr')].map(tr => [tr.cells[1].textContent, tr.cells[3].textContent, tr.querySelector('input').checked])")
    eq(rows[:2], [["ほげほげ症", "呼吸器", True], ["ナゾ熱", "感染症", True]], "回答の読み取り")
    ok("存在しない病名" in app.page.inner_text("#clsPreview"), "月報にない病名の知らせ")
    app.page.click("#clsApply")
    app.page.wait_for_function("state.overrides['ほげほげ症'] === '呼吸器系の疾患'")
    eq(app.js("[classify('ナゾ熱'), groupOf('ほげほげ症')]"), ["感染症及び寄生虫症", "ほげ症候群"], "保存した分類・まとめ")
    app.js("delete state.overrides['ほげほげ症']; delete state.overrides['ナゾ熱']; delete state.groups['ほげほげ症']; for (const k of ['2026-07|ケニア']) state.reports[k].diseases = state.reports[k].diseases.filter(d => !['ほげほげ症','ナゾ熱'].includes(d.name)); clearCaches();")
    app.tab("import")
    ok(fixtures.PASSWORD not in app.js("document.querySelector('main').innerText"), "取り込み画面にパスワードが出ている")


@test("AIでまとめる：病名の一覧を書き出し、AIの回答（病名⇥まとめ先）を読み込んで保存できる")
def t_ai_group(app):
    app.js("state.reports['2026-07|ケニア'].diseases.push({name: 'ほげほげ症', count: 2}, {name: 'ホゲホゲ病', count: 1}); clearCaches();")
    app.tab("settings")
    t = app.js("grpPrompt(['ほげほげ症', 'ホゲホゲ病'], false)")
    ok(t.startswith("【医務官月報の集計データ") and "病名\tまとめ先" in t and "ホゲホゲ病" in t and "デング熱" in t, "AIに渡す依頼文")
    ok("ケニア" not in t, "依頼文に公館名が入っている")
    ans = "病名\tまとめ先\nほげほげ症\tほげ症候群\nホゲホゲ病（いまのまとめ先：ホゲホゲ病）\tほげ症候群\n存在しない病名\tなにか\n急性鼻咽頭炎 → かぜ（急性上気道炎）"
    app.page.click("#aigrp summary")
    app.page.fill("#grpAns", ans)
    app.page.click("#grpParse")
    rows = app.js("[...document.querySelectorAll('#grpPreview tbody tr')].map(tr => [tr.cells[1].textContent, tr.cells[4].textContent, tr.querySelector('input').checked])")
    ok(["ほげほげ症", "ほげ症候群 新しいまとめ先", True] in rows and ["ホゲホゲ病", "ほげ症候群 新しいまとめ先", True] in rows, f"回答の読み取り {rows}")
    ok("存在しない病名" in app.page.inner_text("#grpPreview"), "月報にない病名の知らせ")
    app.page.click("#grpApply")
    app.page.wait_for_function("state.groups['ホゲホゲ病'] === 'ほげ症候群'")
    eq(app.js("[groupOf('ほげほげ症'), groupOf('ホゲホゲ病')]"), ["ほげ症候群", "ほげ症候群"], "保存したまとめ先")
    app.js("delete state.groups['ほげほげ症']; delete state.groups['ホゲホゲ病']; state.reports['2026-07|ケニア'].diseases = state.reports['2026-07|ケニア'].diseases.filter(d => !['ほげほげ症','ホゲホゲ病'].includes(d.name)); clearCaches();")


@test("設定：チェックした病名を分類済みにして一覧から消し、「分類済みを表示」で見られる")
def t_done_rows(app):
    app.js("state.reports['2026-07|ケニア'].diseases.push({name: 'ほげほげ症', count: 2}, {name: 'ナゾ熱', count: 1}); clearCaches();")
    app.tab("settings")
    ok(app.js("!!document.querySelector('[data-ovchk=\"ほげほげ症\"]')"), "疾病分類の表にない")
    app.page.select_option('select[data-name="ほげほげ症"]', label="感染症")
    app.page.check('[data-ovchk="ほげほげ症"]')
    app.page.click("#ovHide")
    app.page.wait_for_function("!document.querySelector('[data-ovchk=\"ほげほげ症\"]')")
    eq(app.js("[state.doneCls['ほげほげ症'], classify('ほげほげ症')]"), [True, "感染症及び寄生虫症"], "分類済みにした病名の分類")
    ok(app.js("!!document.querySelector('[data-ovchk=\"ナゾ熱\"]')"), "チェックしていない病名まで消えた")
    app.page.click("#ovShowDone")
    app.page.wait_for_function("!!document.querySelector('[data-ovchk=\"ほげほげ症\"]')")
    app.page.check('[data-ovchk="ほげほげ症"]')
    app.page.click("#ovUnhide")
    app.page.wait_for_function("(() => { const c = document.querySelector('[data-ovchk=\"ほげほげ症\"]'); return c && !c.closest('tr').classList.contains('done'); })()")
    # 病名のまとめ方
    app.page.fill('[data-g="ナゾ熱"]', "なぞの熱")
    app.page.check('[data-gchk="ナゾ熱"]')
    app.page.click("#gHide")
    app.page.wait_for_function("!document.querySelector('[data-gchk=\"ナゾ熱\"]')")
    eq(app.js("[state.doneGrp['ナゾ熱'], groupOf('ナゾ熱')]"), [True, "なぞの熱"], "分類済みにした病名のまとめ先")
    ok("分類済みを表示（1件）" in app.page.inner_text("#gShowDone"), "分類済みを表示ボタン")
    app.page.click("#gShowDone")
    app.page.wait_for_function("!!document.querySelector('[data-gchk=\"ナゾ熱\"]')")
    app.js("delete state.overrides['ほげほげ症']; delete state.groups['ナゾ熱']; state.doneCls = {}; state.doneGrp = {}; showDoneGrp = showDoneCls = false; state.reports['2026-07|ケニア'].diseases = state.reports['2026-07|ケニア'].diseases.filter(d => !['ほげほげ症','ナゾ熱'].includes(d.name)); clearCaches(); saveState()")


@test("設定：疾病分類・病名のまとめ先をCSVで書き出せる")
def t_disease_csv(app):
    app.tab("settings")
    with app.page.expect_download() as dl:
        app.page.click("[data-dis-csv] >> nth=0")
    raw = open(dl.value.path(), "rb").read()
    ok(raw.startswith(b"\xef\xbb\xbf"), "BOM がない（Excel で文字化け）")
    lines = raw.decode("utf-8-sig").split("\r\n")
    eq(lines[0], '"病名","件数（全期間）","報告した公館数","疾病分類（ICD-10大分類）","分類の決め方","まとめ先（代表名）","まとめの決め方","分類済み"', "見出し")
    ok(any(l.startswith('"デング熱"') and "感染症" in l for l in lines), "デング熱の行")
    ok(dl.value.suggested_filename.startswith("疾病分類_病名一覧_") and dl.value.suggested_filename.endswith(".csv"), "ファイル名")
    ok(not any(p in raw.decode("utf-8-sig") for p in ["ケニア", "架空 一郎"]), "公館名・氏名が入っている")


@test("Edge で開いたとき（データがない）は、Chrome のタブで開くよう案内する")
def t_edge_bar(browser, base):
    ctx = browser.new_context(bypass_csp=True, service_workers="block", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0")
    try:
        pg = ctx.new_page()
        pg.goto(f"{base}/geppou/")
        pg.wait_for_function("window.appReady === true")
        pg.wait_for_timeout(1800)
        ok(pg.is_visible("#browserbar"), "Edge で案内が出ない")
        if pg.evaluate("document.querySelector('#notice') && document.querySelector('#notice').open"):
            pg.check("#noticeOk"); pg.click("#noticeBtn")
        pg.click("#browserHide")
        pg.reload(); pg.wait_for_function("window.appReady === true"); pg.wait_for_timeout(1800)
        ok(pg.is_hidden("#browserbar"), "閉じたのにまた出る")
    finally:
        ctx.close()
    app = App(browser, base)
    try:
        app.page.wait_for_timeout(1800)
        ok(app.page.is_hidden("#browserbar"), "Chrome で Edge の案内が出る")
    finally:
        app.close()


@test("月報くんフォルダ：バックアップフォルダに日時入りで保存し、最新のものを読み込む")
def t_backup_folder(app):
    # フォルダを選ぶ画面は自動では押せないので、ブラウザ内の専用フォルダ（OPFS）を「バックアップ」フォルダの代わりに使う
    app.js("""async () => { const root = await navigator.storage.getDirectory(); const d = await root.getDirectoryHandle('バックアップ', { create: true });
        for await (const [n] of d.entries()) await d.removeEntry(n);
        bkdir.handle = d; bkdir.ok = true; }""")
    n = app.js("Object.keys(state.reports).length")
    app.js("window._keepState = JSON.parse(JSON.stringify(state))")
    app.js("backupToFolder(true)")
    names = app.js("async () => (await bkdirList()).map(x => x.name)")
    ok(len(names) == 1 and re.fullmatch(r"月報くん_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.geppou", names[0]), f"日時入りのファイル名: {names}")
    ok(app.js("loadPrefs().lastBackupFile") == names[0] and ":" in app.js("backupStatusText()"), "最後のバックアップに時刻が出ない")
    # 別のパソコン・ブラウザで新しいバックアップができた（フォルダに新しいファイル）→ 開いたときに自動で読み込む
    app.js("""async () => { const s = JSON.parse(JSON.stringify(state)); delete s.reports['2026-07|ケニア'];
        const fh = await bkdir.handle.getFileHandle('月報くん_2099-01-01_09-00-00.geppou', { create: true }); const w = await fh.createWritable();
        await w.write(await encryptBackup(s)); await w.close(); savePref('lastChange', Date.now() - 1000); }""")
    app.js("bkdirSync()")
    eq(app.js("[Object.keys(state.reports).length, loadPrefs().lastBackupFile]"), [n - 1, "月報くん_2099-01-01_09-00-00.geppou"], "最新のバックアップを読み込む")
    # もう一度開いても、同じものは読み直さない
    app.js("state.reports['2026-07|ケニア'] = {month: '2026-07', post: 'ケニア', diseases: []}")
    app.js("bkdirSync()")
    eq(app.js("Object.keys(state.reports).length"), n, "同じバックアップを読み直した")
    # 「💾 バックアップ」を押すと、つないだフォルダに保存する（ダウンロードしない）
    k0 = app.js("async () => (await bkdirList()).length")
    app.page.wait_for_timeout(1100)   # ファイル名の秒が変わるように
    app.page.click("#backupTop")
    app.page.wait_for_timeout(800)
    eq(app.js("async () => (await bkdirList()).length"), k0 + 1, "バックアップのボタンでフォルダに保存")
    # 開き直したあと（許可が外れた状態）でも、押せば許可を求めてフォルダに保存する（ダウンロードにしない）
    app.js("bkdir.ok = false; 0")
    app.page.wait_for_timeout(1100)
    app.page.click("#backupTop")
    app.page.wait_for_timeout(800)
    eq(app.js("async () => (await bkdirList()).length"), k0 + 2, "許可が外れたあとでもフォルダに保存")
    # フォルダが使えない（移動など）ときは、黙ってダウンロードにせず、帯で知らせる
    dls = []
    app.page.on("download", lambda d: dls.append(d))
    app.js("window._gfh = bkdir.handle.getFileHandle.bind(bkdir.handle); bkdir.handle.getFileHandle = async () => { throw new DOMException('moved', 'NotFoundError'); }; 0")
    app.page.click("#backupTop")
    app.page.wait_for_timeout(800)
    ok(not dls and app.page.is_visible(".bkdlg") and "見つかりません" in app.page.inner_text(".bkdlg"), "フォルダが見つからないときの窓: " + (app.page.inner_text(".bkdlg") if app.page.locator(".bkdlg").count() else "なし"))
    app.page.click('.bkdlg [data-bk="close"]')
    ok(any("書き込めません" in (e.get("msg") or "") for e in app.js("ERROR_LOG")), "動作の記録に理由が残らない")
    app.js("bkdir.handle.getFileHandle = window._gfh; bkdir.ok = true; 0")
    # 帯の「バックアップフォルダを選んでつなぐ」：押すとすぐにフォルダを選ぶ画面を開き、選んだフォルダにつなぐ
    app.js("""(() => { window._pick = 0; window._origPicker = window.showDirectoryPicker;
        window.showDirectoryPicker = async (o) => { window._pick++; window._pickOpt = o; const root = await navigator.storage.getDirectory(); return root.getDirectoryHandle('バックアップ2', { create: true }); };
        bkdir.ok = false; })(); 0""")
    app.page.click("#bkdirConnect")
    app.page.wait_for_function("bkdir.ok && bkdir.handle && bkdir.handle.name === 'バックアップ2' && document.querySelector('#bkdirbar').hidden", timeout=10000)
    r = app.js("[window._pick, !!(window._pickOpt && window._pickOpt.startIn)]"); ok(r == [1, True] and app.page.is_hidden("#bkdirbar"), f"選んでつなぐボタンでフォルダを選ぶ画面が開かない: {r} {app.page.is_hidden('#bkdirbar')}")
    # 開いたときに、つないだフォルダが見つからない（移動・同期で作り直し）ときは、帯で知らせる（エラーを放っておかない）
    r = app.js("""async () => { const root = await navigator.storage.getDirectory(); const d = await root.getDirectoryHandle('消えるフォルダ', { create: true });
        await idb.set('backupDir', d); await root.removeEntry('消えるフォルダ', { recursive: true });
        const n0 = ERROR_LOG.length; await bkdirInit(); const keep = [bkdir.ok, document.querySelector('#bkdirmsg').textContent];
        await idb.set('backupDir', window._keepBk || null); return keep; }""")
    ok(r[0] is False and "見つかりません" in r[1], f"開いたときにフォルダが見つからない: {r}")
    app.js("document.querySelector('#bkdirbar').hidden = true; 0")
    # フォルダを選ぶ画面が開けない（組織の設定などで止められている）ときは、黙らずに理由と代わりの方法を知らせる
    msgs = []
    app.page.once("dialog", lambda d: (msgs.append(d.message), d.dismiss()))
    app.js("window.showDirectoryPicker = async () => { throw new DOMException('blocked by policy', 'NotAllowedError'); }; 0")
    app.page.click("#bkdirConnect") if app.page.is_visible("#bkdirConnect") else app.js("bkdirChoose(); 0")
    app.page.wait_for_timeout(500)
    ok(msgs and "開けませんでした" in msgs[0] and "書き出し" in msgs[0], f"選ぶ画面が開けないときの知らせ: {msgs}")
    ok(any("フォルダを選ぶ画面を開けません" in (e.get("msg") or "") for e in app.js("ERROR_LOG")), "動作の記録に残らない")
    app.js("window.showDirectoryPicker = window._origPicker; 0")
    # 月報くんフォルダ（zip）
    app.tab("settings")
    with app.page.expect_download() as dl:
        app.page.click("#mkFolder")
    import zipfile
    zf = zipfile.ZipFile(dl.value.path())
    names = sorted(zf.namelist())
    ok("月報くん/月報くん（既定のブラウザで開く）.url" in names and any(x.startswith("月報くん/バックアップ/") for x in names) and "月報くん/はじめにお読みください.txt" in names, f"zip の中身: {names}")
    ok("URL=http" in zf.read("月報くん/月報くん（既定のブラウザで開く）.url").decode(), "ショートカットのアドレス")
    cmd = zf.read("月報くん/月報くん（Chromeのタブで開く）.cmd").decode()
    ok('\\Google\\Chrome\\Application\\chrome.exe" "http' in cmd and cmd.count("start ") == 4 and "\r\n" in cmd, "Chrome で開く起動ファイル: " + cmd)
    app.js("bkdir.handle = null; bkdir.ok = false; savePref('lastBackupFile', null); clearTimeout(bkdir.timer); state = _keepState; clearCaches(); saveState()")


@test("OCR：文字のないPDFを、文字認識で読み直せる（ブラウザの中だけで）")
def t_ocr(browser, base):
    app = App(browser, base)
    try:
        folder = tempfile.mkdtemp(prefix="geppou_ocr_")
        path = os.path.join(folder, "ケニア_202607_月報.pdf")
        fixtures.make_image_pdf(fixtures.pages_of("ケニア_202607_月報.pdf")[:1], path)
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [path])
        app.page.click("#start")
        app.page.wait_for_function("!importBusy && drafts.length === 1", timeout=60000)
        ok(app.js("drafts[0].total") is None and app.page.locator("[data-ocr]").count() == 1, "文字のないPDFにOCRのボタンが出ない")
        app.page.click("[data-ocr]")
        app.page.wait_for_function("drafts[0].ocr === true", timeout=240000)
        d = app.js("({post: drafts[0].post, officer: drafts[0].officer, counts: [drafts[0].staff, drafts[0].family, drafts[0].other, drafts[0].total], w: drafts[0].warnings})")
        ok(any("OCR" in w for w in d["w"]), "OCRで読んだ印がない")
        eq(d["counts"], [10, 5, 3, 18], f"OCRで読んだ受診者数 {d}")
        # ページ番号だけが文字で、本文が画像のPDF（ページ番号のある画像のPDF）も、文字のないページとして扱い、OCRで読める
        path2 = os.path.join(folder, "ケニア_202608_月報.pdf")
        fixtures.make_image_pdf(fixtures.pages_of("ケニア_202608_月報.pdf")[:1], path2, footer="- 1 -")
        app.tab("import")
        app.page.set_input_files("#files", [path2])
        app.page.click("#start")
        app.page.wait_for_function("!importBusy && drafts.length === 2", timeout=60000)
        ok(app.page.locator('[data-ocr]').count() >= 1 and app.js("drafts[0].total") is None, "ページ番号だけの文字があるPDFにOCRのボタンが出ない")
        app.page.click('[data-ocr="0"]')
        app.page.wait_for_function("drafts[0].ocr === true", timeout=240000)
        d2 = app.js("({c: [drafts[0].staff, drafts[0].family, drafts[0].other, drafts[0].total], w: drafts[0].warnings.join(' / ')})")
        eq(d2["c"][:3], [12, 6, 2], "ページ番号つきの画像PDFをOCRで読んだ受診者数")
        ok(d2["c"][3] == 20 or "合計が一致しません" in d2["w"], f"計を読み違えたときは知らせる: {d2}")
        # 設定の「OCRの動作確認」
        app.tab("settings")
        app.page.click("#ocrTest")
        app.page.wait_for_function("/動いています|動きません|できません|失敗/.test(document.querySelector('#ocrTestSt').textContent)", timeout=120000)
        ok("動いています" in app.page.inner_text("#ocrTestSt"), "OCRの動作確認: " + app.page.inner_text("#ocrTestSt"))
        eq(app.external, [], "OCRで外部に通信した")
    finally:
        app.close()


@test("AI分析：分析項目を複数選んで、1つの依頼文にまとめられる")
def t_ai_multi(app):
    app.js("refreshMonths('2026-08')")
    app.tab("ai")
    cards = app.js("[...document.querySelectorAll('#aiPrompts [data-pk]')].map(b => b.dataset.pk).filter(k => k !== 'none')")
    ok(len(cards) >= 3, "分析項目のボタン")
    first = app.js("document.querySelector('#aiPrompts .ai-pcard.on').dataset.pk")
    other = next(k for k in cards if k != first)
    app.page.click(f'#aiPrompts [data-pk="{other}"]')
    eq(sorted(app.js("[...document.querySelectorAll('#aiPrompts .ai-pcard.on')].map(b => b.dataset.pk)")), sorted([first, other]), "2つ選ばれている")
    pt = app.page.input_value("#aiPromptText")
    ok("観点1" in pt and "観点2" in pt and "全体のまとめ" in pt, "複数の観点の依頼文")
    ok("観点1" in app.page.input_value("#aiText"), "AIに渡す文章に依頼が入っていない")
    ok("・" in app.page.input_value("#aiAnsTitle"), "回答の題名に2つの項目名")
    # もう一度押すと外れる
    app.page.click(f'#aiPrompts [data-pk="{other}"]')
    eq(app.js("[...document.querySelectorAll('#aiPrompts .ai-pcard.on')].map(b => b.dataset.pk)"), [first], "押し直すと外れる")
    ok("観点1" not in app.page.input_value("#aiPromptText"), "1つに戻ったのに観点の見出しが残る")


@test("取り込み：読み取りを一時停止・再開できる")
def t_pause(browser, base):
    app = App(browser, base)
    try:
        import shutil
        src = fixtures.build(tempfile.mkdtemp(prefix="geppou_pause_src_"))
        folder = tempfile.mkdtemp(prefix="geppou_pause_")
        pdfs = [f for f in sorted(os.listdir(src)) if f.endswith(".pdf")]
        files = []
        for k in range(40):
            f = pdfs[k % len(pdfs)]
            dst = os.path.join(folder, f"{k:02d}_{f}")
            shutil.copy(os.path.join(src, f), dst)
            files.append(dst)
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", files)
        app.page.click("#start")
        app.page.wait_for_function("importBusy")
        app.page.click("#pauseRead")
        ok("再開" in app.page.inner_text("#pauseRead"), "一時停止のあとに「再開」にならない")
        app.page.wait_for_timeout(1500)
        n1 = app.js("Number((document.querySelector('#progress').textContent.match(/(\\d+) \\/ 40/) || [0, -1])[1])")
        app.page.wait_for_timeout(1500)
        n2 = app.js("Number((document.querySelector('#progress').textContent.match(/(\\d+) \\/ 40/) || [0, -1])[1])")
        ok(n1 == n2 and n1 < 40 and app.js("importBusy"), f"一時停止中に読み進んでいる（{n1}→{n2}）")
        ok("一時停止中" in app.page.inner_text("#progress"), "一時停止中の表示")
        # 読み終えた分は途中でも控えてある（ブラウザが落ちても残る）。読み終えたファイルは「読み取る前」から外れる
        saved = app.js("(async () => { const v = await idb.get('drafts'); return [v.drafts.length, v.pending.length]; })()")
        ok(saved[0] == n1 and saved[0] + saved[1] == 40, f"途中までの読み取り結果が控えられていない: {saved} / {n1}")
        app.page.click("#pauseRead")
        app.page.wait_for_function("!importBusy", timeout=120000)
        eq(app.js("drafts.length"), 40, "再開後に全部読み取る")
        # 確認の表は30件ずつ。ページを移っても入力した内容・選択は残る
        eq(app.js("document.querySelectorAll('#drafts tr[data-i]').length"), 30, "1ページの件数")
        app.page.fill('#drafts tr[data-i="2"] [data-f="officer"]', "ページ移動 テスト")
        app.page.click('#drafts tr[data-i="3"] .dsel')
        app.page.click('[data-dpg="1"] >> nth=0')
        eq(app.js("[...document.querySelectorAll('#drafts tr[data-i]')].map(t => +t.dataset.i)"), list(range(30, 40)), "次のページの行")
        eq(app.js("[drafts[2].officer, drafts[3].sel]"), ["ページ移動 テスト", False], "ページを移る前の入力・選択")
        ok("選択した 39件を保存" in app.page.inner_text("#saveSelDrafts"), "表に出ていない行も含めて選択を数える")
        app.page.click("#dselAll")
        eq(app.js("drafts.filter(d => d.sel !== false).length"), 40, "すべて選ぶは全ページが対象")
        app.page.click("#dselAll")
        eq(app.js("drafts.filter(d => d.sel !== false).length"), 0, "すべて外すは全ページが対象")
        ok(app.page.locator("#pauseRead").is_hidden(), "読み終えたのにボタンが残る")
    finally:
        app.close()


@test("取り込み：読み取りを中止すると読めた分を保存でき、残りは一覧に残る。時間がかかるファイルはスキップ")
def t_stop_skip(browser, base):
    app = App(browser, base)
    try:
        import shutil
        src = fixtures.build(tempfile.mkdtemp(prefix="geppou_stop_src_"))
        folder = tempfile.mkdtemp(prefix="geppou_stop_")
        pdfs = [f for f in sorted(os.listdir(src)) if f.endswith(".pdf")]
        files = []
        for k in range(40):
            f = pdfs[k % len(pdfs)]
            dst = os.path.join(folder, f"{k:02d}_{f}")
            shutil.copy(os.path.join(src, f), dst)
            files.append(dst)
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        # 時間がかかるファイル（03_ で始まるもの）は読み取りが終わらないようにする
        app.js("READ_LIMIT.many = 1500; window._rp = readPages; readPages = (f) => /^03_/.test(f.name) ? new Promise(() => {}) : _rp(f); 0")
        app.page.set_input_files("#files", files[:8])
        app.page.click("#start")
        app.page.wait_for_function("!importBusy", timeout=60000)
        eq(app.js("drafts.length"), 7, "スキップしたファイル以外は読み取る")
        eq(app.js("pending.map(p => [p.file.name.slice(0, 3), !!p.skipped, p.sel])"), [["03_", True, False]], "スキップしたファイルは印を付けて一覧に残る")
        ok("スキップ" in app.page.inner_text("#progress") and "⏱" in app.page.inner_text("#pending"), "スキップの表示")
        app.page.click("#clearDrafts")
        app.page.click("#clearPending")
        # 中止：読めた分は表に出て保存でき、まだ読んでいないファイルは一覧に残る
        app.js("readPages = _rp; 0")
        app.page.set_input_files("#files", files)
        app.js("window._po = parseReport; parseReport = async (f) => { await new Promise(ok => setTimeout(ok, 150)); return _po(f); }; 0")
        app.page.click("#start")
        app.page.wait_for_function("drafts.length === 0 && importBusy && /([3-9]|\\d\\d) \\/ 40/.test(document.querySelector('#progress').textContent)", timeout=60000)
        ok(app.page.locator("#stopRead").is_visible(), "読み取り中に中止ボタンが出ない")
        app.page.click("#stopRead")
        app.page.wait_for_function("!importBusy", timeout=5000)
        n, left = app.js("[drafts.length, pending.length]")
        ok(0 < n < 40 and n + left == 40, f"中止後の件数: 読めた {n} / 残り {left}")
        ok("中止しました" in app.page.inner_text("#progress") and f"まだ読んでいない {left}件" in app.page.inner_text("#progress"), "中止の表示: " + app.page.inner_text("#progress"))
        ok(app.page.locator("#stopRead").is_hidden(), "中止後もボタンが残る")
        before = app.js("Object.keys(state.reports).length")
        app.page.click("#saveDrafts")
        if app.page.locator(".dupdlg").count(): app.page.click('[data-ans="overwrite"]')
        app.page.wait_for_function("drafts.length === 0")
        ok(app.js("Object.keys(state.reports).length") > before or before > 0, "読めた分を保存できない")
        eq(app.js("pending.length"), left, "保存しても残りのファイルは一覧に残る")
    finally:
        app.close()


@test("緊急移送・邦人対応・巡回健診：数えすぎない（なし・一般の話・重複を除く）。概況は要点だけ")
def t_cases_strict(app):
    hei = "\n".join([
        "邦人保護 特記なし。", "いずれも邦人の被害は報告されていない。", "邦人がよく利用する病院は通常どおり診療している。",
        "緊急移送が必要な場合は、保険会社と調整する。", "救急車で市内の病院へ搬送した。", "医務室の関与案件はなく、緊急移送の該当事例もなかった。",
        "出張者の行き先によっては事前のワクチン接種が必要になる。", "館員と出張者向けに安全対策の情報を提供した。",
        "架空の邦人旅行者が山で転倒して骨折し、市内の病院に入院した。", "翌日、同じ旅行者を南アフリカへ緊急移送した。",
        "領事面会に同行し、拘置中の邦人の健康状態を確認した。",
        "在外公館を巡回する医師がいるとのことであった。", "9月8日〜10日にウガンダへ巡回健診を行った。", "ウガンダ巡回では現地の病院も訪問した。"])
    r = app.js("(h) => [detectCases(h, 'ケニア').map(c => [c.type, c.dest]), detectJunkai(h, 'ケニア').map(j => [j.dest, j.period])]", hei)
    eq(r[0], [["hogo", ""], ["evac", "南アフリカ共和国"], ["hogo", ""]], "拾う事例（同じ事例の続きの文は1件に）")
    eq(r[1], [["ウガンダ", "9/8〜9/10"]], "巡回健診（一般の話は除き、同じ巡回は1件に）")
    ok(app.js("samePerson('大湾 喜行', '大湾') && samePerson('見本 花子', '見本花子') && !samePerson('見本 花子', '架空 一郎')"), "名字だけの記載を同じ人とみなす")
    # 概況：丙表の流行・増加は主な8つまで、公館名は4つまで
    t = app.js("""(() => { const keep = state.reports, add = {}, ds = ['デング熱', 'マラリア', 'コレラ', '麻疹', '黄熱', '狂犬病', '結核', '百日咳', 'ジフテリア', '赤痢'];
        ['ケニア', 'ウガンダ', 'タンザニア', 'ガーナ', 'ナイジェリア', 'セネガル'].forEach(p => { add['2026-08|' + p] = {month: '2026-08', post: p, region: 'アフリカ', total: 1, staff: 1, family: 0, other: 0, diseases: [],
          hei: ds.map(d => d + 'の流行が拡大している。').join('\\n')}; });
        state.reports = Object.assign({}, keep, add); clearCaches(); const o = overviewBullets('2026-08').find(x => x.startsWith('丙表で流行')); state.reports = keep; clearCaches(); return o; })()""")
    ok(t and "ほか2件" in t and "ほか2公館" in t and t.count("（") <= 9, "概況の病気が多すぎる: " + str(t))


@test("保存：月報は月ごとに分けて、変わった月だけ書き込む。読み込むと元どおり。以前の版が月報なしで書いても戻せる")
def t_state_months(app):
    r = app.js("""async () => {
        const n0 = Object.keys(state.reports).length, ms = [...new Set(Object.values(state.reports).map(r => r.month))].sort();
        await saveState();
        const raw = await idb.get('state'), rep = await idb.get('rep:' + ms[0]);
        // 1か月だけ変えると、その月だけ書き込む
        const before = new Map(MONTH_TEXT); const k = Object.keys(state.reports).find(k => k.startsWith(ms[0]));
        state.reports[k].total = (state.reports[k].total || 0) + 1; await saveState();
        const changed = [...MONTH_TEXT.keys()].filter(m => MONTH_TEXT.get(m) !== before.get(m));
        state.reports[k].total -= 1; await saveState();
        // 読み込み直す
        const keep = state; await loadState(); const n1 = Object.keys(state.reports).length;
        // 以前の版のアプリが月報なしで書き込んだとき
        const { reports, ...rest } = keep; await idb.set('state', { ...rest, reports: {} });
        await loadState(); const n2 = Object.keys(state.reports).length;
        await saveState();
        return [raw.__packed, typeof rep, changed, n0, n1, n2, ms[0]]; }""")
    eq(r[0], 3, "月ごとに分けた形で保存")
    eq(r[1], "string", "月ごとの月報")
    eq(r[2], [r[6]], "変わった月だけ書き込む")
    ok(r[3] > 0 and r[3] == r[4] == r[5], f"読み込み直したときの件数: {r[3:6]}")


@test("取り込み：すでに保存している同じ月報は「保存済み」の印を付け、同じものは表から外せる")
def t_draft_saved(app):
    app.tab("import")
    r = app.js("""async () => {
        const keep = drafts, rs = Object.values(state.reports).slice(0, 3);
        drafts = [
          { ...rs[0], filename: 'a.pdf', warnings: [], images: [], lazyPages: [], diseases: [...rs[0].diseases] },                       // 同じ月報
          { ...rs[1], filename: 'b.pdf', total: (Number(rs[1].total) || 0) + 5, warnings: [], images: [], lazyPages: [], diseases: [...rs[1].diseases] },   // 内容が違う
          { ...rs[1], filename: 'b2.pdf', warnings: [], images: [], lazyPages: [], diseases: [...rs[1].diseases] },
          { month: '2030-01', post: 'ケニア', officer: '架空', staff: 1, family: 0, other: 0, total: 1, diseases: [], hei: '', filename: 'c.pdf', warnings: [], images: [], lazyPages: [] } ];
        draftPage = 0; renderDrafts();
        const box = document.querySelector('.dupbox').textContent, badges = [...document.querySelectorAll('#drafts tr[data-i]')].map(tr => [...tr.querySelectorAll('.badge.dup, .badge.warn')].map(b => b.textContent).join(','));
        document.querySelector('#dropSameDrafts').click();
        const left = drafts.map(d => d.filename);
        drafts = keep; renderDrafts();
        return [box, badges, left]; }""")
    ok("3件" in r[0] and "すでに保存しています" in r[0], "保存済みの案内: " + r[0])
    eq(r[1], ["保存済み（同じ）", "保存済み（内容が違う）,表の中で重複", "保存済み（同じ）,表の中で重複", ""], "行の印")
    eq(r[2], ["b.pdf", "c.pdf"], "保存済みと同じものを外す")


@test("取り込み：大量の保存は少しずつ処理して進み具合を出す（二重に保存しない）")
def t_save_chunks(app):
    app.tab("import")
    r = app.js("""async () => {
        const keep = drafts, ps = D.posts.slice(0, 100).map(p => p.name);
        drafts = ps.map((p, i) => ({ filename: p + '_202501.pdf', month: '2025-01', post: p, officer: '架空', staff: 1, family: 1, other: 0, total: 2, diseases: [{name: '胃腸炎', count: 1}], hei: 'デング熱が増加している。', warnings: i < 10 ? ['要確認'] : [], images: [], lazyPages: [] }));
        renderDrafts();
        const job = saveDrafts('ok');
        await new Promise(ok => setTimeout(ok, 0));
        const mid = [saveBusy, !!document.querySelector('#drafts .savingbox'), document.querySelector('#drafts').classList.contains('saving')];
        await saveDrafts('ok');   // 保存中にもう一度押しても二重に保存しない
        await job;
        const saved = ps.filter(p => state.reports['2025-01|' + p]).length, left = drafts.length;
        for (const p of ps) delete state.reports['2025-01|' + p];
        state.junkai['2025-01'] = []; drafts = keep; clearCaches(); await saveState(); render();
        return [mid, saved, left, saveBusy, !!document.querySelector('.savingbox')]; }""")
    eq(r, [[True, True, True], 90, 10, False, False], "少しずつ保存・進み具合・二重押し")


@test("取り込み：読み取る前のファイルの一覧は50件ずつ。開けないファイルの理由")
def t_pending_pages(browser, base):
    app = App(browser, base)
    try:
        import shutil
        src = fixtures.build(tempfile.mkdtemp(prefix="geppou_pp_src_"))
        folder = tempfile.mkdtemp(prefix="geppou_pp_")
        pdf = [f for f in sorted(os.listdir(src)) if f.endswith(".pdf")][0]
        files = []
        for k in range(60):
            dst = os.path.join(folder, f"{k:02d}_{pdf}")
            shutil.copy(os.path.join(src, pdf), dst)
            files.append(dst)
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", files)
        eq(app.js("document.querySelectorAll('[data-psel]').length"), 50, "1ページの件数")
        app.page.click('[data-ppg="1"]')
        eq(app.js("[...document.querySelectorAll('[data-psel]')].map(c => +c.dataset.psel)"), list(range(50, 60)), "次のページ")
        app.page.click("#pselAll")
        eq(app.js("pending.filter(p => p.sel !== false).length"), 0, "すべて外すは全ページが対象")
        ok(app.page.locator("#start").is_disabled(), "選択なしで読み取りを押せる")
        app.page.click('[data-psel="55"]')
        ok("選択した 1件を読み取る" in app.page.inner_text("#start"), "選択した件数: " + app.page.inner_text("#start"))
        t = app.js("readErrorText(Object.assign(new Error('A requested file or directory could not be found'), {name: 'NotFoundError'}), {size: 10})")
        ok("同期" in t and "このデバイス上に常に保持する" in t, "開けないファイルの理由: " + t)
    finally:
        app.close()


@test("AI分析：推移は上の対象月ではなく最新の月まで。保存した回答に期間が入る")
def t_ai_month(app):
    app.js("refreshMonths('2026-07')")
    app.tab("ai")
    app.page.click('[data-aiper="0"]')
    ok("2026年7月" in app.page.inner_text("#aiHeadM"), "今月のみは上の対象月")
    app.page.click('[data-aiper="12"]')
    ok(app.page.inner_text("#aiHeadM").endswith("2026年8月の推移"), "推移は最新の月まで: " + app.page.inner_text("#aiHeadM"))
    app.page.fill("#aiAns", "テストの回答です。")
    app.page.fill("#aiAnsTitle", "期間のテスト")
    app.page.click("#aiAnsSave")
    app.page.wait_for_function("(state.aiNotes || []).some(x => x.title === '期間のテスト') && /期間のテスト/.test(document.querySelector('#aiNotes').textContent)")
    eq(app.js("(() => { const x = state.aiNotes.find(x => x.title === '期間のテスト'); return [x.month, x.periodLabel]; })()"), ["2026-08", "2026年7月〜2026年8月の推移"], "保存した回答の月と期間")
    ok("2026年7月〜2026年8月の推移" in app.page.inner_text("#aiNotes"), f"保存した回答の一覧に期間: {app.page.inner_text('#aiNotes')[:200]} {app.errors}")
    app.js("state.aiNotes = state.aiNotes.filter(x => x.title !== '期間のテスト'); saveState(); refreshMonths('2026-08')")
    app.page.click('[data-aiper="0"]')


@test("サマリーのAI：分割しない／3分割／5分割を選べ、分けたときは窓を並べて窓ごとにコピーできる")
def t_ais_split(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.tab("summary")
        app.page.click("#aisum > summary"); app.page.wait_for_function("document.querySelector('#aisText').value.length > 0")
        app.page.click('[data-aissplit="1"]')
        posts = app.js("reportsOf(curMonth()).map(r => r.post)")
        ok(len(posts) > 50, "デモの公館数")
        eq(app.js("document.querySelectorAll('#aisParts textarea').length"), 1, "分割しないときの窓の数")
        whole = app.page.input_value("#aisText")
        ok(f"【{posts[0]}】" in whole and f"【{posts[-1]}】" in whole, "全文に最初と最後の公館が入っていない")
        for n in (3, 5):
            app.page.click(f'[data-aissplit="{n}"]')
            texts = app.js("[...document.querySelectorAll('#aisParts textarea')].map(t => t.value)")
            eq(len(texts), n, f"{n}分割の窓の数")
            ok(all(t.startswith("【医務官月報の集計データ") for t in texts), "どの窓にも注意書き")
            ok(all(sum(f"【{p}】" in t for t in texts) == 1 for p in posts), f"{n}分割で、どの公館もどれか1つの窓だけに入る")
            eq(app.js("document.querySelectorAll('[data-ais-go=\"gaixer\"]').length"), n, "窓ごとのコピーのボタン")
        # 確認のチェックで、全部の窓のボタンが押せるようになる。窓ごとにコピーできる
        app.page.check("#aisOk")
        ok(app.js("[...document.querySelectorAll('[data-ais-go]')].every(b => !b.disabled)"), "確認後にすべての窓のボタンが押せない")
        app.js("window.open = () => null; window._copied = []; copyText = async (t) => { _copied.push(t); return true; }; 0")
        app.page.click('[data-ais-go="gaixer"][data-pi="2"]')
        app.page.wait_for_function("_copied.length === 1")
        ok("✓ 3つ目" in app.page.inner_text('[data-ais-go="gaixer"][data-pi="2"]'), "3つ目のボタンの表示")
        ok(app.js("_copied[0]") == app.js("document.querySelector('#aisText2').value"), "3つ目の窓の文章がコピーされていない")
        # Excelで書き出す：依頼文のシートと、1行1公館の公館データのシート（5つの窓の全部）
        with app.page.expect_download() as dl:
            app.page.click("#aisXlsx")
        import openpyxl
        ok(dl.value.suggested_filename.endswith(".xlsx"), "Excelのファイル名")
        xp = os.path.join(tempfile.mkdtemp(prefix="geppou_xlsx_"), "summary.xlsx")
        dl.value.save_as(xp)
        wb = openpyxl.load_workbook(xp)
        eq(wb.sheetnames, ["依頼文", "公館データ"], "Excelのシート")
        guide = "\n".join(str(r[0].value or "") for r in wb["依頼文"].iter_rows())
        ok("管理番号：AI-" in guide and "医務官月報の集計データ" in guide and "公館ごとに" in guide, "依頼文のシートの中身")
        data = [[c.value for c in r] for r in wb["公館データ"].iter_rows()]
        eq(data[0], ["組", "公館", "地域", "AIに渡す内容"], "公館データの見出し")
        eq(sorted(r[1] for r in data[1:]), sorted(posts), "公館データに全公館（1行1公館）")
        ok(all("受診者数" in (r[3] or "") for r in data[1:]), "各公館の内容")
        # 「大量のテキストの自動分類」用：原文（text_id・text、1行1公館）とラベル定義（label_id・label）の2ファイル、コンテキスト情報
        dls = []
        app.page.on("download", dls.append)
        app.page.click("#aisLabel")
        for _ in range(100):
            if len(dls) >= 2: break
            app.page.wait_for_timeout(100)
        eq(len(dls), 2, "自動分類アプリ用のファイルの数")
        got = {}
        for d in dls:
            xp2 = os.path.join(tempfile.mkdtemp(prefix="geppou_lbl_"), d.suggested_filename); d.save_as(xp2)
            got[d.suggested_filename] = [[c.value for c in r] for r in openpyxl.load_workbook(xp2).worksheets[0].iter_rows()]
        src = next(v for k, v in got.items() if k.endswith("_原文.xlsx")); lab = next(v for k, v in got.items() if k.endswith("_ラベル定義.xlsx"))
        eq(src[0], ["text_id", "text"], "原文データの見出し")
        eq(sorted(r[0] for r in src[1:]), sorted(posts), "原文データに全公館（text_id は公館名、重なりなし）")
        ok(all(r[1].startswith(f"【{r[0]}】") and "受診者数" in r[1] for r in src[1:]), "原文データの text")
        eq(lab[0], ["label_id", "label"], "ラベル定義の見出し")
        ok(len(lab) > 10 and len({r[0] for r in lab[1:]}) == len(lab) - 1 and all(r[1] for r in lab[1:]), "ラベル定義の中身（label_id が一意）")
        ctx = app.page.input_value("#aisLabelCtx")
        ok(app.js("!document.querySelector('#aisLabelBox').hidden") and "管理番号：AI-" in ctx and "text_id" in ctx, f"コンテキスト情報: {ctx[:120]}")
        # CSVで書き出す：はじめに依頼の行、続いて1行1公館
        with app.page.expect_download() as dl2:
            app.page.click("#aisCsv")
        import csv
        rows = list(csv.reader(io.StringIO(open(dl2.value.path(), encoding="utf-8-sig").read())))
        eq(rows[0], ["区分", "組", "公館", "地域", "内容"], "CSVの見出し")
        ok(rows[1][0] == "依頼" and "管理番号" in rows[1][4], "CSVの依頼の行")
        eq(sorted(r[2] for r in rows if r[0] == "公館データ"), sorted(posts), "CSVに全公館（1行1公館）")
        app.page.click('[data-aissplit="1"]')
        eq(app.js("document.querySelectorAll('#aisParts textarea').length"), 1, "分割しないに戻す")
    finally:
        app.close()


@test("取り込み：壊れたファイル・空のファイルは、日本語の理由を付けて失敗にする（止まらない）")
def t_bad_files(browser, base):
    app = App(browser, base)
    try:
        folder = tempfile.mkdtemp(prefix="geppou_bad_")
        open(os.path.join(folder, "空_202607.pdf"), "wb").close()
        open(os.path.join(folder, "壊れた_202607.pdf"), "wb").write(b"%PDF-1.4 broken")
        open(os.path.join(folder, "偽_202607.pdf"), "wb").write(b"PK\x03\x04garbage")
        app.tab("import")
        app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [os.path.join(folder, f) for f in sorted(os.listdir(folder))])
        app.page.click("#start")
        app.page.wait_for_function("!importBusy && drafts.length === 3", timeout=60000)
        w = app.js("drafts.map(d => d.warnings.join(' '))")
        ok(all("読み込み失敗" in x for x in w), f"失敗の印: {w}")
        ok(not any(re.search(r"[A-Za-z]{6,}", x.replace("PDF", "")) for x in w), f"英語のエラーが残っている: {w}")
        ok(any("空です" in x for x in w), "空のファイルの理由")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("不具合報告：宛先・件名・本文（画面・版・エラーの記録）の下書きを作り、月報の内容・氏名を入れない")
def t_bug_report(app):
    ok(app.page.locator("#bugBtn").count() == 1, "不具合報告のボタンがない")
    body = app.js("bugReportText()")
    for w in ["・画面（タブ）：", "・したこと：", "版：", "ブラウザ：", "エラーの記録"]:
        ok(w in body, f"本文に「{w}」がない")
    names = {o for _, o, *_ in fixtures.REPORTS.values()} | {n for _, n, _ in fixtures.ROSTER if n}
    ok(not any(nm in body or nm.replace(" ", "") in body for nm in names), "本文に氏名が入っている")
    # 宛先は公開ページに書かない（設定で入れた宛先をこのPCに覚える）
    eq(app.js("BUG_TO()"), "", "宛先の初期値")
    ok("@" not in app.page.get_attribute("#bugBtn", "title"), "ボタンの説明にメールアドレス")
    app.js("(savePref('bugTo', 'kakuu@example.jp'), 0)")
    eq(app.js("BUG_TO()"), "kakuu@example.jp", "設定した宛先")
    app.js("(savePref('bugTo', ''), 0)")


@test("使い方（チュートリアル）：同期→フォルダ→ドラッグ＆ドロップ→保存の順に説明し、画面の場所を光らせる")
def t_tutorial(app):
    app.tab("settings"); app.page.click("#setTut")
    ok(app.js("document.querySelector('#tut').open"), "使い方が開かない")
    titles = []
    for k in range(6):
        titles.append(app.page.inner_text("#tutBody h3"))
        app.page.click("#tutNext")
    ok("同期" in titles[0] and "エクスプローラ" in titles[1] and "ドラッグ" in titles[3] and "保存" in titles[4], f"手順の順番: {titles}")
    ok(not app.js("document.querySelector('#tut').open"), "おわりで閉じない")
    body = app.js("TUT_STEPS.map(s => s.html).join(' ')")
    ok(fixtures.PASSWORD not in body and "iims" not in body.lower() and "http" not in body, "公開のページに組織内の情報（パスワード・サーバー名・アドレス）が入っている")
    app.tab("settings"); app.page.click("#setTut"); app.page.click('[data-tut="3"]'); app.page.click("#tutShow")
    ok(app.js("page") == "import" and app.js("document.querySelector('#drop').classList.contains('tut-hl')"), "ドラッグの場所が光らない")
    app.page.click("#tutBack")
    ok(app.js("document.querySelector('#tut').open") and "4 / 6" in app.page.inner_text("#tutStepNo"), "使い方に戻れない")
    app.page.click("#tutClose")


@test("AI分析：AIに渡す文章をExcel（依頼と本文・表ごとのシート）で保存できる")
def t_ai_xlsx(app):
    app.js("refreshMonths('2026-08')")
    app.tab("ai")
    app.page.click('[data-aiper="12"]')
    ok(app.page.is_disabled("#aiXlsx"), "確認前にExcelで保存できる")
    app.page.check("#aiOk")
    with app.page.expect_download() as dl:
        app.page.click("#aiXlsx")
    ok(dl.value.suggested_filename.endswith(".xlsx"), "ファイル名")
    import openpyxl
    xp = os.path.join(tempfile.mkdtemp(prefix="geppou_aix_"), "ai.xlsx")
    dl.value.save_as(xp)
    wb = openpyxl.load_workbook(xp)
    ok(wb.sheetnames[0] == "依頼と本文" and len(wb.sheetnames) >= 3, f"シート: {wb.sheetnames}")
    body = "\n".join(str(r[0].value or "") for r in wb["依頼と本文"].iter_rows())
    ok("管理番号：AI-" in body and "医務官月報の集計データ" in body, "依頼と本文の中身")
    sh = wb[wb.sheetnames[1]]
    ok(sh.max_row >= 2 and sh.max_column >= 2, "表のシートに行と列がある")
    with app.page.expect_download() as dl2:
        app.page.click("#aiCsv")
    import csv
    crow = list(csv.reader(io.StringIO(open(dl2.value.path(), encoding="utf-8-sig").read())))
    ok(any("管理番号：AI-" in r[0] for r in crow if r) and any(len(r) >= 3 for r in crow), "AI分析のCSV（文の行と表の行）")
    names = {o for _, o, *_ in fixtures.REPORTS.values()}
    allv = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value is not None)
    ok(not any(nm in allv or nm.replace(" ", "") in allv for nm in names), "Excelに氏名が入っている")


@test("PDFレポート：作成中に「作成を中止」で止められる")
def t_pdf_stop(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        with app.ctx.expect_page() as pi:
            app.js("window.open('/geppou/?pdfjob=1&m=2026-08&span=0&regs=&posts=&ains=&demo=1', '_blank'); 0")
        pg = pi.value
        pg.wait_for_load_state()
        pg.wait_for_function("!!document.querySelector('#jobst') && /ページを画像にしています/.test(document.querySelector('#jobst').textContent)", timeout=90000)
        pg.click("#jobStop")
        pg.wait_for_function("/中止しました/.test(document.querySelector('#jobcard').textContent)", timeout=30000)
        ok("中止" in pg.title(), "タブの名前")
    finally:
        app.close()


@test("PDFレポート：作ったレポートは別のタブで確かめられ、パスワードなしで保存。Wordでも作れる")
def t_pdf_preview(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        with app.ctx.expect_page() as pi:
            app.js("window.open('/geppou/?pdfjob=1&m=2026-08&span=1&regs=&posts=&ains=&secs=overview,visits,diseases,evac&demo=1', '_blank'); 0")
        pg = pi.value
        pg.wait_for_load_state()
        pg.wait_for_function("document.querySelectorAll('.jobpage img').length > 0", timeout=120000)
        ok(pg.evaluate("[...document.querySelectorAll('.jobpage img')].every(i => i.complete && i.naturalWidth > 0)"), "ページの画像が表示されない")
        ok(pg.locator("iframe.jobpdf").count() == 0, "パスワードを聞くビューアを開いている")
        ok(pg.locator(".joblink").count() >= 1 and pg.locator("#jobjump option").count() >= 2, "目次のリンク・ページへの移動")
        href = pg.get_attribute("#jobdl", "href")
        data = pg.evaluate("async (u) => { const b = new Uint8Array(await (await fetch(u)).arrayBuffer()); return new TextDecoder('latin1').decode(b); }", href)
        ok(data.startswith("%PDF") and "/Encrypt" not in data, "保存するPDFにパスワードが付いている")
        ok(pg.locator("#jobword").count() == 1, "PDFのタブに「Wordでも保存」がない")
        # Word で作るタブ（fmt=docx）
        with app.ctx.expect_page() as pi2:
            app.js("window.open('/geppou/?pdfjob=1&fmt=docx&m=2026-08&span=1&regs=&posts=&ains=&secs=overview,visits,diseases,evac&demo=1', '_blank'); 0")
        pg2 = pi2.value
        pg2.wait_for_load_state()
        pg2.wait_for_selector("#jobdocx", timeout=120000)
        ok(pg2.get_attribute("#jobdocx", "download").endswith(".docx"), "Wordのファイル名")
        head = pg2.evaluate("async (u) => { const b = new Uint8Array(await (await fetch(u)).arrayBuffer()); return String.fromCharCode(b[0], b[1]) + ':' + b.length; }", pg2.get_attribute("#jobdocx", "href"))
        ok(head.startswith("PK:"), f"Word（.docx）ができていない: {head}")
        # 目次の行から章へ飛べる（目次の行＝ブックマークへのリンク、章の見出し＝ブックマーク）
        lk = pg2.evaluate("""async (u) => { const z = await JSZip.loadAsync(await (await fetch(u)).arrayBuffer()); const x = await z.file('word/document.xml').async('string');
          return { links: [...x.matchAll(/<w:hyperlink w:anchor="([^"]+)"/g)].map(m => m[1]), marks: [...x.matchAll(/<w:bookmarkStart w:id="\\d+" w:name="([^"]+)"/g)].map(m => m[1]) }; }""", pg2.get_attribute("#jobdocx", "href"))
        ok(len(lk["links"]) >= 2 and all(a in lk["marks"] for a in lk["links"]), f"Wordの目次から章へ飛べない: {lk}")
        ok(any(a.startswith("_Toc_s") for a in lk["links"]), f"Wordの目次に章の中の見出しがない: {lk}")
        ok(pg2.locator("#jobpdf").count() == 1, "Wordのタブに「PDFでも保存」がない")
        # 「保存」は、保存先を選ぶ画面を出さずにダウンロード（ダウンロードフォルダ）に入れる
        pg2.evaluate("(() => { window.showSaveFilePicker = async () => { window._picker = true; throw new DOMException('x', 'AbortError'); }; return 0; })()")
        with pg2.expect_download() as dlw:
            pg2.click("#jobdocx")
        ok(dlw.value.suggested_filename.endswith(".docx") and not pg2.evaluate("!!window._picker"), "Wordの保存がダウンロードにならない")
        with pg.expect_download() as dlp:
            pg.click("#jobdl")
        ok(dlp.value.suggested_filename.endswith(".pdf"), "PDFの保存がダウンロードにならない")
        # 作った Word はそのタブで表示され、印刷も選べる
        ok(pg2.locator("#jobwprint").count() == 1, "Wordのタブに印刷がない")
        pg2.wait_for_function("(() => { const f = document.querySelector('#jobdocview'); return f && f.contentDocument && f.contentDocument.querySelector('h1'); })()", timeout=20000)
        ok(pg2.evaluate("document.querySelector('#jobdocview').contentDocument.body.textContent.includes('統合レポート')"), "Wordの中身が表示されない")
        # 表示した Word にも目次の行（章へのリンク）が出て、押すとその章まで動く
        toc = pg2.evaluate("(() => { const d = document.querySelector('#jobdocview').contentDocument; const as = [...d.querySelectorAll('.TocLine a, .TocLine2 a')]; return { n: as.length, text: as.map(a => a.textContent).join('|'), ok: as.every(a => d.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))) }; })()")
        ok(toc["n"] >= 2 and toc["ok"] and all(toc["text"].split("|")), f"表示したWordに目次がない: {toc}")
        y0 = pg2.evaluate("scrollY"); pg2.evaluate("document.querySelector('#jobdocview').contentDocument.querySelectorAll('.TocLine a')[1].click()"); pg2.wait_for_timeout(900)
        ok(pg2.evaluate("scrollY") > y0 + 100, "目次の行を押しても章へ動かない")
        ok(pg2.evaluate("document.querySelector('#jobdocview').getBoundingClientRect().height") > 600, "Wordの表示が小さい")
        # 作成ボタンは PDF と Word を同列に（どちらも主ボタン）
        app.tab("report")
        ok(app.js("['mk', 'mkWord'].every(id => document.getElementById(id).classList.contains('primary'))"), "PDFとWordのボタンが同列になっていない")
    finally:
        app.close()


@test("PDFレポート：作成したPDFを、このブラウザに新しい順に20件まで残す（開く・保存・削除）")
def t_pdf_store(app):
    r = app.js("""async () => {
        for (let i = 0; i < 22; i++) await pdfStoreAdd(new Blob(['%PDF-' + i], { type: 'application/pdf' }), `テスト${i}.pdf`, 'テスト');
        const list = await pdfStoreList();
        const first = await pdfStoreGet(list[0].id), gone = await idb.get('pdf:' + 'nonexistent');
        return { n: list.length, newest: list[0].name, oldest: list[list.length - 1].name, text: await first.text(), gone: gone === undefined };
    }""")
    eq(r["n"], 20, "20件まで")
    eq([r["newest"], r["oldest"]], ["テスト21.pdf", "テスト2.pdf"], "新しい順・古いものから消える")
    eq(r["text"], "%PDF-21", "中身が残る")
    app.tab("report")
    app.page.wait_for_function("document.querySelectorAll('[data-pdfopen]').length === 20")
    app.page.click('[data-pdfdel]')
    app.answer(True)
    app.page.wait_for_function("document.querySelectorAll('[data-pdfopen]').length === 19")
    # 確認はブラウザの上ではなく、押した場所のそばに出る
    b = app.page.locator("[data-pdfdel]").nth(3); bb = b.bounding_box(); b.click()
    app.page.wait_for_selector(".askpop"); pb = app.page.locator(".askpop").bounding_box()
    ok(abs((pb["y"]) - (bb["y"] + bb["height"])) < 120 or abs(pb["y"] + pb["height"] - bb["y"]) < 120, f"確認が押した場所のそばに出ない: {bb} {pb}")
    app.page.keyboard.press("Escape"); app.page.wait_for_selector(".askpop", state="detached")
    eq(app.js("document.querySelectorAll('[data-pdfopen]').length"), 19, "キャンセルしたのに削除した")
    # まとめて削除：選んだものだけ／すべて選ぶ
    ok(app.js("document.querySelector('#pdfDelSel').disabled"), "選ぶ前から削除のボタンが押せる")
    app.page.locator("[data-pdfsel]").nth(0).check(); app.page.locator("[data-pdfsel]").nth(2).check()
    ok("2件" in app.page.inner_text("#pdfDelSel"), "選んだ件数")
    app.page.click("#pdfDelSel"); ok("2件" in app.answer(True), "確認の件数")
    app.page.wait_for_function("document.querySelectorAll('[data-pdfopen]').length === 17")
    app.page.check("#pdfAll"); app.page.click("#pdfDelSel"); app.answer(True)
    app.page.wait_for_function("document.querySelectorAll('[data-pdfopen]').length === 0")
    app.js("pdfStoreList().then(l => pdfStoreDel(l.map(x => x.id)))")


@test("PDFレポート：統計（保存した検定・推定・自由集計）は最近の20件、AIの回答は保存したすべてから常に選べ、選んだものだけ入る")
def t_report_notes10(app):
    app.js("""(() => { window._keepNotes = [state.statNotes, state.aiNotes];
        state.statNotes = Array.from({length: 12}, (_, i) => ({ id: 'S' + i, at: new Date(2026, 7, 1 + i).toISOString(), month: '2026-08', title: '検定' + i, text: ['結果' + i], head: null, rows: [] }));
        state.aiNotes = Array.from({length: 12}, (_, i) => ({ id: 'N' + i, at: new Date(2026, 7, 1 + i).toISOString(), month: '2026-08', title: '回答' + i, scope: '全世界', text: 'AIの回答' + i }));
        return 0; })()""")
    app.js("refreshMonths('2026-08')")
    app.tab("report")
    app.js("document.querySelectorAll('[data-rsec]').forEach(c => { if (['stats', 'ai'].includes(c.dataset.rsec) && !c.checked) c.click(); })")
    eq(app.js("document.querySelectorAll('[data-rsn]').length"), 12, "統計の結果は最近の20件まで（12件なら全部）")
    eq(app.js("document.querySelectorAll('[data-rai]').length"), 12, "AIの回答は保存したものすべて")
    # 「AI分析の結果」の章のチェックは出さない。AIの回答を選ぶと章に入り、すべて外すと章も外れる
    ok(not app.page.is_visible('label:has([data-rsec="ai"])'), "AI分析の結果のチェックが出ている")
    ok(app.page.is_visible("#raiPick") and app.page.locator("[data-rai]").count() == 12, "AIの回答が選べない")
    app.js("document.querySelectorAll('[data-rai]:checked').forEach(c => c.click())")
    ok(not app.page.is_checked('[data-rsec="ai"]'), "AIの回答をすべて外してもAI分析の章が残る")
    app.page.check('[data-rai="N3"]')
    ok(app.page.is_checked('[data-rsec="ai"]'), "AIの回答を選んでもAI分析の章に入らない")
    eq(app.js("document.querySelector('[data-rsn]').dataset.rsn"), "S0", "新しい順（最初に保存した順のまま並ぶ）")
    text = app.js("""async () => (await reportBlocks('2026-08', new Set(['stats', 'ai']), {label: '', scope: '', stats: ['infer'], statNotes: ['S3'], aiNotes: ['N5']})).map(e => e.textContent).join('\\n')""")
    ok("検定3" in text and "検定4" not in text, "選んだ統計の結果だけが入る")
    ok("回答5" in text and "回答6" not in text, "選んだAIの回答だけが入る")
    app.js("state.statNotes = _keepNotes[0]; state.aiNotes = _keepNotes[1]; 0")


@test("国名の一覧は50音順（漢字の国名も読みで並ぶ）")
def t_gojuon(app):
    names = app.js("ALL_PLACES")
    for a, b in [("ウルグアイ", "英国"), ("英国", "エクアドル"), ("カメルーン", "韓国"), ("韓国", "ガンビア"), ("ケニア", "広州総領事館"), ("中央アフリカ", "中国"),
                 ("ボリビア", "香港総領事館"), ("香港総領事館", "ホンジュラス"), ("ミクロネシア", "南アフリカ共和国"), ("パングラデシュ".replace("パ", "バ"), "東ティモール")]:
        ok(names.index(a) < names.index(b), f"{a} が {b} より前にない")
    opts = app.js("(() => { const d = document.createElement('div'); d.innerHTML = postDatalist(); return [...d.querySelectorAll('option')].map(o => o.value); })()")
    eq(opts, [x for x in names if x != "日本"], "公館の候補も50音順の1つの一覧")


@test("AI分析：対象の地域は北米と中南米を分ける")
def t_ai_regions(app):
    app.js("refreshMonths('2026-08')")
    app.js("(savePref('aiPromptAll', true), 0)")   # 説明資料の群は「ほかの分析項目」の中
    app.tab("ai")
    regs = app.js("[...document.querySelectorAll('[data-aireg]')].map(b => b.textContent)")
    ok("北米" in regs and "中南米" in regs and not any("米州" in r for r in regs), f"地域のボタン: {regs}")
    ok("アジア" in regs and "大洋州" in regs and "アジア・大洋州" not in regs, f"アジアと大洋州: {regs}")
    eq(app.js("['オーストラリア', 'フィジー', 'パプアニューギニア', 'フィリピン', 'インド', '東ティモール'].map(aiRegionOf)"), ["大洋州", "大洋州", "大洋州", "アジア", "アジア", "アジア"], "アジアと大洋州の公館")
    eq(app.js("normScope({regions: ['アジア・大洋州'], posts: []}).regions"), ["アジア", "大洋州"], "以前の「アジア・大洋州」の選択")
    # 説明資料のボタン（財務省・人事課）：押すと依頼文が入る
    for k, w in [("mof", "財務省"), ("jinji", "人事課")]:
        app.page.click(f'[data-pk="{k}"]')
        ok(w in app.page.input_value("#aiText") and "数値は集計にあるものだけ" in app.page.input_value("#aiText"), f"{w}向けの依頼文が入らない")
    # 地域のボタンで、その地域の国が下の欄でまとめて選ばれる／外れる。「選択中」の札は出さない
    on = "[...document.querySelectorAll('[data-aipost].on')].map(b => b.dataset.aipost).sort()"
    app.page.click('[data-aireg="アフリカ"]')
    eq(app.js(on), ["ウガンダ", "ケニア"], "アフリカを押すとアフリカの国が選ばれる")
    ok(app.js("document.querySelector('[data-aireg=\"アフリカ\"]').classList.contains('on')"), "地域のボタンが選択の表示にならない")
    eq(app.js("document.querySelectorAll('[data-unreg], [data-unpost], #aiSel').length"), 0, "「選択中」の表示が残っている")
    app.page.click('[data-aipost="ケニア"]')
    eq(app.js(on), ["ウガンダ"], "国を個別に外す")
    ok(app.js("document.querySelector('[data-aireg=\"アフリカ\"]').classList.contains('part')"), "一部だけ選ばれている地域の表示")
    ok("ウガンダ" in app.page.input_value("#aiText") and "ケニア" not in app.page.input_value("#aiText").split("## ")[0], "選んだ国で集計")
    app.page.click('[data-aireg="アフリカ"]')
    eq(app.js(on), ["ウガンダ", "ケニア"], "一部のときに地域を押すと全部選ぶ")
    app.page.click('[data-aireg="アフリカ"]')
    eq(app.js(on), [], "もう一度押すとまとめて外れる")
    # 全世界：すべての国が選ばれ、もう一度押すとすべて外れる
    app.page.click('[data-aireg=""]')
    eq(app.js(on), ["ウガンダ", "ケニア", "タイ", "フィリピン"], "全世界ですべての国を選ぶ")
    ok(app.js("document.querySelector('[data-aireg=\"\"]').classList.contains('on')") and "全世界" in app.page.inner_text("#aiPostSel"), "全世界の表示")
    ok("・全世界・" in app.page.input_value("#aiText"), "全世界で集計")
    app.page.click('[data-aireg=""]')
    eq(app.js(on), [], "全世界をもう一度押すとすべて外れる")
    eq(app.js("['ホンジュラス', 'ペルー', 'メキシコ'].map(aiRegionOf)"), ["中南米", "中南米", "中南米"], "中南米の公館")
    eq(app.js("D.posts.filter(p => p.iso3 === 'USA' || p.iso3 === 'CAN').every(p => aiRegionOf(p.name) === '北米')"), True, "北米の公館")
    eq(app.js("normScope({regions: ['米州'], posts: []}).regions"), ["北米", "中南米"], "以前の「米州」の選択")
    t = app.js("(() => { state.reports['2026-08|ペルー'] = {month: '2026-08', post: 'ペルー', region: '米州', total: 7, staff: 4, family: 2, other: 1, diseases: [], hei: ''}; "
               "const t = aiText('2026-08', new Set(['visits']), {regions: ['中南米'], posts: []}); delete state.reports['2026-08|ペルー']; return t; })()")
    ok("中南米" in t and "7" in t and "ケニア" not in t, f"中南米だけの集計: {t[:200]}")


@test("PDFレポート：パスワードなしで開ける")
def t_pdf(app):
    from pypdf import PdfReader
    b64 = app.js("""async () => {
        const blob = await buildReportPdf('2026-08', new Set(REPORT_SECTIONS.map(s => s[0])));
        const u8 = new Uint8Array(await blob.arrayBuffer()); let s = '';
        for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
        return btoa(s); }""")
    r = PdfReader(io.BytesIO(base64.b64decode(b64)))
    ok(not r.is_encrypted, "レポートのPDFにパスワードが付いている")
    ok(len(r.pages) >= 3, f"ページ数が少ない: {len(r.pages)}")
    ok("統合レポート" in (r.metadata.title or ""), f"PDFの題名: {r.metadata.title}")


@test("Wordレポート：.docx で作れる（見出し・表・図・表紙。パスワードなし）")
def t_docx(app):
    import docx as pydocx
    b64 = app.js("""async () => {
        const blob = await buildReportDocx('2026-07', new Set(REPORT_SECTIONS.map(s => s[0])));
        const u8 = new Uint8Array(await blob.arrayBuffer()); let s = '';
        for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
        return btoa(s); }""")
    raw = base64.b64decode(b64)
    ok(raw[:2] == b"PK", "docx（ZIP）になっていない（暗号化されている？）")
    d = pydocx.Document(io.BytesIO(raw))
    heads = [p.text for p in d.paragraphs if p.style.name.startswith("heading") or p.style.name.startswith("Heading")]
    ok("目次" in heads and any("緊急移送" in h for h in heads) and any("受診者数" in h for h in heads), f"見出し: {heads[:20]}")
    texts = "\n".join(p.text for p in d.paragraphs)
    ok("医務官月報 統合レポート" in texts and "2026年7月分" in texts, "表紙がない")
    ok(len(d.tables) >= 3, f"表が少ない: {len(d.tables)}")
    cells = "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
    ok("ケニア" in cells and "丙表の記載" in cells and "緊急移送" in cells, "表の中身（公館・緊急移送の丙表の記載）がない")
    ok(len(d.inline_shapes) >= 2, f"図が少ない: {len(d.inline_shapes)}")
    ok(app.js("reportFileName('2026-07', 1, [], [], ['evac']).replace(/\\.pdf$/, '.docx')") == "医務官月報_緊急移送症例_2026年7月_全世界.docx", "Wordのファイル名")
    # 作成したレポートの一覧に Word も残り、「開く」でブラウザで読める
    r = app.js("""async (b64) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        await pdfStoreDel((await pdfStoreList()).map(x => x.id));
        await pdfStoreAdd(new Blob([u8]), 'テスト.docx', 'テスト');
        const list = await pdfStoreList(), blob = await pdfStoreGet(list[0].id);
        const html = await docxPreviewHtml(blob, 'テスト.docx');
        await pdfStoreDel(list.map(x => x.id));
        return { type: blob.type, html };
    }""", b64)
    ok(r["type"].endswith("wordprocessingml.document"), f"Wordの種類で残っていない: {r['type']}")
    ok("<h1>" in r["html"] and "<table>" in r["html"] and "<img src=\"data:image" in r["html"] and "医務官月報 統合レポート" in r["html"], "Wordの表示（見出し・表・図）")


@test("PDFレポート：10MB 未満に収める（上限を小さくすると画質を下げて収める）")
def t_pdf_size(app):
    r = app.js("""async () => { const all = new Set(REPORT_SECTIONS.map(s => s[0]));
        const a = await buildReportPdf('2026-08', all, null, {span: 0, sumLines: 15});
        const b = await buildReportPdf('2026-08', all, null, {span: 0, sumLines: 15, maxBytes: 800 * 1024});
        return [a.size, b.size]; }""")
    ok(r[0] < 10 * 1048576, f"10MB を超えた: {r[0]}")
    ok(r[1] < 800 * 1024 and r[1] < r[0], f"上限 800KB に収まらない: {r[1]}")   # 統計の項目が増えてページが増えたため、上限を 800KB に


@test("PDFレポート：疫学・公衆衛生・産業保健の分析（注目する疾患群・広がり・受診率・産業保健・内訳・予防接種）と、精神・行動を公館別に載せない")
def t_pdf_epi(app):
    t = app.js("""async () => {
        const r = getReport('2026-08', 'ケニア'), keep = r.diseases, keepHc = state.headcount;
        r.diseases = keep.concat([{ name: '足白癬', count: 3 }, { name: '手湿疹', count: 2 }, { name: '前腕骨折', count: 1 }, { name: '高血圧症', count: 4 },
            { name: 'インフルエンザ予防接種', count: 5 }, { name: 'うつ病', count: 9 }]);
        state.headcount = { 'ケニア': { staff: 20, family: 10 } };
        clearCaches();
        try {
            const bl = await statsBlocks('2026-08', 1, ['watch', 'spread', 'rate', 'occ', 'subcat', 'zcat']);
            const text = bl.map(e => e.textContent).join('\\n'), imgs = bl.filter(e => e.querySelector('img')).length;
            PRIV_MENTAL = true; const priv = ruleSummary('2026-08', 'ケニア', 10); PRIV_MENTAL = false;
            const open = ruleSummary('2026-08', 'ケニア', 10);
            return { text, imgs, priv, open };
        } finally { r.diseases = keep; state.headcount = keepHc; clearCaches(); } }""")
    for w in ["注目する疾患群の推移", "生活習慣病", "感染症の地理的な広がり", "受診率（在籍人数あたり）", "産業保健の指標", "疾病分類の中の内訳", "皮膚の感染", "予防接種・健診の内訳", "インフルエンザ"]:
        ok(w in t["text"], f"「{w}」がない")
    ok("部位のシェーマ" not in t["text"], "シェーマは載せない")
    ok("うつ" in t["open"] and "うつ" not in t["priv"], "精神・行動の病名を公館別に載せない設定が効かない")
    # 画面：新しい目的と、精神・行動の設定
    app.tab("report")
    for k in ["epi", "occ", "special"]:
        ok(app.page.locator(f'[data-rpur="{k}"]').count() == 1, f"目的「{k}」がない")
    ok(app.page.is_checked("#rpriv"), "精神・行動を公館別に載せない設定は、はじめから選んでおく")
    app.js("document.querySelectorAll('.purmore').forEach(d => d.open = true)")   # 「ほかの目的」を開く
    app.page.check('[data-rpur="occ"]')
    stats = app.js("[...document.querySelectorAll('[data-rstat]:checked')].map(c => c.dataset.rstat)")
    ok({"occ", "rate", "zcat"} <= set(stats), f"産業保健の目的で統計が選ばれない: {stats}")
    app.page.uncheck('[data-rpur="occ"]')


@test("配置表（Excel）：表題の下に見出しがある様式。番号の列・広/産/メの印の列・発令年月日・結合セルの2人目・看護師の欄で終わり・定員")
def t_roster_excel_numbered(app):
    r = app.js("""() => {
        const D = (y, m, d) => new Date(y, m - 1, d);
        const rows = [
            ['医務官等配置表'], [], ['令和3年1月1日現在 在外公館定員5公館6名'], ['(退避1公館1名，空席1名1公館)'], [],
            ['', '駐在公館名', '広', '産', '氏　　名', 'ふりがな', '発令年月日', '専　門'],
            [1, 'インド', '', '産', '架空　一郎', 'かくう　いちろう', D(2019, 7, 1), '内科'],
            [2, 'タイ', '広', '', '見本　花子', 'みほん　はなこ', D(2020, 7, 27), '外科'],
            [3, '', 'メ', '産', '例示　次郎', 'れいじ　じろう', D(2019, 11, 25), '精神科'],
            [4, 'カラチ総', '', '', '', '', '', ''],
            [5, '南アフリカ共和国', '広', '', '試案　三郎', 'しあん　さぶろう', D(2020, 1, 1), '外科'],
            [6, '', '', '', '', '', '', ''],
            [7, 'リビア', '', '', '退避中', '', '', ''],
            ['看護師'], [1, 'インドネシア', '', '', '仮名　四郎', 'かめい　しろう', D(2020, 1, 1), '看護学'],
            ['本　省'], [1, '福利厚生室(医師)', '', '産', '素案　五郎', 'そあん　ごろう', D(2020, 1, 1), '内科'],
        ];
        const out = parseRosterRows(rows);
        return { month: out.sheetMonth, cap: out.capacity, rows: out.map(x => ({ post: x.post, officer: x.officer, note: x.note, staffed: x.staffed,
            offs: (x.officers || []).map(o => [o.name, !!o.mental, o.date, o.speciality]) })) };
    }""")
    eq(r["month"], "2021-01", "表題の年月（令和3年1月1日現在）")
    eq(r["cap"], {"posts": 5, "slots": 6}, "定員")
    posts = [x["post"] for x in r["rows"]]
    eq(posts, ["インド", "タイ", "カラチ総領事館", "南アフリカ共和国", "リビア"], "医務官の欄だけ（看護師・本省の欄は入れない）")
    by = {x["post"]: x for x in r["rows"]}
    eq(by["インド"]["offs"], [["架空 一郎", False, "2019-07-01", "内科"]], "氏名・発令年月日・専門")
    eq([o[:2] for o in by["タイ"]["offs"]], [["見本 花子", False], ["例示 次郎", True]], "公館の欄が空の行は、上の公館の2人目（メ＝メンタル）")
    eq(by["タイ"]["officer"], "見本 花子", "医務官は身体の医務官")
    ok(by["カラチ総領事館"]["note"] == "空席" and not by["カラチ総領事館"]["staffed"], "名前のない公館は空席")
    eq([o[0] for o in by["南アフリカ共和国"]["offs"]], ["試案 三郎", ""], "2人目の欄が空（メンタルの空席）")
    ok(by["リビア"]["note"].startswith("退避") and not by["リビア"]["staffed"], "退避中")


@test("配置表：月の途中の更新は日付で保存（同じ月に複数）。その月には最後の日付の配置表を使い、前の配置表にだけいた医務官は離任")
def t_roster_by_date(app):
    r = app.js("""async () => {
        const keep = state.rosters;
        state.rosters = { ...keep,
            '2030-05': [{ post: 'ケニア', officer: '架空 一郎', kana: '', note: '', staffed: true }],
            '2030-05-20': [{ post: 'ケニア', officer: '見本 花子', kana: '', note: '', staffed: true }] };
        clearCaches();
        try {
            const ro = rosterFor('2030-05'), sets = officerSets();
            const tr = transfers().filter(x => x.month === '2030-05' && x.post === 'ケニア');
            return { officer: ro[0].officer, months: months().filter(m => m.startsWith('2030')), label: fmtRosterKey('2030-05-20'),
                gone: (sets.gone['2030-05'] || {})['ケニア'] || [], tr: tr.map(x => [x.before, x.after]) };
        } finally { state.rosters = keep; clearCaches(); } }""")
    eq(r["officer"], "見本 花子", "同じ月に複数あるときは最後の日付の配置表")
    eq(r["months"], ["2030-05"], "日付の配置表も月として数える")
    eq(r["label"], "2030年5月20日", "日付の表示")
    ok("架空 一郎" in r["gone"], "前の配置表にだけいた医務官を離任に")
    # 画面：日を入れて保存すると日付で保存される
    app.tab("import")
    app.js("""rosterDrafts = [{ name: 'テスト.xlsx', path: 'テスト.xlsx', rows: [{ post: 'ケニア', officer: '架空 一郎', kana: '', note: '', staffed: true }], month: '2030-06', day: 15, monthFrom: 'ファイル名' }]; renderRosterDrafts();""")
    ok(app.page.locator('[data-rday="0"]').input_value() == "15", "日の欄")
    app.page.click('[data-rsave="0"]')
    app.page.wait_for_function("!!state.rosters['2030-06-15']")
    ok(app.page.locator(".rosterlist").count() == 1, "保存した配置表の一覧がスクロールの枠に入っていない")
    app.js("delete state.rosters['2030-06-15']; saveState(); renderRosterDrafts()")


@test("日替わりチェック（循環器内科）の指摘への対応：1公館ではこころの不調を示さない・心血管疾患の群・循環器の分類・1公館の見出し")
def t_daily_cardio(app):
    r = app.js("""async () => {
        const t1 = (await withRegions([], () => statsBlocks('2026-08', 0, ['watch', 'occ', 'subcat', 'trend']), ['ケニア'])).map(e => e.textContent).join('\\n');
        const ai = aiSeries('2026-08', new Set(['watch', 'occ']), { regions: [], posts: ['ケニア'] }, 0) + aiText('2026-08', new Set(['watch', 'occ']), { regions: [], posts: ['ケニア'] });
        const cls = ['洞性頻脈', '徐脈', '心膜炎', 'WPW症候群', '動悸', '失神'].map(n => shortCat(classify(n)));
        return { t1, ai, cls, cvd: WATCH_GROUPS.some(([t]) => t === '心血管・脳血管疾患'), cvdHit: CVD_RE.test('急性心筋梗塞') && CVD_RE.test('脳梗塞') };
    }""")
    ok("公館が少ないため示さない" in r["t1"] and "精神・行動（" not in r["t1"], "1公館でこころの不調・精神の内訳が出る")
    ok("指標（ケニアの月ごとの値）" in r["t1"] or "3か月以上" in r["t1"], "1公館の見出し")
    ok("公館が少ないため示さない" in r["ai"], "AI用テキストで1公館のこころの不調が出る")
    eq(r["cls"], ["循環器", "循環器", "循環器", "循環器", "症状・徴候", "症状・徴候"], "循環器の病名の分類")
    ok(r["cvd"] and r["cvdHit"], "心血管・脳血管疾患の群")


@test("PDFレポート：サマリーのタブで全公館の5行サマリーからAIの概況を作り、PDFに入れる（AIの概況はいちばん初めの章。AI分析の結果はデータの章のあと。5行サマリーは最後）")
def t_ai_overview(app):
    app.tab("summary")
    app.page.click("#ovCard summary")
    app.page.click("#ovMake")
    txt = app.page.input_value("#ovText")
    ok("公館別5行サマリー（全公館）" in txt and "全体の概況をまとめてください" in txt, "概況用の文章: " + txt[:300])
    # 依頼文：役割・参照資料・手順1〜4・出力1〜7・正確性のルール・書いてはいけないもの
    for w in ["# 役割", "# 参照資料", "手順1：対象と配置の確定", "手順3：異動の確認", "1. 総括（A4で1枚程度", "WHO、世界銀行", "PubMed", "月報のデータとは区別して書くこと",
              "〇〇医務官（国名または都市名）", "対象：2026年"]:
        ok(w in txt, f"概況の依頼文に「{w}」がない")
    # 資料：配置・巡回・異動の照合（呼称は「〇〇医務官（国名）」）、月報と配置表の医務官名の違い、受診者数の比較、集計
    for w in ["配置・巡回・異動の照合（配置表から", "巡回健診（今月）", "医務官の交代", "月報と配置表で医務官名が違う公館", "受診者数の比較", "前年同月", "中央値", "# 集計"]:
        ok(w in txt, f"概況の資料に「{w}」がない")
    fmt = txt.split("# 出力形式")[1].split("# 正確性")[0]
    ok("提言" not in fmt, "出力形式に提言が残っている")
    ok("2. 受診動向" not in fmt and "7. 要確認事項" not in fmt and fmt.strip().endswith("全体の概況をまとめてください。"), "出力形式は総括だけ（12-01 の変更）: " + fmt)
    ok("どの資料のどの版で確認したかを一覧" not in txt, "総括だけなのに、確認した資料の一覧を求めている")
    names = {o for _, o, *_ in fixtures.REPORTS.values()}
    # 医務官は「名字医務官」で載せる（フルネームは載せない）
    ok(not any(nm in txt or nm.replace(" ", "") in txt for nm in names if " " in nm), "概況用の文章に医務官のフルネームが入っている")
    ok(any(nm.split(" ")[0] + "医務官（" in txt for nm in names if " " in nm), "概況用の文章に「名字医務官（国名）」がない")
    app.page.fill("#ovAnswer", "1. 全体の動き\nテストの概況（先頭）")
    app.page.click("#ovSave")
    app.page.wait_for_function("(state.aiNotes || []).some(x => x.kind === 'overview')")
    t = app.js("""async () => { const ov = state.aiNotes.find(x => x.kind === 'overview'); const keep = state.aiNotes;
        state.aiNotes = [...keep, { id: 'NA', at: new Date().toISOString(), month: '2026-08', title: 'ふつうのAI分析', scope: '全世界', text: 'AIの分析（途中）' }];
        try { return (await reportBlocks('2026-08', new Set(['aisum', 'overview', 'ai', 'visits', 'summary']), { label: reportLabel('2026-08'), scope: '全世界', aiNotes: [ov.id, 'NA'] })).map(e => e.textContent).join('\\n'); }
        finally { state.aiNotes = keep.filter(x => x.kind !== 'overview'); } }""")
    ok("1. AIによる概況（参考・未検証）" in t and "2. 全体概況" in t and "4. AI分析の結果（参考・未検証）" in t, "章の番号: " + t[:300])
    ok("要旨" not in t[:t.index("目次")], "要旨を載せている")
    p1 = t.index("テストの概況（先頭）", t.index("目次") + 40); p2 = t.find("2. 全体概況", p1); p3 = t.find("AIの分析（途中）", p2); p4 = t.find("公館別サマリー", p3)
    ok(p1 < p2 < p3 < p4 and min(p2, p3, p4) > 0, f"AIの概況（参考）→ データの章 → AI分析（参考）→ 5行サマリー の順: {[p1, p2, p3, p4]}")


@test("サマリー：表示中の公館のサマリーを、まとめて保存できる")
def t_summary_save_all(app):
    app.tab("summary")
    cards = app.page.locator(".sumcard")
    ok(cards.count() >= 2, "サマリーのカードが2つ以上ない")
    posts = [cards.nth(i).get_attribute("data-post") for i in range(2)]
    # 月報の全文は開いたときに作る（タブの切り替えを速くするため）
    ok(cards.nth(0).locator(".pcfull-body").count() == 0, "月報の全文を最初から作っている")
    cards.nth(0).locator("details.pcfull summary").click()
    app.page.wait_for_function("(p) => !!document.querySelector(`.sumcard[data-post='${p}'] .pcfull-body`)", arg=posts[0])
    keep = app.js("(ps) => ps.map(p => { const r = getReport(curMonth(), p); return [r.summary, r.summaryManual, r.summaryAuto]; })", posts)
    # 書き換えがないうちは押せない（自動作成・AIで取り込んだ文は保存済み）。保存についての説明がある
    ok(app.js("document.querySelector('#saveAllSum').disabled"), "書き換えがないのに保存ボタンが押せる")
    ok(app.js("document.querySelectorAll('.sumcard .sumdirty:not([hidden])').length") == 0, "書き換えていないのに未保存が出る")
    ok("手で書き換えたときだけ" in app.page.inner_text("#main") and "公館別サマリーを配る" in app.page.inner_text("#main"), "保存についての説明がない")
    for i in range(2):
        cards.nth(i).locator("textarea").fill(f"受診者数：まとめて保存テスト{i}")
    ok(not app.js("document.querySelector('#saveAllSum').disabled") and "（2件）" in app.page.inner_text("#saveAllSum"), "書き換えた件数がボタンに出ない")
    eq(app.js("[...document.querySelectorAll('.sumcard')].filter(c => !c.querySelector('.sumdirty').hidden).map(c => c.dataset.post)"), posts, "未保存の印")
    app.page.click("#saveAllSum")
    app.page.wait_for_function("document.querySelector('#saveAllSum').disabled")
    ok(app.js("document.querySelectorAll('.sumcard .sumdirty:not([hidden])').length") == 0, "保存しても未保存が消えない")
    app.page.wait_for_function("(ps) => ps.every((p, i) => (getReport(curMonth(), p).summary || '').includes('まとめて保存テスト' + i))", arg=posts)
    ok(all(app.js("(ps) => ps.map(p => getReport(curMonth(), p).summaryManual)", posts)), "書き換えたサマリーが手書きとして残らない")
    app.js("([ps, k]) => { ps.forEach((p, i) => { const r = getReport(curMonth(), p); [r.summary, r.summaryManual, r.summaryAuto] = k[i]; }); return saveState(); }", [posts, keep])


@test("AI分析：選んだ国の比較（国別の受診者数・疾病分類・多い病名。精神・行動は国別に載せない）。概況は分けて送れる。分類の追加（内科・外科・小児科）")
def t_ai_bypost(app):
    r = app.js("""() => {
        const one = aiText('2026-08', new Set(['bypost']), { regions: [], posts: ['ケニア', 'フィリピン', 'ウガンダ'] });
        const per = aiSeries('2026-08', new Set(['bypost']), { regions: [], posts: ['ケニア', 'ウガンダ'] }, 0);
        const few = aiText('2026-08', new Set(['bypost']), { regions: [], posts: ['ケニア'] });
        const cls = ['ヘリコバクター・ピロリ感染症', '皮下膿瘍', '挫創', 'おむつかぶれ', '川崎病', '低身長', '夜尿症'].map(n => shortCat(classify(n)));
        return { one, per, few, cls, prompt: AI_PROMPT_FLAT.some(x => x.k === 'bypost') };
    }""")
    ok(r["prompt"], "依頼の一覧に「選んだ国の比較」がない")
    ok("国（公館）ごとの比較" in r["one"] and "ケニア" in r["one"] and "フィリピン" in r["one"] and "疾病分類の構成" in r["one"], "国ごとの比較の表: " + r["one"][:400])
    ok("受診者数の推移（国別）" in r["per"], "期間の国ごとの比較")
    ok("2か国以上を選んでください" in r["few"], "1か国のときの案内")
    eq(r["cls"], ["感染症", "皮膚", "外傷・中毒", "皮膚", "筋骨格", "内分泌・代謝", "精神・行動"], "病名の分類の追加")
    app.tab("summary")
    app.page.click("#ovCard summary")
    app.page.click('[data-ovsplit="0"]')
    app.page.click("#ovMake")
    n = app.page.locator("#ovParts textarea").count()
    ok(n >= 2, "地域ごとに分けて送れない")
    last = app.page.locator("#ovParts textarea").nth(n - 1).input_value()
    ok(f"これで全{n}部です" in last and "受け取りました" in app.page.locator("#ovParts textarea").nth(0).input_value(), "分けたときの依頼文")
    app.page.click('[data-ovsplit="1"]')


@test("日替わりチェック（精神科・皮膚科・整形外科）：こころの病名の分類と安全網（自殺念慮などは公館別に出さない）・皮膚と整形の分類・虫刺症は皮膚の内訳にも")
def t_daily_psy(app):
    r = app.js("""async () => {
        const cls = ['自殺念慮', '注意欠如多動症', 'ホームシック', 'カルチャーショック', '掌蹠膿疱症', '頸椎症', '足底腱膜炎', 'ばね指', '突き指'].map(n => shortCat(classify(n)));
        const rpt = getReport('2026-08', 'ケニア'), keep = rpt.diseases;
        rpt.diseases = keep.concat([{ name: '希死念慮の訴え', count: 20 }, { name: '虫刺症', count: 3 }]); clearCaches();
        try {
            PRIV_MENTAL = true; const priv = ruleSummary('2026-08', 'ケニア', 10); PRIV_MENTAL = false;
            const sub = (await statsBlocks('2026-08', 1, ['subcat'])).map(e => e.textContent).join('\\n');
            return { cls, priv, sub };
        } finally { rpt.diseases = keep; clearCaches(); } }""")
    eq(r["cls"], ["精神・行動", "精神・行動", "精神・行動", "精神・行動", "皮膚", "筋骨格", "筋骨格", "筋骨格", "外傷・中毒"], "分類")
    ok("念慮" not in r["priv"], "希死念慮が公館別サマリーに出る")
    i = r["sub"].find("皮膚（")
    ok(i >= 0 and "虫刺" in r["sub"][i:i + 400], "虫刺症が皮膚の内訳に入らない: " + r["sub"][i:i + 300])


@test("甲表：名前に「月」「年」が入る医務官（例：月見）も読む（数字の行を医務官名にしない）")
def t_kou_officer_tsuki(app):
    r = app.js("""() => [parseKou('医務官月報（ 年 月分）\\n医務官\\n受診者数等調査票\\n9 2022\\n在ニューヨーク総領事館\\n月見花子\\n19 7 1 27\\n0 1 1 4 1 0'),
        parseKou('在ケニア日本国大使館\\n年森 太郎\\n10 5 3 18')]""")
    eq([r[0]["officer"], r[0]["counts"]], ["月見花子", [19, 7, 1, 27]], "名前に「月」の入る医務官")
    eq(r[1]["officer"], "年森 太郎", "名前に「年」の入る医務官")


@test("日替わりチェック（産婦人科・眼科・耳鼻咽喉科）：妊娠・出産の分類と公館別に出さない設定・声帯ポリープ・視力低下")
def t_daily_obgyn(app):
    r = app.js("""() => {
        const cls = ['妊娠高血圧症候群', '妊娠糖尿病', '不正性器出血', '子宮頸がん検診', '声帯ポリープ', '鼻茸', '視力低下'].map(n => shortCat(classify(n)));
        const rpt = getReport('2026-08', 'ケニア'), keep = rpt.diseases;
        rpt.diseases = keep.concat([{ name: '切迫流産', count: 30 }]); clearCaches();
        try { PRIV_MENTAL = true; const priv = ruleSummary('2026-08', 'ケニア', 10); PRIV_MENTAL = false; const open = ruleSummary('2026-08', 'ケニア', 10); return { cls, priv, open }; }
        finally { PRIV_MENTAL = false; rpt.diseases = keep; clearCaches(); } }""")
    eq(r["cls"], ["妊娠・出産", "妊娠・出産", "腎尿路生殖器", "検診・予防接種等(Z)", "呼吸器", "呼吸器", "眼"], "分類")
    ok("流産" in r["open"] and "流産" not in r["priv"] and "妊娠" not in r["priv"], "妊娠・出産が公館別サマリーに出る")


@test("日替わりチェック（11/12）の指摘：分類（薬疹・めまい・とびひ・神経性食欲不振症・時差症候群など）、目的どおりのファイル名、保存した図表は章がなくても選べる、タブは1024pxで1行")
def t_daily_1112(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        names = ['薬疹', '固定薬疹', '中毒疹', 'めまい', 'めまい症', '良性発作性頭位めまい症', '伝染性膿痂疹', 'とびひ', '神経性食欲不振症', '神経性食思不振症', '時差ぼけ', '時差症候群', '皮膚幼虫移行症', '複合性局所疼痛症候群', 'CRPS', '職場復帰支援']
        r = app.js(f"() => {json.dumps(names, ensure_ascii=False)}.map(n => shortCat(classify(n)))")
        eq(r, ["皮膚", "皮膚", "皮膚", "症状・徴候", "症状・徴候", "耳", "皮膚", "皮膚", "精神・行動", "精神・行動", "神経", "神経", "感染症", "神経", "神経", "検診・予防接種等(Z)"], "11/12 の分類")
        # 目的「疫学・公衆衛生」を選んでいるときは、同じ章の「感染症の流行監視」ではなくその名前
        app.js("savePref('reportPurposes', ['epi'])")
        ok("_疫学・公衆衛生_" in app.js("reportFileName('2026-08', 12, ['アジア'], [], ['overview','map','diseases','stats'])"), "目的どおりのファイル名にならない")
        app.js("savePref('reportPurposes', ['infect'])")
        ok("_感染症の流行監視_" in app.js("reportFileName('2026-08', 12, [], [], ['overview','map','diseases','stats'])"), "感染症の目的のファイル名")
        # 保存した図表は、統計分析の章がなくても選べ、選ぶと章に入る（統計は保存した結果だけ）
        app.js("""(() => { state.statNotes = [{ id: 'F1', kind: 'free', at: new Date().toISOString(), month: '2026-08', title: '図表テスト', text: ['x'], head: ['a', 'b'], rows: [['1', '2']] }]; return 0; })()""")
        app.js("savePref('reportPurposes', ['exec']); savePref('reportSecs', ['overview', 'visits'])")
        app.tab("report"); app.page.wait_for_selector("#rsnPick [data-rsn]", timeout=10000)
        ok(app.page.is_visible("#rsnPick") and not app.page.is_checked('[data-rsec="stats"]'), "統計分析の章がないと保存した図表が選べない")
        app.page.check('[data-rsn="F1"]')
        ok(app.page.is_checked('[data-rsec="stats"]') and app.js("[...document.querySelectorAll('[data-rstat]:checked')].map(c => c.dataset.rstat).join(',')") == "infer", "図表を選んでも統計分析の章に入らない")
        ok(app.page.is_checked('[data-rsn="F1"]'), "選んだ図表のチェックが消える")
        # タブは 1024px でも1行
        app.page.set_viewport_size({"width": 1024, "height": 768}); app.page.wait_for_timeout(200)
        ok(len(set(app.js("[...document.querySelectorAll('#tabs button[data-page]')].filter(b => b.offsetParent).map(b => Math.round(b.getBoundingClientRect().top))"))) == 1, "1024px でタブが2段になる")
        ok(app.js("fmtSize(45000)") == "44 KB" and app.js("fmtSize(2.5 * 1048576)") == "2.5 MB", "大きさの表示")
        # 推移の公館×月の表は、前に覚えた高さが大きすぎても画面の6割まで
        app.js("savePref('trendPivH', 5000)")
        app.tab("trend"); app.page.wait_for_selector("#tpiv table", timeout=20000); app.page.wait_for_timeout(300)
        ok(app.js("document.querySelector('#tpiv').getBoundingClientRect().height") <= 768 * 0.6 + 2, "推移の表が縦に長い")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("日替わりチェック（11/10・11/11）の指摘：話し言葉の病名・骨折は外傷を優先・検査や研修は保健サービス・分類の追加・サマリーの目次・推移の地域ボタン・PDFの目的カード・異動を新しい順")
def t_daily_1110_1111(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        r = app.js("""() => ['擦り傷', 'のどの痛み', '水ぼうそう', 'しもやけ', '魚の目', '膝蓋骨骨折', '頸部捻挫', '骨粗鬆症性圧迫骨折', 'HIV検査', 'メンタルヘルス研修', '心筋虚血', '多嚢胞性卵巣症候群', '咽頭結膜熱', '粉瘤（感染性）', '双極症', 'がん疼痛', '薬物乱用頭痛', '唾液腺腫瘍', '術後創感染', '翼状片'].map(n => shortCat(classify(n)))""")
        eq(r, ["外傷・中毒", "呼吸器", "感染症", "外傷・中毒", "皮膚", "外傷・中毒", "外傷・中毒", "筋骨格", "検診・予防接種等(Z)", "検診・予防接種等(Z)", "循環器", "内分泌・代謝", "感染症", "皮膚", "精神・行動", "症状・徴候", "神経", "新生物", "外傷・中毒", "眼"], "分類")
        ok(app.js("WATCH_GROUPS.find(g => g[0].startsWith('心血管'))[1]({ n: '心筋虚血', c: classify('心筋虚血') })"), "心筋虚血が心血管・脳血管疾患の群に入らない")
        # サマリー：はじめは目次だけ（自分の公館があればそれを開く）
        app.js("savePref('sumShowAll', false); savePref('homePost', 'ケニア')")
        app.tab("summary"); app.page.wait_for_selector("#sindex [data-sopen]")
        vis = app.js("[...document.querySelectorAll('.sumcard')].filter(c => c.offsetParent).map(c => c.dataset.post)")
        eq(vis, ["ケニア"], "サマリーのはじめに見えるカード")
        app.page.click('#sindex [data-sopen="タイ"]')
        ok("タイ" in app.js("[...document.querySelectorAll('.sumcard')].filter(c => c.offsetParent).map(c => c.dataset.post)"), "押した公館が開かない")
        app.page.click("#sAll")
        ok(app.js("[...document.querySelectorAll('.sumcard')].every(c => c.offsetParent)"), "すべて表示")
        # 推移：地域はボタン、自分の公館から
        app.tab("trend")
        ok(app.page.locator("[data-treg]").count() >= 8, "推移の地域ボタン")
        eq(app.js("document.querySelector('#treg').value"), "@home", "推移のはじめは自分の公館")
        # PDF：よく使う4つ＋ほかの目的
        app.tab("report")
        eq(app.js("[...document.querySelectorAll('.purmain [data-rpur]')].map(x => x.dataset.rpur)"), ["exec", "summary", "infect", "hogo", "quality"], "よく使う目的")
        ok(app.page.locator(".purmore [data-rpur]").count() >= 8, "ほかの目的")
        # 異動：新しい月から
        app.tab("transfer")
        ms = app.js("[...document.querySelectorAll('.trgrid')[0].querySelectorAll('tbody tr')].map(tr => tr.cells[1].textContent)")
        ok(ms[0] >= ms[-1], f"異動が新しい順でない: {ms[:3]}")
        # ダッシュボード：公館別の表は見出し固定の枠
        app.tab("dashboard"); app.page.wait_for_timeout(300)
        ok(app.page.locator("#main .scrolltbl").count() >= 1, "ダッシュボードの表が枠に入っていない")
    finally:
        app.close()


@test("緊急移送の移送先は自由に入力できる（公館のない国・都市も）")
def t_evac_free_dest(app):
    app.js("refreshMonths('2026-08')")
    app.tab("evac")
    app.page.wait_for_selector("#ct")
    if app.page.locator("#ct tr.caserow").count() == 0:
        app.page.click("#caddRow")
        app.page.select_option('#ct tr.caserow >> nth=-1 >> [data-f="post"]', "ケニア")
    inp = app.page.locator('#ct tr.caserow >> nth=0 >> [data-f="dest"]')
    ok(app.js("document.querySelector('#ct tr.caserow [data-f=\"dest\"]').tagName") == "INPUT", "移送先が自由入力の欄になっていない")
    inp.fill("ミュンヘン（ドイツ）")
    app.page.click("#csave")
    app.page.wait_for_timeout(500)
    ok("ミュンヘン（ドイツ）" in app.js("JSON.stringify(casesOf('2026-08', 'evac').map(c => c.dest))"), "自由に入力した移送先が保存されない")
    # 後のテスト（8月は移送の報告なし）に残さない
    app.js("async () => { delete state.cases['2026-08']; await saveState(); }")


@test("これまでの巡回健診：縦に長くならず、行をクリックすると丙表の巡回健診の記載が見られる")
def t_junkai_history_click(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.tab("junkai"); app.page.wait_for_selector("#jhist tr.jhrow", timeout=20000)
        ok(app.js("!!document.querySelector('#jhist').closest('.scrolltbl')"), "これまでの巡回健診がスクロールの枠に入っていない")
        h = app.js("document.querySelector('#jhist').closest('.scrolltbl').getBoundingClientRect().height")
        ok(h <= 360, f"これまでの巡回健診が縦に長い: {h}px")
        app.page.click("#jhist tr.jhrow >> nth=0")
        app.page.wait_for_selector("#jhist tr.jhdet", timeout=5000)
        t = app.page.inner_text("#jhist tr.jhdet")
        ok("丙表" in t and len(t) > 20, f"丙表の記載が表示されない: {t[:200]}")
        app.page.click("#jhist tr.jhrow >> nth=0")
        ok(app.page.locator("#jhist tr.jhdet").count() == 0, "もう一度クリックしても閉じない")
    finally:
        app.close()


@test("AI分析：答える立場（疫学の専門家・外交官・一般向けなど）を選ぶと依頼文が変わる")
def t_ai_persona(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.tab("ai"); app.page.wait_for_selector("#aiPersonas [data-persona]", timeout=20000)
        ok(app.page.locator("#aiPersonas [data-persona]").count() >= 4, "答える立場のボタンが足りない")
        app.page.click("#aiPersonaMore"); app.page.click("#aiPromptMore")   # ほかの立場・ほかの分析項目も出す
        base_t = app.page.input_value("#aiPromptText")
        ok("【答える立場】" not in base_t, "指定なしなのに立場が入っている")
        for k, w in [("epi", "疫学者"), ("diplomat", "外交官"), ("ambassador", "大使"), ("datasci", "データサイエンティスト"), ("infect", "感染症専門医"), ("geopol", "地政学"), ("public", "やさしく")]:
            app.page.click(f'[data-persona="{k}"]')
            t = app.page.input_value("#aiPromptText")
            ok(t.startswith("【答える立場】") and w in t, f"{k} の立場が依頼文に入らない: {t[:80]}")
            ok(w in app.page.input_value("#aiText"), f"{k} の立場が送るテキストに入らない")
            app.page.click(f'[data-persona="{k}"]')   # もう一度押すと外れる
            ok("【答える立場】" not in app.page.input_value("#aiPromptText"), f"{k} をもう一度押しても外れない")
        # 3つまで選べる：立場ごとに見出しを分け、最後にまとめ。4つ目は選べない
        for k in ["epi", "diplomat", "public"]: app.page.click(f'[data-persona="{k}"]')
        t = app.page.input_value("#aiPromptText")
        ok("次の3つの立場" in t and "◆ 疫学の専門家" in t and "◆ 外交官の視点" in t and "◆ 一般向けにやさしく" in t and "立場をまたいだまとめ" in t, f"3つの立場の依頼文: {t[:200]}")
        app.page.click('[data-persona="occ"]')
        ok("◆ 産業医の視点" not in app.page.input_value("#aiPromptText") and app.page.locator('[data-persona].on').count() == 3, "4つ目の立場が選べてしまう")
        ok(app.js("loadPrefs().aiPersonas.join(',')") == "epi,diplomat,public", "選んだ立場が覚えられていない")
        ok("疫学の専門家・外交官の視点・一般向けにやさしく" in app.page.input_value("#aiAnsTitle"), "保存する回答の題名に立場が入らない")
        app.page.click('[data-persona=""]')
        ok("【答える立場】" not in app.page.input_value("#aiPromptText") and app.page.locator('[data-persona].on').count() == 1, "指定なしに戻せない")
        # 医務官からの館内周知
        app.page.click('[data-pk="notice"]')
        t = app.page.input_value("#aiPromptText")
        ok("館内周知" in t and "医務官に相談" in t and "＿＿＿" in t, f"館内周知の依頼文: {t[:120]}")
    finally:
        app.close()


@test("共有用ファイル：合言葉で暗号化して書き出し、別のPCで読み込むと、まだない月報・配置表だけ足す（合言葉が違えば読めない・中身は平文で残らない）")
def t_share_file(browser, base):
    a = App(browser, base, "")
    try:
        a.js("""(async () => {
          const mk = (m, post, total, officer) => ({ month: m, post, region: regionOf(post) || 'アフリカ', total, staff: total, family: 0, other: 0, officer, diseases: [{ name: 'かぜ', count: 1 }], hei: '' });
          state.reports['2026-06|ケニア'] = mk('2026-06', 'ケニア', 31, '架空 太郎');
          state.reports['2026-07|ケニア'] = mk('2026-07', 'ケニア', 33, '架空 太郎');
          state.reports['2026-07|タイ'] = mk('2026-07', 'タイ', 40, '架空 花子');
          state.rosters['2026-07'] = [{ post: 'ケニア', officer: '架空 太郎', staffed: true }];
          await saveState(); refreshMonths('2026-07'); return 0; })()""")
        a.page.wait_for_timeout(300)
        a.tab("settings"); a.page.wait_for_selector("#shExp")
        ok("月報 3件" in a.page.inner_text("#shCount"), "書き出す件数")
        a.page.fill("#shP1", "みじかい"); a.page.fill("#shP2", "みじかい"); a.page.click("#shExp")
        ok("12文字" in a.page.inner_text("#shMsg"), "短い合言葉を断らない")
        a.page.fill("#shP1", "Test-Share-2026!"); a.page.fill("#shP2", "Test-Share-2026?"); a.page.click("#shExp")
        ok("一致" in a.page.inner_text("#shMsg"), "合言葉の食い違いを知らせない")
        a.page.fill("#shP2", "Test-Share-2026!")
        with a.page.expect_download() as dl:
            a.page.click("#shExp")
        name = dl.value.suggested_filename; path = os.path.join(tempfile.mkdtemp(prefix="geppou_share_"), "share.geppou-share"); dl.value.save_as(path)
        ok(name.endswith(".geppou-share"), f"ファイル名: {name}")
        raw = open(path, encoding="utf-8").read()
        ok("架空" not in raw and "ケニア" not in raw and "かぜ" not in raw, "共有用ファイルに平文が残る")
    finally:
        a.close()
    b = App(browser, base, "")
    try:
        b.js("""(async () => { state.reports['2026-07|ケニア'] = { month: '2026-07', post: 'ケニア', region: 'アフリカ', total: 99, officer: '自前 一郎', diseases: [], hei: '' }; await saveState(); refreshMonths('2026-07'); return 0; })()""")
        b.page.wait_for_timeout(300)
        b.tab("settings"); b.page.wait_for_selector("#shFile", state="attached")
        b.page.evaluate("document.querySelectorAll('.sharebox').forEach(d => d.open = true)")
        b.page.set_input_files("#shFile", path)
        b.page.wait_for_function("document.querySelector('#shFileInfo').textContent.includes('月報 3件')")
        b.page.fill("#shPin", "Test-Share-2026?"); b.page.click("#shImp")
        b.page.wait_for_function("document.querySelector('#shMsg2').textContent.includes('違')", timeout=30000)
        eq(len(b.js("Object.keys(state.reports)")), 1, "合言葉が違うのに読み込んだ")
        b.page.fill("#shPin", "Test-Share-2026!"); b.page.press("#shPin", "Enter")
        b.page.wait_for_function("Object.keys(state.reports).length === 3", timeout=30000)
        eq(b.js("state.reports['2026-07|ケニア'].total"), 99, "自分の月報を上書きした")
        eq(b.js("state.reports['2026-06|ケニア'].total"), 31, "足りない月報を足していない")
        ok(b.js("!!state.rosters['2026-07']"), "配置表を足していない")
        eq(b.external, [], "外部に通信した")
    finally:
        b.close()


@test("全在外公館（公館コード・正式名称）と医務官訓令の別表：正式名称から公館名が分かる・医務官のいない公館も場所として使える・巡回先が別表にあるか分かる")
def t_missions_circuit(app):
    r = app.js("""({
      n: (GEPPOU_DATA.missions || []).length, unresolved: GEPPOU_DATA.missions.filter(x => !x.place).map(x => x.name),
      c: [canonical('在ミラノ日本国総領事館'), canonical('在ベンガルール日本国総領事館'), canonical('（台北事務所）'), canonical('国際連合日本政府代表部'), canonical('在フランス日本国大使館')],
      geo: !!(INFO['ミラノ総領事館'] && INFO['ミラノ総領事館'].lat && INFO['ミラノ総領事館'].isPost === false),
      rel: [circuitRel('フランス', 'チェコ'), circuitRel('フランス', 'スイス'), circuitRel('タイ', 'ミャンマー')],
      owners: circuitOwnersOf('チェコ').map(o => o.post), code: (MISSION_OF['フランス'] || [])[0]?.code,
      bad: Object.entries(CIRCUIT).flatMap(([k, c]) => [k, ...c.visit, ...c.targets]).filter(x => !INFO[x]),
      kata: findInText('タイミングよくサマリーを書いた'),
    })""")
    ok(r["n"] >= 250 and not r["unresolved"], f"公館の一覧: {r['n']} {r['unresolved']}")
    eq(r["c"], ["ミラノ総領事館", "ベンガルール領事事務所", "台北事務所", "国際連合代表部", "フランス"], "正式名称から公館名")
    ok(r["geo"], "医務官のいない公館の場所")
    eq(r["rel"], ["visit", "target", None], "別表の巡回先・健康相談対象")
    eq(r["owners"], ["フランス"], "巡回先にしている所属公館")
    ok(r["code"], "公館コード")
    eq(r["bad"], [], "別表の公館名がアプリの公館名にない")
    eq(r["kata"], [], "カタカナ語の一部に誤って一致")
    app.tab("junkai")
    app.page.wait_for_selector("#ctTable")
    app.page.fill("#ctFilter", "チェコ")
    eq(app.js("[...document.querySelectorAll('#ctTable tbody tr')].filter(tr => !tr.hidden).map(tr => tr.children[1].textContent)"), ["フランス"], "別表の絞り込み")


@test("概況用の文を短くする（AIが読み込めるように）：公館別は感染症・邦人保護・治安の要点だけ・1公館160字まで・特記なしは省く・リンクを外す")
def t_ov_compact(app):
    r = app.js("""ovCompact(['## 公館別5行サマリー（全公館）', '### アフリカ',
      '- ケニア［架空医務官（ケニア）］：受診者数：30名。 ／ 主な疾病：かぜ10件。 ／ 感染症の動向：' + 'コレラが首都で増加している。[保健省](https://example.com/a) '.repeat(6) + ' ／ 医療機関：病院を視察した。 ／ 邦人保護・緊急対応：邦人1名の入院に対応した。',
      '- タイ［架空医務官（タイ）］：受診者数：20名。 ／ 感染症の動向：特記事項なし。'].join('\\n'))""")
    line = [l for l in r.split("\n") if l.startswith("- ケニア")][0]
    ok("コレラが首都で増加" in line and "受診者数" not in line and "医療機関" not in line and "http" not in line and "[保健省]" not in line, "要点だけにならない: " + line)
    ok(len(line) < 220, f"1公館が長すぎる: {len(line)}")
    ok("- タイ" not in r, "特記なしの公館が残る")


@test("緊急移送・邦人対応の全期間は年ごとに折りたためる（▽／▷・新しい年は開く・すべて開く／閉じる）")
def t_cases_by_year(app):
    app.js("(casesAll = true, 0)"); app.tab("evac"); app.page.wait_for_selector("details.caseyear")
    try:
        ys = app.js("[...document.querySelectorAll('details.caseyear')].map(d => [d.querySelector('summary').textContent.replace(/\\s+/g, ''), d.open])")
        ok(len(ys) >= 1 and ys[0][1] and all(not o for _, o in ys[1:]), f"新しい年だけ開く: {ys}")
        ok(all("件）" in y for y, _ in ys), "見出しに件数がない")
        app.page.click('[data-cy="close"]'); ok(app.js("[...document.querySelectorAll('details.caseyear')].every(d => !d.open)"), "すべて閉じる")
        app.page.click('[data-cy="open"]'); ok(app.js("[...document.querySelectorAll('details.caseyear')].every(d => d.open)"), "すべて開く")
        eq(app.js("document.querySelectorAll('details.caseyear tr.caserow').length"), app.js("casesOf(null, 'evac').length"), "年ごとの表に全件が入る")
    finally:
        app.js("(casesAll = false, 0)")


@test("レポートの読みやすさ（11-30 の辛口レビュー 2・3・5・6・8）：要旨（AIの概況は最初の章と注記）・分母のない受診率は省く・検定は文で・Word の目次にページ番号と章ごとの改ページ")
def t_report_readability(app):
    t = app.js("async () => (await reportBlocks('2026-08', new Set(['overview', 'stats', 'summary']), { label: reportLabel('2026-08'), scope: '全世界', stats: ['rate', 'watch'] })).map(e => e.textContent).join('\\n')")
    ok("要旨" not in t and "数字の確からしさ" not in t, "要旨を載せている: " + t[:400])
    ok("受診率（在籍人数あたり）" not in t and "計算できません" not in t, "分母のない受診率が載る")
    # 要旨の注記：AIによる概況は最初の章にある（後ろの章ではない）。AIを載せないレポートでは AI に触れない
    ok("最初の章" not in t and "後ろの章" not in t, "AIなしのレポートにAIの注記: " + t[:600])
    kp = app.js("() => keyPointBlocks(['2026-08'], { aisum: true, ai: true }).map(e => e.textContent).join('\\n')")
    ok("「AIによる概況（参考・未検証）」は最初の章（第1章）" in kp and "「AI分析の結果（参考・未検証）」は後ろの章" in kp, "AIありの要旨の注記: " + kp[-300:])
    kp1 = app.js("() => keyPointBlocks(['2026-08'], { aisum: true }).map(e => e.textContent).join('\\n')")
    ok("最初の章" in kp1 and "後ろの章" not in kp1, "概況だけのときの注記: " + kp1[-300:])
    r = app.js("""async () => { const keep = state.statNotes;
      state.statNotes = [{ id: 'X', at: new Date().toISOString(), month: '2026-08', kind: 'test', title: '件数の異常な増加（2026年8月・全世界）', text: ['903通り（公館×病名）を調べ、いつもより明らかに多いもの（今月3件以上で p<0.01）が2件ありました。'],
        head: ['公館', '病名', '今月', 'いつもの月平均', '比', 'p値', '判定'], rows: [['ケニア', 'インフルエンザ', '10', '0.8（12か月）', '12倍', 'p<0.001', '要注意'], ['タイ', 'デング熱', '5', '1.5（12か月）', '3.3倍', 'p=0.005', '']], notes: ['注'] }];
      try { return (await statsBlocks('2026-08', 1, ['infer'], ['X'])).map(e => e.tagName + '|' + e.textContent); } finally { state.statNotes = keep; } }""")
    body = "\n".join(r)
    ok("ケニアのインフルエンザ（今月10件、いつもは月0.8件）" in body, "検定の結果を文で示していない: " + body[:400])
    ok("p値" not in [x for x in r if x.startswith("TABLE")][0], "表に p値の列が残る")
    # Word：目次はページ番号なし（章へのリンクだけ）、章の見出しは改ページ。開いたときにフィールドの更新を聞かない
    x = app.js("""async () => { const blocks = await reportBlocks('2026-08', new Set(['overview', 'visits', 'diseases', 'submit']), { label: reportLabel('2026-08'), scope: '全世界' });
      const host = document.createElement('div'); document.body.appendChild(host); blocks.forEach(b => b && b.nodeType === 1 && host.appendChild(b));
      try { const z = await JSZip.loadAsync(await DocxReport.buildDocx(blocks, { title: 't', header: 'h', footer: 'f' }));
        return [await z.file('word/document.xml').async('string'), await z.file('word/styles.xml').async('string'), z.file('word/settings.xml') ? await z.file('word/settings.xml').async('string') : '']; } finally { host.remove(); } }""")
    ok("PAGEREF" not in x[0] and 'w:anchor="_Toc_sec' in x[0], "Word の目次にページ番号が残る・章へのリンクがない")
    ok("<w:pageBreakBefore/>" in x[1] and "updateFields" not in x[2], "章ごとの改ページ・フィールドの更新を聞かない")


@test("巡回と異動の反映：保存済みの月も丙表から拾い直す（手で直した月は保存した内容）・配置表に載る医務官が月報で着任した月を異動に出す")
def t_junkai_transfer_live(app):
    r = app.js("""(() => {
      const keep = { reports: state.reports, rosters: state.rosters, junkai: state.junkai, ed: state.junkaiEdited };
      const rep = (m, post, officer, hei) => ({ month: m, post, region: regionOf(post), officer, total: 3, staff: 3, family: 0, other: 0, diseases: [], hei });
      state.reports = { '2026-09|タイ': rep('2026-09', 'タイ', '旧任 一郎', ''), '2026-10|タイ': rep('2026-10', 'タイ', '新任 二郎', '新任医務官は8日に着任した。'),
        '2026-10|カナダ': rep('2026-10', 'カナダ', '架空 三郎', '10月15日〜17日、在トロント総領事館への巡回検診を実施した。') };
      state.rosters = { '2026-09': [{ post: 'タイ', officer: '新任 二郎', staffed: true }], '2026-10': [{ post: 'タイ', officer: '新任 二郎', staffed: true }] };
      state.junkai = { '2026-10': [] }; state.junkaiEdited = {};
      clearCaches();
      const jk = junkaiOf('2026-10').map(j => j.from + '→' + j.dest);
      const tr = transfers().filter(t => t.month === '2026-10').map(t => [t.post, t.before, t.after, t.basis || '']);
      state.junkai = { '2026-10': [{ from: 'カナダ', dest: 'カルガリー総領事館', period: '', note: '手で直した' }] }; state.junkaiEdited = { '2026-10': true }; clearCaches();
      const edited = junkaiOf('2026-10').map(j => j.from + '→' + j.dest);
      Object.assign(state, { reports: keep.reports, rosters: keep.rosters, junkai: keep.junkai, junkaiEdited: keep.ed }); clearCaches();
      return { jk, tr, edited };
    })()""")
    eq(r["jk"], ["カナダ→トロント総領事館"], "保存していない巡回を丙表から拾い直さない")
    eq(r["tr"], [["タイ", "旧任 一郎", "新任 二郎", "月報"]], "月報で着任した月の異動")
    eq(r["edited"], ["カナダ→カルガリー総領事館"], "手で直した月は保存した内容を使う")


@test("実際のレポートの指摘（2026-11-30）：流行の判定（終息・未確認・入国時の対策・ワクチン・他国の話）・新着アラート・AIの回答の記号・リンク・巡回健診の重複と巡回先・遺体の搬送・上位の分類")
def t_report_brushup(app):
    cases = [("ウガンダ", "エボラ出血熱はウガンダ国内では終息宣言済み。", "減少・終息"), ("南スーダン", "エボラ確定例は国内で未確認（10月7日時点）。", "減少・終息"),
             ("ウズベキスタン", "エボラ（DRC・ケニア・ナイジェリア）に対してウズベキスタン航空が入国検疫スクリーニングを強化。", "言及"),
             ("アンゴラ", "10月23〜27日に全国でポリオ・麻疹・黄熱ワクチン接種キャンペーンを実施。", "言及"),
             ("ケニア", "10月6日にエボラ輸入例が確認、接触者135名中8例が発症。", "流行・増加"),
             ("コンゴ民主共和国", "エボラは確定10,367例と過去最大規模に拡大している。", "流行・増加"), ("ザンビア", "コレラは首都で増加している。", "流行・増加")]
    for post, t, want in cases:
        got = app.js(f"heiDiseases({t!r}, {post!r}).map(d => d.trend)")
        eq(got and got[0], want, f"{post}：{t}")
    eq(app.js("mdPlain('**対象期間**　[省の発表](https://example.com/x) と https://example.com/y')"), "対象期間\u3000省の発表 と", "記号とリンクを外す")
    b = app.js("aiNoteBlocks({ title: 't', at: Date.now(), month: '2026-10', text: '**管理番号：AI-1**\\n---\\n> 外部参照：\\n- 項目A\\n本文*' }).slice(2).map(e => e.className + '|' + e.textContent)")
    eq(b, ["|管理番号：AI-1", "rp-note|外部参照：", "rp-li|項目A", "|本文"], "AIの回答の記号（太字・区切り線・引用・箇条書き）")
    j = app.js("""tidyJunkai([{ from: 'フィリピン', dest: '', src: 'フィリピン', note: '在サイパン領事事務所、在ハガッニャ総、在パラオ大定期巡回検診' },
      { from: 'サンパウロ総領事館', dest: '', src: 'サンパウロ総領事館', note: '巡回検診 11月24日~25日:在クリチバ総' },
      { from: 'コロンビア', dest: 'ベネズエラ', period: '11/17〜11/19', note: 'a' }, { from: 'コロンビア', dest: 'ベネズエラ', period: '11/17〜11/19', note: 'b' }]).map(j => j.from + '→' + j.dest)""")
    eq(j, ["フィリピン→サイパン領事事務所", "フィリピン→ハガッニャ総領事館", "フィリピン→パラオ", "サンパウロ総領事館→クリチバ総領事館", "コロンビア→ベネズエラ"], "巡回健診の巡回先・重複")
    eq(app.js("[isEvacSentence('急遽、フィジーに遺体航空搬送することとなった。', 'フィジー'), isEvacSentence('旅行客が逝去し、民間航空機にて日本へ搬送された。', 'モンゴル'), isEvacSentence('重症マラリアのため南アフリカへ緊急移送した。', 'モザンビーク')]"), [False, False, True], "遺体の搬送は緊急移送にしない")
    eq(app.js("topDiseases([{ name: '関節痛', count: 5, post: 'A', category: '損傷、中毒及びその他の外因の影響' }]).map(x => shortCat(x.category))"), ["筋骨格"], "上位の表の分類は病名の分類")


@test("異動は対象月とその前の月を比べる（前の月の情報がない公館は交代としない）。保存した巡回健診はレポートに入る（デモ表示中も）")
def t_transfer_prev_month(browser, base):
    app = App(browser, base, "")
    try:
        r = app.js("""(() => { const keep = state.rosters, keepR = state.reports; state.reports = {};
          const row = (post, n) => ({ post, officer: n, staffed: true });
          state.rosters = { '2026-05': [row('ケニア', '架空 一郎'), row('タイ', '架空 三郎')], '2026-06': [row('タイ', '架空 三郎')], '2026-07': [row('ケニア', '架空 二郎'), row('タイ', '架空 四郎')] };
          clearCaches(); const out = transfers().map(t => [t.month, t.post, t.before, t.after]);
          state.rosters = keep; state.reports = keepR; clearCaches(); return out; })()""")
        eq(r, [["2026-07", "タイ", "架空 三郎", "架空 四郎"]], "前の月と比べた交代（ケニアは6月の情報がないので比べない）")
    finally:
        app.close()
    demo = App(browser, base, "?demo=1")
    try:
        pg = demo.page; pg.wait_for_function("demoMode", timeout=30000)
        demo.tab("junkai"); pg.click("#addJ")
        tr = pg.locator("#jt tbody tr").last
        tr.locator('[data-f="from"]').fill("ケニア"); tr.locator('[data-f="dest"]').fill("セーシェル"); tr.locator('[data-f="note"]').fill("確認用の巡回メモ")
        pg.click("#saveJ"); pg.wait_for_timeout(500)
        m = demo.js("curMonth()")
        with demo.ctx.expect_page() as pi:
            demo.js(f"window.open('/geppou/?pdfjob=1&fmt=docx&m={m}&span=1&regs=&posts=&ains=&secs=junkai&demo=1', '_blank'); 0")
        j = pi.value; j.wait_for_selector("#jobdocx", timeout=120000)
        j.wait_for_function("(() => { const f = document.querySelector('#jobdocview'); return f && f.contentDocument && f.contentDocument.body && f.contentDocument.body.innerText.length > 50; })()", timeout=30000)
        ok("確認用の巡回メモ" in j.evaluate("document.querySelector('#jobdocview').contentDocument.body.innerText"), "デモで保存した巡回健診がレポートに入らない")
    finally:
        demo.close()


@test("守り：外部への送信を CSP で止める・パスワードとメールアドレスを公開コードに書かない・パスワードは利用者が入れてこのPCに覚える")
def t_security_basics(browser, base):
    # CSP を効かせたままのブラウザで確かめる
    ctx = browser.new_context(service_workers="block")
    ext = []
    ctx.route("**/*", lambda r: (ext.append(r.request.url), r.abort()) if urlparse(r.request.url).netloc not in ("", urlparse(base).netloc) and urlparse(r.request.url).scheme in ("http", "https") else r.continue_())
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{base}/geppou/?demo=1"); pg.wait_for_timeout(3000)
    try:
        ok(pg.evaluate("window.appReady === true && demoMode"), f"CSP があるとアプリが動かない: {errs}")
        for t in ["dashboard", "map", "stats", "report", "junkai", "settings"]:
            pg.evaluate(f"goPage('{t}')"); pg.wait_for_timeout(700)
        eq(errs, [], "CSP があるときの画面のエラー")
        r = pg.evaluate("async () => { let v = null; document.addEventListener('securitypolicyviolation', (e) => (v = e.violatedDirective), { once: true }); try { await fetch('https://example.com/x'); } catch (e) {} await new Promise(r => setTimeout(r, 300)); return v; }")
        ok(r and r.startswith("connect-src"), f"外部への通信が CSP で止まらない: {r}")
        eq(ext, [], "外部への通信が CSP の前に出た")
    finally:
        ctx.close()
    app = App(browser, base, "")
    try:
        csp = app.js("(document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]') || {}).content || ''")
        ok("connect-src 'self'" in csp and "default-src 'self'" in csp and "object-src 'none'" in csp, f"CSP: {csp}")
        src = app.page.evaluate("async () => (await (await fetch('app.js')).text()) + (await (await fetch('index.html')).text())")
        ok("@mofa.go.jp" not in src and "PDF_PASSWORD" not in src and "IMPORT_PDF_PASSWORD" not in src, "公開コードにパスワード・メールアドレス")
        eq(app.js("savedPass()"), fixtures.PASSWORD, "テストでは覚えたパスワードから始める")
    finally:
        app.close()
    # パスワードを覚えていないPC：パスワード付きのPDFを開くと、アプリの中の欄で聞く。2回違えばそのファイルは飛ばす。正しければ覚える
    class NoPass(App):
        no_pass = True
    b = NoPass(browser, base, "")
    try:
        ok(not b.js("savedPass()"), "覚えていないはず")
        folder = tempfile.mkdtemp(prefix="geppou_pw_")
        enc = [f for f, fm in fixtures.FORMATS.items() if fm == "enc"][0]
        path = os.path.join(folder, enc); fixtures.make_real_pdf(fixtures.pages_of(enc), path); fixtures.encrypt_pdf(path, fixtures.PASSWORD)
        b.tab("import"); b.page.check('input[name="mmode"][value="auto"]')
        b.page.set_input_files("#files", [path]); b.page.click("#start")
        b.page.wait_for_selector(".askpw"); b.page.fill("#askPwIn", "ちがうパスワード"); b.page.click(".askpw .askok")
        b.page.wait_for_function("document.querySelector('.askpw .askmsg') && document.querySelector('.askpw .askmsg').textContent.includes('違います')", timeout=20000)
        b.page.fill("#askPwIn", fixtures.PASSWORD); b.page.click(".askpw .askok")
        b.page.wait_for_function("!importBusy && drafts.length === 1", timeout=60000)
        ok(b.js("!!drafts[0].post"), "正しいパスワードで読めない")
        eq(b.js("savedPass()"), fixtures.PASSWORD, "入れたパスワードを覚えない")
        eq(b.external, [], "外部に通信した")
    finally:
        b.close()


@test("開いた直後から上のタブが絵で出る：index.html のタブに色のタイルの絵が入っていて、アプリが付ける絵と同じ（sync_tabs.py）")
def t_tabs_static(app):
    r = app.page.evaluate("""async () => {
      const html = await (await fetch('index.html', { cache: 'no-store' })).text();
      const d = new DOMParser().parseFromString(html, 'text/html');
      const bad = [];
      for (const b of d.querySelectorAll('#tabs button[data-page]:not(.tab-sub)')) {
        const k = b.dataset.page, t = b.querySelector('.tart');
        const want = document.createElement('div'); want.innerHTML = tabArt(k);
        if (!t || t.outerHTML !== want.firstElementChild.outerHTML || !b.getAttribute('aria-label') || !b.dataset.tip) bad.push(k);
        if (b.querySelector('.tlab') && b.querySelector('.tlab').textContent !== (TAB_SHORT[k] || b.dataset.tip)) bad.push(k + ':label');
      }
      return { n: d.querySelectorAll('#tabs button[data-page]:not(.tab-sub)').length, bad };
    }""")
    ok(r["n"] >= 9 and not r["bad"], f"index.html のタブの絵がアプリと違う（python3 geppou-app/tools/sync_tabs.py を実行）: {r}")


@test("取り込み済みの配置表（rosters.enc.js が plain のとき）：開いた時点で配置表が入っている・自分の配置表は上書きしない・削除したものは戻さない・デモには入れない")
def t_roster_pack_plain(browser, base):
    app = App(browser, base, "")
    try:
        pg = app.page
        pg.evaluate("""async () => {
          const rosters = { '2026-05': [{ post: 'ケニア', officer: '架空 一郎', staffed: true }], '2026-06': [{ post: 'ケニア', officer: '架空 二郎', staffed: true }] };
          const gz = new Uint8Array(await new Response(new Blob([JSON.stringify({ v: 1, rosters })]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
          window.ROSTER_PACK = { v: 1, plain: true, z: 'gzip', id: 'test-plain-1', keys: Object.keys(rosters), data: b64(gz) };
          state.rosters = { '2026-06': [{ post: 'ケニア', officer: '自前 花子', staffed: true }] }; delete state.rosterPackId;
          await applyPlainRosterPack();
        }""")
        eq(sorted(app.js("Object.keys(state.rosters)")), ["2026-05", "2026-06"], "取り込み済みの配置表")
        eq(app.js("state.rosters['2026-06'][0].officer"), "自前 花子", "自分の配置表を上書きした")
        app.js("(delete state.rosters['2026-05'], 0)")
        eq(app.page.evaluate("applyPlainRosterPack()"), False, "同じ版を2回取り込んだ")
        ok("2026-05" not in app.js("Object.keys(state.rosters)"), "削除した配置表が戻った")
        pg.evaluate("goPage('import')"); pg.wait_for_selector("#rosterPack", state="attached")
        ok(not pg.query_selector(".rosterpack"), "取り込み済みなのに合言葉の欄が出た")
    finally:
        app.close()


@test("過去の配置表をアプリに入れておける：合言葉で暗号化（PBKDF2+AES-GCM）、合言葉が違えば読めない、未保存の月だけ取り込み自分の配置表は上書きしない、デモでは出さない")
def t_roster_pack(browser, base):
    app = App(browser, base, "")
    try:
        pg = app.page
        pg.evaluate("""async () => {
          const rosters = { '2026-05': [{ post: 'ケニア', officer: '架空 一郎', staffed: true }], '2026-06': [{ post: 'ケニア', officer: '架空 二郎', staffed: true }], '2026-07-15': [{ post: 'タイ', officer: '架空 三子', staffed: true }] };
          const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
          const base = await crypto.subtle.importKey('raw', new TextEncoder().encode('ためしの合言葉'), 'PBKDF2', false, ['deriveKey']);
          const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt, iterations: 1000, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt']);
          const gz = new Uint8Array(await new Response(new Blob([JSON.stringify({ v: 1, rosters })]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
          const data = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, gz));
          window.ROSTER_PACK = { v: 1, iter: 1000, z: 'gzip', keys: Object.keys(rosters).sort(), salt: b64(salt), iv: b64(iv), data: b64(data) };
          state.rosters['2026-06'] = [{ post: 'ケニア', officer: '自前 花子', staffed: true }];
        }""")
        pg.evaluate("goPage('import')"); pg.wait_for_selector("#rpPass")
        txt = pg.inner_text(".rosterpack")
        ok("3件" in txt and "未保存のもの 2件" in txt, f"配置表の案内: {txt[:120]}")
        ok("架空 一郎" not in pg.content() and "架空 三子" not in pg.content(), "合言葉の前に氏名が画面に出た")
        pg.fill("#rpPass", "ちがう合言葉"); pg.click("#rpGo")
        pg.wait_for_function("document.querySelector('#rpMsg').textContent.includes('違')", timeout=20000)
        eq(sorted(app.js("Object.keys(state.rosters)")), ["2026-06"], "合言葉が違うのに取り込んだ")
        pg.fill("#rpPass", "ためしの合言葉"); pg.press("#rpPass", "Enter")
        pg.wait_for_function("Object.keys(state.rosters).length === 3", timeout=20000)
        eq(app.js("state.rosters['2026-06'][0].officer"), "自前 花子", "自分で取り込んだ配置表を上書きした")
        eq(app.js("state.rosters['2026-07-15'][0].officer"), "架空 三子", "月の途中の配置表")
        pg.wait_for_timeout(300)
        ok(not pg.query_selector(".rosterpack"), "取り込んだあとも案内が残る")
        eq(app.external, [], "外部に通信した")
    finally:
        app.close()
    demo = App(browser, base, "?demo=1")
    try:
        demo.page.wait_for_function("demoMode", timeout=30000)
        demo.page.evaluate("window.ROSTER_PACK = { v: 1, keys: ['2020-01'], salt: '', iv: '', data: 'x' }; goPage('import')")
        demo.page.wait_for_selector("#rosterPack", state="attached")
        ok(not demo.page.query_selector(".rosterpack"), "デモで配置表の案内が出た")
    finally:
        demo.close()


@test("OCR：スキャンした月報（画像だけのPDF・平成の年号・罫線の表）を、対象月・公館・受診者数・乙表の病名と件数まで読める（模擬データ）")
def t_ocr_scan(browser, base):
    import scanmock
    app = App(browser, base)
    try:
        folder = tempfile.mkdtemp(prefix="geppou_scan_")
        tmp = os.path.join(folder, "x.pdf"); t = scanmock.make(tmp, 4242, mild=True)
        path = os.path.join(folder, f"{t['file_tag']}{t['month'].replace('-', '')}.pdf"); os.replace(tmp, path)
        app.tab("import"); app.page.check('input[name="mmode"][value="auto"]')
        app.page.set_input_files("#files", [path]); app.page.click("#start")
        app.page.wait_for_function("!importBusy && drafts.length === 1", timeout=60000)
        app.page.click("[data-ocr]")
        app.page.wait_for_function("drafts[0].ocr === true", timeout=300000)
        d = app.js("({ month: drafts[0].month, post: drafts[0].post, counts: [drafts[0].staff, drafts[0].family, drafts[0].other, drafts[0].total], dis: drafts[0].diseases.map(x => [x.name, x.count]) })")
        eq([d["month"], d["post"], d["counts"]], [t["month"], t["post"], t["counts"]], "対象月・公館・受診者数")
        truth = {n: c for n, c, _ in t["diseases"]}; got = {n: c for n, c in d["dis"]}
        hit = [n for n in got if n in truth]
        ok(len(hit) >= 0.8 * len(truth), f"乙表の病名を8割以上読めない: {len(hit)}/{len(truth)} 読めた {got}")
        ok(len(hit) >= 0.85 * len(got), f"読んだ病名の多くが正式な名前と合わない: {len(hit)}/{len(got)}")
        ok(sum(1 for n in hit if got[n] == truth[n]) >= 0.9 * len(hit), "病名の件数が合わない")
        eq(app.external, [], "OCRで外部に通信した")
    finally:
        app.close()


@test("OCRの読み誤りを直す：病名を疾病分類表の正式な名前に合わせる・つながった病名を分ける・乙表の行の件数の合計に合わせる・丙表のごみを除く")
def t_ocr_snap(app):
    r = app.js("""(() => {
      const names = ['感染症と推定される下痢及び胃賜炎', '麦粒腹及びさん<換>粒腹', '急性邊咽頭炎[かぜ]<三罰>', 'ヘルベスウイルス[単純ヘルペベス]励案症', '非器質性攻眠障害', '過蘭性腸症候群', '結腹炎'];
      const snapped = names.map(n => (snapStdName(n, n === '結腹炎' ? '眼及び付属器の疾患' : undefined) || [{}])[0].name);
      const split = snapStdName('声帯及び喉頭の疾患,他に分類されないもの胃炎及び十二指腸炎');
      const w = [];
      const r1 = otsuRowItems({ n: 10, cat: '呼吸器系の疾患', total: 7, text: '急性鼻咽頭炎[かぜ]<感冒>(5) 喘息(11) 急性咽頭炎(り' }, w);
      const r2 = otsuRowItems({ n: 14, cat: '腎尿路生殖器系の疾患', total: 1, text: 'ー夫結石及び氷管結石りー' }, w);
      const r3 = otsuRowItems({ n: 1, cat: '感染症及び寄生虫症', total: 239, text: 'その他の細菌性食中毒,他に分類されないもの(1) ヘルペスウイルス[単純ヘルペス]感染症(1)' }, w);
      const hei = cleanOcrHei('医療事情\\n-134-\\nChildren_Hospital の小児科 , 予約制\\nーーーー|');
      return { snapped, split: split && split.map(x => x.name), r1, r2, r3, hei, w };
    })()""")
    eq(r["snapped"], ["感染症と推定される下痢及び胃腸炎", "麦粒腫及びさん<霰>粒腫", "急性鼻咽頭炎[かぜ]<感冒>", "ヘルペスウイルス[単純ヘルペス]感染症", "非器質性睡眠障害", "過敏性腸症候群", "結膜炎"], "病名の読み誤りを正式な名前に")
    eq(r["split"], ["声帯及び喉頭の疾患,他に分類されないもの", "胃炎及び十二指腸炎"], "つながった病名を分ける")
    eq([[x["name"], x["count"]] for x in r["r1"]], [["急性鼻咽頭炎[かぜ]<感冒>", 5], ["喘息", 1], ["急性咽頭炎", 1]], "「(11)」「(り」を件数の欄（7）に合わせる")
    eq([[x["name"], x["count"], x["cat"]] for x in r["r2"]], [["腎結石及び尿管結石", 1, "腎尿路生殖器系の疾患"]], "件数の括弧が読めない病名に、行の件数を入れる")
    eq(sum(x["count"] for x in r["r3"]), 2, "件数の欄の読み誤り（239）は使わない")
    eq(r["hei"], "医療事情\nChildren Hospital の小児科、予約制", "丙表のOCRのごみを除く")


@test("簡素化：タブは13個（12-28 からまとめずに1つずつ）、上の帯はバックアップと対象月だけ、地図のおまけ機能なし、詳しい分析・詳細設定は閉じておく、使われ方をこのPCの中だけで数える")
def t_simplify(browser, base):
    app = App(browser, base, "")
    try:
        vis = app.js("[...document.querySelectorAll('#tabs button[data-page]')].filter(b => b.offsetParent).map(b => b.dataset.page)")
        eq(vis, ["import", "dashboard", "stats", "trend", "map", "summary", "junkai", "transfer", "evac", "hogo", "report", "ai", "settings"], "見えるタブ")
        hdr = app.js("[...document.querySelectorAll('.head-right > *')].filter(e => e.offsetParent).map(e => e.id || e.className)")
        eq(hdr, ["backupTop", "month-pick"], "上の帯のボタン")
        # 12-28：まとめたタブ（中の切り替え）はやめ、邦人対応・異動・推移・AI分析もそれぞれのタブで開く
        for sub in ["hogo", "transfer", "trend", "ai"]:
            app.tab(sub); eq(app.js("[page, document.querySelector('#tabs button.active').dataset.page, !!document.querySelector('main > .subnav')]"), [sub, sub, False], f"{sub} のタブ")
        app.tab("map"); app.page.wait_for_timeout(500)
        ok(not app.js("!!document.querySelector('#tourBtn, #lapseBtn, #sndBtn, .tour-note, [data-k=planes]')"), "地図にツアー・タイムラプス・音・飛行機が残っている")
        app.js("(savePref('advSettingsOpen', false), savePref('advStatsOpen', false), 0)")
        app.tab("settings")
        ok(not app.js("document.querySelector('#advSettings').open"), "詳細設定がはじめから開いている")
        top = app.js("[...document.querySelectorAll('main > .card h3')].map(h => h.textContent)")
        ok(any("自分の公館" in t for t in top) and any("バックアップ" in t for t in top) and any("使い方" in t for t in top) and not any("OCR" in t for t in top), f"設定の上に出るカード: {top}")
        ok(not app.js("!!document.querySelector('#anCommons')"), "国歌の録音の設定が残っている")
        ok(app.js("!!document.querySelector('#advSettings #ocrTest') && !!document.querySelector('#advSettings #usageReset')"), "詳細設定の中にOCR・使われ方がない")
        u = app.js("loadUsage()")
        ok(u and u["tabs"].get("hogo", 0) >= 1 and u["tabs"].get("settings", 0) >= 1, f"使われ方にタブが数えられていない: {u}")
        ok(not any(k for k in u["actions"] if "ケニア" in k or "タイ" in k), "使われ方に公館名が入っている")
        app.js("(localStorage.removeItem('geppou.usage'), 0)")
        # タブは絵だけ。名前は絵にカーソルを合わせると吹き出しで出る（読み上げは名前）
        tb = app.js("""(() => { const b = document.querySelector('#tabs button[data-page="evac"]'); const l = b.querySelector('.tlab');
            return { w: Math.round(l.getBoundingClientRect().width), tip: b.dataset.tip, aria: b.getAttribute('aria-label'), title: b.getAttribute('title'), op: getComputedStyle(b, '::after').opacity }; })()""")
        app.tab("dashboard"); app.tab("evac")
        tb = app.js("""(() => { const b = document.querySelector('#tabs button[data-page="evac"]'); const l = b.querySelector('.tlab');
            return { w: Math.round(l.getBoundingClientRect().width), tip: b.dataset.tip, aria: b.getAttribute('aria-label'), title: b.getAttribute('title'), op: getComputedStyle(b, '::after').opacity, art: !!b.querySelector('.tart svg') }; })()""")
        ok(tb["art"] and "緊急移送" in tb["tip"], f"タブの絵（色のタイル）・吹き出しの名前（ページを移っても元の名前）: {tb}")
        # 横長のタブ（12-01）：絵＋短い名前を見せ、画面の横幅いっぱいに並べる。読み上げは正式な名前
        ok(tb["w"] > 20 and "緊急移送" in tb["aria"] and not tb["title"], f"タブの名前が見えない・読み上げの名前がない: {tb}")
        tw = app.js("(() => { const t = document.querySelector('#tabs').getBoundingClientRect(), tp = document.querySelector('.topbar').getBoundingClientRect(); return [t.width, tp.width]; })()")
        ok(tw[0] > tw[1] * 0.8, f"タブが横幅いっぱいに並んでいない: {tw}")
        app.page.hover('#tabs button[data-page="junkai"]'); app.page.wait_for_timeout(600)
        tip = app.js("""(() => { const b = document.querySelector('#tabs button[data-page="junkai"]'); const s = getComputedStyle(b, '::after');
            const sub = (document.querySelector('main > .subnav') || document.querySelector('main')).getBoundingClientRect(), br = b.getBoundingClientRect();
            return { op: s.opacity, tipBottom: br.top + parseFloat(s.top) + parseFloat(s.height), activeTip: getComputedStyle(document.querySelector('#tabs button.active'), '::after').display, subTop: sub.top, btnTop: br.top }; })()""")
        # 名前が見えているので吹き出しは出さない（中の切り替えにもかぶらない）
        ok(tip["activeTip"] == "none" and getattr(__import__("math"), "isnan")(tip["tipBottom"]) or tip["tipBottom"] <= tip["subTop"], f"吹き出し: {tip}")
        # 上の帯（アプリの絵・バックアップ・対象月）と、その下の横長のタブの1行。合わせて 110px 以下
        hb = app.js("[Math.round(document.querySelector('.topbar').getBoundingClientRect().height), !!document.querySelector('.topbar #tabs')]")
        ok(hb[0] <= 110 and hb[1], f"上の帯が高すぎる・タブが帯の中にない: {hb}")
        # 相談・面談：病名ではないもの（高ストレス者面談など）は保健サービス、病名の相談は病名の分類。オスグッド病は筋骨格
        eq(app.js("['高ストレス者面談', '長時間労働面談', '復職面談', 'うつ病相談', 'オスグッド病'].map(n => shortCat(classify(n)))"),
           ["検診・予防接種等(Z)", "検診・予防接種等(Z)", "検診・予防接種等(Z)", "精神・行動", "筋骨格"], "相談・面談・オスグッド病の分類")
        # 11-22：検査の陽性所見は症状・徴候、接種後の発熱は副反応（黄熱ワクチンは予防接種のまま）、部位＋浮腫は部位、肘部管症候群は神経
        eq(app.js("['便潜血陽性', '予防接種後の発熱', '黄熱ワクチン', '黄斑浮腫', '肘部管症候群'].map(n => shortCat(classify(n)))"),
           ["症状・徴候", "外傷・中毒", "検診・予防接種等(Z)", "眼", "神経"], "11-22の分類")
        eq(app.js("['化学物質による皮膚炎', '硬膜外麻酔', '麻酔薬アレルギー', '爪周囲炎', '創感染', '帰国後の不適応'].map(n => shortCat(classify(n)))"),
           ["皮膚", "検診・予防接種等(Z)", "外傷・中毒", "皮膚", "外傷・中毒", "精神・行動"], "11-23の分類")
    finally:
        app.close()
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.js("(savePref('advStatsOpen', false), 0)")
        app.tab("stats"); app.page.wait_for_selector("#advStats #fsCard", state="attached", timeout=10000)
        ok(not app.js("document.querySelector('#advStats').open"), "詳しい分析がはじめから開いている")
        ok(not app.js("loadUsage()"), "デモ中も使われ方を数えている")
        # 1366×768（高さ820px以下）でも、デモの帯の「デモを終える」が見え、帯は本文と同じ左の位置
        app.page.set_viewport_size({"width": 1366, "height": 768}); app.tab("dashboard")
        ok(app.page.is_visible("#demobar [data-demo-exit]"), "1366×768 で「デモを終える」が見えない")
        ok(app.js("!!document.querySelector('.topbar #demobar')"), "デモの印が上の帯に入っていない")
        # レポート作成：最初の画面（スクロールしない）で作成のボタンが見える。設定の「デモを終える」は上の帯だけ
        app.tab("report"); app.page.evaluate("scrollTo(0, 0)"); app.page.wait_for_timeout(300)
        ok(app.js("(() => { const b = document.querySelector('#mk').getBoundingClientRect(); return b.top >= 0 && b.bottom <= innerHeight; })()"), "1366×768 のレポート作成の最初の画面に「PDFで作成」が見えない")
        app.tab("settings"); eq(app.js("document.querySelectorAll('main [data-demo-exit], main #setDemo').length"), 0, "設定の中に「デモを終える」が残っている")
    finally:
        app.close()


@test("取り込み：このタブのどこにドロップしても月報を読み込む（提出状況の表の上でも）。配置表の欄は配置表のまま")
def t_drop_anywhere(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.tab("import"); app.page.wait_for_selector("#submitCard", timeout=20000)
        n0 = app.js("pending.length")
        ok(app.js("""(() => { const dt = new DataTransfer(); dt.items.add(new File(['%PDF-1.4'], 'ケニア_202608_月報.pdf', {type: 'application/pdf'}));
            const t = document.querySelector('#submitCard table') || document.querySelector('#submitCard');
            const over = new DragEvent('dragover', {dataTransfer: dt, bubbles: true, cancelable: true}); t.dispatchEvent(over);
            const ok1 = over.defaultPrevented && document.querySelector('main').classList.contains('dropall');
            t.dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}));
            return ok1; })()"""), "提出状況の表の上でドラッグしても、取り込みの案内が出ない")
        app.page.wait_for_function(f"pending.length > {n0}", timeout=10000)
        ok(app.js("pending.some(p => p.file.name === 'ケニア_202608_月報.pdf')"), "提出状況の表の上にドロップした月報が一覧に入らない")
        ok(not app.js("document.querySelector('main').classList.contains('dropall')"), "ドロップ後も案内が残る")
        # ほかのタブではドロップを受け付けない
        app.tab("stats")
        ok(not app.js("""(() => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'a.pdf')); const e = new DragEvent('dragover', {dataTransfer: dt, bubbles: true, cancelable: true});
            document.querySelector('main').dispatchEvent(e); return e.defaultPrevented; })()"""), "取り込み以外のタブでドロップを受け付けている")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("サマリー：全公館のサマリーを1つの Word にまとめて保存できる（書き換えた内容も先に保存）")
def t_sum_docx(browser, base):
    import docx as pydocx
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.tab("summary"); app.page.wait_for_selector(".sumcard textarea", state="attached", timeout=20000)
        app.page.select_option("#sreg", "アジア"); app.page.wait_for_timeout(400)
        post = app.js("document.querySelector('.sumcard').dataset.post")
        app.js("(() => { const t = document.querySelector('.sumcard textarea'); t.value = '受診者数：テストで書き換えた行'; })()")
        app.js("(() => { window._docx = null; window.savePdfAs = async (b, n) => { window._docx = { b, n }; return n; }; return 0; })()")
        app.page.click("#sumDocx")
        app.page.wait_for_function("window._docx", timeout=30000)
        name = app.js("window._docx.n")
        ok(name.endswith(".docx") and "公館別サマリー" in name and "アジア" in name, f"Wordのファイル名: {name}")
        b64 = app.js("""async () => { const u8 = new Uint8Array(await window._docx.b.arrayBuffer()); let s = ''; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000)); return btoa(s); }""")
        d = pydocx.Document(io.BytesIO(base64.b64decode(b64)))
        text = "\n".join(p.text for p in d.paragraphs)
        ok("公館別サマリー" in text and post in text and "テストで書き換えた行" in text, "Wordにサマリー（書き換えた内容）が入らない")
        ok(app.js(f"getReport(state.month || curMonth(), {json.dumps(post, ensure_ascii=False)}).summary").startswith("受診者数：テストで書き換えた行"), "書き換えた内容が保存されていない")
        ok("ケニア" not in text, "選んだ地域（アジア）以外の公館が入っている")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()


@test("緊急移送のPDFに丙表の記載（(2)邦人保護・(3)緊急移送の項）を載せる")
def t_evac_pdf_note(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        c = app.js("caseFromSentence('館員が交通事故で骨盤を骨折し、南アフリカへエアアンビュランスで緊急移送した。', 'マラウイ', 'evac', '手術を受け回復した。')")
        ok("手術を受け回復した" in c["detail"], "次の文（転帰）が記載に入らない")
        # 段落をまるごと：文の前後（経緯・費用など）も記載に入る。別の段落は入らない
        hei = "(1) 緊急移送\n館員の家族が高熱を出し、現地病院に入院した。\n症状が改善しないため、\n南アフリカへエアアンビュランスで緊急移送した。\n費用は保険で支払われた。\n\n(2) 感染症\n市内でデング熱が増えている。"
        cs = app.js(f"detectCases({json.dumps(hei, ensure_ascii=False)}, 'マラウイ').filter(c => c.type === 'evac')")
        ok(len(cs) == 1, f"移送が1件にならない: {cs}")
        d = cs[0]["detail"] if cs else ""
        ok("高熱" in d and "費用は保険" in d and "症状が改善しないため" in d, f"段落全体が記載に入らない: {d}")
        ok("デング" not in d, f"別の段落まで記載に入った: {d}")
        # 丙表の「(2) 邦人保護」「(3) 緊急移送」の項だけを抜き出す（他の項の文は入らない・番号は問わない）
        hei = ("(1) 医療事情\n市内でコレラが増えており、ケニアへ移送する例もあると聞く。\n"
               "(2) 邦人保護\n邦人旅行者が交通事故で受傷し、現地病院に入院した。\n大使館が家族へ連絡した。\n"
               "(3) 緊急移送\n館員が急性心筋梗塞を発症した。\n・南アフリカへエアアンビュランスで緊急移送した。\n・カテーテル治療を受け回復した。\n"
               "(4) その他\n停電が続いている。")
        cs = app.js(f"detectCases({json.dumps(hei, ensure_ascii=False)}, 'マラウイ')")
        ev = [c for c in cs if c["type"] == "evac"]; hg = [c for c in cs if c["type"] == "hogo"]
        ok(len(ev) == 1 and ev[0]["dest"] == "南アフリカ共和国", f"(3)緊急移送の項から移送が1件にならない: {cs}")
        d = ev[0]["detail"] if ev else ""
        ok("急性心筋梗塞" in d and "回復した" in d and "コレラ" not in d and "停電" not in d and "邦人旅行者" not in d, f"緊急移送の記載が(3)の項だけになっていない: {d}")
        ok(len(hg) == 1 and "家族へ連絡" in hg[0]["detail"] and "心筋梗塞" not in hg[0]["detail"], f"邦人保護の記載が(2)の項だけになっていない: {hg}")
        # 「(4) 巡回健診」の項は巡回健診として読む（「巡回」の語がない行も・他の項の国名は拾わない）
        hei2 = hei.replace("(4) その他\n停電が続いている。", "(4) 巡回健診\n11/3〜11/7 ルワンダで館員の健康診断を実施した。\n(5) その他\n停電が続いている。")
        js_ = app.js(f"detectJunkai({json.dumps(hei2, ensure_ascii=False)}, 'マラウイ').map(j => [j.from, j.dest, j.period])")
        ok(js_ == [["マラウイ", "ルワンダ", "11/3〜11/7"]], f"(4)巡回健診の項から巡回を読まない／他の項の国を拾った: {js_}")
        cs2 = app.js(f"detectCases({json.dumps(hei2, ensure_ascii=False)}, 'マラウイ')")
        ok(all("ルワンダ" not in c["detail"] for c in cs2), "巡回健診の項が緊急移送・邦人保護の記載に入った")
        t = app.js("async () => (await periodBlocks('2026-08', 12, new Set(['evac']), { label: '', scope: '' })).map(e => e.textContent).join('\\n')")
        ok("丙表の記載" in t and "エアアンビュランス" in t, "PDFの緊急移送の章に症例ごとの丙表の記載がない")
        ok("移送先" not in t and "記載なし" not in t, "緊急移送の表に、拾えない欄（移送先・手段など）や「記載なし」が残っている")
    finally:
        app.close()


@test("提出状況：新しい月を左に（取り込みタブの表・PDFの○×表）")
def t_submit_newest_left(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        app.tab("import"); app.page.wait_for_selector("#submitCard table", timeout=20000)
        hs = app.js("[...document.querySelectorAll('#submitCard thead th.num')].map(th => th.textContent)")
        ok(len(hs) >= 2 and hs[0] > hs[-1], f"取り込みタブの提出状況で、左が最新の月になっていない: {hs}")
        t = app.js("""async () => (await submitBlocks(spanMonths('2026-08', 6), '2026-08')).map(e => e.outerHTML).join('')""")
        i8, i3 = t.find(">8</th>"), t.find(">3</th>")
        ok(i8 >= 0 and i3 >= 0 and i8 < i3, "PDFの○×表で、左が最新の月になっていない")
    finally:
        app.close()


@test("開いたときの対象月は、月報のある最新の年月（前に選んだ月は使わない）")
def t_open_latest_month(browser, base):
    app = App(browser, base)
    try:
        app.page.wait_for_function("window.appReady", timeout=30000)
        ms = app.js("[...new Set(Object.values(state.reports).map(r => r.month))].sort()")
        if len(ms) >= 2:
            app.page.select_option("#month", ms[0])
            app.page.reload(); app.page.wait_for_function("window.appReady", timeout=30000)
            eq(app.js("curMonth()"), ms[-1], "開き直しても前に選んだ月のまま")
        eq(app.js("latestMonth()"), ms[-1] if ms else None, "最新の月")
    finally:
        app.close()


@test("OCR：医務官名の読み誤りを、配置表・同じ公館のほかの月報の名前に合わせる")
def t_ocr_snap_officer(app):
    r = app.js("""() => { const keep = state.rosters; state.rosters = { '2018-04': [{ post: 'エクアドル', officer: '架空 尚子', staffed: true }] }; clearCaches();
        try { return [snapOfficer('エクアドル', '2018-07', '架空省子'), snapOfficer('エクアドル', '2018-07', '|  m 空尚子'),
          snapOfficer('ケニア', '2018-07', '|  m 下功', [['見本 下功', '2018-05', 1]]), snapOfficer('ケニア', '2018-07', '全然違う名前', [['見本 下功', '2018-05', 1]])]; }
        finally { state.rosters = keep; clearCaches(); } }""")
    eq(r, ["架空 尚子", "架空 尚子", "見本 下功", "全然違う名前"], "医務官名を合わせる")


@test("OCR：崩れた件数の印を直す（(D)・(り・閉じ括弧なし）。ICDコードの範囲や罫線を病名に入れない。スキャンの月報をまとめてOCRにかける案内")
def t_ocr_fix_counts(app):
    r = app.js("""() => [ocrFixCounts('急性咽頭炎 (D)'), ocrFixCounts('非器質性睡眠障害 (り'), ocrFixCounts('その他の腸の機能障害 (2'),
        ocrFixCounts('血液 (D50-D89)'), ocrFixCounts('(KO0-K93。歯の障害 (1)'), ocrFixCounts('ーー新生物'),
        needsOcr({ srcFile: {}, ocr: false, warnings: ['OCRテキストなし（要目視）: p.1'] }), needsOcr({ srcFile: {}, ocr: true, warnings: [] })]""")
    eq(r, ["急性咽頭炎(1)", "非器質性睡眠障害(1)", "その他の腸の機能障害(2)", "血液 ", "歯の障害 (1)", "新生物", True, False], "OCRの直し")


@test("医務官ごとの異動先：同じ月に2つの公館に名前があっても、行ったり来たりしない（同じ公館が繰り返し出ない）")
def t_officer_path_noflip(app):
    r = app.js("""() => { const keep = state.rosters, R = (rows) => rows.map(([post, officer]) => ({ post, officer, staffed: true }));
        state.rosters = {
          '2023-01': R([['サウジアラビア', '架空 太郎'], ['ミャンマー', '見本 次郎']]),
          '2023-02': R([['サウジアラビア', '架空 太郎'], ['ミャンマー', '架空 太郎']]),
          '2023-03': R([['サウジアラビア', '架空 太郎'], ['ミャンマー', '架空 太郎']]),
          '2023-04': R([['サウジアラビア', '試験 花子'], ['ミャンマー', '架空 太郎']]),
          '2023-05': R([['サウジアラビア', '架空 太郎'], ['ミャンマー', '架空 太郎']]),
          '2023-06': R([['サウジアラビア', '試験 花子'], ['ミャンマー', '架空 太郎']]) };
        clearCaches();
        try { return officerPaths().find(o => o.name === '架空 太郎').posts.map(x => x.post); } finally { state.rosters = keep; clearCaches(); } }""")
    eq(r, ["サウジアラビア", "ミャンマー"], "行ったり来たりしている")


@test("日替わりチェック（10人・11/09）の指摘：保健サービスは Z・分類・7地域にそろえる・PDFの表を切らない・地図を寄せる・地図の初めの表示・自分の公館・AIの入口・概況の数字")
def t_daily_1109(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        r = app.js("""async () => {
            const names = ['メンタルヘルスチェック', '栄養指導', '熱中症予防', '結核接触者健診', '大腿骨頸部骨折', '重症熱性血小板減少症候群', '身体症状症', '耳下腺炎', '流行性耳下腺炎', '急性喉頭蓋炎', '窒息', 'ライム病', '心肥大', '痛み', '褥瘡', '肘内障', 'パーソナリティ障害', '狂犬病曝露後予防'];
            const cls = names.map(n => shortCat(classify(n)));
            const regs = REGIONS.slice(), rg = [regionOf('ブラジル'), regionOf('フィジー'), regionOf('アメリカ合衆国')];
            const anyOld = Object.values(state.reports).some(x => x.region === '米州' || x.region === 'アジア・大洋州');
            const lay = await withRegions(['大洋州'], async () => scopedMap(mapLayout(620, true, true)).geo);
            const ov = (await periodBlocks('2026-08', 12, new Set(['overview']), { label: '', scope: '' })).map(e => e.textContent).join('\\n');
            return { cls, regs, rg, anyOld, lon: lay.lonaxis && lay.lonaxis.range, lat: lay.lataxis && lay.lataxis.range, ov, mapOpt: { ...mapOpt } };
        }""")
        eq(r["cls"], ["検診・予防接種等(Z)"] * 4 + ["外傷・中毒", "感染症", "精神・行動", "消化器", "感染症", "呼吸器", "外傷・中毒", "感染症", "循環器", "症状・徴候", "皮膚", "外傷・中毒", "精神・行動", "検診・予防接種等(Z)"], "分類")
        eq(r["regs"], ["アフリカ", "アジア", "大洋州", "ヨーロッパ", "中東", "北米", "中南米"], "地域が7つになっていない")
        eq(r["rg"], ["中南米", "大洋州", "北米"], "公館の地域")
        ok(not r["anyOld"], "月報の地域に米州・アジア・大洋州が残っている")
        ok(r["lon"] and r["lat"] and r["lat"][0] < -10 and r["lat"][1] < 40, f"PDFの地図が大洋州に寄っていない: {r['lon']} {r['lat']}")
        ok("提出は毎月" in r["ov"] and "受診者数は月" in r["ov"], "概況の数字が範囲の文になっていない: " + r["ov"][:300])
        ok(r["mapOpt"]["disease"] and not r["mapOpt"]["labels"] and not r["mapOpt"]["planes"], "世界地図の初めの表示が多すぎる")
        # PDFの表：数行だけ次のページに残さない
        pages = app.js("""() => { const host = rp.el('div', 'rp-host'); document.body.appendChild(host);
            try { const blocks = [rp.H('見出し', 1)];
              for (let i = 0; i < 26; i++) blocks.push(rp.P('段落の文章 ' + i));
              blocks.push(rp.H('表', 2)); blocks.push(rp.TABLE(['a', 'b'], Array.from({ length: 12 }, (_, i) => [String(i), 'x'])));
              const pg = paginate(blocks, host, 'ヘッダー');
              return pg.map(p => p.querySelectorAll('tbody tr').length); } finally { host.remove(); } }""")
        ok(all(n == 0 or n >= 6 for n in pages) and sum(pages) == 12, f"表が数行だけ別のページに分かれる: {pages}")
        # 自分の公館：統計・サマリー・推移
        app.js("savePref('homePost', 'ケニア')")
        app.tab("summary")
        ok(app.page.locator('#sreg option[value="@home"]').count() == 1, "サマリーに自分の公館の選択がない")
        # AIの入口は ① 公館サマリー → ② 概況 の順（概況は公館サマリーを先に作ると精度が上がる）
        eq(app.js("[...document.querySelectorAll('details.aisum')].map(d => d.id)"), ["aisum", "ovCard"], "AIの入口の順")
        ok(app.page.locator("#ovStart, #aisStart, .aichoice").count() == 0, "AIの入口が2重に残っている")
        app.page.click("#ovCard > summary"); ok(app.js("document.querySelector('#ovCard').open"), "概況の欄が開かない")
        ok("先に" in app.page.inner_text("#ovHint") and "公館ごとのサマリー" in app.page.inner_text("#ovHint"), "概況の欄で、公館サマリーを先に作るよう促していない")
        app.page.click("#ovGoAis"); ok(app.js("document.querySelector('#aisum').open && !document.querySelector('#ovCard').open"), "「① を開く」で公館サマリーの欄が開かない")
        app.tab("trend")
        ok(app.page.locator('#treg option[value="@home"]').count() == 1, "推移に自分の公館の選択がない")
        app.tab("stats")
        ok(app.page.locator("[data-fshome]").count() == 1, "統計に自分の公館のボタンがない")
    finally:
        app.close()


@test("日替わりチェック（循環器内科・麻酔科・内科）の指摘：1公館で精神の病名を出さない・PDFの地域名・ワクチンの副反応・内訳のその他・心血管の群・分類・自分の公館")
def t_daily_cv_an(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        r = app.js("""async () => {
            const names = ['急性冠症候群', 'QT延長症候群', 'エコノミークラス症候群', 'がん性疼痛', '急性呼吸窮迫症候群', '低ナトリウム血症', 'DIC', 'バセドウ病', '橋本病', '尿管結石', '予防接種後副反応', '接種部位の腫脹', 'ペースメーカー'];
            const cls = names.map(n => shortCat(classify(n)));
            const cvd = WATCH_GROUPS.find(g => g[0].startsWith('心血管'))[1];
            const cv = ['急性冠症候群', '房室ブロック', '肥大型心筋症', '大動脈弁狭窄症', '閉塞性動脈硬化症', '神経ブロック'].map(n => cvd({ n, c: classify(n) }));
            const sub = [subcatOf(RESP_CAT, { n: '上気道炎' }), subcatOf(INF_CAT, { n: '腸管感染症', c: INF_CAT }), subcatOf(INF_CAT, { n: '皮膚糸状菌症', c: INF_CAT })];
            PRIV_MENTAL = true;
            let one;
            try { one = (await withRegions([], () => periodBlocks('2026-08', 12, new Set(['diseases']), { label: '', scope: '' }), ['ケニア'])).map(e => e.textContent).join('\\n'); } finally { PRIV_MENTAL = false; }
            const ai = aiText('2026-08', new Set(['top', 'cats']), { regions: [], posts: ['ケニア'] });
            const split = await withRegions(['中南米', '北米'], () => withSplitRegions(() => periodBlocks('2026-08', 12, new Set(['diseases']), { label: '', scope: '' })));
            const sp = split.map(e => e.textContent).join('\\n');
            savePref('homePost', 'ケニア');
            return { cls, cv, sub, one, ai, sp, regsAfter: REGIONS.slice() };
        }""")
        eq(r["cls"], ["循環器", "循環器", "循環器", "症状・徴候", "呼吸器", "内分泌・代謝", "血液", "内分泌・代謝", "内分泌・代謝", "腎尿路生殖器", "外傷・中毒", "外傷・中毒", "検診・予防接種等(Z)"], "分類")
        eq(r["cv"], [True, True, True, True, True, False], "心血管・脳血管疾患の群")
        eq(r["sub"], ["かぜ・上気道", "消化管・水系の感染症", "皮膚の感染症（白癬・疥癬・帯状疱疹など）"], "内訳がその他になる")
        one = r["one"].replace("精神・行動、妊娠・出産の病名・件数は示していません", "")
        ok("不眠" not in one and "精神・行動" not in one and "3つ未満" in r["one"], "1公館のPDFに精神・行動の病名が出る: " + one[:1500])
        ai = r["ai"].replace("精神・行動、妊娠・出産の病名・件数は示していません", "")
        ok("不眠" not in ai and "適応障害" not in ai and "精神・行動" not in ai, "1公館のAI用テキストに精神・行動の病名が出る")
        ok("中南米" in r["sp"] and "米州" not in r["sp"], "PDFの地域名が米州のまま")
        eq(r["regsAfter"], ["アフリカ", "アジア", "大洋州", "ヨーロッパ", "中東", "北米", "中南米"], "地域の一覧（7地域のまま）")
        app.tab("dashboard")
        ok("自分の公館：ケニア" in app.page.inner_text("#main"), "ダッシュボードに自分の公館のカードがない")
    finally:
        app.close()


@test("日替わりチェック（救急科・感染症科・公衆衛生）の指摘：ワクチンを病気に数えない・移送先の国・移送の理由と手段・報告なしの記載・季節の注意・地域内の国名・分類")
def t_daily_er_inf(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        _daily_er_inf(app)
    finally:
        app.close()


def _daily_er_inf(app):
    r = app.js("""async () => {
        const names = ['A型肝炎ワクチン接種', 'インフルエンザ予防接種', 'COVID-19ワクチン接種', '黄熱ワクチン', '熱射病', '脳振盪', 'ハチ刺症', '急性腹症', '吐血', 'Q熱', '中東呼吸器症候群', '禁煙指導', '長時間労働面接', '頸肩腕症候群'];
        const cls = names.map(n => shortCat(classify(n)));
        const grp = ['A型肝炎ワクチン接種', 'COVID-19ワクチン接種'].map(groupOf);
        const yf = WATCH_GROUPS[0][1]({ n: '黄熱ワクチン', c: Z }), mal = WATCH_GROUPS[0][1]({ n: 'マラリア', c: classify('マラリア') });
        const haiti = caseFromSentence('館員家族が重症の胃腸炎で脱水となり、民間機に医務官が付き添いマイアミへ移送した。', 'ハイチ', 'evac');
        const per = (await withRegions([], () => periodBlocks('2026-08', 12, new Set(['overview', 'evac', 'hogo']), { label: '', scope: '' }), ['ペルー'])).map(e => e.textContent).join('\\n');
        const evp = (await periodBlocks('2026-08', 12, new Set(['evac']), { label: '', scope: '' })).map(e => e.textContent).join('\\n');
        const ex = (await withRegions(['アフリカ'], () => statsBlocks('2026-08', 12, ['excess', 'spread']), [])).map(e => e.textContent).join('\\n');
        return { cls, grp, yf, mal, dest: haiti && haiti.dest, per, evp, ex, kpi: (await (async () => { casesAll = true; await pageCases('evac'); const t = document.querySelector('#main, main').textContent; casesAll = false; return t; })()) };
    }""")
    eq(r["cls"], ["検診・予防接種等(Z)"] * 4 + ["外傷・中毒"] * 3 + ["症状・徴候", "消化器", "感染症", "感染症", "検診・予防接種等(Z)", "検診・予防接種等(Z)", "筋骨格"], "分類")
    eq(r["grp"], ["予防接種", "予防接種"], "ワクチンが病名のまとめで病気になる")
    ok(not r["yf"] and r["mal"], "黄熱ワクチンが蚊媒介感染症に入る")
    eq(r["dest"], "アメリカ合衆国", "移送先が総領事館の名前")
    ok("緊急移送・邦人援護の報告はなかった" in r["per"], "報告がないことが書かれない")
    ok("理由（疾病分類）" in r["evp"] and "手段：" in r["evp"], "PDFの緊急移送に理由・手段の内訳がない")
    ok("理由（疾病分類）" in r["kpi"] and "手段" in r["kpi"], "緊急移送タブに理由・手段がない")
    ok("季節の影響に注意" in r["ex"], "いつもより多い病名に季節の注意がない: " + r["ex"][:600])
    ok("アフリカの" in r["ex"] and "ほか" in r["ex"], "地域内で国名が出ない")


@test("日替わりチェックの指摘への対応：感染症の範囲・広がりの国名・全期間のいつもより多い病名・季節の注意・在籍人数の年月・AI用テキストの疫学指標・表記ゆれ")
def t_daily_fixes(app):
    r = app.js("""async () => {
        const keepHc = state.headcount;
        state.headcount = { 'ケニア': [{ from: '2026-07', staff: 10, family: 0 }, { from: '2026-08', staff: 20, family: 0 }] };
        try {
            const t = (await statsBlocks('2026-08', 0, ['trend', 'spread', 'rate', 'occ', 'watch'])).map(e => e.textContent).join('\\n');
            return { t, inf: isInfectious('胃腸炎', '消化器系の疾患'), hc7: headcountOf('ケニア', '2026-07').staff, hc8: headcountOf('ケニア', '2026-08').staff,
                ai: aiText('2026-08', new Set(ALL_SECS)), kenya: resolvePlace('ケニヤ'), kor: countryJa('KOR') };
        } finally { state.headcount = keepHc; } }""")
    ok(r["inf"], "胃腸炎を感染症として数えない")
    eq([r["hc7"], r["hc8"]], [10, 20], "在籍人数を月ごとにその時点の値で使う")
    ok("報告のあった国・地域" in r["t"] and "丙表で流行・増加の報告" in r["t"], "広がりの表に国名・丙表の列がない")
    ok("職員だけの数ではありません" in r["t"], "産業保健の指標に、病気の件数が受診者全体だという説明がない")
    ok("注目する疾患群" in r["ai"] and "産業保健の指標" in r["ai"], "AI用テキストに疫学・産業保健の指標がない")
    eq(r["kenya"], "ケニア", "表記ゆれ（ケニヤ）")
    eq(r["kor"], "韓国", "地図の国名を一覧と同じ短い名前に")


@test("PDFレポート：統計分析の新しいグラフ（いつもより多い病名・感染症の推移・前年同月・公館別）")
def t_pdf_newstats(app):
    r = app.js("""async () => {
        const txt = async (span, items) => (await withRegions([], () => statsBlocks('2026-08', span, items), [])).map(b => b.textContent).join('\\n');
        const a = await txt(1, ['excess', 'infect', 'yoy', 'posts']);
        // 2年分の同じ月があるときは前年同月を比べる（あとで元に戻す）
        const keep = state.reports, add = {};
        for (const r of Object.values(keep)) { const mm = (Number(r.month.slice(0, 4)) - 1) + r.month.slice(4); add[mm + '|' + r.post] = {...r, month: mm}; }
        state.reports = Object.assign({}, keep, add); clearCaches();
        const b = await txt(1, ['excess', 'yoy']);
        const items = STAT_ITEMS.map(x => x[0]);
        state.reports = keep; clearCaches();
        return [a, b, items]; }""")
    a, b, items = r
    ok("いつもより多い病名" in a and "主な感染症の月ごとの推移" in a and "公館別の受診者数" in a, "見出しがない: " + a[:300])
    ok("2年分そろっていない" in a, "前年のデータがないときの説明がない")
    ok("前年同月との比較" in b and "そろっていない" not in b and "前の年の同じ月" in b, "前年同月と比べていない: " + b[:300])
    ok("corr" not in items, "受診者数と実患件数の相関がレポートの統計に残っている")
    # 医務官の人数：フランス・タイは2人、アメリカ・南アフリカはメンタル空席で1人。配置表に2つの欄があれば名前のある人数
    eq(app.js("(() => { const keep = state.rosters; state.rosters = {}; const r = ['フランス', 'タイ', 'アメリカ合衆国', '南アフリカ共和国', 'サンパウロ総領事館', 'ケニア'].map(p => doctorCount(p, '2026-08')); state.rosters = keep; return r; })()"), [2, 2, 1, 1, 1, 1], "医務官の人数")
    eq(app.js("""(() => { const keep = state.rosters; state.rosters = {'2026-08': [{post: 'アメリカ合衆国', staffed: true, officers: [{name: '架空 一郎'}, {name: '', mental: true}]}, {post: 'ケニア', staffed: true, officers: [{name: '甲'}, {name: '乙', mental: true}]}]};
        const r = [doctorCount('アメリカ合衆国', '2026-08'), doctorCount('ケニア', '2026-08')]; state.rosters = keep; return r; })()"""), [1, 2], "配置表の欄から数える（空席は数えない）")
    t = app.js("""async () => { const keep = state.reports, k = '2026-08|フランス'; state.reports = Object.assign({}, keep, {[k]: {month: '2026-08', post: 'フランス', region: 'ヨーロッパ', staff: 40, family: 20, other: 0, total: 60, diseases: []}}); clearCaches();
        const t = (await withRegions([], () => statsBlocks('2026-08', 1, ['posts']), [])).map(b => b.textContent).join('\\n'); state.reports = keep; clearCaches(); return t; }""")
    ok("医務官の人数で割った" in t and "フランス（2人）" in t, "公館別の受診者数で2人体制を加味していない: " + t[:300])


@test("5年（60か月）：レポートとAI分析で選べ、長い期間の概況は年ごとにまとめる")
def t_five_years(app):
    ok(app.js("REPORT_SPANS.some(([k]) => k === 60)"), "レポートの期間に5年がない")
    app.tab("ai")
    ok(app.page.locator('[data-aiper="60"]').count() == 1, "AI分析の期間に5年がない")
    app.page.click('[data-aiper="60"]'); app.page.wait_for_timeout(500)
    ok("の推移" in app.page.inner_text("#aiHeadM"), "5年の推移の見出し: " + app.page.inner_text("#aiHeadM"))
    app.page.click('[data-aiper="0"]')
    t = app.js("""async () => { const keep = state.reports, add = {};
        for (const r of Object.values(keep)) for (let k = 1; k <= 4; k++) { const [y, m] = r.month.split('-').map(Number); const mm = (y - k) + '-' + String(m).padStart(2, '0'); add[mm + '|' + r.post] = {...r, month: mm}; }
        state.reports = Object.assign({}, keep, add); clearCaches();
        const bs = await periodBlocks('2026-08', 60, new Set(['overview']), {label: reportLabel('2026-08', 60), scope: '全世界', aiNotes: []});
        state.reports = keep; clearCaches(); return bs.map(b => b.textContent).join('\\n'); }""")
    ok("年ごとの受診者数" in t and "2022年" in t and "月ごとの提出公館数" not in t, "長い期間の概況を年ごとにまとめていない: " + t[:300])


@test("PDFレポート：分析の目的を選ぶと要る項目に自動でチェック。提出・記載状況の章。全医務官あての統合サマリー")
def t_report_purposes(app):
    from pypdf import PdfReader
    app.tab("report")
    # 目的を全部外すと、項目・統計の選択もすべて外れる
    app.js("document.querySelectorAll('.purmore').forEach(d => d.open = true)")   # 「ほかの目的」を開く
    app.page.check('[data-rpur="exec"]'); app.page.uncheck('[data-rpur="exec"]')
    eq(app.js("document.querySelectorAll('[data-rsec]:checked, [data-rstat]:checked, [data-rai]:checked').length"), 0, "目的を全部外しても選択が残る")
    app.page.click('[data-rspan="1"]')
    app.page.check('[data-rpur="trend"]')
    secs = app.js("[...document.querySelectorAll('[data-rsec]:checked')].map(c => c.dataset.rsec)")
    stats = app.js("[...document.querySelectorAll('[data-rstat]:checked')].map(c => c.dataset.rstat)")
    ok("stats" in secs and "visits" in secs and "summary" not in secs, f"時系列の章: {secs}")
    ok({"trend", "yoy", "infect"} <= set(stats), f"時系列の統計: {stats}")
    ok("直近12か月" in app.page.inner_text("#rpurNote"), "期間を1年以上にしない")
    app.page.check('[data-rpur="hogo"]')
    ok({"evac", "hogo"} <= set(app.js("[...document.querySelectorAll('[data-rsec]:checked')].map(c => c.dataset.rsec)")), "目的を足すと章が増える（緊急移送と邦人援護は別の項目）")
    app.page.uncheck('[data-rpur="trend"]')
    eq(sorted(app.js("[...document.querySelectorAll('[data-rsec]:checked')].map(c => c.dataset.rsec)")), ["evac", "hogo", "overview"], "目的を外すと残りの目的の分だけ")
    app.page.uncheck('[data-rpur="hogo"]')
    app.page.click("#secAll"); app.page.click("#rstatAll")   # ほかのテストのために元に戻す
    # 提出・記載状況の章
    t = app.js("async () => (await reportBlocks('2026-08', new Set(['submit']), {label: reportLabel('2026-08'), scope: '全世界'})).map(e => e.textContent).join('\\n')")
    ok("月報の提出・記載状況" in t and "提出率" in t and "記載状況" in t, "提出・記載状況の章: " + t[:300])
    t = app.js("async () => (await periodBlocks('2026-08', 3, new Set(['submit']), {label: reportLabel('2026-08', 3), scope: '全世界', aiNotes: []})).map(e => e.textContent).join('\\n')")
    ok("期間の提出状況" in t and "3か月" in t and ("○" in t or "すべての月報がそろっています" in t), "期間の提出状況（選んだ期間）: " + t[:300])
    ok("提出／対象" in t and "医務官（最新の月）" not in t, "○×表は提出した月数を示し、最新の医務官の列は出さない")
    eq(app.js("[submitCutoff(new Date(2026, 10, 6)), submitCutoff(new Date(2026, 10, 15)), submitCutoff(new Date(2026, 10, 16)), submitCutoff(new Date(2027, 0, 20))]"),
       ["2026-09", "2026-09", "2026-10", "2026-12"], "締め切り（翌月15日）を過ぎた月まで")
    # 名前の書き方の違い（旧字体・肩書き・空白・括弧書き）も同じ医務官として1行に
    v = app.js("""async () => { const keep = ['2026-07', '2026-08'].map(m => [getReport(m, 'タイ'), getReport(m, 'タイ') && getReport(m, 'タイ').officer]);
        const r7 = getReport('2026-07', 'タイ'); if (r7) r7.officer = '試作 七美'; 
        const r8 = { ...r7, month: '2026-08', officer: '医務官 試作七美（産業医）' }; state.reports['2026-08|タイ'] = r8; clearCaches();
        try { return '医務官ごとの提出割合\\n' + (await submitBlocks(['2026-07', '2026-08'], '2026-08', 'officers')).map(e => e.textContent).join('\\n'); }
        finally { delete state.reports['2026-08|タイ']; if (r7) r7.officer = keep[0][1]; clearCaches(); } }""")
    j = v.find("医務官ごとの提出割合")
    ok(v.count("試作", j) == 1, "名前の書き方が違う同じ医務官が2行になる: " + v[j:j + 300])
    eq(app.js("[officerKey('髙橋 一郎'), officerKey('医務官 高橋一郎（産業医）'), officerKey('高橋　一郎')]"), ["高橋一郎", "高橋一郎", "高橋一郎"], "名前の比べ方")
    # 医務官ごとの提出率は、選んだときだけの章（「月報の提出・記載状況」だけでは入らない）
    ok("医務官ごとの提出割合" not in t and "見本 花子" not in t, "提出・記載状況だけで医務官ごとの提出率が入る")
    t = app.js("async () => (await periodBlocks('2026-08', 3, new Set(['offrate']), {label: reportLabel('2026-08', 3), scope: '全世界', aiNotes: []})).map(e => e.textContent).join('\\n')")
    ok("医務官ごとの提出率" in t and "期間の提出状況" not in t, "医務官ごとの提出率の章: " + t[:300])
    t = t.replace("医務官ごとの提出率", "医務官ごとの提出割合", 1)
    ok(app.page.locator('[data-rsec="offrate"]').count() == 1, "レポートの項目に医務官ごとの提出率がない")
    i = t.find("医務官ごとの提出割合")
    ok(t.count("架空 一郎", i) == 1 and ("ケニア→ウガンダ" in t[i:] or "ウガンダ→ケニア" in t[i:]), "同じ名前の医務官（異動）を1行にまとめていない: " + t[i:i + 400])
    ok("医務官ごとの提出割合" in t and "見本 花子" in t and "提出率" in t, "医務官ごとの提出割合: " + t[t.find("医務官ごと"):t.find("医務官ごと") + 300])
    # 1か月のレポートでも、直近6か月の公館×月の表（○×）が入る
    t = app.js("async () => (await reportBlocks('2026-08', new Set(['submit']), {label: reportLabel('2026-08'), scope: '全世界'})).map(e => e.textContent).join('\\n')")
    ok("期間の提出状況" in t and "1か月" in t, "1か月のレポートの提出状況: " + t[:400])
    # 全医務官あての統合サマリーの項目はなくした
    ok(app.page.locator('[data-rpur="feedback"], [data-rsec="feedback"]').count() == 0, "全医務官あての統合サマリーの項目が残っている")
    ok(app.page.locator("#fbCard").count() == 0, "公館ごとの月次サマリーが残っている")


@test("PDFレポート：緊急移送・邦人対応は報告のあるものだけ載せる")
def t_pdf_cases(app):
    # サマリー（15行には「緊急移送：特記なし」の行がある）を除いた章で確かめる
    text = "async (m) => (await reportBlocks(m, new Set(REPORT_SECTIONS.map(s => s[0]).filter(k => k !== 'summary')))).map(e => e.textContent).join('\\n')"
    aug = app.js(text, "2026-08")
    # 章は載せないが、全体概況に「報告はなかった」の1行は書く
    note = "期間中、緊急移送・邦人援護の報告はなかった（そのため緊急移送・邦人援護の章は省いた）。"
    ok(note in aug, "報告がないことが全体概況に書かれない")
    aug = aug.replace(note, "")
    for w in ["緊急移送", "邦人対応", "報告なし"]:
        ok(w not in aug, f"報告のない8月に「{w}」が載っている")
    aug_all = app.js("async (m) => (await reportBlocks(m, new Set(REPORT_SECTIONS.map(s => s[0])))).map(e => e.textContent).join('\\n')", "2026-08")
    ok("9. 公館別サマリー" in aug_all and "6. 巡回健診" in aug_all and "7. 月報の提出・記載状況" in aug_all and "8. 医務官ごとの提出率" in aug_all, "章の番号が詰まっていない（統計分析が5、緊急移送なしで巡回健診が6、提出・記載状況が7）")
    jul = app.js(text, "2026-07")
    ok("7. 緊急移送" in jul and "8. 邦人援護" in jul and "南アフリカ" in jul, "7月の緊急移送・邦人援護が別の章で載っていない")
    # 緊急移送だけを選べる
    ev = app.js("async () => (await reportBlocks('2026-07', new Set(['evac']))).map(e => e.textContent).join('\\n')")
    ok("1. 緊急移送" in ev and ". 邦人援護" not in ev, "緊急移送だけを選んだのに邦人援護が入る")
    # 以前の保存（cases）は両方の章になる
    old = app.js("async () => (await reportBlocks('2026-07', new Set(['cases']))).map(e => e.textContent).join('\\n')")
    ok("1. 緊急移送" in old and "2. 邦人援護" in old, "以前の「緊急移送・邦人対応」の選択が両方の章にならない")
    only = app.js("""async () => { const keep = state.cases; state.cases = {'2026-07': casesOf('2026-07').filter(c => c.type === 'hogo')};
        const t = (await reportBlocks('2026-07', new Set(['cases']))).map(e => e.textContent).join('\\n'); state.cases = keep; return t; }""")
    ok("1. 邦人援護" in only and "1. 緊急移送" not in only and "2. 緊急移送" not in only, "邦人援護だけのとき緊急移送の章が残る")


@test("PDFレポート：期間（3か月など）と地域を選んで作れる")
def t_pdf_period(app):
    from pypdf import PdfReader
    all_secs = "new Set(REPORT_SECTIONS.map(s => s[0]))"
    txt = lambda span, regs: app.js(f"""async () => (await withRegions({regs}, () => {span} !== 1 ? periodBlocks('2026-08', {span}, {all_secs}, {{label: reportLabel('2026-08', {span}), scope: regionsLabel({regs})}})
        : reportBlocks('2026-08', {all_secs}, {{label: reportLabel('2026-08'), scope: regionsLabel({regs})}}))).map(e => e.textContent).join('\\n')""")
    t3 = txt(3, "[]")
    ok("2026年6月〜2026年8月（3か月）" in t3, "3か月の表紙")
    ok("延べ81名" in t3, "3か月の受診者数の合計（7月35名＋8月46名）")
    ok("ケニア" in t3 and "フィリピン" in t3 and "提出月数" in t3, "公館別の期間の表")
    ok("緊急移送 1件" in t3 and "南アフリカ" in t3, "期間中の緊急移送（7月）")
    ta = txt(3, "['アフリカ']")
    ok("対象：アフリカ" in ta and "延べ56名" in ta, "アフリカだけの合計（ケニア・ウガンダ）")
    ok("フィリピン" not in ta and "タイ" not in ta, "アフリカ以外の公館が入っている")
    t1 = txt(1, "['アジア']")
    ok("2026年8月分" in t1 and "対象：アジア" in t1 and "フィリピン" in t1 and "ケニア" not in t1, "1か月・地域のレポート")
    # 個別の国を選ぶ（地域と組み合わせもできる）
    tp = app.js("""async () => (await withRegions([], () => periodBlocks('2026-08', 3, new Set(REPORT_SECTIONS.map(s => s[0])), {label: reportLabel('2026-08', 3), scope: regionsLabel([], ['ケニア'])}), ['ケニア'])).map(e => e.textContent).join('\\n')""")
    ok("対象：ケニア" in tp and "延べ38名" in tp and "ウガンダ" not in tp and "フィリピン" not in tp, "ケニアだけの3か月（18名＋20名）")
    tm = app.js("""async () => (await withRegions(['アジア'], () => reportBlocks('2026-08', new Set(['visits']), {label: reportLabel('2026-08'), scope: regionsLabel(['アジア'], ['ウガンダ'])}), ['ウガンダ'])).map(e => e.textContent).join('\\n')""")
    ok("フィリピン" in tm and "ウガンダ" in tm and "ケニア" not in tm and "アジア・ウガンダ" in tm, "地域と国の組み合わせ")
    eq(app.js("reportFileName('2026-08', 3, ['大洋州'], ['ケニア', 'ウガンダ', 'タイ'])"), "医務官月報_統合レポート_2026年6〜8月_大洋州・ケニア・ウガンダほか1.pdf", "国を選んだときのファイル名")
    t0 = txt(0, "[]")
    # 地域で絞っても、全期間はすべての月報の最初の月から（フィリピンは8月だけでも、7月からの2か月）
    ok("全期間（2026年7月〜2026年8月・2か月）" in txt(0, "['アジア']"), "地域で絞ったときの全期間")
    ok("全期間（2026年7月〜2026年8月・2か月）" in t0, f"全期間の表紙: {t0[:120]}")
    ok("延べ81名（月平均41名）であった。" in t0, "全期間の受診者数（前の期間とは比べない）")
    eq(app.js("reportFileName('2026-08', 0, [])"), "医務官月報_統合レポート_全期間（2026年8月まで）_全世界.pdf", "全期間のファイル名")
    eq(app.js("Object.keys(state.reports).length"), 6, "作成後に元のデータに戻っている")
    b64 = app.js("""async () => {
        const blob = await buildReportPdf('2026-08', new Set(REPORT_SECTIONS.map(s => s[0])), null, {span: 6, regions: ['アフリカ']});
        const u8 = new Uint8Array(await blob.arrayBuffer()); let s = '';
        for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
        return btoa(s); }""")
    r = PdfReader(io.BytesIO(base64.b64decode(b64)))
    ok(len(r.pages) >= 3, "6か月・アフリカのPDF")
    eq(app.js("reportFileName('2026-08', 6, ['北米', '中南米'])"), "医務官月報_統合レポート_2026年3〜8月_北米・中南米.pdf", "ファイル名")
    # 中身がひと目で分かるファイル名（目的・項目・年をまたぐ期間）
    eq(app.js("reportFileName('2026-08', 3, ['アフリカ'], [], ['overview', 'evac', 'hogo'])"), "医務官月報_緊急移送・邦人援護_2026年6〜8月_アフリカ.pdf", "目的のファイル名")
    eq(app.js("reportFileName('2026-08', 1, [], [], ['evac'])"), "医務官月報_緊急移送症例_2026年8月_全世界.pdf", "緊急移送だけのファイル名")
    eq(app.js("reportFileName('2026-02', 6, [], [], ['overview', 'visits', 'diseases'])"), "医務官月報_受診者数・疾病分類_2025年9月〜2026年2月_全世界.pdf", "項目と年をまたぐ期間のファイル名")
    eq(app.js("reportFileName('2026-08', 1, [], [], ['submit'])"), "医務官月報_提出・記載状況_2026年8月_全世界.pdf", "提出状況のファイル名")
    # 画面：期間と地域のボタン
    app.tab("report")
    app.page.click('[data-rspan="0"]')
    ok("全期間" in app.page.inner_text("#rspanLab"), "全期間の表示")
    # 公館別サマリーの行数（はじめは5行）
    ok("on" in app.page.get_attribute('[data-rsum="5"]', "class"), "PDFのサマリーの行数のはじめが5行でない")
    app.page.click('[data-rsum="10"]')
    eq(app.js("loadPrefs().reportSumLines"), 10, "選んだ行数を覚える")
    app.page.click('[data-rsum="5"]')
    app.page.click('[data-rspan="36"]')
    ok("36か月" in app.page.inner_text("#rspanLab"), "3年の表示: " + app.page.inner_text("#rspanLab"))
    app.page.click('[data-rspan="12"]')
    app.page.click('[data-rreg="中南米"]')
    ok("12か月" in app.page.inner_text("#rspanLab") and "中南米" in app.page.inner_text("#rspanLab"), "選んだ期間・地域の表示")
    app.page.click("#rpost")
    eq(app.js("document.querySelectorAll('.combo-list .combo-item').length"), 4, "レポートの国の欄の候補（月報のある4か国）")
    app.page.keyboard.press("ArrowDown"); app.page.keyboard.press("Enter")
    ok(app.page.inner_text("#rpostChips").strip() != "", "▼とEnterで国を追加できない")
    app.page.click('[data-rreg=""]')
    app.page.fill("#rpost", "Philippines")
    app.page.click("#rpostAdd")
    ok("フィリピン" in app.page.inner_text("#rpostChips") and "フィリピン" in app.page.inner_text("#rspanLab"), "国を追加（英語名から）")
    app.page.click('[data-rspan="1"]'); app.page.click('[data-rreg=""]')
    eq(app.page.inner_text("#rpostChips"), "", "全世界で国の選択も外れる")
    # 「直近」は上で選んでいる月ではなく、月報のある最新の月まで
    app.js("refreshMonths('2026-07')"); app.tab("report")
    app.page.click('[data-rspan="3"]')
    ok("直近 2026年6月〜2026年8月（3か月）" in app.page.inner_text("#rspanLab"), "直近3か月は最新の月まで: " + app.page.inner_text("#rspanLab"))
    # 期間を指定（数字だけで入れられる。前後が逆でも入れ替える）
    app.page.click('[data-rspan="custom"]')
    ok(app.page.is_visible("#rfrom"), "期間を指定の欄が出ない")
    app.page.fill("#rfrom", "202608"); app.page.press("#rfrom", "Tab")
    app.page.fill("#rto", "202607"); app.page.press("#rto", "Tab")
    ok("2026年7月〜2026年8月（2か月）" in app.page.inner_text("#rspanLab"), "指定した期間: " + app.page.inner_text("#rspanLab"))
    app.page.click('[data-rspan="1"]')
    ok(not app.page.is_visible("#rfrom") and "2026年8月分" in app.page.inner_text("#rspanLab"), "直近1か月に戻す")
    app.js("refreshMonths('2026-08')")


@test("PDFレポート：統計分析（選んだ統計）とAI分析の結果を入れられる")
def t_pdf_stats_ai(app):
    # AI分析タブで回答を保存
    app.js("refreshMonths('2026-08')")
    app.tab("ai")
    app.page.fill("#aiAnsTitle", "今月の全体像（テスト）")
    app.page.fill("#aiAns", "※この集計は外務省AI（MOFA GaiXer）・政府AI源内専用です。それ以外のサービスに入力した場合は、直ちに履歴を削除してください。\n## 結論\n- 受診者数は**46名**であった。\n| 地域 | 件数 |\n|---|---|\n| アフリカ | 31 |\n今後も注意が必要である。")
    ok(not app.page.is_disabled("#aiAnsSave"), "保存ボタンが押せない")
    app.page.click("#aiAnsSave")
    app.page.wait_for_function("(state.aiNotes || []).length === 1")
    nid = app.js("state.aiNotes[0].id")
    t = app.js(f"""async () => (await reportBlocks('2026-08', new Set(['stats', 'ai']), {{label: reportLabel('2026-08'), scope: '全世界', stats: ['desc', 'share', 'change'], aiNotes: ['{nid}']}})).map(e => e.textContent).join('\\n')""")
    for w in ["統計分析", "記述統計（1公館1か月あたりの受診者数）", "構成比（地域別）", "前月と比べて増えた・減った公館", "AI分析の結果", "今月の全体像（テスト）", "受診者数は46名であった。", "アフリカ"]:
        ok(w in t, f"レポートに「{w}」がない")
    for w in ["ばらつき（地域別）", "相関", "専用です。それ以外"]:
        ok(w not in t, f"選んでいない・載せない「{w}」が入っている")
    t2 = app.js("async () => (await reportBlocks('2026-08', new Set(['ai']), {label: reportLabel('2026-08'), scope: '全世界', aiNotes: []})).map(e => e.textContent).join('\\n')")
    ok("AI分析の結果" not in t2, "回答を選んでいないのにAI分析の章がある")
    # 画面：統計の選択とAIの回答の選択
    app.tab("report")
    if not app.page.is_checked('[data-rsec="stats"]'): app.page.check('[data-rsec="stats"]')
    app.js("(() => { const c = document.querySelector('[data-rsec=\"ai\"]'); if (!c.checked) c.click(); })()")
    ok(app.page.locator("[data-rstat]").count() == len(app.js("STAT_ITEMS")) == 18 and app.page.is_visible("#rstatPick"), "統計のチェックが出ない")
    ok(app.page.is_checked(f'[data-rai="{nid}"]'), "その月のAIの回答が最初から選ばれていない")
    app.page.uncheck('[data-rsec="stats"]')
    ok(not app.page.is_visible("#rstatPick"), "統計分析を外しても統計のチェックが出ている")
    app.page.check('[data-rsec="stats"]')
    app.js("state.aiNotes = []")


@test("バックアップ：暗号化して書き出し、元どおりに戻せる")
def t_backup(app):
    same, enc = app.js("""async () => {
        const txt = await encryptBackup(state);
        const back = await decryptBackup(txt);
        return [JSON.stringify(back) === JSON.stringify(state), txt]; }""")
    ok(same, "復号した内容が元と違う")
    ok("架空" not in enc and "ケニア" not in enc, "バックアップの中身が平文で読める")
    # 壊れた（または別のパスワードの）バックアップ：覚えたパスワードで開けなければ、アプリの中の欄で聞く。2回違えば「復号できません」、キャンセルで取りやめ
    bad = "JSON.stringify({format:'geppou-backup-encrypted', salt:'AAAA', iv:'AAAA', data:'AAAA'})"
    app.js(f"(window._bk = decryptBackup({bad}).then(() => '', e => e.message), 0)")
    for _ in range(2):
        app.page.wait_for_selector(".askpw"); app.page.fill("#askPwIn", "ちがう"); app.page.click(".askpw .askok"); app.page.wait_for_timeout(200)
    ok("復号できません" in app.js("window._bk"), "壊れたバックアップでエラーにならない")
    app.js(f"(window._bk = decryptBackup({bad}).then(() => '', e => e.message), 0)")
    app.page.wait_for_selector(".askpw"); app.page.click(".askpw .askno")
    ok("取りやめ" in app.js("window._bk"), "キャンセルで取りやめにならない")
    # 自動のバックアップは、パスワードを覚えていなければ聞かずに見送る
    r = app.js("(async () => { const keep = savedPass(); rememberPass(''); try { await encryptBackup(state, false); return 'made'; } catch (e) { return e.noPass ? 'skip' : e.message; } finally { rememberPass(keep); } })()")
    eq(r, "skip", "パスワードがないときの自動バックアップ")


# ----------------------------------------------------------------------- デモ・通信

@test("日替わりチェック（11-24〜12-06）の指摘：病名の分類のぬけ・誤り、地図の文字の重なり、作成ボタンの帯、デモの巡回健診、分類できなかった病名の案内")
def t_daily_fix_1206(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        want = {"じん肺": "呼吸器", "珪肺": "呼吸器", "石綿肺": "呼吸器", "マイコプラズマ肺炎": "呼吸器", "鼻出血": "症状", "声がれ": "症状",
                "麻しん": "感染症", "風しん": "感染症", "レジオネラ症": "感染症", "回帰熱": "感染症", "猫ひっかき病": "感染症",
                "野球肘": "筋骨格", "腰椎分離症": "筋骨格", "四十肩": "筋骨格", "肩腱板炎": "筋骨格", "有痛性外脛骨": "筋骨格", "足関節不安定症": "筋骨格",
                "子宮頸部異形成": "腎尿路", "甲状腺腫瘍": "新生物", "甲状腺がん": "新生物", "甲状腺腫": "内分泌", "皮様嚢腫": "新生物",
                "星状神経節ブロック": "Z", "腕神経叢ブロック": "Z", "区域麻酔": "Z", "鎮静": "Z", "局所麻酔薬中毒": "損傷", "房室ブロック": "循環器",
                "睡眠薬依存": "精神", "季節性感情障害": "精神", "病的賭博": "精神", "黄斑円孔": "眼", "涙道閉塞": "眼", "眼窩蜂窩織炎": "眼", "色覚異常": "眼",
                "色素沈着": "皮膚", "肝斑": "皮膚", "稗粒腫": "皮膚", "掌蹠角化症": "皮膚", "高LDLコレステロール血症": "内分泌", "鉄過剰症": "内分泌",
                "外リンパ瘻": "耳", "授乳期の乳腺炎": "妊娠", "全身麻酔後の悪心": "損傷", "化学物質ばく露": "Z", "悪性高熱症の家族歴": "Z",
                "熱中症の注意喚起": "Z", "衛生委員会": "Z", "高ストレス者": "Z", "歯科相談": "Z"}
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, classify(n)]))", list(want))
        bad = {n: got[n] for n, w in want.items() if w not in got[n]}
        eq(bad, {}, "分類が違う病名")
        # 地図：近い公館の流行の文字は1つにまとめる（同じ地域で文字が重なる組がない）
        r = app.js("""(() => { const tr = outbreakTraces(outbreaksOf(curMonth()).filter((o) => o.trend !== '減少・終息'))[0];
          const pts = tr.x.map((x, i) => [x, tr.y[i], tr.text[i]]).filter((p) => p[2]);
          let clash = 0; for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) if (Math.abs(pts[i][0] - pts[j][0]) < 13 && Math.abs(pts[i][1] - pts[j][1]) < 6) clash++;
          return { clash, n: pts.length, all: tr.x.length, more: tr.text.some((t) => /ほか[0-9]+公館/.test(t)) }; })()""")
        ok(r["n"] < r["all"], f"地図の文字を間引いていない: {r}")   # 重なりは画面の上で確かめる（t_daily_fix_1207）
        # デモの巡回健診は訓令別表にある組み合わせだけ
        jk = app.js("Object.keys(state.junkai).flatMap((m) => junkaiMonth(m)).map((j) => [j.from, j.dest, circuitRel(j.from, j.dest)])")
        ok(len(jk) >= 10 and all(x[2] for x in jk), f"別表にない巡回健診: {[x for x in jk if not x[2]]}")
        # 作成ボタンの帯は左右いっぱい・不透明
        app.tab("report")
        w = app.js("(() => { const b = document.querySelector('.mkbar'), m = document.querySelector('main'); const cs = getComputedStyle(b); return [Math.round(b.getBoundingClientRect().width), Math.round(m.getBoundingClientRect().width - parseFloat(getComputedStyle(m).paddingLeft) - parseFloat(getComputedStyle(m).paddingRight)), cs.backgroundColor]; })()")
        ok(abs(w[0] - w[1]) <= 2 and "0)" not in w[2] and "rgba" not in w[2], f"作成ボタンの帯: {w}")
        # 取り込みのタブ：分類できなかった病名の案内 → 設定の「疾病分類の手動設定」へ
        app.js("(unclassNames = ['架空のよくわからない病名'], goPage('import'), 0)")
        ok(app.page.is_visible("#unclassNote"), "分類できなかった病名の案内が出ない")
        app.page.click("#goCls"); app.page.wait_for_selector("#clsCard", state="visible")
        ok(app.js("document.querySelector('#advSettings').open"), "詳細設定が開かない")
    finally:
        app.close()


@test("12-07 の日替わりチェックの指摘：ポリープ・腺腫・熱性けいれんの章、地図の流行の文字が画面の上でほかの文字・印に重ならない、作成ボタンの帯に対象と報告なしの知らせ、統計カードの短い見出し")
def t_daily_fix_1207(app):
    want = {"大腸ポリープ": "消化器", "胃ポリープ": "消化器", "胆嚢ポリープ": "消化器", "大腸腺腫": "新生物", "腺腫性ポリープ": "新生物", "乳腺線維腺腫": "新生物",
            "甲状腺腫": "内分泌", "子宮内膜ポリープ": "腎尿路", "声帯ポリープ": "呼吸器", "鼻ポリープ": "呼吸器", "熱性けいれん": "症状", "熱性痙攣": "症状", "てんかん": "神経"}
    got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, classify(n)]))", list(want))
    eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
    # 地図：描いた後の文字と印の四角で、文字どうし・文字とほかの公館の印が重ならない（1366・1024）
    for w in (1366, 1024):
        app.page.set_viewport_size({"width": w, "height": 768}); app.tab("dashboard"); app.tab("map"); app.page.wait_for_timeout(1200)
        r = app.js("""() => { const gd = document.querySelector('.js-plotly-plot'); const out = { txt: 0, bad: [] };
          const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
          for (const t of [...gd.querySelectorAll('g.trace.scattergeo')].filter((t) => t.querySelector('text'))) {
            const pts = [...t.querySelectorAll('path.point')].map((e) => e.getBoundingClientRect()), tx = [...t.querySelectorAll('text')].filter((e) => e.textContent).map((e) => ({ s: e.textContent, r: e.getBoundingClientRect() }));
            out.txt += tx.length;
            tx.forEach((a, i) => { tx.slice(i + 1).forEach((b) => hit(a.r, b.r) && out.bad.push(a.s + '×' + b.s)); if (pts.some((p) => hit(p, a.r))) out.bad.push(a.s + '×印'); });
          } return out; }""")
        ok(r["txt"] >= 1 and not r["bad"], f"{w}px で地図の文字が重なる: {r}")
        ok(app.js("getComputedStyle(document.querySelector('.js-plotly-plot g.trace.scattergeo text')).paintOrder").startswith("stroke"), "地図の文字にふちどりがない")
    app.page.set_viewport_size({"width": 1366, "height": 768})
    # 統計カードの見出しは短く（1024 でも折れない長さ）
    app.tab("stats")
    labs = app.js("[...document.querySelectorAll('.kpis .kpi .label')].map((e) => e.textContent)")
    ok("平均受診者数（1公館）" in labs and any(x.startswith("前月比（") and "提出" not in x for x in labs), f"統計カードの見出し: {labs}")
    # 作成ボタンの帯：対象（国）を出し、緊急移送・邦人援護の報告がない範囲ではその旨を出す
    app.tab("report")
    r = app.js("""async () => { const keep = loadPrefs(); const busy = new Set(casesOf(null).map((c) => c.post)); const P0 = [...new Set(Object.values(state.reports).map((x) => x.post))].find((p) => !busy.has(p)); savePref('reportPosts', [P0]); savePref('reportRegions', []); goPage('report'); await new Promise((r) => setTimeout(r, 300));
      document.querySelectorAll('[data-rsec]').forEach((c) => (c.checked = ['evac', 'hogo'].includes(c.dataset.rsec))); document.querySelector('[data-rsec="evac"]').dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise((r) => setTimeout(r, 50));
      const out = [document.querySelector('#mkWhat').textContent + '|' + P0, document.querySelector('#mkNone').hidden, document.querySelector('#mkNone').textContent];
      savePref('reportPosts', keep.reportPosts); savePref('reportRegions', keep.reportRegions); return out; }""")
    ok("対象：" in r[0] and r[0].split("|")[1] in r[0].split("|")[0], f"帯に対象がない: {r}")
    ok(not r[1] and "報告がありません" in r[2], f"報告なしの知らせが出ない: {r}")
    app.tab("dashboard")


@test("12-08・12-09 の日替わりチェックの指摘：気分変調症・痤瘡・腰下肢痛の分類、原因の書かれていないけいれんは症状・徴候、目的のカードの見出しが1024でそろう、報告なしの知らせから全世界に広げる")
def t_daily_fix_1209(app):
    want = {"気分変調症": "精神", "気分変調性障害": "精神", "気分循環症": "精神", "尋常性痤瘡": "皮膚", "痤瘡": "皮膚", "面皰": "皮膚", "尋常性ざ瘡": "皮膚",
            "腰下肢痛": "筋骨格", "腰殿部痛": "筋骨格", "下肢痛": "筋骨格", "慢性腰痛": "筋骨格", "痙攣発作": "症状", "けいれん": "症状", "こむら返り": "症状", "熱性けいれん": "症状",
            "てんかん": "神経", "てんかん発作": "神経", "眼瞼痙攣": "神経", "顔面けいれん": "神経", "ジストニア": "神経"}
    got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, classify(n)]))", list(want))
    eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
    # 1024×768：ほかの目的のカードの見出しが1行に収まる（高さがそろう）
    app.page.set_viewport_size({"width": 1024, "height": 768}); app.tab("dashboard"); app.tab("report")
    hs = app.js("(() => { document.querySelectorAll('details.purmore').forEach((d) => (d.open = true)); return [...document.querySelectorAll('.purcard .purt')].map((e) => [e.textContent, Math.round(e.getBoundingClientRect().height)]); })()")
    lines = {h for _, h in hs}
    ok(len(hs) >= 10 and len(lines) == 1, f"目的のカードの見出しの高さがそろわない: {hs}")
    app.page.set_viewport_size({"width": 1366, "height": 768})
    # 報告のない範囲 → 「全世界に広げる」で全世界に戻り、知らせが消える
    r = app.js("""async () => { const keep = loadPrefs(); const busy = new Set(casesOf(null).map((c) => c.post)); const P0 = [...new Set(Object.values(state.reports).map((x) => x.post))].find((p) => !busy.has(p));
      savePref('reportPosts', [P0]); savePref('reportRegions', []); goPage('report'); await new Promise((r) => setTimeout(r, 300));
      document.querySelectorAll('[data-rsec]').forEach((c) => (c.checked = ['evac', 'hogo'].includes(c.dataset.rsec))); document.querySelector('[data-rsec="evac"]').dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise((r) => setTimeout(r, 50));
      const b = document.querySelector('#mkWorld'), had = !!b; if (b) b.click(); await new Promise((r) => setTimeout(r, 50));
      const out = [had, document.querySelector('#mkWhat').textContent, document.querySelector('#mkNone').hidden || !document.querySelector('#mkWorld'), loadPrefs().reportPosts];
      savePref('reportPosts', keep.reportPosts); savePref('reportRegions', keep.reportRegions); return out; }""")
    ok(r[0] and "全世界" in r[1] and r[2] and not r[3], f"全世界に広げる: {r}")   # 全世界にも報告がなければ知らせは残るが、ボタンは消える
    app.tab("dashboard")


@test("12-10 の日替わりチェックの指摘：中黒・空白の書き方の違いを読み直す、「〜ブロック」の処置は Z（心臓のブロックは循環器）、生活習慣・環境の要因・皮下腫瘤・新しい精神科の病名・シンスプリント・熱帯性潰瘍")
def t_daily_fix_1210(app):
    want = {"飲酒習慣": "Z", "PM2.5ばく露": "Z", "大気汚染": "Z", "感染症対策": "Z", "喫煙者": "Z",
            "硬膜外ブロック": "Z", "仙骨ブロック": "Z", "腰神経叢ブロック": "Z", "トリガーポイント": "Z", "房室ブロック": "循環器", "右脚ブロック": "循環器",
            "皮下腫瘤": "症状", "乳房腫瘤": "腎尿路", "脂肪腫": "新生物", "適応反応症": "精神", "ネット依存": "精神", "不登校": "精神", "適応障害": "精神",
            "ド・ケルバン病": "筋骨格", "ド ケルバン病": "筋骨格", "シンスプリント": "筋骨格", "熱帯性潰瘍": "皮膚", "悪性腫瘍": "新生物"}
    got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, classify(n)]))", list(want))
    eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
    # Python（icd.py）も同じ
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")



@test("12-11・12-12 の日替わりチェックの指摘：深在性真菌症・睡眠病・穿孔・気道異物・咽後膿瘍・神経根ブロック・術後痛・高ストレス・ツベルクリン反応・小児・精神・整形・眼・飲酒、ホームカードの最新月、邦人援護の要約、統計タブの分類不能")
def t_daily_fix_1212(app):
    want = {"咽後膿瘍": "呼吸器", "扁桃周囲膿瘍": "呼吸器", "気道異物": "外傷", "気管異物": "外傷", "コクシジオイデス症": "感染症", "ヒストプラズマ症": "感染症",
            "皮膚爬行症": "感染症", "高ストレス": "Z", "高ストレス者": "Z", "ツベルクリン反応": "Z", "IGRA": "Z", "神経根ブロック": "Z", "房室ブロック": "循環器",
            "慢性術後痛": "症状", "術後疼痛": "症状", "消化管穿孔": "消化器", "胃穿孔": "消化器", "鼓膜穿孔": "耳", "皮膚縫合": "Z",
            "臍炎": "皮膚", "新生児黄疸": "症状", "体重増加不良": "症状", "広場恐怖症": "精神", "転換性障害": "精神", "睡眠病": "感染症",
            "鵞足炎": "筋骨格", "モートン病": "神経", "睫毛乱生": "眼", "飲酒": "Z", "飲酒習慣": "Z", "飲酒問題": "精神"}
    got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
    eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    # ホームカード：今月の月報がないとき、いちばん新しい月を添える
    t = app.js("""(() => { const m = curMonth(); const r = reportsOf().find((x) => x.month < m); return r ? homeLatest(m, r.post) : '最新（なし）'; })()""")
    ok("最新" in t, f"ホームカードに最新月がない：{t}")
    # 邦人援護の要約の一文
    t = app.js("hogoBreakdownText([{post: '架空国', kind: '事故'}, {post: '架空国', kind: '事故'}, {post: '別の国', kind: 'その他'}])")
    ok("2公館" in t and "事故 2" in t and "架空国 2件" in t, f"邦人援護の要約：{t}")
    # 統計タブの分類不能の一覧と「分類を選ぶ」
    t = app.js("statsOtherNote([{name: '架空の病気', category: OTHER, count: 3}, {name: 'かぜ', category: '呼吸器系の疾患', count: 5}])")
    ok("架空の病気 3" in t and "statsGoCls" in t and "かぜ" not in t, f"統計タブの分類不能：{t[:120]}")
    eq(app.js("statsOtherNote([])"), "", "分類不能がないときは出さない")

@test("12-13 の日替わりチェックとデザイン評価の指摘：単純疱疹・カルシウム・リンパ節炎・下肢潰瘍・喉頭けいれん、地図の同じ病名をまとめる、AI分析の選択肢を絞る、取り込みのボタン、タブの色、前月比の色とカンマ")
def t_daily_fix_1213(browser, base):
    want = {"単純疱疹": "感染症", "口唇疱疹": "感染症", "単純ヘルペス": "感染症", "高カルシウム血症": "内分泌", "低カルシウム血症": "内分泌", "高Ca血症": "内分泌",
            "高マグネシウム血症": "内分泌", "リンパ節炎": "皮膚", "化膿性リンパ節炎": "皮膚", "頸部リンパ節炎": "皮膚", "菊池病": "皮膚", "結核性リンパ節炎": "感染症",
            "下肢潰瘍": "皮膚", "静脈性潰瘍": "循環器", "糖尿病性足潰瘍": "内分泌", "喉頭けいれん": "呼吸器", "熱性けいれん": "症状", "けいれん": "症状"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.set_viewport_size({"width": 1366, "height": 768})
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # 地図：近くの公館の同じ病名は「病名↑（N公館）」の1つの文字にまとめる（印は公館ごとに残す）
        r = app.js("""(() => { const tr = outbreakTraces(outbreaksOf(curMonth()).filter((o) => o.trend !== '減少・終息'))[0];
          const t = tr.text.filter(Boolean), base = t.map((x) => x.replace(/（[0-9]+公館）|…|＋ほか[0-9]+公館/g, '').split('・')[0]);
          const near = []; tr.x.forEach((x, i) => tr.x.forEach((x2, j) => { if (i < j && tr.text[i] && tr.text[j] && Math.hypot(x - x2, tr.y[i] - tr.y[j]) < 18 && tr.text[i].split('・')[0].replace(/（.*|…|＋.*/g, '') === tr.text[j].split('・')[0].replace(/（.*|…|＋.*/g, '')) near.push(tr.text[i] + '／' + tr.text[j]); }));
          return { grouped: t.filter((x) => /（[0-9]+公館）/.test(x)), near, marks: tr.x.length }; })()""")
        ok(r["grouped"], f"同じ病名がまとまっていない: {r}")
        eq(r["near"], [], "近くの公館で同じ病名の文字が並ぶ")
        # ダッシュボード：3けたごとのカンマ、前月比は矢印と灰色（受診者が減っても赤にしない）
        app.tab("dashboard")
        v = app.js("[...document.querySelectorAll('.kpi .value')].map(e => e.textContent.trim())")
        ok(any("," in x for x in v), f"受診者数にカンマがない: {v}")
        d = app.js("[...document.querySelectorAll('.kpi-users .delta')].map(e => [e.className, e.textContent])")
        ok(d and "trend" in d[0][0] and ("▲" in d[0][1] or "▼" in d[0][1]), f"受診者数の前月比: {d}")
        # タブ：選んでいないタブの絵は灰色
        bg = app.js("getComputedStyle(document.querySelector('#tabs button[data-page=stats] .tart')).backgroundImage")
        ok("gradient" not in bg, f"選んでいないタブに色のタイルが残っている: {bg[:80]}")
        ok("gradient" in app.js("getComputedStyle(document.querySelector('#tabs button.active .tart')).backgroundImage"), "今いるタブの色のタイルがない")
        # 取り込み：「ファイルを選ぶ」はドロップ枠の中の主ボタン
        app.tab("import"); app.page.wait_for_selector("#drop .drop-btns #pickFiles")
        ok("primary" in app.js("document.querySelector('#pickFiles').className"), "ファイルを選ぶが主ボタンでない")
        # AI分析：よく使う立場・分析項目だけを先に出し、「ほかの…」で開く
        app.tab("ai"); app.page.wait_for_selector("#aiPersonas [data-persona]")
        n1 = app.page.locator("#aiPersonas [data-persona]").count(); p1 = app.page.locator("#aiPrompts [data-pk]").count()
        ok(n1 <= 6 and app.page.is_visible("#aiPersonaMore") and app.page.is_visible("#aiPromptMore"), f"はじめから立場が多い: {n1}")
        app.page.click("#aiPersonaMore"); app.page.click("#aiPromptMore")
        ok(app.page.locator("#aiPersonas [data-persona]").count() > n1 and app.page.locator("#aiPrompts [data-pk]").count() > p1, "ほかの立場・分析項目が開かない")
        app.page.click('[data-persona="occ"]'); app.page.click("#aiPersonaMore")
        ok(app.page.locator('[data-persona="occ"]').count() == 1, "選んだ立場が閉じると消える")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-14・12-15 の日替わりチェックの指摘：曝露後予防・潜在性結核は Z、思春期・自律神経失調症・肋軟骨炎・産後の乳房・ピル・運動不足・神経障害性疼痛、地図の「＋ほか」、AI分析の期間のボタン、1024 のタブ")
def t_daily_fix_1215(browser, base):
    want = {"狂犬病曝露後予防": "Z", "狂犬病暴露後予防": "Z", "HIV曝露後予防": "Z", "曝露後接種": "Z", "PEP": "Z", "狂犬病": "感染症", "HIV感染症": "感染症",
            "動物咬傷（狂犬病曝露後予防）": "外傷", "潜在性結核感染症": "Z", "LTBI": "Z", "結核": "感染症", "思春期早発症": "内分泌", "思春期遅発症": "内分泌",
            "自律神経失調症": "精神", "自律神経障害": "神経", "鼠径部膨隆": "症状", "肋軟骨炎": "筋骨格", "ティーツェ症候群": "筋骨格",
            "産褥乳腺炎": "妊娠", "産後乳腺炎": "妊娠", "乳頭亀裂": "妊娠", "悪露停滞": "妊娠", "乳腺炎": "腎尿路", "低用量ピル": "Z", "低用量ピル処方": "Z",
            "運動不足": "Z", "身体活動不足": "Z", "神経障害性疼痛": "神経", "神経痛": "神経"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.set_viewport_size({"width": 1024, "height": 768})
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # 地図：別の病名の数は「＋ほか○公館」、同じ病名のまとめは「（○公館）」
        t = app.js("outbreakTraces(outbreaksOf(curMonth()).filter((o) => o.trend !== '減少・終息'))[0].text.filter(Boolean)")
        ok(not any("　ほか" in x for x in t), f"「　ほか」が残っている: {t}")
        # 1024：タブの名前が縁に付かない（左右に6px以上）、タブは1行
        app.tab("dashboard")
        m = app.js("""[...document.querySelectorAll('#tabs button[data-page]')].filter(b => b.querySelector('.tlab') && b.offsetParent).map(b => { const r = b.getBoundingClientRect(), q = b.querySelector('.tlab').getBoundingClientRect(); return [b.dataset.page, Math.round(r.right - q.right), Math.round(r.top)]; })""")
        ok(all(x[1] >= 6 for x in m), f"タブの名前が縁に付く: {m}")
        eq(len({x[2] for x in m}), 1, "タブが1行に収まらない")
        # 1024：AI分析の期間のボタンが1段
        app.tab("ai"); app.page.wait_for_selector("[data-aiper]")
        tops = app.js("[...document.querySelectorAll('[data-aiper]')].map(b => Math.round(b.getBoundingClientRect().top))")
        eq(len(set(tops)), 1, f"AI分析の期間のボタンが2段に折れる: {tops}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-16 の日替わりチェックの指摘：脂肪性肝疾患は消化器、好酸球増多症・カフェイン依存、邦人対応の地図のフィジー、邦人援護の区分の合計、記述統計の小数、要旨の空白、中の切り替えの上の空き")
def t_daily_fix_1216(browser, base):
    want = {"非アルコール性脂肪性肝疾患": "消化器", "非アルコール性脂肪肝炎": "消化器", "NAFLD": "消化器", "NASH": "消化器", "MASLD": "消化器", "MASH": "消化器",
            "代謝機能障害関連脂肪性肝疾患": "消化器", "アルコール性脂肪肝": "消化器", "アルコール性膵炎": "消化器", "アルコール性肝障害": "消化器",
            "アルコール依存症": "精神", "急性アルコール中毒": "精神", "好酸球増多症": "血液", "好酸球増加症": "血液", "カフェイン依存": "精神", "脂肪肝": "消化器"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # 邦人対応の地図：日付変更線の近くの公館（フィジー）の印が 180 度を越えない
        xs = app.js("caseTraces(casesOf(curMonth(), 'hogo'), 'hogo').flatMap((t) => t.x || [])")
        ok(xs and all(-180 <= x <= 180 for x in xs), f"経度が -180〜180 の外: {xs}")
        # 区分の合計＝件数（その他も載せる）
        t = app.js("hogoBreakdownText([{kind:'病気',post:'A'},{kind:'病気',post:'A'},{kind:'事故',post:'B'},{kind:'その他',post:'C'},{kind:'',post:'D'}])")
        ok("その他 2" in t, f"区分に「その他」がない: {t}")
        # 記述統計：平均・標準偏差・四分位はいつも小数1けた
        app.tab("stats"); app.page.wait_for_timeout(300)
        cells = app.js("""(() => { const t = [...document.querySelectorAll('table.stats')].find((t) => /標準偏差/.test(t.textContent)); return [...t.querySelectorAll('tbody tr')].flatMap((r) => [3, 4, 6, 7, 8].map((i) => r.cells[i].textContent.trim())); })()""")
        ok(cells and all(re.fullmatch(r"[\d,]+\.\d", c) for c in cells), f"小数1けたでない: {cells}")
        # 中の切り替えの上の空き：帯の下から見出しまで 80px 未満
        gap = app.js("(() => { const tb = document.querySelector('.topbar').getBoundingClientRect().bottom; const h = [...document.querySelectorAll('main > h2')].find((x) => x.offsetParent); return Math.round(h.getBoundingClientRect().top - tb); })()")
        ok(gap < 80, f"見出しの上の空きが大きい: {gap}px")
        # 要旨：「前の12か月 のデータなし」の空白がない
        txt = app.js("(() => { const d = document.createElement('div'); keyPointBlocks(Object.keys(state.reports).map((k) => state.reports[k].month).filter((v, i, a) => a.indexOf(v) === i).sort().slice(-12), {}).forEach((e) => d.append(e)); return d.textContent; })()")
        ok("のデータなし" in txt and "か月 のデータなし" not in txt, f"要旨の空白: {txt[:200]}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-17 の日替わりチェックの指摘：発疹チフス・発疹熱は感染症、停留睾丸は腎尿路生殖器、グラフの縦軸に3けた区切り")
def t_daily_fix_1217(browser, base):
    want = {"発疹チフス": "感染症", "発疹熱": "感染症", "流行性発疹チフス": "感染症", "つつが虫病": "感染症", "突発性発疹": "感染症",
            "発疹": "皮膚", "薬疹": "皮膚", "停留睾丸": "腎尿路", "停留精巣": "腎尿路", "移動性精巣": "腎尿路"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # 数の軸だけに区切りを付ける（月の軸・分類の軸・決めてある軸はそのまま）
        eq(app.js("commaAxes([{x: ['a', 'b'], y: [1200, 3400]}], {}).yaxis.tickformat"), ",", "数の縦軸")
        eq(app.js("commaAxes([{x: ['a', 'b'], y: [1200, 3400]}], {}).xaxis"), None, "文字の横軸")
        eq(app.js("commaAxes([{x: [1, 2], y: [1, 2]}], {yaxis: {tickformat: '.0%'}}).yaxis.tickformat"), ".0%", "決めてある軸")
        eq(app.js("commaAxes([{x: [1, 2], y: [1, 2]}], {yaxis: {type: 'log'}}).yaxis.tickformat"), None, "対数の軸")
        # 推移の受診者数のグラフ：縦軸の目盛りが「4,000」のように出る
        app.tab("trend"); app.page.wait_for_timeout(1200)
        ticks = app.js("[...document.querySelectorAll('.js-plotly-plot')].filter((g) => g.offsetParent)[0].querySelectorAll('.ytick text').length ? [...[...document.querySelectorAll('.js-plotly-plot')].filter((g) => g.offsetParent)[0].querySelectorAll('.ytick text')].map((t) => t.textContent) : []")
        ok(any("," in t for t in ticks) and not any(re.fullmatch(r"\d{4,}", t) for t in ticks), f"縦軸の目盛り: {ticks}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-18 の日替わりチェックの指摘：けいれん重積は神経、西ナイル熱・クリミア・コンゴ出血熱は感染症、健診の胸部X線・血圧高値は症状、レポートの表に3けた区切り、1024 の緊急移送のカード")
def t_daily_fix_1218(browser, base):
    want = {"痙攣重積": "神経", "けいれん重積": "神経", "痙攣重積状態": "神経", "てんかん重積": "神経", "痙攣発作": "症状", "熱性けいれん": "症状",
            "西ナイル熱": "感染症", "ウエストナイル熱": "感染症", "クリミア・コンゴ出血熱": "感染症", "クリミアコンゴ出血熱": "感染症", "CCHF": "感染症",
            "胸部X線異常": "症状", "胸部異常陰影": "症状", "血圧高値": "症状", "血圧上昇": "症状", "高血圧症": "循環器", "高血圧所見": "循環器"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.set_viewport_size({"width": 1024, "height": 768})
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # レポートの表：4けた以上の整数だけ区切る。年・番号の列と小数・割合はそのまま
        cells = app.js("[...rp.TABLE(['分類', 'アジア', '年', '割合'], [['呼吸器', '12178', '2025', '12.5%'], ['皮膚', 3494, '2026', '1234.5'], ['眼', '-1500', '2024', '+2000']]).querySelectorAll('td')].map((t) => t.textContent)")
        eq(cells, ["呼吸器", "12,178", "2025", "12.5%", "皮膚", "3,494", "2026", "1234.5", "眼", "-1,500", "2024", "+2,000"], "表の数の書き方")
        # 要旨の病名の件数も区切る（「7012件」ではなく「7,012件」）
        kp = app.js("(() => { const ms = [...new Set(Object.values(state.reports).map((r) => r.month))].sort().slice(-12); const d = document.createElement('div'); keyPointBlocks(ms, {}).forEach((e) => d.append(e)); return d.textContent; })()")
        ok(re.search(r"\d,\d{3}件", kp) and not re.search(r"(?<![\d,])\d{4,}件", kp), f"要旨の件数: {kp[:300]}")
        # 1024×768：緊急移送の6枚のカードは3枚ずつ2段、見出しは1行
        app.tab("evac"); app.page.wait_for_timeout(600)
        k = app.js("[...document.querySelectorAll('main .kpis.six .kpi')].map((e) => [Math.round(e.getBoundingClientRect().top), Math.round(e.querySelector('.label').getBoundingClientRect().height)])")
        eq(len(k), 6, "緊急移送のカードの数")
        tops = sorted({t for t, _ in k})
        eq(len(tops), 2, f"カードの段の数: {k}")
        eq([sum(1 for t, _ in k if t == x) for x in tops], [3, 3], f"1段のカードの数: {k}")
        ok(len({h for _, h in k}) == 1, f"見出しの高さがそろわない（折れている）: {k}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-19 の日替わりチェックの指摘：低出生体重児・乳汁分泌不全は妊娠・出産、高BMI・過体重は内分泌・代謝、単身赴任は Z、レポートの内訳の見出しと主な病名に3けた区切り")
def t_daily_fix_1219(browser, base):
    want = {"低出生体重児": "妊娠", "未熟児": "妊娠", "早産児": "妊娠", "乳汁分泌不全": "妊娠", "母乳分泌不全": "妊娠", "乳腺炎": "腎尿路",
            "高BMI": "内分泌", "BMI高値": "内分泌", "過体重": "内分泌", "肥満": "内分泌", "単身赴任": "Z", "家族と別居": "Z", "長時間労働": "Z"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # レポートの「疾病分類の中の内訳」：見出しの件数と「主な病名」の数に区切り、病名と数のあいだにすき間
        tx = app.js("(async () => { const ms = [...new Set(Object.values(state.reports).map((r) => r.month))].sort(); const bl = await statsBlocks(ms[ms.length - 1], 12, ['subcat']); const d = document.createElement('div'); bl.forEach((e) => e instanceof Node && d.append(e)); return [[...d.querySelectorAll('h3')].map((e) => e.textContent), [...d.querySelectorAll('td')].map((e) => e.textContent)]; })()")
        heads, tds = tx
        ok(heads and all(re.search(r"（[\d,]+件）$", h) for h in heads), f"内訳の見出し: {heads}")
        ok(any(re.search(r"\d,\d{3}件）$", h) for h in heads) and not any(re.search(r"\d{4,}件）$", h) for h in heads), f"見出しの区切り: {heads}")
        main = [t for t in tds if "、" in t or re.search(r"\D \d", t)]
        ok(any(re.search(r" \d{1,3}(,\d{3})+", t) for t in main), f"主な病名の区切り: {main[:6]}")
        ok(not any(re.search(r"[^\d, ]\d{4,}", t) for t in main), f"主な病名に区切りのない数: {main[:6]}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-20 の日替わりチェックの指摘：アタマジラミ・ケジラミは感染症、1公館だけのレポートの要旨の提出の行と全体概況の緊急移送・邦人援護の行")
def t_daily_fix_1220(browser, base):
    want = {"アタマジラミ": "感染症", "頭じらみ": "感染症", "頭ジラミ": "感染症", "アタマジラミ症": "感染症", "ケジラミ": "感染症", "毛じらみ": "感染症", "体じらみ": "感染症",
            "シラミ症": "感染症", "疥癬": "感染症", "発疹チフス（シラミ媒介）": "感染症"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        # 1公館（タイ）だけ：要旨の提出は1文、配置表の文は出さない
        kp = app.js("async () => (await withRegions([], async () => keyPointBlocks(spanMonths('2026-08', 12)), ['タイ'])).map((e) => e.textContent).join('\\n')")
        ok("提出（2026年8月）：提出済み。" in kp, f"1公館の提出の行: {kp[:400]}")
        ok("医務官配置表の" not in kp and "未提出 0公館" not in kp, f"1公館の要旨に配置表の文: {kp[:400]}")
        # 全公館では今までどおり
        kpa = app.js("() => keyPointBlocks(spanMonths('2026-08', 12)).map((e) => e.textContent).join('\\n')")
        ok(re.search(r"提出（2026年8月）：\d+公館が提出、未提出 \d+公館", kpa), f"全公館の提出の行: {kpa[:400]}")
        # 全体概況：緊急移送の報告がなく章を省くときは「緊急移送0件」を書かない（同じことを2回書かない）
        ov = app.js("async () => (await withRegions([], () => periodBlocks('2026-08', 12, new Set(['overview', 'evac', 'hogo']), { label: '', scope: '' }), ['タイ'])).map((e) => e.textContent).join('\\n')")
        ok("邦人援護1件の報告があった" in ov and "緊急移送0件" not in ov, f"全体概況の緊急移送・邦人援護の行: {ov[-500:]}")
        ok("緊急移送の報告はなかった（そのため緊急移送の章は省いた）" in ov, f"章を省いた行: {ov[-500:]}")
        # 緊急移送の章を選ばないときは、0件も書く（省いた行がないので）
        ov2 = app.js("async () => (await withRegions([], () => periodBlocks('2026-08', 12, new Set(['overview', 'hogo']), { label: '', scope: '' }), ['タイ'])).map((e) => e.textContent).join('\\n')")
        ok("緊急移送0件、邦人援護1件の報告があった" in ov2, f"緊急移送の章なし: {ov2[-500:]}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-21 の日替わりチェックの指摘：ダニ媒介脳炎・類鼻疽・ヨーズ・トラコーマ・鼠咬症は感染症、中皮腫は新生物、高地肺水腫は外傷・中毒、脊椎麻酔後頭痛は神経")
def t_daily_fix_1221(browser, base):
    want = {"ダニ媒介脳炎": "感染症", "ダニ脳炎": "感染症", "日本脳炎": "感染症", "脳炎": "神経", "メリオイドーシス": "感染症", "類鼻疽": "感染症",
            "ヨーズ": "感染症", "フランベジア": "感染症", "トラコーマ": "感染症", "鼠咬症": "感染症",
            "中皮腫": "新生物", "悪性中皮腫": "新生物", "石綿肺": "呼吸器",
            "高山病性肺水腫": "外傷", "高地肺水腫": "外傷", "高山病": "外傷", "肺水腫": "呼吸器",
            "腰椎麻酔後頭痛": "神経", "脊椎麻酔後頭痛": "神経", "硬膜穿刺後頭痛": "神経", "硬膜外麻酔": "Z"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-22 の日替わりチェックの指摘：子宮頸部の病名は筋骨格にしない、細胞診異常・慢性痛は症状、過量服薬・振動障害は外傷・中毒")
def t_daily_fix_1222(browser, base):
    want = {"子宮頸部細胞診異常": "症状", "細胞診異常": "症状", "ASC-US": "症状", "子宮頸部びらん": "腎尿路", "子宮頸部": "腎尿路", "頸管炎": "腎尿路",
            "子宮頸部異形成": "腎尿路", "子宮頸管ポリープ": "腎尿路", "頸部痛": "筋骨格", "頸椎捻挫": "外傷",
            "過量服薬": "外傷", "オーバードーズ": "外傷", "過量内服": "外傷", "薬物過量服用": "外傷",
            "振動障害": "外傷", "白ろう病": "外傷", "手腕振動症候群": "外傷", "鉛中毒": "外傷",
            "慢性痛": "症状", "慢性疼痛": "症状"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("婦人科・泌尿器・皮膚・胆道のがんは新生物（臓器の分類にしない）。がん検診・ワクチンは Z のまま")
def t_daily_fix_1222b(browser, base):
    want = {"子宮頸がん": "新生物", "子宮体がん": "新生物", "子宮がん": "新生物", "卵巣がん": "新生物", "卵巣腫瘍": "新生物", "前立腺がん": "新生物",
            "膀胱癌": "新生物", "腎細胞がん": "新生物", "精巣腫瘍": "新生物", "皮膚がん": "新生物", "胆管がん": "新生物", "メラノーマ": "新生物",
            "乳がん": "新生物", "胃がん": "新生物", "子宮頸がん検診": "Z", "前立腺がん検診": "Z", "子宮頸がんワクチン": "Z",
            "卵巣嚢腫": "腎尿路", "子宮筋腫": "新生物", "子宮頸部異形成": "腎尿路", "膀胱炎": "腎尿路", "皮膚炎": "皮膚"}
    sys.path.insert(0, os.path.join(ROOT, "geppou-app"))
    from geppou import icd as _icd
    py = {n: _icd.SHORT.get(_icd.classify(n), _icd.classify(n)) for n in want}
    eq({n: py[n] for n, w in want.items() if w not in py[n]}, {}, "icd.py の分類が違う病名")
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        got = app.js("(ns) => Object.fromEntries(ns.map((n) => [n, shortCat(classify(n))]))", list(want))
        eq({n: got[n] for n, w in want.items() if w not in got[n]}, {}, "分類が違う病名")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("レポート：目的「公館別サマリーを配る」で、サマリーのタブで作った行数・文の公館別サマリーが載る（期間は直近1か月にする。長い期間ではそのことを知らせる）")
def t_report_tab_summary(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        # サマリーのタブで10行を選び、1公館のサマリーを手で書き換えたことにする
        app.js("savePref('summaryLines', 10); savePref('reportSumLines', undefined); savePref('reportPurposes', []); savePref('reportSpan', 12); savePref('reportMode', 'recent'); 0")
        m = app.js("[...new Set(Object.values(state.reports).map(r => r.month))].sort().pop()")
        post = app.js(f"reportsOf('{m}')[0].post")
        app.js(f"(() => {{ const r = getReport('{m}', '{post}'); r.summaryManual = true; r.summary = summaryLabels(10).map((l, i) => `${{l}}：テスト用の文${{i + 1}}`).join('\\n'); }})()")
        app.tab("report"); app.page.wait_for_timeout(400)
        ok(app.page.locator('[data-rpur="summary"]').count() == 1, "目的「公館別サマリーを配る」がない")
        app.page.check('[data-rpur="summary"]'); app.page.wait_for_timeout(300)
        eq(app.js("chosenSecsForTest = [...document.querySelectorAll('[data-rsec]')].filter(c => c.checked).map(c => c.dataset.rsec)"), ["overview", "summary"], "選ばれる項目")
        ok(app.js("document.querySelector('[data-rsum].on').dataset.rsum") == "10", "行数がサマリーのタブと同じ10行にならない")
        ok(app.js("document.querySelector('[data-rspan=\"1\"]').classList.contains('on')"), "期間が直近1か月にならない")
        ok("1か月にしました" in app.page.inner_text("#rpurNote"), "期間を変えた知らせ")
        ok(app.js("document.querySelector('#rsumNote').hidden"), "1か月なのに長い期間の知らせが出る")
        # 1か月のレポートに、書き換えた10行の文が載る
        txt = app.js(f"(async () => (await reportBlocks('{m}', new Set(['summary']), {{ label: '', scope: '', sumLines: 10 }})).map(e => e.textContent).join('\\n'))()")
        ok("テスト用の文1" in txt and "テスト用の文10" in txt and "公館別サマリー" in txt, f"10行サマリーが載らない: {txt[:300]}")
        # 行数を5行に減らすと、作った10行の文が自動の文に置き換わることを知らせる
        app.page.click('[data-rsum="5"]'); app.page.wait_for_timeout(200)
        ok(not app.js("document.querySelector('#rsumNote').hidden") and "10行" in app.page.inner_text("#rsumNote"), "行数を減らしたときの知らせが出ない")
        app.page.click("#rsumSame"); app.page.wait_for_timeout(200)
        ok(app.js("document.querySelector('[data-rsum].on').dataset.rsum") == "10" and app.js("document.querySelector('#rsumNote').hidden"), "ボタンで10行に戻らない")
        # 期間を12か月にすると、作った文ではなく期間のまとめになることを知らせ、ボタンで1か月に戻せる
        app.page.click('[data-rspan="12"]'); app.page.wait_for_timeout(200)
        ok(not app.js("document.querySelector('#rsumNote').hidden") and "10行サマリー" in app.page.inner_text("#rsumNote"), "長い期間の知らせが出ない")
        app.page.click("#rsumOne"); app.page.wait_for_timeout(200)
        ok(app.js("document.querySelector('[data-rspan=\"1\"]').classList.contains('on')") and app.js("document.querySelector('#rsumNote').hidden"), "ボタンで1か月に戻らない")
        # 「レポートに入れるAIの回答」の欄にも、保存した公館別サマリーが月ごとに出る。前の月のものを選ぶと、その月だけの期間になる
        prev = app.js(f"prevMonth('{m}')")
        post2 = app.js(f"reportsOf('{prev}')[0].post")
        app.js(f"(() => {{ const r = getReport('{prev}', '{post2}'); r.summaryManual = true; r.summaryAI = new Date().toISOString(); r.summary = summaryLabels(10).map((l, i) => `${{l}}：前月の文${{i + 1}}`).join('\\n'); }})()")
        app.tab("dashboard"); app.tab("report"); app.page.wait_for_timeout(400)
        ok(app.page.locator(f'[data-rsumm="{prev}"]').count() == 1 and app.page.locator(f'[data-rsumm="{m}"]').count() == 1, "AIの回答の欄に公館別サマリーが出ない")
        ok("AIで作成 1公館" in app.page.inner_text(f'label:has([data-rsumm="{prev}"])'), "公館別サマリーの行の中身")
        app.page.check(f'[data-rsumm="{prev}"]'); app.page.wait_for_timeout(300)
        ok(app.js("document.querySelector('[data-rsec=\"summary\"]').checked"), "公館別サマリーの章に入らない")
        ok(app.js("document.querySelector('[data-rspan=\"custom\"]').classList.contains('on')") and fmt_month_in(app.page.inner_text("#rspanLab"), app.js(f"fmtMonth('{prev}')")), "期間がその月にならない")
        ok(app.js(f"document.querySelector('[data-rsumm=\"{prev}\"]').checked"), "選んだ公館別サマリーにチェックが残らない")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

def fmt_month_in(text, mon):
    return mon in text

@test("サマリー：自動分類アプリの結果のExcelを取り込むと、公館ごとのラベルがカードに出て、レポートのAIの回答から選べる")
def t_autoclass_import(browser, base):
    import openpyxl, tempfile
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        m = app.js("curMonth()")
        posts = app.js(f"reportsOf('{m}').slice(0, 3).map(r => r.post)")
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "結果"
        ws.append(["text_id", "原文テキスト", "ラベル付(AI)", "ラベルの出所", "label_id"])
        ws.append([posts[0], "x", "邦人援護があった", "human", "L12"])
        ws.append([posts[1], "x", "邦人援護があった", "human", "L12"])
        ws.append([posts[2], "x", "{架空の新しいラベル}", "ai", "ai_01"])
        ws.append(["医務班動向", "x", "邦人援護があった", "human", "L12"])
        f = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False); wb.save(f.name)
        app.tab("summary"); app.page.wait_for_timeout(300)
        app.page.set_input_files("#aisLabelFile", f.name)
        app.page.wait_for_function("!!document.querySelector('#aisLabelRes table')")
        res = app.js("document.querySelector('#aisLabelRes').textContent")
        ok("3公館" in res and "ラベル 2種" in res and "AIが足したラベル" in res, f"取り込んだ結果の表: {res[:200]}")
        h4 = app.js(f"document.querySelector(\".sumcard[data-post='{posts[0]}'] h4\")?.textContent || ''")
        ok("邦人援護" in h4, f"カードにラベルが出ない: {h4}")
        note = app.js(f"autoClassNote('{m}')")
        ok(note and note["labels"][posts[2]] == ["架空の新しいラベル"] and "※" in note["text"], "保存した結果")
        app.tab("report"); app.page.wait_for_timeout(300)
        ok(f"{note['title']}" in app.page.inner_text("#raiPick"), "レポートのAIの回答に出ない")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("病名：分類の見出しのOCRの読み違い（呼吸回系の夫電）を「呼吸器系の疾患」に直し、呼吸器に分類する")
def t_ocr_chapter_name(app):
    r = app.js("""() => [cleanDiseaseName('呼吸回系の夫電'), cleanDiseaseName('消化田系の疾電'), cleanDiseaseName('神経系の疾患'), cleanDiseaseName('呼吸器系の疾患'), shortCat(classify('呼吸回系の夫電'))]""")
    eq(r[:4], ["呼吸器系の疾患", "消化器系の疾患", "神経系の疾患", "呼吸器系の疾患"], "読み違いを直す")
    ok("呼吸" in r[4], f"呼吸器に分類しない: {r[4]}")

@test("レポート：要旨は載せない。全体概況には上位の病名を載せず、疾病分類だけ")
def t_overview_no_topnames(app):
    for span in (1, 3):
        t = app.js(f"""async () => (await reportBlocksFor('2026-08', new Set(['overview']), null, {{ span: {span}, regions: [], posts: [] }})).blocks.filter(e => e && e.nodeType === 1).map(e => e.textContent).join('\\n')""")
        ok("主な病名（乙表" not in t and "病名では" not in t and "要旨" not in t, f"{span}か月：上位の病名・要旨が載る")
        ok("疾病分類" in t[t.index("1. 全体概況"):], f"{span}か月：疾病分類がない")

@test("12-23 の日替わりチェックの指摘：下垂体・副腎の病名の分類、章が3つ以下なら目次のページを作らない、1公館なら地域の小見出しなし、0件は「あった」と書かない、目的のカード5枚が1024でも1枚だけの段を作らない")
def t_daily_fix_1223(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.set_viewport_size({"width": 1024, "height": 768})
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        c = app.js("['クッシング症候群', '尿崩症', 'SIADH', '先端巨大症', '褐色細胞腫', 'プロラクチノーマ', '腎性尿崩症', '副腎不全'].map(n => shortCat(classify(n)))")
        eq(c, ["内分泌・代謝"] * 4 + ["新生物"] * 2 + ["腎尿路生殖器", "内分泌・代謝"], "下垂体・副腎の分類")
        # 1公館・2章：目次なし、地域の小見出しなし
        t = app.js("async () => (await reportBlocksFor('2026-08', new Set(['overview', 'summary']), null, { span: 1, regions: [], posts: ['ケニア'], sumLines: 5 })).blocks.filter(e => e && e.nodeType === 1).map(e => e.tagName + ':' + e.textContent).join('\\n')")
        ok("H1:目次" not in t and "H2:アフリカ" not in t and "H3:ケニア" in t, f"1公館の目次・小見出し: {t[:300]}")
        # 4章以上なら目次あり、複数公館なら地域の小見出しあり
        t2 = app.js("async () => (await reportBlocksFor('2026-08', new Set(['overview', 'visits', 'diseases', 'summary']), null, { span: 1, regions: [], posts: [], sumLines: 5 })).blocks.filter(e => e && e.nodeType === 1).map(e => e.tagName + ':' + e.textContent).join('\\n')")
        ok("H1:目次" in t2 and "H2:アフリカ" in t2, "4章の目次・地域の小見出し")
        # 期間の全体概況：0件の項目は書かない
        t3 = app.js("async () => (await reportBlocksFor('2026-08', new Set(['overview']), null, { span: 12, regions: [], posts: ['トルコ'] })).blocks.filter(e => e && e.nodeType === 1).map(e => e.textContent).join('\\n')")
        ok(not re.search(r"(巡回健診|医務官の交代)0件", t3), f"0件を書いている: {t3[-300:]}")
        # 目的のカード5枚が1段
        app.tab("report"); app.page.wait_for_timeout(300)
        tops = app.js("[...document.querySelectorAll('.purmain [data-rpur]')].map(x => Math.round(x.closest('label, .purcard').getBoundingClientRect().top))")
        rows = [tops.count(y) for y in sorted(set(tops))]
        ok(min(rows) >= 2, f"目的のカードが1枚だけの段がある: {tops}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("12-24 の日替わりチェックの指摘：血液のがん・エキノコックス症・挿管困難・高二酸化炭素血症の分類、短い章のあとで改ページしない、1地域の疾病分類×地域は表")
def t_daily_fix_1224(app):
    c = app.js("['多発性骨髄腫', '骨髄異形成症候群', '真性多血症', '本態性血小板血症', 'エキノコックス症', '包虫症', '挿管困難', '高二酸化炭素血症', 'CO2ナルコーシス', '悪性リンパ腫'].map(n => shortCat(classify(n)))")
    eq(c, ["新生物"] * 4 + ["感染症"] * 2 + ["外傷・中毒", "症状・徴候", "症状・徴候", "新生物"], "分類")
    # アフリカの「全体概況＋公館別サマリー」：全体概況が短いので、公館別サマリーは同じページから続く（表紙＋本文）
    n = app.js("""async () => { const bl = (await reportBlocksFor('2026-08', new Set(['overview', 'summary']), null, { span: 1, regions: ['アフリカ'], posts: [], sumLines: 5 })).blocks;
      const host = rp.el('div', 'rp-host'); document.body.appendChild(host);
      try { const pages = paginate(bl, host, 'h'); return pages.map(p => p.textContent.includes('1. 全体概況') + ':' + p.textContent.includes('2. 公館別サマリー')); } finally { host.remove(); } }""")
    ok(any(x == "true:true" for x in n), f"全体概況と公館別サマリーが同じページにない: {n}")
    # 章の途中から始まるのは、前の中身がページの3分の1に満たないときだけ
    n2 = app.js("""async () => { const bl = (await reportBlocksFor('2026-08', new Set(['overview', 'visits', 'diseases']), null, { span: 12, regions: [], posts: [] })).blocks;
      const host = rp.el('div', 'rp-host'); document.body.appendChild(host);
      try { paginate(bl, host, 'h'); return [...host.querySelectorAll('.rp-body h1')].filter(h => h.previousElementSibling).map(h => { const b = h.closest('.rp-body'); return (h.getBoundingClientRect().top - b.getBoundingClientRect().top) / b.clientHeight; }); } finally { host.remove(); } }""")
    ok(all(x < 0.4 for x in n2), f"長い中身のあとで改ページしない: {n2}")
    # 1地域だけの「疾病分類×地域」は件数の表
    t = app.js("async () => (await reportBlocksFor('2026-08', new Set(['stats']), null, { span: 12, regions: ['アフリカ'], posts: [], stats: ['heatcat'] })).blocks.filter(e => e && e.nodeType === 1).map(e => e.tagName + ':' + e.textContent).join('\\n')")
    ok("TABLE:疾病分類件数割合" in t and "対象が1地域（アフリカ）" in t, f"1地域の疾病分類×地域: {t[-400:]}")
    eq(app.errors, [], "画面のエラー")

@test("12-25 の日替わりチェックの指摘：悪性症候群・腹腔内の膿瘍などの分類、1地域の分類別件数は件数と割合、1公館の診断名トップ10は公館数なし")
def t_daily_fix_1225(app):
    c = app.js("['悪性症候群', '神経遮断薬悪性症候群', '悪性リンパ腫', '虫垂周囲膿瘍', '腸腰筋膿瘍', '皮下膿瘍', '骨盤臓器脱', '直腸瘤', '反回神経麻痺', '刺咬症', 'セロトニン症候群', '粘液水腫'].map(n => shortCat(classify(n)))")
    eq(c, ["神経", "神経", "新生物", "消化器", "筋骨格", "皮膚", "腎尿路生殖器", "腎尿路生殖器", "呼吸器", "外傷・中毒", "外傷・中毒", "内分泌・代謝"], "分類")
    heads = """async (o) => (await reportBlocksFor('2026-08', new Set(['diseases']), null, o)).blocks.filter(e => e && e.tagName === 'TABLE').map(e => [...e.tHead.rows[0].cells].map(x => x.textContent).join('|'))"""
    one = app.js(f"({heads})({{ span: 12, regions: [], posts: ['ケニア'] }})")
    ok("疾病分類|件数|割合" in one and "順位|診断名|分類|件数" in one and not any("公館数" in h for h in one), f"1公館: {one}")
    many = app.js(f"({heads})({{ span: 12, regions: [], posts: [] }})")
    ok(any(h.startswith("疾病分類|アフリカ") for h in many) and any(h.endswith("公館数") for h in many), f"全世界: {many}")
    one1 = app.js(f"({heads})({{ span: 1, regions: [], posts: ['ケニア'] }})")
    ok("疾病分類|件数|割合" in one1 and not any("公館数" in h for h in one1), f"1公館・1か月: {one1}")
    eq(app.errors, [], "画面のエラー")

@test("12-26 の日替わりチェックの指摘：提出率を四捨五入で100%にしない・締め切りの注、1公館の円グラフと小計・総計、先天の病名などの分類")
def t_daily_fix_1226(app):
    c = app.js("['先天性股関節脱臼', '肩関節脱臼', '肥厚性幽門狭窄症', '口蓋裂', '学習障害', '限局性学習症', '縊頸'].map(n => shortCat(classify(n)))")
    eq(c, ["筋骨格", "外傷・中毒", "消化器", "消化器", "精神・行動", "精神・行動", "外傷・中毒"], "分類")
    txt = """async (secs, o) => (await reportBlocksFor('2026-08', new Set(secs), null, o)).blocks.filter(e => e && e.nodeType === 1).map(e => e.tagName + ':' + e.textContent).join('\\n')"""
    # 1公館：地域別の円グラフなし（受診者の内訳だけ）、小計・総計の行なし、見出しは「疾病分類別の件数」
    r = app.js(f"""async () => {{ const bl = (await reportBlocksFor('2026-08', new Set(['visits', 'diseases']), null, {{ span: 12, regions: [], posts: ['ケニア'] }})).blocks.filter(e => e && e.nodeType === 1);
      return {{ imgs: bl.filter(e => e.classList && e.classList.contains('rp-fig')).map(e => e.querySelectorAll('img').length), t: bl.map(e => e.textContent).join('\\n') }}; }}""")
    ok(1 in r["imgs"] and "小計" not in r["t"] and "総計" not in r["t"] and "疾病分類別の件数（期間の合計）" in r["t"] and "分類別・地域別件数" not in r["t"], f"1公館: {r['imgs']} {r['t'][:300]}")
    r1 = app.js(f"({txt})(['visits'], {{ span: 1, regions: [], posts: ['ケニア'] }})")
    ok("小計" not in r1 and "総計" not in r1, "1公館・1か月の小計・総計")
    rw = app.js(f"({txt})(['visits', 'diseases'], {{ span: 12, regions: [], posts: [] }})")
    ok("小計" in rw and "総計" in rw and "分類別・地域別件数" in rw, "全世界は小計・総計あり")
    # 提出率：215/216 は 99.5%（100%にしない）、締め切りを過ぎた期間では注を出さない、表の月は古い順
    pc = app.js("""async () => { const bl = (await reportBlocksFor('2026-08', new Set(['submit']), null, { span: 12, regions: [], posts: [] })).blocks.filter(e => e && e.nodeType === 1);
      const th = bl.find(e => e.tagName === 'TABLE'); return { s: bl.map(e => e.textContent).join('\\n'), th: th ? [...th.tHead.rows[0].cells].map(c => c.textContent) : [] }; }""")
    ok("締め切りは翌月15日" not in pc["s"], "締め切りの注")
    import re as _re
    m = _re.search(r"期間の提出率：([0-9.]+)%（提出 (\d+)件／対象 (\d+)件）", pc["s"])
    ok(m and (m.group(2) == m.group(3)) == (m.group(1) == "100"), f"提出率: {m and m.group(0)} / {pc['s'][:400]}")
    eq(app.errors, [], "画面のエラー")

@test("12-27 の日替わりチェックの指摘：1地域の推移の線・地域の列・記述統計の全体行、提出状況の表の月の見出しと注、リンパ浮腫などの分類")
def t_daily_fix_1227(app):
    c = app.js("['リンパ浮腫', '浮腫', '乗り物酔い', '動揺病', 'バーンアウト', '燃え尽き症候群', 'ヘバーデン結節', 'ブシャール結節'].map(n => shortCat(classify(n)))")
    eq(c, ["循環器", "症状・徴候", "外傷・中毒", "外傷・中毒", "精神・行動", "精神・行動", "筋骨格", "筋骨格"], "分類")
    heads = """async (secs, o) => (await reportBlocksFor('2026-08', new Set(secs), null, o)).blocks.filter(e => e && e.tagName === 'TABLE').map(e => [...e.tHead.rows[0].cells].map(x => x.textContent).join('|'))"""
    one = app.js(f"({heads})(['visits'], {{ span: 12, regions: ['アフリカ'], posts: [] }})")
    ok(any(h.startswith("公館|提出月数") for h in one) and not any(h.startswith("地域|公館|提出月数") for h in one), f"1地域の公館別の表: {one}")
    many = app.js(f"({heads})(['visits'], {{ span: 12, regions: [], posts: [] }})")
    ok(any(h.startswith("地域|公館|提出月数") for h in many), f"全世界の公館別の表: {many}")
    d = app.js("async () => (await statsBlocks('2026-08', 12, ['desc'])).filter(e => e.tagName === 'TABLE').map(e => [...e.tBodies[0].rows].map(r => r.cells[0].textContent))")
    ok(d and d[0][-1] == "全体" and len(d[0]) > 2, f"全世界の記述統計: {d}")
    # 1地域の記述統計は「全体」の行なし
    d1 = app.js("async () => (await reportBlocksFor('2026-08', new Set(['stats']), null, { span: 12, regions: ['アフリカ'], posts: [], stats: ['desc'] })).blocks.filter(e => e && e.tagName === 'TABLE').map(e => [...e.tBodies[0].rows].map(r => r.cells[0].textContent))")
    ok(d1 and "全体" not in d1[0] and len(d1[0]) == 1, f"1地域の記述統計: {d1}")
    # 提出状況：月の列は数字だけ、注は「列の数字は月」、すべて提出が0公館なら注に出さない
    s = app.js("""async () => { const bl = (await reportBlocksFor('2026-08', new Set(['submit']), null, { span: 12, regions: [], posts: [] })).blocks.filter(e => e && e.nodeType === 1);
      const th = bl.find(e => e.tagName === 'TABLE'); return { th: th ? [...th.tHead.rows[0].cells].map(c => c.textContent) : [], t: bl.map(e => e.textContent).join('\\n') }; }""")
    ok("8" in s["th"] and "8月" not in s["th"] and "列の数字は月" in s["t"] and "すべて提出した0公館" not in s["t"], f"提出状況: {s['th']} {s['t'][-300:]}")
    eq(app.errors, [], "画面のエラー")

@test("12-28 の日替わりチェックの指摘：「…下血腫」を消化器にしない、1公館の全体概況に提出公館数の行を出さない、リンパ管炎などの分類")
def t_daily_fix_1228(app):
    c = app.js("['急性硬膜下血腫', '慢性硬膜下血腫', '皮下血腫', '爪下血腫', '骨膜下血腫', '下血', '大動脈解離', 'リンパ管炎', '哺乳不良', '不機嫌', '焦燥', '解離'].map(n => shortCat(classify(n)))")
    eq(c, ["外傷・中毒"] * 5 + ["消化器", "循環器", "皮膚", "症状・徴候", "症状・徴候", "症状・徴候", "精神・行動"], "分類")
    rows = """async (o) => (await reportBlocksFor('2026-08', new Set(['overview']), null, o)).blocks.filter(e => e && e.tagName === 'TABLE').map(e => [...e.tBodies[0].rows].map(r => r.cells[0].textContent))"""
    one = app.js(f"({rows})({{ span: 12, regions: [], posts: ['ケニア'] }})")
    ok(one and "提出公館数" not in one[0] and "受診者数" in one[0], f"1公館: {one}")
    many = app.js(f"({rows})({{ span: 12, regions: [], posts: [] }})")
    ok(many and "提出公館数" in many[0], f"全世界: {many}")
    eq(app.js("donutFig([{ label: 'a', value: 1 }], { forExport: true }).layout.margin.t"), 72, "PDF用の円グラフの上の余白")
    eq(app.errors, [], "画面のエラー")

@test("12-29 の日替わりチェックの指摘：一覧にない「…下血腫」も消化器にしない、1地域・1公館の見出しと表、前の期間比、手段の記載なし、分類")
def t_daily_fix_1229(app):
    c = app.js("['絨毛膜下血腫', '結膜下血腫', '腱膜下血腫', '下血', '子癇', '心タンポナーデ', 'リウマチ性心疾患', '筋弛緩薬アレルギー', '眼瞼裂傷', '熱失神', '歯性上顎洞炎', '野兎病', 'HbA1c高値', '抗凝固療法中'].map(n => shortCat(classify(n)))")
    eq(c, ["妊娠・出産", "眼", "外傷・中毒", "消化器", "妊娠・出産", "循環器", "循環器", "外傷・中毒", "外傷・中毒", "外傷・中毒", "呼吸器", "感染症", "症状・徴候", "検診・予防接種等(Z)"], "分類")
    blk = """async (secs, o) => { const bl = (await reportBlocksFor('2026-08', new Set(secs), null, o)).blocks.filter(e => e && e.nodeType === 1);
      return { heads: bl.filter(e => e.tagName === 'TABLE').map(e => [...e.tHead.rows[0].cells].map(x => x.textContent).join('|')), text: bl.map(e => e.textContent).join('\\n'),
        imgs: bl.flatMap(e => [...(e.tagName === 'IMG' ? [e] : e.querySelectorAll('img'))]).length }; }"""
    one = app.js(f"({blk})(['visits'], {{ span: 12, regions: ['アフリカ'], posts: [] }})")
    ok(not any("前の期間比" in h for h in one["heads"]) and "前の期間の月報がないため" in one["text"], f"前の期間がないときの公館別の表: {one['heads']}")
    p1 = app.js(f"({blk})(['visits'], {{ span: 12, regions: [], posts: ['ケニア'] }})")
    ok("公館別の受診者数" not in p1["text"] and not any(h.startswith("公館|提出月数") for h in p1["heads"]), f"1公館の公館別の表: {p1['heads']}")
    occ = app.js(f"({blk})(['stats'], {{ span: 12, regions: ['アフリカ'], posts: [], stats: ['occ', 'box', 'watch'] }})")
    ok(any(h.startswith("月報数|") for h in occ["heads"]) and "ばらつき（地域別）" not in occ["text"], f"1地域の産業保健・ばらつき: {occ['heads']}")
    ok(not any("該当する病名なし）" in occ["text"] for _ in [0]), "0件の群が表に残っている")
    eq(app.js("evacBreakdownText([{ means: 'エアアンビュランス', cond: '' }, { means: '', cond: '' }, { means: '', cond: '' }]).replace(/^.*手段：/, '')"), "エアアンビュランス 1、手段の記載がないもの 2。", "手段の内訳")
    eq(app.errors, [], "画面のエラー")

@test("12-30 の日替わりチェックの指摘：表の「,」入りの数を右寄せ、全提出なら提出率のグラフなし、前の期間がなければ比較の節なし、1地域の見出し、分類")
def t_daily_fix_1230(app):
    c = app.js("['自家中毒', '周期性嘔吐症', '寝汗', 'シェーグレン症候群', 'むちゃ食い障害', 'ナルコレプシー', 'リストカット', '自傷行為', '血管性浮腫', 'スナノミ症', '淋菌性結膜炎', '遠視', '逆子', '排卵痛', '凍死', 'ボツリヌス症'].map(n => shortCat(classify(n)))")
    eq(c, ["消化器", "消化器", "症状・徴候", "筋骨格", "精神・行動", "神経", "外傷・中毒", "精神・行動", "外傷・中毒", "感染症", "感染症", "眼", "妊娠・出産", "腎尿路生殖器", "外傷・中毒", "感染症"], "分類")
    eq(app.js("[...rp.TABLE(['a', 'b'], [['x', '2,317'], ['y', '546']]).tBodies[0].rows].map(r => r.cells[1].classList.contains('num'))"), [True, True], "「,」入りの数も右寄せ")
    blk = """async (secs, o) => { const bl = (await reportBlocksFor('2026-08', new Set(secs), null, o)).blocks.filter(e => e && e.nodeType === 1);
      return { heads: bl.filter(e => /^H/.test(e.tagName)).map(e => e.textContent), imgs: bl.flatMap(e => [...(e.tagName === 'IMG' ? [e] : e.querySelectorAll('img'))]).length }; }"""
    r = app.js(f"({blk})(['stats'], {{ span: 12, regions: ['アフリカ'], posts: [], stats: ['change', 'share', 'heatcat'] }})")
    ok(not any("前の期間と比べて" in h for h in r["heads"]), f"前の期間がないのに比較の節がある: {r['heads']}")
    ok("受診者の構成比" in r["heads"] and "疾病分類別の件数" in r["heads"] and not any("地域" in h for h in r["heads"] if h in ("構成比（地域別）", "疾病分類×地域")), f"1地域の見出し: {r['heads']}")
    eq(app.errors, [], "画面のエラー")

@test("12-31 の日替わりチェックの指摘：AI分析のまとめで回答がないときの案内、1公館で報告公館数の列なし、頚椎ヘルニア・熱ストレス・膵嚢胞などの分類")
def t_daily_fix_1231(app):
    c = app.js("['頚椎ヘルニア', '腰椎ヘルニア', '鼠径ヘルニア', '熱ストレス', '時差勤務', '抗マラリア薬', '膵嚢胞', '乳房切除後疼痛症候群', '非心臓性胸痛', 'O157', 'ニキビ', 'たむし', '肩の痛み', '入眠困難', '咬み傷', '植皮', '自傷行為'].map(w => shortCat(classify(w)))")
    eq(c, ["筋骨格", "筋骨格", "消化器", "外傷・中毒", "検診・予防接種等(Z)", "検診・予防接種等(Z)", "消化器", "神経", "症状・徴候", "感染症", "皮膚", "感染症", "筋骨格", "精神・行動", "外傷・中毒", "検診・予防接種等(Z)", "精神・行動"], "12-31 の分類")
    blk = """async (o) => { const bl = (await reportBlocksFor('2026-08', new Set(['stats']), null, o)).blocks.filter(e => e && e.nodeType === 1);
      return bl.flatMap(e => [...(e.tagName === 'TABLE' ? [e] : e.querySelectorAll('table'))]).map(t => [...t.querySelectorAll('th')].map(x => x.textContent).join('|')); }"""
    p1 = app.js("Object.values(state.reports).filter(r => r.month === '2026-08').map(r => r.post)[0]")
    hs = app.js(f"({blk})({{ span: 12, regions: [], posts: ['{p1}'], stats: ['watch'] }})")
    ok(hs and not any("報告公館数" in h for h in hs), f"1公館なのに報告公館数の列: {hs}")
    hs2 = app.js(f"({blk})({{ span: 12, regions: [], posts: [], stats: ['watch'] }})")
    ok(any("報告公館数" in h for h in hs2), f"複数公館で報告公館数の列がない: {hs2}")
    app.js("state.aiNotes = []")
    app.tab("report")
    app.js("document.querySelectorAll('[data-rpur]').forEach(c => { if (c.checked) { c.checked = false; c.dispatchEvent(new Event('change')); } }); const a = document.querySelector('[data-rpur=\"ai\"]'); a.checked = true; a.dispatchEvent(new Event('change'));")
    note = app.js("document.getElementById('rpurNote').textContent")
    ok("保存したAIの回答はまだありません" in note and "項目を1個" in note, f"AI分析のまとめの案内: {note}")
    ok(app.js("!!document.getElementById('rpurGoAi')"), "AI分析のタブへのボタンがない")
    eq(app.errors, [], "画面のエラー")

@test("01-01 の日替わりチェックの指摘：提出状況の地域・催促の一覧、ダッシュボードの表の並べ替え、推移の病名、地域を比べるの案内、新しい行に自分の公館、異動の地域、サマリーの重複、分類")
def t_daily_fix_0101(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        c = app.js("['MAC症', 'エルシニア腸炎', '水いぼ', 'PONV', '耐糖能異常', '発熱性好中球減少', '体組成', '術前診察', 'カンピロバクター腸炎'].map(w => shortCat(classify(w)))")
        eq(c, ["感染症", "感染症", "感染症", "外傷・中毒", "内分泌・代謝", "血液", "検診・予防接種等(Z)", "検診・予防接種等(Z)", "感染症"], "01-01 の分類")
        # 取り込み：地域で絞り、催促の一覧に医務官のいない公館を入れない
        app.js("window.__clip = []; navigator.clipboard.writeText = (x) => { window.__clip.push(x); return Promise.resolve(); }")
        app.tab("import")
        app.page.select_option("#sReg", "中東"); app.page.wait_for_timeout(200)
        rows = app.js("[...document.querySelectorAll('#submitCard tbody tr:not(.sub) td.sreg')].map(t => t.textContent)")
        ok(rows and all(r == "中東" for r in rows), f"中東に絞れていない: {rows}")
        ok(app.js("document.querySelectorAll('#submitCard tr.nostaff').length") >= 1, "医務官のいない公館が灰色になっていない")
        if app.js("!!document.getElementById('sCopy')"):
            app.page.click("#sCopy"); app.page.wait_for_timeout(200)
            clip = app.js("window.__clip.join('\\n')")
            ok("イエメン" not in clip and "シリア" not in clip, f"催促の一覧に医務官のいない公館: {clip}")
        app.page.select_option("#sReg", "")
        # ダッシュボード：見出しで並べ替え
        app.tab("dashboard")
        app.js("[...document.querySelectorAll('table.sortable th')].find(h => /前月比/.test(h.textContent)).click()")
        r = app.js("(() => { const tb = document.querySelector('table.sortable'); const th = [...tb.querySelectorAll('th')].find(h => /前月比/.test(h.textContent)); const i = th.cellIndex; return [th.getAttribute('aria-sort'), [...tb.tBodies[0].rows].slice(0, 5).map(r => Number(r.cells[i].textContent.replace('+', '')))]; })()")
        eq(r[0], "descending", "前月比の並べ替え")
        ok(r[1] == sorted(r[1], reverse=True), f"大きい順になっていない: {r[1]}")
        ok("退避中" in app.js("[...document.querySelectorAll('h3')].find(h => /未提出公館/.test(h.textContent)).textContent"), "未提出公館の見出しの説明")
        # アラートの病名 → 推移の病名
        dis = app.js("(() => { const b = document.querySelector('[data-trend-dis]'); if (!b) return null; b.click(); return b.dataset.trendDis; })()")
        ok(dis, "アラートの病名のボタンがない")
        app.page.wait_for_selector("#tdis", timeout=8000)
        eq(app.js("document.getElementById('tdis').value"), dis, "推移の病名")
        ok(app.js("!!document.querySelector('#t3 .main-svg, #t3 svg') || /乙表/.test(document.getElementById('t3').textContent)"), "病名のグラフ・説明がない")
        app.js("(() => { const s = document.getElementById('tdis'); s.value = s.options[1].value; s.dispatchEvent(new Event('change')); })()"); app.page.wait_for_timeout(300)
        ok(app.js("!!document.querySelector('#t3 .main-svg')"), "病名を選び直してもグラフがない")
        # 新しい行に自分の公館
        app.js("savePref('homePost', 'フィジー')"); app.tab("hogo")
        app.page.click("#caddRow")
        eq(app.js("[...document.querySelectorAll('#ct tbody tr.caserow')].pop().querySelector('[data-f=post]').value"), "フィジー", "新しい行の公館")
        app.tab("junkai"); app.page.click("#addJ")
        eq(app.js("[...document.querySelectorAll('#jt tbody tr')].pop().querySelector('[data-f=from]').value"), "フィジー", "巡回健診の新しい行の実施公館")
        ok(app.js("[...document.querySelectorAll('#jt [data-f=period]')].pop().placeholder").startswith("例"), "期間の例")
        # 異動：地域で絞る
        app.tab("transfer"); app.page.click('[data-trreg="北米"]'); app.page.wait_for_timeout(200)
        regs = app.js("[...document.querySelectorAll('.trgrid[data-rkey=trListH] tbody tr')].map(r => r.cells[1].textContent)")
        ok(regs and all(x == "北米" for x in regs), f"異動を北米に絞れていない: {regs}")
        app.js("savePref('trRegion', '')")
        # 地域を比べる：1地域なら案内
        app.tab("report")
        app.js("document.querySelectorAll('details.purmore').forEach(d => d.open = true)")
        app.page.click('[data-rreg=""]'); app.page.click('[data-rreg="北米"]')
        app.js("const c = document.querySelector('[data-rpur=\"region\"]'); if (!c.checked) { c.checked = true; c.dispatchEvent(new Event('change')); }")
        ok(app.js("!document.getElementById('rcmpWarn').hidden"), "地域を比べるの案内が出ない")
        app.page.click("#rcmpAll"); app.page.wait_for_timeout(200)
        ok(app.js("document.getElementById('rcmpWarn').hidden"), "全世界にしても案内が消えない")
        app.js("savePref('reportLastMade', { fmt: 'pdf', at: Date.now() })"); app.tab("dashboard"); app.tab("report")
        ok(app.js("!!document.getElementById('rlastGo')"), "前回と同じ設定で作成のボタンがない")
        # サマリー：感染症の動向と感染症・公衆衛生が同じ話にならない
        L = app.js("ruleSummary('2026-08', 'ガーナ', 10).split('\\n')")
        ok(not ("流行・増加が報告されている" in L[3] and "マラリア" in L[4]) and ("次の行" in L[3] or "マラリア" not in L[4]), f"感染症の2行が重複: {L[3]} / {L[4]}")
        eq(app.errors, [], "画面のエラー")
    finally:
        app.close()

@test("01-02 の日替わりチェックの指摘：レポートに入れた図表に印、1公館の病名の推移、サマリーのボタン、デモの妊娠・出産、分類")
def t_daily_fix_0102(browser, base):
    app = App(browser, base, "?demo=1"); pg = app.page
    pg.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
    for w, c in [("PMS", "腎尿路生殖器"), ("睡眠衛生", "検診・予防接種等(Z)"), ("術後嘔吐", "外傷・中毒")]:
        eq(app.js(f"shortCat(classify({w!r}))"), c, w)
    app.tab("map")
    opts = app.js("[...document.querySelectorAll('#cat option')].map(o => o.textContent)")
    ok("妊娠・出産" in opts and "新生物" in opts, f"デモの地図に妊娠・出産・新生物: {opts}")
    # 自由集計の「レポートに入れる」→ 知らせのボタンでレポートへ → 印が付いている
    app.tab("stats"); pg.locator("#fsPlot").scroll_into_view_if_needed(); pg.select_option("#fsX", label="病名（まとめ）")
    pg.wait_for_function("document.getElementById('fsPlot').data", timeout=20000); pg.click("#fsToReport"); pg.wait_for_selector("#toast .toastbtn", timeout=15000)
    pg.click("#toast .toastbtn"); pg.wait_for_selector("#rsnPick [data-rsn]", timeout=15000); pg.wait_for_timeout(300)
    eq(app.js("page"), "report", "レポートのタブが開く")
    ok(app.js("document.querySelector('#rsnPick [data-rsn]').checked"), "保存した図表に印")
    ok(app.js("document.querySelector('[data-rsec=\"stats\"]').checked"), "統計分析の章に入る")
    # 自分の公館1つ：報告公館数の線を出さない
    app.js("(savePref('homePost', 'ガーナ'), 0)"); app.tab("trend"); pg.wait_for_timeout(600)
    app.js("$('#treg').value = '@home'; $('#treg').onchange()"); pg.wait_for_timeout(600)
    eq(app.js("document.getElementById('t3').data.length"), 1, "1公館は棒だけ")
    app.js("$('#treg').value = 'アフリカ'; $('#treg').onchange()"); pg.wait_for_timeout(600)
    eq(app.js("document.getElementById('t3').data.length"), 2, "地域は報告公館数の線も")
    # サマリー：地域を選ぶとボタンの文字も変わる
    app.tab("summary"); pg.select_option("#sreg", "アフリカ"); pg.wait_for_timeout(300)
    t = app.js("document.getElementById('sumDocxL').textContent")
    ok(t.startswith("アフリカのサマリー（") and "公館）を Word で保存" in t, t)
    eq(app.errors, [], "エラー")


@test("デモ表示：全タブがエラーなく表示でき、実データに書き込まない")
def t_demo(browser, base):
    app = App(browser, base, "?demo=1")
    try:
        app.page.wait_for_function("demoMode && Object.keys(state.reports).length > 50", timeout=30000)
        for name in app.js("[...document.querySelectorAll('#tabs button[data-page]')].map(b => b.dataset.page)"):
            before = len(app.errors)
            app.tab(name)
            eq(app.errors[before:], [], f"デモ「{name}」タブのエラー")
        eq(app.js("idb.get('state').then(s => s ? Object.keys(s.reports).length : 0)"), 0, "デモのデータが保存領域に書かれている")
        eq(app.external, [], "デモ表示中の外部通信")
    finally:
        app.close()


@test("地図：国・首都・都市のカードを開いても外部に接続しない（Wikipedia の自動読み込み・旅行リンクなし）")
def t_place_card(app):
    app.tab("map")
    app.page.wait_for_function("!!document.getElementById('wmap') && !!document.getElementById('wmap').data")
    before = len(app.external)
    html = app.js("""(() => { const c = PLACES.capitals.find(r => r[0] === 'ナイロビ') || PLACES.capitals[0];
        openPlaceCard({kind: 'capital', name: c[0], iso: c[4], pop: c[3], en: c[5]});
        openPlaceCard({kind: 'country', name: 'ブータン', iso: 'BTN'});
        return document.querySelector('#postcard').innerHTML; })()""")
    app.page.wait_for_timeout(800)
    eq(app.external[before:], [], "カードを開いたときの外部通信")
    for word in ["google.com/travel", "booking.com", "expedia", "wikisum"]:
        ok(word not in html, f"カードに「{word}」が残っている")
    ok("ja.wikipedia.org/wiki/" in html, "Wikipedia へのリンク（押したときだけ開く）がない")
    app.js("openPostCard(['ケニア'])")
    html = app.js("document.querySelector('#postcard').innerHTML")
    ok("google.com/travel" not in html and "booking.com" not in html, "公館カードに旅行リンクが残っている")
    eq(app.js("document.querySelectorAll('canvas.sattex, .mapctl [data-skin], #tabs [data-page=whm]').length"), 0, "衛星写真・医療情報マップが残っている")


@test("外部への通信：取り込みから出力まで一度もない")
def t_network(app):
    eq(app.external, [], "外部への通信")


# ----------------------------------------------------------------------- 実行

def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    srv = start_server()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    folder = fixtures.build(tempfile.mkdtemp(prefix="geppou_test_"))
    failed = 0
    t0 = time.time()
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
        app = App(browser, base)
        try:
            app.drafts = import_fixtures(app, folder)
        except Exception:
            print("✗ 見本の月報を取り込めませんでした")
            traceback.print_exc()
            return 1
        for name, fn in TESTS:
            if only and only not in name:
                continue
            try:
                if fn.__code__.co_argcount == 2:
                    fn(browser, base)
                else:
                    fn(app)
                print(f"✓ {name}")
            except Exception as e:
                failed += 1
                print(f"✗ {name}\n    {e if isinstance(e, AssertionError) else traceback.format_exc()}")
        if app.errors:
            failed += 1
            print("✗ 画面のエラー:\n    " + "\n    ".join(app.errors))
        app.close()
        browser.close()
    srv.shutdown()
    n = sum(1 for name, _ in TESTS if only in name)
    print(f"\n{n - failed if failed <= n else 0}/{n} 件 成功（{time.time() - t0:.0f}秒）" + ("" if not failed else f"　失敗 {failed}件"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
