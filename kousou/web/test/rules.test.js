// node web/test/rules.test.js  — 判定ロジックのテスト（架空データ）
const assert = require("assert");
const path = require("path");
const fs = require("fs");
const { Reviewer, ERROR, CHECK } = require("../src/rules.js");

const DATA = path.join(__dirname, "../../python/kousou");
const rules = JSON.parse(fs.readFileSync(path.join(DATA, "rules.json"), "utf8"));
const master = JSON.parse(fs.readFileSync(path.join(DATA, "drug_master.json"), "utf8")).drugs;
const rv = new Reviewer(rules, master, "2026-10-29");

const drug = (name, st, unit, perDay, days, kw = {}) => Object.assign({
  name_as_written: name, generic_name: "", corrected_name: "", name_exists: true, strength_value: st, strength_unit: unit,
  strength_exists: "はい", dosage_form: "錠剤", cold_storage: false, in_diagnosis: true, in_instruction: true,
  diag_daily_units: perDay, inst_daily_units: perDay, adjustable_max_units: null, quantity_indeterminate: false,
  days, quantity: perDay * days, generic_prescription: false, is_psychotropic: "いいえ", is_new_drug: "いいえ",
  is_female_hormone_cycle: false, approved_max_daily: null, approved_max_unit: "", indication: "適応内" }, kw);

function kase(name, code, mission, apply, issue, disease, drugs, { sign = "自筆署名", seal = "はい", app = {} } = {}) {
  const doc = { signature: sign, seal, doctor_name: "架空医師", doctor_mission: "在架空国大使館" };
  return { id: name, extraction: {
    application: Object.assign({ present: true, apply_date: apply, applicant_name: name, patient_name: name, patient_relation: "本人",
      staff_code: code, mission_name: mission, mission_code: "12345", consent_item_count: 11, consent_wording_current: "はい",
      consent_unchecked_items: [], consent9_old_wording: false, old_form_features: "", written_by_other: "いいえ",
      proxy_letter_present: false, proxy_letter_signed: "不明", proxy_name: "" }, app),
    diagnosis: Object.assign({ present: true, issue_date: issue, patient_name: name, staff_code: code, name_code_swapped: false,
      disease, has_dosage: true, original_sent_later: false }, doc),
    instruction: Object.assign({ present: true, issue_date: issue, patient_name: name, no_generic_checked: false }, doc),
    drugs, reading_uncertainties: [] } };
}
const items = c => rv.review(c).map(f => f.sev + "|" + f.item);
const has = (c, sev, item) => assert.ok(items(c).includes(sev + "|" + item), `${c.id}: ${sev} ${item} が無い → ${items(c)}`);
const hasNot = (c, pred, label) => assert.ok(!rv.review(c).some(pred), `${c.id}: ${label} → ${items(c)}`);

has(kase("一郎", "A012345", "在架空国大使館", "2026-10-20", "2026-10-10", "高血圧症", [drug("アムロジピン錠10mg", 10, "mg", 2, 30)]), ERROR, "⑫用量上限");
has(kase("花子", "0234567", "在架空国大使館", "2026-10-20", "2026-10-10", "雀卵斑", [drug("シナール配合錠", null, "", 3, 30)]), ERROR, "⑬保険適応");
const jiro = kase("次郎", "345678", "在キューバ日本国大使館", "2026-10-21", "2026-10-12", "不眠症", [drug("マイスリー錠5mg", 5, "mg", 1, 30)], { seal: "いいえ" });
has(jiro, ERROR, "⑦向精神薬");
hasNot(jiro, f => f.item === "署名・押印" && f.sev === ERROR, "キューバは押印なし可");
const saburo = kase("三郎", "a456789", "在架空国総領事館", "2026-10-22", "2026-10-15", "甲状腺機能低下症", [drug("チラーヂンS錠12.5μg", 12.5, "μg", 1, 100)]);
has(saburo, ERROR, "⑩規格");
hasNot(saburo, f => f.item.includes("数量") || f.item === "②職員コード", "100日分・a付きコードは指摘しない");
hasNot(kase("四郎", "567890", "在架空国大使館", "2026-10-22", "2026-10-15", "脂質異常症", [drug("リピトール錠10mg", 10, "mg", 4, 90)]),
  f => f.sev === ERROR || f.sev === CHECK, "確認済み処方はクリーン");
has(kase("五郎", "1", "在架空国大使館", "2026-10-05", "2026-01-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)], { sign: "記名" }), ERROR, "①有効期限");
has(kase("七郎", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)], { sign: "記名" }), ERROR, "署名・押印");
has(kase("六郎", "1", "在架空国大使館", "2026-09-20", "2026-09-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)], { sign: "記名" }), ERROR, "署名・押印");   // 9月の書類でも自筆署名と押印は必須
has(kase("六子", "1", "在架空国大使館", "2026-09-20", "2026-08-30", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)], { seal: "いいえ" }), ERROR, "署名・押印");   // 押印だけ無い
has(kase("八郎", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)],
  { app: { proxy_letter_present: true, proxy_letter_signed: "はい" } }), ERROR, "⑪委任状");
has(kase("九子", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "月経困難症", [drug("ヤーズ配合錠", null, "", 1, 100)]), CHECK, "28日周期");
hasNot(kase("十子", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "子宮内膜症", [drug("ディナゲスト錠1mg", 1, "mg", 2, 100)]),
  f => f.item === "28日周期", "ジエノゲスト100日は指摘しない");

hasNot(kase("十一郎", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "不眠症", [drug("ルネスタ錠2mg", 2, "mg", 1, 30)]),
  f => f.item === "⑦向精神薬", "エスゾピクロンは向精神薬指定なし・購送可");
// バッチ横断：原本流用・前回比較
const a = kase("同一", "111", "在架空国大使館", "2026-10-20", "2026-10-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)]);
const b = JSON.parse(JSON.stringify(a)); b.id = "同一2"; b.extraction.application.apply_date = "2026-10-25";
const x = rv.batchChecks([a, b], []);
assert.ok(x[a.id].some(f => f.item === "⑥原本流用"), "原本流用");
const hist = rv.historyEntries([a], "前回");
const c = JSON.parse(JSON.stringify(a)); c.id = "今回"; c.extraction.application.apply_date = "2026-11-20"; c.extraction.diagnosis.issue_date = "2026-11-10";
c.extraction.instruction.issue_date = "2026-11-10"; c.extraction.drugs[0].strength_value = 10;
assert.ok(rv.batchChecks([c], hist)[c.id].some(f => f.item === "前回比較" && f.sev === CHECK), "用量変更");

// 第二弾（2026/10/19）の不備に合わせた判定
has(kase("十二子", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "月経困難症",
  [drug("ヤーズフレックス配合錠", null, "", 1, 84), drug("ヤーズフレックス配合錠", null, "", 1, 56)]), ERROR, "⑦日数制限");     // 84＋56＝140日＞100日
has(kase("十三子", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "月経困難症", [drug("ヤーズフレックス配合錠", null, "", 1, 120)]), ERROR, "⑦日数制限");   // 購送は100日分が限度（添付文書の120日ではない）
has(kase("十四郎", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "気管支喘息", [drug("アレグラ錠60mg", 60, "mg", 2, 30)]), CHECK, "⑬保険適応");
has(kase("十五郎", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 30)], { app: { consent9_old_wording: true } }), ERROR, "同意チェック");
// 同じ人の申込みが同じ束に2件：ヤーズフレックス 84日＋56日＝140日＞100日（別の申込み同士でも合わせて見る）
{ const y1 = kase("十四子", "91430", "在架空国大使館", "2026-10-02", "2026-10-01", "月経困難症", [drug("ヤーズフレックス配合錠", null, "", 1, 84)]);
  const y2 = Object.assign(kase("十四子", "91430", "在架空国大使館", "2026-10-01", "2026-09-28", "月経困難症", [drug("ヤーズフレックス配合錠", null, "", 1, 56)]), { id: "十四子b" });
  const yx = rv.batchChecks([y1, y2], []);
  assert.ok(yx[y1.id].some(f => f.item === "⑦日数制限" && f.sev === ERROR) && yx[y2.id].some(f => f.item === "⑦日数制限"), "別の申込みと合わせて140日"); }
// 向精神薬の指摘には「特別許可あり」ボタン用の情報（療養者・薬）が付く。登録すると参考表示になる
{ const k = kase("十五子", "1", "在架空国大使館", "2026-10-20", "2026-10-10", "不安神経症", [drug("デパス錠0.5mg", 0.5, "mg", 1, 30)]);
  const f = rv.review(k).find(x => x.item === "⑦向精神薬");
  assert.ok(f && f.sev === ERROR && f.permit && f.permit.patient === "十五子" && f.permit.drug, "permit情報");
  const rv2 = new Reviewer(Object.assign({}, rules, { psych_permits: [f.permit] }), master, "2026-10-29");
  assert.ok(rv2.review(k).some(x => x.item === "⑦向精神薬" && x.sev !== ERROR), "許可登録後はエラーにしない"); }
// 押印なし（画像から判定）：新様式の日付で申込日が厳格化の前でも、押印が無ければ知らせる
{ const k = kase("十六子", "1", "在架空国大使館", "2026-09-20", "2026-09-10", "高血圧症", [drug("アムロジピン錠", 5, "mg", 1, 30)], { seal: "いいえ" });
  assert.ok(rv.review(k).some(f => f.item === "署名・押印" && f.sev === ERROR && /押印がありません/.test(f.msg)), "押印なし（中間の時期）"); }
console.log("rules.test.js OK");
// 12/1 の束から：同じ人の同じ薬の申込みが2件（職員番号の1桁の読み違いがあっても）
{
  const a = kase("架空一郎", "10532", "在架空国大使館", "2026-11-02", "2026-11-02", "家族性高コレステロール血症", [drug("アトルバスタチン錠10mg", 10, "mg", 3, 100)]);
  const b = kase("架空一郎", "10592", "在架空国大使館", "2026-10-30", "2026-10-30", "家族性高コレステロール血症", [drug("アトルバスタチン錠10mg", 10, "mg", 3, 100)]);
  b.id = "架空一郎2";
  const x = rv.batchChecks([a, b], []);
  assert.ok(x[a.id].some(f => f.item === "重複申込み") && x[b.id].some(f => f.item === "重複申込み"), JSON.stringify(x));
}
console.log("12/1 rules ok");

// 申込書の続柄は「本人」なのに、診断書の職員コードに「（妻）」
{
  const c = kase("花子", "A012345", "在架空国大使館", "2026-11-27", "2026-11-27", "高血圧症", [drug("アムロジピン錠5mg", 5, "mg", 1, 30)]);
  hasNot(c, f => f.item === "続柄", "続柄の指摘は出ない");
  c.extraction.diagnosis.code_relation = "妻";
  has(c, CHECK, "続柄");
  c.extraction.application.patient_relation = "配偶者";
  hasNot(c, f => f.item === "続柄", "申込書も配偶者なら出ない");
}

// 28日周期製剤：「4サイクル分」と書いてあるのに84日分（3サイクル）
{
  const c = kase("周子", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "月経困難症", [drug("ヤーズ配合錠", null, "", 1, 84)]);
  hasNot(c, f => f.item === "28日周期", "84日だけなら出ない");
  c.extraction.instruction.cycles = "3";
  hasNot(c, f => f.item === "28日周期", "3サイクル84日は合っている");
  c.extraction.instruction.cycles = "4";
  has(c, CHECK, "28日周期");
}

// 28日周期製剤は3周期（84日分）まで
has(kase("三周子", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "月経困難症", [drug("フリウェル配合錠ULD", null, "", 1, 112)]), ERROR, "28日周期");
hasNot(kase("三周美", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "月経困難症", [drug("フリウェル配合錠ULD", null, "", 1, 84)]),
  f => f.item === "28日周期", "84日（3周期）は出ない");
hasNot(kase("連続子", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "月経困難症", [drug("ヤーズフレックス配合錠", null, "", 1, 112)]),
  f => f.sev === ERROR && f.item === "28日周期", "ヤーズフレックス（連続投与）は3周期の上限にかけない");
// 購送は100日分が限度
has(kase("百一郎", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 120)]), ERROR, "⑦日数制限");
hasNot(kase("百郎", "1", "在架空国大使館", "2026-11-27", "2026-11-24", "高血圧症", [drug("ノルバスク錠5mg", 5, "mg", 1, 100)]),
  f => f.item === "⑦日数制限", "100日分ちょうどは出ない");

// ARBの重複（単剤＋配合剤）
{
  const c = kase("重郎", "1", "在架空国大使館", "2026-11-27", "2026-11-26", "高血圧症", [drug("ブロプレス錠4mg", 4, "mg", 1, 100), drug("プレミネント配合錠LD", null, "", 1, 100), drug("アムロジピン錠5mg", 5, "mg", 1, 100)]);
  has(c, CHECK, "同効薬の重複");
  hasNot(kase("単郎", "1", "在架空国大使館", "2026-11-27", "2026-11-26", "高血圧症", [drug("テルミサルタン錠40mg", 40, "mg", 1, 100), drug("アムロジピン錠5mg", 5, "mg", 1, 100)]), f => f.item === "同効薬の重複", "ARB1剤＋Ca拮抗薬は出ない");
}
// 申込日の年が「2028年」と読めた
{
  const c = kase("年郎", "1", "在架空国大使館", "2026-12-01", "2026-11-30", "高血圧症", [drug("アムロジピン錠5mg", 5, "mg", 1, 100)], { app: { apply_year_read: "2028" } });
  assert.ok(rv.review(c).some(f => f.item === "①日付" && /2028年/.test(f.msg || f.message || JSON.stringify(f))), "年の読み替えの知らせが無い");
}

// 同意チェック欄の後半が読めない申込書は要確認／同意チェック欄が無い古い様式Aはエラー／「リュウマチ」は「リウマチ」として適応を見る
{
  const d = [drug("アムロジピン錠5mg", 5, "mg", 1, 100)];
  has(kase("切子", "A0123456", "在架空国大使館", "2026-12-04", "2026-12-04", "高血圧症", d, { app: { consent_missing_items: "8,9,10,11" } }), CHECK, "同意チェック");
  const oldA = kase("古子", "A0123456", "在架空国大使館", "2026-12-04", "2026-12-04", "高血圧症", d, { app: { consent_item_count: 0, old_form_features: "同意チェック欄が無い古い様式" } });
  has(oldA, ERROR, "申込書様式");
  assert.ok(rv.review(oldA).some(f => /同意チェック欄が無い古い様式/.test(f.msg) && !/0項目/.test(f.msg)));
  hasNot(kase("梨子", "A0123456", "在架空国大使館", "2026-12-04", "2026-12-04", "慢性関節リュウマチ", [drug("ジセレカ錠200mg", 200, "mg", 1, 100)]), f => f.item === "⑬保険適応", "リュウマチ＝リウマチ");
  console.log("12/15 rules ok");
}
