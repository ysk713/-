// Pages 版（kokushi-app/index.html）から、アプリに入れるファイル一式（www/）を作る。
//   - 画面・楽器の音源（snd/）・歌声（voice/ の s…）・過去問（data/）をアプリに入れる（電波がなくても動く）
//   - window.KOKUSHI_IOS=1 にすると、VOICEVOX 連携・PC保存版などパソコン向けの機能が隠れる
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, "..");
const out = path.join(here, "www");

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
for (const d of ["snd", "data", "songs", "img"]) fs.cpSync(path.join(src, d), path.join(out, d), { recursive: true });
// 声は「歌う」で使う歌声（s…）と前奏の掛け声（b0）だけを入れる（ラップの話し声は使わないので、アプリを小さくするため外す）
{
  const vin = path.join(src, "voice"), vout = path.join(out, "voice");
  fs.mkdirSync(vout, { recursive: true });
  const man = JSON.parse(fs.readFileSync(path.join(vin, "clips.json"), "utf8"));
  const keep = id => id.startsWith("s") || id === "b0";
  man.clips = Object.fromEntries(Object.entries(man.clips).filter(([id]) => keep(id)));
  if (man.text) man.text = Object.fromEntries(Object.entries(man.text).filter(([id]) => keep(id)));
  for (const f of Object.values(man.clips)) fs.copyFileSync(path.join(vin, f), path.join(vout, f));
  fs.writeFileSync(path.join(vout, "clips.json"), JSON.stringify(man));
}

let html = fs.readFileSync(path.join(src, "index.html"), "utf8");
const flag = "<script>window.KOKUSHI_PAGES=1;</script>";
if (!html.includes(flag)) throw new Error("index.html に KOKUSHI_PAGES の目印が見つかりません（python3 kokushi-app/build.py を先に）");
html = html.replace(flag, "<script>window.KOKUSHI_PAGES=0;window.KOKUSHI_IOS=1;</script>");
// アプリのページの住所は capacitor://localhost。CSP の 'self' だけでは、アプリに入れた音源・声・過去問を読めないことがあるため、明示して許可する
const APP = "capacitor://localhost";
const before = html;
html = html.replace(/(<meta http-equiv="Content-Security-Policy" content=")([^"]*)(")/, (m, a, csp, z) => {
  csp = csp.replace(/connect-src ([^;]*)/, (x, v) => `connect-src ${APP} ${v}`)
           .replace(/media-src ([^;]*)/, (x, v) => `media-src ${APP} ${v}`)
           .replace(/img-src ([^;]*)/, (x, v) => `img-src ${APP} ${v}`);
  return a + csp + z;
});
if (html === before || !html.includes(`connect-src ${APP}`)) throw new Error("CSP を書き換えられませんでした");
fs.writeFileSync(path.join(out, "index.html"), html);
const size = (d) => fs.readdirSync(d, { recursive: true }).reduce((a, f) => { const p = path.join(d, f); return a + (fs.statSync(p).isFile() ? fs.statSync(p).size : 0); }, 0);
console.log(`www/ を作りました（${(size(out) / 1e6).toFixed(1)} MB）`);
