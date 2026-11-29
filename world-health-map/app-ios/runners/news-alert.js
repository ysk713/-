// 通知の見張り役（iPhone がアプリを閉じている間にときどき動かす。動く時刻は iPhone が決める）
// 登録（最大10か所）ごとに、新しいニュースがあれば通知する。
//   - 国: 病名の付いた新しい医療ニュース
//   - 都市: その都市の名前が見出しに出た新しい医療ニュース（日本・中国は国内ニュースも見る）
// 画面（app.js）から saveAlert で登録内容を受け取り、端末に保存しておく。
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

addEventListener("saveAlert", (resolve, reject, args) => {
  try {
    // 以前の形（countries）も受け取る
    const entries = args.entries || (args.countries || []).map((c) => ({ a2: c.a2, name: c.name }));
    kvSet("alert", { entries: entries.slice(0, 10), lang: args.lang || "en", types: args.types || ["health"], typeNames: args.typeNames || {} });
    resolve();
  } catch (e) {
    reject(e);
  }
});

addEventListener("checkNews", async (resolve, reject) => {
  try {
    const cfg = kvGet("alert", null);
    const entries = (cfg && (cfg.entries || (cfg.countries || []).map((c) => ({ a2: c.a2, name: c.name })))) || [];
    if (!entries.length) return resolve({ checked: 0 });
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
    let sent = 0;
    for (const e of entries) {
      const key = e.city ? e.a2 + ":" + e.city.id : e.a2;
      const got = await newsOf(e.a2);
      // 国: 医療は病名の付いた記事、ほかの種類はその種類の記事。都市: 名前が見出しに出た記事
      const all = [...(e.city ? got.health : got.health.filter((n) => n.tags && n.tags.length)), ...got.other];
      const news = e.city ? all.filter((n) => mentions(n, e.city.aliases || [e.city.name])) : all;
      const first = !seen[key];     // 登録した直後は、今ある記事を「既読」にするだけで知らせない
      const known = new Set(seen[key] || []);
      const fresh = news.filter((n) => !known.has(n.link));
      if (!first && fresh.length) {
        // 見出しに添える言葉: 病名、なければニュースの種類（外交・経済など）
        const tags = [...new Set(fresh.flatMap((n) => (n.tags && n.tags.length ? n.tags : (n.cats || []).filter((k) => types.has(k)).map((k) => typeNames[k] || k))))].slice(0, 3);
        const head = fresh[0];
        const place = e.city ? (ja ? `${e.city.name}（${e.name}）` : `${e.city.name} (${e.name})`) : e.name;
        const more = fresh.length > 1 ? (ja ? `（ほか${fresh.length - 1}件）` : ` (+${fresh.length - 1} more)`) : "";
        CapacitorNotifications.schedule([{
          id: nextId++,
          title: tags.length ? (ja ? `${place}：${tags.join("・")}` : `${place}: ${tags.join(", ")}`) : (ja ? `${place}：新しいニュース` : `${place}: new news`),
          body: (ja && head.title_ja ? head.title_ja : head.title) + more,
          threadIdentifier: "whm-" + key,
          extra: { a2: e.a2 },
        }]);
        sent++;
      }
      seen[key] = [...news.map((n) => n.link), ...(seen[key] || [])].filter((v, i, a) => a.indexOf(v) === i).slice(0, SEEN_MAX);
    }
    kvSet("alert-seen", seen);
    kvSet("alert-id", nextId > 2000000000 ? 1000 : nextId);
    resolve({ checked: entries.length, sent });
  } catch (e) {
    reject(e);
  }
});
