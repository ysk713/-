// OpenStreetMap の生データ → アプリに埋め込む小さなファイル
// 使い方: node pack.mjs <生データのフォルダ> <出力 tokyo.bin.gz>   (earcut が必要)
import fs from 'fs'; import zlib from 'zlib'; import {createRequire} from 'module'; import path from 'path';
const [,, SRC, OUT] = process.argv;
const earcutMod = await import(createRequire(process.cwd()+'/x.js').resolve('earcut')); const earcut = earcutMod.default;
const LON0=139.755, LAT0=35.67, MX=111320*Math.cos(LAT0*Math.PI/180), MZ=110950;
const X=l=>(l-LON0)*MX, Z=l=>-(l-LAT0)*MZ;
const BOX={x0:X(139.68),x1:X(139.83),z0:Z(35.735),z1:Z(35.605)};
const load=n=>JSON.parse(fs.readFileSync(path.join(SRC,n+'.json'))).elements.filter(e=>e.type!=='relation'||e.members);
const pts=g=>g.filter(Boolean).map(p=>[X(p.lon),Z(p.lat)]);
const area=r=>{let a=0;for(let i=0,j=r.length-1;i<r.length;j=i++)a+=r[j][0]*r[i][1]-r[i][0]*r[j][1];return a/2};
const cen=r=>{let x=0,z=0;for(const p of r){x+=p[0];z+=p[1]}return[x/r.length,z/r.length]};
const inside=(p,r)=>{let c=false;for(let i=0,j=r.length-1;i<r.length;j=i++){const a=r[i],b=r[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])c=!c}return c};
const near=(a,b)=>Math.abs(a[0]-b[0])<.05&&Math.abs(a[1]-b[1])<.05;
const open=r=>{if(r.length>1&&near(r[0],r[r.length-1]))r=r.slice(0,-1);return r};
function dp(p,e){ if(p.length<3)return p; const keep=new Uint8Array(p.length);keep[0]=keep[p.length-1]=1;const st=[[0,p.length-1]];
 while(st.length){const[a,b]=st.pop();let m=0,k=-1;const dx=p[b][0]-p[a][0],dz=p[b][1]-p[a][1],L=Math.hypot(dx,dz);
  for(let i=a+1;i<b;i++){const ex=p[i][0]-p[a][0],ez=p[i][1]-p[a][1];const d=L<.01?Math.hypot(ex,ez):Math.abs(ex*dz-ez*dx)/L;if(d>m){m=d;k=i}}
  if(m>e){keep[k]=1;st.push([a,k],[k,b])}}
 return p.filter((_,i)=>keep[i])}
const simp=(r,e)=>{ // 閉じた輪
 if(r.length<5)return r; let k=0,m=0;for(let i=1;i<r.length;i++){const d=Math.hypot(r[i][0]-r[0][0],r[i][1]-r[0][1]);if(d>m){m=d;k=i}}
 const a=dp(r.slice(0,k+1),e),b=dp([...r.slice(k),r[0]],e);return[...a,...b.slice(1,-1)]};
function stitch(ws){const out=[];ws=ws.filter(w=>w.length>1).map(w=>w.slice());
 while(ws.length){let c=ws.pop(),go=true;while(go&&!near(c[0],c[c.length-1])){go=false;for(let i=0;i<ws.length;i++){let w=ws[i],e=c[c.length-1];
   if(near(w[0],e))c=c.concat(w.slice(1));else if(near(w[w.length-1],e))c=c.concat(w.slice(0,-1).reverse());else continue;ws.splice(i,1);go=true;break}}
  out.push(c)}return out}
function rings(e){ // [{outer,holes}]
 if(e.type==='way'){const g=pts(e.geometry||[]);return g.length>3&&near(g[0],g[g.length-1])?[{o:open(g),h:[]}]:[]}
 const f=r=>stitch((e.members||[]).filter(m=>m.type==='way'&&m.geometry&&(r?m.role==='inner':(m.role!=='inner'&&m.role!=='part'))).map(m=>pts(m.geometry))).filter(c=>c.length>3&&near(c[0],c[c.length-1])).map(open);
 const o=f(0).map(o=>({o,h:[]}));for(const h of f(1)){const t=o.find(q=>inside(h[0],q.o))||o[0];if(t)t.h.push(h)}return o}
const num=s=>{const v=parseFloat(s);return isFinite(v)?v:null};
const COL={white:'#f2f2f0',black:'#303236',gray:'#8d9094',grey:'#8d9094',silver:'#c0c4c8',brown:'#7d5a44',beige:'#d8cbb0',red:'#a8443a',blue:'#5b7f9e',green:'#5f8a6a',tan:'#c9b48c',lightgrey:'#cfd2d4',lightgray:'#cfd2d4',darkgray:'#5d6064',maroon:'#7a3030',yellow:'#d9bf5a',orange:'#cf8a4a',cream:'#ece3c8'};
const colour=s=>{if(!s)return null;s=s.toLowerCase();if(COL[s])s=COL[s];let m=/^#([0-9a-f]{6})$/.exec(s);if(!m){const q=/^#([0-9a-f]{3})$/.exec(s);if(q)m=[0,[...q[1]].map(c=>c+c).join('')]}return m?parseInt(m[1],16):null};
// ---------- 建物 ----------
const seen=new Set(),B=[];
for(const f of fs.readdirSync(SRC).filter(f=>/^(b_|rel_b)/.test(f))){for(const e of load(f.slice(0,-5))){const id=e.type[0]+e.id;if(seen.has(id))continue;seen.add(id);const t=e.tags||{};
 if(t.location==='underground'||num(t.layer)<0||t.building==='no'||t['building:part']==='no'||num(t['building:levels'])===0)continue;
 const part=!!t['building:part']&&!t.building;
 for(const q of rings(e)){const a=Math.abs(area(q.o));if(a<12)continue;const c=cen(q.o);
  if(c[0]<BOX.x0||c[0]>BOX.x1||c[1]<BOX.z0||c[1]>BOX.z1)continue;
  let h=num(t.height);const lv=num(t['building:levels']);if(h==null&&lv)h=lv*3.6+1.5;if(h!=null&&(h>420&&Math.hypot(c[0]-X(139.8107),c[1]-Z(35.71006))>150))h=null;
  let lo=num(t.min_height);if(lo==null&&num(t['building:min_level']))lo=num(t['building:min_level'])*3.6;
  B.push({q,a,c,h,lo:lo||0,part,t,col:colour(t['building:colour'])})}}}
console.log('建物',B.length);
const G=60,grid=new Map(),key=(x,z)=>Math.floor(x/G)*10000+Math.floor(z/G);
B.forEach((b,i)=>{const k=key(...b.c);grid.has(k)?grid.get(k).push(i):grid.set(k,[i])});
// 部分ごとの形があるもの・街区全体の枠は、外枠を描かない
let cut=0;for(const b of B){if(b.part)continue;let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;for(const p of b.q.o){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);z0=Math.min(z0,p[1]);z1=Math.max(z1,p[1])}
 let sp=0,sb=0;for(let gx=Math.floor(x0/G);gx<=Math.floor(x1/G);gx++)for(let gz=Math.floor(z0/G);gz<=Math.floor(z1/G);gz++)for(const j of grid.get(gx*10000+gz)||[]){const o=B[j];if(o===b||o.a>b.a*1.02)continue;if(o.part&&b.t.name&&!o.nm&&inside(o.c,b.q.o))o.nm=b.t.name;if(o.part||(b.h==null&&b.a>1500&&o.a<b.a*.95)){if(inside(o.c,b.q.o)){o.part?sp+=o.a:sb+=o.a}}}
 if(sp>b.a*.3||sb>b.a*.35){b.skip=1;cut++}}
console.log('外枠を省いた数',cut);
// 高さの推定：まわりの登録済みの高さと、主な駅からの近さ
const HUB=[[139.767,35.681,1.0,1500],[139.7005,35.690,1,900],[139.702,35.659,.85,800],[139.7585,35.666,.9,1100],[139.7405,35.669,.75,900],[139.7387,35.628,.85,700],[139.711,35.7295,.75,700],[139.7736,35.6985,.7,800],[139.730,35.663,.7,700],[139.728,35.6195,.7,500],[139.7635,35.672,.9,900],[139.783,35.685,.6,1100],[139.777,35.712,.5,700],[139.745,35.650,.6,800]].map(([a,b,s,r])=>[X(a),Z(b),s,r]);
const known=new Map(),KG=250;for(const b of B)if(b.h&&!b.part&&!b.lo&&b.a>60){const k=Math.floor(b.c[0]/KG)*1000+Math.floor(b.c[1]/KG);known.has(k)||known.set(k,[]);known.get(k).push(b)}
const rnd=i=>{let t=(i+1)*2654435761>>>0;t^=t>>>15;t=Math.imul(t,2246822519)>>>0;t^=t>>>13;return(t>>>0)/4294967296};
const RES=new Set(['house','detached','semidetached_house','hut','shed','garage','garages','terrace']);
B.forEach((b,i)=>{b.est=b.h==null;if(!b.est)return;const t=b.t.building||b.t['building:part'],r=rnd(i);let u=0;for(const[x,z,s,R]of HUB)u=Math.max(u,s*Math.exp(-(((b.c[0]-x)**2+(b.c[1]-z)**2)/(R*R))));
 let s=0,w=0;const kx=Math.floor(b.c[0]/KG),kz=Math.floor(b.c[1]/KG);for(let dx=-1;dx<=1;dx++)for(let dz=-1;dz<=1;dz++)for(const o of known.get((kx+dx)*1000+kz+dz)||[]){const sim=Math.exp(-Math.abs(Math.log(o.a/b.a))*1.6);const W=sim*Math.exp(-((o.c[0]-b.c[0])**2+(o.c[1]-b.c[1])**2)/40000);s+=W*Math.min(o.h,45);w+=W}
 let f;const A=b.a;if(A<45)f=2+u*2;else if(A<90)f=2.3+u*4;else if(A<180)f=2.8+u*6;else if(A<400)f=4+u*6;else if(A<1200)f=5.5+u*5;else f=5+u*5;
 let h=f*(.65+r*.8)*3.3+1; if(w>.15)h=h*.45+(s/w)*.55*(.8+r*.4);
 if(RES.has(t))h=Math.min(h,5.5+r*4);if(t==='roof')h=Math.min(h,5+r*2);if(t==='school'||t==='kindergarten')h=Math.min(h,13);if(t==='temple'||t==='shrine')h=9+r*4;if(t==='warehouse'||t==='industrial')h=Math.min(h,16);if(t==='train_station')h=Math.min(h,14);
 b.h=Math.max(3,h);if(b.lo>=b.h)b.h=b.lo+4});
// 特別に作る名所は、もとの形を外す
const TW=[X(139.74544),Z(35.65858)],SK=[X(139.8107),Z(35.71006)],PG=[3711.1,-4893.2];
for(const b of B){const d=p=>Math.hypot(b.c[0]-p[0],b.c[1]-p[1]);if(d(TW)<60&&(b.h>24||b.a<150))b.skip=1;if(d(SK)<75&&(b.h>45||b.lo>30))b.skip=1;if(d(PG)<9)b.skip=1}
const KEEP=B.filter(b=>!b.skip&&(b.a>=38||b.part||!b.est)&&b.h>b.lo);console.log('入れる建物',KEEP.length,'高さの登録あり',KEEP.filter(b=>!b.est).length);
class W{constructor(){this.b=Buffer.alloc(1<<25);this.n=0}u8(v){this.b[this.n++]=v}uv(v){while(v>127){this.b[this.n++]=v&127|128;v=Math.floor(v/128)}this.b[this.n++]=v}sv(v){this.uv(v<0?-v*2-1:v*2)}get(){return this.b.subarray(0,this.n)}}
const CH=1280,nx=Math.ceil((BOX.x1-BOX.x0)/CH),nz=Math.ceil((BOX.z1-BOX.z0)/CH);
const chunks=Array.from({length:nx*nz},()=>[]);for(const b of KEEP)chunks[Math.min(nz-1,Math.floor((b.c[1]-BOX.z0)/CH))*nx+Math.min(nx-1,Math.floor((b.c[0]-BOX.x0)/CH))].push(b);
const names={};let bi=0;const wb=new W();let V=0;const Q=4;
chunks.forEach((c,ci)=>{const ox=Math.round((BOX.x0+(ci%nx+.5)*CH)*Q),oz=Math.round((BOX.z0+(Math.floor(ci/nx)+.5)*CH)*Q);let lx=ox,lz=oz;
 // 部分ごとの形は1つの建物として見えるよう、先に描く
 c.sort((a,b)=>(b.a*b.h**1.3*(b.part?20:1))-(a.a*a.h**1.3*(a.part?20:1)));wb.uv(c.length);
 for(const b of c){const t=b.t,ty=t.building||t['building:part'];let rs=[b.q.o,...b.q.h.filter(h=>Math.abs(area(h))>25)].map((r,i)=>{r=simp(r,b.a>400?.35:.5);if((area(r)>0)!==(i===0))r=r.slice().reverse();return r}).filter(r=>r.length>2);if(!rs.length)rs=[b.q.o];
  let shape=0;const R=t['roof:shape'];let rh=num(t['roof:height']);if(rs.length===1){if(['pyramidal','cone'].includes(R))shape=1;else if(['dome','onion','round'].includes(R))shape=2;else if(['hipped','gabled','half-hipped','gambrel','mansard'].includes(R)||ty==='temple'||ty==='shrine')shape=3}
  if(shape){if(rh==null)rh=Math.min((b.h-b.lo)*.4,Math.sqrt(b.a)*.35);rh=Math.min(rh,b.h-b.lo)}
  let k; // 0 住宅 1 マンション 2 オフィス 3 ガラスの高層 4 窓なし 5 寺社
  if(ty==='roof'||ty==='train_station'||t.building==='stadium'||ty==='warehouse'||ty==='hangar'||ty==='industrial'||b.h-b.lo<3)k=4;else if(ty==='temple'||ty==='shrine')k=5;else if(b.h>85)k=(ty==='apartments'||ty==='residential')?1:3;else if(ty==='apartments')k=1;else if(b.a<130&&b.h<13)k=0;else if(ty==='office'||ty==='commercial'||ty==='retail')k=2;else k=b.h>45?2+(rnd(b.a*100|0)>.5):rnd(b.a*100|0)>.55?2:1;
  let lo=b.lo;if(ty==='roof'&&!lo&&b.h<20)lo=b.h-1.2;
  wb.u8(k|(b.col!=null?8:0)|(rs.length>1?16:0)|(lo?32:0)|shape<<6);wb.uv(Math.round(b.h*2)*2+(b.est?1:0));{const n=b.nm||t.name;if(n&&(b.h>=45||b.a>1200||b.nm)&&n.length<40)names[bi]=n;bi++}if(lo)wb.uv(Math.round(lo*2));if(shape)wb.uv(Math.round(rh*2));if(b.col!=null){wb.u8(b.col>>16);wb.u8(b.col>>8&255);wb.u8(b.col&255)}
  if(rs.length>1)wb.uv(rs.length);let first=true,px,pz;for(const r of rs){wb.uv(r.length);V+=r.length;for(const p of r){const x=Math.round(p[0]*Q),z=Math.round(p[1]*Q);if(first){wb.sv(x-lx);wb.sv(z-lz);lx=x;lz=z;first=false}else{wb.sv(x-px);wb.sv(z-pz)}px=x;pz=z}}}});
console.log('頂点',V,'建物の大きさ',wb.n);
// ---------- 面（海・川・緑） ----------
function mesh(polys,e){const v=[],ix=[];for(const{o,h}of polys){const rs=[simp(o,e),...h.map(r=>simp(r,e))].filter(r=>r.length>2);if(!rs.length)continue;const f=[],hi=[];rs.forEach((r,i)=>{if(i)hi.push(f.length/2);for(const p of r)f.push(p[0],p[1])});const t=earcut(f,hi),b=v.length/2;for(const q of f)v.push(Math.round(q*2));for(const q of t)ix.push(q+b)}return{v,ix}}
const clipR=(r)=>{for(const[ax,lim,s]of[[0,BOX.x0,1],[0,BOX.x1,-1],[1,BOX.z0,1],[1,BOX.z1,-1]]){const o=[];for(let i=0;i<r.length;i++){const a=r[i],b=r[(i+1)%r.length],ia=(a[ax]-lim)*s>=0,ib=(b[ax]-lim)*s>=0;if(ia)o.push(a);if(ia!==ib){const k=(lim-a[ax])/(b[ax]-a[ax]);o.push([a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k])}}r=o;if(r.length<3)return[]}return r};
const clip=ps=>ps.map(p=>({o:clipR(p.o),h:p.h.map(clipR).filter(h=>h.length>2)})).filter(p=>p.o.length>2);
const wat=[...load('water'),...load('rel_water')];const coast=[];{// 海岸線は向きを変えずにつなぐ（左が陸）
 let ws=wat.filter(e=>e.tags.natural==='coastline').map(e=>pts(e.geometry));while(ws.length){let c=ws.pop(),go=true;while(go&&!near(c[0],c[c.length-1])){go=false;for(let i=0;i<ws.length;i++){if(near(ws[i][0],c[c.length-1]))c=c.concat(ws[i].slice(1));else if(near(ws[i][ws[i].length-1],c[0]))c=ws[i].concat(c.slice(1));else continue;ws.splice(i,1);go=true;break}}coast.push(c)}}
const BW=BOX.x1-BOX.x0,BH=BOX.z1-BOX.z0,PER=2*(BW+BH);const perim=p=>{const e=.5;if(Math.abs(p[1]-BOX.z0)<e)return p[0]-BOX.x0;if(Math.abs(p[0]-BOX.x1)<e)return BW+p[1]-BOX.z0;if(Math.abs(p[1]-BOX.z1)<e)return BW+BH+BOX.x1-p[0];return 2*BW+BH+BOX.z1-p[1]};// 画面上で時計回り
const at=s=>{s=(s%PER+PER)%PER;if(s<BW)return[BOX.x0+s,BOX.z0];s-=BW;if(s<BH)return[BOX.x1,BOX.z0+s];s-=BH;if(s<BW)return[BOX.x1-s,BOX.z1];s-=BW;return[BOX.x0,BOX.z1-s]};
const inB=p=>p[0]>=BOX.x0&&p[0]<=BOX.x1&&p[1]>=BOX.z0&&p[1]<=BOX.z1;const islands=[],segs=[];
const cross=(a,b)=>{let l=0,h=1;const ia=inB(a);for(let k=0;k<40;k++){const m=(l+h)/2,p=[a[0]+(b[0]-a[0])*m,a[1]+(b[1]-a[1])*m];inB(p)===ia?l=m:h=m}const m=(l+h)/2;return[a[0]+(b[0]-a[0])*m,a[1]+(b[1]-a[1])*m]};
for(let c of coast){if(near(c[0],c[c.length-1])){if(c.every(inB)){islands.push({o:open(c),h:[],a:area(c)});continue}const k=c.findIndex(p=>!inB(p));c=[...c.slice(k,-1),...c.slice(0,k+1)]}
 let cur=null;for(let i=0;i<c.length;i++){const n=inB(c[i]);if(i&&n!==inB(c[i-1])){const p=cross(c[i-1],c[i]);if(n)cur=[p];else if(cur){cur.push(p);segs.push(cur);cur=null}}if(n&&cur)cur.push(c[i])}if(cur||(inB(c[0])))console.log('海岸線の端が中にある',c.length)}
console.log('海岸線',coast.length,'島',islands.length,'区間',segs.length);
const sea=[];const un=new Set(segs);while(un.size){const s0=[...un][0];let s=s0,poly=[];for(let g=0;g<200;g++){un.delete(s);poly.push(...s);const e=perim(s[s.length-1]);let bd=1e18,nx=null;for(const q of segs){let d=perim(q[0])-e;if(d<0)d+=PER;if(d<bd){bd=d;nx=q}}
  // 海は進む向きの右 → 箱のふちも時計回りにたどる
  const cs=[0,BW,BW+BH,2*BW+BH].map(c=>((c-e)%PER+PER)%PER).filter(d=>d<bd).sort((a,b)=>a-b);for(const d of cs)poly.push(at(e+d));if(nx===s0)break;s=nx}sea.push({o:poly,h:[]})}
const wpoly=clip(wat.filter(e=>e.tags.natural!=='coastline').flatMap(rings));
const green=[...load('green'),...load('rel_green')];const isF=t=>t.natural==='wood'||t.landuse==='forest';
const gp=clip(green.filter(e=>e.tags.leisure!=='pitch').flatMap(rings)).filter(p=>Math.abs(area(p.o))>150),pitch=clip(green.filter(e=>e.tags.leisure==='pitch').flatMap(rings)).filter(p=>Math.abs(area(p.o))>600);
const L={sea:mesh(sea,1.5),island:mesh(islands.filter(i=>Math.abs(i.a)>50),1),green:mesh(gp,1.2),pitch:mesh(pitch,.8),water:mesh(wpoly,.8)};
for(const k in L)console.log(k,L[k].v.length/2,L[k].ix.length/3);
// ---------- 木 ----------
const wg=new Map();for(const p of wpoly){let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;for(const q of p.o){x0=Math.min(x0,q[0]);x1=Math.max(x1,q[0]);z0=Math.min(z0,q[1]);z1=Math.max(z1,q[1])}p.bb=[x0,x1,z0,z1]}
const inW=q=>wpoly.some(p=>q[0]>p.bb[0]&&q[0]<p.bb[1]&&q[1]>p.bb[2]&&q[1]<p.bb[3]&&inside(q,p.o)&&!p.h.some(h=>inside(q,h)));
const inBld=q=>{for(let dx=-1;dx<=1;dx++)for(let dz=-1;dz<=1;dz++)for(const j of grid.get((Math.floor(q[0]/G)+dx)*10000+Math.floor(q[1]/G)+dz)||[])if(!B[j].skip&&inside(q,B[j].q.o))return true;return false};
const trees=new Map();let sd=1;const R=()=>rnd(sd++);for(const e of green){const t=e.tags;if(t.leisure==='pitch'||t.landuse==='recreation_ground')continue;const f=isF(t)?13:t.landuse==='grass'?60:t.leisure==='golf_course'?40:t.landuse==='cemetery'?32:21;
 for(const p of clip(rings(e))){let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;for(const q of p.o){x0=Math.min(x0,q[0]);x1=Math.max(x1,q[0]);z0=Math.min(z0,q[1]);z1=Math.max(z1,q[1])}
  for(let x=x0;x<x1;x+=f)for(let z=z0;z<z1;z+=f){const q=[x+R()*f,z+R()*f];if(!inside(q,p.o)||p.h.some(h=>inside(q,h)))continue;const k=Math.round(q[0]/9)+','+Math.round(q[1]/9);if(trees.has(k)||inW(q)||inBld(q))continue;trees.set(k,q)}}}
const tr=[...trees.values()];console.log('木',tr.length);
// ---------- 線（道路・線路） ----------
const CLS={motorway:0,motorway_link:1,trunk:2,trunk_link:3,primary:2,secondary:3,tertiary:4};
const wl=new W();const lines=[];const clipL=g=>{const o=[];let c=null;for(let i=0;i<g.length;i++){const n=inB(g[i]);if(n){if(!c){c=[];if(i)c.push(cross(g[i-1],g[i]))}c.push(g[i])}else if(c){c.push(cross(g[i-1],g[i]));o.push(c);c=null}}if(c)o.push(c);return o.filter(l=>l.length>1)};
const elev=t=>{const l=num(t.layer)||0;return t.bridge&&t.bridge!=='no'?Math.max(1,l):Math.max(0,l)};
for(const e of load('roads')){const t=e.tags;if((t.tunnel&&t.tunnel!=='no')||num(t.layer)<0)continue;const c=CLS[t.highway];let lv=elev(t);if(c>1&&lv>2)lv=2;const rb=/レインボーブリッジ/.test((t.name||'')+(t['bridge:name']||''));for(const g of clipL(pts(e.geometry)))lines.push({c,lv,ow:t.oneway==='yes'||c<2,lanes:Math.min(7,num(t.lanes)||(c<1?2:c<2?1:c<3?4:c<4?3:2)),g,rb})}
// 首都高は「橋」の間の短い地上区間も高架に見えるようにする
let rail=new Map();const RN=n=>/山手線/.test(n)?1:/新幹線/.test(n)?2:/中央|総武/.test(n)?3:/京浜東北/.test(n)?4:/ゆりかもめ|Yurikamome|モノレール|舎人/.test(n)?5:0;
for(const e of load('rail')){const t=e.tags;if((t.tunnel&&t.tunnel!=='no')||num(t.layer)<0)continue;const n=t.name||'';const c=RN(n);if(/貨物/.test(n))continue;for(const g of clipL(pts(e.geometry))){const k=n.split(';')[0];rail.has(k)||rail.set(k,{c,ws:[]});rail.get(k).ws.push({g,lv:elev(t)})}}
const wr=(w,ls)=>{w.uv(ls.length);for(const l of ls){const g=dp(l.g,l.e||.6);w.u8(l.c);w.u8(l.lv);w.u8(l.lanes|(l.ow?8:0)|(l.rb?16:0));w.uv(g.length);let px=0,pz=0;for(const p of g){const x=Math.round(p[0]*2),z=Math.round(p[1]*2);w.sv(x-px);w.sv(z-pz);px=x;pz=z}}};
wr(wl,lines);const rl=[];for(const[k,r]of rail)for(const g of stitch(r.ws.map(w=>w.g)))rl.push({c:r.c,lv:1,lanes:1,ow:true,g,e:.8});wr(wl,rl);
console.log('道路',lines.length,'線路',rl.length,'山手線',rl.filter(l=>l.c===1).map(l=>Math.round(l.g.reduce((s,p,i)=>i?s+Math.hypot(p[0]-l.g[i-1][0],p[1]-l.g[i-1][1]):0,0))).join(' '),'rb',lines.filter(l=>l.rb).length);
// ---------- まとめ ----------
const delta=a=>{const w=new W();for(let i=0;i<a.length;i++)w.sv(a[i]-(i>1?a[i-2]:0));return w.get()};const di=a=>{const w=new W();let l=0;for(const v of a){w.sv(v-l);l=v}return w.get()};
console.log('名前',Object.keys(names).length);const secs=[],head={names,box:BOX,ch:CH,nx,nz,layers:{},nb:KEEP.length,nk:KEEP.filter(b=>!b.est).length};const add=b=>{secs.push(Buffer.from(b));return b.length};
head.b=add(wb.get());for(const k in L)head.layers[k]=[L[k].v.length,add(delta(L[k].v)),L[k].ix.length,add(di(L[k].ix))];
tr.sort((a,b)=>Math.floor(a[0]/300)-Math.floor(b[0]/300)||a[1]-b[1]);const ta=tr.flatMap(p=>[Math.round(p[0]*2),Math.round(p[1]*2)]);head.trees=[ta.length,add(delta(ta))];head.l=add(wl.get());
const hj=Buffer.from(JSON.stringify(head)),len=Buffer.alloc(4);len.writeUInt32LE(hj.length);const gz=zlib.gzipSync(Buffer.concat([len,hj,...secs]),{level:9});fs.writeFileSync(OUT,gz);console.log('できあがり',(gz.length/1e6).toFixed(2),'MB');
