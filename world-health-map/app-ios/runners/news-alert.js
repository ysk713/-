// 通知の見張り役（iPhone がアプリを閉じている間にときどき動かす。動く時刻は iPhone が決める）
// 登録（最大10か所）ごとに、新しいニュースがあれば通知する。
//   - 国: 病名の付いた新しい医療ニュース
//   - 都市: その都市の名前が見出しに出た新しい医療ニュース（日本・中国は国内ニュースも見る）
// 画面（app.js）から saveAlert で登録内容を受け取り、端末に保存しておく。
// できるだけ早く知らせるため、毎朝まとめて集めたデータに加えて、登録した場所の最新の見出しを
// Google ニュースから直接見に行く（DISEASES・CATEGORIES はアプリを組み立てるときに先頭へ書き込まれる）。
const BASE = "https://ysk713.github.io/-/world-health-map/data/news/";
const KEEP_DAYS = 3;     // これより古い記事は知らせない
const SEEN_MAX = 400;    // 登録ごとに覚えておく記事の数

const kvGet = (key, fallback) => {
  try { const v = CapacitorKV.get(key); return v && v.value ? JSON.parse(v.value) : fallback; } catch (e) { return fallback; }
};
const kvSet = (key, value) => CapacitorKV.set(key, JSON.stringify(value));

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ": " + r.status);
  return typeof r.json === "function" ? r.json() : JSON.parse(await r.text());
}

// 見出しに都市の名前が出ているか（英語は単語として、日本語は文字の並びとして）
function mentions(n, aliases) {
  const t = `${n.title || ""} ${n.title_ja || ""}`;
  return aliases.some((a) => (/^[\x00-\x7f]+$/.test(a)
    ? new RegExp(`\\b${a.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i").test(t)
    : t.includes(a)));
}

// ---- Google ニュースの最新の見出し（直近1日） ----
const DIS = typeof DISEASES === "object" ? Object.entries(DISEASES).map(([label, words]) => [label, new RegExp(words.map((w) =>
  /^[\x00-\x7f]+$/.test(w) ? `(?:^|[^A-Za-z])${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![A-Za-z])` : w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"),
  words.every((w) => !/^[\x00-\x7f]+$/.test(w) || w === w.toUpperCase()) ? "" : "i")]) : [];
const CAT = typeof CATEGORIES === "object" ? Object.entries(CATEGORIES).filter(([k]) => !k.startsWith("_")).map(([k, v]) => [k,
  [...(v.ja || [])].map((w) => (t) => t.includes(w)).concat((v.en || []).map((w) => { const re = new RegExp(`(?:^|[^A-Za-z])${w}(?![A-Za-z])`, w === w.toUpperCase() ? "" : "i"); return (t) => re.test(t); }))]) : [];
const tagsOf = (t) => DIS.filter(([, re]) => re.test(t)).map(([label]) => label);
const catsOf = (t) => CAT.filter(([, tests]) => tests.some((f) => f(t))).map(([k]) => k);
const unescape = (s) => s.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&").trim();
async function liveNews(name, lang) {
  if (!name) return [];
  const p = lang === "ja" ? "hl=ja&gl=JP&ceid=JP:ja" : "hl=en-US&gl=US&ceid=US:en";
  try {
    const r = await fetch(`https://news.google.com/rss/search?q=${encodeURIComponent(`"${name}" when:1d`)}&${p}`);
    if (!r.ok) return [];
    const xml = await r.text();
    return (xml.match(/<item>[\s\S]*?<\/item>/g) || []).slice(0, 40).map((it) => {
      const get = (tag) => { const m = it.match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)<\\/${tag}>`)); return m ? unescape(m[1]) : ""; };
      const source = get("source");
      let title = get("title");
      if (source && title.endsWith(" - " + source)) title = title.slice(0, -source.length - 3);
      const date = get("pubDate");
      return { title, link: get("link"), source, date: date ? new Date(date).toISOString() : "", lang, tags: tagsOf(title), cats: catsOf(title) };
    }).filter((n) => n.title && n.link);
  } catch (e) {
    return [];
  }
}

// 通知を出す。@capacitor/background-runner 3 は scheduleAt（日時）が必須で、ないと例外になって通知が出ない。
// 今か過去の日時だと部品の中で「0秒後」の通知になって失敗するので、少し先の日時にする
function notify(n) {
  CapacitorNotifications.schedule([{ ...n, scheduleAt: new Date(Date.now() + 3000) }]);
}
// 最後に確かめた結果を残す（画面の「通知のテスト」の欄に出す。バックグラウンドで動いたかの確認用）
const record = (r) => { try { kvSet("alert-last", { at: new Date().toISOString(), ...r }); } catch (e) { /* 残せなくても続ける */ } };

// 通知をタップしたときに開くニュース（通知の extra に入れる。タップされると iPhone 側が "alert-tapped" に書き、画面が takeTap で受け取る）
const tapInfo = (a2, n) => ({ a2, link: n.link || "", title: n.title || "", title_ja: n.title_ja || "", source: n.source || "", date: n.date || "", lang: n.lang || "" });

addEventListener("testNotify", async (resolve, reject, args) => {
  try {
    const ja = args && args.lang === "ja";
    // 登録した最初の場所の最新ニュースを添え、タップするとそのニュースを開けることも試せるようにする
    let head = null, a2 = "";
    try {
      const cfg = kvGet("alert", null);
      const e = cfg && cfg.entries && cfg.entries[0];
      if (e) {
        const d = await getJSON(BASE + e.a2 + ".json?t=" + Date.now());
        head = (d.news || []).slice().sort((x, y) => (y.date || "").localeCompare(x.date || ""))[0] || null;
        a2 = e.a2;
      }
    } catch (err) { /* ニュースが取れなくてもテストの通知は出す */ }
    const shown = head ? (ja && head.title_ja ? head.title_ja : head.title) : "";
    notify({
      id: 999,
      title: ja ? "Health Map：通知のテスト" : "Health Map: test alert",
      body: head
        ? (ja ? `タップすると、このニュースを開きます：${shown}` : `Tap to open this news: ${shown}`)
        : (ja ? "通知はこのように届きます。登録した場所に新しいニュースが出たら知らせます。" : "Alerts will look like this. You will be told when there is new news for your places."),
      threadIdentifier: "whm-test",
      ...(head ? { extra: tapInfo(a2, head) } : {}),
    });
    resolve({ ok: true });
  } catch (e) {
    reject(e);
  }
});

// 通知をタップしたときのニュースを画面に渡す（一度渡したら消す）
addEventListener("takeTap", (resolve) => {
  const t = kvGet("alert-tapped", null);
  try { CapacitorKV.remove("alert-tapped"); } catch (e) { /* 消せなくても続ける */ }
  resolve(t && t.a2 ? t : {});
});

addEventListener("alertStatus", (resolve) => {
  resolve(kvGet("alert-last", {}));
});

addEventListener("saveAlert", (resolve, reject, args) => {
  try {
    // 以前の形（countries）も受け取る
    const entries = args.entries || (args.countries || []).map((c) => ({ a2: c.a2, name: c.name }));
    kvSet("alert", { entries: entries.slice(0, 10), lang: args.lang || "en", types: args.types || ["health"], typeNames: args.typeNames || {}, hours: args.hours || null });
    resolve();
  } catch (e) {
    reject(e);
  }
});

addEventListener("checkNews", async (resolve, reject) => {
  try {
    const cfg = kvGet("alert", null);
    const entries = (cfg && (cfg.entries || (cfg.countries || []).map((c) => ({ a2: c.a2, name: c.name })))) || [];
    if (!entries.length) { record({ checked: 0, sent: 0 }); return resolve({ checked: 0 }); }
    // 通知する時間帯の外では知らせない（既読にもしないので、時間帯に入ってから知らせる）
    const quiet = (() => {
      const h = cfg.hours;
      if (!h || h.from === h.to) return false;
      const now = new Date().getHours();
      return h.from < h.to ? !(now >= h.from && now < h.to) : !(now >= h.from || now < h.to);   // 22時〜6時のように日をまたぐ指定もできる
    })();
    const seen = kvGet("alert-seen", {});
    let nextId = kvGet("alert-id", 1000);
    const since = Date.now() - KEEP_DAYS * 86400e3;
    const ja = cfg.lang === "ja";
    // 通知するニュースの種類（医療・外交・政治・経済など。画面で選んだもの）
    const types = new Set(cfg.types && cfg.types.length ? cfg.types : ["health"]);
    const typeNames = cfg.typeNames || {};
    const cache = {};
    const newsOf = async (a2) => {
      if (cache[a2]) return cache[a2];
      let health = [], other = [];
      try {
        const d = await getJSON(BASE + a2 + ".json?t=" + Date.now());
        health = d.news || [];
        other = (d.other || []).filter((n) => (n.cats || []).some((k) => types.has(k)));
      } catch (e) { /* 取れない国は飛ばす */ }
      if (a2 === "JP" || a2 === "CN") {
        try { health = health.concat((await getJSON(BASE + "domestic-" + a2 + ".json?t=" + Date.now())).news || []); } catch (e) { /* なくてもよい */ }
      }
      const fresh = (l) => l.filter((n) => n.date && Date.parse(n.date) >= since);
      return (cache[a2] = { health: types.has("health") ? fresh(health) : [], other: fresh(other) });
    };
    // 登録した場所の名前で、Google ニュースの最新の見出しを直接見に行く（毎朝の収集を待たない）
    const live = {};
    const liveOf = async (e) => {
      const key = e.city ? e.a2 + ":" + e.city.id : e.a2;
      if (live[key]) return live[key];
      const names = e.city ? [[e.city.nameEn, "en"], [e.city.nameJa, "ja"]] : [[e.nameEn, "en"], [e.nameJa, "ja"]];
      const got = (await Promise.all(names.map(([n, l]) => liveNews(n, l)))).flat().filter((n) => n.date && Date.parse(n.date) >= since);
      return (live[key] = {
        health: types.has("health") ? got.filter((n) => n.tags.length) : [],
        other: got.filter((n) => !n.tags.length && n.cats.some((k) => types.has(k))),
      });
    };
    let sent = 0, failed = "";
    for (const e of entries) {
      const key = e.city ? e.a2 + ":" + e.city.id : e.a2;
      const got = await newsOf(e.a2);
      const lv = await liveOf(e);
      // 国: 医療は病名の付いた記事、ほかの種類はその種類の記事。都市: 名前が見出しに出た記事
      const all = [...(e.city ? got.health : got.health.filter((n) => n.tags && n.tags.length)), ...got.other];
      const fromData = e.city ? all.filter((n) => mentions(n, e.city.aliases || [e.city.name])) : all;
      // 最新の見出しを先に（同じ見出しは1つにする）
      const seenTitle = new Set();
      const news = [...lv.health, ...lv.other, ...fromData].sort((a, b) => (b.date || "").localeCompare(a.date || ""))
        .filter((n) => { const t = (n.title || "").toLowerCase(); if (seenTitle.has(t)) return false; seenTitle.add(t); return true; });
      const first = !seen[key];     // 登録した直後は、今ある記事を「既読」にするだけで知らせない
      if (quiet && !first) continue;
      const known = new Set(seen[key] || []);
      const fresh = news.filter((n) => !known.has(n.link));
      if (!first && fresh.length) {
        // 見出しに添える言葉: 病名、なければニュースの種類（外交・経済など）
        const tags = [...new Set(fresh.flatMap((n) => (n.tags && n.tags.length ? n.tags : (n.cats || []).filter((k) => types.has(k)).map((k) => typeNames[k] || k))))].slice(0, 3);
        const head = fresh[0];
        const place = e.city ? (ja ? `${e.city.name}（${e.name}）` : `${e.city.name} (${e.name})`) : e.name;
        const more = fresh.length > 1 ? (ja ? `（ほか${fresh.length - 1}件）` : ` (+${fresh.length - 1} more)`) : "";
        try {
          notify({
          id: nextId++,
          title: tags.length ? (ja ? `${place}：${tags.join("・")}` : `${place}: ${tags.join(", ")}`) : (ja ? `${place}：新しいニュース` : `${place}: new news`),
          body: (ja && head.title_ja ? head.title_ja : head.title) + more,
          threadIdentifier: "whm-" + key,
          extra: tapInfo(e.a2, head),
          });
          sent++;
        } catch (err) {
          // 出せなかったときは既読にしない（次に確かめたときにもう一度知らせる）
          failed = String(err && err.message || err);
          continue;
        }
      }
      seen[key] = [...news.map((n) => n.link), ...(seen[key] || [])].filter((v, i, a) => a.indexOf(v) === i).slice(0, SEEN_MAX);
    }
    kvSet("alert-seen", seen);
    kvSet("alert-id", nextId > 2000000000 ? 1000 : nextId);
    record({ checked: entries.length, sent, error: failed || undefined });
    resolve({ checked: entries.length, sent });
  } catch (e) {
    record({ error: String(e && e.message || e) });
    reject(e);
  }
});
