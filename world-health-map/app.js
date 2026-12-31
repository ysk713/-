/* 世界医療情報マップ: 地図の描画とパネル表示 */
"use strict";

const WORLD_URL = window.WHM_WORLD_URL || "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-50m.json";
// iPhone アプリ版（app-ios/）では、収集データを公開サイトから読み、読めたものを端末に取っておく
const NATIVE = !!window.WHM_NATIVE;
// claude.ai 版: 外の画像・動画の埋め込み・音声は読めないので、動画は YouTube へのリンクにする（国歌は一覧を入れないのでボタンが出ない）
const ARTIFACT = !!window.WHM_ARTIFACT;
const DATA_BASE = window.WHM_DATA_BASE || "";
const REGIONS = [
  ["all", "世界全体", "World"], ["asia", "アジア", "Asia"], ["middle_east", "中東", "Middle East"],
  ["europe", "ヨーロッパ", "Europe"], ["africa", "アフリカ", "Africa"], ["north_america", "北米・中米", "North & Central America"],
  ["south_america", "南米", "South America"], ["oceania", "オセアニア", "Oceania"],
];
const REGION_NAME = Object.fromEntries(REGIONS);
const REGION_EN = Object.fromEntries(REGIONS.map(([k, , en]) => [k, en]));
const HEAT = ["--heat-0", "--heat-1", "--heat-2", "--heat-3", "--heat-4"];
const DZ = ["--dz-0", "--dz-1", "--dz-2", "--dz-3", "--dz-4"];
// 収集スクリプト（scripts/collect.py の DISEASES）と同じ病名。URL の # に使う英字の名前を付ける
const DISEASES = [
  ["covid", "COVID-19", "COVID-19"], ["flu", "インフルエンザ", "Influenza"], ["avian-flu", "鳥インフルエンザ", "Avian influenza"],
  ["dengue", "デング熱", "Dengue"], ["malaria", "マラリア", "Malaria"], ["cholera", "コレラ", "Cholera"],
  ["measles", "麻しん", "Measles"], ["mpox", "エムポックス", "Mpox"], ["ebola", "エボラ", "Ebola"],
  ["marburg", "マールブルグ", "Marburg"], ["tb", "結核", "Tuberculosis"], ["hiv", "HIV/エイズ", "HIV/AIDS"],
  ["polio", "ポリオ", "Polio"], ["yellow-fever", "黄熱", "Yellow fever"], ["rabies", "狂犬病", "Rabies"],
  ["chikungunya", "チクングニア", "Chikungunya"], ["zika", "ジカ熱", "Zika"], ["mers", "MERS", "MERS"],
  ["plague", "ペスト", "Plague"], ["diphtheria", "ジフテリア", "Diphtheria"], ["pertussis", "百日せき", "Pertussis"],
  ["meningitis", "髄膜炎", "Meningitis"], ["lassa", "ラッサ熱", "Lassa fever"], ["nipah", "ニパウイルス", "Nipah virus"],
  ["oropouche", "オロプーシェ", "Oropouche"], ["hfmd", "手足口病", "Hand, foot and mouth disease"],
  ["food-poisoning", "食中毒", "Food poisoning"], ["heatstroke", "熱中症", "Heatstroke"], ["air-pollution", "大気汚染", "Air pollution"],
];
const DISEASE_BY_KEY = new Map(DISEASES.map(([k, v]) => [k, v]));
const DISEASE_KEY = new Map(DISEASES.map(([k, v]) => [v, k]));
const DISEASE_EN = new Map(DISEASES.map(([, v, en]) => [v, en]));

/* ---------- 表示言語（日本語 / English） ---------- */
const LANG_KEY = "whm-lang";
// ニュースの種類（医療がふだんの表示。ほかは毎朝、国名だけの検索で集めて見出しのキーワードで分ける）
const NEWS_TYPES = [["health", "医療", "Health"], ["diplomacy", "外交", "Diplomacy"], ["politics", "政治", "Politics"],
  ["economy", "経済", "Economy"], ["culture", "文化", "Culture"], ["society", "社会", "Society"], ["sports", "スポーツ", "Sports"]];
const TYPES_KEY = "whm-types";
const typeName = (k) => { const t = NEWS_TYPES.find((x) => x[0] === k); return t ? L(t[1], t[2]) : k; };
const NEWS_TAB_KEY = "whm-news-tab";   // 国の画面で開いているニュースのタブ
const onlyHealth = () => state.types.size === 1 && state.types.has("health");
// 同じ箇所の日本語と英語を並べて書き、表示中の言語のほうを返す
const L = (ja, en) => (state.lang === "en" ? en : ja);
const cname = (c) => (c ? L(c.ja, c.en) : "");
const rname = (r) => L(REGION_NAME[r], REGION_EN[r]) || "";
const dname = (d) => L(d, DISEASE_EN.get(d) || d);
const per = (n, ja, en1, enN) => L(`${n} ${ja}`, `${n} ${n === 1 ? en1 : enN}`);

const state = {
  countries: [],      // data/countries.json
  byA2: new Map(),
  byTopoId: new Map(),
  index: null,        // data/news/index.json
  region: "all",
  selected: null,     // a2
  langFilter: "all",
  disease: null,      // 病気の分布を表示中ならその病名（データ上の日本語名）
  lang: "en",         // 表示言語（ふだんは英語）
  dz: null,           // Map<a2, Map<病名, 記事数>>
  types: new Set(["health"]),  // 表示するニュースの種類（複数選べる）
  newsTab: (() => { try { return localStorage.getItem("whm-news-tab"); } catch { return null; } })(),   // 国の画面のニュースのタブ
  mode: "news",       // "news"（ニュース地図）か "air"（空港・路線）
  aqiMode: false,     // 地図を首都の空気の質（AQI）で塗っているとき
  aqiData: null,      // data/news/aqi.json（毎朝の首都の AQI）
};

const $ = (sel) => document.querySelector(sel);
const el = (tag, attrs = {}, ...children) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null) n.append(c);
  return n;
};
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
const fmtDate = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleDateString(L("ja-JP", "en-US"), { month: L("numeric", "short"), day: "numeric", weekday: "short" });
};
// 「今日」「3日前」のように、いつの記事かひと目でわかる言い方
const relDate = (iso) => {
  const d = new Date(iso);
  if (!iso || isNaN(d)) return "";
  const day0 = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const days = Math.round((day0(new Date()) - day0(d)) / 864e5);   // 暦の上で何日前か
  if (days <= 0) return L("今日", "Today");
  if (days === 1) return L("昨日", "Yesterday");
  return days < 31 ? L(`${days}日前`, `${days} days ago`) : "";
};
const fmtDateTime = (iso) => new Date(iso).toLocaleString(L("ja-JP", "en-US"), { dateStyle: "medium", timeStyle: "short" });

/* ---------- 欄を折りたたむ（動画・ニュース・ワクチン・空気の質・旅行・フライトなど。たたんだ欄は覚えておく） ---------- */
const FOLD_KEY = "whm-fold";
let folded = new Set();
try { folded = new Set(JSON.parse(localStorage.getItem(FOLD_KEY) || "[]")); } catch { /* 保存できない環境 */ }
const saveFolded = () => { try { localStorage.setItem(FOLD_KEY, JSON.stringify([...folded])); } catch { /* */ } };
// 見出しの文字（件数などの添え書きを除く）を、たたんだ状態を覚えるための名前にする
const foldKey = (h) => [...h.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim()
  .replace(/^[^\p{L}\p{N}]+/u, "").replace(/（.*$|\(.*$|の記事$|\s*news$/i, "").slice(0, 40);
function makeFold(box, h) {
  if (h.dataset.fold) return;
  const key = h.dataset.foldkey || foldKey(h);
  if (!key) return;
  h.dataset.fold = key;
  box.classList.add("fold");
  h.classList.add("fold-head");
  h.setAttribute("role", "button");
  h.tabIndex = 0;
  const sync = () => {
    const isFolded = folded.has(key);
    box.classList.toggle("folded", isFolded);
    h.setAttribute("aria-expanded", String(!isFolded));
    h.title = isFolded ? L("押すと開く", "Tap to expand") : L("押すとたたむ", "Tap to collapse");
  };
  const toggle = (ev) => {
    if (ev.target.closest("a, button, select, input")) return;   // 見出しの中のリンク（「← 分布に戻る」など）はそのまま
    if (folded.has(key)) folded.delete(key); else folded.add(key);
    saveFolded();
    sync();
  };
  h.addEventListener("click", toggle);
  h.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggle(ev); } });
  sync();
}
// 欄の中に見出しがあるもの（空気の質・ワクチン・旅行など）
const FOLD_BOXES = ".aqi-box, .vac-box, .trip-box, .my-places, .air-result, .air-section, .alert-box";
function foldify(root) {
  root.querySelectorAll(FOLD_BOXES).forEach((box) => { const h = box.querySelector(":scope > h3"); if (h) makeFold(box, h); });
  // 見出しが並んでいるだけのところは、見出しから次の見出しまでを1つの欄にまとめる
  for (const h of [...root.querySelectorAll(":scope > h3:not([data-fold])")]) {
    const sec = el("section", { class: "fold-sec" });
    h.before(sec);
    let n = h;
    const stop = (x) => !x || x.matches("h3, .fold-sec, .disclaimer, " + FOLD_BOXES);
    const take = [h];
    for (let x = h.nextElementSibling; !stop(x); x = x.nextElementSibling) take.push(x);
    sec.append(...take);
    makeFold(sec, h);
  }
}
function initFolding() {
  const panel = $("#panel");
  let queued = false;
  new MutationObserver(() => {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; foldify(panel); });
  }).observe(panel, { childList: true, subtree: true });
}

/* ---------- 国歌を聞く（録音は Wikimedia Commons。一覧は data/anthems.json） ---------- */
let anthems = null, anthemsLoading = null;
const anthem = { audio: null, a2: null, gain: null, follow: false, arrivedAt: -1 };
// ツアー中に一度流し始めたら、次の国に着くたびにその国の国歌を自動で流す（follow）。止めるボタンで終わる
const FADE_IN_MS = 1500, FADE_OUT_MS = 1200;
let audioCtx = null;
// アプリ版は公開サイトの最新の一覧を読み、つながらないときはアプリに入っている一覧を使う
const loadAnthems = () => (anthemsLoading ??= loadJSON("data/anthems.json")
  .catch(() => fetch("data/anthems.json").then((r) => r.json()))
  .then((d) => (anthems = d.anthems || {})).catch(() => (anthems = {})));
function syncAnthemButtons() {
  document.querySelectorAll("[data-anthem]").forEach((b) => {
    const a = anthems?.[b.dataset.anthem];
    if (!a) { b.hidden = true; return; }
    b.hidden = false;
    const playing = anthem.a2 === b.dataset.anthem;
    b.classList.toggle("on", playing);
    b.setAttribute("aria-pressed", String(playing));
    const name = L(a.ja, a.en);
    b.textContent = playing ? L("⏸ 国歌を止める", "⏸ Stop anthem") : b.dataset.compact ? L("🎵 国歌を聞く", "🎵 Play anthem") : L(`🎵 国歌を聞く（${name}）`, `🎵 Play the anthem (${name})`);
    b.title = L(`${name}。録音: Wikimedia Commons「${a.file}」`, `${name}. Recording: Wikimedia Commons "${a.file}"`);
  });
}
// 音量をなめらかに変える。iPhone は audio.volume を変えられないので、Web Audio の音量（gain）を使う
function rampVolume(au, gain, to, ms) {
  if (gain && audioCtx) {
    const t = audioCtx.currentTime;
    gain.gain.cancelScheduledValues(t);
    gain.gain.setValueAtTime(gain.gain.value, t);
    gain.gain.linearRampToValueAtTime(to, t + ms / 1000);
    return;
  }
  const from = au.volume, t0 = performance.now();
  const step = () => {
    const k = Math.min(1, (performance.now() - t0) / ms);
    try { au.volume = from + (to - from) * k; } catch { /* 変えられない環境 */ }
    if (k < 1 && !au.paused) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
// 鳴っている国歌を、少しずつ小さくしてから止める（follow はそのまま）
function fadeOutAnthem(ms = FADE_OUT_MS) {
  const au = anthem.audio, gain = anthem.gain;
  anthem.audio = null; anthem.gain = null; anthem.a2 = null;
  syncAnthemButtons();
  if (!au) return;
  rampVolume(au, gain, 0, ms);
  setTimeout(() => { au.pause(); au.src = ""; }, ms + 50);
}
function stopAnthem() {
  anthem.follow = false;
  fadeOutAnthem(400);
}
async function playAnthem(a2, { plain = false } = {}) {
  fadeOutAnthem();
  await loadAnthems();
  const a = anthems[a2];
  if (!a) return false;
  // iPhone でも鳴るよう MP3 版を先に、だめなら元のファイルを試す
  const tries = [a.mp3, a.src].filter(Boolean);
  const au = new Audio();
  let gain = null;
  if (!plain) au.crossOrigin = "anonymous";   // フェードのために Web Audio を通す（Wikimedia は許可している）
  if (!plain) try {
    audioCtx ??= new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
    gain = audioCtx.createGain();
    gain.gain.value = 0;
    audioCtx.createMediaElementSource(au).connect(gain).connect(audioCtx.destination);
  } catch { gain = null; }
  if (!gain) au.volume = 0;
  anthem.audio = au; anthem.gain = gain; anthem.a2 = a2;
  syncAnthemButtons();
  const next = () => {
    const u = tries.shift();
    if (!u || anthem.audio !== au) {
      if (anthem.audio !== au) return;
      // フェード用の読み込みがだめなら、フェードなしでもう一度試す
      if (!plain) { anthem.audio = null; playAnthem(a2, { plain: true }); return; }
      anthem.follow = false; fadeOutAnthem(0); window.alert(L("国歌の録音を再生できませんでした。", "Could not play the anthem recording."));
      return;
    }
    au.src = u;
    au.play().then(() => rampVolume(au, gain, 1, FADE_IN_MS)).catch(() => {});
  };
  au.onerror = next;
  au.onended = () => { if (anthem.audio === au) { anthem.audio = null; anthem.gain = null; anthem.a2 = null; syncAnthemButtons(); } };
  next();
  return true;
}
// ボタンを押したとき: 流れていれば止める。止まっていれば流す（ツアー中なら次の国からも自動で流す）
async function toggleAnthem(a2) {
  if (anthem.a2 === a2) { stopAnthem(); return; }
  if (tour) { anthem.follow = true; anthem.arrivedAt = tour.i; }
  await playAnthem(a2);
}
// ツアーで国に着いたとき（showTourCard から呼ぶ）。follow 中なら、その国の国歌をフェードインで流す
function anthemOnArrive() {
  if (!tour || !anthem.follow || tour.flying != null || anthem.arrivedAt === tour.i) return;
  anthem.arrivedAt = tour.i;
  const stop = tour.stops[tour.i];
  if (stop.home || stop.end || stop.place || tour.domestic) return;
  playAnthem(stop.a2);
}
// 国歌のボタン（録音のない国では隠れる）。compact は吹き出し用の短い表示
function anthemButton(a2, { compact = false } = {}) {
  const b = el("button", { type: "button", class: "chip anthem", "data-anthem": a2, hidden: "", ...(compact ? { "data-compact": "1" } : {}),
    onclick: (ev) => { ev.stopPropagation(); toggleAnthem(a2); } });
  loadAnthems().then(() => { syncAnthemButtons(); if (compact) placeCallout(); });
  return b;
}
// 録音の出どころ（ツアーの画面に小さく出す）
function anthemCredit(a2) {
  const span = el("span", { class: "anthem-credit muted small" });
  loadAnthems().then(() => { const a = anthems[a2]; if (a) span.append(L("国歌の録音: ", "Anthem recording: "), el("a", { href: a.page, target: "_blank", rel: "noopener noreferrer" }, "Wikimedia Commons")); });
  return span;
}

/* ---------- 文字の大きさ（小・標準・大・特大。上の操作部分とニュースの欄を大きくする。地図はそのまま） ---------- */
const FONT_KEY = "whm-font";
const FONT_SCALE = { s: 0.9, m: 1, l: 1.15, xl: 1.3 };
function setFontSize(k, save = true) {
  if (!FONT_SCALE[k]) k = "l";
  document.documentElement.style.setProperty("--fs", FONT_SCALE[k]);
  document.documentElement.dataset.font = k;
  $("#font-size").value = k;
  if (save) { try { localStorage.setItem(FONT_KEY, k); } catch { /* */ } }
  requestAnimationFrame(() => resizeMap());
}

/* ---------- 地図をたたむ（ニュースを広く読みたいとき） ---------- */
const MAPFOLD_KEY = "whm-map-folded";
function setMapFolded(on, save = true) {
  document.body.classList.toggle("map-folded", on);
  const b = $("#map-fold");
  b.textContent = on ? L("▾ 地図を開く", "▾ Show map") : L("▴ 地図をたたむ", "▴ Hide map");
  b.setAttribute("aria-pressed", String(on));
  if (save) { try { localStorage.setItem(MAPFOLD_KEY, on ? "1" : "0"); } catch { /* */ } }
  if (!on) requestAnimationFrame(() => resizeMap());
}

/* ---------- 凡例をたたむ（地図の邪魔にならないように。スマホでは最初からたたむ） ---------- */
const LEGEND_KEY = "whm-legend";
function initLegendToggle() {
  const legend = $(".legend"), btn = $("#legend-toggle");
  let open = !matchMedia("(max-width: 600px)").matches;
  try { const v = localStorage.getItem(LEGEND_KEY); if (v) open = v === "1"; } catch { /* 保存できない環境 */ }
  const sync = () => {
    legend.classList.toggle("collapsed", !open);
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = open ? "▾" : L("凡例 ▸", "Legend ▸");
    btn.title = open ? L("凡例をたたむ", "Hide legend") : L("凡例を開く", "Show legend");
  };
  btn.onclick = () => { open = !open; try { localStorage.setItem(LEGEND_KEY, open ? "1" : "0"); } catch { /* */ } sync(); };
  legend.syncToggle = sync;
  sync();
}

/* ---------- 初めて開いた人への使い方案内 ---------- */
const INTRO_KEY = "whm-intro";
const INTRO_STEPS = [
  ["🌍", "国を押すと、その国の医療ニュース", "Tap a country for its health news",
    "地球儀（または横長の地図）の国を押すと、右（スマホでは下）にその国の感染症・医療ニュース、動画、空気の質、ワクチンガイド、旅行の見積もりが出ます。色が濃い国ほど最近の記事が多い国です。",
    "Tap a country on the globe (or flat map) to see its outbreak and health news, videos, air quality, vaccine guide and travel links. Darker countries have more recent articles."],
  ["🔎", "探す・しぼる", "Search and filter",
    "上の検索欄に国名を入れても開けます。地域のボタンで地図をしぼり、「病気の分布」で病気ごとの広がりを地図で見られます。ニュースの種類（医療・外交・経済など）は複数選べます。",
    "Type a country name in the search box, narrow the map by region, or pick a disease to see where it is being reported. You can choose several news types (health, diplomacy, economy…)."],
  ["✈", "ツアー・空港・在外公館", "Tours, airports and embassies",
    "「ワールドツアー」で今日の主なニュースを乗り物で巡れます。「空港・航空路線」では2つの空港の飛行時間の目安と航空券の検索、「在外公館」で日本の大使館・総領事館の場所とリンクが見られます。",
    "\"World tour\" visits today's top stories. \"Airports & routes\" shows flight-time estimates and fare search links. \"Japanese embassies\" shows Japan's embassies and consulates with links."],
  ["ℹ", "情報の見方", "About the information",
    "ニュースは毎朝自動で集めた見出しです。「公的機関」は政府・保健当局などの発表、「報道」は報道機関の記事です。「自動翻訳」と付いた見出しは機械の訳なので、原文も確かめてください。大事な判断は公式情報や医師に確認してください。",
    "News headlines are collected automatically every morning. \"Official\" means a government or health authority; \"Media\" means a news outlet. \"Machine-translated\" headlines show the original below. Check official sources or a doctor before important decisions."],
];
function showIntro() {
  $("#intro")?.remove();
  let i = 0;
  const box = el("div", { class: "intro-card", role: "dialog", "aria-modal": "true", "aria-labelledby": "intro-title" });
  const wrap = el("div", { id: "intro", class: "intro" }, box);
  const close = () => { try { localStorage.setItem(INTRO_KEY, "1"); } catch { /* */ } wrap.remove(); document.removeEventListener("keydown", onKey); $("#help-btn")?.focus(); };
  const onKey = (e) => { if (e.key === "Escape") close(); };
  const render = () => {
    const [icon, ja, en, bodyJa, bodyEn] = INTRO_STEPS[i];
    const last = i === INTRO_STEPS.length - 1;
    box.replaceChildren(
      el("div", { class: "intro-step" }, L(`${i + 1} / ${INTRO_STEPS.length}`, `${i + 1} of ${INTRO_STEPS.length}`)),
      el("h2", { id: "intro-title" }, el("span", { class: "intro-icon", "aria-hidden": "true" }, icon), L(ja, en)),
      el("p", {}, L(bodyJa, bodyEn)),
      el("div", { class: "intro-lang" }, L("English is also available — ", "日本語でも使えます — "),
        el("button", { type: "button", class: "linklike", onclick: () => { setLang(state.lang === "ja" ? "en" : "ja"); render(); } }, L("English", "日本語に切り替える"))),
      el("div", { class: "intro-actions" },
        el("button", { type: "button", class: "intro-skip", onclick: close }, L("閉じる", "Skip")),
        i > 0 ? el("button", { type: "button", class: "intro-back", onclick: () => { i--; render(); } }, L("戻る", "Back")) : null,
        el("button", { type: "button", class: "intro-next", onclick: () => { if (last) close(); else { i++; render(); } } }, last ? L("はじめる", "Start") : L("次へ", "Next"))));
    // キーボード操作の人のために「次へ」に移る。指で操作する端末では画面が動かないよう、移さない
    if (!matchMedia("(hover: none)").matches) box.querySelector(".intro-next").focus({ preventScroll: true });
  };
  wrap.addEventListener("click", (e) => { if (e.target === wrap) close(); });
  document.addEventListener("keydown", onKey);
  document.body.append(wrap);
  render();
}
function maybeShowIntro() {
  let seen = false;
  try { seen = localStorage.getItem(INTRO_KEY) === "1"; } catch { seen = true; /* 保存できないときは毎回出さない */ }
  if (!seen && !location.hash) showIntro();
}

/* ---------- データ読み込み ---------- */
// アプリ版: 公開サイトから読む。電波がないときは前に読んだものを使う（state.offline で画面に知らせる）
const CACHE_PREFIX = "whm-cache:";
async function loadRemote(url) {
  try {
    const r = await fetch(`${DATA_BASE}${url}?t=${Date.now()}`, { cache: "no-store" });
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    const text = await r.text();
    const data = JSON.parse(text);
    try {
      localStorage.setItem(CACHE_PREFIX + url, text);
    } catch {
      // 端末の保存場所がいっぱいなら、ほかの国の分を消して入れ直す
      try {
        const keep = new Set(alertEntries().map((e) => `${CACHE_PREFIX}data/news/${e.a2}.json`));   // 登録した国の分は残す
        Object.keys(localStorage).filter((k) => k.startsWith(CACHE_PREFIX) && !k.endsWith("index.json") && !keep.has(k)).forEach((k) => localStorage.removeItem(k));
        localStorage.setItem(CACHE_PREFIX + url, text);
      } catch { /* 保存できなくても表示は続ける */ }
    }
    if (url.endsWith("index.json")) state.offline = false;
    return data;
  } catch (e) {
    let saved = null;
    try { saved = localStorage.getItem(CACHE_PREFIX + url); } catch { /* 保存できない環境 */ }
    if (!saved) throw e;
    if (url.endsWith("index.json")) state.offline = true;
    return JSON.parse(saved);
  }
}

async function loadJSON(url) {
  // ワクチンの目安（毎月作り直す）も公開サイトから読む
  if (NATIVE && (url.startsWith("data/news/") || url === "data/vaccines.json" || url === "data/anthems.json")) return loadRemote(url);
  // 収集データは毎日差し替わるので、GitHub Pages や途中のキャッシュに古い版（未作成時の404を含む）を返させない
  if (url.startsWith("data/")) url += `?t=${Date.now()}`;
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function init() {
  // 言語: 自分で選んだもの → リンクの ?lang= → ブラウザ（端末）の言語が日本語なら日本語。どれもなければ英語
  let savedLang = null;
  try { savedLang = localStorage.getItem(LANG_KEY); } catch { /* 保存できない環境 */ }
  const urlLang = new URLSearchParams(location.search).get("lang");
  if (urlLang === "ja" || urlLang === "en") state.lang = urlLang;
  else if (savedLang === "ja" || savedLang === "en") state.lang = savedLang;
  else if ((navigator.languages || [navigator.language || ""]).some((l) => /^ja\b/i.test(l))) state.lang = "ja";
  try {
    const saved = JSON.parse(localStorage.getItem(TYPES_KEY) || "null");
    const ok = Array.isArray(saved) ? saved.filter((k) => NEWS_TYPES.some((t) => t[0] === k)) : [];
    if (ok.length) state.types = new Set(ok);
  } catch { /* 保存できない環境 */ }
  document.querySelectorAll("#lang button").forEach((b) => { b.onclick = () => setLang(b.dataset.lang); });
  initLegendToggle();
  initFolding();
  { let fk = null; try { fk = localStorage.getItem(FONT_KEY); } catch { /* */ } setFontSize(fk || "l", false); }   // ふだんは「大」
  $("#font-size").onchange = (ev) => setFontSize(ev.target.value);
  $("#map-fold").onclick = () => setMapFolded(!document.body.classList.contains("map-folded"));
  { let mf = false; try { mf = localStorage.getItem(MAPFOLD_KEY) === "1"; } catch { /* */ } setMapFolded(mf, false); }
  $("#help-btn").onclick = () => showIntro();
  applyStaticText();
  buildRegionChips();
  initLayout();
  const [world, countries, index] = await Promise.all([
    loadJSON(WORLD_URL),
    loadJSON("data/countries.json"),
    loadJSON("data/news/index.json").catch(() => null),
  ]);
  state.countries = countries;
  for (const c of countries) {
    state.byA2.set(c.a2, c);
    state.byTopoId.set(c.id, c);
  }
  state.index = index;
  prefetchMyPlaces();   // アプリ版: 登録した国のニュースを先に取りに行く
  // 開いたときに登録内容を見張り役へ渡し直し（英語・日本語の名前など新しい項目を入れるため）、すぐに一度新着を確かめる
  if (alertRunner() && alertEntries().length) saveAlerts(alertEntries()).catch(() => {});
  showUpdated();
  fillCountryList();
  drawMap(world);
  initTranslation();
  fillDiseaseSelect();
  bindSearch();
  initNotificationTap();
  window.addEventListener("hashchange", () => {
    closeMissionCard();
    if (tour) endTour({ silent: true }); // ツアー中に国や地域を選んだらツアーを終えてそちらを表示する
    fromHash();
  });
  $("#tour-btn").onclick = () => {
    if (tour) return endTour();
    const ctx = contextTour();
    if (ctx) { toggleTourMenu(false); startTour(ctx.kind); } else toggleTourMenu();
  };
  $("#aqi-btn").onclick = () => { location.hash = state.aqiMode ? "" : "aqi"; };
  initMissions();
  document.querySelectorAll("#mode button").forEach((b) => {
    b.onclick = () => { location.hash = b.dataset.mode === "air" ? "air" : ""; };
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("#tour-menu").hidden) toggleTourMenu(false);
    else if (tour) endTour();
  });
  // メニューの外を押したら閉じる
  document.addEventListener("pointerdown", (e) => {
    if (!$("#tour-menu").hidden && !e.target.closest("#tour-menu, #tour-btn")) toggleTourMenu(false);
  });
  fromHash();
  maybeShowIntro();
}

function showUpdated() {
  $("#updated").textContent = state.index
    ? L(`最終更新: ${fmtDateTime(state.index.generated_at)}`, `Updated ${fmtDateTime(state.index.generated_at)}`)
    : L("まだ収集データがありません", "No data collected yet");
  if (state.offline) $("#updated").textContent += L("（電波がないため、前に読んだデータを表示）", " (offline: showing saved data)");
}

function fillCountryList() {
  const list = [...state.countries].sort((a, b) => cname(a).localeCompare(cname(b), state.lang));
  $("#country-list").replaceChildren(...list.map((c) => el("option", { value: cname(c) }, L(c.en, c.ja))));
}

// HTML に直接書いた文言（data-en 属性に英語を持たせている）を表示言語に合わせる
function applyStaticText() {
  document.documentElement.lang = state.lang;
  document.title = L("世界医療情報マップ", "World Health News Map");
  for (const n of document.querySelectorAll("[data-en]")) {
    n.dataset.ja ??= n.textContent;
    n.textContent = L(n.dataset.ja, n.dataset.en);
  }
  for (const [attr, key] of [["placeholder", "enPlaceholder"], ["aria-label", "enLabel"], ["title", "enTitle"]]) {
    for (const n of document.querySelectorAll(`[data-${key.replace(/[A-Z]/g, (m) => "-" + m.toLowerCase())}]`)) {
      const jaKey = "ja" + key.slice(2);
      n.dataset[jaKey] ??= n.getAttribute(attr) || "";
      n.setAttribute(attr, L(n.dataset[jaKey], n.dataset[key]));
    }
  }
  document.querySelectorAll("#lang button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.lang === state.lang)));
}

function setLang(lang) {
  if (lang === state.lang) return;
  state.lang = lang;
  try { localStorage.setItem(LANG_KEY, lang); } catch { /* 保存できない環境 */ }
  if (alertRunner() && alertEntries().length) saveAlerts(alertEntries()).catch(() => {});   // 通知の文言も切り替える
  applyStaticText();
  tourButtonLabel();
  syncMissionBtn();
  if (mis.open) openMissionCard(mis.open);
  syncFlatBtn();
  $(".legend").syncToggle?.();
  drawMyPlaces();
  setMapFolded(document.body.classList.contains("map-folded"), false);
  buildRegionChips();
  showUpdated();
  fillCountryList();
  recolor();
  syncControls();
  fillDiseaseSelect();
  initTranslation();
  if (state.mode === "air") showAirPanel();
  else if (tour) showTourCard();
  else if (state.selected) showCountry(state.selected);
  else if (state.disease) showDisease(state.disease);
  else if (state.aqiMode) showAqiOverview();
  else showOverview();
}

/* ---------- 地図（地球儀） ---------- */
let svg, path, paths, projection, sphere, graticule, baseScale, spinTimer;
const MIN_K = 0.8, MAX_K = 10;
let zoomK = 1;

function countryOf(feature) {
  return state.byTopoId.get(feature.id ?? "name:" + feature.properties.name);
}
function countOf(c) {
  if (!c) return 0;
  if (state.disease) return state.dz?.get(c.a2)?.get(state.disease) || 0;
  const info = state.index?.countries?.[c.a2];
  let n = state.types.has("health") ? info?.news || 0 : 0;
  for (const k of state.types) if (k !== "health") n += info?.cats?.[k] || 0;
  return n;
}

/* ---------- 病気ごとの分布（ニュース見出しの病名タグから集計） ---------- */
// 全記事を持つ環境（アーティファクト版）はそれで数える。ここでは null を返し、索引の値を使う
async function allCountryNews() { return null; }

async function ensureDiseaseCounts() {
  if (state.dz) return state.dz;
  const dz = new Map();
  const idx = state.index?.countries || {};
  const all = Object.values(idx).some((v) => v.diseases) ? null : await allCountryNews();
  for (const c of state.countries) {
    const m = new Map();
    if (idx[c.a2]?.diseases) {
      for (const [k, n] of Object.entries(idx[c.a2].diseases)) m.set(k, n);
    } else if (all?.[c.a2]) {
      for (const n of all[c.a2].news || []) for (const t of n.tags || []) m.set(t, (m.get(t) || 0) + 1);
    } else {
      for (const t of idx[c.a2]?.tags || []) m.set(t, 1); // 古い索引には上位5件の病名しかない
    }
    dz.set(c.a2, m);
  }
  state.dz = dz;
  return dz;
}

// 病名ごとの「報道のある国の数」と記事数（多い順）
function diseaseTotals() {
  const tot = new Map();
  for (const [, m] of state.dz || []) {
    for (const [k, n] of m) {
      const t = tot.get(k) || { countries: 0, articles: 0 };
      t.countries += 1; t.articles += n;
      tot.set(k, t);
    }
  }
  return [...tot].filter(([k]) => DISEASE_KEY.has(k)).sort((a, b) => b[1].countries - a[1].countries || b[1].articles - a[1].articles);
}

async function fillDiseaseSelect() {
  await ensureDiseaseCounts();
  const sel = $("#disease");
  sel.replaceChildren(el("option", { value: "" }, L("病気の分布を見る…", "Disease map…")),
    ...diseaseTotals().map(([k, t]) => el("option", { value: DISEASE_KEY.get(k) },
      L(`${k}（${t.countries}か国）`, `${dname(k)} (${per(t.countries, "", "country", "countries").trim()})`))));
  sel.value = state.disease ? DISEASE_KEY.get(state.disease) : "";
  sel.onchange = () => { location.hash = sel.value ? "d-" + sel.value : ""; };
  // 最初の画面は集計前に描いているので、「話題の病気」を入れて描き直す
  if (!tour && state.mode !== "air" && !state.selected && !state.disease && !state.aqiMode) showOverview();
}

function render() {
  sphere.attr("d", path);
  graticule.attr("d", path);
  paths.attr("d", path);
  if (tour) drawTour();
  placeAqiCities();
  drawMissions();
  drawMyPlaces();
  if (air.layer) {
    // 拡大・縮小で中くらいの空港を出し入れするときだけ点を作り直す
    if (air.band !== zoomK >= 2.2) { air.band = zoomK >= 2.2; drawAirDots(); } else drawAir();
  }
  placeCallout();
}

/* ---------- 国の吹き出し（選んだ国から出る。国内ツアーをここから始める） ---------- */
const calloutCenter = new Map();
let calloutDismissed = false;   // 地図を動かし始めたら吹き出しを消す（次に国を選ぶまで出さない）
// 地球儀・地図を動かし始めたら、国の吹き出し・公館カード・説明を消す
function hideMapCards() {
  calloutDismissed = true;
  $("#callout").hidden = true;
  closeMissionCard();
  closeCityCard();
  const tip = $("#tooltip");
  if (tip) tip.hidden = true;
}
// 3Dの街（試作）: ある都市だけボタンを出し、押したときに初めて city3d.js を読み込む
const CITY3D = [{ id: "tokyo", a2: "JP", ja: "東京", en: "Tokyo" }, { id: "paris", a2: "FR", ja: "パリ", en: "Paris" }, { id: "nairobi", a2: "KE", ja: "ナイロビ", en: "Nairobi" },
  { id: "beijing", a2: "CN", ja: "北京", en: "Beijing" }, { id: "bangkok", a2: "TH", ja: "バンコク", en: "Bangkok" }, { id: "delhi", a2: "IN", ja: "ニューデリー", en: "New Delhi" }, { id: "singapore", a2: "SG", ja: "シンガポール", en: "Singapore" },
  { id: "london", a2: "GB", ja: "ロンドン", en: "London" }, { id: "rome", a2: "IT", ja: "ローマ", en: "Rome" }, { id: "newyork", a2: "US", ja: "ニューヨーク", en: "New York", alt: ["Manhattan", "New York City"] }, { id: "saopaulo", a2: "BR", ja: "サンパウロ", en: "São Paulo" },
  { id: "dubai", a2: "AE", ja: "ドバイ", en: "Dubai" }, { id: "cairo", a2: "EG", ja: "カイロ", en: "Cairo" },
  { id: "seoul", a2: "KR", ja: "ソウル", en: "Seoul" }, { id: "shanghai", a2: "CN", ja: "上海", en: "Shanghai" }, { id: "hongkong", a2: "HK", ja: "香港", en: "Hong Kong" }, { id: "taipei", a2: "TW", ja: "台北", en: "Taipei" },
  { id: "jakarta", a2: "ID", ja: "ジャカルタ", en: "Jakarta" }, { id: "manila", a2: "PH", ja: "マニラ", en: "Manila" }, { id: "hanoi", a2: "VN", ja: "ハノイ", en: "Hanoi" }, { id: "kualalumpur", a2: "MY", ja: "クアラルンプール", en: "Kuala Lumpur" },
  { id: "sydney", a2: "AU", ja: "シドニー", en: "Sydney", alt: ["New South Wales"] }, { id: "istanbul", a2: "TR", ja: "イスタンブール", en: "Istanbul" }, { id: "moscow", a2: "RU", ja: "モスクワ", en: "Moscow" }, { id: "berlin", a2: "DE", ja: "ベルリン", en: "Berlin" },
  { id: "madrid", a2: "ES", ja: "マドリード", en: "Madrid" }, { id: "vienna", a2: "AT", ja: "ウィーン", en: "Vienna" }, { id: "athens", a2: "GR", ja: "アテネ", en: "Athens" }, { id: "washington", a2: "US", ja: "ワシントンD.C.", en: "Washington, D.C.", alt: ["D.C.", "Washington", "Washington DC"] },
  { id: "toronto", a2: "CA", ja: "トロント", en: "Toronto" }, { id: "mexicocity", a2: "MX", ja: "メキシコシティ", en: "Mexico City" }, { id: "buenosaires", a2: "AR", ja: "ブエノスアイレス", en: "Buenos Aires" }, { id: "capetown", a2: "ZA", ja: "ケープタウン", en: "Cape Town" }];
// 日本の大使館・総領事館などがあるほかの都市（1行に: id|国|日本語|英語|街の色の型|公館データの都市名）。scripts/city3d_list.py が書く
// CITY3D_WORLD:ここから
const CITY3D_WORLD = `
abudhabi|AE|アブダビ|Abu Dhabi|gulf|
kabul|AF|カーブル|Kabul|arid|
tirana|AL|ティラナ|Tirana|med|
yerevan|AM|イェレヴァン|Yerevan|tuff|
luanda|AO|ルアンダ|Luanda|africa|
canberra|AU|キャンベラ|Canberra|white|
cairns|AU|ケアンズ|Cairns|tropic|
perth|AU|パース|Perth|glass|City of Perth
brisbane|AU|ブリスベン|Brisbane|glass|
melbourne|AU|メルボルン|Melbourne|glass|
baku|AZ|バクー|Baku|sand|
sarajevo|BA|サラエヴォ|Sarajevo|redroof|
bridgetown|BB|ブリッジタウン|Bridgetown|carib|
dhaka|BD|ダッカ|Dhaka|southasia|
brussels|BE|ブリュッセル|Brussels|brick|
ouagadougou|BF|ワガドゥグー|Ouagadougou|earth|
sofia|BG|ソフィア|Sofia|central|
manama|BH|マナーマ|Manama|gulf|
cotonou|BJ|コトヌー|Cotonou|africa|
bandarseribegawan|BN|バンダルスリブガワン|Bandar Seri Begawan|tropic|
lapaz|BO|ラパス|La Paz|andes|
santacruz|BO|サンタクルス|Santa Cruz|latin|
brasilia|BR|ブラジリア|Brasília|white|
curitiba|BR|クリチバ|Curitiba|latin|
belem|BR|ベレン|Belém|latin|
manaus|BR|マナウス|Manaus|latin|
riodejaneiro|BR|リオデジャネイロ|Rio de Janeiro|latin|
recife|BR|レシフェ|Recife|latin|
gaborone|BW|ハボローネ|Gaborone|africa|
minsk|BY|ミンスク|Minsk|east|
belmopan|BZ|ベルモパン|Belmopan|carib|
ottawa|CA|オタワ|Ottawa|namerica|
calgary|CA|カルガリー|Calgary|namerica|
vancouver|CA|バンクーバー|Vancouver|glass|
montreal|CA|モントリオール|Montreal|namerica|
kinshasa|CD|キンシャサ|Kinshasa|africa|
bern|CH|ベルン|Bern|central|
geneva|CH|ジュネーブ|Geneva|central|
abidjan|CI|アビジャン|Abidjan|africa|
santiago|CL|サンティアゴ|Santiago|latin|
yaounde|CM|ヤウンデ|Yaoundé|africa|
dalian|CN|大連|Dalian|china|
guangzhou|CN|広州|Guangzhou|china|
shenyang|CN|瀋陽|Shenyang|china|
chongqing|CN|重慶|Chongqing|china|
qingdao|CN|青島|Qingdao|redroof|
bogota|CO|ボゴタ|Bogotá|andes|
sanjose|CR|サンホセ|San José|latin|
havana|CU|ハバナ|Havana|carib|
nicosia|CY|ニコシア|Nicosia|sand|
prague|CZ|プラハ|Prague|redroof|
dusseldorf|DE|デュッセルドルフ|Düsseldorf|central|
hamburg|DE|ハンブルク|Hamburg|brick|Hamburg-Mitte
frankfurt|DE|フランクフルト|Frankfurt|central|Frankfurt am Main
munich|DE|ミュンヘン|Munich|redroof|
djibouti|DJ|ジブチ|Djibouti|arid|
copenhagen|DK|コペンハーゲン|Copenhagen|nordic|
santodomingo|DO|サントドミンゴ|Santo Domingo|carib|
algiers|DZ|アルジェ|Algiers|whitemed|
quito|EC|キト|Quito|andes|
tallinn|EE|タリン|Tallinn|nordic|
asmara|ER|アスマラ|Asmara|sand|
barcelona|ES|バルセロナ|Barcelona|med|
laspalmas|ES|ラスパルマス|Las Palmas|whitemed|Las Palmas de Gran Canaria
addisababa|ET|アディスアベバ|Addis Ababa|africa|
helsinki|FI|ヘルシンキ|Helsinki|nordic|
suva|FJ|スバ|Suva|island|
kolonia|FM|コロニア（ポンペイ）|Kolonia (Pohnpei)|island|Kolonia
strasbourg|FR|ストラスブール|Strasbourg|redroof|
marseille|FR|マルセイユ|Marseille|med|
lyon|FR|リヨン|Lyon|med|
libreville|GA|リーブルヴィル|Libreville|africa|
edinburgh|GB|エディンバラ|Edinburgh|stone|City of Edinburgh
tbilisi|GE|トビリシ|Tbilisi|med|
accra|GH|アクラ|Accra|africa|
conakry|GN|コナクリ|Conakry|africa|
guatemalacity|GT|グアテマラシティ|Guatemala City|latin|
hagatna|GU|ハガッニャ（グアム）|Hagåtña (Guam)|island|Hagatna
tegucigalpa|HN|テグシガルパ|Tegucigalpa|latin|
zagreb|HR|ザグレブ|Zagreb|redroof|
portauprince|HT|ポルトープランス|Port-au-Prince|carib|
budapest|HU|ブダペスト|Budapest|central|Budapest District XII
surabaya|ID|スラバヤ|Surabaya|seasia|
denpasar|ID|デンパサール|Denpasar|seasia|
makassar|ID|マカッサル|Makassar|seasia|
medan|ID|メダン|Medan|seasia|
dublin|IE|ダブリン|Dublin|brick|
telaviv|IL|テルアビブ|Tel Aviv|whitemed|
kolkata|IN|コルカタ|Kolkata|southasia|
chennai|IN|チェンナイ|Chennai|southasia|
bengaluru|IN|ベンガルール|Bengaluru|southasia|
mumbai|IN|ムンバイ|Mumbai|southasia|
baghdad|IQ|バグダード|Baghdad|arid|
erbil|IQ|エルビル|Erbil|arid|
tehran|IR|テヘラン|Tehran|arid|
reykjavik|IS|レイキャヴィーク|Reykjavík|iceland|
milan|IT|ミラノ|Milan|med|
kingston|JM|キングストン|Kingston|carib|
amman|JO|アンマン|Amman|limestone|
bishkek|KG|ビシュケク|Bishkek|east|
phnompenh|KH|プノンペン|Phnom Penh|seasia|
tarawa|KI|タラワ|Tarawa|island|
jeju|KR|済州|Jeju|korea|Jeju Province
busan|KR|釜山|Busan|korea|
kuwaitcity|KW|クウェート市|Kuwait City|gulf|
astana|KZ|アスタナ|Astana|glass|Nur-Sultan
vientiane|LA|ヴィエンチャン|Vientiane|seasia|
beirut|LB|ベイルート|Beirut|limestone|
colombo|LK|コロンボ|Colombo|tropic|
vilnius|LT|ヴィルニュス|Vilnius|redroof|
luxembourg|LU|ルクセンブルク|Luxembourg|central|
riga|LV|リガ|Riga|nordic|
tripoli|LY|トリポリ|Tripoli|whitemed|
rabat|MA|ラバト|Rabat|whitemed|
chisinau|MD|キシナウ|Chisinau|east|
antananarivo|MG|アンタナナリボ|Antananarivo|highland|
majuro|MH|マジュロ|Majuro|island|
skopje|MK|スコピエ|Skopje|med|
bamako|ML|バマコ|Bamako|earth|
yangon|MM|ヤンゴン|Yangon|seasia|
ulaanbaatar|MN|ウランバートル|Ulaanbaatar|east|Ulan Bator
saipan|MP|サイパン|Saipan|island|
nouakchott|MR|ヌアクショット|Nouakchott|earth|
valletta|MT|バレッタ|Valletta|limestone|
portlouis|MU|ポートルイス|Port Louis|tropic|
male|MV|マレ|Male|island|
lilongwe|MW|リロングウェ|Lilongwe|africa|
leon|MX|レオン|León|latin|León de Los Aldama
kotakinabalu|MY|コタキナバル|Kota Kinabalu|tropic|
penang|MY|ジョージタウン（ペナン）|George Town (Penang)|seasia|George Town
maputo|MZ|マプト|Maputo|africa|
windhoek|NA|ウィントフック|Windhoek|africa|
noumea|NC|ヌメア|Nouméa|island|
abuja|NG|アブジャ|Abuja|africa|
managua|NI|マナグア|Managua|latin|
thehague|NL|ハーグ|The Hague|brick|
oslo|NO|オスロ|Oslo|nordic|
kathmandu|NP|カトマンズ|Kathmandu|nepal|
wellington|NZ|ウェリントン|Wellington|namerica|
auckland|NZ|オークランド|Auckland|glass|Auckland Region
christchurch|NZ|クライストチャーチ|Christchurch|white|
muscat|OM|マスカット|Muscat|whitemed|
panama|PA|パナマシティ|Panama City|glass|Panamá
lima|PE|リマ|Lima|andes|
portmoresby|PG|ポートモレスビー|Port Moresby|island|
cebu|PH|セブ|Cebu|seasia|Cebu City
davao|PH|ダバオ|Davao|seasia|Davao City
islamabad|PK|イスラマバード|Islamabad|southasia|
karachi|PK|カラチ|Karachi|southasia|
warsaw|PL|ワルシャワ|Warsaw|central|
lisbon|PT|リスボン|Lisbon|med|
koror|PW|コロール|Koror|island|
asuncion|PY|アスンシオン|Asunción|latin|
encarnacion|PY|エンカルナシオン|Encarnación|latin|
doha|QA|ドーハ|Doha|gulf|
bucharest|RO|ブカレスト|Bucharest|central|
belgrade|RS|ベオグラード|Belgrade|redroof|
vladivostok|RU|ウラジオストク|Vladivostok|east|
saintpetersburg|RU|サンクトペテルブルク|Saint Petersburg|piter|
khabarovsk|RU|ハバロフスク|Khabarovsk|east|
yuzhnosakhalinsk|RU|ユジノサハリンスク|Yuzhno-Sakhalinsk|east|
kigali|RW|キガリ|Kigali|africa|
riyadh|SA|リヤド|Riyadh|gulf|
jeddah|SA|ジッダ|Jeddah|sand|
honiara|SB|ホニアラ|Honiara|island|
victoria|SC|ヴィクトリア|Victoria|island|
khartoum|SD|ハルツーム|Khartoum|arid|
stockholm|SE|ストックホルム|Stockholm|nordic|
ljubljana|SI|リュブリャナ|Ljubljana|redroof|
bratislava|SK|ブラチスラヴァ|Bratislava|redroof|
dakar|SN|ダカール|Dakar|africa|
juba|SS|ジュバ|Juba|earth|
sansalvador|SV|サンサルバドル|San Salvador|latin|
chiangmai|TH|チェンマイ|Chiang Mai|seasia|Mueang Chiang Mai
dushanbe|TJ|ドゥシャンベ|Dushanbe|east|
dili|TL|ディリ|Dili|seasia|
ashgabat|TM|アシガバート|Ashgabat|marble|
tunis|TN|チュニス|Tunis|whitemed|
nukualofa|TO|ヌクアロファ|Nuku‘alofa|island|
ankara|TR|アンカラ|Ankara|med|
portofspain|TT|ポートオブスペイン|Port of Spain|carib|
daressalaam|TZ|ダルエスサラーム|Dar es Salaam|africa|
kyiv|UA|キーウ|Kyiv|central|
kampala|UG|カンパラ|Kampala|africa|
atlanta|US|アトランタ|Atlanta|namerica|
anchorage|US|アンカレジ|Anchorage|namerica|
sanfrancisco|US|サンフランシスコ|San Francisco|namerica|
seattle|US|シアトル|Seattle|namerica|
chicago|US|シカゴ|Chicago|namerica|
detroit|US|デトロイト|Detroit|namerica|
denver|US|デンバー|Denver|namerica|
nashville|US|ナッシュビル|Nashville|namerica|
houston|US|ヒューストン|Houston|glass|
honolulu|US|ホノルル|Honolulu|tropic|
boston|US|ボストン|Boston|namerica|
portland|US|ポートランド|Portland|namerica|Oregon
miami|US|マイアミ|Miami|glass|
losangeles|US|ロサンゼルス|Los Angeles|namerica|
montevideo|UY|モンテビデオ|Montevideo|latin|
tashkent|UZ|タシュケント|Tashkent|east|
caracas|VE|カラカス|Caracas|latin|
danang|VN|ダナン|Da Nang|seasia|
hochiminh|VN|ホーチミン|Ho Chi Minh City|seasia|
portvila|VU|ポートビラ|Port-Vila|island|
apia|WS|アピア|Apia|island|
pristina|XK|プリシュティナ|Pristina|redroof|
sanaa|YE|サヌア|Sanaa|earth|
pretoria|ZA|プレトリア|Pretoria|africa|
lusaka|ZM|ルサカ|Lusaka|africa|
harare|ZW|ハラレ|Harare|africa|
niamey|NE|ニアメ|Niamey|earth|
portoalegre|BR|ポルトアレグレ|Porto Alegre|latin|
siemreap|KH|シェムリアップ|Siem Reap|seasia|
ramallah|PS|ラマッラ|Ramallah|limestone|
kaohsiung|TW|高雄|Kaohsiung|korea|
`;
// CITY3D_WORLD:ここまで
for (const line of CITY3D_WORLD.trim().split("\n").filter(Boolean)) {
  const [id, a2, ja, en, look, key] = line.split("|");
  CITY3D.push({ id, a2, ja, en, look, alt: key ? [key] : [] });
}
let city3dLoad = null;
function city3dButton(match, all = false) {   // all: 国のカード。都市が2つ以上あれば数も出す（開いた画面の一覧で選べる）
  const c = ARTIFACT ? null : CITY3D.find(match);
  if (!c) return null;
  const n = all ? CITY3D.filter(match).length : 1, more = n > 1 ? n : 0;
  const b = el("button", { type: "button", class: "callout-tour quiet", onclick: async () => {
    b.disabled = true;
    try {
      city3dLoad ||= new Promise((ok, ng) => document.head.append(el("script", { src: "city3d.js?v=20261231i", onload: ok, onerror: ng })));
      await city3dLoad;
      window.City3D.open(c.id, { lang: state.lang, cities: CITY3D, country: (a2) => state.byA2.get(a2) });
    } catch (e) {
      console.error(e); city3dLoad = null;
      b.textContent = L("読み込めませんでした。もう一度押してください", "Couldn't load. Tap to try again");
    }
    b.disabled = false;
  } }, more ? L(`🏙 ${c.ja}など${more}都市を3Dで見る`, `🏙 ${c.en} & ${more - 1} more in 3D`) : L(`🏙 ${c.ja}を3Dで見る`, `🏙 ${c.en} in 3D`));
  return b;
}

function fillCallout() {
  calloutDismissed = false;
  const box = $("#callout");
  const c = state.selected && state.byA2.get(state.selected);
  if (!c) { box.hidden = true; return; }
  const info = state.index?.countries?.[c.a2];
  box.replaceChildren(...[
    el("button", { type: "button", class: "callout-close", "aria-label": L("閉じる", "Close"), onclick: () => { location.hash = ""; } }, "×"),
    el("strong", {}, cname(c)),
    el("div", { class: "muted" }, L(`記事 ${countOf(c)} 件・動画 ${info?.videos || 0} 本`,
      `${per(countOf(c), "", "article", "articles").trim()} · ${per(info?.videos || 0, "", "video", "videos").trim()}`)),
    NO_DOMESTIC_TOUR.has(c.a2) ? null : el("button", { type: "button", class: "callout-tour", onclick: () => startTour(c.a2) },
      L("🧭 国内ツアーを始める", "🧭 Start a tour of this country")),
    el("button", { type: "button", class: "callout-tour quiet", onclick: () => goToCountryAirport(c.a2) }, L("✈ ここへ行く", "✈ Go here")),
    city3dButton((x) => x.a2 === c.a2, true),
    anthemButton(c.a2, { compact: true }),
    // アプリ版: このカードから通知の登録（国・都市）ができる
    alertButton(c.a2, { compact: true }),
    // スマホではニュースが地図の下にあるので、そこまで送るボタンを出す
    narrow() ? el("button", { type: "button", class: "callout-news", onclick: () => $("#panel").scrollIntoView({ behavior: "smooth", block: "start" }) },
      L("📰 ニュースと動画を見る ↓", "📰 Read the news & videos ↓")) : null].filter(Boolean));
  placeCallout();
}

function placeCallout() {
  const box = $("#callout");
  const a2 = state.selected;
  if (!a2 || calloutDismissed || tour || state.mode === "air" || !box.childElementCount) { box.hidden = true; return; }
  if (!calloutCenter.has(a2)) calloutCenter.set(a2, mainCenter(a2));
  const center = calloutCenter.get(a2);
  if (!center || !onFront(center, 0.1)) { box.hidden = true; return; }
  // 公館や都市のカードを開いているあいだは国のカードを隠す（同じ右端に重なるため）
  if (mis.open || aqiOpen) { box.hidden = true; return; }
  box.hidden = false;
  placeSideCard(box, center);
}

// 地図の形: 地球儀（正射図法）か横長（Natural Earth 図法）。横長でも rotate() は地球儀と同じ [-経度, -緯度] で扱えるようにし、
// 経度は回転、緯度は中心の位置（center）で動かす（上下に傾けると形がゆがむため）
const FLAT_KEY = "whm-flat";
let flatMap = false;
try { flatMap = localStorage.getItem(FLAT_KEY) === "1"; } catch { /* 保存できない環境 */ }
function makeProjection(flat) {
  if (!flat) return d3.geoOrthographic();
  const p = d3.geoNaturalEarth1();
  const rawRotate = p.rotate, rawCenter = p.center;
  // 横長の地図: 拡大していないときは上下に動かさない（赤道が真ん中）。拡大したときは倍率に応じて上下にも動ける
  let lat = 0;
  p.rotate = function (r) {
    if (!arguments.length) return [rawRotate()[0], -lat, 0];
    const lim = Math.max(0, (1 - 1 / Math.max(zoomK, 1)) * 75);
    lat = Math.max(-lim, Math.min(lim, -(r[1] || 0)));
    rawRotate([r[0], 0, 0]);
    rawCenter([0, lat]);
    return p;
  };
  return p;
}
// 地図の表に見えている点か（横長はいつも見えている）
const onFront = (pt, margin = 0.02) => {
  if (flatMap) return true;
  const [lon, lat] = projection.rotate();
  return d3.geoDistance(pt, [-lon, -lat]) < Math.PI / 2 - margin;
};
function fitProjection() {
  const { width, height } = svg.node().getBoundingClientRect();
  svg.attr("viewBox", `0 0 ${width} ${height}`);
  const rot = projection.rotate();
  projection.rotate([0, 0, 0]).fitExtent([[12, 12], [width - 12, height - 12]], { type: "Sphere" });
  baseScale = projection.scale();
  projection.scale(baseScale * zoomK).rotate(rot);
}
// 地球儀と横長を切り替える（向きと倍率はそのまま）
function setFlat(flat) {
  flatMap = flat;
  try { localStorage.setItem(FLAT_KEY, flat ? "1" : "0"); } catch { /* 保存できない環境 */ }
  stopSpin();
  svg.interrupt();
  const rot = projection.rotate();
  projection = makeProjection(flat).rotate(rot);
  path.projection(projection);
  fitProjection();
  document.body.classList.toggle("flat-map", flat);
  syncFlatBtn();
  render();
}
function syncFlatBtn() {
  const b = $("#flat-btn");
  if (!b) return;
  b.textContent = flatMap ? "🌐" : "🗺";
  const label = flatMap ? L("地球儀にする", "Show as globe") : L("横長の地図にする", "Show flat map");
  b.title = label;
  b.setAttribute("aria-label", label);
  // 上の操作部分にも文字付きのボタンを置く（地図の左の小さな印だけでは気づきにくいため）
  const chip = $("#flat-chip");
  if (chip) { chip.textContent = flatMap ? L("🌐 地球儀にする", "🌐 Globe") : L("🗺 横長の地図", "🗺 Flat map"); chip.setAttribute("aria-pressed", String(flatMap)); }
}

function drawMap(world) {
  const features = topojson.feature(world, world.objects.countries).features;
  svg = d3.select("#map");
  const { width, height } = svg.node().getBoundingClientRect();
  svg.attr("viewBox", `0 0 ${width} ${height}`);
  // 正射図法で地球儀として描く（横長を選んでいれば Natural Earth 図法）。初期表示は日本を含むアジア側
  projection = makeProjection(flatMap).rotate([0, 0, 0]).fitExtent([[12, 12], [width - 12, height - 12]], { type: "Sphere" });
  baseScale = projection.scale();
  projection.rotate([-120, flatMap ? 0 : -15]);
  document.body.classList.toggle("flat-map", flatMap);
  path = d3.geoPath(projection);

  sphere = svg.append("path").datum({ type: "Sphere" }).attr("class", "sphere");
  graticule = svg.append("path").datum(d3.geoGraticule10()).attr("class", "graticule");


  const tip = $("#tooltip");
  paths = svg.append("g").selectAll("path").data(features).join("path")
    .attr("class", (f) => "country" + (countryOf(f) ? "" : " no-data"))
    .on("mousemove", (ev, f) => {
      if (state.mode === "air") return;   // 空港・路線タブでは空港の名前を出す
      if (matchMedia("(hover: none)").matches) return;   // 指で触る画面では出さない（吹き出しと重なる）
      const c = countryOf(f);
      const info = c && state.index?.countries?.[c.a2];
      tip.replaceChildren(
        el("strong", {}, c ? cname(c) : f.properties.name),
        !c ? L("データなし", "No data")
          : state.aqiMode ? aqiText(c)
          : state.disease ? L(`${state.disease}の記事 ${countOf(c)} 件`, `${dname(state.disease)}: ${per(countOf(c), "", "article", "articles").trim()}`)
          : L(`記事 ${countOf(c)} 件・動画 ${info?.videos || 0} 本`,
              `${per(countOf(c), "", "article", "articles").trim()} · ${per(info?.videos || 0, "", "video", "videos").trim()}`),
        !state.disease && info?.tags?.length ? el("div", { class: "muted" }, info.tags.map(dname).join(L("・", ", "))) : null,
      );
      const box = svg.node().parentNode.getBoundingClientRect();
      tip.style.left = Math.min(ev.clientX - box.left + 14, box.width - 200) + "px";
      tip.style.top = ev.clientY - box.top + 14 + "px";
      tip.hidden = false;
    })
    .on("mouseleave", () => (tip.hidden = true))
    .on("click", (ev, f) => {
      const c = countryOf(f);
      if (!c || state.mode === "air") return;
      // 同じ国をもう一度押したとき（公館や都市のカードを開いていた後など）は、URL が変わらないので自分でカードを出し直す
      if (location.hash.slice(1) === c.a2) { closeMissionCard(); closeCityCard(); calloutDismissed = false; placeCallout(); return; }
      location.hash = c.a2;
    });
  recolor();
  render();

  // ドラッグで回転（拡大しているほどゆっくり回る）
  let dragMoved = false;
  svg.call(d3.drag()
    .filter((ev) => !ev.button && !(ev.touches && ev.touches.length > 1))
    .clickDistance(4)
    .on("start", () => { stopSpin(); svg.interrupt(); tip.hidden = true; svg.classed("dragging", true); dragMoved = false; })
    .on("drag", (ev) => {
      if (!dragMoved) { dragMoved = true; hideMapCards(); }   // 動かし始めた瞬間にカードを消す（押しただけでは消さない）
      const k = 75 / projection.scale();
      const [lon, lat] = projection.rotate();
      // 横長の地図は、拡大していないときは上下に動かない（projection の rotate が倍率に応じて上下の幅を決める）
      projection.rotate([lon + ev.dx * k, flatMap && zoomK <= 1 ? 0 : Math.max(-85, Math.min(85, lat - ev.dy * k))]);
      render();
    })
    .on("end", () => svg.classed("dragging", false)));

  // ホイールで拡大縮小
  svg.on("wheel", (ev) => {
    ev.preventDefault();
    stopSpin();
    hideMapCards();
    setZoom(zoomK * Math.pow(2, -ev.deltaY * (ev.deltaMode ? 0.05 : 0.002)));
  }, { passive: false });

  // スマホ: 2本指でつまんで拡大・縮小（1本指のドラッグは回転）
  // 指は1本ずつ置かれるので、1本目で回転（d3.drag）が始まっている。地図の枠で先に（capture で）受け取り、
  // 2本指の動きは回転の処理に渡さないで拡大・縮小にする
  let pinch = null;
  const wrap = svg.node().parentNode;
  const gap = (t) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  wrap.addEventListener("touchstart", (ev) => {
    if (ev.touches.length !== 2 || !svg.node().contains(ev.target)) return;
    stopSpin();
    svg.interrupt();
    pinch = { d: gap(ev.touches) || 1, k: zoomK };
    hideMapCards();
  }, { capture: true, passive: true });
  wrap.addEventListener("touchmove", (ev) => {
    if (!pinch || ev.touches.length < 2) return;
    ev.preventDefault();
    ev.stopPropagation();
    setZoom(pinch.k * gap(ev.touches) / pinch.d);
  }, { capture: true, passive: false });
  const endPinch = (ev) => { if (ev.touches.length < 2) pinch = null; };
  wrap.addEventListener("touchend", endPinch, { capture: true, passive: true });
  wrap.addEventListener("touchcancel", endPinch, { capture: true, passive: true });

  $("#flat-btn").onclick = () => setFlat(!flatMap);
  $("#flat-chip").onclick = () => setFlat(!flatMap);
  syncFlatBtn();
  $("#zoom-in").onclick = () => animateTo(null, zoomK * 1.6);
  $("#zoom-out").onclick = () => animateTo(null, zoomK / 1.6);
  $("#zoom-reset").onclick = () => animateTo(null, 1);
  startSpin();
}

// 色の段階は記事数の分位で決める（データ量に合わせて自動調整）。病気の表示中は別の色で塗る
function recolor() {
  if (state.mode === "air") { paths.attr("fill", "var(--land-empty)").attr("fill-opacity", null); drawAqiCities(); return; }
  if (state.aqiMode) {
    const med = aqiMedians();
    paths.attr("fill", (f) => { const c = countryOf(f); const v = med?.get(c?.a2) ?? aqiOf(c)?.aqi; return v != null ? aqiLevel(v).color : "var(--land-empty)"; })
      .attr("fill-opacity", med ? 0.55 : null);
    drawAqiCities();
    $("#legend-title").textContent = med ? L("主な都市の空気の質（米国AQI）", "Air quality in major cities (US AQI)")
      : L("首都の空気の質（米国AQI）", "Air quality in the capital (US AQI)");
    $("#legend-scale").replaceChildren(...AQI_LEVELS.map((l) => el("span", { style: `background:${l.color}`, title: L(l.ja, l.en) })));
    legendEnds(L("良い", "Good"), L("危険", "Hazardous"));
    return;
  }
  paths.attr("fill-opacity", null);
  drawAqiCities();
  legendEnds(L("少", "Fewer"), L("多", "More"));
  const scale = state.disease ? DZ : HEAT;
  const counts = state.countries.map(countOf).filter((n) => n > 0).sort(d3.ascending);
  const thresholds = [0.2, 0.4, 0.6, 0.8].map((q) => d3.quantile(counts, q) || 0);
  paths.attr("fill", (f) => {
    const n = countOf(countryOf(f));
    return n > 0 ? `var(${scale[d3.bisectRight(thresholds, n - 0.5)]})` : "var(--land-empty)";
  });
  $("#legend-title").textContent = state.disease
    ? L(`「${state.disease}」の報道件数`, `News mentioning ${dname(state.disease)}`)
    : L("直近の記事数", "Recent articles");
  $("#legend-scale").replaceChildren(...scale.map((v) => el("span", { style: `background:var(${v})` })));
}

// 凡例の両端の文字（ふだんは記事数の「少・多」、空気の質のときは「良い・危険」）
function legendEnds(lo, hi) {
  const [a, b] = document.querySelectorAll(".legend-labels span");
  if (a) a.textContent = lo;
  if (b) b.textContent = hi;
}

function setZoom(k) {
  zoomK = Math.max(MIN_K, Math.min(MAX_K, k));
  projection.scale(baseScale * zoomK);
  if (flatMap) projection.rotate(projection.rotate());   // 横長: 倍率に合わせて上下の動ける幅を直す（縮小すると赤道に戻る）
  render();
}

// 何も選んでいないときは地球儀をゆっくり自転させる（操作すると止まる）
function startSpin() {
  stopSpin();
  if (flatMap) return;   // 横長の地図は回さない
  spinTimer = d3.timer(() => {
    const [lon, lat] = projection.rotate();
    projection.rotate([lon + 0.08, lat]);
    render();
  });
}
function stopSpin() {
  spinTimer?.stop();
  spinTimer = null;
}

// 指定した地点が正面に来るよう回転し、倍率 k まで拡大する
function animateTo(center, k, onEnd) {
  stopSpin();
  const r0 = projection.rotate();
  const r1 = center ? [-center[0], -center[1], 0] : r0;
  // 経度は近い方向へ回す
  r1[0] = r0[0] + ((((r1[0] - r0[0]) % 360) + 540) % 360) - 180;
  const iRot = d3.interpolate(r0, r1);
  const iK = d3.interpolate(zoomK, Math.max(MIN_K, Math.min(MAX_K, k)));
  svg.transition().duration(900).tween("globe", () => (t) => {
    projection.rotate(iRot(t));
    setZoom(iK(t));
  }).on("end", onEnd || null);
}

function zoomToCountry(a2) {
  const feats = paths.filter((f) => countryOf(f)?.a2 === a2).data();
  if (!feats.length) return;
  const fc = { type: "FeatureCollection", features: feats };
  // 国の広さ（立体角）から倍率を決める。ロシアなど大きな国は拡大しすぎない
  const radius = Math.sqrt(d3.geoArea(fc) / Math.PI);
  animateTo(d3.geoCentroid(fc), Math.min(4, Math.max(1.2, 0.35 / radius)));
}

// 病気の分布を開いたら、報道の最も多い国が正面に来るよう回す（全体が見える倍率のまま）
function focusDisease() {
  const top = state.countries.map((c) => ({ c, n: countOf(c) })).filter((x) => x.n > 0).sort((a, b) => b.n - a.n)[0];
  const feats = top ? paths.filter((f) => countryOf(f) === top.c).data() : [];
  if (feats.length) animateTo(d3.geoCentroid({ type: "FeatureCollection", features: feats }), 1);
  else zoomToRegion("all");
}

function zoomToRegion(region) {
  if (region === "all") {
    animateTo(null, 1, startSpin);
    return;
  }
  // 遠隔の海外領土で中心がずれないよう、南極と小さな地域は除く
  const feats = paths.filter((f) => {
    const c = countryOf(f);
    return c?.region === region && c.a2 !== "AQ" && d3.geoArea(f) > 0.0005;
  }).data();
  if (feats.length) animateTo(d3.geoCentroid({ type: "FeatureCollection", features: feats }), 1.7);
}

function highlight() {
  paths
    .classed("selected", (f) => countryOf(f)?.a2 === state.selected)
    .classed("dim", (f) => state.region !== "all" && countryOf(f)?.region !== state.region);
}

/* ---------- 操作 ---------- */
// ニュースの種類を選ぶボタン（押すたびに入れたり外したり。最後の1つは外せない）
// ニュースフィードの中に置く（国の画面・世界全体の画面）
function typeChips() {
  return el("div", { class: "chips types", role: "group", "aria-label": L("ニュースの種類", "News types") },
    el("span", { class: "types-label" }, L("ニュースの種類:", "News types:")), ...NEWS_TYPES.map(([k]) =>
      el("button", { type: "button", class: "chip type" + (k === "health" ? " health" : ""), "aria-pressed": String(state.types.has(k)),
        onclick: () => toggleType(k) }, typeName(k))));
}

function toggleType(k) {
  if (state.types.has(k)) {
    if (state.types.size === 1) return;
    state.types.delete(k);
  } else {
    state.types.add(k);
  }
  try { localStorage.setItem(TYPES_KEY, JSON.stringify([...state.types])); } catch { /* 保存できない環境 */ }
  recolor();
  if (tour || state.mode === "air") return;   // ツアーは医療ニュースで巡る
  if (state.selected) showCountry(state.selected);
  else if (!state.disease) showOverview();
}

// 国の記事のうち、選んだ種類のもの（新しい順）
function typedNews(data) {
  const items = [...(state.types.has("health") ? data.news || [] : []),
    ...(data.other || []).filter((n) => n.cats?.some((k) => state.types.has(k)))];
  return items.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
}

function buildRegionChips() {
  $("#regions").replaceChildren(...REGIONS.map(([id, name]) =>
    el("button", { class: "chip", role: "tab", "data-region": id, "aria-selected": String(id === state.region && !state.disease),
      onclick: () => { location.hash = id === "all" ? "" : "region=" + id; } }, rname(id))));
}

function bindSearch() {
  const input = $("#search");
  const go = () => {
    const q = input.value.trim().toLowerCase();
    if (!q) return;
    const c = state.countries.find((x) => x.ja === input.value.trim() || x.en === input.value.trim())
      || state.countries.find((x) => [x.ja, x.en, x.a2, x.a3, ...x.aliases_ja, ...x.aliases_en].some((n) => n.toLowerCase() === q))
      || state.countries.find((x) => x.ja.includes(q) || x.en.toLowerCase().includes(q));
    if (c) { location.hash = c.a2; input.blur(); }
  };
  input.addEventListener("change", go);
  input.addEventListener("keydown", (e) => e.key === "Enter" && go());
}

async function fromHash() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h === "air" || h.startsWith("air-")) return enterAirMode(h.slice(4));
  if (state.mode === "air") exitAirMode();
  if (h === "aqi") {
    if (!state.aqiData) $("#panel").replaceChildren(el("p", { class: "muted" }, L("空気の質のデータを読み込んでいます…", "Loading air-quality data…")));
    await ensureAqi();
    state.aqiMode = true;
    state.disease = null;
    state.selected = null;
    state.region = "all";
    syncControls();
    recolor();
    stopSpin();   // 見ている場所・倍率はそのまま（ズームアウトしない）
    showAqiOverview();
    return;
  }
  // 国を開いたときは空気の質の表示を続け、それ以外に移ったら解除する
  if (!state.byA2.has(h) && state.aqiMode) { state.aqiMode = false; recolor(); }
  if (h.startsWith("d-") && DISEASE_BY_KEY.has(h.slice(2))) {
    await ensureDiseaseCounts();
    state.disease = DISEASE_BY_KEY.get(h.slice(2));
    state.selected = null;
    state.region = "all";
    syncControls();
    recolor();
    focusDisease();
    showDisease(state.disease);
    return;
  }
  // 国を開いたときは病気の表示を続け、それ以外（世界全体・地域）に戻ったら解除する
  if (!state.byA2.has(h) && state.disease) { state.disease = null; recolor(); }
  if (h.startsWith("region=")) {
    state.region = h.slice(7);
    state.selected = null;
  } else if (state.byA2.has(h)) {
    state.selected = h;
    state.region = "all";
  } else {
    state.selected = null;
    state.region = "all";
  }
  syncControls();
  if (state.selected) {
    zoomToCountry(state.selected);
    showCountry(state.selected);
  } else {
    zoomToRegion(state.region);
    showOverview();
  }
}

function syncControls() {
  document.querySelectorAll("#regions .chip").forEach((b) => b.setAttribute("aria-selected", String(!state.disease && b.dataset.region === state.region)));
  highlight();
  $("#search").value = state.selected ? cname(state.byA2.get(state.selected)) : "";
  $("#disease").value = state.disease ? DISEASE_KEY.get(state.disease) : "";
  $("#aqi-btn")?.setAttribute("aria-pressed", String(state.aqiMode));
  tourButtonLabel();
}

/* ---------- 空港・路線タブ（世界の空港を地図に描き、2つ選ぶと航路を出す） ---------- */
// URL は #air（空港の一覧）、#air-NRT-NBO（成田→ナイロビ）。アーティファクト版でも使えるよう「=」は使わない
const air = { list: null, byIata: new Map(), from: null, to: null, layer: null, timer: null, t: 0, dep: "", ret: "" };
const AIR_SPEED = 820;   // 巡航のおおよその速さ（km/時）。所要時間の目安に使う

async function loadAirList() {
  if (air.list) return air.list;
  const data = await loadJSON("data/airports-all.json");
  air.list = data.airports.map(([iata, en, ja, city, a2, lat, lon, size]) => ({ iata, en, ja, city, a2, lat, lon, size, center: [lon, lat] }));
  for (const a of air.list) air.byIata.set(a.iata, a);
  return air.list;
}

const airLabel = (a) => `${a.iata} ${airportName(a)}${a.city ? L(`（${a.city}）`, ` (${a.city})`) : ""}`;

async function enterAirMode(codes = "") {
  state.mode = "air";
  document.body.classList.add("air-mode");
  syncModeTabs();
  stopSpin();
  state.selected = null;
  state.disease = null;
  highlight();
  recolor();
  $("#callout").hidden = true;
  $("#panel").replaceChildren(el("p", { class: "muted" }, L("空港を読み込んでいます…", "Loading airports…")));
  try { await loadAirList(); } catch (e) {
    $("#panel").replaceChildren(el("p", { class: "notice" }, L("空港の一覧を読み込めませんでした。", "Could not load the airport list."), el("br"), String(e)));
    return;
  }
  if (state.mode !== "air") return;
  const [f, t] = codes.toUpperCase().split("-");
  air.from = air.byIata.get(f) || null;
  air.to = air.byIata.get(t) || null;
  if (!air.layer) {
    air.layer = svg.append("g").attr("class", "air-layer");
    air.routePath = air.layer.append("path").attr("class", "air-route");
    air.dots = air.layer.append("g").attr("class", "air-dots");
    air.ring = air.layer.append("circle").attr("class", "air-hover").attr("r", 9).attr("display", "none");
    air.plane = air.layer.append("g").attr("class", "air-plane");
    // 地図の上でいちばん近い空港を選ぶ（ドラッグで回したときは選ばない）
    svg.on("pointermove.air", (ev) => { if (state.mode === "air" && ev.buttons === 0) hoverAirport(nearestAirport(ev), ev); })
      .on("pointerleave.air", () => { if (state.mode === "air") hoverAirport(null); })
      .on("click.air", (ev) => {
        if (state.mode !== "air") return;
        const a = nearestAirport(ev);
        if (a) { hoverAirport(null); pickAirport(a); }
      });
    air.plane.append("g").html(VEHICLE_ART.plane.body);
  }
  drawAirDots();
  showAirPanel();
  focusAirRoute();
}

function exitAirMode() {
  state.mode = "news";
  document.body.classList.remove("air-mode");
  syncModeTabs();
  air.timer?.stop();
  air.timer = null;
  air.layer?.remove();
  air.layer = null;
  svg.on(".air", null).classed("air-pointer", false);
  $("#tooltip").hidden = true;
  recolor();
}

function syncModeTabs() {
  document.querySelectorAll("#mode button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.mode === state.mode)));
}

// 空港の点（中くらいの空港は拡大したときだけ描く）
function drawAirDots() {
  const shown = air.list.filter((a) => a.size === 2 || zoomK >= 2.2 || a === air.from || a === air.to);
  air.shown = shown;
  air.dots.selectAll("circle").data(shown, (a) => a.iata).join("circle");
  drawAir();
}

// 点が小さくても選びやすいよう、指やマウスの近くにある空港を探す（マウスは18px、指は28px以内）
const AIR_HIT = { mouse: 18, touch: 28 };
function nearestAirport(ev) {
  const [x, y] = d3.pointer(ev, svg.node());
  const limit = ev.pointerType === "touch" ? AIR_HIT.touch : AIR_HIT.mouse;
  let best = null, bestD = limit * limit;
  for (const a of air.shown || []) {
    if (!a.vis) continue;
    const d = (a.sx - x) ** 2 + (a.sy - y) ** 2;
    if (d < bestD) { bestD = d; best = a; }
  }
  return best;
}

function hoverAirport(a, ev) {
  const tip = $("#tooltip");
  air.hover = a;
  svg.classed("air-pointer", !!a);
  air.ring.attr("display", a ? null : "none");
  if (a) air.ring.attr("transform", `translate(${a.sx},${a.sy})`);
  if (!a) { tip.hidden = true; return; }
  tip.replaceChildren(el("strong", {}, `${a.iata} ${airportName(a)}`),
    el("div", { class: "muted" }, [a.city, cname(state.byA2.get(a.a2))].filter(Boolean).join(L("・", ", "))));
  const box = svg.node().parentNode.getBoundingClientRect();
  tip.style.left = Math.min(ev.clientX - box.left + 14, box.width - 200) + "px";
  tip.style.top = ev.clientY - box.top + 14 + "px";
  tip.hidden = false;
}

function drawAir() {
  if (!air.layer) return;
  const facing = (pt) => onFront(pt, 0.02);
  const r = Math.max(2, Math.min(4, zoomK * 1.3));
  // 画面上の位置を覚えておく（近くの空港を探すのに使う）
  for (const a of air.shown || []) {
    a.vis = facing(a.center);
    [a.sx, a.sy] = projection(a.center);
  }
  if (air.hover?.vis) air.ring.attr("transform", `translate(${air.hover.sx},${air.hover.sy})`);
  else air.ring.attr("display", "none");
  air.dots.selectAll("circle")
    .attr("class", (a) => "air-dot" + (a.size === 2 ? " large" : "") + (a === air.from ? " from" : "") + (a === air.to ? " to" : ""))
    .attr("r", (a) => (a === air.from || a === air.to ? r + 3 : a.size === 2 ? r + 1 : r))
    .attr("display", (a) => (a.vis ? null : "none"))
    .attr("transform", (a) => `translate(${a.sx},${a.sy})`);
  const route = air.from && air.to && air.from !== air.to;
  air.routePath.attr("d", route ? path({ type: "LineString", coordinates: [air.from.center, air.to.center] }) : null);
  // 航路の上を飛行機が行き来する
  if (route) {
    const interp = d3.geoInterpolate(air.from.center, air.to.center);
    const p = interp(air.t), q = interp(Math.min(1, air.t + 0.01));
    const a = projection(p), b = projection(q);
    const h = (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI + 90;
    air.plane.attr("display", facing(p) ? null : "none")
      .attr("transform", `translate(${a[0]},${a[1]}) rotate(${h}) scale(${Math.max(1, Math.min(1.6, zoomK))})`);
  } else {
    air.plane.attr("display", "none");
  }
}

// 地図の空港を押す: 出発 → 到着の順に入る（両方入っていたら出発から選び直す）
function pickAirport(a) {
  if (!air.from) { air.from = a; if (air.to === a) air.to = null; }   // 到着だけ決まっているとき（都市のカードから来たとき）は出発に入れる
  else if (air.to) { air.from = a; air.to = null; }
  else if (a !== air.from) air.to = a;
  updateAirHash();
}

function updateAirHash() {
  const h = air.from ? `air-${air.from.iata}${air.to ? "-" + air.to.iata : ""}` : air.to ? `air--${air.to.iata}` : "air";
  history.replaceState(null, "", "#" + h);
  drawAirDots();
  showAirPanel();
  focusAirRoute();
}

function focusAirRoute() {
  air.timer?.stop();
  air.timer = null;
  if (air.from && air.to && air.from !== air.to) {
    const dist = d3.geoDistance(air.from.center, air.to.center);
    const mid = d3.geoInterpolate(air.from.center, air.to.center)(0.5);
    animateTo(mid, Math.max(1, Math.min(5, 1.1 / Math.max(dist, 0.05))));
    if (!reduceMotion()) {
      const ms = Math.max(4000, Math.min(12000, dist * 3000));
      air.timer = d3.timer((elapsed) => { air.t = (elapsed % ms) / ms; drawAir(); });
    } else {
      air.t = 0.5;
    }
  } else if (air.from || air.to) {
    animateTo((air.from || air.to).center, Math.max(zoomK, 2));
  }
}

// 入力欄の文字から空港を探す（IATA コード・空港名・都市名・国名）
function findAirport(text) {
  const q = text.trim();
  if (!q) return null;
  const code = q.slice(0, 3).toUpperCase();
  if (/^[A-Za-z]{3}(\s|$)/.test(q) && air.byIata.has(code)) return air.byIata.get(code);
  const low = q.toLowerCase();
  return air.list.find((a) => [a.ja, a.en, a.city, cname(state.byA2.get(a.a2))].some((s) => s && s.toLowerCase().includes(low))) || null;
}

function showAirPanel() {
  const panel = $("#panel");
  const list = el("datalist", { id: "air-list" }, air.list.map((a) => el("option", { value: airLabel(a) })));
  const box = (id, label, cur) => {
    const input = el("input", { id, type: "search", list: "air-list", autocomplete: "off", value: cur ? airLabel(cur) : "",
      placeholder: L("例: NRT、成田、ケニア、London", "e.g. NRT, Narita, Kenya, London") });
    input.onchange = () => {
      const a = findAirport(input.value);
      if (id === "air-from") { air.from = a; if (a && a === air.to) air.to = null; } else air.to = a;
      updateAirHash();
    };
    return el("label", { class: "air-field" }, el("span", {}, label), input);
  };
  // 行きの日・帰りの日（帰りを空にすると片道）。検索サイトのリンクに日付を入れる
  const dateRow = () => {
    const today = new Date().toISOString().slice(0, 10);
    const dep = el("input", { type: "date", id: "air-dep", min: today, value: air.dep || "" });
    const ret = el("input", { type: "date", id: "air-ret", min: air.dep || today, value: air.ret || "" });
    dep.onchange = () => { air.dep = dep.value; if (air.ret && air.ret < air.dep) air.ret = ""; showAirPanel(); };
    ret.onchange = () => { air.ret = ret.value; showAirPanel(); };
    return el("div", { class: "air-dates" },
      el("label", { class: "air-field" }, el("span", {}, L("行き", "Depart")), dep),
      el("label", { class: "air-field" }, el("span", {}, L("帰り", "Return")), ret,
        air.ret ? el("button", { type: "button", class: "linkish air-clear", onclick: () => { air.ret = ""; showAirPanel(); } }, L("片道にする", "One way")) : null),
      el("p", { class: "muted small" }, !air.dep ? L("日付を入れると、検索サイトがその日の便とホテルで開きます。", "Add dates to open the booking sites for those days.")
        : air.ret ? L(`往復：${air.dep} → ${air.ret}（ホテルも同じ期間）`, `Round trip: ${air.dep} → ${air.ret} (hotels for the same dates)`)
        : L(`片道：${air.dep}（ホテルは1泊で検索）`, `One way: ${air.dep} (hotels searched for 1 night)`)));
  };
  const route = air.from && air.to && air.from !== air.to;
  let result = null;
  if (route) {
    const km = Math.round(d3.geoDistance(air.from.center, air.to.center) * 6371);
    const hours = km / AIR_SPEED + 0.5;   // 離着陸の分を30分足す
    const hm = L(`約${Math.floor(hours)}時間${Math.round((hours % 1) * 60)}分`, `about ${Math.floor(hours)} h ${Math.round((hours % 1) * 60)} min`);
    const f = air.from.iata, t = air.to.iata;
    result = el("div", { class: "air-result" },
      el("h3", { "data-foldkey": "air-route" }, L(`✈ ${f} → ${t}`, `✈ ${f} → ${t}`)),
      el("p", {}, `${airportName(air.from)} → ${airportName(air.to)}`),
      el("dl", { class: "air-facts" },
        el("dt", {}, L("距離（大圏航路）", "Great-circle distance")), el("dd", {}, L(`${km.toLocaleString()} km`, `${km.toLocaleString()} km (${Math.round(km * 0.6214).toLocaleString()} mi)`)),
        el("dt", {}, L("飛行時間の目安", "Flight time estimate")), el("dd", {}, hm, el("span", { class: "muted" }, L("（まっすぐ飛んだ場合）", " (if flown direct)")))),
      // 直行便があるかどうかはこのアプリでは分からない。遠い区間・中くらいの空港は乗り継ぎになりやすいと知らせる
      el("p", { class: "muted" }, (km > 11000 || air.from.size === 1 || air.to.size === 1)
        ? L("この区間は直行便がないか少なく、乗り継ぎになることが多い区間です。乗り継ぎの待ち時間を含むと、上の時間より長くなります。",
          "This route usually needs a connection; total travel time with layovers will be longer than shown.")
        : L("直行便があるかどうかはこのアプリでは分かりません。乗り継ぎになると、待ち時間のぶん上の時間より長くなります。",
          "This app can't tell whether nonstop flights exist; with a connection the trip takes longer."),
        " ", L("実際の便・経由地・時刻・運賃は、下の検索サイトで確かめてください。", "Check the sites below for actual flights, connections, times and fares.")),
      travelBlock({ from: f, to: t, city: air.to.city || air.to.en, a2: air.to.a2, dep: air.dep, ret: air.ret }, { map: true }),
      el("div", { class: "tour-controls" },
        el("button", { type: "button", class: "chip", onclick: () => { [air.from, air.to] = [air.to, air.from]; updateAirHash(); } }, L("⇄ 出発と到着を入れ替える", "⇄ Swap")),
        el("button", { type: "button", class: "chip quiet", onclick: () => { air.from = air.to = null; updateAirHash(); } }, L("選び直す", "Clear"))));
  }
  const large = air.list.filter((a) => a.size === 2).length;
  panel.replaceChildren(
    el("h2", {}, L("🛫 空港・航空路線", "🛫 Airports & routes")),
    el("p", { class: "muted" }, L(`定期便のある世界の空港 ${air.list.length.toLocaleString()} か所を地図に描いています（大きな空港 ${large} か所は常に、ほかは拡大すると表示）。地図の空港を押すか、下の欄に入力して、出発と到着を選んでください。`,
      `Showing ${air.list.length.toLocaleString()} airports with scheduled flights (${large} major ones always; zoom in for the rest). Pick a departure and an arrival on the map or below.`)),
    list,
    el("div", { class: "air-form" }, box("air-from", L("出発", "From"), air.from), box("air-to", L("到着", "To"), air.to), dateRow()),
    route ? result : el("p", { class: "muted" }, air.from ? L("次に到着の空港を選んでください。", "Now pick the arrival airport.")
      : air.to ? L(`到着は ${air.to.iata} ${airportName(air.to)} です。出発の空港を、地図・上の欄・下の「よく使う空港」から選んでください。`, `Arriving at ${air.to.iata} ${airportName(air.to)}. Now pick your departure airport on the map, above, or from your saved airports below.`)
      : L("まず出発の空港を選んでください。", "Pick the departure airport first.")),
    favAirportBlock(),
    el("h3", {}, L("日本の主な出発地", "Popular departures from Japan")),
    el("div", { class: "chips" }, ["NRT", "HND", "KIX", "NGO", "FUK", "CTS", "OKA"].map((c) => air.byIata.get(c)).filter(Boolean)
      .map((a) => el("button", { type: "button", class: "chip", onclick: () => { air.from = a; if (air.to === a) air.to = null; updateAirHash(); } }, `${a.iata} ${airportName(a)}`))),
    el("p", { class: "muted small" }, L("空港のデータ: OurAirports（パブリックドメイン）。", "Airport data: OurAirports (public domain).")),
  );
}

// よく使う空港（利用者が自分で登録する。端末の中だけに保存）
const FAV_AIR_KEY = "whm-fav-airports", FAV_AIR_MAX = 12;
function favAirports() {
  try { const v = JSON.parse(stored(FAV_AIR_KEY) || "[]"); return Array.isArray(v) ? v.filter((c) => air.byIata.has(c)) : []; } catch { return []; }
}
function setFavAirports(codes) { store(FAV_AIR_KEY, codes.length ? JSON.stringify(codes) : null); showAirPanel(); }

function favAirportBlock() {
  const favs = favAirports();
  // 選んでいる空港のうち、まだ登録していないものに「登録」ボタンを出す
  const addable = [air.from, air.to].filter((a, i, arr) => a && arr.indexOf(a) === i && !favs.includes(a.iata));
  const full = favs.length >= FAV_AIR_MAX;
  return el("div", { class: "air-favs" },
    el("h3", {}, L("⭐ よく使う空港", "⭐ My airports")),
    favs.length
      ? el("div", { class: "chips" }, favs.map((c) => {
          const a = air.byIata.get(c);
          return el("span", { class: "chip fav-air" + (a === air.from || a === air.to ? " on" : "") },
            el("button", { type: "button", class: "linkish", title: L("押すと出発（または到着）に入ります", "Tap to use as departure (or arrival)"),
              onclick: () => pickAirport(a) }, `${a.iata} ${airportName(a)}`),
            el("button", { type: "button", class: "linkish fav-del", "aria-label": L(`${airportName(a)}を登録から外す`, `Remove ${airportName(a)}`),
              onclick: () => setFavAirports(favAirports().filter((x) => x !== c)) }, "×"));
        }))
      : el("p", { class: "muted small" }, L("よく使う空港を登録しておくと、ここから押すだけで選べます。出発か到着に空港を選ぶと、登録のボタンが出ます。",
          "Save the airports you use often and pick them here with one tap. Choose an airport above to see the save button.")),
    addable.length ? el("div", { class: "tour-controls" }, addable.map((a) =>
      el("button", { type: "button", class: "chip quiet", disabled: full ? "" : null,
        onclick: () => setFavAirports([...favAirports(), a.iata].slice(0, FAV_AIR_MAX)) },
        L(`☆ ${a.iata} ${airportName(a)}を登録`, `☆ Save ${a.iata} ${airportName(a)}`)))) : null,
    full ? el("p", { class: "muted small" }, L(`登録は${FAV_AIR_MAX}か所までです。× で外してから登録してください。`, `Up to ${FAV_AIR_MAX} airports. Remove one with × first.`)) : null);
}

/* ---------- 画面の広さの調整（地図とニュースフィードの境目・動画の大きさ） ---------- */
const PANEL_KEY = "whm-panel-w", MAPH_KEY = "whm-map-h", VIDEO_KEY = "whm-video";
const VIDEO_SIZES = [["s", "小", "S"], ["m", "中", "M"], ["l", "大", "L"], ["off", "隠す", "Hide"]];
const narrow = () => matchMedia("(max-width: 860px)").matches;
const store = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, String(v)); } catch { /* 保存できない環境 */ } };
const stored = (k) => { try { return localStorage.getItem(k); } catch { return null; } };

function initLayout() {
  const layout = $(".layout");
  const w = +stored(PANEL_KEY), h = +stored(MAPH_KEY);
  if (w) layout.style.setProperty("--panel-w", w + "px");
  if (h) layout.style.setProperty("--map-h", h + "px");
  document.body.dataset.video = VIDEO_SIZES.some(([k]) => k === stored(VIDEO_KEY)) ? stored(VIDEO_KEY) : "l";
  const bar = $("#splitter");
  bar.setAttribute("aria-orientation", narrow() ? "horizontal" : "vertical");
  // 境目をドラッグ: パソコンではフィードの幅、スマホでは地図の高さを変える
  const setFrom = (x, y) => {
    const box = layout.getBoundingClientRect();
    if (narrow()) {
      const v = Math.round(Math.max(180, Math.min(window.innerHeight * 0.85, y - box.top)));
      layout.style.setProperty("--map-h", v + "px");
      store(MAPH_KEY, v);
    } else {
      const v = Math.round(Math.max(300, Math.min(box.width - 320, box.right - x)));
      layout.style.setProperty("--panel-w", v + "px");
      store(PANEL_KEY, v);
    }
  };
  bar.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    bar.setPointerCapture(e.pointerId);
    bar.classList.add("dragging");
    const move = (ev) => setFrom(ev.clientX, ev.clientY);
    const up = () => { bar.classList.remove("dragging"); bar.removeEventListener("pointermove", move); bar.removeEventListener("pointerup", up); };
    bar.addEventListener("pointermove", move);
    bar.addEventListener("pointerup", up);
  });
  // キーボード: 矢印キーで動かす。ダブルクリックで元の広さに戻す
  bar.addEventListener("keydown", (e) => {
    const r = bar.getBoundingClientRect();
    const step = e.shiftKey ? 60 : 20;
    const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (!d) return;
    e.preventDefault();
    setFrom(r.left + r.width / 2 + d[0], r.top + r.height / 2 + d[1]);
  });
  bar.addEventListener("dblclick", () => {
    layout.style.removeProperty("--panel-w");
    layout.style.removeProperty("--map-h");
    store(PANEL_KEY, null);
    store(MAPH_KEY, null);
  });
  // 地図の枠の大きさが変わったら、地球儀を描き直す
  new ResizeObserver(() => resizeMap()).observe($("#map"));
}

function resizeMap() {
  if (!svg || !projection) return;
  const { width, height } = svg.node().getBoundingClientRect();
  if (!width || !height) return;
  fitProjection();
  render();
}

// 動画の大きさ（小・中・大・隠す）。選んだ大きさは覚えておく
function videoSizeControl() {
  return el("div", { class: "video-size chips", role: "group", "aria-label": L("動画の大きさ", "Video size") },
    el("span", { class: "types-label" }, L("動画の大きさ:", "Video size:")),
    ...VIDEO_SIZES.map(([k, ja, en]) => el("button", { type: "button", class: "chip", "aria-pressed": String(document.body.dataset.video === k),
      onclick: () => {
        document.body.dataset.video = k;
        store(VIDEO_KEY, k);
        document.querySelectorAll(".video-size").forEach((g) => g.querySelectorAll("button").forEach((b, i) =>
          b.setAttribute("aria-pressed", String(VIDEO_SIZES[i][0] === k))));
      } }, L(ja, en))));
}

/* ---------- ワクチンガイド（CDC の国別渡航情報〔CDC Yellow Book に基づく〕と TravelHealthPro） ---------- */
// data/vaccines.json は scripts/build_vaccines.py で毎月作る
const VACCINE_JA = {
  "routine vaccines": "定期接種（MMR・破傷風など）", "measles": "麻しん（MMR）", "covid-19": "新型コロナ", "hepatitis a": "A型肝炎", "hepatitis b": "B型肝炎",
  "typhoid": "腸チフス", "rabies": "狂犬病", "yellow fever": "黄熱", "japanese encephalitis": "日本脳炎", "cholera": "コレラ",
  "meningococcal disease": "髄膜炎菌", "polio": "ポリオ", "chikungunya": "チクングニア", "monkeypox": "エムポックス", "mpox": "エムポックス",
  "tick-borne encephalitis": "ダニ媒介脳炎", "tetanus": "破傷風", "dengue": "デング熱", "tuberculosis": "結核（BCG）", "influenza": "インフルエンザ",
  "rabies (bat lyssavirus)": "狂犬病（コウモリのリッサウイルス）", "malaria": "マラリア", "diphtheria": "ジフテリア", "varicella": "水痘",
};
const vname = (n) => L(VACCINE_JA[n.toLowerCase()] || n, n);
let vaccines = null;
const loadVaccines = async () => (vaccines ??= await loadJSON("data/vaccines.json").catch(() => ({})));

function vaccineSection(c) {
  const box = el("div", { class: "vac-box" }, el("h3", {}, L("💉 ワクチンガイド", "💉 Vaccine guide")));
  (async () => {
    await loadVaccines();
    const v = vaccines?.countries?.[c.a2];
    if (!v || (!v.cdc && !v.thp)) { box.remove(); return; }
    const items = v.cdc?.items || [];
    const pick = (lv) => items.filter((i) => i.level === lv);
    // 推奨の文（CDC の英文）は、押すと開く
    const chip = (i, cls) => {
      const d = el("details", { class: `vac-item ${cls}` }, el("summary", {}, vname(i.name)));
      // CDC の推奨文は英語の原文のまま（長いものは途中まで。続きは CDC の国別ページで）
      if (i.text) d.append(el("p", { class: "vac-text" }, L("CDC の原文（英語）：", ""), i.text + (i.text.length >= 600 ? " …" : "")));
      return d;
    };
    const group = (title, list, cls) => (list.length ? el("div", { class: "vac-group" }, el("div", { class: "vac-label" }, title),
      el("div", { class: "vac-items" }, list.map((i) => chip(i, cls)))) : null);
    const yf = items.find((i) => /yellow fever/i.test(i.name));
    const mal = items.find((i) => i.level === "medicine");
    const routine = pick("routine");
    // box.append は null を「null」という文字にしてしまうので、空の欄は除いて入れる
    box.append(...[
      v.cdc ? el("div", { class: "vac-src" }, el("b", {}, "CDC"), el("span", { class: "muted" }, L("（米国。CDC Yellow Book に基づく）", " (US, based on the CDC Yellow Book)"))) : null,
      routine.length ? el("p", { class: "vac-routine" }, L("全員：", "Everyone: "), routine.map((i) => vname(i.name)).join(L("・", ", ")), L(" が済んでいるか確認", " — make sure these are up to date")) : null,
      group(L("勧められる", "Recommended"), pick("recommended"), "rec"),
      group(L("行き先・過ごし方によって", "Depending on itinerary / activities"), pick("consider"), "con"),
      yf?.entry ? el("p", { class: "vac-note" }, "🟨 ", yf.entry === "all"
        ? L("黄熱：入国に予防接種証明書（イエローカード）が必要", "Yellow fever: a vaccination certificate is required for entry")
        : L("黄熱：黄熱の流行国から入国する場合は予防接種証明書（イエローカード）が必要", "Yellow fever: a certificate is required if arriving from a country with yellow-fever risk")) : null,
      mal ? el("details", { class: "vac-item med" }, el("summary", {}, L("💊 マラリア：ワクチンではなく予防内服（地域による）", "💊 Malaria: preventive medicine, not a vaccine (depends on area)")),
        mal.text ? el("p", { class: "vac-text" }, mal.text) : null) : null,
      v.cdc ? el("div", { class: "links" }, extLink(`https://wwwnc.cdc.gov/travel/destinations/traveler/none/${v.cdc.slug}`, L("CDC の国別ページ ↗", "CDC destination page ↗"))) : null,
      v.thp ? el("div", { class: "vac-src" }, el("b", {}, "TravelHealthPro"), el("span", { class: "muted" }, L("（英国 NaTHNaC）", " (UK NaTHNaC)"))) : null,
      v.thp?.most?.length ? el("p", { class: "vac-thp" }, L("多くの旅行者に：", "Most travellers: "), v.thp.most.map(vname).join(L("・", ", "))) : null,
      v.thp?.some?.length ? el("p", { class: "vac-thp" }, L("一部の旅行者に：", "Some travellers: "), v.thp.some.map(vname).join(L("・", ", "))) : null,
      v.thp ? el("div", { class: "links" }, extLink(`https://travelhealthpro.org.uk/countries/${v.thp.slug}`, L("TravelHealthPro の国別ページ ↗", "TravelHealthPro country page ↗"))) : null,
      el("p", { class: "muted small" }, L(`目安です。年齢・持病・滞在の長さや地域で変わるので、出発の4〜8週間前にトラベルクリニックや医師に相談してください。日本の制度（定期接種）とは名前や回数が違うことがあります。${vaccines.generated_at ? `（${fmtDate(vaccines.generated_at)} 時点の各ページから）` : ""}`,
        `A guide only — needs vary with age, health, length of stay and area. See a travel clinic or doctor 4–8 weeks before you go.${vaccines.generated_at ? ` (from each site as of ${fmtDate(vaccines.generated_at)})` : ""}`))].filter(Boolean));
  })();
  return box;
}

/* ---------- 在外公館（大使館・総領事館・領事事務所・政府代表部）を地図に描き、押すとカードを出す ---------- */
// data/missions.json は scripts/build_missions.py で作る（Wikidata の公館と、政府代表部は手で追加）
const MISSION_KEY = "whm-missions";
const MISSION_TYPES = {
  embassy: { ja: "大使館", en: "Embassy", sym: "symbolSquare", size: 46, color: "#1f3a93" },
  consulate_general: { ja: "総領事館", en: "Consulate-General", sym: "symbolDiamond", size: 44, color: "#0f7b6c" },
  consulate: { ja: "領事館", en: "Consulate", sym: "symbolDiamond", size: 34, color: "#0f7b6c" },
  consular_office: { ja: "領事事務所", en: "Consular office", sym: "symbolCircle", size: 30, color: "#5b6b7a" },
  legation: { ja: "公使館", en: "Legation", sym: "symbolSquare", size: 36, color: "#1f3a93" },
  permanent_mission: { ja: "政府代表部", en: "Permanent mission", sym: "symbolStar", size: 70, color: "#b7791f" },
};
const mis = { list: null, on: true, layer: null, open: null };

async function initMissions() {
  try { mis.on = localStorage.getItem(MISSION_KEY) !== "0"; } catch { /* 保存できない環境 */ }
  const btn = $("#missions-btn");
  btn.onclick = () => { mis.on = !mis.on; try { localStorage.setItem(MISSION_KEY, mis.on ? "1" : "0"); } catch { /* */ } if (!mis.on) closeMissionCard(); syncMissionBtn(); drawMissions(); };
  syncMissionBtn();
  const data = await loadJSON("data/missions.json").catch(() => null);
  mis.list = (data?.missions || []).map((m) => ({ ...m, center: [m.lon, m.lat] }));
  mis.layer = svg.append("g").attr("class", "mission-layer");
  const g = mis.layer.selectAll("g").data(mis.list).join("g").attr("class", (m) => `mission ${m.type}`)
    .on("click", (ev, m) => { ev.stopPropagation(); openMissionCard(m); })
    .on("mouseenter", (ev, m) => { if (!matchMedia("(hover: none)").matches) { const tip = $("#tooltip"); tip.replaceChildren(el("strong", {}, L(m.ja, m.en)), el("div", { class: "muted" }, L(MISSION_TYPES[m.type].ja, MISSION_TYPES[m.type].en))); tip.hidden = false; const box = svg.node().parentNode.getBoundingClientRect(); tip.style.left = Math.min(ev.clientX - box.left + 14, box.width - 200) + "px"; tip.style.top = ev.clientY - box.top + 14 + "px"; } })
    .on("mouseleave", () => { $("#tooltip").hidden = true; });
  g.append("circle").attr("r", 11).attr("class", "mission-hit");   // 指で押しやすいよう、見えない大きめの的
  g.append("path").attr("d", (m) => d3.symbol(d3[MISSION_TYPES[m.type].sym], MISSION_TYPES[m.type].size)())
    .attr("fill", (m) => MISSION_TYPES[m.type].color);
  drawMissions();
}

function syncMissionBtn() {
  const btn = $("#missions-btn");
  if (btn) btn.setAttribute("aria-pressed", String(mis.on));
  // 凡例に印の意味を出す
  let key = $("#mission-key");
  if (!key) { key = el("div", { id: "mission-key", class: "mission-key" }); $(".legend").append(key); }
  key.hidden = !mis.on;
  const t = MISSION_TYPES;
  key.replaceChildren(...[["■", t.embassy], ["◆", t.consulate_general], ["●", t.consular_office], ["★", t.permanent_mission]].map(([sym, x]) =>
    el("span", {}, el("b", { style: `color:${x.color}` }, sym), " " + L(x.ja, x.en))));
}

/* ---------- 登録した場所（通知の登録）を地図に印と名前で出す ---------- */
let myLayer = null;
function drawMyPlaces() {
  if (!svg) return;
  if (!myLayer) myLayer = svg.append("g").attr("class", "my-places-layer");
  myLayer.raise();   // 公館の印より上に出す
  const show = state.mode !== "air" && !tour;
  const items = show ? alertEntries().map((e) => {
    if (!calloutCenter.has(e.a2)) calloutCenter.set(e.a2, mainCenter(e.a2));
    const center = e.city?.lat != null ? [e.city.lon, e.city.lat] : calloutCenter.get(e.a2);
    return center ? { key: alertKey(e), e, center, name: e.city ? L(e.city.ja, e.city.en) : cname(state.byA2.get(e.a2)) } : null;
  }).filter(Boolean) : [];
  const k = Math.max(0.9, Math.min(1.4, zoomK * 0.6));
  const g = myLayer.selectAll("g.my-place").data(items, (d) => d.key).join((enter) => {
    const n = enter.append("g").attr("class", "my-place").style("cursor", "pointer")
      .on("click", (ev, d) => { ev.stopPropagation(); location.hash = d.e.a2; });
    n.append("circle").attr("class", "my-place-hit").attr("r", 12);
    n.append("circle").attr("class", "my-place-dot").attr("r", 6);
    n.append("text").attr("class", "my-place-label").attr("x", 9).attr("y", 4);
    n.append("title");
    return n;
  });
  g.select("text").text((d) => "🔔 " + d.name);
  g.select("title").text((d) => L(`通知に登録：${d.name}`, `Registered for alerts: ${d.name}`));
  g.attr("display", (d) => (onFront(d.center, 0.03) ? null : "none"))
    .attr("transform", (d) => { const [x, y] = projection(d.center); return `translate(${x},${y}) scale(${k})`; });
}

function drawMissions() {
  if (!mis.layer) return;
  const show = mis.on && state.mode !== "air" && !tour;
  mis.layer.attr("display", show ? null : "none");
  if (!show) return;
  const k = Math.max(0.8, Math.min(1.6, zoomK * 0.7));
  mis.layer.selectAll("g.mission")
    .attr("display", (m) => (onFront(m.center, 0.03) ? null : "none"))
    .attr("transform", (m) => { const [x, y] = projection(m.center); return `translate(${x},${y}) scale(${k})`; });
  placeMissionCard();
}

const wikiUrl = (name, lang) => `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(name.replace(/ /g, "_"))}`;
const MEDI_INDEX = "https://www.mofa.go.jp/mofaj/toko/medi/index.html";

function openMissionCard(m) {
  closeCityCard();
  mis.open = m;
  let card = $("#mission-card");
  if (!card) { card = el("div", { id: "mission-card", class: "callout mission-card", role: "dialog" }); $(".map-wrap").append(card); }
  const c = state.byA2.get(m.a2);
  const t = MISSION_TYPES[m.type];
  const city = L(m.city_ja || m.city_en, m.city_en || m.city_ja);
  const medi = `https://www.google.com/search?q=${encodeURIComponent(`site:mofa.go.jp/mofaj/toko/medi 世界の医療事情 ${c ? c.ja : ""}`)}`;
  const link = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
  // ホームページが分からない公館は、その国の大使館のホームページを出す
  const embSite = !m.site ? mis.list.find((x) => x.a2 === m.a2 && x.type === "embassy" && x.site)?.site : "";
  card.replaceChildren(...[
    el("button", { type: "button", class: "callout-close", "aria-label": L("閉じる", "Close"), onclick: closeMissionCard }, "×"),
    el("div", { class: "mc-type", style: `color:${t.color}` }, L(t.ja, t.en)),
    el("strong", {}, L(m.ja, m.en)),
    el("div", { class: "muted" }, [city, c ? cname(c) : ""].filter(Boolean).join(L("・", ", "))),
    el("div", { class: "mc-links" },
      m.site ? link(m.site, L("🏛 ホームページ ↗", "🏛 Website ↗"))
        : embSite ? link(embSite, L("🏛 大使館のホームページ ↗", "🏛 Embassy website ↗")) : null,
      c ? link(wikiUrl(L(c.ja, c.en), L("ja", "en")), L(`📖 Wikipedia「${c.ja}」↗`, `📖 Wikipedia: ${c.en} ↗`)) : null,
      m.type !== "embassy" && m.type !== "permanent_mission" && city ? link(wikiUrl(city, L("ja", "en")), L(`📖 Wikipedia「${city}」↗`, `📖 Wikipedia: ${city} ↗`)) : null,
      c ? link(medi, L(`🩺 世界の医療事情（${c.ja}）↗`, `🩺 MOFA medical info: ${c.en} (Japanese) ↗`)) : null,
      link(MEDI_INDEX, L("世界の医療事情・国の一覧 ↗", "MOFA medical info index ↗"))),
    c ? el("button", { type: "button", class: "callout-tour", onclick: () => { closeMissionCard(); location.hash = m.a2; } }, L(`📰 ${cname(c)}のニュースを見る`, `📰 ${cname(c)} news`)) : null,
    el("button", { type: "button", class: "callout-tour quiet", onclick: () => { closeMissionCard(); goToNearestAirport(m.center); } }, L("✈ ここへ行く", "✈ Go here")),
    city3dButton((x) => x.a2 === m.a2 && (x.en === m.city_en || x.alt?.includes(m.city_en))),
    el("p", { class: "muted small mc-note" }, L("「世界の医療事情」は外務省のサイト内をその国名で検索した結果を開きます。", "The MOFA link searches the ministry's site for this country.")),
  ].filter(Boolean));
  card.hidden = false;
  $("#callout").hidden = true;   // 国のカードと重ならないように
  placeMissionCard();
  makeRoomForCard(card, m.center);
}

function closeMissionCard() {
  const was = mis.open;
  mis.open = null;
  const card = $("#mission-card");
  if (card) card.hidden = true;
  if (was) placeCallout();   // 隠していた国のカードを戻す
}

function placeMissionCard() {
  placeSideCard($("#mission-card"), mis.open?.center);
}

// 地図の上の点から出るカードを、その点の上（入らなければ下）に置く
function placeCard(card, center) {
  if (!card || !center || card.hidden) return;
  if (!onFront(center, 0.05)) { card.style.visibility = "hidden"; return; }
  card.style.visibility = "";
  const [x, y] = projection(center);
  const wrap = card.parentNode.getBoundingClientRect();
  const below = y - card.offsetHeight - 16 < 4;
  card.classList.toggle("below", below);
  const half = card.offsetWidth / 2;
  const left = Math.max(half + 6, Math.min(wrap.width - half - 6, x));
  card.style.left = left + "px";
  card.style.top = (below ? y + 14 : y - card.offsetHeight - 14) + "px";
  card.style.setProperty("--tail", `${x - left + half}px`);
}

/* ---------- 旅行の見積もり（航空券・ホテルの検索サイトを開く。送られるのは空港コードと都市名だけ） ---------- */
const TRIP_FROM = "NRT";   // 出発は東京（成田）
const extLink = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
// dep・ret は "YYYY-MM-DD"（空なら日付なしで検索。ret が空なら片道）
// Google フライトの検索条件（tfs）。Google フライト自身のリンクと同じ形（protobuf を URL 用の base64 にしたもの）で、
// 区間ごとに「日付・出発空港・到着空港」、大人1人・エコノミー・往復/片道を入れる
function googleFlightsUrl(from, to, dep, ret) {
  const enc = new TextEncoder();
  const varint = (n) => { const b = []; while (n > 127) { b.push((n & 127) | 128); n >>>= 7; } b.push(n); return b; };
  const field = (no, bytes) => [...varint((no << 3) | 2), ...varint(bytes.length), ...bytes];   // 長さつきの項目
  const num = (no, v) => [...varint(no << 3), ...varint(v)];                                       // 数の項目
  const airport = (code) => [...num(1, 1), ...field(2, [...enc.encode(code)])];
  const leg = (a, b, d) => [...(d ? field(2, [...enc.encode(d)]) : []), ...field(13, airport(a)), ...field(14, airport(b))];
  const roundTrip = !dep || !!ret;
  const bytes = [...field(3, leg(from, to, dep)), ...(roundTrip ? field(3, leg(to, from, ret)) : []),
    ...num(8, 1), ...num(9, 1), ...num(19, roundTrip ? 1 : 2)];
  const b64 = btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `https://www.google.com/travel/flights/search?tfs=${b64}&hl=${L("ja", "en")}&curr=${L("JPY", "USD")}`;
}

// momondo は日本から開けないことがあるため入れない（同じ会社の KAYAK で同じ検索ができる）
const FLIGHT_SITES = ["google", "skyscanner", "expedia", "kayak", "tripcom", "cheapflights"];
function travelLinks({ from, to, city, a2 = "", dep = "", ret = "" }, { flights = FLIGHT_SITES, hotels = true, map = false } = {}) {
  const out = [];
  const exp = L("https://www.expedia.co.jp", "https://www.expedia.com");
  const ymd = (d) => d.replace(/-/g, "").slice(2);                       // 261210（スカイスキャナー）
  const expDate = (d) => { const [y, m, dd] = d.split("-"); return L(`${y}/${m}/${dd}`, `${m}/${dd}/${y}`); };
  if (to) {
    if (flights.includes("google")) {
      out.push(extLink(googleFlightsUrl(from, to, dep, ret), L("✈ Google フライト", "✈ Google Flights")));
    }
    if (flights.includes("expedia")) {
      // Expedia は日付がないと検索結果を開けないので、日付がないときは航空券の検索画面を開く
      if (!dep) {
        out.push(extLink(`${exp}/Flights`, L("✈ Expedia 航空券（日付を入れると検索結果）", "✈ Expedia flights (add dates for results)")));
      } else {
        const us = (d) => { const [y, m, dd] = d.split("-"); return `${+m}/${+dd}/${y}`; };
        const leg = (a, b, d) => encodeURIComponent(`from:${a},to:${b},departure:${us(d)}TANYT`);
        const q = `flight-type=on&mode=search&trip=${ret ? "roundtrip" : "oneway"}&leg1=${leg(from, to, dep)}${ret ? `&leg2=${leg(to, from, ret)}` : ""}`
          + `&options=${encodeURIComponent("cabinclass:economy")}&passengers=${encodeURIComponent("adults:1,infantinlap:N")}&fromDate=${encodeURIComponent(us(dep))}${ret ? `&toDate=${encodeURIComponent(us(ret))}` : ""}`
          + `&d1=${dep}${ret ? `&d2=${ret}` : ""}`;
        out.push(extLink(`${exp}/Flights-Search?${q}`, L("✈ Expedia 航空券", "✈ Expedia flights")));
      }
    }
    if (flights.includes("skyscanner")) out.push(extLink(`https://www.skyscanner.${L("jp", "net")}/transport/flights/${from.toLowerCase()}/${to.toLowerCase()}/${dep ? `${ymd(dep)}/${ret ? `${ymd(ret)}/` : ""}` : ""}`, L("✈ スカイスキャナー", "✈ Skyscanner")));
    // KAYAK の仲間（KAYAK・Cheapflights）は /NRT-NBO/行きの日/帰りの日 の形
    const kayakPath = `${from}-${to}${dep ? `/${dep}${ret ? `/${ret}` : ""}` : ""}`;
    if (flights.includes("kayak")) out.push(extLink(`https://www.${L("kayak.co.jp", "kayak.com")}/flights/${kayakPath}`, "✈ KAYAK"));
    if (flights.includes("tripcom")) {
      const q = new URLSearchParams({ dcity: from.toLowerCase(), acity: to.toLowerCase(), triptype: dep && !ret ? "ow" : "rt", class: "y", quantity: "1" });
      if (dep) q.set("ddate", dep);
      if (ret) q.set("rdate", ret);
      out.push(extLink(`https://${L("jp", "www")}.trip.com/flights/showfarefirst?${q}`, "✈ Trip.com"));
    }
    if (flights.includes("cheapflights")) out.push(extLink(`https://www.cheapflights.com/flight-search/${kayakPath}`, "✈ Cheapflights"));
  }
  if (hotels && city) {
    // ホテルは到着日から帰る日まで（帰りがなければ1泊）
    const out2 = ret || (dep ? new Date(Date.parse(dep) + 86400e3).toISOString().slice(0, 10) : "");
    const bk = dep ? `&checkin=${dep}&checkout=${out2}` : "";
    const ex = dep ? `&startDate=${dep}&endDate=${out2}` : "";
    out.push(extLink(`https://www.booking.com/searchresults.${L("ja", "en-gb")}.html?ss=${encodeURIComponent(city)}${bk}`, L(`🏨 Booking.com（${city}のホテル）`, `🏨 Booking.com (hotels in ${city})`)));
    out.push(extLink(`${exp}/Hotel-Search?destination=${encodeURIComponent(city)}${ex}`, L("🏨 Expedia ホテル", "🏨 Expedia hotels")));
    out.push(extLink(`https://${L("jp", "www")}.hotels.com/Hotel-Search?destination=${encodeURIComponent(city)}${ex}`, "🏨 Hotels.com"));
    // Google ホテル検索。日付は検索語に入れると読み取られる（日付の引数は効かない）
    const gq = `${city.replace(/\(.*?\)/g, "").trim()} hotels${dep ? ` ${dep} to ${out2}` : ""}`;
    out.push(extLink(`https://www.google.com/travel/search?q=${encodeURIComponent(gq)}&${L("hl=ja&gl=jp", "hl=en")}`, L("🏨 Google ホテル検索", "🏨 Google Hotels")));
    // アゴダ（アジアに強い）。検索の URL は使えないので、都市のページ（/city/nairobi-ke.html の形）を開く。
    // 名前が合わない都市はアゴダの「見つかりません」の画面になるが、そこから検索できる
    if (a2) {
      const slug = city.replace(/\(.*?\)/g, "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      if (slug) out.push(extLink(`https://www.agoda.com/${L("ja-jp", "en-us")}/city/${slug}-${a2.toLowerCase()}.html`, L("🏨 アゴダ", "🏨 Agoda")));
    }
  }
  if (map && city) out.push(extLink(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(city)}`, L("📍 Google マップ", "📍 Google Maps")));
  return out;
}

// 航空券とホテル・地図を分けて2段に並べる
function travelBlock(args, opts) {
  const links = travelLinks(args, opts);
  const fl = links.filter((a) => a.textContent.startsWith("✈")), other = links.filter((a) => !a.textContent.startsWith("✈"));
  return el("div", { class: "travel-block" },
    fl.length ? el("div", { class: "travel-row" }, el("span", { class: "travel-label" }, L("航空券", "Flights")), el("div", { class: "links" }, fl)) : null,
    other.length ? el("div", { class: "travel-row" }, el("span", { class: "travel-label" }, L("ホテル・地図", "Hotels & map")), el("div", { class: "links" }, other)) : null);
}

// 国の画面の「旅行の見積もり」: 首都の玄関口の空港までの航空券と、首都のホテル
function tripSection(c) {
  const box = el("div", { class: "trip-box" }, el("h3", {}, L("🧳 旅行の見積もり", "🧳 Plan a trip")));
  (async () => {
    await loadAirports();
    const gaz = await loadJSON(`data/places/${c.a2}.json`).catch(() => null);
    const home = gaz && (gaz.places.find((p) => p.id === gaz.home) || gaz.places[0]);
    const ap = airports?.[c.a2];
    const city = home?.en || c.en;
    if (c.a2 === "JP" || (!ap && !city)) { box.remove(); return; }
    box.append(
      el("p", { class: "muted" }, ap
        ? L(`東京（成田）→ ${airportName(ap)}（${ap.iata}）の往復と、${home ? L(home.ja, home.en) : cname(c)}のホテルを検索サイトで開きます。`,
          `Round trip Tokyo (NRT) → ${airportName(ap)} (${ap.iata}), and hotels in ${city}, on booking sites.`)
        : L(`${home ? L(home.ja, home.en) : cname(c)}のホテルを検索サイトで開きます。`, `Hotels in ${city} on booking sites.`)),
      travelBlock({ from: TRIP_FROM, to: ap?.iata, city, a2: c.a2 }, { map: true }),
      el("p", { class: "muted small" }, L("料金・空席は各サイトで確かめてください。検索サイトに送られるのは空港コードと都市名だけです。",
        "Check prices and availability on each site. Only airport codes and the city name are sent.")));
  })();
  return box;
}

/* ---------- 空気の質（AQI）: 地図の色分けは毎朝の首都の値、国の画面ではその時点の主な都市の値 ---------- */
// 米国 EPA の AQI の区分。データは Open-Meteo Air Quality API（CAMS / Copernicus、CC BY 4.0）
const AQI_LEVELS = [
  { max: 50, ja: "良好", en: "Good", color: "#3fb950", ink: "#0b2a12", note: ["ふつうに過ごしてよい", "Air quality is satisfactory"] },
  { max: 100, ja: "普通", en: "Moderate", color: "#f2d024", ink: "#3a3000", note: ["とても敏感な人は長時間の屋外の運動を控える", "Unusually sensitive people should limit long outdoor exertion"] },
  { max: 150, ja: "敏感な人に悪影響", en: "Unhealthy for sensitive groups", color: "#f28c28", ink: "#2e1500", note: ["子ども・高齢者・呼吸器や心臓の病気がある人は屋外の運動を控える", "Children, older adults and people with heart or lung disease should reduce outdoor exertion"] },
  { max: 200, ja: "健康に悪い", en: "Unhealthy", color: "#e5484d", ink: "#ffffff", note: ["誰でも屋外の長い運動を控える。マスクも考える", "Everyone should reduce prolonged outdoor exertion"] },
  { max: 300, ja: "とても健康に悪い", en: "Very unhealthy", color: "#8e44ad", ink: "#ffffff", note: ["屋外の活動を避け、窓を閉める", "Avoid outdoor activity; keep windows closed"] },
  { max: Infinity, ja: "危険", en: "Hazardous", color: "#7a1f2b", ink: "#ffffff", note: ["屋内にとどまる", "Stay indoors"] },
];
const AQI_API = "https://air-quality-api.open-meteo.com/v1/air-quality";
const aqiLevel = (v) => AQI_LEVELS.find((l) => v <= l.max);
const aqiOf = (c) => (c && state.aqiData?.countries?.[c.a2]) || null;

/* 都市ごとの空気の質（毎朝の data/news/aqi.json の cities）。地図に色の点で描き、国はその国の都市の中央値で薄く塗る */
const aqiCities = () => {
  const d = state.aqiData;
  if (!d?.cities?.length) return null;
  return (d._cities ??= d.cities.map(([a2, lat, lon, aqi, pm25, en, ja, home]) => ({ a2, aqi, pm25, en, ja: ja || en, home: !!home, center: [lon, lat] })));
};
function aqiMedians() {
  const list = aqiCities();
  if (!list) return null;
  const d = state.aqiData;
  return (d._medians ??= new Map(d3.rollups(list, (v) => d3.median(v, (x) => x.aqi), (x) => x.a2)));
}
let aqiLayer = null, aqiOpen = null;
function drawAqiCities() {
  const list = state.aqiMode && state.mode !== "air" ? aqiCities() : null;
  if (!list) { aqiLayer?.attr("display", "none"); closeCityCard(); return; }
  if (!aqiLayer) aqiLayer = svg.append("g").attr("class", "aqi-layer");
  // 空気の質を見ているあいだは、都市の点を公館の印より上にして、押したときに都市が選ばれるようにする
  aqiLayer.attr("display", null).raise();
  myLayer?.raise();
  // 点は小さいので、指で押しやすいよう見えない大きめの的を重ねる。押すとその都市のカードを出す
  aqiLayer.selectAll("g.aqi-pt").data(list, (c) => c.a2 + c.en).join((enter) => {
    const g = enter.append("g").attr("class", "aqi-pt")
      .on("mouseenter", (ev, c) => {
        if (matchMedia("(hover: none)").matches || aqiOpen === c) return;
        const tip = $("#tooltip");
        tip.replaceChildren(el("strong", {}, L(c.ja, c.en)), " ", aqiBadge(c.aqi));
        const box = svg.node().parentNode.getBoundingClientRect();
        tip.style.left = Math.min(ev.clientX - box.left + 14, box.width - 200) + "px";
        tip.style.top = ev.clientY - box.top + 14 + "px";
        tip.hidden = false;
      })
      .on("mouseleave", () => { $("#tooltip").hidden = true; })
      .on("click", (ev, c) => { ev.stopPropagation(); $("#tooltip").hidden = true; openCityCard(c); });
    g.append("circle").attr("class", "aqi-hit").attr("r", 9);
    g.append("circle").attr("class", "aqi-city");
    return g;
  })
    .classed("home", (c) => c.home)
    .select("circle.aqi-city").attr("fill", (c) => aqiLevel(c.aqi).color);
  placeAqiCities();
}
function placeAqiCities() {
  if (!aqiLayer || aqiLayer.attr("display") === "none") return;
  // 公館の印の層はあとから作られるので、その下になっていたら上に出し直す
  if (mis.layer && aqiLayer.node().compareDocumentPosition(mis.layer.node()) & Node.DOCUMENT_POSITION_FOLLOWING) { aqiLayer.raise(); myLayer?.raise(); }
  const r = Math.max(2.2, Math.min(7, 2.2 * Math.sqrt(zoomK)));
  aqiLayer.selectAll("g.aqi-pt")
    .classed("open", (c) => c === aqiOpen)
    .attr("display", (c) => (onFront(c.center, 0.02) ? null : "none"))
    .attr("transform", (c) => { const [x, y] = projection(c.center); return `translate(${x},${y})`; })
    .select("circle.aqi-city").attr("r", (c) => (c === aqiOpen ? r + 3 : c.home ? r * 1.25 : r));
  placeSideCard($("#city-card"), aqiOpen?.center);
}

// 点の右（入らなければ左）にカードを置く。上下は地図の中に収める（縦に長いカードが下で切れないように）
function placeSideCard(card, center) {
  if (!card || !center || card.hidden) return;
  if (!onFront(center, 0.05)) { card.style.visibility = "hidden"; return; }
  card.style.visibility = "";
  const [x, y] = projection(center);
  const wrap = card.parentNode.getBoundingClientRect();
  card.style.maxHeight = Math.max(160, wrap.height - 12) + "px";
  const w = card.offsetWidth, h = card.offsetHeight, gap = 16;
  const roomR = wrap.width - (x + gap) - 6, roomL = x - gap - 6;
  const right = roomR >= w || roomR >= roomL;
  // 右に出すときは地図の右端に寄せる（点のすぐ横だと地図の真ん中をふさぐため）
  let left = right ? wrap.width - w - 8 : x - gap - w;
  left = Math.max(6, Math.min(wrap.width - w - 6, left));
  const top = Math.max(6, Math.min(wrap.height - h - 6, y - h / 2));
  card.classList.add("side");
  card.classList.toggle("side-left", !right);
  // 点とカードが重なるとき（狭い画面）は、矢印を出さない
  card.classList.toggle("no-tail", right ? left <= x || left - x > 60 : left + w >= x);
  card.style.left = left + "px";
  card.style.top = top + "px";
  card.style.setProperty("--tail-y", `${Math.max(14, Math.min(h - 14, y - top))}px`);
}

// 都市のカード（その都市の AQI・PM2.5・目安と、その国の画面へのボタン）
function openCityCard(c) {
  aqiOpen = c;
  closeMissionCard();
  let card = $("#city-card");
  if (!card) { card = el("div", { id: "city-card", class: "callout mission-card city-card", role: "dialog" }); $(".map-wrap").append(card); }
  const lv = aqiLevel(c.aqi);
  const country = state.byA2.get(c.a2);
  const d = state.aqiData;
  card.replaceChildren(...[
    el("button", { type: "button", class: "callout-close", "aria-label": L("閉じる", "Close"), onclick: closeCityCard }, "×"),
    el("div", { class: "mc-type" }, L("🌫 空気の質", "🌫 Air quality")),
    el("strong", {}, L(c.ja, c.en) + (c.home ? L("（首都）", " (capital)") : "")),
    country ? el("div", { class: "muted" }, cname(country)) : null,
    el("div", { class: "city-aqi" }, aqiBadge(c.aqi), c.pm25 != null ? el("span", { class: "muted" }, ` PM2.5 ${c.pm25} µg/m³`) : null),
    el("p", { class: "city-note" }, L(`目安：${lv.note[0]}`, `Guide: ${lv.note[1]}`)),
    d?.generated_at ? el("p", { class: "muted small mc-note" }, L(`${fmtDateTime(d.generated_at)} 時点の値（毎朝更新・予測値）`, `As of ${fmtDateTime(d.generated_at)} (updated daily, forecast data)`)) : null,
    city3dButton((x) => x.a2 === c.a2 && (x.en === c.en || x.alt?.includes(c.en))),
    el("div", { class: "city-air" }, el("span", { class: "muted small" }, L("近くの空港を探しています…", "Finding nearby airports…"))),
    country ? el("button", { type: "button", class: "callout-tour quiet", onclick: () => { closeCityCard(); location.hash = c.a2; } },
      L(`📰 ${cname(country)}のいまの値とニュース`, `📰 ${cname(country)}: live values and news`)) : null,
  ].filter(Boolean));
  card.hidden = false;
  $("#callout").hidden = true;
  placeAqiCities();
  fillCityAirports(card, c);
  makeRoomForCard(card, c.center);
}

// 国のカードの「ここへ行く」: その国の玄関口の空港（なければ首都にいちばん近い空港）を到着にして空港・路線タブを開く
async function goToCountryAirport(a2) {
  await Promise.all([loadAirports(), loadAirList()]).catch(() => null);
  let a = air.byIata.get(airports?.[a2]?.iata);
  if (!a && air.list) {
    const center = mainCenter(a2);
    const inCountry = air.list.filter((x) => x.a2 === a2);
    const pool = inCountry.length ? inCountry : air.list;
    if (center) a = d3.least(pool, (x) => d3.geoDistance(center, x.center));
    else a = inCountry.find((x) => x.size === 2) || inCountry[0];
  }
  if (!a) return;
  location.hash = `air-${air.from && air.from !== a ? air.from.iata : ""}-${a.iata}`;
}

// 公館のカードの「ここへ行く」: 公館の近くの空港を到着にして空港・路線タブを開く。
// 100 km 以内に大きな空港があればそこ（首都の小さな空港より国際線の多い空港を選ぶため）、なければいちばん近い空港
async function goToNearestAirport(center) {
  await loadAirList().catch(() => null);
  if (!air.list) return;
  const km = (x) => d3.geoDistance(center, x.center) * 6371;
  const big = air.list.filter((x) => x.size === 2 && km(x) <= 100);
  const a = d3.least(big.length ? big : air.list, km);
  if (a) location.hash = `air-${air.from && air.from !== a ? air.from.iata : ""}-${a.iata}`;
}

// 狭い画面で点の横にカードが入らないときは、地図を回して点を左のほうへ寄せる
function makeRoomForCard(card, center) {
  const wrap = card.parentNode.getBoundingClientRect();
  const [x, y] = projection(center);
  if (x + 16 + card.offsetWidth > wrap.width - 6 && x - 16 - card.offsetWidth < 6) {
    const want = Math.max(24, wrap.width - card.offsetWidth - 28);   // 点を置きたい横の位置
    const target = projection.invert([x + (wrap.width / 2 - want), wrap.height / 2 + (y - wrap.height / 2) * 0.3]);
    if (target && !Number.isNaN(target[0])) animateTo(target, zoomK);
  }
}

// 都市の近くの空港（定期便のある空港から近い順に3つ、400 km 以内）。押すと空港・路線タブにその空港を到着地として開く
async function fillCityAirports(card, c) {
  const box = card.querySelector(".city-air");
  let near = [];
  try {
    await loadAirList();
    near = air.list.map((a) => ({ a, km: Math.round(d3.geoDistance(c.center, a.center) * 6371) }))
      .filter((x) => x.km <= 400).sort((x, y) => x.km - y.km).slice(0, 3);
  } catch { /* 空港の一覧を読めなかった */ }
  if (aqiOpen !== c || !box.isConnected) return;
  const go = (a) => { closeCityCard(); location.hash = `air-${air.from && air.from !== a ? air.from.iata : ""}-${a.iata}`; };
  box.replaceChildren(...(near.length ? [
    el("button", { type: "button", class: "callout-tour", onclick: () => go(near[0].a) }, L(`✈ ここへ行く（${near[0].a.iata}）`, `✈ Go here (${near[0].a.iata})`)),
    el("div", { class: "muted small" }, L("近くの空港（押すとそこへの航路）", "Nearby airports (tap for a route)")),
    el("ul", { class: "city-airports" }, near.map(({ a, km }) => el("li", {},
      el("button", { type: "button", class: "linkish", onclick: () => go(a) }, `${a.iata} ${airportName(a)}`),
      el("span", { class: "muted" }, L(` 約${km} km`, ` ${km} km`))))),
  ] : [el("span", { class: "muted small" }, L("400 km 以内に定期便のある空港が見つかりません。", "No airports with scheduled flights within 400 km."))]));
  placeSideCard(card, c.center);
}
function closeCityCard() {
  const was = aqiOpen;
  aqiOpen = null;
  const card = $("#city-card");
  if (card) card.hidden = true;
  aqiLayer?.selectAll("g.aqi-pt").classed("open", false);
  if (was) placeCallout();
}
// 毎朝の首都の値（data/news/aqi.json）。まだないとき・読めないときは、各国の玄関口の空港の位置で、その場で取る
const ensureAqi = async () => (state.aqiData ??= (await loadJSON("data/news/aqi.json").catch(() => null)) || (await liveCapitalAqi()));
async function liveCapitalAqi() {
  await loadAirports();
  const pts = Object.entries(airports || {}).filter(([a2, ap]) => a2.length === 2 && ap && ap.lat != null);
  const countries = {};
  const chunks = [];
  for (let i = 0; i < pts.length; i += 50) chunks.push(pts.slice(i, i + 50));
  await Promise.all(chunks.map(async (chunk) => {
    try {
      const qs = new URLSearchParams({ latitude: chunk.map(([, ap]) => ap.lat).join(","), longitude: chunk.map(([, ap]) => ap.lon).join(","),
        current: "us_aqi,pm2_5,pm10", timezone: "GMT" });
      const r = await fetch(`${AQI_API}?${qs}`);
      if (!r.ok) return;
      const data = await r.json();
      (Array.isArray(data) ? data : [data]).forEach((row, k) => {
        const cur = row?.current;
        if (cur && cur.us_aqi != null) countries[chunk[k][0]] = { aqi: Math.round(cur.us_aqi), pm25: cur.pm2_5, pm10: cur.pm10, time: cur.time, live: true };
      });
    } catch { /* この組だけ取れなかった */ }
  }));
  return Object.keys(countries).length ? { generated_at: new Date().toISOString(), live: true, countries } : null;
}
const aqiBadge = (v) => { const l = aqiLevel(v); return el("span", { class: "aqi-badge", style: `background:${l.color};color:${l.ink}` }, `${Math.round(v)} ${L(l.ja, l.en)}`); };
function aqiText(c) {
  const v = aqiOf(c);
  if (!v) return L("空気の質のデータなし", "No air-quality data");
  const city = v.city ? L(v.city_ja || v.city, v.city) : L(`${cname(c)}（首都付近）`, `${cname(c)} (capital area)`);
  return L(`${city}の AQI ${v.aqi}（${aqiLevel(v.aqi).ja}）`, `${city}: AQI ${v.aqi} (${aqiLevel(v.aqi).en})`);
}

// 国の画面の「空気の質」: 首都と人口の多い都市（最大5か所）の今の値を取り直す。取れなければ毎朝の首都の値
function aqiSection(c) {
  const box = el("div", { class: "aqi-box" },
    el("h3", {}, L("🌫 空気の質（AQI）", "🌫 Air quality (AQI)"), el("span", { class: "count" }, L("読み込み中…", "Loading…"))));
  (async () => {
    const gaz = await loadJSON(`data/places/${c.a2}.json`).catch(() => null);
    const home = gaz && (gaz.places.find((p) => p.id === gaz.home) || gaz.places[0]);
    const others = gaz ? gaz.places.filter((p) => p !== home).sort((a, b) => (b.pop || 0) - (a.pop || 0)) : [];
    const pts = home ? [home, ...others].slice(0, 5) : [];
    let rows = null;
    if (pts.length) {
      try {
        const qs = new URLSearchParams({ latitude: pts.map((p) => p.lat).join(","), longitude: pts.map((p) => p.lon).join(","),
          current: "us_aqi,pm2_5", timezone: "auto" });
        const r = await fetch(`${AQI_API}?${qs}`);
        if (!r.ok) throw new Error(r.status);
        const data = await r.json();
        const list = Array.isArray(data) ? data : [data];
        rows = pts.map((p, i) => ({ p, cur: list[i]?.current })).filter((x) => x.cur && x.cur.us_aqi != null);
      } catch { rows = null; }
    }
    const head = box.querySelector(".count");
    if (rows?.length) {
      head.textContent = L(`いまの値・現地時刻 ${rows[0].cur.time.slice(11, 16)}`, `now · local time ${rows[0].cur.time.slice(11, 16)}`);
      box.append(el("ul", { class: "aqi-list" }, rows.map(({ p, cur }) => el("li", {},
        el("span", { class: "aqi-city" }, (p === home ? "★ " : "") + L(p.ja, p.en)), aqiBadge(cur.us_aqi),
        cur.pm2_5 != null ? el("span", { class: "muted" }, `PM2.5 ${Math.round(cur.pm2_5)} µg/m³`) : null))));
      const worst = aqiLevel(Math.max(...rows.map((x) => x.cur.us_aqi)));
      if (worst.max > 100) box.append(el("p", { class: "aqi-note" }, L(`目安：${worst.note[0]}`, `Guide: ${worst.note[1]}`)));
    } else {
      await ensureAqi();
      const v = aqiOf(c);
      if (v) {
        head.textContent = L("毎朝の首都の値（いまの値は取れませんでした）", "Capital, from the daily update (live data unavailable)");
        box.append(el("ul", { class: "aqi-list" }, el("li", {}, el("span", { class: "aqi-city" }, "★ " + (v.city ? L(v.city_ja || v.city, v.city) : cname(c))), aqiBadge(v.aqi),
          v.pm25 != null ? el("span", { class: "muted" }, `PM2.5 ${Math.round(v.pm25)} µg/m³`) : null)));
      } else {
        head.textContent = L("データを取れませんでした", "No data available");
      }
    }
    box.append(el("p", { class: "muted small" }, L("米国 EPA の AQI。データ: Open-Meteo（Copernicus CAMS の予測値、CC BY 4.0）。観測所の実測値とは違うことがあります。",
      "US EPA AQI. Data: Open-Meteo (Copernicus CAMS forecast, CC BY 4.0); may differ from station measurements."), " ",
      el("a", { href: "#aqi", class: "linkish" }, L("世界の地図で見る", "See the world map"))));
  })();
  return box;
}

// 地図を空気の質で塗っているときの右のパネル
function showAqiOverview() {
  const panel = $("#panel");
  const d = state.aqiData;
  const rows = state.countries.map((c) => ({ c, v: aqiOf(c) })).filter((x) => x.v).sort((a, b) => b.v.aqi - a.v.aqi);
  const item = ({ c, v }) => el("li", {},
    el("button", { onclick: () => { location.hash = c.a2; } }, cname(c)),
    el("span", { class: "aqi-rank-val" }, aqiBadge(v.aqi), v.city ? el("span", { class: "muted" }, " " + L(v.city_ja || v.city, v.city)) : null));
  const cities = aqiCities();
  const cityRows = cities ? [...cities].sort((a, b) => b.aqi - a.aqi) : null;
  const cityItem = (x) => el("li", {},
    el("button", { onclick: () => { location.hash = x.a2; } }, L(x.ja, x.en)),
    el("span", { class: "aqi-rank-val" }, aqiBadge(x.aqi), el("span", { class: "muted" }, " " + cname(state.byA2.get(x.a2)))));
  const med = aqiMedians();
  const medRows = med ? [...med].map(([a2, v]) => ({ c: state.byA2.get(a2), v })).filter((x) => x.c).sort((a, b) => b.v - a.v) : [];
  panel.replaceChildren(
    el("div", { class: "panel-head" },
      el("div", {}, el("h2", {}, L("🌫 空気の質（AQI）", "🌫 Air quality (AQI)")),
        el("div", { class: "muted" }, d?.live ? L(`各国の首都付近のいまの値・${fmtDateTime(d.generated_at)} に取得`, `Near each capital · fetched ${fmtDateTime(d.generated_at)}`)
          : d?.cities ? L(`主な都市の値・${fmtDateTime(d.generated_at)} 時点（毎朝更新）`, `Major cities · as of ${fmtDateTime(d.generated_at)} (updated daily)`)
          : d ? L(`各国の首都の値・${fmtDateTime(d.generated_at)} 時点（毎朝更新）`, `Capital cities · as of ${fmtDateTime(d.generated_at)} (updated daily)`)
          : L("データがまだありません（次の毎朝の収集から）", "No data yet (from the next daily update)"))),
      el("button", { class: "close", "aria-label": L("閉じる", "Close"), onclick: () => { location.hash = ""; } }, "×")),
    el("p", { class: "muted" }, L("国をタップすると、その国の主な都市の「いまの値」を表示します。", "Tap a country to see the current values for its main cities.")),
    el("ul", { class: "aqi-legend" }, AQI_LEVELS.map((l, i) => el("li", {},
      el("span", { class: "aqi-badge", style: `background:${l.color};color:${l.ink}` }, `${i ? AQI_LEVELS[i - 1].max + 1 : 0}${l.max === Infinity ? "+" : "–" + l.max}`),
      el("span", {}, el("b", {}, L(l.ja, l.en)), L(`：${l.note[0]}`, `: ${l.note[1]}`))))),
    ...(cityRows ? [
      el("p", { class: "muted" }, L(`地図の点は主な都市 ${cityRows.length.toLocaleString()} か所の値です（日本・米国・中国などは都道府県・州・省ごと）。点にマウスを重ねると都市名と値が出ます。国の色は、その国の都市の中央値です。`,
        `Dots show ${cityRows.length.toLocaleString()} major cities (by prefecture, state or province in Japan, the US, China and others). Hover a dot for its value. Countries are shaded by the median of their cities.`)),
      el("h3", {}, L("空気の悪い都市", "Worst air (cities)")),
      el("ol", { class: "rank" }, cityRows.slice(0, 15).map(cityItem)),
      el("h3", {}, L("空気の悪い国（都市の中央値）", "Worst air (countries, median of cities)")),
      el("ol", { class: "rank" }, medRows.slice(0, 10).map(({ c, v }) => el("li", {},
        el("button", { onclick: () => { location.hash = c.a2; } }, cname(c)), el("span", { class: "aqi-rank-val" }, aqiBadge(v))))),
      el("h3", {}, L("空気のきれいな国（都市の中央値）", "Cleanest air (countries, median of cities)")),
      el("ol", { class: "rank" }, medRows.slice(-10).reverse().map(({ c, v }) => el("li", {},
        el("button", { onclick: () => { location.hash = c.a2; } }, cname(c)), el("span", { class: "aqi-rank-val" }, aqiBadge(v))))),
    ] : [
      rows.length ? el("h3", {}, L("空気の悪い首都", "Worst air (capitals)")) : null,
      rows.length ? el("ol", { class: "rank" }, rows.slice(0, 15).map(item)) : null,
      rows.length ? el("h3", {}, L("空気のきれいな首都", "Cleanest air (capitals)")) : null,
      rows.length ? el("ol", { class: "rank" }, rows.slice(-10).reverse().map(item)) : null,
    ]),
    el("p", { class: "muted small" }, L("米国 EPA の AQI（PM2.5・PM10・オゾンなどから計算）。データ: Open-Meteo Air Quality API（Copernicus CAMS の予測値、CC BY 4.0）。観測所の実測値とは違うことがあります。",
      "US EPA AQI (from PM2.5, PM10, ozone, etc.). Data: Open-Meteo Air Quality API (Copernicus CAMS forecast, CC BY 4.0); may differ from station measurements.")),
    disclaimer());
}

/* ---------- 見出しの日本語訳（パソコン版 Chrome の内蔵翻訳。無料・端末内で処理） ---------- */
let tr = { ready: false, translators: new Map(), detector: null, done: new Map(), queue: Promise.resolve() };
const hasKana = (t) => /[\u3040-\u30ff]/.test(t);
// 日本語表示では英語などの見出しを日本語に、英語表示では日本語の見出しを英語に訳す
const trSource = () => L("en", "ja");

async function initTranslation() {
  tr = { ready: false, translators: new Map(), detector: null, done: new Map(), queue: Promise.resolve(), lang: state.lang };
  const btn = $("#translate-btn");
  btn.disabled = false;
  btn.hidden = true;
  btn.title = "";
  btn.textContent = L("見出しを日本語に訳す", "Translate Japanese headlines");
  // 使えない理由を画面に出す（何も表示されないと、壊れているのか分からないため）
  const note = (text) => { btn.hidden = false; btn.disabled = true; btn.textContent = text; btn.title = L(TRANSLATE_HELP, TRANSLATE_HELP_EN); };
  if (!("Translator" in self)) return NATIVE ? undefined : note(L("見出しの翻訳：このブラウザは未対応", "Translation: not supported in this browser"));
  const status = await Translator.availability({ sourceLanguage: trSource(), targetLanguage: state.lang }).catch(() => "unavailable");
  if (tr.lang !== state.lang) return; // 確認中に言語が切り替わった
  if (status === "unavailable") return note(L("見出しの翻訳：この端末では使えません", "Translation: not available on this device"));
  if (status === "available") {
    return enableTranslation().catch((e) => { console.error(e); note(L("見出しの翻訳を開始できませんでした", "Could not start translation")); });
  }
  // 初回は翻訳モデルのダウンロードが必要。ブラウザの決まりでボタン操作から始める
  btn.hidden = false;
  btn.onclick = async () => {
    btn.disabled = true;
    btn.textContent = L("翻訳モデルを準備中…", "Preparing translation…");
    try {
      await enableTranslation((p) => { btn.textContent = `${L("翻訳モデルを準備中…", "Preparing translation…")} ${Math.round(p * 100)}%`; });
      btn.hidden = true;
    } catch (e) {
      console.error(e);
      note(L("翻訳を使えませんでした（もう一度読み込んでください）", "Translation failed (please reload)"));
    }
  };
}
const TRANSLATE_HELP = "パソコン版 Google Chrome（バージョン138以降）で見ると、見出しを無料で日本語に訳せます。スマホ・Safari・Firefox では原文のままです。";
const TRANSLATE_HELP_EN = "In desktop Google Chrome (version 138 or later), Japanese headlines can be translated for free. Other browsers show the original text.";

async function enableTranslation(onProgress) {
  const monitor = onProgress ? (m) => m.addEventListener("downloadprogress", (e) => onProgress(e.loaded)) : undefined;
  const src = trSource();
  tr.translators.set(src, await Translator.create({ sourceLanguage: src, targetLanguage: state.lang, monitor }));
  // 動画タイトルなど言語が分からない見出し用（使えなければ英語とみなす）
  if (state.lang === "ja" && "LanguageDetector" in self) tr.detector = await LanguageDetector.create().catch(() => null);
  tr.ready = true;
  if (state.mode === "air") showAirPanel();
  else if (tour) showTourCard();
  else if (state.selected) showCountry(state.selected);
  else if (state.disease) showDisease(state.disease);
  else if (state.aqiMode) showAqiOverview();
  else showOverview();
}

async function translatorFor(lang) {
  if (lang === state.lang) return null;
  if (!tr.translators.has(lang)) {
    // 最初の言語以外は、モデルが既に端末にある言語だけ使う（新規ダウンロードはボタン操作が必要なため）
    const ok = await Translator.availability({ sourceLanguage: lang, targetLanguage: state.lang }).catch(() => "unavailable");
    tr.translators.set(lang, ok === "available" ? Translator.create({ sourceLanguage: lang, targetLanguage: state.lang }) : null);
  }
  return tr.translators.get(lang);
}

async function translateText(text, lang) {
  if (!tr.done.has(text)) {
    tr.done.set(text, (async () => {
      let src = lang;
      if (!src && tr.detector) src = (await tr.detector.detect(text))[0]?.detectedLanguage;
      const t = await translatorFor(src || "en");
      return t ? (await t).translate(text) : null;
    })().catch(() => null));
  }
  return tr.done.get(text);
}

// node に見出しを表示し、表示言語と違う言語なら訳して差し替える。訳せたら原文を onOriginal で添える
function setHeadline(node, item, onOriginal) {
  const isJa = item.lang === "ja" || hasKana(item.title);
  if (state.lang === "ja" && item.title_ja) { node.textContent = item.title_ja; onOriginal?.(item.title, true); return; }
  node.textContent = item.title;
  if (!tr.ready || (state.lang === "ja" ? isJa : !isJa)) return;
  const mine = tr;
  // 一度に大量に訳すと重くなるので順番に処理する
  tr.queue = tr.queue.then(() => translateText(item.title, isJa ? "ja" : item.lang)).then((out) => {
    if (out && node.isConnected && mine === tr) { node.textContent = out; onOriginal?.(item.title, true); }
  });
}

/* ---------- ワールドツアー（今日のハイライトを乗り物で巡る） ---------- */
// 種類: 世界一周（東京発着・飛行機）、地域めぐり（飛行機）、国内（どの国でも。国の画面から始める）
const TOUR_HOME = "JP";
const TOUR_STOPS = 7;          // 立ち寄る場所の数
const TOUR_STAY_MS = 30000;    // 1か所に滞在する時間（自動で次へ進む。国歌も聞けるよう約30秒）
const TOUR_NEWS = 6;           // 1か所で見せるニュースの数（残りは「すべて見る」で開く）
const TOUR_PER_REGION = 3;     // 世界一周で同じ地域ばかりにならないよう、1地域から選ぶ国の上限
// 国内ツアーの出発地の呼び名（ほかの国は data/places の首都の名前を使う）
const DOMESTIC = { JP: { startJa: "東京駅", startEn: "Tokyo Station" }, CN: { startJa: "北京", startEn: "Beijing" } };
const isCountryKind = (kind) => /^[A-Z]{2}$/.test(kind);
// 病気をめぐるツアーは "d-<病名のキー>"（地図の #d-<キー> と同じ）
const tourDisease = (kind) => (kind?.startsWith("d-") ? DISEASE_BY_KEY.get(kind.slice(2)) || null : null);
const TOUR_DISEASE_DAYS = 14;
const TOUR_MINE_DAYS = 7;      // 登録した場所のツアーで使うニュースの期間  // 病気の分布と同じ期間のニュースを使う
// 空港の名前（日本語名がない空港は「International Airport」→「国際空港」のように置き換える）
const airportName = (a) => L(a.ja || a.en.replace(/ International Airport$/, "国際空港").replace(/ Airport$/, "空港"), a.en);
let airports = null;
const loadAirports = async () => (airports ??= await loadJSON("data/airports.json").catch(() => ({})));
const NO_DOMESTIC_TOUR = new Set(["AQ", "HM", "IO"]);  // 地名データがない（人の住む町がない）
const DOMESTIC_MIN_STOPS = 4;  // 地名の分かるニュースが少ない国は、大きな都市を足してこの数まで巡る
// 乗り物の絵（真上から見た姿・進行方向が上・原点が中心）。このアプリで描いたもの
// body: 本体の SVG、shadow: 影に使う輪郭、len: 長さ（列車の車両の間隔に使う）
const TRAIN_LIVERY = {
  shinkansen: { body: "#f6f7f9", line: "#1d4f9c", roof: "#d9dee5" },  // 白に青い帯
  local: { body: "#d5dadf", line: "#2e9d4a", roof: "#b7bec6" },       // 銀色に緑の帯
  rail: { body: "#f4f5f6", line: "#c8102e", roof: "#d6dadf" },        // 白に赤い帯
};
function trainCar(kind, part) {
  const c = TRAIN_LIVERY[kind];
  const nose = kind === "shinkansen" ? 6 : kind === "rail" ? 4 : 1.2;   // 先頭の鼻の長さ
  const w = 3, h = 8;
  const outline = part === "head"
    ? `M0,${-h} C${w * 0.9},${-h + 0.3} ${w},${-h + nose * 0.6} ${w},${-h + nose} L${w},${h - 0.6} Q${w},${h} ${w - 0.6},${h} L${-w + 0.6},${h} Q${-w},${h} ${-w},${h - 0.6} L${-w},${-h + nose} C${-w},${-h + nose * 0.6} ${-w * 0.9},${-h + 0.3} 0,${-h}Z`
    : `M${-w + 0.8},${-h} L${w - 0.8},${-h} Q${w},${-h} ${w},${-h + 0.8} L${w},${h - 0.8} Q${w},${h} ${w - 0.8},${h} L${-w + 0.8},${h} Q${-w},${h} ${-w},${h - 0.8} L${-w},${-h + 0.8} Q${-w},${-h} ${-w + 0.8},${-h}Z`;
  const glass = part === "head"
    ? (kind === "local" ? `<rect x="${-w + 0.6}" y="${-h + 0.4}" width="${2 * w - 1.2}" height="1.6" rx="0.5" fill="#26313d"/>`
      : `<ellipse cx="0" cy="${-h + nose * 0.75}" rx="${w * 0.55}" ry="${nose * 0.22 + 0.6}" fill="#26313d"/>`)
    : "";
  const top = part === "head" ? -h + nose + 0.5 : -h + 1;
  return {
    len: 2 * h + 1,
    shadow: outline,
    body: `<path d="${outline}" fill="${c.body}" stroke="#5d6874" stroke-width="0.4"/>`
      + `<rect x="${-w}" y="${top}" width="0.7" height="${h - top - 0.4}" fill="${c.line}"/>`
      + `<rect x="${w - 0.7}" y="${top}" width="0.7" height="${h - top - 0.4}" fill="${c.line}"/>`
      + `<rect x="${-w + 1.2}" y="${top + 1}" width="${2 * w - 2.4}" height="${h - top - 2.2}" rx="0.6" fill="${c.roof}"/>`
      + (part === "mid" ? `<rect x="-1.2" y="-2" width="2.4" height="4" fill="#7d8792"/><path d="M-1.4,-1.5 L1.4,1.5 M-1.4,1.5 L1.4,-1.5" stroke="#4b5560" stroke-width="0.35"/>` : "")
      + glass,
  };
}
const VEHICLE_ART = {
  plane: (() => {
    const fus = "M0,-17 C1.6,-17 2.3,-14.5 2.3,-11 L2.3,11 L0.9,16.5 L-0.9,16.5 L-2.3,11 L-2.3,-11 C-2.3,-14.5 -1.6,-17 0,-17Z";
    const wings = "M2.2,-3 L16.5,5.2 L16.5,7.2 L2.2,3.2Z M-2.2,-3 L-16.5,5.2 L-16.5,7.2 L-2.2,3.2Z";
    const tail = "M1.8,10.5 L7.5,14.6 L7.5,15.9 L1.2,14.6Z M-1.8,10.5 L-7.5,14.6 L-7.5,15.9 L-1.2,14.6Z";
    return {
      len: 34,
      shadow: `${fus} ${wings} ${tail}`,
      trail: `<path d="M6.5,4 L6.5,46 M-6.5,4 L-6.5,46" stroke="url(#tour-fade)" stroke-width="1.6" stroke-linecap="round"/>`,
      body: `<path d="${wings}" fill="#dfe4ea" stroke="#7b8794" stroke-width="0.4"/>`
        + `<rect x="5.6" y="-1" width="2.2" height="4.4" rx="1" fill="#8e99a5"/><rect x="-7.8" y="-1" width="2.2" height="4.4" rx="1" fill="#8e99a5"/>`
        + `<path d="${tail}" fill="#dfe4ea" stroke="#7b8794" stroke-width="0.4"/>`
        + `<path d="${fus}" fill="#f7f8fa" stroke="#7b8794" stroke-width="0.45"/>`
        + `<path d="M0,9 L0,16" stroke="#1f5fa8" stroke-width="1.5" stroke-linecap="round"/>`
        + `<path d="M-1.5,-13.6 Q0,-14.8 1.5,-13.6 L1.3,-12.6 Q0,-13.4 -1.3,-12.6Z" fill="#26313d"/>`,
    };
  })(),
  car: (() => {
    const o = "M-3.6,-7.4 Q-3.6,-9 -2,-9 L2,-9 Q3.6,-9 3.6,-7.4 L3.8,7.6 Q3.8,9 2.2,9 L-2.2,9 Q-3.8,9 -3.8,7.6Z";
    return {
      len: 18, shadow: o,
      body: `<path d="${o}" fill="#c62828" stroke="#5b1010" stroke-width="0.4"/>`
        + `<path d="M-3,-3.6 L3,-3.6 L2.5,-1.2 L-2.5,-1.2Z" fill="#26313d"/><path d="M-2.6,4.4 L2.6,4.4 L3,6.2 L-3,6.2Z" fill="#26313d"/>`
        + `<rect x="-2.5" y="-1.2" width="5" height="5.6" rx="0.6" fill="#a61f1f"/>`
        + `<rect x="-3" y="-8.7" width="1.5" height="0.9" rx="0.3" fill="#fff6c8"/><rect x="1.5" y="-8.7" width="1.5" height="0.9" rx="0.3" fill="#fff6c8"/>`
        + `<rect x="-4.6" y="-2.4" width="1" height="0.8" fill="#5b1010"/><rect x="3.6" y="-2.4" width="1" height="0.8" fill="#5b1010"/>`,
    };
  })(),
  // 救急車: 白い車体に赤い帯と赤十字、屋根に赤と青の回転灯（走っている間は点滅する）
  ambulance: (() => {
    const o = "M-4,-8.4 Q-4,-10 -2.4,-10 L2.4,-10 Q4,-10 4,-8.4 L4.1,9 Q4.1,10 3.1,10 L-3.1,10 Q-4.1,10 -4.1,9Z";
    return {
      len: 20, shadow: o,
      body: `<path d="${o}" fill="#fbfbfb" stroke="#6b7480" stroke-width="0.45"/>`
        + `<path d="M-3.4,-6.6 L3.4,-6.6 L2.9,-4.4 L-2.9,-4.4Z" fill="#26313d"/>`
        + `<rect x="-4.1" y="-3" width="0.8" height="12" fill="#d32f2f"/><rect x="3.3" y="-3" width="0.8" height="12" fill="#d32f2f"/>`
        + `<rect x="-3" y="-3.6" width="2.9" height="1.5" rx="0.4" class="siren siren-a" fill="#e53935"/>`
        + `<rect x="0.1" y="-3.6" width="2.9" height="1.5" rx="0.4" class="siren siren-b" fill="#1e63d6"/>`
        + `<path d="M-0.9,0.4 h1.8 v1.9 h1.9 v1.8 h-1.9 v1.9 h-1.8 v-1.9 h-1.9 v-1.8 h1.9Z" fill="#d32f2f"/>`
        + `<rect x="-3.2" y="-9.7" width="1.4" height="0.9" rx="0.3" fill="#fff6c8"/><rect x="1.8" y="-9.7" width="1.4" height="0.9" rx="0.3" fill="#fff6c8"/>`,
    };
  })(),
  jeep: (() => {
    const o = "M-4,-8.6 L4,-8.6 L4.2,8.4 L-4.2,8.4Z";
    return {
      len: 18, shadow: `${o} M0,10.6 m-2,0 a2,2 0 1,0 4,0 a2,2 0 1,0 -4,0`,
      body: `<path d="${o}" fill="#7a6a3c" stroke="#3b3320" stroke-width="0.4"/>`
        + `<rect x="-3.4" y="-4.8" width="6.8" height="1.8" fill="#26313d"/>`
        + `<rect x="-3.4" y="-2.6" width="6.8" height="9.4" rx="0.4" fill="#8a7a48"/>`
        + `<path d="M-2.6,-1.6 L-2.6,6.2 M0,-1.6 L0,6.2 M2.6,-1.6 L2.6,6.2" stroke="#3b3320" stroke-width="0.45"/>`
        + `<circle cx="0" cy="10" r="2" fill="#2a2a2a"/><circle cx="0" cy="10" r="0.9" fill="#777"/>`
        + `<rect x="-3.4" y="-8.4" width="1.4" height="0.9" fill="#fff6c8"/><rect x="2" y="-8.4" width="1.4" height="0.9" fill="#fff6c8"/>`,
    };
  })(),
  ferry: (() => {
    const hull = "M0,-20 C4.6,-14 6,-8 6,-2 L6,17 Q6,19 4,19 L-4,19 Q-6,19 -6,17 L-6,-2 C-6,-8 -4.6,-14 0,-20Z";
    return {
      len: 40, shadow: hull, wake: true,
      body: `<path d="${hull}" fill="#1f4e8c" stroke="#0e2a4f" stroke-width="0.45"/>`
        + `<path d="M0,-17 C3.6,-12 4.8,-7 4.8,-2 L4.8,16.6 L-4.8,16.6 L-4.8,-2 C-4.8,-7 -3.6,-12 0,-17Z" fill="#eef1f4"/>`
        + `<rect x="-4" y="-6" width="8" height="18" rx="1.2" fill="#ffffff" stroke="#b9c2cc" stroke-width="0.4"/>`
        + `<path d="M-3.2,-3 L3.2,-3 M-3.2,0 L3.2,0 M-3.2,3 L3.2,3 M-3.2,6 L3.2,6" stroke="#9fb3c8" stroke-width="0.5"/>`
        + `<rect x="-1.6" y="7.6" width="3.2" height="2.8" rx="1" fill="#d32f2f"/><rect x="-1.6" y="7.6" width="3.2" height="0.9" fill="#26313d"/>`
        + `<rect x="-3.4" y="-5.4" width="6.8" height="1.4" fill="#26313d"/>`,
    };
  })(),
  ship: (() => {
    const hull = "M0,-21 C4.8,-15 6.2,-9 6.2,-3 L6.2,18 Q6.2,20 4.2,20 L-4.2,20 Q-6.2,20 -6.2,18 L-6.2,-3 C-6.2,-9 -4.8,-15 0,-21Z";
    const box = (x, y, col) => `<rect x="${x}" y="${y}" width="2.6" height="4.6" fill="${col}" stroke="#2b2f33" stroke-width="0.25"/>`;
    const cols = ["#d9622b", "#2a6fb0", "#3f8f4e", "#b8322b", "#e0b33a", "#2a6fb0"];
    let boxes = "";
    for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) boxes += box(-4.9 + k * 2.5, -11 + r * 5, cols[(r * 3 + k) % cols.length]);
    return {
      len: 42, shadow: hull, wake: true,
      body: `<path d="${hull}" fill="#7a2a22" stroke="#3c1410" stroke-width="0.45"/>`
        + `<path d="M0,-18.5 C3.8,-13.5 5,-8.5 5,-3 L5,18.6 L-5,18.6 L-5,-3 C-5,-8.5 -3.8,-13.5 0,-18.5Z" fill="#46505a"/>`
        + boxes
        + `<rect x="-4.6" y="10.4" width="9.2" height="5.4" rx="0.6" fill="#f2f2f2" stroke="#9aa3ad" stroke-width="0.35"/>`
        + `<rect x="-4.6" y="10.4" width="9.2" height="1.2" fill="#26313d"/><rect x="-0.9" y="13" width="1.8" height="2.4" fill="#d32f2f"/>`,
    };
  })(),
};
for (const k of ["shinkansen", "local", "rail"]) {
  VEHICLE_ART[`${k}:head`] = trainCar(k, "head");
  VEHICLE_ART[`${k}:mid`] = trainCar(k, "mid");
}
const TRAIN_CARS = 2;   // 列車の両数（先頭と最後尾。増やすと間に中間車が入る）
// 乗り物の種類: 名前・絵文字・ルート線の描き方（絵は VEHICLE_ART の同じ名前のもの）（air=破線、rail=線路、road=実線、sea=点線）
const VEHICLES = {
  plane: { ja: "飛行機", en: "plane", emoji: "✈️", line: "air" },
  shinkansen: { ja: "新幹線", en: "Shinkansen", emoji: "🚄", line: "rail" },
  local: { ja: "電車", en: "train", emoji: "🚃", line: "rail" },
  rail: { ja: "高速鉄道", en: "high-speed rail", emoji: "🚄", line: "rail" },
  car: { ja: "車", en: "car", emoji: "🚗", line: "road" },
  ambulance: { ja: "救急車", en: "ambulance", emoji: "🚑", line: "road" },
  jeep: { ja: "四輪駆動車", en: "4x4", emoji: "🚙", line: "road" },
  ferry: { ja: "フェリー", en: "ferry", emoji: "⛴️", line: "sea" },
  ship: { ja: "船", en: "boat", emoji: "🚢", line: "sea" },
};
// 新幹線の駅がある都道府県（国内ツアーで新幹線を使うかの目安）
const SHINKANSEN_PREFS = new Set(["01", "02", "03", "04", "05", "06", "07", "09", "10", "11", "13", "14", "15", "16", "17", "18",
  "20", "21", "22", "23", "25", "26", "27", "28", "33", "34", "35", "40", "41", "42", "43", "46"]);
const SHIKOKU = new Set(["36", "37", "38", "39"]);
// 島国（近い国どうしは船で渡る）
const ISLAND_NATIONS = new Set(["ID", "PH", "LK", "MV", "FJ", "PG", "SB", "VU", "WS", "TO", "KI", "MH", "FM", "PW", "NR", "TV", "CU", "JM",
  "HT", "DO", "BS", "TT", "BB", "GD", "LC", "VC", "AG", "DM", "KN", "CV", "ST", "KM", "MU", "SC", "MG", "IS", "GL", "NZ", "MT", "CY", "BH"]);

// 区間ごとに、距離と土地柄に合う乗り物を選ぶ。車で行く先に病気のニュースがあれば救急車で駆けつける
function chooseVehicle(kind, from, to) {
  const v = baseVehicle(kind, from, to);
  return v === "car" && to.tags?.length ? "ambulance" : v;
}

function baseVehicle(kind, from, to) {
  const km = d3.geoDistance(from.center, to.center) * 6371;
  if (kind === "JP") {
    const a = from.place?.id, b = to.place?.id;
    if (a === "47" || b === "47" || km > 1000) return "plane";        // 沖縄・遠距離は飛行機
    if (SHIKOKU.has(a) !== SHIKOKU.has(b)) return "ferry";             // 四国との行き来は船
    if (km < 90) return "car";                                         // 近いところは車
    if (km >= 150 && SHINKANSEN_PREFS.has(a) && SHINKANSEN_PREFS.has(b)) return "shinkansen";
    return "local";
  }
  if (kind === "CN") {
    const ids = [from.place?.id, to.place?.id];
    if (ids.includes("HI")) return ids.includes("GD") || ids.includes("GX") ? "ferry" : "plane"; // 海南島
    if (ids.includes("XZ") || ids.includes("XJ") || km > 1500) return "plane";
    return "rail";
  }
  if (isCountryKind(kind)) {
    // そのほかの国の国内: 遠ければ飛行機、島国は船、鉄道の国は電車、アフリカ・南米は四輪駆動車、近ければ車
    if (km > 900) return "plane";
    if (km < 60) return "car";
    if (ISLAND_NATIONS.has(kind) && !["CU", "IS", "MG", "NZ", "LK", "CY", "JM", "HT", "DO"].includes(kind)) return "ferry";
    const reg = state.byA2.get(kind)?.region;
    if (reg === "europe" || ["KR", "TW", "IN", "RU", "UZ", "KZ", "TR", "EG", "MA"].includes(kind)) return "rail";
    if (reg === "africa" || reg === "south_america") return "jeep";
    return "car";
  }
  // 登録した場所のツアーで、近い所（成田から東京都など）は車で行く
  if (kind === "mine" && km < 300) return "car";
  // 世界一周・地域・病気のツアーは国から国への移動なので、いつも飛行機（空港に降りる）
  return "plane";
}
const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
let tour = null;

// 病気の分布や地域を見ているときは、ツアーのボタンでその病気・地域のツアーを始める
function contextTour() {
  if (state.disease) return { kind: `d-${DISEASE_KEY.get(state.disease)}`, label: L(`✈ ${state.disease}をめぐるツアー`, `✈ ${dname(state.disease)} tour`) };
  if (state.region && state.region !== "all" && !state.selected) return { kind: state.region, label: L(`✈ ${rname(state.region)}のツアー`, `✈ ${rname(state.region)} tour`) };
  return null;
}

function tourButtonLabel() {
  const btn = $("#tour-btn");
  const ctx = contextTour();
  btn.textContent = tour ? L("✈ ツアーを終える", "✈ End tour") : ctx ? ctx.label : L("✈ ワールドツアー", "✈ World tour");
  btn.setAttribute("aria-pressed", String(!!tour));
  btn.setAttribute("aria-expanded", String(!$("#tour-menu").hidden));
}

// ツアーの種類を選ぶメニュー
function toggleTourMenu(open = $("#tour-menu").hidden) {
  const menu = $("#tour-menu");
  if (open) {
    const item = (kind, label, sub) => el("button", { type: "button", role: "menuitem", onclick: () => { toggleTourMenu(false); startTour(kind); } },
      el("span", {}, label), sub ? el("span", { class: "muted" }, sub) : null);
    const mine = alertEntries();
    menu.replaceChildren(...[
      mine.length ? item("mine", L("📌 登録した場所をめぐる", "📌 Your registered places"), L(`東京発着・${mine.length} か所`, `From Tokyo, ${mine.length} places`)) : null,
      item("world", L("世界一周", "Around the world"), L("東京発着・7か国", "From Tokyo, 7 countries")),
      el("div", { class: "tour-menu-label" }, L("地域をめぐる", "By region")),
      ...REGIONS.filter(([id]) => id !== "all").map(([id]) => item(id, rname(id))),
      el("div", { class: "tour-menu-label" }, L("国内をめぐる", "Within a country")),
      item("JP", L("日本国内", "Within Japan"), L("新幹線・電車・車・船", "Shinkansen, train, car, ferry")),
      item("CN", L("中国国内", "Within China"), L("高速鉄道・飛行機・船", "Rail, plane, ferry")),
      el("div", { class: "tour-menu-label" }, L("病気をめぐる", "By disease")),
      ...(state.dz ? diseaseTotals().slice(0, 5).map(([k, t]) => item(`d-${DISEASE_KEY.get(k)}`, L(`${k}`, dname(k)),
        L(`報道のある国 ${t.countries} か国`, per(t.countries, "", "country", "countries").trim() + " in the news")))
        : [el("p", { class: "tour-menu-hint muted" }, L("読み込み中…", "Loading…"))]),
      el("p", { class: "tour-menu-hint muted" }, L("ほかの国は、地図で国をクリックして「この国の国内ツアー」から始められます。",
        "For any other country, click it on the map and choose \u201cTour this country\u201d."))].filter(Boolean));
  }
  menu.hidden = !open;
  tourButtonLabel();
  // 病名の集計がまだなら、集計してからメニューを作り直す
  if (open && !state.dz) ensureDiseaseCounts().then(() => { if (!menu.hidden) toggleTourMenu(true); });
  if (open) menu.querySelector("button")?.focus();
}

// 国の記事データ（アーティファクト版は同梱データや GitHub から読む関数に置き換える）
async function countryData(a2) { return loadJSON(`data/news/${a2}.json`); }

// 海外領土で中心がずれないよう、国の中で最も広い陸地の中心を使う
function mainCenter(a2) {
  let best = null, bestArea = -1;
  for (const f of paths.filter((x) => countryOf(x)?.a2 === a2).data()) {
    const g = f.geometry;
    const polys = g.type === "MultiPolygon" ? g.coordinates.map((c) => ({ type: "Polygon", coordinates: c })) : [g];
    for (const poly of polys) {
      const a = d3.geoArea(poly);
      if (a > bestArea && a < 2 * Math.PI) { bestArea = a; best = poly; }
    }
  }
  return best ? d3.geoCentroid(best) : null;
}

const tourSince = (hours) => Date.parse(state.index?.generated_at || 0) - hours * 3600e3;
// 医療の話題に絞る: 病名タグか公的機関（WHO・CDC など）の記事だけを使う。事件・政治などで埋まらないように
const isHealth = (n) => n.tags?.length || n.official;

// 今日のハイライト（国）: 最新の収集から36時間以内に、病名か公的機関の記事がある国
// 病気をめぐるツアーは、直近14日にその病名のニュースが出た国（日本も含む）
async function pickCountries(region, disease = null) {
  const idx = state.index?.countries || {};
  const since = tourSince(disease ? TOUR_DISEASE_DAYS * 24 : 36);
  const wanted = disease ? (n) => n.tags?.includes(disease) : isHealth;
  // 索引で病名の話題がある国を先に、次に記事の多い国を候補にする
  const cands = disease
    ? [...(await ensureDiseaseCounts())].map(([a2, m]) => [a2, m.get(disease) || 0]).filter(([a2, n]) => n > 0 && a2 !== "AQ")
      .sort((a, b) => b[1] - a[1]).slice(0, 30).map(([a2]) => a2)
    : Object.entries(idx)
      .filter(([a2, v]) => v.news > 0 && a2 !== "AQ" && (region ? state.byA2.get(a2)?.region === region : a2 !== TOUR_HOME))
      .sort((a, b) => (b[1].tags?.length ? 1 : 0) - (a[1].tags?.length ? 1 : 0) || b[1].news - a[1].news)
      .slice(0, 40).map(([a2]) => a2);
  const rows = (await Promise.all(cands.map(async (a2) => {
    const data = await countryData(a2).catch(() => null);
    if (!data) return null;
    const fresh = (data.news || []).filter((n) => n.date && Date.parse(n.date) >= since && wanted(n));
    const tags = new Set(fresh.flatMap((n) => n.tags || []));
    const score = fresh.length + 2 * fresh.filter((n) => n.official).length + 1.5 * tags.size;
    return { a2, data, fresh, tags: [...tags], score, center: mainCenter(a2) };
  }))).filter((r) => r && r.fresh.length && r.center).sort((a, b) => b.score - a.score);
  const perRegion = new Map();
  const picks = [];
  for (const r of rows) {
    const reg = state.byA2.get(r.a2)?.region;
    if (!region && !disease && (perRegion.get(reg) || 0) >= TOUR_PER_REGION) continue;
    perRegion.set(reg, (perRegion.get(reg) || 0) + 1);
    picks.push(r);
    if (picks.length === (region ? 6 : TOUR_STOPS)) break;
  }
  return picks;
}

// 国内のハイライト: 国内ニュースの見出しに出た都道府県・州・都市ごとに記事を振り分ける
// 日本・中国は国内ニュースを別に集めているので直近3日、ほかの国は国の記事から直近7日を使う
async function pickPlaces(a2) {
  const gaz = await loadJSON(`data/places/${a2}.json`);
  const curated = !!DOMESTIC[a2];
  const days = curated ? 3 : 7;
  const since = tourSince(days * 24);
  const pool = new Map();
  const add = (n, ok) => { if (ok && n.date && Date.parse(n.date) >= since && !pool.has(n.link)) pool.set(n.link, n); };
  // 国内ツアー用に集めた医療ニュースと国の記事（医療の検索で集めたもの）はそのまま、世界のニュースは医療の話題だけ使う
  (await countryData(`domestic-${a2}`).catch(() => null))?.news?.forEach((n) => add(n, true));
  (await countryData(a2).catch(() => null))?.news?.forEach((n) => add(n, !curated || isHealth(n)));
  (state.index?.global?.news || []).forEach((n) => add(n, n.countries?.includes(a2) && isHealth(n)));
  const byAlias = new Map();
  for (const pl of gaz.places) for (const al of [...pl.aliases_ja, ...pl.aliases_en]) byAlias.set(al, pl);
  // 長い地名を先に試す（「東京都」の中の「京都」を京都府と取り違えない）
  const re = byAlias.size ? new RegExp([...byAlias.keys()].sort((x, y) => y.length - x.length)
    .map((al) => (/^[\x00-\x7f]+$/.test(al) ? `\\b${al.replace(/[.*+?^${}()|[\]\\']/g, "\\$&")}\\b` : al)).join("|"), "g") : null;
  const hits = new Map();
  const used = new Set();
  for (const n of re ? pool.values() : []) {
    const seen = new Set();
    for (const m of `${n.title} ${n.title_ja || ""}`.matchAll(re)) {
      const pl = byAlias.get(m[0]);
      if (seen.has(pl.id)) continue;
      seen.add(pl.id);
      used.add(n.link);
      if (!hits.has(pl.id)) hits.set(pl.id, { place: pl, fresh: [] });
      hits.get(pl.id).fresh.push(n);
    }
  }
  const byDate = (x, y) => (y.date || "").localeCompare(x.date || "");
  const rows = [...hits.values()].map((h) => {
    h.fresh.sort(byDate);
    const tags = new Set(h.fresh.flatMap((n) => n.tags || []));
    return { ...h, key: h.place.id, tags: [...tags], center: [h.place.lon, h.place.lat], score: h.fresh.length + 1.5 * tags.size };
  }).sort((x, y) => y.score - x.score).slice(0, TOUR_STOPS);
  // 地名の分かるニュースが少ないときは、大きな都市を足して国全体のニュースを順に紹介する（日本・中国は足さない）
  if (!curated && rows.length < DOMESTIC_MIN_STOPS) {
    const rest = [...pool.values()].filter((n) => !used.has(n.link)).sort((x, y) => (isHealth(y) ? 1 : 0) - (isHealth(x) ? 1 : 0) || byDate(x, y));
    const extra = gaz.places.filter((pl) => !hits.has(pl.id)).sort((x, y) => (y.pop || 0) - (x.pop || 0))
      .slice(0, Math.max(0, Math.min(DOMESTIC_MIN_STOPS, gaz.places.length) - rows.length));
    const share = Math.max(1, Math.min(TOUR_NEWS, Math.ceil(rest.length / Math.max(1, extra.length))));
    extra.forEach((pl, k) => {
      const fresh = rest.slice(k * share, (k + 1) * share);
      if (!fresh.length) return;
      const tags = [...new Set(fresh.flatMap((n) => n.tags || []))];
      rows.push({ place: pl, fresh, key: pl.id, tags, center: [pl.lon, pl.lat], score: 0, general: true });
    });
  }
  const home = gaz.places.find((pl) => pl.id === gaz.home) || gaz.places[0];
  return { home, rows, days, places: gaz.places.length };
}

// 出発地から、いちばん近い場所へ順に進む（簡単な最近傍法の経路）
function orderRoute(start, picks) {
  const left = picks.slice();
  const route = [];
  let here = start;
  while (left.length) {
    left.sort((a, b) => d3.geoDistance(here, a.center) - d3.geoDistance(here, b.center));
    const next = left.shift();
    route.push(next);
    here = next.center;
  }
  return route;
}

// 国全体が画面に収まる倍率（国内ツアー用）
function fitZoom(a2) {
  const feats = paths.filter((f) => countryOf(f)?.a2 === a2).data();
  const radius = Math.sqrt(d3.geoArea({ type: "FeatureCollection", features: feats }) / Math.PI) || 0.1;
  return Math.max(1.6, Math.min(MAX_K, 0.42 / radius));
}

const stopName = (s) => (s.place ? L(s.place.ja, s.place.en) : s.a2 ? cname(state.byA2.get(s.a2)) : "");

async function startTour(kind = "world") {
  stopSpin();
  svg.interrupt();
  // # を消してふだんの表示状態から始める（replaceState は hashchange を起こさない）
  history.replaceState(null, "", location.pathname + location.search);
  state.disease = null;
  state.aqiMode = false;
  state.selected = null;
  state.region = "all";
  recolor();
  syncControls();
  const btn = $("#tour-btn");
  btn.disabled = true;
  $("#panel").replaceChildren(el("p", { class: "muted" }, L("今日のハイライトを選んでいます…", "Picking today's highlights…")));
  const domestic = isCountryKind(kind);
  const disease = tourDisease(kind);
  await loadAirports();
  let stops = null;
  let days = 3;
  let empty = L("今日は病名や公的機関の発表が出た新しいニュースがないため、ツアーはお休みです。",
    "No fresh news about diseases or public-health agencies today, so there is no tour.");
  try {
    if (domestic) {
      const country = cname(state.byA2.get(kind));
      const got = await pickPlaces(kind).catch(() => null);
      empty = !got
        ? L(`${country}は国内ツアー用の地名データがないため、ツアーはできません。`, `There is no place data for ${country}, so a domestic tour is not available.`)
        : DOMESTIC[kind]
        ? L("今日は地名の分かる国内の医療ニュースが見つからないため、ツアーはお休みです（国内ニュースは毎朝の収集で集めています）。",
          "No domestic health news with a place name today, so there is no tour (domestic news is collected every morning).")
        : L(`${country}の直近${got.days}日間の医療ニュースが見つからないため、今日の国内ツアーはお休みです。`,
          `No health news from ${country} in the last ${got.days} days, so there is no domestic tour today.`);
      const rows = got?.rows || [];
      if (rows.length) {
        const { home } = got;
        days = got.days;
        const start = [home.lon, home.lat];
        const route = orderRoute(start, rows.map((r) => ({ ...r, a2: kind, airport: r.place.airport })));
        const name = DOMESTIC[kind] || { startJa: home.ja, startEn: home.en };
        stops = [{ a2: kind, place: { id: home.id, ja: name.startJa, en: name.startEn }, center: start, home: true, airport: home.airport },
          ...route, { ...route[route.length - 1], end: true }];
      }
    } else if (kind === "mine") {
      // 登録した場所をめぐる（東京発着・飛行機）。国全体は玄関口の空港、都市はその都市に降りる
      empty = alertEntries().length
        ? L(`登録した場所の直近${TOUR_MINE_DAYS}日間のニュースが見つからないため、ツアーはお休みです。`, `No news for your places in the last ${TOUR_MINE_DAYS} days, so there is no tour.`)
        : L("まだ場所が登録されていません。国の吹き出しの「🔔 通知に登録」から登録してください。", "No places registered yet. Register one with \u201c🔔 Register for alerts\u201d on a country.");
      const since = tourSince(TOUR_MINE_DAYS * 24);
      const types = alertTypes();
      const picks = (await Promise.all(alertEntries().map(async (e) => {
        const data = await countryData(e.a2).catch(() => null);
        if (!data) return null;
        const fresh = placeNews(e, data, types).filter((n) => n.date && Date.parse(n.date) >= since).sort((a, b) => (b.date || "").localeCompare(a.date || ""));
        if (!fresh.length) return null;
        const tags = [...new Set(fresh.flatMap((n) => n.tags || []))];
        const ap = airports[e.a2];
        if (e.city) {
          if (!calloutCenter.has(e.a2)) calloutCenter.set(e.a2, mainCenter(e.a2));
          const center = e.city.lat != null ? [e.city.lon, e.city.lat] : calloutCenter.get(e.a2);
          return center ? { a2: e.a2, data, fresh, tags, center, place: { id: e.city.id, ja: e.city.ja, en: e.city.en } } : null;
        }
        const center = ap ? [ap.lon, ap.lat] : mainCenter(e.a2);
        return center ? { a2: e.a2, data, fresh, tags, center, airport: ap } : null;
      }))).filter(Boolean);
      if (picks.length) {
        const hap = airports[TOUR_HOME];
        const tokyo = hap ? [hap.lon, hap.lat] : mainCenter(TOUR_HOME);
        const route = orderRoute(tokyo, picks);
        stops = [{ a2: TOUR_HOME, center: tokyo, home: true, airport: hap }, ...route, { a2: TOUR_HOME, center: tokyo, home: true, end: true, airport: hap }];
      }
    } else {
      const region = kind === "world" || disease ? null : kind;
      if (disease) {
        empty = L(`直近${TOUR_DISEASE_DAYS}日間に${disease}のニュースが出た国が見つからないため、ツアーはできません。`,
          `No country had ${dname(disease)} in the news in the last ${TOUR_DISEASE_DAYS} days, so there is no tour.`);
      }
      // 国には玄関口の空港に降りる（空港が分からない国は国の真ん中）
      const picks = (await pickCountries(region, disease)).map((r) => {
        const ap = airports[r.a2];
        return ap ? { ...r, airport: ap, center: [ap.lon, ap.lat] } : r;
      });
      if (picks.length) {
        const hap = airports[TOUR_HOME];
        const tokyo = hap ? [hap.lon, hap.lat] : mainCenter(TOUR_HOME);
        const route = orderRoute(tokyo, picks);
        stops = region
          ? [{ ...route[0], home: true }, ...route, { ...route[route.length - 1], end: true }]
          : [{ a2: TOUR_HOME, center: tokyo, home: true, airport: hap }, ...route, { a2: TOUR_HOME, center: tokyo, home: true, end: true, airport: hap }];
      }
    }
  } catch (e) {
    console.error(e);
  }
  btn.disabled = false;
  if (!stops) {
    $("#panel").replaceChildren(el("p", { class: "notice" }, empty));
    return;
  }
  // 区間ごとの乗り物（legs[k] は stops[k] から stops[k+1] へ）
  const legs = stops.slice(1).map((to, k) => {
    const moves = d3.geoDistance(stops[k].center, to.center) > 1e-4;
    return { vehicle: chooseVehicle(kind, stops[k], to), from: stops[k].center, to: to.center, moves };
  });
  // 病気のツアー中は、地図をその病気の分布の色にする
  if (disease) { state.disease = disease; recolor(); syncControls(); }
  tour = {
    kind, domestic, disease, days, stops, legs, vehicle: legs[0].vehicle,
    i: 0, paused: false, timer: null, deadline: 0, remaining: 0,
    pos: stops[0].center, heading: 0, flown: [], leg: null, legIndex: null,
    zoom: domestic ? fitZoom(kind) : null,
  };
  const layer = svg.append("g").attr("class", "tour-layer");
  // 区間ごとに、乗り物に合わせた線で予定ルートと通った跡を描く
  tour.route = layer.append("g").selectAll("path").data(legs).join("path")
    .attr("class", (l) => `tour-route ${VEHICLES[l.vehicle].line}`);
  tour.trail = layer.append("g").selectAll("path").data(legs).join("path")
    .attr("class", (l) => `tour-trail ${VEHICLES[l.vehicle].line}`);
  tour.dots = layer.append("g").attr("class", "tour-dots");
  tour.dots.selectAll("circle").data(stops.slice(1, -1)).join("circle").attr("r", 4);
  // 飛行機雲・船の航跡のぼかし、乗り物の影
  layer.append("defs").html(`<linearGradient id="tour-fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".8"/>`
    + `<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>`
    + `<filter id="tour-blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.1"/></filter>`);
  tour.vehicleNode = layer.append("g").attr("class", "tour-vehicle");
  tour.hist = [stops[0].center];
  setVehicleArt(tour.vehicle);
  tourButtonLabel();
  // 出発地が正面に来るよう回してから出発の案内を出す
  const c0 = stops[0].center;
  animateTo([c0[0], c0[1] * (tour.domestic ? 1 : 0.7)], stopZoom(stops[0]));
  arrive(0);
}

function drawTour() {
  const line = (coords) => (coords && coords.length > 1 && d3.geoDistance(coords[0], coords[coords.length - 1]) > 1e-4
    ? path({ type: "LineString", coordinates: coords }) : null);
  tour.route.attr("d", (l) => line([l.from, l.to]));
  tour.trail.attr("d", (l, k) => line(tour.flown[k] || (k === tour.legIndex ? tour.leg : null)));
  const facing = (pt) => onFront(pt, 0.05);
  tour.dots.selectAll("circle")
    .attr("transform", (s) => { const [x, y] = projection(s.center); return `translate(${x},${y})`; })
    .attr("opacity", (s) => (facing(s.center) ? 1 : 0));
  // 乗り物: 飛行機は飛んでいる間だけ少し大きく、影が離れる（高度）。船は少し揺れる
  const sc = 0.85 * (tour.domestic ? 1.5 : Math.max(1, Math.min(1.6, zoomK)));
  const moving = tour.flying != null;
  tour.vehicleNode.classed("moving", moving);
  const alt = tour.alt || 0;
  const s = sc * (1 + 0.3 * alt);
  const sh = 1.2 + 10 * alt;
  const bob = moving && tour.units[0].art.wake ? 2.5 * Math.sin(Date.now() / 260) : 0;
  vehiclePlaces(s, facing).forEach((p, k) => {
    const u = tour.units[k];
    const h = p.h + (u.back ? 180 : 0) + bob;
    u.node.attr("opacity", p.visible ? 1 : 0).attr("transform", `translate(${p.x},${p.y})`);
    u.shadow.attr("transform", `translate(${sh},${sh * 1.3}) rotate(${h}) scale(${s})`).attr("opacity", 0.3 - 0.12 * alt);
    u.body.attr("transform", `rotate(${h}) scale(${s})`);
    u.fx?.attr("opacity", moving ? 1 : 0);
  });
}

// 乗り物の絵を差し替える（列車は先頭・中間・最後尾の車両を並べる）
function setVehicleArt(v) {
  tour.artFor = v;
  const node = tour.vehicleNode;
  node.selectAll("*").remove();
  const train = VEHICLE_ART[`${v}:head`];
  tour.units = train
    ? d3.range(TRAIN_CARS).map((k) => ({ art: VEHICLE_ART[`${v}:${k === 0 || k === TRAIN_CARS - 1 ? "head" : "mid"}`], back: k > 0 && k === TRAIN_CARS - 1 }))
    : [{ art: VEHICLE_ART[v] || VEHICLE_ART.plane }];
  // 先頭が上に重なるよう、後ろの車両から描く
  tour.units.slice().reverse().forEach((u) => {
    u.node = node.append("g");
    u.shadow = u.node.append("path").attr("class", "v-shadow").attr("d", u.art.shadow);
    u.body = u.node.append("g");
    if (u.art.wake) u.fx = u.body.append("g").html(`<path d="M-5,17 L-15,52 M5,17 L15,52" stroke="url(#tour-fade)" stroke-width="2.4" stroke-linecap="round" fill="none"/>`
      + `<path d="M-3,20 L3,20 L1.5,44 L-1.5,44Z" fill="url(#tour-fade)"/>`);
    else if (u.art.trail) u.fx = u.body.append("g").html(u.art.trail);
    u.body.append("g").html(u.art.body);
  });
}

// 通った跡（tour.hist）をたどって、各車両の画面上の位置と向きを決める
function vehiclePlaces(s, facing) {
  const [x0, y0] = projection(tour.pos);
  const head = { x: x0, y: y0, h: tour.heading, visible: facing(tour.pos) };
  if (tour.units.length === 1) return [head];
  // 画面上の折れ線（先頭から後ろへ）
  const line = [[x0, y0]];
  const need = tour.units.length * tour.units[0].art.len * s + 10;
  let total = 0;
  for (const g of tour.hist) {
    if (!facing(g)) break;
    const p = projection(g);
    const q = line[line.length - 1];
    const d = Math.hypot(p[0] - q[0], p[1] - q[1]);
    if (d < 0.5) continue;
    line.push(p);
    total += d;
    if (total > need) break;
  }
  const rad = ((tour.heading - 90) * Math.PI) / 180;
  const at = (dist) => {
    let left = dist;
    for (let i = 1; i < line.length; i++) {
      const [ax, ay] = line[i - 1], [bx, by] = line[i];
      const d = Math.hypot(bx - ax, by - ay);
      if (left <= d) return [ax + ((bx - ax) * left) / d, ay + ((by - ay) * left) / d];
      left -= d;
    }
    // 跡が足りないときは、進行方向の反対にまっすぐ並べる
    const [lx, ly] = line[line.length - 1];
    return [lx - Math.cos(rad) * left, ly - Math.sin(rad) * left];
  };
  return tour.units.map((u, k) => {
    if (!k) return head;
    const gap = u.art.len * s;
    const front = at(k * gap - gap / 2), back = at(k * gap + gap / 2);
    const [x, y] = [(front[0] + back[0]) / 2, (front[1] + back[1]) / 2];
    return { x, y, h: (Math.atan2(front[1] - back[1], front[0] - back[0]) * 180) / Math.PI + 90, visible: head.visible };
  });
}

function pushHist(p) {
  if (d3.geoDistance(tour.hist[0], p) < 1e-6) return;
  tour.hist.unshift(p);
  if (tour.hist.length > 400) tour.hist.length = 400;
}

function stopZoom(stop) {
  if (tour?.domestic) return tour.zoom;
  return stop.home ? 1.3 : 1.9;
}

function flyTo(next) {
  if (anthem.a2) fadeOutAnthem();   // 次の国へ向かうときは国歌をフェードアウト（自動で流す設定はそのまま）
  clearTimeout(tour.timer);
  const from = tour.stops[tour.i];
  const to = tour.stops[next];
  const interp = d3.geoInterpolate(from.center, to.center);
  const dist = d3.geoDistance(from.center, to.center);
  const k0 = zoomK;
  const k1 = stopZoom(to);
  const tilt = tour.domestic ? 1 : 0.7;
  if (!tour.domestic) { state.selected = null; highlight(); }
  // 直前の場所からの区間の乗り物（行程を飛ばして選んだときは距離で選び直す）
  const legIndex = next - 1;
  const vehicle = next === tour.i + 1 ? tour.legs[legIndex].vehicle : chooseVehicle(tour.kind, from, to);
  tour.vehicle = vehicle;
  tour.legIndex = next === tour.i + 1 ? legIndex : null;
  if (vehicle !== tour.artFor) setVehicleArt(vehicle);
  tour.flying = next;
  showTourCard();
  const steps = 48;
  const land = () => {
    if (dist > 1e-4 && tour.legIndex != null) tour.flown[tour.legIndex] = d3.range(steps + 1).map((j) => interp(j / steps));
    tour.leg = null;
    tour.alt = 0;
    tour.arrivedBy = dist > 1e-4 ? vehicle : null;   // 着いた乗り物（飛行機なら空港の名前を出す）
    tour.pos = to.center;
    pushHist(to.center);
    tour.flying = null;
    arrive(next);
  };
  if (reduceMotion() || dist < 1e-4) {
    projection.rotate([-to.center[0], -to.center[1] * tilt]);
    setZoom(k1);
    return land();
  }
  // 遠いほど長く移動する。世界・地域のツアーでは途中で少し引いて地球の丸みを見せる
  const dip = tour.domestic ? 0 : 0.45;
  const slow = VEHICLES[vehicle].line === "sea" ? 1.3 : 1;   // 船は少しゆっくり
  const duration = slow * (tour.domestic ? Math.max(1800, Math.min(4000, dist * 12000)) : Math.max(1800, Math.min(5000, dist * 2400)));
  svg.transition("tour").duration(duration).ease(d3.easeCubicInOut)
    .tween("fly", () => (t) => {
      const p = interp(t);
      tour.pos = p;
      pushHist(p);
      tour.alt = vehicle === "plane" ? Math.sin(Math.PI * t) : 0;
      tour.leg = d3.range(Math.ceil(t * steps) + 1).map((j) => interp(Math.min(t, j / steps)));
      projection.rotate([-p[0], -p[1] * tilt]);
      const a = projection(p);
      const b = projection(interp(Math.min(1, t + 0.01)));
      if (b && a && (b[0] !== a[0] || b[1] !== a[1])) tour.heading = (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI + 90;
      setZoom(Math.max(0.85, k0 + (k1 - k0) * t - dip * Math.sin(Math.PI * t)));
    })
    .on("end", land)
    .on("interrupt", () => { if (tour?.flying === next) land(); });
}

function arrive(i) {
  tour.i = i;
  const stop = tour.stops[i];
  if (!tour.domestic) state.selected = stop.home || stop.end ? null : stop.a2;
  highlight();
  render();
  if (!stop.end) schedule(stop.home ? 3500 : TOUR_STAY_MS);
  showTourCard();
}

// 自動で次へ進む（一時停止中は止め、残り時間を覚えておく）
function schedule(ms) {
  clearTimeout(tour.timer);
  tour.remaining = ms;
  tour.deadline = Date.now() + ms;
  if (!tour.paused) tour.timer = setTimeout(() => flyTo(tour.i + 1), ms);
}

function togglePause() {
  tour.paused = !tour.paused;
  if (tour.paused) {
    clearTimeout(tour.timer);
    tour.remaining = Math.max(0, tour.deadline - Date.now());
  } else if (tour.flying == null && !tour.stops[tour.i].end) {
    schedule(tour.remaining || 1000);
  }
  showTourCard();
}

function endTour({ silent = false, goto = null } = {}) {
  if (!tour) return;
  stopAnthem();
  clearTimeout(tour.timer);
  tour.flying = null;
  svg.interrupt("tour");
  svg.select(".tour-layer").remove();
  const disease = tour.disease;
  tour = null;
  tourOverlay();
  tourButtonLabel();
  if (silent) return;
  if (goto) { location.hash = goto; return; }
  // 病気のツアーのあとは、その病気の分布に戻る
  if (disease) { location.hash = "d-" + DISEASE_KEY.get(disease); return; }
  state.selected = null;
  highlight();
  zoomToRegion("all");
  showOverview();
}

function tourIntro() {
  const total = tour.stops.length - 2;
  const when = fmtDateTime(state.index.generated_at);
  if (tour.domestic) {
    const country = cname(state.byA2.get(tour.kind));
    const v = VEHICLES[(tour.legs.find((l) => l.moves) || tour.legs[0]).vehicle];
    const general = tour.stops.slice(1, -1).filter((s) => s.general).length;
    const named = total - general;
    const ap = v === VEHICLES.plane && tour.stops[0].airport;
    return [
      ap ? L(`${airportName(ap)}から飛行機で出発します`, `Departing ${airportName(ap)} by plane`)
        : L(`${stopName(tour.stops[0])}から${v.ja}で出発します`, `Departing ${stopName(tour.stops[0])} by ${v.en}`),
      !general
        ? L(`最新の収集（${when}）までの${tour.days}日間に、医療のニュースに名前が出た${country}の ${total} か所を巡ります。`,
          `Visiting ${total} places in ${country} named in health news in the ${tour.days} days up to the latest update (${when}).`)
        : L(`最新の収集（${when}）までの${tour.days}日間の${country}の医療ニュースを、${total} か所を巡りながら紹介します。`
            + (named ? `ニュースに名前が出た場所は ${named} か所で、ほかは大きな都市に立ち寄って国全体のニュースを紹介します。` : "地名の出たニュースがないため、大きな都市に立ち寄って国全体のニュースを紹介します。"),
          `A tour of ${country}'s health news from the ${tour.days} days up to the latest update (${when}), over ${total} stops. `
            + (named ? `${named} of them were named in the news; at the others (major cities) you will see country-wide news.` : "No place was named in the news, so the stops are major cities showing country-wide news.")),
    ];
  }
  const ap = tour.stops[0].airport;
  if (tour.disease) {
    const d = tour.disease;
    return [L(`${d}のニュースが出た国をめぐります`, `Touring countries with ${dname(d)} in the news`),
      L(`最新の収集（${when}）までの${TOUR_DISEASE_DAYS}日間に、${d}のニュースが出た ${total} か国を、${ap ? airportName(ap) : "東京"}から飛行機などで巡ります。地図は${d}の報道の分布です。`,
        `Visiting ${total} countries where ${dname(d)} was in the news in the ${TOUR_DISEASE_DAYS} days up to the latest update (${when}), departing from ${ap ? airportName(ap) : "Tokyo"}. The map shows where ${dname(d)} is in the news.`)];
  }
  if (tour.kind === "mine") {
    return [ap ? L(`東京・${airportName(ap)}を出発します`, `Departing from ${airportName(ap)}, Tokyo`) : L("東京を出発します", "Departing from Tokyo"),
      L(`通知に登録した場所のうち、最新の収集（${when}）までの${TOUR_MINE_DAYS}日間にニュースが出た ${total} か所を巡ります（ニュースの種類は通知の設定と同じです）。`,
        `Visiting ${total} of your registered places with news in the ${TOUR_MINE_DAYS} days up to the latest update (${when}). News types follow your alert settings.`)];
  }
  if (tour.kind === "world") {
    return [ap ? L(`東京・${airportName(ap)}を出発します`, `Departing from ${airportName(ap)}, Tokyo`) : L("東京を出発します", "Departing from Tokyo"),
      L(`最新の収集（${when}）までの36時間に、感染症などの病名や公的機関の発表がニュースになった ${total} か国を巡ります。`,
        `Visiting ${total} countries where a disease or a public-health agency made the news in the 36 hours up to the latest update (${when}).`)];
  }
  return [L(`${rname(tour.kind)}をめぐります`, `Touring ${rname(tour.kind)}`),
    L(`最新の収集（${when}）までの36時間に、病名や公的機関の発表がニュースになった ${total} か国を巡ります。最初は${stopName(tour.stops[1])}です。`,
      `Visiting ${total} countries where a disease or a public-health agency made the news in the 36 hours up to the latest update (${when}). First stop: ${stopName(tour.stops[1])}.`)];
}

// ツアー中に地図の上に重ねる小さなニュースのカード（スマホではパネルが地図の下にあるため）
function tourOverlay() {
  let box = $("#tour-overlay");
  if (!tour) { box?.remove(); document.body.classList.remove("touring"); return; }
  document.body.classList.add("touring");
  if (!box) { box = el("div", { id: "tour-overlay", class: "tour-overlay", "aria-live": "polite" }); $(".map-wrap").append(box); }
  const stop = tour.stops[tour.i];
  const flyingTo = tour.flying != null ? tour.stops[tour.flying] : null;
  if (flyingTo) {
    const v = VEHICLES[tour.vehicle];
    box.replaceChildren(el("div", { class: "to-head" }, `${v.emoji} `, L(`${stopName(flyingTo)}へ向かっています…`, `Heading to ${stopName(flyingTo)}…`)));
    return;
  }
  // 地図の上でも、前の国・一時停止・次の国へ進めるボタン（スマホではパネルが地図の下にあるため）
  const ctl = (label, aria, fn, cls = "") => el("button", { type: "button", class: "to-btn " + cls, "aria-label": aria, onclick: (ev) => { ev.stopPropagation(); fn(); } }, label);
  // 国内ツアーと登録した場所のツアーは町（州）から町へ回るので「国」と言わない
  const unit = tour.domestic || tour.kind === "mine" ? "場所" : "国";
  const controls = stop.end ? null : el("div", { class: "to-controls" }, ...[
    tour.i > 1 ? ctl("◀", L(`前の${unit}へ`, "Previous stop"), () => flyTo(tour.i - 1)) : null,
    ctl(tour.paused ? "▶" : "⏸", tour.paused ? L("再開", "Resume") : L("一時停止", "Pause"), () => togglePause()),
    ctl(stop.home ? L(`最初の${unit}へ ▶`, "First stop ▶") : tour.i + 1 >= tour.stops.length - 1 ? L("ゴールへ ▶", "Finish ▶") : L(`次の${unit}へ ▶`, "Next stop ▶"),
      L(`次の${unit}へ`, "Next stop"), () => flyTo(tour.i + 1), "next"),
  ].filter(Boolean));
  if (stop.home || stop.end || !stop.fresh?.length) {
    box.replaceChildren(...[el("div", { class: "to-head" }, stop.end ? L("ツアーはここまでです", "End of the tour") : stop.home ? tourIntro()[0] : stopName(stop)), controls].filter(Boolean));
    return;
  }
  const landed = tour.arrivedBy === "plane" && stop.airport ? el("div", { class: "to-sub" }, "🛬 ", L(`${airportName(stop.airport)}に到着`, `Arrived at ${airportName(stop.airport)}`)) : null;
  const items = stop.fresh.slice(0, 3).map((n) => {
    const a = el("a", { href: safeUrl(n.link), target: "_blank", rel: "noopener noreferrer" });
    setHeadline(a, n);
    return el("li", {}, a, el("span", { class: "muted" }, ` ${n.source || ""}${n.date ? " · " + fmtDate(n.date) : ""}`));
  });
  box.replaceChildren(...[
    el("div", { class: "to-head" }, el("b", {}, stopName(stop)), " ",
      el("span", { class: "muted" }, `${tour.i} / ${tour.stops.length - 2}`),
      stop.tags?.length ? el("span", { class: "to-tags" }, stop.tags.slice(0, 3).map(dname).join(L("・", ", "))) : null,
      !tour.domestic && !stop.place && !stop.home ? anthemButton(stop.a2, { compact: true }) : null),
    controls,   // ニュースの上に置き、カードが長くても隠れないようにする
    landed,
    el("ul", { class: "to-news" }, items),
    stop.fresh.length > 3 ? el("div", { class: "muted to-more" }, L(`ほか ${stop.fresh.length - 3} 件はパネルに`, `${stop.fresh.length - 3} more in the panel`)) : null,
  ].filter(Boolean));
}

function showTourCard() {
  tourOverlay();
  anthemOnArrive();
  // replaceChildren は null を "null" という文字にしてしまうので取り除く
  const panel = { replaceChildren: (...kids) => $("#panel").replaceChildren(...kids.filter((k) => k != null)) };
  const stop = tour.stops[tour.i];
  const total = tour.stops.length - 2;
  const flyingTo = tour.flying != null ? tour.stops[tour.flying] : null;
  const btn = (label, onclick, cls = "chip") => el("button", { type: "button", class: cls, onclick }, label);
  const controls = el("div", { class: "tour-controls" },
    btn(tour.paused ? L("▶ 再開", "▶ Resume") : L("⏸ 一時停止", "⏸ Pause"), togglePause),
    !stop.end && tour.flying == null ? btn(L("次へ →", "Next →"), () => flyTo(tour.i + 1)) : null,
    !stop.home && !stop.end ? btn(tour.domestic ? L("国のページを見る", "Open country page") : L("この国を詳しく見る", "Open this country"),
      () => endTour({ goto: stop.a2 })) : null,
    btn(L("ツアーを終える", "End tour"), () => endTour(), "chip quiet"));
  const itinerary = el("ol", { class: "tour-route-list" }, tour.stops.slice(1, -1).map((s, k) => {
    const n = k + 1;
    const leg = tour.legs[k];
    const v = VEHICLES[leg.vehicle];
    return el("li", { class: n === tour.i ? "now" : n < tour.i ? "done" : "" },
      el("span", { class: "tour-leg", title: leg.moves ? L(v.ja, v.en) : null, "aria-label": leg.moves ? L(v.ja, v.en) : null }, leg.moves ? v.emoji : "📍"),
      el("button", { type: "button", disabled: tour.flying != null || n === tour.i ? "" : null, onclick: () => flyTo(n) }, stopName(s)),
      s.general ? el("span", { class: "muted" }, L("国全体のニュース", "country-wide news"))
        : s.tags?.length ? el("span", { class: "muted" }, s.tags.slice(0, 2).map(dname).join(L("・", ", "))) : null);
  }));
  const title = tour.domestic
    ? L(`🧭 今日の${cname(state.byA2.get(tour.kind))}国内ツアー`, `🧭 Today's ${cname(state.byA2.get(tour.kind))} tour`)
    : tour.disease ? L(`✈ ${tour.disease}をめぐるツアー`, `✈ ${dname(tour.disease)} tour`)
    : tour.kind === "world" ? L("✈ 今日のワールドツアー", "✈ Today's world tour")
    : tour.kind === "mine" ? L("📌 登録した場所をめぐるツアー", "📌 Tour of your places")
    : L(`✈ 今日の${rname(tour.kind)}ツアー`, `✈ Today's ${rname(tour.kind)} tour`);
  const head = el("div", { class: "tour-head" },
    el("span", { class: "tour-title" }, title),
    !stop.home && !stop.end ? el("span", { class: "muted" }, `${tour.i} / ${total}`) : null);
  // 自動で次へ進むまでの残り時間を細いバーで見せる
  const bar = !stop.end && tour.flying == null
    ? el("div", { class: "tour-bar" + (tour.paused ? " paused" : "") }, el("span", { style: `animation-duration:${tour.remaining || TOUR_STAY_MS}ms` }))
    : null;
  const route = [el("h3", {}, L("行程", "Route")), itinerary];
  const landed = tour.arrivedBy === "plane" && stop.airport
    ? el("p", { class: "tour-arrival" }, "🛬 ", L(`${airportName(stop.airport)}に到着しました`, `Arrived at ${airportName(stop.airport)}`)) : null;

  if (flyingTo) {
    const name = stopName(flyingTo);
    const v = VEHICLES[tour.vehicle];
    const ap = tour.vehicle === "plane" && flyingTo.airport;
    panel.replaceChildren(head, el("p", { class: "tour-flying" },
      `${v.emoji} `, ap ? L(`飛行機で${name}の${airportName(ap)}へ向かっています…`, `Flying to ${airportName(ap)}, ${name}…`)
        : L(`${v.ja}で${name}へ向かっています…`, `Heading to ${name} by ${v.en}…`)),
      controls, ...route);
    return;
  }
  if (stop.home && !stop.end) {
    const [h, sub] = tourIntro();
    panel.replaceChildren(head, el("h2", {}, h), el("p", { class: "muted" }, sub), bar, controls, ...route, disclaimer());
    return;
  }
  if (stop.end) {
    const back = !!stop.home;   // 世界一周・病気のツアーは東京に戻る
    panel.replaceChildren(head, back ? landed : null,
      el("h2", {}, back ? L("東京に戻りました", "Back in Tokyo") : L("ツアーはここまでです", "End of the tour")),
      el("p", { class: "muted" }, L("今日のツアーは以上です。気になった場所は行程から選び直すか、地図で開いてください。",
        "That's today's tour. Pick a stop below to revisit it, or open it on the map.")),
      el("ol", { class: "tour-summary" }, tour.stops.slice(1, -1).map((s, k) => el("li", {},
        el("button", { type: "button", class: "linkish", onclick: () => flyTo(k + 1) }, stopName(s)),
        s.fresh[0] ? (() => { const t = el("span", { class: "muted" }); setHeadline(t, s.fresh[0]); return t; })() : null))),
      el("div", { class: "tour-controls" },
        btn(L("もう一度", "Tour again"), () => { const k = tour.kind; endTour({ silent: true }); startTour(k); }),
        btn(L("地図に戻る", "Back to map"), () => endTour())),
      disclaimer());
    return;
  }
  const video = stop.data?.videos?.[0];
  panel.replaceChildren(head, landed,
    el("h2", {}, stopName(stop)),
    !tour.domestic && !stop.place ? el("div", { class: "tour-anthem" }, anthemButton(stop.a2), anthemCredit(stop.a2)) : null,
    el("div", { class: "muted" }, tour.domestic ? cname(state.byA2.get(tour.kind)) : stop.place ? cname(state.byA2.get(stop.a2)) : rname(state.byA2.get(stop.a2).region)),
    stop.tags.length ? el("div", { class: "tags" }, stop.tags.map((t) => el("span", { class: "tag" }, dname(t)))) : null,
    bar,
    stop.general ? el("p", { class: "muted tour-general" }, L(`${stopName(stop)}の名前が出たニュースはありませんでした。${cname(state.byA2.get(tour.kind))}全体の最新ニュースを紹介します。`,
      `No news named ${stopName(stop)}. Here is recent news from across ${cname(state.byA2.get(tour.kind))}.`)) : null,
    el("h3", {}, stop.general ? L("国全体のニュース", "Country-wide news")
      : tour.disease ? L(`${tour.disease}のニュース`, `${dname(tour.disease)} news`) : L("今日のハイライト", "Today's highlights"),
      el("span", { class: "count" }, per(stop.fresh.length, "件", "article", "articles"))),
    newsList(tour.showAll === tour.i ? stop.fresh : stop.fresh.slice(0, TOUR_NEWS)),
    tour.showAll !== tour.i && stop.fresh.length > TOUR_NEWS ? el("button", { type: "button", class: "chip quiet tour-more", onclick: () => {
      // 全部を読むあいだは自動で進まないよう一時停止する
      tour.showAll = tour.i;
      if (tour.paused) showTourCard(); else togglePause();
    } }, L(`すべての記事を見る（${stop.fresh.length} 件）`, `See all ${stop.fresh.length} articles`)) : null,
    video ? el("a", { class: "tour-video", href: `https://www.youtube.com/watch?v=${encodeURIComponent(video.id)}`, target: "_blank", rel: "noopener noreferrer" },
      L("▶ 動画: ", "▶ Video: "), (() => { const t = el("span"); setHeadline(t, video); return t; })()) : null,
    controls, ...route);
}

/* ---------- パネル ---------- */
// アプリ版: 動画はカードで並べ、押すと YouTube（アプリか Safari）で開く
function videoCards(videos) {
  return el("ul", { class: "videos" }, videos.map((v) => {
    const label = el("span", { class: "video-card-title" });
    setHeadline(label, v);
    return el("li", {}, el("a", { class: "video-card", href: `https://www.youtube.com/watch?v=${encodeURIComponent(v.id)}`, target: "_blank", rel: "noopener noreferrer" },
      ARTIFACT ? null : el("img", { src: `https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg`, alt: "", loading: "lazy" }),
      el("span", {}, label, el("span", { class: "muted" }, `${v.channel || ""}${v.date ? L("・", " · ") + fmtDate(v.date) : ""}`))));
  }));
}

/* ---------- 通知（アプリ版のみ）: 登録した国の感染症ニュースを知らせる ---------- */
// 見張り役は app-ios/runners/news-alert.js。iPhone がアプリを閉じている間にときどき動かす
const ALERT_KEY = "whm-alert";
const RUNNER_LABEL = "io.github.ysk713.worldhealthmap.newscheck";
// iPhone の部品（Capacitor のプラグイン）を呼び出す。lib/capacitor.js の registerPlugin で、iPhone 側にあるものだけ使う
const capCache = {};
const KNOWN_NATIVE_PLUGINS = new Set(["CapacitorBackgroundRunner", "Geolocation", "Share"]);   // アプリに組み込んだ部品
function capPlugin(name) {
  const cap = window.Capacitor;
  if (!cap) return null;
  if (cap.Plugins?.[name]) return cap.Plugins[name];
  if (cap.registerPlugin && cap.isPluginAvailable?.(name)) return (capCache[name] ??= cap.registerPlugin(name));
  // アプリ版なのに部品の一覧が届いていないときも、iPhone 側の部品を呼び出せるようにする
  if (NATIVE && cap.registerPlugin && cap.isNativePlatform?.() && KNOWN_NATIVE_PLUGINS.has(name)) return (capCache[name] ??= cap.registerPlugin(name));
  return null;
}
// 通知の見張り役の部品。iPhone 側での名前は「CapacitorBackgroundRunner」（@capacitor/background-runner 3）
const alertRunner = () => (NATIVE ? capPlugin("CapacitorBackgroundRunner") : null);
// 登録は国と大都市を合わせて最大10か所。{ a2 } は国、{ a2, city: {id, ja, en, aliases} } はその国の都市
const MAX_ALERTS = 10;
const alertKey = (e) => (e.city ? `${e.a2}:${e.city.id}` : e.a2);
const alertEntries = () => {
  let raw = [];
  try { raw = JSON.parse(localStorage.getItem(ALERT_KEY) || "[]"); } catch { /* 保存できない環境 */ }
  return raw.map((e) => (typeof e === "string" ? { a2: e } : e)).filter((e) => e && e.a2);   // 以前の形（国コードの文字列）も読む
};
// 通知するニュースの種類（ふだんは医療だけ。外交・政治・経済なども選べる）
const ALERT_TYPES_KEY = "whm-alert-types";
const alertTypes = () => {
  let t = null;
  try { t = JSON.parse(localStorage.getItem(ALERT_TYPES_KEY) || "null"); } catch { /* 保存できない環境 */ }
  const ok = Array.isArray(t) ? t.filter((k) => NEWS_TYPES.some((x) => x[0] === k)) : [];
  return ok.length ? ok : ["health"];
};
// 通知する時間帯（null ならいつでも）。{ from: 7, to: 22 } なら 7時〜22時（22時ちょうどまで）
const ALERT_HOURS_KEY = "whm-alert-hours";
const alertHours = () => {
  try { const h = JSON.parse(localStorage.getItem(ALERT_HOURS_KEY) || "null"); return h && h.from !== h.to ? h : null; } catch { return null; }
};
// 登録した場所のニュース（通知と同じ選び方: 国は医療なら病名の付いた記事、都市は名前が見出しに出た記事）
function placeNews(entry, data, types) {
  const t = new Set(types);
  const health = t.has("health") ? (data.news || []).filter((n) => (entry.city ? true : n.tags?.length)) : [];
  const other = (data.other || []).filter((n) => n.cats?.some((k) => t.has(k)));
  let list = [...health, ...other];
  if (entry.city) {
    const names = entry.city.aliases?.length ? entry.city.aliases : [entry.city.en, entry.city.ja].filter(Boolean);
    const rx = names.map((a) => (/^[\x00-\x7f]+$/.test(a) ? new RegExp(`\\b${a.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i") : null));
    list = list.filter((n) => { const tx = `${n.title || ""} ${n.title_ja || ""}`; return names.some((a, i) => (rx[i] ? rx[i].test(tx) : tx.includes(a))); });
  }
  return list;
}
// アプリ版: 開いたときに、登録した国のニュースを先に取りに行く（電波の弱い所でも自分の場所の分は先に手元に入る）
async function prefetchMyPlaces() {
  if (!NATIVE) return;
  const a2s = [...new Set(alertEntries().map((e) => e.a2))];
  await Promise.all(a2s.map((a2) => countryData(a2).catch(() => null)));
}
// 「登録した場所の新着」（全体の画面のいちばん上）
function myPlacesFeed() {
  const list = alertEntries();
  if (!NATIVE || !list.length) return null;
  const box = el("div", { class: "my-places" },
    el("h3", {}, L("📌 登録した場所の新着", "📌 Latest for your places")),
    el("p", { class: "muted" }, L("読み込み中…", "Loading…")));
  (async () => {
    const types = alertTypes();
    const rows = [];
    for (const e of list) {
      const data = await countryData(e.a2).catch(() => null);
      if (!data) continue;
      for (const n of placeNews(e, data, types)) rows.push({ ...n, _place: alertName(e) });
    }
    const seen = new Set();
    const sorted = rows.sort((a, b) => (b.date || "").localeCompare(a.date || "")).filter((n) => { const t = (n.title || "").trim().toLowerCase(); if (seen.has(n.link) || seen.has(t)) return false; seen.add(n.link); seen.add(t); return true; });   // 同じ見出し（別の媒体）は1つにする
    // 医療のニュースを先に（最大15件）、そのあとにほかの種類（最大10件）
    const isHealth = (n) => !n.cats?.length;
    const items = [...sorted.filter(isHealth).slice(0, 15), ...sorted.filter((n) => !isHealth(n)).slice(0, 10)];
    const body = items.length ? newsList(items) : el("p", { class: "muted" }, L("登録した場所の新しいニュースはまだありません。", "No recent news for your places yet."));
    if (items.length) body.querySelectorAll(":scope > li").forEach((li, i) => {
      const meta = li.querySelector(".meta");
      if (!meta) return;
      // 医療以外の記事には種類（外交・経済など）も添える
      if (items[i].cats?.length && !meta.querySelector(".tag.cat")) meta.prepend(...items[i].cats.filter((k) => types.includes(k)).map((k) => el("span", { class: `tag cat ${k}` }, typeName(k))));
      meta.prepend(el("span", { class: "tag place" }, items[i]._place));
    });
    box.lastElementChild.replaceWith(body);
  })();
  return box;
}
const alertCountries = () => alertEntries().filter((e) => !e.city).map((e) => e.a2);
const alertName = (e) => (e.city ? L(`${e.city.ja}（${cname(state.byA2.get(e.a2))}）`, `${e.city.en} (${cname(state.byA2.get(e.a2))})`) : cname(state.byA2.get(e.a2)));

async function saveAlerts(list) {
  try { localStorage.setItem(ALERT_KEY, JSON.stringify(list)); } catch { /* 保存できない環境 */ }
  drawMyPlaces();
  const r = alertRunner();
  if (!r) return;
  // 見張り役が Google ニュースを英語と日本語の名前で直接見に行けるよう、両方の名前も渡す
  const entries = list.map((e) => { const c = state.byA2.get(e.a2); return { a2: e.a2, name: cname(c), nameEn: c?.en, nameJa: c?.ja,
    city: e.city ? { id: e.city.id, name: L(e.city.ja, e.city.en), nameEn: e.city.en, nameJa: e.city.ja, aliases: e.city.aliases } : null }; });
  await r.dispatchEvent({ label: RUNNER_LABEL, event: "saveAlert", details: { entries, lang: state.lang, types: alertTypes(), hours: alertHours(),
    typeNames: Object.fromEntries(NEWS_TYPES.map(([k]) => [k, typeName(k)])) } });
  // 登録した直後に一度見て、今ある記事を既読にしておく（次から新しい記事だけ知らせる）
  await r.dispatchEvent({ label: RUNNER_LABEL, event: "checkNews", details: {} }).catch(() => {});
}

// 通知をタップしてアプリを開いたとき、そのニュースの国を開き、画面の先頭に「通知のニュース」を出す。
// どのニュースかは iPhone 側（SceneDelegate.swift）が記録し、見張り役の takeTap で受け取る
async function takeNotificationTap() {
  const r = alertRunner();
  if (!r) return;
  let t = null;
  try { t = await r.dispatchEvent({ label: RUNNER_LABEL, event: "takeTap", details: {} }); } catch { return; }
  if (!t?.a2 || !state.byA2.has(t.a2) || !safeUrl(t.link)) return;
  if (tour) endTour({ silent: true });
  state.tapNews = t;
  if (location.hash === "#" + t.a2) { zoomToCountry(t.a2); showCountry(t.a2); }
  else location.hash = t.a2;
}
function initNotificationTap() {
  const r = alertRunner();
  if (!r) return;
  // タップの記録が少し遅れて書かれることがあるので、少し間をおいてもう一度見る
  const soon = () => { takeNotificationTap(); setTimeout(takeNotificationTap, 800); setTimeout(takeNotificationTap, 2500); };
  // アプリを開いているとき・裏にあるときにタップした場合（iPhone 側の SceneDelegate.swift が直接呼ぶ。部品の知らせも受ける）と、
  // 閉じていたアプリを開いた場合（起動時に確かめる）
  window.whmNotificationTap = soon;
  try { r.addListener?.("backgroundRunnerNotificationReceived", soon); } catch { /* 古い部品 */ }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) soon(); });
  soon();
}
function tapNewsBox(a2) {
  // 画面は空気の質などが届くたびに描き直されるので、別の国を開くまで出し続ける
  const t = state.tapNews;
  if (!t) return null;
  if (t.a2 !== a2) { state.tapNews = null; return null; }
  const a = el("a", { href: safeUrl(t.link), target: "_blank", rel: "noopener noreferrer" });
  setHeadline(a, t);
  return el("div", { class: "tap-news" },
    el("div", { class: "tap-news-head" }, L("🔔 通知のニュース", "🔔 From your alert")),
    a,
    el("div", { class: "muted" }, `${t.source || ""}${t.date ? L("・", " · ") + fmtDate(t.date) : ""}`));
}

function refreshPanel() {
  if (tour || state.mode === "air") return;
  if (state.selected) showCountry(state.selected);
  else if (!state.disease) showOverview();
}

// 通知の許可を確かめる（断られていたら案内を出す）
async function alertPermission() {
  const perm = await alertRunner()?.requestPermissions({ apis: ["notifications"] }).catch(() => null);
  if (perm?.notifications && perm.notifications !== "granted") {
    window.alert(L("通知が許可されていません。iPhone の「設定」→「Health Map」→「通知」で許可してください。",
      "Notifications are turned off. Turn them on in Settings > Health Map > Notifications."));
    return false;
  }
  return true;
}

// 登録を入れたり外したりする（entry が登録済みなら外す）
async function toggleEntry(entry, { quiet = false } = {}) {
  const list = alertEntries();
  const key = alertKey(entry);
  if (list.some((e) => alertKey(e) === key)) {
    await saveAlerts(list.filter((e) => alertKey(e) !== key));
  } else {
    if (list.length >= MAX_ALERTS) {
      window.alert(L(`登録できるのは ${MAX_ALERTS} か所までです。ほかの登録を外してから登録してください。`, `You can register up to ${MAX_ALERTS} places. Remove one first.`));
      return false;
    }
    if (!(await alertPermission())) return false;
    await saveAlerts([...list, entry]);
  }
  if (!quiet) refreshPanel();
  return true;
}
const toggleAlert = (a2) => toggleEntry({ a2 });

// 都市として登録できるところ: 日本・中国は都道府県・省、米国は州、ほかの国は人口100万人以上の都市
async function bigCities(a2) {
  const gaz = await loadJSON(`data/places/${a2}.json`).catch(() => null);
  if (!gaz) return [];
  const all = DOMESTIC[a2] || a2 === "US";
  return gaz.places.filter((p) => all || (p.pop || 0) >= 1e6)
    .map((p) => ({ id: p.id, ja: p.ja, en: p.en, lat: p.lat, lon: p.lon,
      aliases: [...new Set([p.ja, p.en, ...(p.aliases_ja || []), ...(p.aliases_en || [])])].filter((x) => x && x.length > 1) }));
}

function alertButton(a2, { compact = false } = {}) {
  if (!alertRunner()) return null;
  const list = alertEntries();
  const on = list.some((e) => !e.city && e.a2 === a2);
  const wrap = el("div", { class: "alert-ctl" },
    el("button", { type: "button", class: "chip alert" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => toggleAlert(a2) },
      compact ? (on ? L("🔔 通知に登録済み（押すと外す）", "🔔 Registered (tap to remove)") : L("🔔 通知に登録", "🔔 Register for alerts"))
        : on ? L("🔔 通知を受け取り中（押すと止める）", "🔔 Alerts on (tap to stop)") : L("🔔 この国の感染症ニュースを通知", "🔔 Alert me about outbreaks here")));
  // 大都市も登録できる（その都市の名前が出たニュースを知らせる）
  bigCities(a2).then((cities) => {
    if (!cities.length) return;
    const mine = list.filter((e) => e.city && e.a2 === a2);
    const isMine = (c) => mine.some((e) => e.city.id === c.id);
    // 吹き出しでは場所をとらないよう、登録済みの都市も同じ一覧に「✓」を付けて並べる（選ぶと外す）
    const sel = el("select", { class: "alert-city", "aria-label": L("都市を登録", "Register a city") },
      el("option", { value: "" }, compact && mine.length ? L(`🏙 都市（登録 ${mine.length}）…`, `🏙 Cities (${mine.length} registered)…`) : L("＋ 都市も登録…", "+ Add a city…")),
      ...cities.filter((c) => compact || !isMine(c)).map((c) => el("option", { value: c.id },
        isMine(c) ? L(`✓ ${c.ja}（選ぶと外す）`, `✓ ${c.en} (select to remove)`) : L(c.ja, c.en))));
    sel.onchange = () => { const c = cities.find((x) => x.id === sel.value); if (c) toggleEntry(mine.find((e) => e.city.id === c.id) || { a2, city: c }); };
    wrap.append(sel, ...(compact ? [] : mine.map((e) => el("span", { class: "chip alert-country on-city" }, "🔔 " + L(e.city.ja, e.city.en),
      el("button", { type: "button", class: "alert-remove", "aria-label": L("登録をやめる", "Remove"), onclick: () => toggleEntry(e) }, "×")))));
    if (compact) placeCallout();   // 一覧が入って吹き出しが大きくなったので置き直す
  });
  return wrap;
}

// 現在地の国（と、大都市にいればその都市）を登録する。位置は場所を決めるのに使うだけで、保存も送信もしない
async function alertHere(btn) {
  const geo = capPlugin("Geolocation");
  if (!geo) return;
  btn.disabled = true;
  btn.textContent = L("現在地を調べています…", "Finding your location…");
  try {
    const pos = await geo.getCurrentPosition({ enableHighAccuracy: false, timeout: 15000 });
    const pt = [pos.coords.longitude, pos.coords.latitude];
    const f = paths.data().find((x) => countryOf(x) && d3.geoContains(x, pt));
    const c = f && countryOf(f);
    if (!c) throw new Error("no country");
    if (!alertCountries().includes(c.a2)) { if (!(await toggleEntry({ a2: c.a2 }, { quiet: true }))) { refreshPanel(); return; } }
    const near = (await bigCities(c.a2)).map((x) => ({ x, km: d3.geoDistance(pt, [x.lon, x.lat]) * 6371 })).sort((a, b) => a.km - b.km)[0];
    if (near && near.km < 40 && !alertEntries().some((e) => e.city && e.a2 === c.a2 && e.city.id === near.x.id)) {
      await toggleEntry({ a2: c.a2, city: near.x }, { quiet: true });
    }
    refreshPanel();
  } catch (e) {
    window.alert(L("現在地の国が分かりませんでした。位置情報を許可するか、地図で国を選んで「通知」を押してください。",
      "Could not find your country. Allow location access, or pick a country on the map and tap the alert button."));
    refreshPanel();
  }
}

function alertBox() {
  // ブラウザ版では登録できないので、その旨だけ知らせる
  if (!alertRunner()) return NATIVE ? null : el("p", { class: "muted alert-hint" },
    L("🔔 国や都市を登録して新しいニュースを通知で受け取る機能は、iPhone アプリ版（Health Map）で使えます。",
      "🔔 Registering places for news alerts is available in the iPhone app (Health Map)."));
  const list = alertEntries();
  return el("div", { class: "alert-box" },
    el("h3", { class: "alert-title", "data-foldkey": "alert-settings" }, L(`🔔 登録した場所のニュース通知（${list.length} / ${MAX_ALERTS}）`, `🔔 News alerts for your places (${list.length} / ${MAX_ALERTS})`)),
    el("p", { class: "muted" }, list.length
      ? L("登録した場所のニュースを、下で選んだ種類だけ通知します（医療は国なら病名の付いた記事、都市はその都市の名前が出た記事）。アプリを開くと登録した場所のニュースを先に取りに行き、下の「登録した場所の新着」に並べます。",
        "You get alerts for the news types chosen below (health: disease news for countries, news naming the city for cities). When you open the app, news for your places is fetched first and listed below.")
      : L("気になる国や都市（最大10か所）を下で選んで登録すると、新しいニュースを通知します。国の画面からも登録できます。",
        "Choose countries or cities below (up to 10 places) to get notified about new news. You can also register from a country's page.")),
    list.length ? el("div", { class: "chips" }, list.map((e) => el("span", { class: "chip alert-country" },
      el("button", { type: "button", class: "linkish", onclick: () => { location.hash = e.a2; } }, (e.city ? "🏙 " : "") + alertName(e)),
      el("button", { type: "button", class: "alert-remove", "aria-label": L("登録をやめる", "Remove"), onclick: () => toggleEntry(e) }, "×")))) : null,
    list.length ? el("button", { type: "button", class: "chip alert-tour", onclick: () => startTour("mine") }, L("📌 登録した場所をめぐるツアー", "📌 Tour your places")) : null,
    list.length < MAX_ALERTS ? placePicker() : null,
    alertTypeChips(),
    alertHoursPicker(),
    alertTestRow());
}

// 通知のテスト: 押すと数秒後にテストの通知を出す。最後にニュースを確かめた時刻も出す（バックグラウンドで動いているかの確認用）
function alertTestRow() {
  const r = alertRunner();
  if (!r) return null;
  const status = el("p", { class: "muted small alert-status" });
  const showStatus = async () => {
    const st = await r.dispatchEvent({ label: RUNNER_LABEL, event: "alertStatus", details: {} }).catch(() => null);
    if (!st?.at) { status.textContent = L("まだニュースを確かめていません。", "News has not been checked yet."); return; }
    const when = new Date(st.at).toLocaleString(L("ja-JP", "en-US"), { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
    status.textContent = st.error
      ? L(`最後に確かめた時刻：${when}（うまくいきませんでした：${st.error}）`, `Last checked: ${when} (failed: ${st.error})`)
      : L(`最後に確かめた時刻：${when}（通知 ${st.sent || 0} 件）`, `Last checked: ${when} (${st.sent || 0} alert${st.sent === 1 ? "" : "s"})`);
  };
  showStatus();
  const btn = el("button", { type: "button", class: "chip alert-test", onclick: async () => {
    if (!(await alertPermission())) return;
    try {
      await r.dispatchEvent({ label: RUNNER_LABEL, event: "testNotify", details: { lang: state.lang } });
      btn.textContent = L("✓ 数秒後にテストの通知が届きます", "✓ A test alert will arrive in a few seconds");
    } catch (e) {
      window.alert(L(`テストの通知を出せませんでした（${e?.message || e}）。iPhone の「設定」→「Health Map」→「通知」で許可されているか確かめてください。`,
        `Could not send a test alert (${e?.message || e}). Check Settings > Health Map > Notifications.`));
    }
  } }, L("🔔 通知のテスト", "🔔 Send a test alert"));
  return el("div", { class: "alert-test-row" }, btn, status,
    el("p", { class: "muted small" }, L("ニュースを確かめる時刻は iPhone が決めます（数時間おきが目安）。「設定」→「一般」→「App のバックグラウンド更新」をオンにし、アプリを上にスワイプして終了しないでください。低電力モードの間は止まります。",
      "iPhone decides when news is checked (roughly every few hours). Turn on Settings > General > Background App Refresh, don't swipe the app away, and note that Low Power Mode pauses checks.")));
}

// 通知を受け取る時間帯（夜中は鳴らさない、など）。時間外に見つけたニュースは、時間帯に入ってから知らせる
function alertHoursPicker() {
  const cur = alertHours();
  const hourSel = (val) => el("select", { class: "alert-hour" }, ...Array.from({ length: 24 }, (_, h) =>
    el("option", { value: String(h), ...(h === val ? { selected: "" } : {}) }, L(`${h}時`, `${String(h).padStart(2, "0")}:00`))));
  const anytime = el("input", { type: "checkbox", ...(cur ? {} : { checked: "" }) });
  const from = hourSel(cur ? cur.from : 7), to = hourSel(cur ? cur.to : 22);
  const save = async () => {
    from.disabled = to.disabled = anytime.checked;
    const v = anytime.checked ? null : { from: +from.value, to: +to.value };
    try { localStorage.setItem(ALERT_HOURS_KEY, JSON.stringify(v)); } catch { /* 保存できない環境 */ }
    if (alertEntries().length) await saveAlerts(alertEntries()).catch(() => {});
  };
  anytime.onchange = from.onchange = to.onchange = save;
  from.disabled = to.disabled = anytime.checked;
  return el("div", { class: "alert-hours" },
    el("span", { class: "muted" }, L("通知する時間帯：", "Alert hours: ")),
    el("label", { class: "alert-anytime" }, anytime, L("いつでも", "Any time")),
    from, el("span", {}, "〜"), to,
    el("p", { class: "muted small" }, L("時間外に入ったニュースは、時間帯に入ってから知らせます（確かめる時刻は iPhone が決めるので、少し遅れることがあります）。",
      "News found outside these hours is sent once the window opens (your iPhone decides when to check, so it may be a little late).")));
}

// 登録する場所を選ぶ（国 → 必要なら都市。日本・中国は都道府県・省、米国は州、ほかは人口100万人以上の都市）
function placePicker() {
  const countrySel = el("select", { class: "alert-pick", "aria-label": L("国を選ぶ", "Choose a country") },
    el("option", { value: "" }, L("国を選ぶ…", "Choose a country…")),
    ...[...state.countries].sort((a, b) => cname(a).localeCompare(cname(b), L("ja", "en"))).map((c) => el("option", { value: c.a2 }, cname(c))));
  const citySel = el("select", { class: "alert-pick", "aria-label": L("都市を選ぶ", "Choose a city"), hidden: "" });
  const add = el("button", { type: "button", class: "chip alert", disabled: "" }, L("＋ 登録する", "+ Register"));
  let cities = [];
  countrySel.onchange = async () => {
    const a2 = countrySel.value;
    add.disabled = !a2;
    citySel.hidden = true;
    citySel.replaceChildren();
    if (!a2) return;
    cities = await bigCities(a2);
    if (countrySel.value !== a2 || !cities.length) return;
    citySel.replaceChildren(el("option", { value: "" }, L("国全体", "Whole country")),
      ...cities.map((c) => el("option", { value: c.id }, L(c.ja, c.en))));
    citySel.hidden = false;
  };
  add.onclick = async () => {
    const a2 = countrySel.value;
    if (!a2) return;
    const city = cities.find((c) => c.id === citySel.value);
    const entry = city ? { a2, city } : { a2 };
    if (alertEntries().some((e) => alertKey(e) === alertKey(entry))) {
      window.alert(L("その場所はもう登録されています。", "That place is already registered."));
      return;
    }
    await toggleEntry(entry);
  };
  return el("div", { class: "place-picker" },
    el("span", { class: "muted" }, L("登録する場所：", "Add a place: ")), countrySel, citySel, add);
}

// 通知するニュースの種類を選ぶ（複数可。最低1つ）
function alertTypeChips() {
  const chosen = new Set(alertTypes());
  return el("div", { class: "alert-types" },
    el("span", { class: "muted" }, L("通知するニュースの種類：", "Notify me about: ")),
    el("div", { class: "chips" }, NEWS_TYPES.map(([k]) => el("button", { type: "button", class: "chip type", "aria-pressed": String(chosen.has(k)),
      onclick: async () => {
        if (chosen.has(k)) { if (chosen.size === 1) return; chosen.delete(k); } else chosen.add(k);
        try { localStorage.setItem(ALERT_TYPES_KEY, JSON.stringify([...chosen])); } catch { /* 保存できない環境 */ }
        if (alertEntries().length) await saveAlerts(alertEntries()).catch(() => {});
        refreshPanel();
      } }, typeName(k)))));
}

// 共有（スマホの共有メニュー。アプリ版は Capacitor の Share を使う）
const shareApi = () => capPlugin("Share") || (navigator.share ? { share: (o) => navigator.share(o) } : null);
function shareButton(title, hash) {
  const api = shareApi();
  if (!api) return null;
  const url = `https://ysk713.github.io/-/world-health-map/#${hash}`;
  return el("button", { type: "button", class: "chip share", onclick: () => api.share({ title, text: title, url }).catch(() => {}) }, L("↗ 共有", "↗ Share"));
}

function videoBlock(videos) {
  if (NATIVE || ARTIFACT) return videos?.length ? videoCards(videos) : null;
  if (!videos?.length) return null;
  const node = $("#tpl-video").content.firstElementChild.cloneNode(true);
  const frame = node.querySelector("iframe");
  const title = node.querySelector(".video-title");
  const thumbs = node.querySelector(".thumbs");
  const play = (v, btn) => {
    frame.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(v.id)}?rel=0`;
    frame.title = L("動画", "Video");
    const name = el("span");
    setHeadline(name, v);
    title.replaceChildren(name, L(`（${v.channel}${v.date ? "・" + fmtDate(v.date) : ""}）`, ` (${v.channel}${v.date ? ", " + fmtDate(v.date) : ""})`));
    thumbs.querySelectorAll(".thumb").forEach((b) => b.removeAttribute("aria-current"));
    btn?.setAttribute("aria-current", "true");
  };
  videos.forEach((v, i) => {
    const label = el("span");
    const btn = el("button", { class: "thumb", title: v.title },
      el("img", { src: `https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg`, alt: "", loading: "lazy" }),
      label);
    setHeadline(label, v);
    btn.onclick = () => play(v, btn);
    thumbs.append(btn);
    if (i === 0) play(v, btn);
  });
  if (videos.length === 1) thumbs.remove();
  return node;
}

function newsList(items, { showCountries = false } = {}) {
  if (!items.length) return el("p", { class: "muted" }, L("該当する記事はまだありません。", "No articles yet."));
  return el("ul", { class: "news" }, items.map((n) => {
    const link = el("a", { href: safeUrl(n.link), target: "_blank", rel: "noopener noreferrer" });
    // 訳した見出しには原文も小さく添える（固有名詞の確認用）
    const meta = el("div", { class: "meta" },
      n.official ? el("span", { class: "tag official", title: L("政府・保健当局・国際機関などの発表", "Government, health authority or international organization") }, L("公的機関", "Official"))
        : el("span", { class: "tag press", title: L("報道機関の記事（公的な発表ではありません）", "News media report (not an official announcement)") }, L("報道", "Media")),
      el("span", {}, n.source),
      n.date ? el("span", { class: "when", title: fmtDateTime(n.date) }, [relDate(n.date), fmtDate(n.date)].filter(Boolean).join(L("・", " · "))) : null,
      !onlyHealth() && !n.cats ? el("span", { class: "tag cat health" }, typeName("health")) : null,
      ...(n.cats || []).filter((k) => state.types.has(k)).map((k) => el("span", { class: `tag cat ${k}` }, typeName(k))),
      ...(n.tags || []).map((t) => el("span", { class: "tag" }, dname(t))),
      showCountries && n.countries?.length
        ? el("span", {}, n.countries.map((a2) => cname(state.byA2.get(a2))).filter(Boolean).slice(0, 4).join(L("・", ", ")))
        : null);
    // 訳した見出しには原文を小さく添え、「自動翻訳」と示す（訳の誤りに気づけるように）
    setHeadline(link, n, (orig, translated) => {
      link.after(el("div", { class: "original" }, orig));
      if (translated && !meta.querySelector(".mt")) meta.prepend(el("span", { class: "tag mt", title: L("見出しは機械で訳しています。原文は下の小さな文字です", "Headline machine-translated; original shown below") }, L("自動翻訳", "Machine-translated")));
    });
    return el("li", {},
    link,
    meta,
    n.summary ? el("p", { class: "summary" }, n.summary) : null);
  }));
}

function langFilterBar(onchange) {
  const opts = [["all", L("すべて", "All")], ["ja", L("日本語", "Japanese")], ["en", L("英語", "English")], ["official", L("公的機関のみ", "Official only")]];
  const bar = el("div", { class: "filters chips" });
  for (const [id, label] of opts) {
    bar.append(el("button", { class: "chip", "aria-selected": String(state.langFilter === id),
      onclick: () => { state.langFilter = id; onchange(); } }, label));
  }
  return bar;
}
const applyLang = (items) => items.filter((n) =>
  state.langFilter === "all" || (state.langFilter === "official" ? n.official : n.lang === state.langFilter));

function usefulLinks(c) {
  const q = encodeURIComponent(L(`${c.ja} 医療 感染症`, `${c.en} health outbreak`));
  const links = [
    [L("WHO 国別ページ", "WHO country page"), `https://www.who.int/countries/${c.a3.toLowerCase()}`],
    [L("外務省 世界の医療事情", "MOFA Japan: medical info (Japanese)"), "https://www.mofa.go.jp/mofaj/toko/medi/index.html"],
    [L("外務省 海外安全HP", "MOFA Japan: overseas safety (Japanese)"), "https://www.anzen.mofa.go.jp/"],
    [L("FORTH（厚労省検疫所）", "FORTH (Japan quarantine, Japanese)"), "https://www.forth.go.jp/"],
    ["CDC Travelers' Health", "https://wwwnc.cdc.gov/travel/destinations/list"],
    [L("Googleニュースで検索", "Search Google News"), `https://news.google.com/search?q=${q}&${L("hl=ja&gl=JP&ceid=JP:ja", "hl=en-US&gl=US&ceid=US:en")}`],
  ];
  return el("div", { class: "links" }, links.map(([t, u]) => el("a", { href: u, target: "_blank", rel: "noopener noreferrer" }, t)));
}

async function showCountry(a2) {
  const c = state.byA2.get(a2);
  fillCallout();
  const panel = $("#panel");
  const info = state.index?.countries?.[a2];
  const tapBox = tapNewsBox(a2);   // 通知をタップして開いたときのニュース
  panel.replaceChildren(...[
    el("div", { class: "panel-head" },
      el("div", {},
        el("h2", {}, cname(c)),
        el("div", { class: "muted" }, L(`${c.en}・${rname(c.region)}`, rname(c.region)))),
      el("button", { class: "close", "aria-label": L("閉じる", "Close"), onclick: () => { location.hash = ""; } }, "×")),
    tapBox,
    info?.tags?.length ? el("div", { class: "tags" }, info.tags.map((t) => el("span", { class: "tag" }, dname(t)))) : null,
    el("div", { class: "country-actions" },
      NO_DOMESTIC_TOUR.has(a2) ? null : el("button", { type: "button", class: "country-tour", onclick: () => startTour(a2) },
        L(`🧭 ${cname(c)}の国内ツアーを始める`, `🧭 Tour ${cname(c)}`)),
      alertButton(a2),
      shareButton(L(`${cname(c)}の医療ニュース — 世界医療情報マップ`, `${cname(c)} health news — World Health News Map`), a2)),
    aqiSection(c),
    vaccineSection(c),
    tripSection(c),
    el("p", { class: "muted" }, L("読み込み中…", "Loading…")),
  ].filter(Boolean));   // replaceChildren は null を「null」という文字にするので除く
  panel.scrollTop = 0;
  // 国名から見えるように、画面の先頭（国名）までスクロールする
  // 先頭へ動かすのは、通知から開いた最初の1回だけ
  if (tapBox && !state.tapNews.scrolled) {
    state.tapNews.scrolled = true;
    requestAnimationFrame(() => panel.firstElementChild?.scrollIntoView({ block: "start", behavior: "smooth" }));
  }

  let data = { news: [], videos: [] };
  try { data = await countryData(a2); } catch { /* 未収集 */ }
  if (state.selected !== a2) return; // 読み込み中に別の国が選ばれた
  panel.lastElementChild.remove();

  const ytSearch = `https://www.youtube.com/results?search_query=${encodeURIComponent(L(`${c.ja} 医療 OR ${c.en} health`, `${c.en} health`))}`;
  panel.append(
    el("h3", {}, L("動画", "Videos"), el("span", { class: "count" }, per(data.videos.length, "本", "video", "videos"))),
    videoSizeControl(),
    videoBlock(data.videos) || el("div", { class: "empty-video" },
      L("この国の動画はまだ収集されていません（毎朝順番に収集しています）。", "No videos collected for this country yet (collected in rotation every morning)."),
      el("br"), el("a", { href: ytSearch, target: "_blank", rel: "noopener noreferrer" }, L("YouTube で探す →", "Search YouTube →"))),
  );
  // 国の動画がないときは世界の注目動画で代わりに映像を見られるようにする
  const gv = state.index?.global?.videos || [];
  if (!data.videos.length && gv.length) {
    panel.append(el("h3", {}, L("世界の注目動画", "Featured videos")), videoBlock(gv));
  }

  // ニュースは種類ごとの横のタブで分ける（医療・外交・政治・経済・文化・社会・スポーツ）
  const listWrap = el("div");
  const byType = Object.fromEntries(NEWS_TYPES.map(([k]) => [k, (k === "health" ? data.news || [] : (data.other || []).filter((n) => n.cats?.includes(k)))
    .slice().sort((a, b) => (b.date || "").localeCompare(a.date || ""))]));
  let tab = byType[state.newsTab] ? state.newsTab : "health";
  const tabs = el("div", { class: "news-tabs", role: "tablist", "aria-label": L("ニュースの種類", "News types") });
  const countEl = el("span", { class: "count" });
  const renderNews = () => {
    tabs.replaceChildren(...NEWS_TYPES.map(([k]) => el("button", { type: "button", role: "tab", class: "news-tab" + (k === tab ? " on" : ""),
      "aria-selected": String(k === tab), onclick: (ev) => { tab = k; state.newsTab = k; store(NEWS_TAB_KEY, k); renderNews(); } },
      typeName(k), el("span", { class: "n" }, String(byType[k].length)))));
    // 選んだタブが見える位置まで、タブの列だけを横に送る（画面全体は動かさない）
    requestAnimationFrame(() => { const on = tabs.querySelector(".on"); if (on) tabs.scrollLeft = on.offsetLeft - (tabs.clientWidth - on.offsetWidth) / 2; });
    const shown = byType[tab];
    countEl.textContent = L(`${typeName(tab)} 直近 ${shown.length} 件`, `${typeName(tab)}: ${per(shown.length, "", "recent article", "recent articles").trim()}`);
    listWrap.replaceChildren(langFilterBar(renderNews), newsList(applyLang(shown)),
      tab !== "health" && !("other" in data) ? el("p", { class: "muted" },
        L("医療以外のニュースは、次の収集（毎朝6時ごろ）から表示されます。", "Non-health news will appear after the next daily update.")) : "");
  };
  renderNews();
  if (state.disease) {
    const dzNews = data.news.filter((n) => n.tags?.includes(state.disease));
    panel.append(
      el("h3", {}, L(`${state.disease}の記事`, `${dname(state.disease)} news`), el("span", { class: "count" }, per(dzNews.length, "件", "article", "articles")),
        el("a", { class: "back", href: "#d-" + DISEASE_KEY.get(state.disease) }, L("← 分布に戻る", "← Back to map"))),
      newsList(dzNews));
  }
  panel.append(
    el("h3", { "data-foldkey": "country-news" }, L("📰 ニュース", "📰 News"), countEl),
    tabs,
    listWrap,
    el("h3", {}, L("公式情報・関連リンク", "Official sources & links")),
    usefulLinks(c),
    disclaimer(),
  );
}

function showOverview() {
  state.tapNews = null;   // 国の画面を閉じたら「通知のニュース」も終わり
  const panel = $("#panel");
  const idx = state.index;
  const inRegion = (c) => state.region === "all" || c.region === state.region;
  const ranking = state.countries.filter(inRegion)
    .map((c) => ({ c, n: countOf(c) })).filter((x) => x.n > 0)
    .sort((a, b) => b.n - a.n).slice(0, 15);
  const regionTitle = rname(state.region) || L("世界全体", "World");

  panel.replaceChildren(
    el("h2", {}, regionTitle),
    el("p", { class: "muted" }, L("地図上の国をクリックすると、その国の医療・感染症ニュースと動画を表示します。", "Click a country on the globe to see its health and outbreak news and videos.")),
    ...[alertBox(), myPlacesFeed(), typeChips()].filter(Boolean),   // replaceChildren は null を「null」という文字にするので除く
  );
  if (!idx) {
    panel.append(el("div", { class: "notice" },
      L("収集データがまだありません。", "No data collected yet. "), el("code", {}, "python3 scripts/collect.py"),
      L(" を実行するか、GitHub Actions の毎日の収集が動くのを待ってください。", " runs every morning via GitHub Actions.")));
    panel.append(disclaimer());
    return;
  }

  const gnews = idx.global.news.filter((n) => state.region === "all"
    || n.countries?.some((a2) => state.byA2.get(a2)?.region === state.region));
  const gvideos = idx.global.videos;

  panel.append(
    el("h3", {}, L("注目の動画", "Featured videos")),
    videoSizeControl(),
    videoBlock(gvideos) || el("p", { class: "muted" }, L("動画はまだありません。", "No videos yet.")),
    el("h3", {}, L("話題の病気", "Diseases in the news"), el("span", { class: "count" }, L("押すと分布を表示", "Tap to see where"))),
    diseaseChips(),
    el("h3", {}, L("記事の多い国", "Countries with the most news"), el("span", { class: "count" }, L("直近の記事数", "recent articles"))),
    ranking.length
      ? el("ol", { class: "rank" }, ranking.map(({ c, n }) => el("li", {},
          el("button", { onclick: () => { location.hash = c.a2; } }, cname(c)),
          el("span", { class: "muted" }, per(n, "件", "article", "articles") + (idx.countries[c.a2].tags.length ? L("・", " · ") + idx.countries[c.a2].tags.slice(0, 2).map(dname).join(L("・", ", ")) : "")))))
      : el("p", { class: "muted" }, L("データがありません。", "No data.")),
  );
  const listWrap = el("div");
  const renderNews = () => listWrap.replaceChildren(langFilterBar(renderNews), newsList(applyLang(gnews).slice(0, 30), { showCountries: true }));
  renderNews();
  panel.append(
    el("h3", {}, L("最新の世界の医療ニュース", "Latest global health news"), el("span", { class: "count" }, per(gnews.length, "件", "article", "articles"))),
    listWrap,
    el("h3", {}, L("収集元の状態", "Sources")),
    el("ul", { class: "muted" }, idx.sources.map((s) => el("li", {}, `${s.ok ? "✓" : "✗"} ${L(s.name, s.name_en || SOURCE_EN[s.name] || s.name)}${L(`（${s.count}件）`, ` (${s.count})`)}`))),
    disclaimer(),
  );
}

function diseaseChips() {
  const top = diseaseTotals().slice(0, 12);
  if (!top.length) return el("p", { class: "muted" }, L("病名の入った記事はまだありません。", "No disease mentions yet."));
  return el("div", { class: "chips dz-chips" }, top.map(([k, t]) =>
    el("a", { class: "chip dz", href: "#d-" + DISEASE_KEY.get(k) }, `${dname(k)} `, el("span", { class: "n" }, L(`${t.countries}か国`, `${t.countries}`)))));
}

async function showDisease(name) {
  const panel = $("#panel");
  const rows = state.countries.map((c) => ({ c, n: countOf(c) })).filter((x) => x.n > 0).sort((a, b) => b.n - a.n);
  const total = rows.reduce((s, x) => s + x.n, 0);
  const byRegion = d3.rollup(rows, (v) => v.length, (x) => x.c.region);
  const gnews = (state.index?.global?.news || []).filter((n) => n.tags?.includes(name));
  const q = encodeURIComponent(name);
  panel.replaceChildren(
    el("div", { class: "panel-head" },
      el("div", {}, el("h2", {}, L(`${name}の分布`, `${dname(name)}: where it's in the news`)),
        el("div", { class: "muted" }, L(`報道のある国 ${rows.length} か国・記事 ${total} 件`,
          `${per(rows.length, "", "country", "countries").trim()} · ${per(total, "", "article", "articles").trim()}`))),
      el("button", { class: "close", "aria-label": L("分布表示をやめる", "Close disease map"), onclick: () => { location.hash = ""; } }, "×")),
    rows.length ? el("button", { type: "button", class: "country-tour", onclick: () => startTour("d-" + DISEASE_KEY.get(name)) },
      L(`✈ ${name}の国をめぐるツアー`, `✈ Tour the countries with ${dname(name)}`)) : null,
    el("p", { class: "notice" },
      L("直近14日のニュース見出しに病名が出た国を、記事数で色分けしています。症例数や公式の流行地図ではありません。",
        "Countries are shaded by how many news headlines in the last 14 days mention this disease. This is not case data or an official outbreak map. "),
      L("流行状況の判断には WHO や各国保健当局の発表を確認してください。", "Check WHO and national health authorities for the actual situation.")),
    byRegion.size ? el("div", { class: "tags" }, [...byRegion].sort((a, b) => b[1] - a[1])
      .map(([r, n]) => el("span", { class: "tag" }, `${rname(r) || r} ${n}`))) : null,
    el("h3", {}, L("報道の多い国", "Most reported in"), el("span", { class: "count" }, L("押すとその国の記事", "tap for that country's news"))),
    rows.length
      ? el("ol", { class: "rank" }, rows.slice(0, 30).map(({ c, n }) => el("li", {},
          el("button", { onclick: () => { location.hash = c.a2; } }, cname(c)),
          el("span", { class: "muted" }, `${per(n, "件", "article", "articles")}${L("・", " · ")}${rname(c.region)}`))))
      : el("p", { class: "muted" }, L("直近の報道はありません。", "No recent news.")),
    gnews.length ? el("h3", {}, L("最新の関連ニュース", "Latest related news"), el("span", { class: "count" }, per(gnews.length, "件", "article", "articles"))) : null,
    gnews.length ? newsList(gnews.slice(0, 15), { showCountries: true }) : null,
    el("h3", {}, L("公式情報", "Official sources")),
    el("div", { class: "links" },
      el("a", { href: "https://www.who.int/emergencies/disease-outbreak-news", target: "_blank", rel: "noopener noreferrer" }, L("WHO 感染症アウトブレイク情報", "WHO Disease Outbreak News")),
      el("a", { href: "https://www.forth.go.jp/", target: "_blank", rel: "noopener noreferrer" }, L("FORTH（厚労省検疫所）", "FORTH (Japan quarantine, Japanese)")),
      el("a", { href: `https://news.google.com/search?q=${L(q, encodeURIComponent(dname(name)))}&${L("hl=ja&gl=JP&ceid=JP:ja", "hl=en-US&gl=US&ceid=US:en")}`, target: "_blank", rel: "noopener noreferrer" }, L("Googleニュースで検索", "Search Google News"))),
    disclaimer(),
  );
  panel.scrollTop = 0;
}

// 英語名を持たない古い索引のための収集元名
const SOURCE_EN = {
  "WHO ニュース": "WHO news", "WHO 感染症アウトブレイク情報 (DON)": "WHO Disease Outbreak News",
  "CDC 渡航者向け健康情報": "CDC Travelers' Health notices", "ECDC ニュース": "ECDC news",
  "Googleニュース (感染症・国際)": "Google News (Japanese: outbreaks)",
};

function disclaimer() {
  return el("p", { class: "disclaimer" }, L(
    "※ ニュースは各報道機関・公的機関のフィードから自動収集し、国名・病名は見出しから機械的に判定しています。"
    + "誤分類や重複がありえます。渡航・診療の判断には必ず各公的機関の一次情報を確認してください。"
    + "このサイトは個人が作成した非公式のツールで、WHO・外務省などの機関とは関係ありません。",
    "* News is collected automatically from media and public-agency feeds, and countries and diseases are detected from headlines by keyword, "
    + "so misclassification and duplicates can occur. Always check official sources before making travel or medical decisions. "
    + "This is an unofficial tool made by an individual and is not affiliated with WHO, the Ministry of Foreign Affairs of Japan or any other organization."),
    " ", el("a", { href: "https://ysk713.github.io/-/world-health-map/privacy.html", target: "_blank", rel: "noopener noreferrer" },
      L("プライバシーポリシー", "Privacy policy")));
}

init().catch((e) => {
  console.error(e);
  $("#panel").replaceChildren(el("div", { class: "notice" },
    "読み込みに失敗しました。ローカルで開く場合は ", el("code", {}, "python3 -m http.server"),
    " でサーバーを起動してから http://localhost:8000/ を開いてください。", el("br"), String(e)));
});
