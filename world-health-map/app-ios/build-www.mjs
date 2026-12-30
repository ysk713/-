// Web アプリ（world-health-map/）から、アプリに入れるファイル一式（www/）を作る。
//   - 画面のファイルと、毎日は変わらないデータ（国・地名・空港）はアプリに入れる
//   - 毎朝変わる収集データ（data/news/）は、公開サイトから読む（app.js の NATIVE / DATA_BASE）
//   - d3・topojson・世界地図は外のサイトから読まず、アプリに入れる
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, "..");
const out = path.join(here, "www");
const DATA_BASE = "https://ysk713.github.io/-/world-health-map/";

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(path.join(out, "lib"), { recursive: true });
fs.mkdirSync(path.join(out, "data"), { recursive: true });

for (const f of ["app.js", "style.css", "city3d.js"]) fs.copyFileSync(path.join(src, f), path.join(out, f));
for (const f of ["countries.json", "airports.json", "airports-all.json", "missions.json", "anthems.json"]) fs.copyFileSync(path.join(src, "data", f), path.join(out, "data", f));
fs.cpSync(path.join(src, "data", "places"), path.join(out, "data", "places"), { recursive: true });
fs.cpSync(path.join(src, "data", "city3d"), path.join(out, "data", "city3d"), { recursive: true });   // 3Dの街（実際の建物）
// 通知の見張り役（Background Runner が読む）
fs.cpSync(path.join(here, "runners"), path.join(out, "runners"), { recursive: true });
// 見張り役が自分で最新のニュースを見に行くときに使う、病名とニュースの種類の見分け方（収集と同じもの）を書き込む
{
  const diseases = JSON.parse(fs.readFileSync(path.join(src, "scripts", "diseases.json"), "utf8"));
  const categories = JSON.parse(fs.readFileSync(path.join(src, "scripts", "sources.json"), "utf8")).general_news?.categories || {};
  const runner = path.join(out, "runners", "news-alert.js");
  fs.writeFileSync(runner, `const DISEASES = ${JSON.stringify(diseases)};\nconst CATEGORIES = ${JSON.stringify(categories)};\n` + fs.readFileSync(runner, "utf8"));
}

const mod = (p) => path.join(here, "node_modules", p);
fs.copyFileSync(mod("d3/dist/d3.min.js"), path.join(out, "lib", "d3.min.js"));
// iPhone の部品（通知・位置情報・共有）を画面から呼び出すための Capacitor の本体（registerPlugin）
fs.copyFileSync(mod("@capacitor/core/dist/capacitor.js"), path.join(out, "lib", "capacitor.js"));
fs.copyFileSync(mod("topojson-client/dist/topojson-client.min.js"), path.join(out, "lib", "topojson-client.min.js"));
fs.copyFileSync(mod("world-atlas/countries-50m.json"), path.join(out, "data", "world.json"));

let html = fs.readFileSync(path.join(src, "index.html"), "utf8");
const swap = (from, to) => {
  if (!html.includes(from)) throw new Error(`index.html に見つかりません: ${from}`);
  html = html.replace(from, to);
};
swap('<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>', '<script src="lib/capacitor.js"></script>\n  <script src="lib/d3.min.js"></script>');
swap('<script src="https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/dist/topojson-client.min.js"></script>', '<script src="lib/topojson-client.min.js"></script>');
html = html.replace(/<script src="app\.js[^"]*"><\/script>/, () =>
  `<script>window.WHM_NATIVE = true; window.WHM_DATA_BASE = ${JSON.stringify(DATA_BASE)}; window.WHM_WORLD_URL = "data/world.json";</script>\n  <script src="app.js"></script>`);
html = html.replace(/style\.css\?v=[^"]*/, "style.css");
// アプリ版は画面全体の拡大を止める（地図の拡大は2本指で地図だけが大きくなる。ボタンを続けて押したときに画面が拡大したまま戻らなくなるのを防ぐ）
html = html.replace('content="width=device-width, initial-scale=1"', 'content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover"');
// アプリでは使わない SNS 用の情報を外す
html = html.replace(/\s*<!-- SNS[\s\S]*?<link rel="canonical"[^>]*>/, "");
fs.writeFileSync(path.join(out, "index.html"), html);
console.log(`www/ を作りました（収集データは ${DATA_BASE} から読みます）`);
