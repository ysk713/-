// Pages 版（kokushi-app/index.html）から、アプリに入れるファイル一式（www/）を作る。
//   - 画面・楽器の音源（snd/）・録音した人の声（voice/）・過去問（data/）をすべてアプリに入れる（電波がなくても動く）
//   - window.KOKUSHI_IOS=1 にすると、VOICEVOX 連携・PC保存版などパソコン向けの機能が隠れる
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, "..");
const out = path.join(here, "www");

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
for (const d of ["snd", "voice", "data"]) fs.cpSync(path.join(src, d), path.join(out, d), { recursive: true });

let html = fs.readFileSync(path.join(src, "index.html"), "utf8");
const flag = "<script>window.KOKUSHI_PAGES=1;</script>";
if (!html.includes(flag)) throw new Error("index.html に KOKUSHI_PAGES の目印が見つかりません（python3 kokushi-app/build.py を先に）");
html = html.replace(flag, "<script>window.KOKUSHI_PAGES=0;window.KOKUSHI_IOS=1;</script>");
fs.writeFileSync(path.join(out, "index.html"), html);
const size = (d) => fs.readdirSync(d, { recursive: true }).reduce((a, f) => { const p = path.join(d, f); return a + (fs.statSync(p).isFile() ? fs.statSync(p).size : 0); }, 0);
console.log(`www/ を作りました（${(size(out) / 1e6).toFixed(1)} MB）`);
