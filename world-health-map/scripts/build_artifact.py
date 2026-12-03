#!/usr/bin/env python3
"""claude.ai 版（アーティファクト）の公開用ファイルを artifact/ に作る。

使い方（world-health-map フォルダで）:
    python3 scripts/build_artifact.py

できたフォルダ（artifact/）の中身（250ほどのファイル）を Claude Code の publish_files で
https://claude.ai/artifact/59HVkhC9x6A1m681bXLshk に出す（1回に送れるのは256ファイルまで）。

claude.ai 版の違い:
- style.css と app.js を index.html に埋め込む（d3・topojson は claude.ai でも読める jsDelivr のまま）
- 地図の形（world-atlas）は外から読めないので data/world.json として同梱する
- 収集データは毎朝更新されるが、claude.ai 版は組み立てた時点のデータで止まる
- 外の画像・音声・動画の埋め込みは読めない: 動画は YouTube へのリンク、国歌は一覧（anthems.json）を入れないのでボタンが出ない
"""
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifact"
WORLD_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-50m.json"
SKIP = {"anthems.json"}

PREAMBLE = """<script>
window.WHM_ARTIFACT = true;
window.WHM_WORLD_URL = "data/world.json";
// 同梱ファイルは問い合わせ文字列（?t=...）なしで読む。国ごとの地名（data/places/XX.json）は1つにまとめた data/places.json から返す
{ const f = window.fetch.bind(window);
  let places = null;
  window.fetch = async (u, o) => {
    if (typeof u !== "string" || /^https?:/i.test(u)) return f(u, o);
    u = u.replace(/\\?t=\\d+$/, "");
    const m = u.match(/^data\\/places\\/([A-Z]{2})\\.json$/);
    if (!m) return f(u, o);
    places ??= f("data/places.json").then((r) => r.json());
    const g = (await places)[m[1]];
    return g ? new Response(JSON.stringify(g), { headers: { "Content-Type": "application/json" } }) : new Response("", { status: 404 });
  }; }
</script>
"""


def main():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    js = (ROOT / "app.js").read_text(encoding="utf-8")
    if "</script" in js.lower() or "</style" in css.lower():
        sys.exit("app.js / style.css に閉じタグの文字列があり、埋め込めません")

    import re
    html, n1 = re.subn(r'<link rel="stylesheet" href="style\.css[^"]*">', lambda m: f"<style>\n{css}\n</style>", html)
    html, n2 = re.subn(r'<script src="app\.js[^"]*"></script>', lambda m: f"{PREAMBLE}<script>\n{js}\n</script>", html)
    # 共有カードの情報は claude.ai 版には要らない
    html = re.sub(r'\s*<meta (property="og:|name="twitter:)[^>]*>', "", html)
    html = re.sub(r'\s*<link rel="canonical"[^>]*>', "", html)
    html = re.sub(r'\s*<!-- SNS で共有したときのカード表示 -->', "", html)
    if n1 != 1 or n2 != 1:
        sys.exit(f"index.html の置き換えに失敗しました（css={n1}, js={n2}）")
    if not html.lstrip().lower().startswith("<!doctype html"):
        sys.exit("index.html が <!doctype html> で始まっていません")

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data").mkdir(parents=True)
    (OUT / "index.html").write_text(html, encoding="utf-8")

    data = ROOT / "data"
    count = 0
    for p in sorted(data.rglob("*.json")):
        if p.name in SKIP and p.parent == data or p.parent.name == "places":
            continue
        dst = OUT / p.relative_to(ROOT)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        count += 1

    places = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((data / "places").glob("*.json"))}
    (OUT / "data" / "places.json").write_text(json.dumps(places, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    count += 1

    cache = ROOT / "scripts" / ".cache" / "countries-50m.json"
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(WORLD_URL, timeout=60) as r:
            body = r.read()
        json.loads(body)  # 壊れていないか
        cache.write_bytes(body)
    shutil.copy2(cache, OUT / "data" / "world.json")

    files = sorted(str(p.relative_to(OUT)) for p in OUT.rglob("*") if p.is_file())
    size = sum((OUT / f).stat().st_size for f in files)
    print(f"artifact/ に {len(files)} ファイル（データ {count + 1}）, 合計 {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
