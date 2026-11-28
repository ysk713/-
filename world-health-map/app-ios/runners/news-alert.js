// 通知の見張り役（iPhone がアプリを閉じている間にときどき動かす。動く時刻は iPhone が決める）
// 登録した国の医療ニュースのうち、病名の付いた新しい記事があれば通知する。
// 画面（app.js）から saveAlert で登録内容を受け取り、端末に保存しておく。
const BASE = "https://ysk713.github.io/-/world-health-map/data/news/";
const KEEP_DAYS = 3;     // これより古い記事は知らせない
const SEEN_MAX = 400;    // 国ごとに覚えておく記事の数

const kvGet = (key, fallback) => {
  try { const v = CapacitorKV.get(key); return v && v.value ? JSON.parse(v.value) : fallback; } catch (e) { return fallback; }
};
const kvSet = (key, value) => CapacitorKV.set(key, JSON.stringify(value));

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ": " + r.status);
  return typeof r.json === "function" ? r.json() : JSON.parse(await r.text());
}

addEventListener("saveAlert", (resolve, reject, args) => {
  try {
    kvSet("alert", { countries: args.countries || [], lang: args.lang || "en" });
    resolve();
  } catch (e) {
    reject(e);
  }
});

addEventListener("checkNews", async (resolve, reject) => {
  try {
    const cfg = kvGet("alert", null);
    if (!cfg || !cfg.countries || !cfg.countries.length) return resolve({ checked: 0 });
    const seen = kvGet("alert-seen", {});
    let nextId = kvGet("alert-id", 1000);
    const since = Date.now() - KEEP_DAYS * 86400e3;
    const ja = cfg.lang === "ja";
    let sent = 0;
    for (const c of cfg.countries) {
      let data;
      try { data = await getJSON(BASE + c.a2 + ".json?t=" + Date.now()); } catch (e) { continue; }
      const news = (data.news || []).filter((n) => n.tags && n.tags.length && n.date && Date.parse(n.date) >= since);
      const first = !seen[c.a2];     // 登録した直後は、今ある記事を「既読」にするだけで知らせない
      const known = new Set(seen[c.a2] || []);
      const fresh = news.filter((n) => !known.has(n.link));
      if (!first && fresh.length) {
        const tags = [...new Set(fresh.flatMap((n) => n.tags))].slice(0, 3);
        const head = fresh[0];
        const more = fresh.length > 1 ? (ja ? `（ほか${fresh.length - 1}件）` : ` (+${fresh.length - 1} more)`) : "";
        CapacitorNotifications.schedule([{
          id: nextId++,
          title: ja ? `${c.name}：${tags.join("・")}` : `${c.name}: ${tags.join(", ")}`,
          body: (ja && head.title_ja ? head.title_ja : head.title) + more,
          threadIdentifier: "whm-" + c.a2,
          extra: { a2: c.a2 },
        }]);
        sent++;
      }
      seen[c.a2] = [...news.map((n) => n.link), ...(seen[c.a2] || [])].filter((v, i, a) => a.indexOf(v) === i).slice(0, SEEN_MAX);
    }
    kvSet("alert-seen", seen);
    kvSet("alert-id", nextId > 2000000000 ? 1000 : nextId);
    resolve({ checked: cfg.countries.length, sent });
  } catch (e) {
    reject(e);
  }
});
