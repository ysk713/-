"""できた完成曲（songs-raw）を、iPhone で聞いて選ぶための1ファイルのページにする（音は HE-AAC 48kbps で埋め込む）。
実行: python3 kokushi-app/tools/ace/make_preview.py  → kokushi-app/tools/ace/preview/songs.html（リポジトリには入れない）"""
import json, os, subprocess, base64, html
import ace_song as A
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "songs-raw"); OUT = os.path.join(HERE, "preview")
os.makedirs(os.path.join(OUT, "m4a"), exist_ok=True)
meta = json.load(open(os.path.join(RAW, "songs.json"), encoding="utf-8"))
GJ = {"hiphop": "ヒップホップ", "lofi": "Lo-fi", "trap": "トラップ", "jazz": "ジャズ・ヒップホップ", "wa": "和風", "jpop": "J-POP",
      "rock": "ロック", "edm": "EDM", "reggae": "レゲエ", "funk": "ファンク", "citypop": "シティポップ"}
songs = []
for sub in A.SUBJECTS:
    for key in (sub, sub + "#2", sub + "#3"):
        if key not in meta: continue
        m = meta[key]; src = os.path.join(RAW, m["file"]); dst = os.path.join(OUT, "m4a", m["file"][:-4] + ".m4a")
        if not os.path.exists(dst):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-c:a", "aac_at", "-profile:a", "4", "-b:a", "48k", dst], check=True)
        songs.append({"key": key, "sub": sub, "n": int(key.split("#")[1]) if "#" in key else 1,
                      "genre": GJ.get(m.get("genre", "hiphop"), m.get("genre", "hiphop")), "voice": "男性" if m.get("voice") == "m" else "女性",
                      "lines": [[l["text"], l["qid"]] for l in m["lines"]], "marks": m.get("marks", []),
                      "src": "data:audio/mp4;base64," + base64.b64encode(open(dst, "rb").read()).decode()})
page = """<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>ラップで国試 ACE-Step 試作曲</title><style>
body{font-family:-apple-system,sans-serif;margin:0;background:#111;color:#eee}h1{font-size:18px;margin:12px}
.s{margin:6px 10px;padding:10px;border-radius:10px;background:#222}.s b{font-size:16px}.s small{color:#aaa;margin-left:6px}
button{font-size:15px;padding:6px 14px;border-radius:8px;border:0;background:#3a7;color:#fff;margin-left:8px}
#np{position:sticky;top:0;background:#000;padding:10px;border-bottom:1px solid #333}#np audio{width:100%}
#ly{padding:6px 12px 80px}#ly div{padding:4px 0;color:#888;font-size:16px}#ly div.on{color:#fff;font-weight:bold}#ly i{font-size:11px;color:#6a6;margin-left:6px;font-style:normal}
</style></head><body><div id="np"><div id="tt">曲を選んでください</div><audio id="au" controls></audio></div>
<h1>ACE-Step 試作曲（各科3曲・51曲）</h1><div id="list"></div><div id="ly"></div><script>
const S=__DATA__;const au=document.getElementById('au'),ly=document.getElementById('ly'),tt=document.getElementById('tt');let cur=null;
const L=document.getElementById('list');let last='';S.forEach((s,i)=>{const d=document.createElement('div');d.className='s';
d.innerHTML=(s.sub!==last?'<b>'+s.sub+'</b>':'<b style="visibility:hidden">'+s.sub+'</b>')+'<small>'+s.n+'曲目 '+s.genre+'・'+s.voice+'</small>';last=s.sub;
const b=document.createElement('button');b.textContent='再生';b.onclick=()=>play(i);d.appendChild(b);L.appendChild(d);});
function play(i){cur=S[i];au.src=cur.src;au.play();tt.textContent=cur.sub+' '+cur.n+'曲目（'+cur.genre+'・'+cur.voice+'）';
ly.innerHTML=cur.lines.map(l=>'<div>'+l[0]+'<i>'+l[1]+'</i></div>').join('');window.scrollTo(0,0);}
au.ontimeupdate=()=>{if(!cur)return;const t=au.currentTime;let k=-1;cur.marks.forEach((m,j)=>{if(m!=null&&m<=t+0.2)k=j;});
[...ly.children].forEach((d,j)=>d.classList.toggle('on',j===k));};
au.onended=()=>{const i=S.indexOf(cur);if(i+1<S.length)play(i+1);};
</script></body></html>"""
# iPhone に送れる大きさ（30MB まで）にするため、前半（必修〜神経）と後半（感染症〜皮膚科）の2つに分ける
for name, subs in (("songs-1.html", A.SUBJECTS[:8]), ("songs-2.html", A.SUBJECTS[8:])):
    part = [x for x in songs if x["sub"] in subs]
    data = json.dumps(part, ensure_ascii=False).replace("</", "<\\/")
    p = page.replace("（各科3曲・51曲）", f"（{subs[0]}〜{subs[-1]}・{len(part)}曲）").replace("__DATA__", data)
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(p)
    print(name, len(part), "曲", os.path.getsize(os.path.join(OUT, name)) // 1024 // 1024, "MB")
