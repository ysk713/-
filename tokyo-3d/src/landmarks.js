// 名所の一覧と、手で組み立てる名所（東京タワー・スカイツリー・五重塔・レインボーブリッジの綱）
import * as THREE from 'three';
const MX=111320*Math.cos(35.67*Math.PI/180);
export const geo=(lon,lat)=>[(lon-139.755)*MX,-(lat-35.67)*110950];
geo.rainbow={a:[338.9,3553.4],b:[1137.6,3865.0]};
export const PLACES=[
 {n:'東京タワー',lon:139.74544,lat:35.65858,h:333,y:150,az:140,el:14,d:950,pr:9},
 {n:'東京スカイツリー',lon:139.8107,lat:35.71006,h:634,y:290,az:130,el:12,d:1750,pr:9},
 {n:'東京駅',lon:139.7660,lat:35.6812,y:10,lh:50,az:244,el:20,d:420,pr:6},
 {n:'皇居',lon:139.7528,lat:35.6838,y:0,lh:25,az:60,el:30,d:2000,pr:6},
 {n:'国会議事堂',lon:139.7448,lat:35.6759,h:65,y:20,az:95,el:24,d:620,pr:5},
 {n:'銀座',lon:139.7649,lat:35.6717,y:15,lh:60,az:335,el:28,d:1000,pr:3},
 {n:'浅草寺',lon:139.7965,lat:35.7143,y:12,lh:45,az:28,el:30,d:330,pr:6},
 {n:'上野公園',lon:139.7737,lat:35.7155,y:0,lh:30,az:25,el:32,d:1500,pr:3},
 {n:'秋葉原',lon:139.7731,lat:35.6990,y:20,lh:80,az:20,el:28,d:950,pr:3},
 {n:'東京ドーム',lon:139.7519,lat:35.7056,h:56,y:20,az:120,el:28,d:850,pr:5},
 {n:'東京都庁',lon:139.69171,lat:35.6895,h:243,y:110,az:100,el:20,d:1050,pr:7},
 {n:'新宿駅',lon:139.7003,lat:35.6900,y:20,lh:70,az:112,el:28,d:1200,pr:4},
 {n:'明治神宮',lon:139.6993,lat:35.6764,y:0,lh:30,az:170,el:32,d:1500,pr:3},
 {n:'国立競技場',lon:139.7146,lat:35.6778,h:47,y:10,az:150,el:32,d:850,pr:5},
 {n:'渋谷スクランブルスクエア',lon:139.7022,lat:35.6586,h:230,y:80,az:310,el:22,d:950,pr:6},
 {n:'六本木ヒルズ',lon:139.7292,lat:35.6604,h:238,y:90,az:120,el:20,d:950,pr:5},
 {n:'麻布台ヒルズ',lon:139.7404,lat:35.6605,h:325,y:140,az:122,el:16,d:1150,pr:5},
 {n:'池袋 サンシャイン60',lon:139.7178,lat:35.7296,h:240,y:90,az:200,el:20,d:1100,pr:5},
 {n:'レインボーブリッジ',lon:139.76315,lat:35.6366,h:126,y:45,az:35,el:13,d:1150,pr:8},
 {n:'お台場 フジテレビ',lon:139.7747,lat:35.6268,h:123,y:45,az:20,el:18,d:800,pr:5},
 {n:'東京ビッグサイト',lon:139.7942,lat:35.6300,h:58,y:15,az:310,el:25,d:900,pr:4},
];
const col=c=>new THREE.Color(c);
class Mk{ // 細い部材をまとめて1つの形にする
 constructor(){this.p=[];this.c=[];this.i=[]}
 beam(a,b,w,c,w2){w2=w2||w;const A=new THREE.Vector3(...a),B=new THREE.Vector3(...b),d=B.clone().sub(A).normalize(),r=Math.abs(d.y)>.98?new THREE.Vector3(1,0,0):new THREE.Vector3(0,1,0),u=new THREE.Vector3().crossVectors(d,r).normalize(),v=new THREE.Vector3().crossVectors(d,u);const o=this.p.length/3;for(const[P,q]of[[A,w/2],[B,w2/2]])for(const[s,t]of[[1,1],[-1,1],[-1,-1],[1,-1]]){this.p.push(P.x+(u.x*s+v.x*t)*q,P.y+(u.y*s+v.y*t)*q,P.z+(u.z*s+v.z*t)*q);this.c.push(c.r,c.g,c.b)}
  for(let k=0;k<4;k++){const n=(k+1)%4;this.i.push(o+k,o+n,o+4+k,o+n,o+4+n,o+4+k)}this.i.push(o,o+2,o+1,o,o+3,o+2,o+4,o+5,o+6,o+4,o+6,o+7)}
 ring(prof,n,c,rot=0,cx=0,cz=0){ // prof: [[半径,高さ],...] を回した形
  const o=this.p.length/3;for(const[r,y]of prof)for(let k=0;k<n;k++){const a=rot+k/n*Math.PI*2;this.p.push(cx+Math.cos(a)*r,y,cz+Math.sin(a)*r);this.c.push(c.r,c.g,c.b)}for(let j=0;j<prof.length-1;j++)for(let k=0;k<n;k++){const a=o+j*n+k,b=o+j*n+(k+1)%n;this.i.push(a,a+n,b,b,a+n,b+n)}}
 mesh(U,glow){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(this.p,3));g.setAttribute('color',new THREE.Float32BufferAttribute(this.c,3));g.setIndex(this.i);const m=new THREE.MeshLambertMaterial({vertexColors:true,flatShading:true,side:THREE.DoubleSide});m.onBeforeCompile=s=>{s.uniforms.night=U.night;s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying float vY;').replace('#include <begin_vertex>','#include <begin_vertex>\nvY=position.y;');s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform float night;varying float vY;').replace('#include <emissivemap_fragment>',`totalEmissiveRadiance+=(${glow})*night;`)};m.customProgramCacheKey=()=>glow;const q=new THREE.Mesh(g,m);q.castShadow=q.receiveShadow=true;return q}}
export function makeLandmarks(U){const G=new THREE.Group(),lamps=[],hits=[];
 {// 東京タワー
  const m=new Mk(),red=col('#e2441c'),wh=col('#f3efe8'),[x,z]=geo(139.74544,35.65858);const W=y=>y<150?9+31*Math.pow(1-y/150,1.9):y<250?mix(9,3.2,(y-150)/100):3;function mix(a,b,k){return a+(b-a)*k}
  const lv=[0,16,32,47,61,74,86,97,107,116,125,134,143,152,161,170,179,188,197,206,215,224,232,240,248];const cAt=y=>y<143?red:[red,wh][Math.floor((y-143)/27)%2];const S=[[1,1],[-1,1],[-1,-1],[1,-1]];
  for(let i=0;i<lv.length-1;i++){const a=lv[i],b=lv[i+1],wa=W(a),wb=W(b),c=cAt(a),t=a<143?mix(3.4,1.7,a/143):1.2;for(let k=0;k<4;k++){const p=S[k],q=S[(k+1)%4],A=[p[0]*wa,a,p[1]*wa],B=[p[0]*wb,b,p[1]*wb],C=[q[0]*wa,a,q[1]*wa],D=[q[0]*wb,b,q[1]*wb];m.beam(A,B,t,c);
    if(a>=47){m.beam(A,D,t*.45,c);m.beam(C,B,t*.45,c)}m.beam(B,D,t*(b===47?1.1:.5),c);
    // 足元は1本ずつの脚が格子になっている
    if(a<47){const f=.70,I=[p[0]*wa*f,a,p[1]*wa],J=[p[0]*wb*f,b,p[1]*wb],K=[p[0]*wa,a,p[1]*wa*f],L=[p[0]*wb,b,p[1]*wb*f];m.beam(I,J,t*.7,c);m.beam(K,L,t*.7,c);m.beam(A,J,t*.4,c);m.beam(I,B,t*.4,c);m.beam(A,L,t*.4,c);m.beam(K,B,t*.4,c)}}}
  // 足元のアーチ
  for(let k=0;k<4;k++){const p=S[k],q=S[(k+1)%4];let pr=null;for(let j=0;j<=10;j++){const s=j/10,y=24+22*Math.sin(Math.PI*s),w=W(y),r=.7;const P=[(p[0]+(q[0]-p[0])*(.15+s*.7))*w,y,(p[1]+(q[1]-p[1])*(.15+s*.7))*w];if(pr)m.beam(pr,P,1.3,red);pr=P}}
  m.beam([0,20,0],[0,146,0],6,col('#d9d4cb'));
  const dk=(y,h,w,c)=>m.beam([0,y,0],[0,y+h,0],w,c);dk(143,3,25,wh);dk(146,4,28,col('#3b4652'));dk(150,2,29,wh);dk(152,4,28,col('#3b4652'));dk(156,2.5,26,wh);dk(248,2,10,wh);dk(250,4,12,col('#3b4652'));dk(254,2,11,wh);
  m.beam([0,256,0],[0,283,0],3.4,wh,2.6);m.beam([0,283,0],[0,310,0],2.4,red,1.8);m.beam([0,310,0],[0,333,0],1.5,wh,.7);
  const q=m.mesh(U,'vColor.rgb*vec3(1.,.55,.26)*(1.35+.5*smoothstep(140.,160.,vY))+vec3(.32,.11,.02)');q.position.set(x,0,z);q.rotation.y=.0;G.add(q);lamps.push(x,334,z,x-10,250,z,x+10,250,z);hits.push({n:'東京タワー',h:333,x,z,r:32})}
 {// 東京スカイツリー：足元は三角、上へ行くほど丸くなる
  const m=new Mk(),c=col('#e6edf2'),[x,z]=geo(139.8107,35.71006),n=24;const rad=(y,a)=>{const k=Math.min(1,y/300),cir=32-21.5*Math.pow(Math.min(1,y/375),.72);const w=((a%(Math.PI*2/3))+Math.PI*2/3)%(Math.PI*2/3)-Math.PI/3;const tri=Math.min(39,20/Math.cos(w));return tri*(1-k)*(1-y/900)+cir*k};
  const P=(i,y)=>{const a=i/n*Math.PI*2,r=rad(y,a);return[Math.cos(a)*r,y,Math.sin(a)*r]};const st=13;for(let y=0,j=0;y<374;y+=st,j++){const t=1.9-y/420;for(let i=0;i<n;i+=2){const o=j%2;m.beam(P(i+o,y),P(i+o+1,y+st),t*.62,c);m.beam(P(i+o,y),P(i+o-1,y+st),t*.62,c)}if(j%2===0)for(let i=0;i<n;i+=2)m.beam(P(i,y),P(i+2,y),t*.5,c);for(let k=0;k<3;k++)m.beam(P(k*8+4,y),P(k*8+4,y+st),t*1.5,c)}
  m.ring([[6.5,0],[6.5,470]],16,col('#c4cdd4'));const gl=col('#4d5f70');
  m.ring([[11,336],[15,341]],32,c);m.ring([[15,341],[19,350]],32,gl);m.ring([[19,350],[20.5,353]],32,c);m.ring([[20.5,353],[21.5,361]],32,gl);m.ring([[21.5,361],[20,364],[9,366]],32,c);
  for(let y=366;y<440;y+=9)for(let i=0;i<12;i++){const a=i/12*Math.PI*2,b=(i+1)/12*Math.PI*2,r=9;m.beam([Math.cos(a)*r,y,Math.sin(a)*r],[Math.cos(b)*r,y+9,Math.sin(b)*r],.7,c);m.beam([Math.cos(b)*r,y,Math.sin(b)*r],[Math.cos(a)*r,y+9,Math.sin(a)*r],.7,c)}
  m.ring([[9,436],[12.5,442]],32,c);m.ring([[12.5,442],[15,451]],32,gl);m.ring([[15,451],[15,454],[7,457]],32,c);m.ring([[5,457],[5,497]],16,c);m.ring([[3.4,497],[3.2,560],[2.2,600],[1.2,634]],12,c);for(const y of[505,520,535,550,565,580])m.ring([[4.2,y],[4.2,y+7]],12,col('#cfd8de'));
  const q=m.mesh(U,'vColor.rgb*mix(vec3(.12,.42,.95),vec3(.45,.75,1.),smoothstep(300.,500.,vY))*1.15');q.position.set(x,0,z);G.add(q);lamps.push(x,635,z,x-15,455,z,x+21,362,z);hits.push({n:'東京スカイツリー',h:634,x,z,r:26})}
 {// 浅草寺 五重塔
  const m=new Mk(),v=col('#b23a24'),t=col('#565f63'),x=3711.1,z=-4893.2;m.ring([[10,0],[10,5]],4,col('#cfc8ba'),Math.PI/4);m.ring([[10,5],[0,5]],4,col('#cfc8ba'),Math.PI/4);let y=5;for(let i=0;i<5;i++){const b=6.6-i*.55,r=12-i*.9;m.ring([[b,y],[b,y+4.6]],4,v,Math.PI/4);m.ring([[r*.97,y+4.2],[r,y+4.7],[r*.62,y+6.2],[b*.72,y+7.6]],4,t,Math.PI/4);y+=6.7}m.ring([[4,y],[0,y+3]],4,t,Math.PI/4);m.beam([0,y,0],[0,53.3,0],.9,col('#b99a4a'));const q=m.mesh(U,'vColor.rgb*vec3(1.,.62,.34)*.9');q.position.set(x,0,z);G.add(q);hits.push({n:'浅草寺 五重塔',h:53,x,z,r:11})}
 {// レインボーブリッジの綱と桁
  const m=new Mk(),c=col('#eef0ee'),T=[[338.9,3553.4],[472.8,3605.3],[1003,3812.1],[1137.6,3865]],nx=-.363,nz=.932;for(const s of[-14.5,14.5]){const at=(k,u)=>[T[k][0]+(T[k+1][0]-T[k][0])*u+nx*s,T[k][1]+(T[k+1][1]-T[k][1])*u+nz*s];const seg=(k,f,N)=>{let p=null;for(let i=0;i<=N;i++){const u=i/N,[a,b]=at(k,u),y=f(u),P=[a,y,b];if(p)m.beam(p,P,1.5,c);if(i&&i<N&&y>53)m.beam([a,50,b],P,.45,c);p=P}};seg(0,u=>46+80*Math.pow(u,1.25),8);seg(1,u=>58+68*Math.pow(2*u-1,2),36);seg(2,u=>46+80*Math.pow(1-u,1.25),8);
   for(let k=0;k<3;k++){const N=k===1?30:8;for(let i=0;i<N;i++){const[a,b]=at(k,i/N),[d,e]=at(k,(i+1)/N);m.beam([a,48,b],[d,48,e],1.6,c);m.beam([a,41,b],[d,41,e],1.6,c);m.beam([a,i%2?48:41,b],[d,i%2?41:48,e],.9,c)}}}
  G.add(m.mesh(U,'vColor.rgb*vec3(.95,1.,.9)*.75'))}
 G.userData={lamps,hit(ray,best){let r=null;for(const h of hits){const o=ray.ray.origin,d=ray.ray.direction,L=Math.hypot(d.x,d.z),t=((h.x-o.x)*d.x+(h.z-o.z)*d.z)/(L*L);if(t<0)continue;const y=o.y+d.y*t,D=Math.hypot(o.x+d.x*t-h.x,o.z+d.z*t-h.z),w=Math.max(5,h.r*(1-y/h.h*.85));if(y>18&&y<h.h&&D<w&&t<best){best=t;r=h}}return r}};
 return G}
