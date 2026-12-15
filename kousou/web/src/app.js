/* 購送書類審査（ブラウザ単体版）。外部通信なし。判定ロジックは rules.js。 */
(function () {
  "use strict";
  const { Reviewer, ERROR, CHECK, MINOR, INFO, SEV_ORDER, norm } = window.KousouRules;
  const TYPES = ["申込書", "診断書", "指示書", "委任状", "裏面", "その他", "白紙"];
  const DOC_ORDER = { "申込書": 0, "診断書": 1, "指示書": 2, "委任状": 3, "その他": 4 };
  const KEY_TYPES = { "1": "申込書", "2": "診断書", "3": "指示書", "4": "委任状", "5": "その他", "6": "裏面", "0": "白紙" };
  // 書類の並び：申込書→診断書→指示書→委任状。裏面・その他は、スキャン順で直前の書類（表）のすぐ後ろに置く
  function ordered(pages) {
    const scan = p => S.pages.indexOf(p), inScan = [...pages].sort((a, b) => scan(a) - scan(b)), key = new Map();
    let last = null;
    for (const p of inScan) {
      if (p.type === "裏面" || p.type === "その他") key.set(p, last != null ? last + 0.001 * (1 + inScan.indexOf(p)) : 9e6 + scan(p));
      else { last = (DOC_ORDER[p.type] ?? 5) * 1e5 + scan(p); key.set(p, last); }
    }
    return inScan.sort((a, b) => key.get(a) - key.get(b));
  }
  const BLANK_RATIO = 0.005, INK_TH = 160;
  const SEV_CLASS = { [ERROR]: "s-err", [CHECK]: "s-chk", [MINOR]: "s-min", [INFO]: "s-inf" };
  const FORMS = ["錠剤", "カプセル", "顆粒", "散剤", "貼付剤", "液剤", "軟膏・クリーム", "スプレー・吸入", "坐剤", "注射", "冷所保存品", "その他"];

  const LS = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { } },
  };
  const S = {
    rules: LS.get("kousou.rules", null) || window.DEFAULT_RULES,
    custom: LS.get("kousou.masterCustom", []),   // 画面で追加・上書きした品目だけを保存する（既定マスタの更新はそのまま反映される）
    master: null,
    scans: [],     // {name, bytes, pdf}
    pages: [],     // {key, scan, idx, ink, blank, type, start, thumb}
    data: {},      // 案件キー（先頭ページのkey）→ 入力内容
    cur: null, sel: 0, step: "split",
    ocr: {},       // ページキー → OCRで読み取った文字（保存しない）
    ocrDone: {},
    ocrMeta: {},   // ページキー → {confidence, rotation}
  };
  const LEGAL = KousouMaster.legalFrom(window.BANNED_DRUGS, window.KISEI_DATA);
  const YAKKA = new KousouYakka.Yakka(window.YAKKA_DATA);   // 薬価基準収載品目リスト（毎月GitHub Actionsで取り込み）
  // OCRの読み違いを直すための語彙（病名・薬品名）
  function setOcrVocab() {
    const drugs = new Set(), diseases = new Set();
    for (const d of S.master) { d.names.forEach(n => drugs.add(n.replace(/(錠|カプセル)$/, ""))); (d.indications || []).forEach(k => k.length >= 3 && diseases.add(k)); }
    if (YAKKA.loaded) for (const k of YAKKA.byFamily.keys()) if (k.length >= 3 && /^[ァ-ヶー]+$/.test(k)) drugs.add(k);
    const mf2 = new KousouRules.Master(S.master);
    const drugsMaster = [...new Set(S.master.flatMap(d => d.names.map(n => n.replace(/(錠|カプセル)$/, ""))))].filter(n => n.length >= 3);
    KousouOCR.setVocab({ drugs: [...drugs].filter(n => n.length >= 3), drugsMaster, diseases: [...diseases], posts: window.POST_CODES || [],
      strengths: n => ((mf2.find(n) || {}).strengths || []), unitOf: n => ((mf2.find(n) || {}).unit || "") });
  }
  function rebuildMaster() {
    const b = KousouMaster.build(window.DEFAULT_MASTER.drugs, window.DRUG_MASTER, S.custom);
    S.master = b.drugs; S.masterInfo = b;
    setOcrVocab();   // マスタが変われば語彙も作り直す
  }
  rebuildMaster();
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const today = () => new Date().toISOString().slice(0, 10);
  $("#outDate").value = today().replace(/-/g, "");
  $("#dataInfo").textContent = window.YAKKA_DATA ? `薬価基準 ${window.YAKKA_DATA.fetched} 取得` : "";
  $("#useHistory").checked = LS.get("kousou.useHistory", false);

  // ---------------------------------------------------------------- pdf.js（ワーカーはページ内に埋め込み）
  // file:// で開くとworkerSrc指定ではpdf.jsが同一オリジンと見なさないため、ワーカーを直接渡す
  try { pdfjsLib.GlobalWorkerOptions.workerPort = new Worker(URL.createObjectURL(new Blob([$("#pdfWorkerSrc").textContent], { type: "text/javascript" }))); }
  catch (e) { console.warn("pdf.js worker を起動できないため、メインスレッドで処理します", e); }

  async function loadFiles(files) {
    for (const f of files) {
      if (!/\.pdf$/i.test(f.name) && f.type !== "application/pdf") continue;
      const bytes = new Uint8Array(await f.arrayBuffer());
      const pdf = await pdfjsLib.getDocument({ data: bytes.slice(), isEvalSupported: false }).promise;
      const si = S.scans.length;
      S.scans.push({ name: f.name, bytes, pdf });
      for (let i = 1; i <= pdf.numPages; i++) {
        status(`${f.name}：${i}/${pdf.numPages}ページを処理中…`, i / pdf.numPages);
        const page = await pdf.getPage(i);
        const small = await render(page, 0.7);
        const ink = inkRatio(small);
        const thumb = (await render(page, 170 / page.getViewport({ scale: 1 }).width)).toDataURL("image/jpeg", 0.7);
        S.pages.push({ key: `s${si}p${i - 1}`, scan: si, idx: i - 1, ink, blank: ink < BLANK_RATIO, type: ink < BLANK_RATIO ? "白紙" : "その他", start: false, thumb });
      }
    }
    status(`読込完了：${S.pages.length}ページ（白紙 ${S.pages.filter(p => p.blank).length}ページ）`, 1);
    // 読み込んだ直後は、人ごとの区切りも書類の種類も決めない（「3枚ずつ」で仮に区切らない）
    for (const p of S.pages) { p.type = p.blank ? "白紙" : "その他"; p.start = false; p.gid = null; }
    S.splitWarn = {}; renderThumbs();
    // Web版では、そのままOCRで書類の種類（裏面を含む）と氏名を読み、人ごとに分ける
    if (location.protocol !== "file:" && !window.__kousouNoAutoSplit) {
      status(`読込完了：${S.pages.length}ページ。続けてOCRで書類の種類（裏面を含む）と氏名を読み、人ごとに分けます…`, 0);
      await splitByName();
    } else status(`読込完了：${S.pages.length}ページ。まだ人ごとに分けていません。ページの下の選択（キーボードの1〜6で種類、S＝ここから新しい患者）で分けるか、「手で直す・OCRを使わずに分ける」の「1人◯枚ずつ」を使ってください（OCRによる自動の分割はWeb版 https://ysk713.github.io/-/kousou/ で使えます）`, 1);
  }
  async function render(page, scale) {
    const vp = page.getViewport({ scale });
    const cv = document.createElement("canvas"); cv.width = Math.ceil(vp.width); cv.height = Math.ceil(vp.height);
    const ctx = cv.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
    await page.render({ canvasContext: ctx, viewport: vp }).promise;
    return cv;
  }
  function inkRatio(cv) {  // 外周3%を除いた暗い画素の割合
    const mx = Math.floor(cv.width * 0.03), my = Math.floor(cv.height * 0.03);
    const w = cv.width - 2 * mx, h = cv.height - 2 * my;
    const d = cv.getContext("2d").getImageData(mx, my, w, h).data;
    let dark = 0;
    for (let i = 0; i < d.length; i += 4) if (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2] < INK_TH) dark++;
    return dark / (w * h);
  }
  function status(msg, p) { $("#status").textContent = msg; $("#prog").style.width = ((p || 0) * 100).toFixed(0) + "%"; }

  // ---------------------------------------------------------------- ① 分割
  function autoAssign() {
    const n = Math.max(1, +$("#setSize").value || 3), seq = ["申込書", "診断書", "指示書", "委任状", "その他"];
    let k = 0;
    for (const p of S.pages) {
      if (p.blank) { p.type = "白紙"; p.start = false; continue; }
      p.type = seq[Math.min(k % n, seq.length - 1)]; p.start = k % n === 0; p.gid = null; k++;
    }
    S.splitWarn = {};
    renderThumbs();
  }
  // OCRで各ページの表題（書類の種類）と氏名を読み、氏名で人ごとに分ける
  const ocrW = () => window.__ocrWidth || 2000;   // OCRに渡すページ画像の横幅（画素）
  let splitRun = null;   // 読み込み直後の自動実行とボタンが重ならないように
  function splitByName() { return splitRun ||= splitByName0().finally(() => { splitRun = null; }); }
  async function splitByName0() {
    const btn = $("#splitOcr"), todo = S.pages.filter(p => !p.blank && p.type !== "白紙");
    btn.disabled = true;
    try {
      // ページを並行して読む（PCのCPUの数に合わせて最大6ページずつ）
      const need = todo.filter(p => !S.ocr[p.key]), t0 = Date.now();
      let done = 0, next = 0;
      const show = () => { const sec = done ? Math.round((Date.now() - t0) / done * (need.length - done) / 1000) : 0;
        status(`OCRで書類の種類と氏名を読み取り中… ${done} / ${need.length}ページ${done ? `（残り約${sec >= 60 ? Math.round(sec / 60) + "分" : sec + "秒"}）` : "（初回は準備に数秒〜十数秒）"}`, done / Math.max(1, need.length)); };
      show();
      const lane = async () => {
        while (next < need.length) {
          const p = need[next++];
          const page = await S.scans[p.scan].pdf.getPage(p.idx + 1);
          const t1 = performance.now();
          const r = await KousouOCR.recognize(await render(page, ocrW() / page.getViewport({ scale: 1 }).width));
          r.ms = Math.round(performance.now() - t1);
          S.ocr[p.key] = r.text; S.ocrMeta[p.key] = r; done++; show();
        }
      };
      await Promise.all(Array.from({ length: Math.min(KousouOCR.parallel(), need.length) }, lane));
      for (let i = 0; i < todo.length; i++) {
        const p = todo[i];
        const t = KousouOCR.docTypeOf(S.ocr[p.key]);
        p.type = t || "その他";   // 種類が読めないページは「その他」（裏面などを申込書と誤らない）
        p.ocrNames = KousouOCR.pageNames(p.type, S.ocr[p.key]);
        p.ocrCode = p.type === "指示書" ? "" : KousouOCR.staffCode(S.ocr[p.key]);
        p.ocrKana = KousouOCR.kanaOf(p.type, S.ocr[p.key]);
        p.ocrDrugs = KousouOCR.extractDrugs(S.ocr[p.key], isDrugName).map(d => KousouYakka.familyKey(d.name));
      }
      const r = KousouOCR.assignByName(todo.map(p => ({ key: p.key, type: p.type, names: p.ocrNames, code: p.ocrCode, drugs: p.ocrDrugs, kana: p.ocrKana })));
      todo.forEach(p => { p.gid = r.gid[p.key]; });
      S.splitWarn = r.warn;
      // 続けて、読んだ文字から一人ずつ申込日・職員番号・薬などの欄を埋め、判定までする（ページはもう読んであるので速い）
      for (const g of groups()) await ocrCase(g.key);
      const { cases } = reviewAll(), nErr = cases.filter(c => statusOf(c) === ERROR).length, nChk = cases.filter(c => statusOf(c) === CHECK).length;
      status(`氏名で${cases.length}人に分け、OCRで読んだ内容で審査しました（エラー相当 ${nErr}人・要確認 ${nChk}人）。各ページの「氏名」と「何人目」を確かめ、違っていれば下の選択で直してから「② 入力・審査へ」に進んでください`, 1);
    } catch (err) { status("OCRできませんでした：" + err.message, 0); }
    finally { btn.disabled = false; renderThumbs(); }
  }
  function groups() {  // 白紙を除き、氏名で分けた人（gid）ごと。gid が無ければ start のページで区切る
    if (S.pages.some(p => p.gid && p.type !== "白紙")) {
      const by = new Map();
      for (const p of S.pages) {
        if (p.type === "白紙") continue;
        const k = p.gid || p.key;
        if (!by.has(k)) by.set(k, { key: k, pages: [] });
        by.get(k).pages.push(p);
      }
      return [...by.values()];
    }
    const G = [];
    for (const p of S.pages) {
      if (p.type === "白紙") continue;
      if (!G.length || p.start) G.push({ key: p.key, pages: [] });
      G[G.length - 1].pages.push(p);
    }
    return G;
  }
  function renderThumbs() {
    $("#splitTools").hidden = !S.pages.length;
    const G = groups(), gi = {}; G.forEach((g, i) => g.pages.forEach(p => gi[p.key] = i + 1));
    const byName = S.pages.some(p => p.gid);
    $("#pageCount").textContent = `${S.pages.length}ページ → ${G.length}人${byName ? "（氏名で分割）" : ""}`;
    const gName = g => (g.pages.flatMap(p => p.ocrNames || [])[0] || "氏名不明");
    const personSel = (i, p) => `<select data-gid="${i}">${G.map((g, j) => `<option value="${g.key}" ${g.key === (p.gid || p.key) ? "selected" : ""}>${j + 1}人目 ${esc(gName(g))}</option>`).join("")}<option value="__new">新しい人として分ける</option></select>`;
    $("#thumbs").innerHTML = S.pages.map((p, i) => `
      <div class="th t-${p.type} ${p.blank || p.type === "白紙" ? "blank" : ""} ${p.start && p.type !== "白紙" ? "start" : ""} ${i === S.sel ? "sel" : ""}" data-i="${i}">
        ${(byName ? gi[p.key] : p.start && gi[p.key]) ? `<span class="grp">${gi[p.key]}人目</span>` : ""}
        <img src="${p.thumb}" alt="">
        <div class="meta"><span>${esc(S.scans[p.scan].name)} p.${p.idx + 1}</span></div>
        <select data-type="${i}">${TYPES.map(t => `<option ${t === p.type ? "selected" : ""}>${t}</option>`).join("")}</select>
        ${p.ocrNames ? `<div class="meta"><span>氏名：${esc(p.ocrNames.join("／") || "読めず")}</span></div>` : ""}
        ${byName ? (p.type === "白紙" ? "" : personSel(i, p)) : `<label class="chk"><input type="checkbox" data-start="${i}" ${p.start ? "checked" : ""}> ここから新しい患者</label>`}
      </div>`).join("");
  }
  $("#thumbs").addEventListener("click", e => { const t = e.target.closest(".th"); if (t && !e.target.closest("select,input,label")) { S.sel = +t.dataset.i; renderThumbs(); } });
  $("#thumbs").addEventListener("change", e => {
    if (e.target.dataset.type) { const p = S.pages[+e.target.dataset.type]; p.type = e.target.value; if (p.type === "申込書") p.start = true; }
    if (e.target.dataset.start) S.pages[+e.target.dataset.start].start = e.target.checked;
    if (e.target.dataset.gid) { const p = S.pages[+e.target.dataset.gid]; p.gid = e.target.value === "__new" ? p.key : e.target.value; }
    renderThumbs();
  });
  document.addEventListener("keydown", e => {
    if (S.step !== "split" || !S.pages.length || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
    const p = S.pages[S.sel];
    if (KEY_TYPES[e.key]) { p.type = KEY_TYPES[e.key]; if (p.type === "申込書") p.start = true; S.sel = Math.min(S.sel + 1, S.pages.length - 1); }
    else if (e.key === "s" || e.key === "S") p.start = !p.start;
    else if (e.key === "ArrowRight") S.sel = Math.min(S.sel + 1, S.pages.length - 1);
    else if (e.key === "ArrowLeft") S.sel = Math.max(S.sel - 1, 0);
    else return;
    e.preventDefault(); renderThumbs();
    document.querySelector(".th.sel")?.scrollIntoView({ block: "nearest" });
  });
  $("#autoAssign").onclick = autoAssign;
  $("#splitOcr").onclick = splitByName;
  $("#fileIn").onchange = e => { loadFiles([...e.target.files]); e.target.value = ""; };
  const drop = $("#drop");
  ["dragover", "dragenter"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => loadFiles([...e.dataTransfer.files]));

  // ---------------------------------------------------------------- 案件データ
  function blankCase() {
    return {
      app: { apply_date: "", applicant_name: "", patient_name: "", patient_relation: "本人", staff_code: "", mission_name: "", mission_code: "",
             consent_item_count: 11, consent_wording_current: "はい",
             consent9_old_wording: false, consent_missing_items: "", old_form_features: "", written_by_other: "いいえ", proxy_letter_present: false, proxy_letter_signed: "", proxy_name: "" },
      diag: { issue_date: "", patient_name: "", staff_code: "", code_relation: "", name_code_swapped: false, disease: "", has_dosage: true, doctor_name: "", doctor_mission: "",
              signature: "", seal: "", original_sent_later: false },
      inst: { issue_date: "", patient_name: "", cycles: "", doctor_name: "", doctor_mission: "", signature: "", seal: "", no_generic_checked: false },
      drugs: [], memo: "", checked: false,
    };
  }
  const blankDrug = () => ({ name: "", strength: "", unit: "mg", form: "錠剤", diag: "", inst: "", adj: "", days: "", qty: "", generic: false, indeterminate: false });
  const caseData = key => (S.data[key] ||= blankCase());

  function toCase(g) {  // 入力内容 → rules.js の案件形式
    const d = caseData(g.key), types = g.pages.map(p => p.type);
    const has = t => types.includes(t), warn = [];
    const extraErr = [];
    if (!S.pages.some(p => p.gid) && types[0] !== "申込書") warn.push("申込書から始まっていません（前の案件とのページ境界のまたぎの可能性）。");
    // 分割のときの「氏名が申込書と一致しません」は、その氏名が療養者（家族の分なら家族）の氏名と合っていれば出さない
    const pat = d.app.patient_name || "";
    warn.push(...((S.splitWarn || {})[g.key] || []).filter(w => { const m = w.match(/の氏名「([^」]+)」が申込書の氏名と一致しません/); return !(m && (!pat || KousouRules.nameSim(m[1], pat) >= 0.8)); }));   // 申込書の氏名が読めていないときは比べられないので出さない
    // 同じ人に診断書・指示書が2枚以上あるとき：1枚ずつの発行日（OCR）を見て、申込日より後の日付・発行日の食い違いを知らせる
    const ad0 = KousouRules.pdate(d.app.apply_date);
    for (const t of ["診断書", "指示書"]) {
      const ps = g.pages.filter(p => p.type === t && S.ocr[p.key]);
      if (ps.length < 2) continue;
      const ds = [...new Set(ps.map(p => KousouOCR.extract(t, S.ocr[p.key])[t === "診断書" ? "diag.issue_date" : "inst.issue_date"]).filter(Boolean))].sort();
      if (ds.length > 1) warn.push(`${t}が${ps.length}枚あり、発行日が異なります（${ds.join("・")}、OCRで読んだ値）。別の回の書類が同じ申込みに綴じられていないか確認してください。`);
      const late = ad0 && ds.filter(x => x > ad0);
      if (late && late.length) extraErr.push(`${t}（発行日 ${late.join("・")}）が申込日 ${ad0} より後の日付です（OCRで読んだ値。原本で確認してください）。`);
    }
    ["診断書", "指示書"].forEach(t => { const n = types.filter(x => x === t).length; if (n > 1) warn.push(`${t}が${n}枚あります（2部綴じ・重複スキャンの可能性）。`); });
    // OCRの文字から：旧書式（「記名押印または署名」欄）の診断書・指示書が、自筆署名と押印が必要な時期に使われていないか
    // 療養者のふりがな：申込書と指示書で大きく違えば、別の人の書類か氏名（旧姓など）の違い
    {
      const kA = g.pages.filter(p => p.type === "申込書").map(p => KousouOCR.kanaOf("申込書", S.ocr[p.key] || "")).find(Boolean);
      const kI = g.pages.filter(p => p.type === "指示書").map(p => KousouOCR.kanaOf("指示書", S.ocr[p.key] || "")).find(Boolean);
      if (kA && kI && KousouOCR.seqSim(kA, kI) < 0.7) warn.push(`療養者のふりがなが、申込書「${kA}」と指示書「${kI}」で違います（OCRで読んだ値）。別の人の書類が混ざっていないか、氏名（旧姓など）が書類によって違っていないか確認してください。`);
    }
    const oldForm = [];
    for (const [t, dk] of [["診断書", "diag"], ["指示書", "inst"]]) {
      const txt = g.pages.filter(p => p.type === t).map(p => KousouOCR.clean(S.ocr[p.key] || "")).join("\n").replace(/\s/g, "");
      const iss = KousouRules.pdate(d[dk].issue_date), r = S.rules;
      if (/記名押印|押印または署|押印又は署|[(（]署名[・･]押印[)）]/.test(txt)) oldForm.push([t, iss || "不明"]);
      else {   // 表に欄名が無くても、裏の注意事項が旧い文言（「必ず記名押印または署名をすること」）なら旧書式。裏面はその書類のすぐ後ろのページ
        const backs = g.pages.filter((p, j) => p.type !== "申込書" && j > 0 && g.pages[j - 1].type === t && /裏面|その他/.test(p.type || "その他"));
        if (backs.some(p => /記名押印または署名をする|記名押印又は署名をする/.test(KousouOCR.clean(S.ocr[p.key] || "").replace(/\s/g, "")))) oldForm.push([t, iss || "不明"]);
      }   // 「(署名・押印)」欄も旧い様式
    }
    if (oldForm.length) warn.push(`${oldForm.map(x => x[0]).join("・")}が旧書式（「記名押印または署名」欄、発行日 ${[...new Set(oldForm.map(x => x[1]))].join("・")}）です。自筆署名と押印の両方が必要です。医師名が印字（ゴム印）だけ、または押印が無い、になっていないか原本で確認してください。`);
    // 申込者（職員）が、この書類を発行した医師と同じ氏名：医師が自分の家族に出した診断書・指示書
    const appl = d.app.applicant_name;
    if (appl && appl.replace(/\s/g, "").length >= 3) {
      const docLines = g.pages.filter(p => p.type === "診断書" || p.type === "指示書").flatMap(p => KousouOCR.clean(S.ocr[p.key] || "").split("\n"))
        .filter(l => /医師氏名|健康管理医|医務官氏名/.test(l)).map(l => l.replace(/^.*?(医師氏名|健康管理医|医務官氏名)[\s:：]*/, "").replace(/[\s:：(（].*$/, "").replace(/[^一-龠々ぁ-んァ-ヶ]/g, ""));
      if (docLines.some(x => x.length >= 3 && KousouRules.nameSim(x, appl) >= 0.8))
        warn.push(`申込者「${appl}」が、診断書・指示書を発行した医師と同じ氏名です（医師が自分の家族に出した書類）。この扱いでよいか確認してください。`);
    }
    return {
      id: g.key, group_warnings: warn, group_errors: extraErr,
      extraction: {
        application: Object.assign({}, d.app, { present: has("申込書"), proxy_letter_present: d.app.proxy_letter_present || has("委任状"),
          consent_item_count: +d.app.consent_item_count || 0,
          consent_unchecked_items: [], consent_marks_known: false, consent_wording_current: "はい", consent9_old_wording: !!d.app.consent9_old_wording,   // 同意チェック欄はレ点を見ず、項目数だけで様式を判定する
          patient_name: d.app.patient_name || d.app.applicant_name }),
        diagnosis: Object.assign({}, d.diag, { present: has("診断書") }),
        instruction: Object.assign({}, d.inst, { present: has("指示書") }),
        drugs: d.drugs.map(x => ({
          name_as_written: x.name, generic_name: "", corrected_name: "", name_exists: true,
          strength_value: x.strength === "" ? null : x.strength, strength_unit: x.unit, strength_exists: "不明",
          dosage_form: x.form === "冷所保存品" ? "その他" : x.form, cold_storage: x.form === "冷所保存品",
          in_diagnosis: x.diag !== "" ? true : undefined, in_instruction: x.inst !== "" ? true : undefined,   // 空欄は「読めていない／未入力」で、「記載なし」とは限らない
          diag_daily_units: x.diag === "" ? null : x.diag, inst_daily_units: x.inst === "" ? null : x.inst,
          adjustable_max_units: x.adj === "" ? null : x.adj, quantity_indeterminate: x.indeterminate,
          days: x.days === "" ? null : x.days, quantity: x.qty === "" ? null : x.qty, generic_prescription: x.generic,
          is_psychotropic: "不明", is_new_drug: "不明", is_female_hormone_cycle: false, approved_max_daily: null, approved_max_unit: "", indication: "不明" })),
        reading_uncertainties: d.ocrNotes || [],
      },
    };
  }
  const patientName = c => { const a = c.extraction.application; return a.patient_name || c.extraction.diagnosis.patient_name || a.applicant_name || ""; };

  function reviewAll() {
    const G = groups(), rv = new Reviewer(S.rules, S.master, today(), LEGAL, YAKKA);
    const cases = G.map(toCase);
    const hist = $("#useHistory").checked ? LS.get("kousou.history", []) : [];
    const cross = rv.batchChecks(cases, hist);
    cases.forEach((c, i) => {
      const all = rv.review(c).concat(cross[c.id]).sort((a, b) => SEV_ORDER[a.sev] - SEV_ORDER[b.sev]);
      c.group = G[i];
      c.findings = all.filter(f => !f.pending).map(f => ocrCaution(f, caseData(c.id)));   // 書類の不備・要確認
      c.pending = all.filter(f => f.pending);     // まだ入力していない項目（不備ではない）
    });
    return { cases, rv };
  }
  // OCRで入れた値（黄色・未確認）にもとづく指摘は、読み違いの可能性があるので「要確認」にとどめる
  const OCR_ITEMS = [[/署名・押印/, /\.(signature|seal)$/], [/②職員コード/, /staff_code/], [/①/, /date/], [/③公館コード/, /mission_code/], [/⑤|⑨|⑩|⑫|⑦|28日|規格/, /^drugs\./], [/⑬|保険適応/, /disease|^drugs\./], [/同意チェック|申込書様式/, /consent|old_form/], [/②職員コード/, /name_code_swapped/]];
  function ocrCaution(f, d) {
    const filled = Object.keys(d.ocrFilled || {});
    if (!filled.length || f.sev === INFO) return f;
    if (f.item === "申込書様式" && /項目・/.test(f.msg)) return f;   // 旧版の申込書：同意チェックの項目数と、旧版だけの欄（送付先公館名など）の2つがそろえば、読み違いの心配は小さい
    const hit = OCR_ITEMS.find(([item, path]) => item.test(f.item) && filled.some(p => path.test(p)));
    if (hit && hit[0].test("署名・押印")) return Object.assign({}, f, { sev: CHECK, msg: "【画像から自動で判定：原本で確認してください】" + f.msg });
    return hit ? Object.assign({}, f, { sev: CHECK, msg: "【OCRで読んだ値：読み違いの可能性。黄色の欄を原本と照合してください】" + f.msg }) : f;
  }
  const statusOf = c => c.findings.some(f => f.sev === ERROR) ? ERROR : c.findings.some(f => f.sev === CHECK || f.sev === MINOR) ? CHECK : "クリーン";
  function badges(F) {
    const n = s => F.filter(f => f.sev === s).length;
    // 色だけに頼らず、件数に「エラー」「要確認」の文字を添える
    return [[ERROR, "s-err", "エラー"], [CHECK, "s-chk", "要確認"], [MINOR, "s-min", "軽微"]].map(([s, c, t]) => n(s) ? `<span class="badge ${c}" title="${s} ${n(s)}件">${t} ${n(s)}</span>` : "").join("") || `<span class="badge s-ok" title="指摘なし">✓ 指摘なし</span>`;
  }

  // ---------------------------------------------------------------- ② 入力・審査
  function renderReview() {
    const { cases } = reviewAll();
    if (!cases.length) { $("#clist").innerHTML = `<p class="hint">先に①でスキャンPDFを読み込んでください。</p>`; $("#form").innerHTML = ""; $("#viewer").innerHTML = ""; return; }
    if (!cases.some(c => c.id === S.cur)) S.cur = cases[0].id;
    renderList(cases);
    const c = cases.find(x => x.id === S.cur);
    renderViewer(c.group);
    renderForm(c, uniqueNames(cases)[cases.indexOf(c)]);
  }
  function renderList(cases) {
    $("#clist").innerHTML = cases.map((c, i) => `<button data-case="${c.id}" class="${c.id === S.cur ? "active" : ""}">${i + 1}. ${esc(patientName(c) || "（氏名未入力）")}${badges(c.findings)}${caseData(c.id).checked ? ' <span class="badge s-ok">確認済</span>' : ""}</button>`).join("");
  }
  $("#clist").onclick = e => { const b = e.target.closest("button"); if (b) { S.cur = b.dataset.case; renderReview(); } };

  const bigCache = {};
  async function renderViewer(g) {
    const v = $("#viewer"), token = g.key; v.dataset.token = token;
    v.innerHTML = `<div class="ocrbar"><button id="ocrRun" class="primary">🔎 OCRで読み取る</button>
        <span class="hint" id="ocrStatus">${S.ocrDone[g.key] != null ? `読み取り済み。空欄だった ${S.ocrDone[g.key]} 項目に入れました（黄色）。原本と照合してください` : "ページの文字を読み取り、空欄の項目に入れます（このパソコンの中だけで処理）"}</span></div>`
      + ordered(g.pages).map(p => `<div class="cap">${p.type}（${esc(S.scans[p.scan].name)} p.${p.idx + 1}）${typeWarn(p)}</div><img data-k="${p.key}" src="${bigCache[p.key] || p.thumb}" alt="">${ocrBox(p)}`).join("");
    for (const p of ordered(g.pages)) {
      if (!bigCache[p.key]) {
        const page = await S.scans[p.scan].pdf.getPage(p.idx + 1);
        const cv = await render(page, 1400 / page.getViewport({ scale: 1 }).width);
        bigCache[p.key] = cv.toDataURL("image/jpeg", 0.85);
      }
      if (v.dataset.token !== token) return;
      const img = v.querySelector(`img[data-k="${p.key}"]`); if (img) img.src = bigCache[p.key];
    }
  }

  // ---------------------------------------------------------------- OCR
  let lastField = null;
  function typeWarn(p) {   // OCRの文字の表題が、割り当てた種類と違うとき知らせる
    const t = S.ocr[p.key]; if (!t) return "";
    const head = norm(t.slice(0, 120)).replace(/[\s_\-・.。]/g, "");   // 「指示 _ 書」のような崩れも拾う
    const seen = ["申込書", "診断書", "指示書", "委任状"].find(x => head.includes(x));
    return seen && seen !== p.type ? ` <span class="badge s-chk">OCRでは「${seen}」に見えます</span>` : "";
  }
  function ocrBox(p) {
    const t = S.ocr[p.key]; if (!t) return "";
    const chips = [];
    KousouOCR.findDates(t).forEach(d => chips.push([d.iso, "📅 " + d.iso.replace(/-/g, "/")]));
    const sc = KousouOCR.staffCode(t); if (sc) chips.push([sc, "職員コード " + sc]);
    const mn = KousouOCR.missionName(t); if (mn) chips.push([mn, mn]);
    KousouOCR.extractDrugs(t, isDrugName).forEach(d => chips.push([d.name, "💊 " + d.name]));
    const seen = new Set();
    const meta = S.ocrMeta[p.key] || {};
    const note = (meta.rotation ? `　${meta.rotation}度回転して読み取り` : "") + (meta.confidence != null ? `　信頼度${meta.confidence}%` : "")
      + (meta.confidence != null && meta.confidence < 50 ? `<br><span style="color:var(--err)">文字がうまく読めていません（手書き・画像が粗い・薄い可能性）。原本を見て入力してください</span>` : "");
    return `<details class="ocrbox"><summary>読み取った文字と候補（欄をクリック → 候補をクリックで入力）${note}</summary>
      <div class="chips">${chips.filter(([v]) => !seen.has(v) && seen.add(v)).map(([v, l]) => `<button class="chip" data-chip="${esc(v)}">${esc(l)}</button>`).join("") || '<span class="hint">候補なし</span>'}</div>
      <pre class="md">${esc(t)}</pre></details>`;
  }
  let mf = null;   // 薬品マスタの検索用（マスタを変えたら作り直す）
  const masterFind = name => ((mf && mf.src === S.master) ? mf : (mf = { src: S.master, m: new KousouRules.Master(S.master) })).m.find(name);
  const isDrugName = name => !!(masterFind(name) || (YAKKA.loaded && YAKKA.find(name)));
  async function ocrCase(key, quiet) {
    const g = groups().find(x => x.key === key); if (!g) return;
    const st = msg => { const el = $("#ocrStatus"); if (el && S.cur === key) el.textContent = msg; if (quiet) quiet(msg); };
    const pages = g.pages.filter(p => !S.ocr[p.key]);
    for (let i = 0; i < pages.length; i++) {
      const p = pages[i];
      st(`OCRで読み取り中… ${i + 1} / ${pages.length}ページ（初回は準備に数秒〜十数秒かかります）`);
      const page = await S.scans[p.scan].pdf.getPage(p.idx + 1);
      const cv = await render(page, ocrW() / page.getViewport({ scale: 1 }).width);
      const r = await KousouOCR.recognize(cv, m => { if (m.status === "recognizing text") st(`OCRで読み取り中… ${i + 1} / ${pages.length}ページ（${Math.round((m.progress || 0) * 100)}%）`); });
      S.ocr[p.key] = r.text; S.ocrMeta[p.key] = r;
    }
    const n = applyOcr(key, g);
    S.ocrDone[key] = n;
    st(`読み取り完了。空欄だった ${n} 項目に入れました（黄色）。原本と照合してください`);
    return n;
  }
  // 書類の日付どうしの整合で、OCRの「0」の抜け（10月→1月）を直す：申込日は発行日の0〜92日後、診断書と指示書の発行日はふつう同じ
  function harmonizeDates(F) {
    const alt = iso => {
      if (!iso) return [iso];
      const [y, m, d] = iso.split("-"), out = [iso];
      if (+m === 1) out.push(`${y}-10-${d}`);                      // 10月の「0」が抜けた
      if (+m <= 2) out.push(`${y}-${String(10 + +m).padStart(2, "0")}-${d}`);   // 11月・12月の「1」が抜けた
      return out;
    };
    // 処理日の前6か月以内で未来でない候補を優先（申込日・発行日は最近のはず）
    const days = (a, b) => (new Date(a) - new Date(b)) / 864e5;
    const recent = iso => { const dd = (new Date(today()) - new Date(iso)) / 864e5; return dd >= -1 && dd <= 183; };
    // 候補が複数あるとき（「1月3日」→ 10月3日か11月3日か）は、ほかの日付に一番近いものを採る
    for (const k of ["app.apply_date", "diag.issue_date", "inst.issue_date"]) if (F[k] && !recent(F[k])) {
      const others = ["app.apply_date", "diag.issue_date", "inst.issue_date"].filter(j => j !== k && F[j] && recent(F[j])).map(j => F[j]);
      const cs = alt(F[k]).filter(recent), c = cs.sort((a, b) => Math.min(...others.map(o => Math.abs(days(a, o))), 1e9) - Math.min(...others.map(o => Math.abs(days(b, o))), 1e9))[0];
      // 申込日の「1月」が10月か11月か決められない（どちらも発行日より後）ときは入れずに、原本で確かめてもらう
      const issue0 = [F["diag.issue_date"], F["inst.issue_date"]].filter(Boolean).sort()[0];
      if (k === "app.apply_date" && cs.length > 1 && issue0 && cs.filter(x => x >= issue0).length > 1) {
        (F.__notes ||= []).push(`申込日は「${F[k]}」と読めましたが、月の1桁が抜けた読み違い（${cs.filter(x => x >= issue0).join("・")} のどれか）の可能性があるため入れていません。原本で確かめて入力してください。`);
        delete F[k]; continue;
      }
      if (c) F[k] = c;
    }
    const issue = F["diag.issue_date"] || F["inst.issue_date"];
    if (F["app.apply_date"] && issue) {
      const best = alt(F["app.apply_date"]).flatMap(a => alt(issue).map(i => [a, i])).find(([a, i]) => days(a, i) >= 0 && days(a, i) <= 92);
      if (best && (best[0] !== F["app.apply_date"] || best[1] !== issue)) {
        F["app.apply_date"] = best[0];
        for (const k of ["diag.issue_date", "inst.issue_date"]) if (F[k] && alt(F[k]).includes(best[1])) F[k] = best[1];
      }
    }
    const di = F["diag.issue_date"], ii = F["inst.issue_date"];
    if (di && ii && di !== ii) { if (alt(di).includes(ii)) F["diag.issue_date"] = ii; else if (alt(ii).includes(di)) F["inst.issue_date"] = di; }
    // 申込日の日が1桁で、同じ月の発行日より前：「10月28日」の「2」が抜けた読み違いのことが多い（色付きの欄）。
    // 十の位を補うと発行日以後になるなら、申込日は入れずに（未入力のまま）原本で確かめてもらう
    const ad = F["app.apply_date"], iss = [F["diag.issue_date"], F["inst.issue_date"]].filter(Boolean).sort().pop();
    if (ad && iss && ad < iss && ad.slice(0, 7) === iss.slice(0, 7) && +ad.slice(8) <= 9) {
      const fixes = [1, 2, 3].map(t => t * 10 + +ad.slice(8)).filter(x => x <= 31).map(x => `${ad.slice(0, 8)}${x}`).filter(x => x >= iss && x <= today());
      // 月の「1」が抜けた読み違い（11月3日→10月3日・1月3日）：翌月の同じ日も候補にする
      const nm = new Date(ad); nm.setMonth(nm.getMonth() + 1); const nextM = nm.toISOString().slice(0, 10);
      if (+ad.slice(5, 7) >= 10 && nextM >= iss && nextM <= today()) fixes.push(nextM);
      if (fixes.length) { F.__notes = (F.__notes || []).concat(`申込日は「${ad}」と読めましたが、十の位が抜けた読み違い（${fixes.join("・")} など）の可能性があるため入れていません。原本で確かめて入力してください。`); delete F["app.apply_date"]; }
    }
  }
  // 読み取った文字から、空欄の項目だけを埋める（入力済みの欄は変えない）
  function applyOcr(key, g) {
    const d = caseData(key), filled = (d.ocrFilled ||= {});
    let n = 0;
    const put = (path, v) => {
      if (v == null || v === "") return;
      if (typeof v === "boolean" || path === "app.consent_item_count") {   // チェック欄・項目数：OCRで既定と違う結果が出たときだけ入れる
        const cur0 = path.split(".").reduce((a, k) => a?.[k], d);
        if (v === true && !cur0 || (path === "app.consent_item_count" && String(cur0) === "11" && v !== "11")) { setPath(d, path, v); filled[path] = true; n++; }
        return;
      }
      const cur = path.split(".").reduce((a, k) => a?.[k], d);
      if (cur !== "" && cur != null) return;
      setPath(d, path, v); filled[path] = true; n++;
    };
    const textOf = type => g.pages.filter(p => p.type === type).map(p => S.ocr[p.key] || "").join("\n");
    const F = {};
    for (const type of ["申込書", "診断書", "指示書"]) Object.assign(F, KousouOCR.extract(type, textOf(type)));
    if (F["app.patient_relation"] === "本人" && F["app.applicant_name"] && (!F["app.patient_name"] || KousouRules.nameSim(F["app.patient_name"], F["app.applicant_name"]) < 0.5)) F["app.patient_name"] = F["app.applicant_name"];
    // 申込書のふりがなと指示書のフリガナが同じ人なら、崩れて読めた氏名（申込書・指示書）は診断書の氏名にそろえる
    const kanaA = g.pages.filter(p => p.type === "申込書").map(p => KousouOCR.kanaOf("申込書", S.ocr[p.key] || "")).find(Boolean);
    const kanaI = g.pages.filter(p => p.type === "指示書").map(p => KousouOCR.kanaOf("指示書", S.ocr[p.key] || "")).find(Boolean);
    // 同じ読みかの判定：全体が0.75以上近いか、0.65以上で、共通の頭（姓の読み）を除いた残り（名の読み）も0.55以上近い（家族は姓の読みが同じなので名の読みで見る）
    const sameKana = (a, b) => { const all = KousouOCR.seqSim(a, b); if (all >= 0.75) return true; let k = 0; while (k < a.length && a[k] === b[k]) k++; return all >= 0.65 && KousouOCR.seqSim(a.slice(k), b.slice(k)) >= 0.55; };
    if (kanaA && kanaI && sameKana(kanaA, kanaI)) {
      const good = F["diag.patient_name"] || "";
      if (good.length >= 3) for (const k of ["app.patient_name", "inst.patient_name"]) if (!F[k] || KousouRules.nameSim(F[k], good) < 0.8) F[k] = good;
    }
    // 療養者の氏名は3つの書類に出るので、共通部分を採る（OCRで後ろに付いた雑音を落とす）
    const nameKeys = ["app.patient_name", "diag.patient_name", "inst.patient_name"].filter(k => F[k]);
    const voters = nameKeys.map(k => F[k]);
    g.pages.forEach(p => { const n = (p.ocrNames || [])[0]; if (n && voters.some(v => KousouRules.nameSim(v, n) >= 0.5)) voters.push(n); });   // ページごとに読めた氏名も票に加える
    const cons = KousouOCR.consensusName(voters);
    if (cons) for (const k of nameKeys) if (KousouRules.nameSim(F[k], cons) >= 0.6) F[k] = cons;   // 姓が違う（0.5）ときは、読み違いでなく別の氏名（旧姓など）のことがあるのでそろえない
    // 申込書の療養者氏名が読めず、診断書・指示書の氏名が申込者と違う（家族の分）：療養者は診断書・指示書の氏名
    if (cons && !F["app.patient_name"] && F["diag.patient_name"] && F["app.applicant_name"] && KousouRules.nameSim(cons, F["app.applicant_name"]) < 0.6) {
      F["app.patient_name"] = cons; if (F["app.patient_relation"] === "本人") delete F["app.patient_relation"];
    }
    if (cons && F["app.patient_name"] && F["app.patient_name"].length <= 2 && KousouRules.nameSim(F["app.patient_name"], cons) < 0.3) delete F["app.patient_name"];   // 「敵ヘ」のような読み崩れ
    if (F["app.applicant_name"] && cons && F["app.applicant_name"].replace(/\s/g, "").startsWith(cons)) F["app.applicant_name"] = cons;
    // 公館名：申込書の所属公館名を優先。読めなければ指示書（患者の所属）、最後に診断書（医師の所属のことがある）
    const mOf = type => g.pages.filter(p => p.type === type).map(p => KousouOCR.missionName(S.ocr[p.key] || "")).find(Boolean);
    // 指示書は、表の見出し（患者氏名のすぐ上）が患者の所属。上の方の「在〇〇大使館 健康管理医」は医師の所属
    const instMission = g.pages.filter(p => p.type === "指示書").map(p => { const L = KousouOCR.clean(S.ocr[p.key] || "").split("\n"), k = L.findIndex(l => /患者氏名|患者氏/.test(l)); return k > 0 ? KousouOCR.missionName(L.slice(Math.max(0, k - 2), k).join(" ")) : ""; }).find(Boolean);
    const mission = F["app.mission_name"] || mOf("申込書") || instMission || mOf("指示書") || mOf("診断書");
    if (mission) F["app.mission_name"] = mission;
    if (F["app.apply_month"]) { d.app.apply_month = F["app.apply_month"]; delete F["app.apply_month"]; }
    harmonizeDates(F);
    const ca = String(F["app.staff_code"] || "").replace(/\D/g, ""), cd0 = String(F["diag.staff_code"] || ""), cd = cd0.replace(/\D/g, "");
    if (ca && cd.length === ca.length + 1 && [...cd].some((_, i) => cd.slice(0, i) + cd.slice(i + 1) === ca)) F["diag.staff_code"] = cd0.replace(cd, ca);   // 「915839」→「91589」
    else if (ca.length >= 4 && cd.replace(/^0+/, "").startsWith(ca.replace(/^0+/, "")) && cd.replace(/^0+/, "").length - ca.replace(/^0+/, "").length <= 2) {   // 後ろに余分な数字（「0912360」→「09123」：次の行の数字が付いた）
      const k = cd.indexOf(ca.replace(/^0+/, "")) + ca.replace(/^0+/, "").length; F["diag.staff_code"] = cd0.replace(cd, cd.slice(0, k));
    }
    // 医師の押印・署名（画像から）：カラーでスキャンされたページで朱色の印が無ければ「押印なし」、青いインクの手書きがあれば「自筆署名」
    for (const [t, dk] of [["診断書", "diag"], ["指示書", "inst"]]) {
      const sigs = g.pages.filter(p => p.type === t).map(p => (S.ocrMeta[p.key] || {}).sig).filter(Boolean);
      if (!sigs.length) continue;
      // 指示書は「写し」を送る決まりで、白黒コピーだと朱肉の印も黒く写る。色で「押印なし」と言えるのは原本の診断書だけ
      if (sigs.some(x => x.seal === true)) F[`${dk}.seal`] = "はい"; else if (dk === "diag" && sigs.every(x => x.seal === false)) F[`${dk}.seal`] = "いいえ";
      if (sigs.some(x => x.blueSign)) F[`${dk}.signature`] = "自筆署名";
    }
    // 続柄は最初から「本人」が入っているので、OCRで別の続柄（配偶者・子など）が読めたらそれに置き換える
    if (F["app.patient_relation"] && F["app.patient_relation"] !== "本人" && d.app.patient_relation === "本人") d.app.patient_relation = "";
    if (F.__notes) { d.ocrNotes = F.__notes; delete F.__notes; }
    for (const [path, v] of Object.entries(F)) put(path, v);
    if (!d.app.applicant_name && d.diag.patient_name && !d.app.applicant_blank) put("app.applicant_name", d.diag.patient_name);
    // 薬：指示書から（無ければ診断書から）。表が空のときだけ作る
    if (!d.drugs.length) {
      // 指示書が2枚あるとき（前回分・今回分など）は1枚ずつ読み、同じ薬でも行を分ける（日数の合計を判定するため）
      const fromInst = g.pages.filter(p => p.type === "指示書").flatMap(p => KousouOCR.extractDrugs(S.ocr[p.key] || "", isDrugName)), fromDiag = KousouOCR.extractDrugs(textOf("診断書"), isDrugName);
      const fk = x => KousouYakka.familyKey(x).replace(/塩$/, "");
      const sameDrug = (a, b) => fk(a) === fk(b) || (fk(a).length >= 5 && fk(b).length >= 5 && (fk(a).startsWith(fk(b)) || fk(b).startsWith(fk(a)))) || (!!masterFind(a) && masterFind(a) === masterFind(b));
      // 指示書で読めなかった薬も、診断書で読めていれば行に加える（指示書の欄は空のまま＝読めていない扱い）
      // 指示書の薬名が読み違いで別の薬（ファモチジン→ガスモチン）に寄せられたとき：診断書にしか無い薬で、含有量が同じで名前が近ければ、診断書の名前にする
      for (const x of fromInst) {
        if (!x.snapped || fromDiag.some(y => sameDrug(x.name, y.name))) continue;   // 語彙で寄せた名前だけ（そのまま読めた名前の食い違いは、本当の不備かもしれないので残す）
        const cand = fromDiag.filter(y => !fromInst.some(z => sameDrug(z.name, y.name)) && y.strength && y.strength === x.strength && KousouOCR.seqSim(fk(x.name), fk(y.name)) >= 0.3);
        if (cand.length === 1) x.name = cand[0].name;
      }
      const base = fromInst.length ? fromInst.concat(fromDiag.filter(y => !fromInst.some(x => sameDrug(x.name, y.name))).map(y => Object.assign({}, y, { diagOnly: true }))) : fromDiag;
      base.forEach((x, i) => {
        const row = blankDrug(); d.drugs.push(row);
        put(`drugs.${i}.name`, x.name); put(`drugs.${i}.strength`, x.strength); if (x.unit) row.unit = x.unit;
        put(`drugs.${i}.days`, x.days);
        if (fromInst.length && !x.diagOnly) put(`drugs.${i}.inst`, x.perDay);
        const dg = fromDiag.find(y => sameDrug(y.name, x.name));
        if (dg) put(`drugs.${i}.diag`, dg.perDay);
        if (!x.strength && dg && dg.strength) { put(`drugs.${i}.strength`, dg.strength); if (dg.unit) row.unit = dg.unit; }   // 指示書で含有量が読めなければ診断書から
      });
      // 日数はふつう指示書の全部の薬で同じ（下に1つだけ書く）。読めなかった薬は、ほかの薬で読めた日数にそろえる
      const ds = d.drugs.map(r => r.days).filter(Boolean), mode = ds.sort((a, b) => ds.filter(v => v === b).length - ds.filter(v => v === a).length)[0];
      const instDays = mode || KousouOCR.fixDays((KousouOCR.clean(textOf("指示書")).match(/([0-9]{1,3})\s*日分(?![使便用量]|.{0,2}[使便]用)/) || [])[1]);   // どの薬にも日数が付かなければ、指示書の「〇日分」
      if (instDays) d.drugs.forEach((r, i) => { if (!r.days) put(`drugs.${i}.days`, instDays); });
    }
    return n;
  }
  $("#viewer").addEventListener("click", async e => {
    if (e.target.id === "ocrRun") {
      e.target.disabled = true;
      try { await ocrCase(S.cur); renderReview(); }
      catch (err) { $("#ocrStatus").textContent = "OCRできませんでした：" + err.message; }
      finally { const b = $("#ocrRun"); if (b) b.disabled = false; }
    }
    const chip = e.target.closest("[data-chip]");
    if (chip) {
      if (!lastField) return alert("先に、入れたい欄（右側）をクリックしてから候補を押してください。");
      const el = document.querySelector(`#form [data-p="${lastField}"]`); if (!el) return;
      el.value = el.classList.contains("date") ? dispDate(chip.dataset.chip) : chip.dataset.chip;
      el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
  $("#ocrAll").onclick = async () => {
    const G = groups(), btn = $("#ocrAll"); btn.disabled = true;
    try {
      for (let i = 0; i < G.length; i++) await ocrCase(G[i].key, m => { btn.textContent = `OCR中 ${i + 1}/${G.length}人`; $("#ocrStatus") && S.cur !== G[i].key && ($("#ocrStatus").textContent = `${i + 1}/${G.length}人目：${m}`); });
      renderReview();
    } catch (err) { alert("OCRできませんでした：" + err.message); }
    finally { btn.disabled = false; btn.textContent = "🔎 全員分をOCR"; }
  };

  function fld(label, path, type = "text", opts) {
    const d = caseData(S.cur), v = path.split(".").reduce((a, k) => a?.[k], d);
    let inp;
    if (type === "select") inp = `<select data-p="${path}">${opts.map(o => `<option ${String(o) === String(v) ? "selected" : ""}>${o}</option>`).join("")}</select>`;
    else if (type === "check") inp = `<label class="chk"><input type="checkbox" data-p="${path}" ${v ? "checked" : ""}> ${opts || ""}</label>`;
    else if (type === "textarea") inp = `<textarea rows="2" data-p="${path}" class="${ocrCls(path)}">${esc(v)}</textarea>`;
    // 日付は文字で入力（ブラウザの日付欄はキー入力すると年が6桁になり、日付が壊れるため）
    else if (type === "date") inp = `<input type="text" class="date ${ocrCls(path)}" data-p="${path}" value="${esc(dispDate(v))}" placeholder="2026/10/20・R8.10.20・20261020" autocomplete="off"><span class="hint datehint">${dateHint(v)}</span>`;
    else inp = `<input type="${type}" data-p="${path}" value="${esc(v)}" class="${ocrCls(path)}">`;
    return `<label>${label}</label><div>${inp}</div>`;
  }
  const WEEK = "日月火水木金土";
  function dispDate(v) { const iso = KousouRules.pdate(v); return iso ? iso.replace(/-/g, "/") : (v || ""); }
  function dateHint(v) {
    if (!v) return "";
    const iso = KousouRules.pdate(v);
    if (!iso) return `<span style="color:var(--err)">日付として読めません</span>`;
    const [y, m, d] = iso.split("-").map(Number);
    return `令和${y - 2018}年${m}月${d}日（${WEEK[new Date(y, m - 1, d).getDay()]}）`;
  }
  const ocrCls = path => (caseData(S.cur).ocrFilled || {})[path] ? "ocr-filled" : "";
  const TRI = ["", "はい", "いいえ", "不明"], SIGN = ["", "自筆署名", "記名", "なし", "判読不能"], SEAL = ["", "はい", "いいえ", "不明"];
  function renderForm(c, name) {
    const d = caseData(S.cur);
    $("#form").innerHTML = `
      <fieldset id="resultBox"><legend>判定結果 ${badges(c.findings)}</legend>
      <div class="make3">
        <label class="chk"><input type="checkbox" data-p="checked" ${d.checked ? "checked" : ""}> <b>確認済み</b>（原本と照合し、判定結果を確認した）</label>
        <button class="primary" id="make3" ${d.checked ? "" : "disabled"}>3点セットPDFを作成</button>
        <span class="hint" id="make3Name">${esc(name || "")}（申込書→診断書→指示書）</span>
      </div><div id="findings">${renderFindings(c.findings, c.pending)}</div></fieldset>
      <fieldset><legend>申込書（様式A）</legend><div class="grid">
        ${fld("申込日", "app.apply_date", "date")}${fld("申込者氏名", "app.applicant_name")}${fld("療養者氏名", "app.patient_name")}
        ${fld("続柄", "app.patient_relation", "select", ["本人", "配偶者", "子", "その他"])}${fld("職員コード", "app.staff_code")}
        ${fld("所属公館名", "app.mission_name")}${fld("公館コード", "app.mission_code")}
        ${fld("同意チェック欄の項目数", "app.consent_item_count", "select", [11, 9, "その他"])}${fld("旧版の特徴", "app.old_form_features")}</div>
        <div class="grid" style="margin-top:4px">${fld("同意チェック⑨", "app.consent9_old_wording", "check", "旧版の文言（「医薬品・領収書の転送」の「・領収書」がない）")}</div>
        <div class="hint">同意チェック欄はレ点を確認しません。項目数（11か）と⑨の文言だけを見ます。</div>
        <div class="grid" style="margin-top:6px">
        ${fld("本人以外の記入", "app.written_by_other", "select", TRI)}${fld("委任状", "app.proxy_letter_present", "check", "添付あり（委任状ページがあれば自動）")}
        ${fld("委任者の自筆署名", "app.proxy_letter_signed", "select", TRI)}${fld("受任者氏名", "app.proxy_name")}</div></fieldset>
      <fieldset><legend>診断書</legend><div class="grid">
        ${fld("発行日", "diag.issue_date", "date")}${fld("療養者氏名", "diag.patient_name")}${fld("職員コード", "diag.staff_code")}
        ${fld("氏名・コード欄", "diag.name_code_swapped", "check", "取り違えあり")}${fld("病名", "diag.disease", "textarea")}
        ${fld("用法・用量", "diag.has_dosage", "check", "記載あり（1日量・回数まで）")}${fld("医師氏名", "diag.doctor_name")}${fld("医師の所属公館", "diag.doctor_mission")}
        ${fld("医師氏名欄", "diag.signature", "select", SIGN)}${fld("押印", "diag.seal", "select", SEAL)}
        ${fld("原本", "diag.original_sent_later", "check", "「原本は後日送付」の付箋あり")}</div></fieldset>
      <fieldset><legend>指示書（様式B）</legend><div class="grid">
        ${fld("発行日", "inst.issue_date", "date")}${fld("医師氏名", "inst.doctor_name")}
        ${fld("医師氏名欄", "inst.signature", "select", SIGN)}${fld("押印", "inst.seal", "select", SEAL)}
        ${fld("後発品", "inst.no_generic_checked", "check", "「後発医薬品への変更不可」にチェックあり")}</div></fieldset>
      <fieldset><legend>処方薬剤（1日量は錠数・包数・枚数）</legend><div class="drugs"><table>
        <tr><th>薬品名（書かれたとおり）</th><th>含有量</th><th>単位</th><th>剤形</th><th>1日量<br>診断書</th><th>1日量<br>指示書</th><th>調節可<br>上限</th><th>日数</th><th>数量</th><th>一般名<br>処方</th><th>半錠等<br>未確定</th><th>マスタ</th><th></th></tr>
        ${d.drugs.map((x, i) => { const m = new KousouRules.Master(S.master).find(x.name); return `<tr>
          <td><input type="text" data-p="drugs.${i}.name" value="${esc(x.name)}" style="min-width:140px"></td>
          <td><input type="text" data-p="drugs.${i}.strength" value="${esc(x.strength)}" style="width:52px"></td>
          <td><select data-p="drugs.${i}.unit">${["mg", "μg", "g", "錠", "包", "枚"].map(u => `<option ${u === x.unit ? "selected" : ""}>${u}</option>`).join("")}</select></td>
          <td><select data-p="drugs.${i}.form">${FORMS.map(u => `<option ${u === x.form ? "selected" : ""}>${u}</option>`).join("")}</select></td>
          ${["diag", "inst", "adj", "days", "qty"].map(k => `<td><input type="text" data-p="drugs.${i}.${k}" value="${esc(x[k])}" style="width:44px"></td>`).join("")}
          <td><input type="checkbox" data-p="drugs.${i}.generic" ${x.generic ? "checked" : ""}></td>
          <td><input type="checkbox" data-p="drugs.${i}.indeterminate" ${x.indeterminate ? "checked" : ""}></td>
          <td class="hint">${masterCell(x.name)}</td>
          <td><button data-del="${i}">×</button></td></tr>`; }).join("")}
      </table></div><button id="addDrug" style="margin-top:6px">＋薬剤</button>
      <div class="hint">「1〜2錠で調節可」は上限（2）を「調節可上限」に。マスタ未登録の薬は「薬品マスタ」に追加すると規格・上限・適応も自動判定されます。</div></fieldset>
      <fieldset><legend>メモ</legend><textarea rows="2" data-p="memo">${esc(d.memo)}</textarea></fieldset>`;
  }
  function masterCell(name) {
    const m = new KousouRules.Master(S.master).find(name);
    if (m) return esc(m.names[0]) + (m.psych ? "<br>向精神薬" : "");
    if (!YAKKA.loaded || !name) return "未登録";
    const y = YAKKA.find(name);
    return y ? `未登録<br>（薬価収載あり）` : `<span style="color:var(--err)">薬価基準に<br>なし</span>`;
  }
  function renderFindings(F, pending) {
    const todo = (pending || []).length ? `<div class="pending">まだ入力していない項目（不備ではありません）：${esc(pending.map(f => f.msg.replace(/^薬剤\d+「[^」]*」：/, "").replace(/(が|の)?(未入力|未確認)(です)?。?$/, "")).filter((v, i, a) => a.indexOf(v) === i).join("／"))}</div>` : "";
    if (!F.length) return `<div class="f"><span class="sev s-ok">OK</span><span>入力した内容では指摘事項はありません。</span></div>` + todo;
    return todo + F.map((f, i) => `<div class="f"><span class="sev ${SEV_CLASS[f.sev]}">${f.sev}</span><span class="it">${esc(f.item)}</span><span>${esc(f.msg)}`
      + (f.permit && f.permit.patient && f.permit.drug ? ` <button type="button" class="permitBtn" data-pt="${esc(f.permit.patient)}" data-dr="${esc(f.permit.drug)}">特別許可あり（この人のこの薬は以後OK）</button>` : "")
      + `</span></div>`).join("");
  }
  // 向精神薬の特別許可：ボタンで「判定ルール」の psych_permits に追加（このPCのブラウザにだけ保存。GitHubには置かない）
  document.addEventListener("click", e => {
    const b = e.target.closest(".permitBtn"); if (!b) return;
    const { pt, dr } = b.dataset;
    if (!confirm(`「${pt}」さんの「${dr}」を特別許可ありとして登録します。\n以後、この組み合わせは「参考」表示になります（このPCのブラウザにだけ保存）。\n取り消しは「判定ルール」の psych_permits から削除してください。`)) return;
    const r = JSON.parse(JSON.stringify(S.rules)); (r.psych_permits ||= []).push({ patient: pt, drug: dr, note: "画面で登録 " + today() });
    S.rules = r; LS.set("kousou.rules", r); go(S.step);
  });
  function setPath(o, path, v) { const ks = path.split("."); let a = o; for (let i = 0; i < ks.length - 1; i++) a = a[ks[i]]; a[ks[ks.length - 1]] = v; }
  let tm;
  function onEdit(e) {
    const p = e.target.dataset.p; if (!p || !S.cur) return;
    const cd = caseData(S.cur);
    setPath(cd, p, e.target.type === "checkbox" ? e.target.checked : e.target.value);
    if (cd.ocrFilled && cd.ocrFilled[p]) { delete cd.ocrFilled[p]; e.target.classList.remove("ocr-filled"); }
    clearTimeout(tm);
    tm = setTimeout(() => {  // 入力中のフォーカスを保つため、判定結果と一覧だけ更新
      const { cases } = reviewAll(); const c = cases.find(x => x.id === S.cur);
      renderList(cases); $("#findings").innerHTML = renderFindings(c.findings, c.pending);
      $("#make3").disabled = !caseData(S.cur).checked;
      $("#make3Name").textContent = uniqueNames(cases)[cases.indexOf(c)] + "（申込書→診断書→指示書）";
      $("#resultBox legend").innerHTML = "判定結果 " + badges(c.findings);
      if (/^drugs\.\d+\.name$/.test(p)) {
        const i = +p.split(".")[1], m = new KousouRules.Master(S.master).find(e.target.value);
        const cell = e.target.closest("tr").children[11]; cell.innerHTML = masterCell(e.target.value);
      }
    }, 250);
  }
  $("#form").addEventListener("input", onEdit);
  $("#form").addEventListener("change", e => {
    if (e.target.tagName === "SELECT" || e.target.type === "checkbox") onEdit(e);
    if (e.target.classList.contains("date")) {   // 入力を確定したら「2026/10/20」の形にそろえ、和暦・曜日を表示
      const iso = KousouRules.pdate(e.target.value);
      if (iso) { setPath(caseData(S.cur), e.target.dataset.p, iso); e.target.value = dispDate(iso); }
      e.target.nextElementSibling.innerHTML = dateHint(iso || e.target.value);
    }
  });
  $("#form").addEventListener("focusin", e => { if (e.target.dataset.p && /INPUT|TEXTAREA/.test(e.target.tagName) && e.target.type !== "checkbox") lastField = e.target.dataset.p; });
  $("#form").addEventListener("click", e => {
    const d = caseData(S.cur);
    if (e.target.id === "addDrug") { d.drugs.push(blankDrug()); renderReview(); }
    else if (e.target.dataset.del != null) { d.drugs.splice(+e.target.dataset.del, 1); renderReview(); }
    else if (e.target.id === "make3") makeSet(S.cur);
  });

  // ---------------------------------------------------------------- ③ 出力
  function outName(c) {
    const n = (patientName(c) || "氏名不明").normalize("NFKC").replace(/[\\/:*?"<>|\s　]+/g, "");
    return ($("#outDate").value.trim() || today().replace(/-/g, "")) + (n || "氏名不明");
  }
  function uniqueNames(cases) {
    const used = {};
    return cases.map(c => { let b = outName(c), n = b, k = 2; while (used[n]) n = `${b}_${k++}`; used[n] = 1; return n + ".pdf"; });
  }
  function markdown(cases, names) {
    const L = [`# 個人用医薬品購送 下判定結果（${S.scans.map(s => s.name).join("、")}）`, "",
      `作成日：${today()}　件数：${cases.length}件`, "",
      "> **これは自動の「下判定」です。** 最終判断は必ず人が行ってください。書類が無いと出た場合は、断定する前にスキャンの重複・欠落・ページ境界のまたぎを確認してください。", ""];
    const cnt = s => cases.filter(c => statusOf(c) === s).length;
    L.push(`- エラー相当あり：${cnt(ERROR)}件`, `- 要確認のみ：${cnt(CHECK)}件`, `- クリーン：${cnt("クリーン")}件`, "", "## 案件別", "");
    cases.forEach((c, i) => {
      const a = c.extraction.application;
      L.push(`### ${i + 1}. ${patientName(c) || "（氏名未入力）"}（${statusOf(c)}）`,
        `申込者：${a.applicant_name || "-"}／職員コード：${a.staff_code || "-"}／${a.mission_name || "-"}／申込日：${a.apply_date || "-"}／出力：\`${names[i]}\``, "");
      const shown = c.findings.filter(f => f.sev !== INFO), notes = c.findings.filter(f => f.sev === INFO);
      if (shown.length) shown.forEach(f => L.push(`- **${f.sev}** ${f.item}：${f.msg}`)); else L.push("- 指摘事項なし");
      notes.forEach(f => L.push(`- 参考 ${f.item}：${f.msg}`));
      if (c.pending.length) L.push(`- 未入力（${c.pending.length}項目）：${[...new Set(c.pending.map(f => f.item))].join("・")}`);
      const memo = caseData(c.id).memo; if (memo) L.push(`- メモ：${memo}`);
      L.push("");
    });
    const clean = cases.filter(c => statusOf(c) === "クリーン").map(patientName);
    L.push("## クリーン案件", "", clean.length ? clean.join("、") : "なし", "", "## 総括表（優先度順）", "", "| 優先度 | 案件 | 区分 | 内容 |", "|---|---|---|---|");
    const rows = cases.flatMap(c => c.findings.filter(f => f.sev !== INFO).map(f => [SEV_ORDER[f.sev], patientName(c), f])).sort((a, b) => a[0] - b[0]);
    rows.forEach(([o, n, f]) => L.push(`| ${["高", "中", "低"][o]} | ${n} | ${f.sev} | ${f.item}：${f.msg.replace(/\|/g, "／")} |`));
    if (!rows.length) L.push("| - | - | - | 指摘事項なし |");
    const blanks = S.pages.filter(p => p.type === "白紙");
    if (blanks.length) L.push("", "## 除外した白紙ページ", "", ...blanks.map(p => `- ${S.scans[p.scan].name} p.${p.idx + 1}（インク${(p.ink * 100).toFixed(2)}%）`));
    return L.join("\n") + "\n";
  }
  function csv(cases, names) {
    const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = [["No", "療養者", "申込者", "職員コード", "公館", "申込日", "判定", "エラー相当", "要確認", "指摘内容", "出力ファイル"]];
    cases.forEach((c, i) => {
      const a = c.extraction.application, F = c.findings.filter(f => f.sev !== INFO);
      rows.push([i + 1, patientName(c), a.applicant_name, a.staff_code, a.mission_name, a.apply_date, statusOf(c),
        F.filter(f => f.sev === ERROR).length, F.filter(f => f.sev === CHECK || f.sev === MINOR).length,
        F.map(f => `[${f.sev}] ${f.item}：${f.msg}`).join("\n"), names[i]]);
    });
    return "﻿" + rows.map(r => r.map(q).join(",")).join("\r\n");
  }
  function renderOutput() {
    const { cases } = reviewAll(), names = uniqueNames(cases);
    $("#outTable").innerHTML = `<tr><th>No</th><th>療養者</th><th>確認</th><th>判定</th><th>指摘</th><th>出力ファイル</th><th></th></tr>` + cases.map((c, i) =>
      `<tr><td>${i + 1}</td><td>${esc(patientName(c) || "（未入力）")}</td><td>${caseData(c.id).checked ? "確認済" : "未"}</td><td>${statusOf(c)}</td><td>${badges(c.findings)}</td><td>${esc(names[i])}</td><td><button data-pdf="${i}">PDF</button></td></tr>`).join("");
    $("#mdPreview").textContent = cases.length ? markdown(cases, names) : "案件がありません。";
  }
  const pdfCache = {};
  async function srcDoc(si) { return pdfCache[si] ||= await PDFLib.PDFDocument.load(S.scans[si].bytes, { ignoreEncryption: true }); }
  async function mergedPdf(c) {
    const out = await PDFLib.PDFDocument.create();
    for (const p of ordered(c.group.pages)) {
      const [pg] = await out.copyPages(await srcDoc(p.scan), [p.idx]); out.addPage(pg);
    }
    return out.save();
  }
  // 外側のダウンロード名はASCIIにする（環境によって日本語名が「download」に置き換わるため）。ZIP内のファイル名は日本語のまま。
  function download(name, data, type) {
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], { type })); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  // 保存ダイアログが使えるブラウザ（Edge/Chrome）では「YYYYMMDD氏名.pdf」を初期値にして保存する。使えなければ通常のダウンロード。
  async function savePdf(name, bytes) {
    if (window.showSaveFilePicker) {
      try {
        const h = await window.showSaveFilePicker({ suggestedName: name, types: [{ description: "PDF", accept: { "application/pdf": [".pdf"] } }] });
        const w = await h.createWritable(); await w.write(new Blob([bytes], { type: "application/pdf" })); await w.close();
        return true;
      } catch (err) { if (err.name === "AbortError") return false; }
    }
    download(name, bytes, "application/pdf");
    return true;
  }
  async function makeSet(id) {
    const { cases } = reviewAll(), i = cases.findIndex(c => c.id === id); if (i < 0) return;
    const c = cases[i], types = c.group.pages.map(p => p.type), warn = [];
    const missing = ["申込書", "診断書", "指示書"].filter(t => !types.includes(t));
    if (missing.length) warn.push(`・${missing.join("・")}がありません`);
    const nErr = c.findings.filter(f => f.sev === ERROR).length;
    if (nErr) warn.push(`・エラー相当が${nErr}件あります`);
    if (warn.length && !confirm(`${patientName(c) || "この案件"}：\n${warn.join("\n")}\n\nこのまま3点セットPDFを作成しますか？`)) return;
    const btn = $("#make3"); if (btn) btn.disabled = true;
    try { await savePdf(uniqueNames(cases)[i], await mergedPdf(c)); }
    finally { if (btn) btn.disabled = !caseData(id).checked; }
  }
  function recordHistory(cases, rv) {
    if (!$("#useHistory").checked) return;
    const batch = S.scans.map(s => s.name).join("+"), ids = new Set(cases.map(c => c.id));
    const old = LS.get("kousou.history", []).filter(h => !(h.batch === batch && ids.has(h.case_id)));
    LS.set("kousou.history", old.concat(rv.historyEntries(cases, batch)));
  }
  $("#v-output").addEventListener("click", async e => {
    const i = e.target.dataset.pdf; if (i == null) return;
    const { cases } = reviewAll(), names = uniqueNames(cases);
    await savePdf(names[i], await mergedPdf(cases[i]));
  });
  $("#dlZip").onclick = async () => {
    const { cases, rv } = reviewAll(); if (!cases.length) return;
    const names = uniqueNames(cases), zip = new JSZip();   // 日本語ファイル名にはUTF-8フラグが付く
    $("#dlZip").disabled = true;
    try {
      for (let i = 0; i < cases.length; i++) zip.file(names[i], await mergedPdf(cases[i]));
      zip.file("判定結果.md", markdown(cases, names)); zip.file("判定一覧.csv", csv(cases, names));
      download(`${$("#outDate").value}_kousou.zip`, await zip.generateAsync({ type: "uint8array", compression: "DEFLATE" }), "application/zip");
      recordHistory(cases, rv);
    } finally { $("#dlZip").disabled = false; }
  };
  $("#dlMd").onclick = () => { const { cases } = reviewAll(); download(`${$("#outDate").value}_hantei.md`, markdown(cases, uniqueNames(cases)), "text/markdown"); };
  $("#dlCsv").onclick = () => { const { cases } = reviewAll(); download(`${$("#outDate").value}_ichiran.csv`, csv(cases, uniqueNames(cases)), "text/csv"); };
  $("#outDate").oninput = renderOutput;
  $("#useHistory").onchange = e => { LS.set("kousou.useHistory", e.target.checked); renderOutput(); };
  $("#exportHist").onclick = () => download("kousou_history.json", JSON.stringify({ entries: LS.get("kousou.history", []) }, null, 1), "application/json");
  $("#importHistBtn").onclick = () => $("#importHist").click();
  $("#importHist").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try { const j = JSON.parse(await f.text()); LS.set("kousou.history", (j.entries || j)); alert(`履歴 ${(j.entries || j).length} 件を取り込みました。`); renderOutput(); }
    catch (err) { alert("読込エラー：" + err.message); } e.target.value = "";
  };

  // ---------------------------------------------------------------- 画面切替・作業保存
  function go(step) {
    S.step = step;
    document.querySelectorAll(".step").forEach(b => b.classList.toggle("active", b.dataset.step === step));
    ["split", "review", "output"].forEach(s => $("#v-" + s).hidden = s !== step);
    if (step === "review") renderReview();
    if (step === "output") renderOutput();
  }
  document.querySelectorAll(".step").forEach(b => b.onclick = () => go(b.dataset.step));
  $("#toReview").onclick = () => go("review");

  $("#saveWork").onclick = () => download(`kousou_work_${today()}.json`, JSON.stringify({
    version: 1, scans: S.scans.map(s => s.name),
    pages: S.pages.map(p => ({ key: p.key, scan: S.scans[p.scan].name, idx: p.idx, type: p.type, start: p.start })), data: S.data,
  }, null, 1), "application/json");
  $("#loadWorkBtn").onclick = () => { if (!S.pages.length) return alert("先に同じスキャンPDFを読み込んでから、作業ファイルを読み込んでください。"); $("#loadWork").click(); };
  $("#loadWork").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try {
      const j = JSON.parse(await f.text()); let hit = 0;
      for (const sp of j.pages) {
        const p = S.pages.find(q => S.scans[q.scan].name === sp.scan && q.idx === sp.idx);
        if (p) { p.type = sp.type; p.start = sp.start; hit++; }
      }
      // 案件キーはページ位置に紐づくので、ファイル名＋ページで付け替える
      const keyMap = {}; j.pages.forEach(sp => { const p = S.pages.find(q => S.scans[q.scan].name === sp.scan && q.idx === sp.idx); if (p) keyMap[sp.key] = p.key; });
      for (const [k, v] of Object.entries(j.data || {})) if (keyMap[k]) S.data[keyMap[k]] = v;
      alert(`${hit}/${j.pages.length}ページの割当と入力内容を復元しました。`); renderThumbs(); go(S.step);
    } catch (err) { alert("読込エラー：" + err.message); }
    e.target.value = "";
  };

  // ---------------------------------------------------------------- 設定（薬品マスタ・判定ルール）
  let dlgKind = null;
  function openDlg(kind) {
    dlgKind = kind;
    $("#dlgTitle").textContent = kind === "master" ? `薬品マスタ（${S.master.length}品目）` : "判定ルール";
    $("#dlgExtra").innerHTML = kind === "master" ? masterListHtml() : "";
    $("#dlgHint").textContent = kind === "master"
      ? "ここには追加・上書きしたい品目だけを書きます（既定マスタと同じ薬を書くと、こちらが優先されます）。書式：names[0]＝一般名、他は商品名・別名。strengths：実在規格、max_daily：1日最大量（unit基準、配合剤は錠数）、psych：向精神薬(true/false/null)、old_limit：9月までの投薬期間上限、new_drug_until：新薬14日制限が外れる日、hormone28：28日周期、ok_days：例外日数、indications：保険適応キーワード、not_indicated：適応外キーワード。このPCのブラウザに保存されます。"
      : "日付・例外公館・巡回公館・特別許可・確認済み処方・同意チェック文言など。このPCのブラウザに保存されます（患者名を含む設定はここに入れ、GitHubには置かない）。";
    $("#dlgText").value = JSON.stringify(kind === "master" ? { drugs: S.custom.length ? S.custom : [EXAMPLE_DRUG] } : S.rules, null, 1);
    $("#dlg").showModal();
  }
  const EXAMPLE_DRUG = { names: ["（記入例）ニフェジピン", "アダラートCR"], unit: "mg", strengths: [10, 20, 40], max_daily: 80, psych: false, old_limit: 0, indications: ["高血圧", "狭心症"], not_indicated: [] };
  function masterListHtml() {
    const fmtD = d => `${d.names[0]}${d.names.length > 1 ? "（" + d.names.slice(1).join("・") + "）" : ""}　${(d.strengths || []).join("/")}${d.unit || ""}`
      + `${d.max_daily != null ? "　上限" + d.max_daily + (d.unit || "") + "/日" : ""}${d.psych ? "　向精神薬" : ""}`
      + `${(d.not_indicated || []).length ? "　適応外：" + d.not_indicated.join("・") : ""}　［${d.source}］`;
    const i = S.masterInfo;
    const yk = window.YAKKA_DATA ? `<p class="hint">薬価基準収載品目リスト：${window.YAKKA_DATA.count}品目（${window.YAKKA_DATA.fetched}取得）。マスタに無い薬も、薬品名・規格の実在と新薬（14日制限）はこのリストで照合します。</p>` : `<p class="hint">薬価基準収載品目リストは未取り込みです。</p>`;
    return yk + `<details><summary>既定の品目一覧を見る（購送審査 ${i.counts.kousou}品目＋診断書アプリから ${i.counts.shindansho}品目${S.custom.length ? "＋追加・上書き " + S.custom.length + "品目" : ""}）</summary>
      <pre class="md" style="max-height:30vh">${esc(S.master.map(fmtD).join("\n"))}</pre></details>`;
  }
  $("#openMaster").onclick = () => openDlg("master");
  $("#openRules").onclick = () => openDlg("rules");
  $("#dlgClose").onclick = () => $("#dlg").close();
  $("#dlgReset").onclick = () => { $("#dlgText").value = JSON.stringify(dlgKind === "master" ? { drugs: [] } : window.DEFAULT_RULES, null, 1); };
  $("#dlgSave").onclick = () => {
    try {
      const v = JSON.parse($("#dlgText").value);
      if (dlgKind === "master") {
        if (!Array.isArray(v.drugs)) throw new Error("drugs 配列が必要です");
        const custom = v.drugs.filter(d => d.names && d.names[0] && d.names[0] !== EXAMPLE_DRUG.names[0]);
        custom.forEach(d => { if (!Array.isArray(d.names)) throw new Error("names は配列で書いてください"); });
        S.custom = custom; LS.set("kousou.masterCustom", custom); rebuildMaster();
      }
      else { if (!Array.isArray(v.consent_items)) throw new Error("consent_items が必要です"); S.rules = v; LS.set("kousou.rules", v); }
      $("#dlg").close(); go(S.step);
    } catch (err) { alert("保存できません：" + err.message); }
  };

  window.__kousou = { isDrugName: n => isDrugName(n), S, reviewAll, groups, ocrCase, splitByName };  // 動作確認用
})();
