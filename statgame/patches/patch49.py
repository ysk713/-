#!/usr/bin/env python3
# patch49：「正規分布おみくじ」を「ベイズ占い」と同じ見た目・遊び方に差し替える。
# 使い方: python3 patch49.py index.html   （アプリ本体の index.html をその場で書き換える。2回目は何もせず止まる）
import sys, hashlib
P = sys.argv[1]
s = open(P, encoding='utf-8').read()
if 'patch49' in s: sys.exit('すでに patch49 が入っています')
CSS = r'''/* patch49：おみくじを「ベイズ占い」と同じ見た目・遊び方に */
#omikuji{--ob:light-dark(#faf7f4,#160c0a);--oc:light-dark(#fffdfb,#1e110e);--oi:light-dark(#231412,#f8ece8);--os:light-dark(#6b4e48,#d3b3ab);--or:light-dark(#b8291a,#d94832);--oo:light-dark(#fff,#120806);--og:light-dark(#e6b422,#f5c438);--ol:light-dark(#dccbc4,#4d312b);--ou:light-dark(#96786f,#8d6a62);--om:light-dark(#b8291a,#ee7560);--se:"Shippori Mincho B1","Hiragino Mincho ProN",serif}
.omx{background:var(--ob);color:var(--oi);border:1px solid var(--ou);border-radius:6px;overflow:hidden;margin-top:12px;font-variant-numeric:tabular-nums;line-height:1.75}
.omx [hidden]{display:none!important}.omx p{margin:0}.omx h2,.omx h3{font-family:var(--se);font-weight:800;color:inherit;margin:0;line-height:1.4}.omx h2{font-size:23px}.omx h3{font-size:20px}
.omh{background:var(--or);color:var(--oo);padding:22px 16px 26px;display:grid;gap:20px}.omp{padding:24px 16px}.omp+.omp{border-top:1px solid var(--ol)}
.omh>div{display:grid;gap:14px;align-content:start}@media(min-width:720px){.omh{grid-template-columns:1fr 1fr;gap:32px;padding:30px 28px}.omp{padding:28px}}
.omx button{font:inherit;font-weight:700;min-height:50px;padding:8px 18px;border:1px solid var(--ou);border-radius:4px;background:var(--oc);color:var(--oi);cursor:pointer}
.omx button[aria-pressed=true]{background:var(--or);color:var(--oo);border-color:var(--or)}.omh button[aria-pressed=true],.omx #omGo{background:var(--og);color:#231412;border-color:var(--og)}
.omx #omGo{font-size:18px;justify-self:start;padding-inline:26px}.omx #omGo:disabled{background:none;color:inherit;border-color:currentColor;opacity:1}
.omb{margin:7px;padding:10px 6px 6px;background:#faf7f4;border:1px solid #231412;outline:1px solid var(--og);outline-offset:5px}.omb svg,.omx svg{display:block;width:100%;height:auto}#omSpot .omb{max-width:440px;margin:14px auto}
.omfu{display:grid;grid-template-columns:auto minmax(0,1fr);background:var(--oc);color:var(--oi);border:1px solid var(--or);outline:1px solid var(--or);outline-offset:-6px;padding:6px}
.omx .omgr{display:grid;place-content:center;gap:.08em;font-size:clamp(50px,14vw,76px);line-height:1.12;color:var(--om);padding:20px 12px 16px;border-right:1px solid var(--or);min-height:200px}
.omfu>div{padding:18px 14px;display:grid;gap:12px;align-content:space-between}.omwd{font:800 clamp(20px,5.6vw,28px)/1.5 var(--se);word-break:auto-phrase;overflow-wrap:anywhere}
.omun{grid-column:1/-1;margin:0 14px;padding:12px 0 14px;border-top:1px solid var(--ol)}.omun div{display:flex;justify-content:space-between;gap:8px}.omun dd{margin:0;color:var(--om);white-space:nowrap}
.omyn{display:grid;grid-template-columns:1fr 1fr;gap:12px;max-width:520px}.omx .omyn button{min-height:60px;font-size:18px;padding-inline:4px}
.omn{font-size:14px;line-height:1.7;color:var(--os)}.omh .omn{color:inherit}.omhint{border-top:1px solid;padding-top:14px}.omhint b{font-size:20px}
.omcr{margin:10px 0}.omcr .y{fill:var(--og)}@media(prefers-color-scheme:dark){:root:not([data-theme=light]) .omcr .y{fill:#120806}}:root[data-theme=dark] .omcr .y{fill:#120806}.omcr .n{fill:none;stroke:currentColor;opacity:.6}
.omht{margin-top:14px!important;font-size:17px}.omht b{font:800 28px/1.3 var(--se);color:var(--om);margin-right:10px}.omht.no b{color:var(--os)}
.omdt{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}.omdt i{width:20px;height:20px;border:2px solid var(--or);border-radius:50%}.omdt .y{background:var(--or)}.omrk{font:800 24px/1.4 var(--se);color:var(--om)}
.omx details{border-top:1px solid var(--ol)}.omx details:last-child{border-bottom:1px solid var(--ol)}.omx summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;min-height:58px;font-weight:700;font-size:17px}.omx summary::-webkit-details-marker{display:none}
.omx summary::after{content:"";flex:none;width:10px;height:10px;margin:0 6px 5px 10px;border:solid var(--om);border-width:0 2px 2px 0;transform:rotate(45deg)}.omx details[open]>summary::after{margin-bottom:-5px;transform:rotate(225deg)}.omfb{padding:4px 0 24px;display:grid;gap:12px}
.omct{display:flex;flex-wrap:wrap;gap:10px}.omx .qa{margin-top:0}.omx .qa .btn{border-radius:4px}.omx .qa .btn.ok{background:var(--og);color:#231412;border-color:var(--og);opacity:1}.omx .qa .btn.bad{background:none;color:var(--os);border:1px dashed var(--ou);opacity:1}
'''
HTML = r'''<section id="omikuji">
<a class="back" href="#">← ゲーム一覧</a>
<h2>正規分布おみくじ</h2>
<div class="omx">
<div class="omh" id="omGate"><div><h2>今日のおみくじ</h2><p>1日1回、金の玉が落ちた所が今日の運勢です。</p><button id="omGo">おみくじを引く</button><p class="omn">赤い玉は、ほかの99人の分。真ん中ほど出やすく、端ほどめずらしい。</p></div><div id="omHome"><div class="omb" id="omBox"><svg id="omBd" viewBox="0 0 360 456" role="img" aria-label="玉が釘に当たって落ちる板。赤い玉は99人分、金の玉があなた"></svg></div></div></div>
<div class="omh" id="omRes" aria-live="polite" hidden></div>
<div class="omp" id="omEve" hidden></div>
<div class="omp" id="omMore">
<details id="omSpotD" hidden><summary>玉が落ちた場所を見る</summary><div class="omfb" id="omSpot"><p id="omRk"></p></div></details>
<details id="omLabD"><summary>玉の落ち方を実験する</summary><div class="omfb"><p>8つの運勢のうち、大吉が出る確率はどれくらい？</p>
<div class="qa" id="omCh"><button class="btn g" data-i="0">約 3％</button><button class="btn g" data-i="1">約 12.5％（8つのうちの1つ）</button><button class="btn g" data-i="2">約 25％</button></div>
<p id="omMsg" role="status"></p>
<svg id="omLab" viewBox="0 0 360 236" role="img" aria-label="それぞれの運勢が出た割合の棒グラフと、正規分布の曲線"></svg>
<p class="omn">棒が実験で出た割合、曲線が正規分布。実験の玉は、今日の運勢には数えません。</p>
<div class="omct"><button data-n="1">＋1個</button><button data-n="100">＋100個</button><button data-n="1000">＋1000個</button><button data-n="0">空にする</button></div><p id="omLs" role="status"></p></div></details>
</div>
</div>
<p class="note">運勢は乱数のくじです。未来を当てる力はないので、遊びとしてどうぞ。記録は、この端末の中だけに残ります。</p>
<details class="learn"><summary>なぜそうなる？ 玉の山と正規分布</summary>
<p>玉は11本の釘で、右か左へ半々に跳ねる。右へ跳ねた回数は二項分布 B(11, 0.5) にしたがい、平均は 5.5、標準偏差は √(11 × 0.5 × 0.5) ≒ 1.66。端へ行くには同じ向きに跳ね続ける必要があるので、真ん中に山ができる。</p>
<p>釘の数を増やすほど、山の形は正規分布に近づく（中心極限定理）。正規分布では、平均 ± 1 標準偏差に約 68％、± 2 に約 95％、± 3 に約 99.7％ が入る。大吉と大凶は、どちらも平均から標準偏差2つ分以上はなれた所で、それぞれ約 3.3％（30回に1回ほど）。</p>
<p>「占い師の腕前」はベイズ更新。「70％当たる占い」と「コイン投げと同じ50％」の2つの説をくらべ、当たればオッズを 0.7 ÷ 0.5 ＝ 1.4 倍、外れれば 0.3 ÷ 0.5 ＝ 0.6 倍にする。</p>
</details>
</section>
'''
JS = r'''/* patch49：正規分布おみくじ（ベイズ占いと同じ遊び方。1日1回、玉の落ちた所が運勢） */
const OMG=['大凶','大凶','大凶','凶','小凶','末吉','吉','小吉','中吉','大吉','大吉','大吉'],OMP=[1,11,55,165,330,462,462,330,165,55,11,1].map(v=>v/2048),OMT=k=>OMP.slice(k).reduce((a,b)=>a+b,0);
/* 話題ごとに、ことば5つ・良い日の続き2つ・良くない日の続き2つ（ベイズ占いのことばから） */
const OMW=[
['趣味',['「時間ができたらやる」。その時間は、もう来ている。','だれにも言っていない「好き」が、まだ一つある。','「これで最後」と言ってからの、もう一回が長い。','遊びの計画を立てる時だけ、手が早い。','好きなものの話をする時だけ、声が少し高くなる。'],['今日はその「好き」に10分。流れが変わります。','気になっていたものに手を出すなら、今日。'],['楽しみは少し残して、明日へ回すのがこつ。','新しいものより、いつものお気に入りが効く日。']],
['運動',['「明日から」を、もう何回言いましたか。','じっとしていると、考えすぎる人。','体を動かす計画は、布団の中で立てるのがいちばん楽しい。','負けず嫌いは、隠しているつもりでも見えている。','運動靴が、玄関であなたを待っている。'],['一駅ぶん歩くと、いい考えが落ちてきます。','体を動かしたあとの判断が、当たります。'],['今日は飛ばさず、いつもの半分で。','競わない日。昨日の自分とも比べない。']],
['学び',['「あとで読む」が、あとで読まれたためしがない。','正解より、納得がほしい人。','ノートの1ページ目だけが、いつもきれい。','ほめられると、足りない所を探してしまう。','机に向かうと、なぜか机の上を片づけたくなる。'],['今日開いた1ページが、あとで効きます。','人に説明すると、自分の答えが見えます。'],['進まない日は、前のページに戻るのが近道。','今日は量より、一行だけ。']],
['人づきあい',['一人が好き。でも、放っておかれるのは少し違う。','頼まれると、断る前に笑ってしまう。','返していない連絡が、一つ頭に残っている。','「大丈夫だよ」を、配りすぎている。','言わなかった一言を、帰ってから言い直している。'],['先に一言かけると、思わぬ返事が来ます。','久しぶりの名前が、いい話を連れてきます。'],['今日は返事を急がない。一晩置けば角が取れます。','合わない人とは、半歩だけ離れてよい日。']],
['買い物',['自分の物だけ、いつも後回し。','似た物が、家にもう一つある。','迷って買わなかった物を、まだ覚えている。','「限定」の二文字に、弱いと自覚している。','買った理由を、あとから上手に作る人。'],['小さな「ちょうどいい」に出会えます。','迷ったら、長く使える方。今日の目は確かです。'],['ほしい物は、一晩寝かせてから。','「お得」の文字は、半分だけ信じる日。']],
['休み方',['疲れたと言う前に、「大丈夫」と言ってしまう。','「あと少しだけ」で、一日が終わる。','布団の中で、いちばんいい案を思いつく。','休んでいるのに、頭だけが休んでいない。','忙しいと言いながら、暇になると落ち着かない。'],['手を止めた5分に、答えが浮かびます。','早めに切り上げると、夜にいいことがあります。'],['今日の予定は、一つ減らして正解。','がんばりどころは、今日ではありません。']]];
const OML=['仕事・勉強','お金','人間関係','体調'],OMR=['修行中','見習い','一人前','名人','千里眼'];
const OM={d:{},busy:false,day:'',bin:Array(12).fill(0)};
try{const v=JSON.parse(localStorage.getItem('stg-om')||'{}');if(v&&typeof v==='object'&&!Array.isArray(v))for(const d in v)if(/^\d{4}-\d\d-\d\d$/.test(d)&&v[d]?.p?.length===11&&OMW[v[d].t])OM.d[d]=v[d]}catch(e){}
const omSave=()=>{try{localStorage.setItem('stg-om',JSON.stringify(OM.d))}catch(e){}};
const omDay=(o=0)=>{const t=new Date();t.setDate(t.getDate()+o);return`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};
const omFall=()=>Array.from({length:11},()=>R()<.5?1:0),omSum=a=>a.reduce((s,v)=>s+v,0),omPc=p=>(p*100<9.95?(p*100).toFixed(1):Math.round(p*100))+'%';
const omHit=x=>(omSum(x.p)>5)===x.good,omEv=()=>Object.keys(OM.d).sort().filter(d=>OM.d[d].good!=null).map(d=>OM.d[d]);
const omTrust=()=>omEv().reduce((p,x)=>{const o=p/(1-p)*(omHit(x)?1.4:.6);return o/(1+o)},.5),omRk=p=>OMR[p<.1?0:p<.4?1:p<.7?2:p<.9?3:4];
/* 話題が刺さる見込み（一様事前のベータ分布の平均） */
const omBel=(i,b)=>{const a=Object.keys(OM.d).filter(d=>d<b&&OM.d[d].t===i&&OM.d[d].w!=null);return(a.filter(d=>OM.d[d].w).length+1)/(a.length+2)};
const omStar=(x,i)=>{const m=(omSum(x.p)+x.l[i])/2;return m<3.5?1:m<4.75?2:m<6.25?3:m<7.5?4:5};
function omNew(){const w=OMW.map((_,i)=>omBel(i,omDay())**2);let u=R()*omSum(w),t=w.findIndex(v=>(u-=v)<0);if(t<0)t=0;return{p:omFall(),t,i:Math.floor(R()*5),j:Math.floor(R()*2),l:OML.map(()=>omSum(omFall())),w:null,good:null}}
/* 板 */
const omX=k=>180+(k-5.5)*29,omAt=(k,i)=>[omX(k)+(i%2?6.6:-6.6),401.5-Math.floor(i/2)*12.4];
const omPts=p=>{let x=180;const a=[[180,9]];p.forEach((b,i)=>{a.push([x,14+i*17]);x+=b?14.5:-14.5});const k=omSum(p);a.push([x,206],omAt(k,OM.pile[k]));return a};
function omBoard(){let s=[...omDay()].reduce((h,c)=>Math.imul(h^c.charCodeAt(0),16777619)>>>0,2166136261);const r=()=>{s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
 OM.pile=Array(12).fill(0);let o='';for(let i=0;i<11;i++)for(let j=0;j<=i;j++)o+=`<circle cx="${180+(j-i/2)*29}" cy="${24+i*17}" r="3.2" fill="#231412"/>`;
 for(let k=0;k<=12;k++)o+=`<path d="M${6+k*29} 214V408" stroke="${k===6?'#6b4e48':'#dccbc4'}" stroke-width="${k===6?1.6:1}"/>`;
 for(let i=0;i<99;i++){let k=0;for(let j=0;j<11;j++)k+=r()<.5;const[x,y]=omAt(k,OM.pile[k]++);o+=`<circle cx="${x}" cy="${y}" r="5.8" fill="#b8291a"/>`}
 o+='<path d="M6 408H354" stroke="#231412" stroke-width="1.6"/>';const t=OM.d[omDay()];let m=[180,9];
 if(t&&!OM.busy){const a=omPts(t.p);m=a[a.length-1];o+=`<path d="M${a.map(q=>q.join(' ')).join('L')}" fill="none" stroke="#e6b422" stroke-width="3.5" stroke-linejoin="round"/>`}
 OMG.forEach((g,k)=>[...g].forEach((c,i)=>o+=`<text x="${omX(k)}" y="${(g.length>1?425:433)+i*16}" text-anchor="middle" font-size="14" font-weight="700" fill="${k>5?'#b8291a':'#231412'}">${c}</text>`));
 $('omBd').innerHTML=o+`<circle id="omMe" r="8.5" fill="#e6b422" stroke="#231412" stroke-width="1.8" cx="${m[0]}" cy="${m[1]}"/>`}
function omRun(p,done){const a=omPts(p),m=$('omMe'),put=q=>{m.setAttribute('cx',q[0]);m.setAttribute('cy',q[1])},end=()=>{put(a[a.length-1]);done()};
 if(matchMedia('(prefers-reduced-motion:reduce)').matches)return end();
 let t0,li=0;const step=t=>{t0??=t;const f=(t-t0)/150,i=Math.floor(f);if(i>=a.length-1)return end();if(i!==li){li=i;if(i<12){sfxMark();sfx('tap')}}
  const u=f-i,b=a[i],c=a[i+1];put([b[0]+(c[0]-b[0])*u,b[1]+(c[1]-b[1])*u*u-(i&&i<11?7*u*(1-u):0)]);requestAnimationFrame(step)};requestAnimationFrame(step)}
const omCrowd=n=>`<svg class="omcr" viewBox="0 0 400 130" role="img" aria-label="100人を良い運勢の順に並べると、あなたは${n}番目くらい">${Array.from({length:100},(_,i)=>{const x=i%20*20+10,y=(i/20|0)*26;return`<g class="${i===n-1?'y':'n'}"><circle cx="${x}" cy="${y+6}" r="4"/><path d="M${x-6} ${y+22}v-4a6 6 0 0 1 12 0v4z"/></g>`}).join('')}</svg>`;
/* 結果の札 */
function omRes(){const d=omDay(),x=OM.d[d],on=!!x&&!OM.busy;$('omGate').hidden=on;for(const i of['omRes','omEve','omSpotD'])$(i).hidden=!on;$(on?'omSpot':'omHome').append($('omBox'));$('omGo').disabled=OM.busy;if(!on)return;
 const k=omSum(x.p),g=OMG[k],w=OMW[x.t],P=OMP.reduce((s,p,i)=>s+(OMG[i]===g?p:0),0),n=Math.min(100,Math.max(1,Math.round((OMT(k+1)+OMT(k))*50))),z=(k-5.5)/Math.sqrt(2.75),yes=OMP.reduce((s,p,i)=>s+(i>k?p:0),0),dd=d.split('-');
 $('omRes').innerHTML=`<div><h2>${+dd[1]}月${+dd[2]}日のおみくじ</h2><div class="omfu"><h2 class="omgr" aria-label="${g}">${[...g].map(c=>`<span>${c}</span>`).join('')}</h2><div><p class="omwd">${w[1][x.i]}</p><p>${w[k>5?2:3][x.j]}</p></div><dl class="omun" style="margin-block:0">${OML.map((q,i)=>{const v=omStar(x,i);return`<div><dt>${q}</dt><dd role="img" aria-label="5つ星の${v}">${'★'.repeat(v)+'☆'.repeat(5-v)}</dd></div>`}).join('')}</dl></div></div>
<div><p>このことば、どうですか？</p><div class="omyn"><button data-w="1" aria-pressed="${x.w===1}">刺さった</button><button data-w="0" aria-pressed="${x.w===0}">ピンとこない</button></div>${x.w==null?'':`<p role="status"><b>覚えました。</b>「${w[0]}」の話が刺さる見込みは ${omPc(omBel(x.t,d))} → ${omPc(omBel(x.t,d+'x'))}。明日から${x.w?'出やすく':'出にくく'}なります。</p>`}
<div class="omhint"><p><b>どれくらいめずらしい？</b></p>${omCrowd(n)}<p>${g}が出る確率は <b>${omPc(P)}</b>。100人で引いたら、良いほうから<b>${n}番目</b>くらいの運勢です。</p></div></div>`;
 $('omRk').innerHTML=`11本の釘のうち、右へ跳ねたのは${k}回。平均の5.5回から標準偏差 ${Math.abs(z).toFixed(1)} つ分${z>0?'右':'左'}で、偏差値にすると <b>${Math.round(50+10*z)}</b> です。あなたより右に落ちる確率は ${omPc(yes)}。`}
/* 夜の答え合わせ */
function omEve(){const e=omEv(),h=e.filter(omHit).length,T=omTrust(),one=(o,n)=>{const d=omDay(-o),x=OM.d[d];if(!x)return'';const g=OMG[omSum(x.p)];return`<h2>${n}は良い日でしたか？</h2><p class="omn" style="margin:6px 0 14px">${o?`きのうのおみくじは「${g}」でした。`:'夜になったら押してください。'}</p><div class="omyn"><button data-d="${d}" data-g="1" aria-pressed="${x.good===true}">良い日</button><button data-d="${d}" data-g="0" aria-pressed="${x.good===false}">良くない日</button></div>${x.good==null?'':`<p class="omht ${omHit(x)?'':'no'}" role="status"><b>${omHit(x)?'当たり':'外れ'}</b>おみくじは「${g}」でした。</p>`}`};
 const y=one(1,'きのう');$('omEve').innerHTML=one(0,'今日')+(y?`<div style="margin-top:28px">${y}</div>`:'')+(e.length?`<h3 style="margin-top:28px">おみくじは当たっている？</h3><p>${e.length}日中 <b>${h}日</b> 当たり</p><div class="omdt" role="img" aria-label="古い順の当たり外れ。${e.length}日中${h}日が当たり">${e.slice(-30).map(x=>`<i class="${omHit(x)?'y':''}"></i>`).join('')}</div><p>占い師の腕前は <span class="omrk">${omRk(T)}</span>（信用度${omPc(T)}）</p><p class="omn">吉から上を「良い日」、末吉から下を「良くない日」の占いと数えます。当たるたびに信用度が上がり、外れると下がります。${OMR.join(' → ')} の5段階。コイン投げで決めても、半分くらいは当たります。</p>`:'')}
/* 実験 */
function omStat(){const n=omSum(OM.bin),mx=.27,Y=v=>196-Math.min(v,mx)/mx*180,sd=Math.sqrt(2.75);let c='';for(let x=-.5;x<=11.5;x+=.1)c+=`${c?'L':'M'}${omX(x).toFixed(1)} ${Y(Math.exp(-((x-5.5)**2)/5.5)/(sd*Math.sqrt(2*Math.PI))).toFixed(1)}`;
 $('omLab').innerHTML=OM.bin.map((b,k)=>{const y=Y(n?b/n:0);return`<rect x="${omX(k)-13}" y="${y}" width="26" height="${196-y}" fill="var(--om)" opacity=".6"/>`+[...OMG[k]].map((t,i)=>`<text x="${omX(k)}" y="${213+i*15}" text-anchor="middle" font-size="13" fill="var(--oi)">${t}</text>`).join('')}).join('')+`<path d="M6 196H354" stroke="var(--oi)"/><path d="${c}" fill="none" stroke="var(--oi)" stroke-width="2.5"/>`;
 const f=(g)=>OM.bin.reduce((s,b,k)=>s+(OMG[k]===g?b:0),0);$('omLs').textContent=n?`${n.toLocaleString()}個のうち、大吉は${f('大吉')}個（${omPc(f('大吉')/n)}、理論は3.3%）、吉と末吉は${omPc((f('吉')+f('末吉'))/n)}（理論は45%）。`:'まだ玉がありません。増やすほど、棒が曲線に近づきます。'}
function omAll(){OM.day=omDay();omBoard();omRes();omEve()}
function drawOm(){if(!OM.busy&&OM.day!==omDay())omAll()}
$('omGo').onclick=()=>{const d=omDay();if(OM.busy)return;if(OM.d[d])return omAll();OM.busy=true;OM.d[d]=omNew();omSave();omBoard();omRes();const p=OM.d[d].p,k=omSum(p);$('omBox').scrollIntoView({block:'nearest',behavior:'smooth'});
 omRun(p,()=>{sfxMark();sfx(k>8?'fan':k<3?'down':k>5?'ok':'pop');setTimeout(()=>{OM.busy=false;omAll();if(cur==='omikuji')scrollTo(0,0)},700)})};
$('omRes').onclick=e=>{const w=e.target.dataset.w,x=OM.d[OM.day];if(w==null||!x)return;x.w=x.w===+w?null:+w;omSave();omRes();$('omRes').querySelector(`[data-w="${w}"]`).focus()};
$('omEve').onclick=e=>{const{d,g}=e.target.dataset,x=OM.d[d];if(!x)return;const v=g==='1';x.good=x.good===v?null:v;omSave();omEve();$('omEve').querySelector(`[data-d="${d}"][data-g="${g}"]`).focus();if(x.good!=null){sfxMark();sfx(omHit(x)?'ok':'pop')}};
$('omLabD').addEventListener('click',e=>{const n=e.target.dataset.n;if(n==null)return;if(+n)for(let i=0;i<+n;i++)OM.bin[omSum(omFall())]++;else OM.bin.fill(0);omStat()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&cur==='omikuji')drawOm()});
predict('omCh',0,ok=>{$('omMsg').textContent=(ok?'正解！ ':'答えは「約 3％」。 ')+'運勢の名前は8つでも、出やすさは同じではありません。大吉になるのは、11回のうち9回以上右へ跳ねたときだけ。下のボタンで玉を落として確かめよう。'});
'''
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)
def cut(a, z, b):
    global s
    assert s.count(a) == 1, (s.count(a), a)
    i = s.index(a); j = s.index(z, i)
    s = s[:i] + b + s[j:]
rep('family=Dela+Gothic+One&family=M+PLUS+Rounded+1c:wght@400;700&display=swap', 'family=Dela+Gothic+One&family=M+PLUS+Rounded+1c:wght@400;700&family=Shippori+Mincho+B1:wght@800&display=swap')
rep('/* patch48 */\n', '/* patch48 */\n' + CSS)
cut('/* patch46 */\n.omf{', '/* patch47 */', '')
cut('<section id="omikuji">', '\n<section id="kq">', HTML)
cut('/* patch47：正規分布おみくじ */', '/* patch48：効果音 */', JS + '\n')
rep("'68–95–99.7 の法則で運だめし'", "'1日1回、玉を落として運だめし'")
open(P, 'w', encoding='utf-8').write(s)
print('ok', len(s.splitlines()), hashlib.md5(s.encode()).hexdigest())
