#!/usr/bin/env python3
# patch50：「正規分布おみくじ」を何回でも引ける形にし、今日のことば・星・良い日の記録を外す。patch49 が入った index.html に当てる。
# 使い方: python3 patch50.py index.html
import sys, hashlib
P = sys.argv[1]
s = open(P, encoding='utf-8').read()
if 'patch50' in s: sys.exit('すでに patch50 が入っています')
CSS = r'''/* patch50：おみくじ（ベイズ占いと同じ見た目。何回でも引ける） */
#omikuji{--ob:light-dark(#faf7f4,#160c0a);--oc:light-dark(#fffdfb,#1e110e);--oi:light-dark(#231412,#f8ece8);--os:light-dark(#6b4e48,#d3b3ab);--or:light-dark(#b8291a,#d94832);--oo:light-dark(#fff,#120806);--og:light-dark(#e6b422,#f5c438);--ol:light-dark(#dccbc4,#4d312b);--ou:light-dark(#96786f,#8d6a62);--om:light-dark(#b8291a,#ee7560);--se:"Shippori Mincho B1","Hiragino Mincho ProN",serif}
.omx{background:var(--ob);color:var(--oi);border:1px solid var(--ou);border-radius:6px;overflow:hidden;margin-top:12px;font-variant-numeric:tabular-nums;line-height:1.75}
.omx [hidden]{display:none!important}.omx p{margin:0}.omx h2,.omx h3{font-family:var(--se);font-weight:800;color:inherit;margin:0;line-height:1.4}.omx h2{font-size:23px}.omx h3{font-size:20px}
.omh{background:var(--or);color:var(--oo);padding:22px 16px 26px;display:grid;gap:20px}.omp{padding:24px 16px}.omp+.omp{border-top:1px solid var(--ol)}
.omh>div{display:grid;gap:14px;align-content:start}@media(min-width:720px){.omh{grid-template-columns:1fr 1fr;gap:32px;padding:30px 28px}.omp{padding:28px}}
.omx button{font:inherit;font-weight:700;min-height:50px;padding:8px 18px;border:1px solid var(--ou);border-radius:4px;background:var(--oc);color:var(--oi);cursor:pointer}
.omx button[aria-pressed=true]{background:var(--or);color:var(--oo);border-color:var(--or)}.omh button[aria-pressed=true],.omx #omGo{background:var(--og);color:#231412;border-color:var(--og)}
.omx #omGo{font-size:18px;justify-self:start;padding-inline:26px}.omx #omGo:disabled{background:none;color:inherit;border-color:currentColor;opacity:1}
.omb{margin:7px;padding:10px 6px 6px;background:#faf7f4;border:1px solid #231412;outline:1px solid var(--og);outline-offset:5px}.omb svg,.omx svg{display:block;width:100%;height:auto}
.omfu{display:grid;grid-template-columns:auto minmax(0,1fr);background:var(--oc);color:var(--oi);border:1px solid var(--or);outline:1px solid var(--or);outline-offset:-6px;padding:6px}
.omx .omgr{display:grid;place-content:center;gap:.08em;font-size:clamp(50px,14vw,76px);line-height:1.12;color:var(--om);padding:20px 12px 16px;border-right:1px solid var(--or);min-width:1.55em;min-height:176px}
.omfu>div{padding:18px 14px;display:grid;gap:12px;align-content:space-between}.omfu b{font-size:20px}.omfu.no .omgr{color:var(--os)}
.omn{font-size:14px;line-height:1.7;color:var(--os)}.omh .omn{color:inherit}
.omb{align-self:start}#omLab{max-width:560px;margin:auto}
.omx details{border-top:1px solid var(--ol)}.omx details:last-child{border-bottom:1px solid var(--ol)}.omx summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;min-height:58px;font-weight:700;font-size:17px}.omx summary::-webkit-details-marker{display:none}
.omx summary::after{content:"";flex:none;width:10px;height:10px;margin:0 6px 5px 10px;border:solid var(--om);border-width:0 2px 2px 0;transform:rotate(45deg)}.omx details[open]>summary::after{margin-bottom:-5px;transform:rotate(225deg)}.omfb{padding:4px 0 24px;display:grid;gap:12px}
.omct{display:flex;flex-wrap:wrap;gap:10px}.omx .qa{margin-top:0}.omx .qa .btn{border-radius:4px}.omx .qa .btn.ok{background:var(--og);color:#231412;border-color:var(--og);opacity:1}.omx .qa .btn.bad{background:none;color:var(--os);border:1px dashed var(--ou);opacity:1}
'''
HTML = r'''<section id="omikuji">
<a class="back" href="#">← ゲーム一覧</a>
<h2>正規分布おみくじ</h2>
<div class="omx">
<div class="omh"><div><h2>玉の落ちた所が運勢</h2><div id="omRes" aria-live="polite"></div><button id="omGo">おみくじを引く</button><p class="omn">何回でも引けます。赤い玉は、ほかの99人の分。真ん中ほど出やすく、端ほどめずらしい。</p></div><div class="omb" id="omBox"><svg id="omBd" viewBox="0 0 360 456" role="img" aria-label="玉が釘に当たって落ちる板。赤い玉は99人分、金の玉があなた"></svg></div></div>
<div class="omp">
<details id="omLabD"><summary>たくさん引いて確かめる</summary><div class="omfb"><p>8つの運勢のうち、大吉が出る確率はどれくらい？</p>
<div class="qa" id="omCh"><button class="btn g" data-i="0">約 3％</button><button class="btn g" data-i="1">約 12.5％（8つのうちの1つ）</button><button class="btn g" data-i="2">約 25％</button></div>
<p id="omMsg" role="status"></p>
<svg id="omLab" viewBox="0 0 360 236" role="img" aria-label="それぞれの運勢が出た割合の棒グラフと、正規分布の曲線"></svg>
<p class="omn">棒が、これまでに出た割合。曲線が正規分布。上で引いた分も入っています。</p>
<div class="omct"><button data-n="1">＋1個</button><button data-n="100">＋100個</button><button data-n="1000">＋1000個</button><button data-n="0">空にする</button></div><p id="omLs" role="status"></p></div></details>
</div>
</div>
<p class="note">運勢は乱数のくじです。未来を当てる力はないので、遊びとしてどうぞ。</p>
<details class="learn"><summary>なぜそうなる？ 玉の山と正規分布</summary>
<p>玉は11本の釘で、右か左へ半々に跳ねる。右へ跳ねた回数は二項分布 B(11, 0.5) にしたがい、平均は 5.5、標準偏差は √(11 × 0.5 × 0.5) ≒ 1.66。端へ行くには同じ向きに跳ね続ける必要があるので、真ん中に山ができる。</p>
<p>釘の数を増やすほど、山の形は正規分布に近づく（中心極限定理）。正規分布では、平均 ± 1 標準偏差に約 68％、± 2 に約 95％、± 3 に約 99.7％ が入る。大吉と大凶は、どちらも平均から標準偏差2つ分以上はなれた所で、それぞれ約 3.3％（30回に1回ほど）。</p>
</details>
</section>
'''
JS = r'''/* patch50：正規分布おみくじ（玉の落ちた所が運勢。何回でも引ける） */
const OMG=['大凶','大凶','大凶','凶','小凶','末吉','吉','小吉','中吉','大吉','大吉','大吉'],OMP=[1,11,55,165,330,462,462,330,165,55,11,1].map(v=>v/2048),OMT=k=>OMP.slice(k).reduce((a,b)=>a+b,0);
const OM={p:null,busy:false,seed:Math.floor(R()*4294967296),bin:Array(12).fill(0)};try{localStorage.removeItem('stg-om')}catch(e){}
const omFall=()=>Array.from({length:11},()=>R()<.5?1:0),omSum=a=>a.reduce((s,v)=>s+v,0),omPc=p=>(p*100<9.95?(p*100).toFixed(1):Math.round(p*100))+'%';
/* 板 */
const omX=k=>180+(k-5.5)*29,omAt=(k,i)=>[omX(k)+(i%2?6.6:-6.6),401.5-Math.floor(i/2)*12.4];
const omPts=p=>{let x=180;const a=[[180,9]];p.forEach((b,i)=>{a.push([x,14+i*17]);x+=b?14.5:-14.5});const k=omSum(p);a.push([x,206],omAt(k,OM.pile[k]));return a};
function omBoard(){let s=OM.seed;const r=()=>{s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
 OM.pile=Array(12).fill(0);let o='';for(let i=0;i<11;i++)for(let j=0;j<=i;j++)o+=`<circle cx="${180+(j-i/2)*29}" cy="${24+i*17}" r="3.2" fill="#231412"/>`;
 for(let k=0;k<=12;k++)o+=`<path d="M${6+k*29} 214V408" stroke="${k===6?'#6b4e48':'#dccbc4'}" stroke-width="${k===6?1.6:1}"/>`;
 for(let i=0;i<99;i++){let k=0;for(let j=0;j<11;j++)k+=r()<.5;const[x,y]=omAt(k,OM.pile[k]++);o+=`<circle cx="${x}" cy="${y}" r="5.8" fill="#b8291a"/>`}
 o+='<path d="M6 408H354" stroke="#231412" stroke-width="1.6"/>';let m=[180,9];
 if(OM.p&&!OM.busy){const a=omPts(OM.p);m=a[a.length-1];o+=`<path d="M${a.map(q=>q.join(' ')).join('L')}" fill="none" stroke="#e6b422" stroke-width="3.5" stroke-linejoin="round"/>`}
 OMG.forEach((g,k)=>[...g].forEach((c,i)=>o+=`<text x="${omX(k)}" y="${(g.length>1?425:433)+i*16}" text-anchor="middle" font-size="14" font-weight="700" fill="${k>5?'#b8291a':'#231412'}">${c}</text>`));
 $('omBd').innerHTML=o+`<circle id="omMe" r="8.5" fill="#e6b422" stroke="#231412" stroke-width="1.8" cx="${m[0]}" cy="${m[1]}"/>`}
function omRun(p,done){const a=omPts(p),m=$('omMe'),put=q=>{m.setAttribute('cx',q[0]);m.setAttribute('cy',q[1])},end=()=>{put(a[a.length-1]);done()};
 if(matchMedia('(prefers-reduced-motion:reduce)').matches)return end();
 let t0,li=0;const step=t=>{t0??=t;const f=(t-t0)/150,i=Math.floor(f);if(i>=a.length-1)return end();if(i!==li){li=i;if(i<12){sfxMark();sfx('tap')}}
  const u=f-i,b=a[i],c=a[i+1];put([b[0]+(c[0]-b[0])*u,b[1]+(c[1]-b[1])*u*u-(i&&i<11?7*u*(1-u):0)]);requestAnimationFrame(step)};requestAnimationFrame(step)}
/* 結果の札 */
function omRes(){$('omGo').disabled=OM.busy;$('omGo').textContent=OM.p&&!OM.busy?'もう一度引く':'おみくじを引く';
 if(!OM.p||OM.busy){$('omRes').innerHTML=`<div class="omfu no"><h2 class="omgr">？</h2><div><p>${OM.busy?'玉が落ちています…':'下のボタンを押すと、金の玉が落ちます。'}</p></div></div>`;return}
 const k=omSum(OM.p),g=OMG[k],P=OMP.reduce((s,p,i)=>s+(OMG[i]===g?p:0),0),n=Math.min(100,Math.max(1,Math.round((OMT(k+1)+OMT(k))*50))),z=(k-5.5)/Math.sqrt(2.75);
 $('omRes').innerHTML=`<div class="omfu"><h2 class="omgr" aria-label="${g}">${[...g].map(c=>`<span>${c}</span>`).join('')}</h2><div><p>${g}が出る確率は <b>${omPc(P)}</b></p><p>偏差値にすると <b>${Math.round(50+10*z)}</b></p><p>100人で引いたら、良いほうから <b>${n}番目</b>くらい</p><p class="omn">11本の釘のうち${k}回、右へ跳ねました。平均の5.5回から標準偏差 ${Math.abs(z).toFixed(1)} つ分${z>0?'右':'左'}です。</p></div></div>`}
/* 実験 */
function omStat(){const n=omSum(OM.bin),mx=.27,Y=v=>196-Math.min(v,mx)/mx*180,sd=Math.sqrt(2.75);let c='';for(let x=-.5;x<=11.5;x+=.1)c+=`${c?'L':'M'}${omX(x).toFixed(1)} ${Y(Math.exp(-((x-5.5)**2)/5.5)/(sd*Math.sqrt(2*Math.PI))).toFixed(1)}`;
 $('omLab').innerHTML=OM.bin.map((b,k)=>{const y=Y(n?b/n:0);return`<rect x="${omX(k)-13}" y="${y}" width="26" height="${196-y}" fill="var(--om)" opacity=".6"/>`+[...OMG[k]].map((t,i)=>`<text x="${omX(k)}" y="${213+i*15}" text-anchor="middle" font-size="13" fill="var(--oi)">${t}</text>`).join('')}).join('')+`<path d="M6 196H354" stroke="var(--oi)"/><path d="${c}" fill="none" stroke="var(--oi)" stroke-width="2.5"/>`;
 const f=(g)=>OM.bin.reduce((s,b,k)=>s+(OMG[k]===g?b:0),0);$('omLs').textContent=n?`${n.toLocaleString()}個のうち、大吉は${f('大吉')}個（${omPc(f('大吉')/n)}、理論は3.3%）、吉と末吉は${omPc((f('吉')+f('末吉'))/n)}（理論は45%）。`:'まだ玉がありません。増やすほど、棒が曲線に近づきます。'}
function omAll(){omBoard();omRes();omStat()}
function drawOm(){if(!OM.pile)omAll()}
$('omGo').onclick=()=>{if(OM.busy)return;OM.busy=true;$('omRes').style.minHeight=$('omRes').offsetHeight+'px';OM.p=omFall();const k=omSum(OM.p);omBoard();omRes();$('omBox').scrollIntoView({block:'nearest',behavior:'smooth'});
 omRun(OM.p,()=>{OM.bin[k]++;OM.busy=false;omAll();sfxMark();sfx(k>8?'fan':k<3?'down':k>5?'ok':'pop');if(cur==='omikuji')$('omRes').scrollIntoView({block:'nearest',behavior:'smooth'})})};
$('omLabD').addEventListener('click',e=>{const n=e.target.dataset.n;if(n==null)return;if(+n)for(let i=0;i<+n;i++)OM.bin[omSum(omFall())]++;else OM.bin.fill(0);omStat()});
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
cut('/* patch49：おみくじを', '/* patch20 */', CSS)
cut('<section id="omikuji">', '\n<section id="kq">', HTML)
cut('/* patch49：正規分布おみくじ', '/* patch48：効果音 */', JS + '\n')
rep("'1日1回、玉を落として運だめし'", "'玉を落として運だめし。何回でも'")
open(P, 'w', encoding='utf-8').write(s)
print('ok', len(s.splitlines()), hashlib.md5(s.encode()).hexdigest())
