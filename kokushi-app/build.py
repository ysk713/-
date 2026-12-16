#!/usr/bin/env python3
"""医師国試ドリル：src/app.html（claude.ai 版と共通の本体）から GitHub Pages 版の index.html を作る。

使い方:  python3 kokushi-app/build.py

Pages 版でしていること
- ページ全体の骨組み（<!doctype html> など）を付ける
- Content-Security-Policy で外部への通信を禁止する。例外は同じフォルダの音源（snd/）と、
  同じPCで動く VOICEVOX（http://127.0.0.1:50021）だけ
- Google Fonts の読み込みを外す（外部通信になるため。文字はPCにある書体で表示）
- window.KOKUSHI_PAGES=1 を入れる（VOICEVOX 連携と「PC保存版をつくる」が有効になる）
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "src" / "app.html").read_text(encoding="utf-8")

# Google Fonts を外す
src = re.sub(r'<link[^>]*fonts\.(googleapis|gstatic)\.com[^>]*>\s*', "", src)
assert "fonts.googleapis" not in src
# <title> と viewport-fit の目印は head に移す
m = re.search(r"<title>.*?</title>\s*", src)
title = m.group(0).strip() if m else "<title>医師国試ドリル</title>"
src = src.replace(m.group(0), "") if m else src
src = re.sub(r'<meta name="claude:viewport-fit-sides"[^>]*>\s*', "", src)

CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; "
       "img-src 'self' data: blob:; media-src 'self' blob: data:; font-src data:; "
       "connect-src 'self' blob: data: http://127.0.0.1:50021 http://localhost:50021; "
       "base-uri 'none'; form-action 'none'")

head = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
{title}
<meta name="description" content="医師国家試験の分野別演習・復習と、分野×音楽で作る暗記ソング">
<style>:root{{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}}body{{margin:0;font:14px system-ui,sans-serif}}img{{max-width:100%}}[hidden]{{display:none!important}}</style>
<script>window.KOKUSHI_PAGES=1;</script>
</head>
<body>
"""
out = head + src + "\n</body>\n</html>\n"
(HERE / "index.html").write_text(out, encoding="utf-8")
print("kokushi-app/index.html を作りました（%d KB）" % (len(out.encode()) // 1024))
