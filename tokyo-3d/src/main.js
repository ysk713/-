import * as THREE from 'three';
import {MapControls} from 'three/examples/jsm/controls/MapControls.js';
import earcut from 'earcut';
import {makeLandmarks, PLACES, geo} from './landmarks.js';

const $=s=>document.querySelector(s), clamp=(v,a,b)=>Math.min(b,Math.max(a,v)), mix=(a,b,k)=>a+(b-a)*k;
const sst=(a,b,v)=>{v=clamp((v-a)/(b-a),0,1);return v*v*(3-2*v)};
const PHONE=matchMedia('(pointer:coarse)').matches&&Math.min(screen.width,screen.height)<900;
const CALM=matchMedia('(prefers-reduced-motion:reduce)').matches;
const rnd=i=>{let t=Math.imul(i+1,2654435761)>>>0;t^=t>>>15;t=Math.imul(t,2246822519)>>>0;t^=t>>>13;return(t>>>0)/4294967296};
const tick=()=>new Promise(r=>setTimeout(r,0));
const load=(p,t)=>{$('#bar i').style.width=p+'%';$('#loadmsg').textContent=t;return tick()};

// 霧は、色を整える前にかける（空の色とぴったり合うように）
THREE.ShaderChunk.opaque_fragment+='\n'+THREE.ShaderChunk.fog_fragment.replaceAll('fogColor','sRGBTransferEOTF(vec4(fogColor,1.)).rgb');THREE.ShaderChunk.fog_fragment='';
let R;
try{R=new THREE.WebGLRenderer({canvas:$('#c'),antialias:true,powerPreference:'high-performance'})}
catch(e){$('#loadmsg').textContent='このブラウザでは3D表示が使えません。Edge か Chrome の新しい版で開いてください。';$('#bar').hidden=true;throw e}
let PR=Math.min(devicePixelRatio||1,PHONE?1.75:2);R.setPixelRatio(PR);
R.toneMapping=THREE.NeutralToneMapping;R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFShadowMap;R.shadowMap.autoUpdate=false;
const scene=new THREE.Scene(),cam=new THREE.PerspectiveCamera(42,1,8,60000);
scene.fog=new THREE.FogExp2(0xffffff,.00007);
const ctl=new MapControls(cam,$('#c'));Object.assign(ctl,{enableDamping:true,dampingFactor:.09,minDistance:90,maxDistance:15000,maxPolarAngle:1.5,zoomToCursor:true,zoomSpeed:1.1,rotateSpeed:.6,keyPanSpeed:28});
ctl.listenToKeyEvents(window);

// ===== 光と時刻 =====
const U={night:{value:0},time:{value:0},sky:{value:new THREE.Color()},hor:{value:new THREE.Color()},sunDir:{value:new THREE.Vector3(0,1,0)},sunCol:{value:new THREE.Color()},fogD:{value:.00007}};
const sun=new THREE.DirectionalLight(0xffffff,3),hemi=new THREE.HemisphereLight(0xffffff,0x888888,1);
sun.castShadow=true;sun.shadow.mapSize.setScalar(PHONE?2048:4096);sun.shadow.bias=-.0006;sun.shadow.normalBias=1.5;scene.add(sun,sun.target,hemi);
// 太陽の高さ（度）ごとの色： [高さ, 天頂, 地平線, 光, 光の強さ, 空の光, 地面の光, 空の光の強さ, 露出]
const KEY=[[-14,'#070b1c','#1b2440','#8fa6d8',.35,'#33415f','#1a1a22',.75,1.0],[-5,'#1a2550','#8a5a68','#a99cc8',.35,'#6b76a6','#443843',1.5,1.0],[1,'#3f5f97','#f0a37a','#ff9a5c',1.9,'#aab0d2','#7d6862',1.9,1.0],[9,'#4c82bd','#e9d3b8','#ffd2a0',2.7,'#b9cbe6','#8c8176',1.25,.95],[26,'#3d7fc4','#c9dcea','#fff3e0',3.3,'#cfe0f2','#9a958a',1.35,.88]];
const C=s=>new THREE.Color(s);const KC=KEY.map(k=>k.map((v,i)=>typeof v==='string'?C(v):v));
let hour=17.9,shadowDirty=true;
function setHour(h){hour=((h%24)+24)%24;const a=(hour-6)/12*Math.PI,el=Math.sin(a)*52;let i=0;while(i<KC.length-2&&el>KC[i+1][0])i++;
 const A=KC[i],B=KC[i+1],k=clamp((el-A[0])/(B[0]-A[0]),0,1),c=j=>A[j].clone().lerp(B[j],k);
 U.night.value=1-sst(-6,5,el);U.sky.value.copy(c(1));U.hor.value.copy(c(2));scene.fog.color.copy(U.hor.value);
 sun.color.copy(c(3));sun.intensity=mix(A[4],B[4],k);hemi.color.copy(c(5));hemi.groundColor.copy(c(6));hemi.intensity=mix(A[7],B[7],k);R.toneMappingExposure=mix(A[8],B[8],k);
 // 東から昇り、南を通って西へ。夜は月の光にする
 const day=el>-2,e=Math.max(day?el:38,5)*Math.PI/180,az=day?a:Math.PI*.35;const d=new THREE.Vector3(Math.cos(az)*Math.cos(e),Math.sin(e),Math.cos(e)*Math.max(.25,Math.sin(az))).normalize();
 U.sunDir.value.copy(d);const te=el*Math.PI/180;U.realSun.value.set(Math.cos(a)*Math.cos(te),Math.sin(te),Math.cos(te)*.35).normalize();U.sunCol.value.copy(sun.color);shadowDirty=true;
 const m=Math.floor(hour*60/5)*5;$('#clock').textContent=Math.floor(m/60)+':'+String(m%60).padStart(2,'0');$('#time').value=hour;$('#time').setAttribute('aria-valuetext',$('#clock').textContent);
 document.body.classList.toggle('night',U.night.value>.5)}
U.realSun={value:new THREE.Vector3(0,1,0)};

// ===== 空・富士山 =====
const sky=new THREE.Mesh(new THREE.SphereGeometry(1,48,24),new THREE.ShaderMaterial({side:THREE.BackSide,depthWrite:false,depthTest:false,fog:false,uniforms:U,
 vertexShader:'varying vec3 d;void main(){d=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position*1000.,1.);gl_Position=p.xyww;}',
 fragmentShader:`varying vec3 d;uniform vec3 sky,hor,sunCol,realSun;uniform float night;
 float h(vec3 p){return fract(sin(dot(p,vec3(12.98,78.23,37.71)))*43758.5453);}
 void main(){vec3 n=normalize(d);float y=max(n.y,0.);vec3 c=mix(hor,sky,1.-exp(-y*4.2));float s=max(dot(n,realSun),0.);float up=smoothstep(-.12,.02,realSun.y);
 c+=sunCol*(pow(s,900.)*14.+pow(s,40.)*.35+pow(s,6.)*.16)*up;
 if(night>.4&&n.y>.03){vec3 q=n*190.;vec3 g=floor(q);float r=h(g);if(r>.9965)c+=vec3(.8,.88,1.)*smoothstep(.5,.0,length(fract(q)-.5))*(night-.4)*1.6*smoothstep(.03,.3,n.y);}
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}));sky.renderOrder=-100;sky.frustumCulled=false;scene.add(sky);
{// 富士山：西南西およそ95km。見える角度のまま近くに置く（少し大きめ）
 const [fx,fz]=geo(138.7274,35.3606),L=Math.hypot(fx,fz),D=46000,H=3776*D/L*1.5,g=new THREE.BufferGeometry(),v=[],t=[],W=H*6.2;for(let i=0;i<=60;i++){const x=i/30-1,p=Math.pow(1-Math.min(1,Math.abs(x)),1.75);let y=Math.min(p*1.12,1);y=y>.96?.965+.03*Math.sin(i*2.1):y;v.push(x*W/2,-50,0,x*W/2,y*H,0);t.push(0,y);}
 const ix=[];for(let i=0;i<60;i++){const a=i*2;ix.push(a,a+2,a+1,a+1,a+2,a+3)}g.setAttribute('position',new THREE.Float32BufferAttribute(v,3));g.setAttribute('q',new THREE.Float32BufferAttribute(t,1));g.setIndex(new THREE.BufferAttribute(Uint32Array.from(ix),1));
 const m=new THREE.Mesh(g,new THREE.ShaderMaterial({side:THREE.DoubleSide,depthWrite:false,uniforms:U,vertexShader:'attribute float q;varying float y;varying float x;void main(){y=q;x=position.x;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:`varying float y,x;uniform vec3 sky,hor;uniform float night;void main(){float s=smoothstep(.60,.66,y+.05*sin(x*.006)+.03*sin(x*.017));vec3 rock=mix(hor,sky,.42)*.86;vec3 snow=mix(hor,vec3(1.),.45*(1.-night))*1.02;vec3 c=mix(rock,snow,s*.85);c=mix(hor,c,smoothstep(.0,.45,y)*.8);gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}));m.position.set(fx*D/L,0,fz*D/L);m.lookAt(0,0,0);m.renderOrder=-99;scene.add(m)}

// ===== データの読み出し =====
async function unpack(){const s=$('#data').textContent.trim();let b;if(Uint8Array.fromBase64)b=Uint8Array.fromBase64(s);else{const q=atob(s);b=new Uint8Array(q.length);for(let i=0;i<q.length;i++)b[i]=q.charCodeAt(i)}
 $('#data').remove();return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())}
class Rd{constructor(b,o){this.b=b;this.o=o}u8(){return this.b[this.o++]}uv(){let r=0,m=1,c;do{c=this.b[this.o++];r+=(c&127)*m;m*=128}while(c>127);return r}sv(){const v=this.uv();return v&1?-(v+1)/2:v/2}}

// ===== 地面（同じ高さなので、順番に塗り重ねる） =====
let order=-50;const flatMat=(c,x={})=>new THREE.MeshLambertMaterial({color:c,depthWrite:false,depthTest:false,side:THREE.DoubleSide,...x});
function flat(v,ix,mat){const g=new THREE.BufferGeometry(),n=v.length/2,p=new Float32Array(n*3),nn=new Float32Array(n*3);for(let i=0;i<n;i++){p[i*3]=v[i*2];p[i*3+2]=v[i*2+1];nn[i*3+1]=1}
 g.setAttribute('position',new THREE.BufferAttribute(p,3));g.setAttribute('normal',new THREE.BufferAttribute(nn,3));g.setIndex(new THREE.BufferAttribute(Uint32Array.from(ix),1));
 // 裏返しの三角形は光が当たらないので、上向きにそろえる
 for(let i=0;i<ix.length;i+=3){const a=ix[i]*2,b=ix[i+1]*2,c=ix[i+2]*2;if((v[b+1]-v[a+1])*(v[c]-v[a])-(v[b]-v[a])*(v[c+1]-v[a+1])<0)g.index.array.set([ix[i],ix[i+2],ix[i+1]],i)}
 const m=new THREE.Mesh(g,mat);m.renderOrder=order++;m.receiveShadow=true;scene.add(m);return m}
const glow=(m,c,k)=>{m.onBeforeCompile=s=>{s.uniforms.night=U.night;s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform float night;').replace('#include <emissivemap_fragment>',`totalEmissiveRadiance+=vec3(${c})*${k}*night;`)};m.customProgramCacheKey=()=>'g'+c+k;return m};
const waterMat=new THREE.ShaderMaterial({uniforms:U,depthWrite:false,depthTest:false,side:THREE.DoubleSide,
 vertexShader:'varying vec3 w;void main(){w=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:`varying vec3 w;uniform vec3 sky,hor,sunCol,sunDir;uniform float night,time,fogD;
 float h(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
 float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
 void main(){vec3 V=cameraPosition-w;float D=length(V);V/=D;float k=exp(-D*.00035);vec2 p=w.xz;
 float a=n(p*.05+time*.25)+n(p*.13-time*.4)*.6*k+n(p*.4+time*.8)*.35*k*k;float b=n(p.yx*.05-time*.22+9.)+n(p.yx*.13+time*.36+5.)*.6*k+n(p.yx*.4-time*.7)*.35*k*k;
 vec3 N=normalize(vec3((a-.95)*.16,1.,(b-.95)*.16));float F=.04+.96*pow(1.-max(dot(N,V),0.),4.);
 vec3 r=reflect(-V,N);vec3 S=mix(hor,sky,1.-exp(-max(r.y,0.)*3.5));vec3 deep=mix(vec3(.035,.115,.155),vec3(.006,.012,.026),night);
 vec3 c=mix(deep,S,clamp(F*.85+.1,0.,1.));c+=sunCol*pow(max(dot(r,sunDir),0.),140.)*mix(1.6,.35,night);
 c+=vec3(1.,.62,.3)*night*.035*n(p*.02);
 float f=1.-exp(-fogD*fogD*D*D);gl_FragColor=vec4(mix(c,hor,f),1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`});

// ===== 建物 =====
const PAL={0:['#d9d2c5','#cfc6b8','#e3dfd6','#c4b8a6','#b9b2a8','#d8cdbd','#e8e4dc'],1:['#d8cbb6','#c7ab8f','#b98d72','#e2dacb','#cfc8bd','#a98570','#ddd6ca','#e6e1d8'],2:['#c9ccce','#b6bbbf','#d8d8d4','#a9aeb2','#cfc9bf','#bdb6ac','#dfe0de'],3:['#9fb2bf','#8ea4b4','#b4c0c8','#7f94a5','#c3c9cc','#a4adb3'],4:['#b9bcbd','#c9cac8','#a8adb0','#d3d3cf'],5:['#a55a44','#8d5a45','#b8a88f']};
for(const k in PAL)PAL[k]=PAL[k].map(c=>{const v=parseInt(c.slice(1),16);return[v>>16,v>>8&255,v&255]});
const bMat=new THREE.MeshLambertMaterial({flatShading:true});
bMat.onBeforeCompile=s=>{Object.assign(s.uniforms,{night:U.night,skyC:U.sky,horC:U.hor});
 s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 aC;attribute vec4 aI;varying vec3 vP;varying vec3 vC;flat varying vec3 vI;').replace('#include <begin_vertex>','#include <begin_vertex>\nvP=position*.25;vC=aC.rgb*aC.rgb;vI=vec3(floor(aC.a*255.+.5),aI.x*255.,aI.y*510.);');
 s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
 uniform float night;uniform vec3 skyC,horC;varying vec3 vP;varying vec3 vC;flat varying vec3 vI;vec3 eN=vec3(0.);
 float hs(vec3 p){p=fract(p*vec3(.1031,.1130,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}`)
 .replace('#include <color_fragment>',`vec3 n0=normalize(cross(dFdx(vP),dFdy(vP)));float K=vI.x,sd=vI.y,H=vI.z;vec3 col=vC;
 if(abs(n0.y)>.35){ // 屋上・屋根
  float r=hs(vec3(sd,7.,K));vec3 g=K<.5?mix(vec3(.10,.12,.16),mix(vec3(.23,.15,.11),vec3(.30,.31,.32),step(.55,r)),step(.35,r)):mix(vec3(.30,.31,.31),mix(vec3(.42,.42,.40),vec3(.20,.27,.23),step(.8,r)),step(.4,r));
  if(K>4.5)g=vec3(.10,.13,.13);col=K>3.5&&K<4.5?col*.95:mix(g,col,.28);
  eN+=vec3(1.,.72,.45)*.012*night;
 }else{
  float u=dot(vP.xz,vec2(-n0.z,n0.x))/length(n0.xz),fh=K>2.5&&K<3.5?4.:3.3,cw=K<.5?3.6:K<1.5?3.2:K<2.5?2.7:1.6;
  vec2 q=vec2(u/cw,vP.y/fh),fw=fwidth(q);float fd=1.-smoothstep(.28,.8,max(fw.x,fw.y)),fy=1.-smoothstep(.28,.8,fw.y);vec2 f=fract(q),id=floor(q);
  float win,avg;vec2 e=max(fw,vec2(.02));
  #define BX(a,b,v,w) (smoothstep(a-w,a+w,v)*(1.-smoothstep(b-w,b+w,v)))
  if(K<.5){win=BX(.28,.72,f.x,e.x)*BX(.32,.74,f.y,e.y);avg=.18;}
  else if(K<1.5){win=BX(.10,.90,f.x,e.x)*BX(.34,.86,f.y,e.y);avg=.40;}
  else if(K<2.5){win=BX(.08,.92,f.x,e.x)*BX(.26,.82,f.y,e.y);avg=.46;}
  else{win=BX(.05,.95,f.x,e.x)*BX(.10,.88,f.y,e.y);avg=.70;}
  if(K>3.5||vP.y>H-1.6){win=0.;avg=0.;}
  float band=mix(avg,K<.5?.2:K<1.5?BX(.34,.86,f.y,e.y)*.8:K<2.5?BX(.26,.82,f.y,e.y)*.84:BX(.10,.88,f.y,e.y)*.9,avg>0.?fy:0.);float w=mix(band,win,fd);
  vec3 V=normalize(cameraPosition-vWp);float fr=pow(1.-abs(dot(V,n0)),3.);
  vec3 glass=mix(vec3(.05,.075,.10),mix(horC,skyC,.45)*.8,.22+.6*fr);glass*=.75+.5*hs(vec3(id,sd))*fd+.25*(1.-fd);if(K>2.5&&K<3.5)glass=mix(glass,col*.55,.35);
  float p=K<.5?.34:K<1.5?.40:K<2.5?.40:.34;float fl=hs(vec3(id.y,sd,3.));if(K>1.5)p*=.45+1.1*fl;
  float r=hs(vec3(id,sd+17.));float lit=mix(p,step(1.-p,r),fd);vec3 wc=mix(vec3(1.,.63,.30),vec3(.86,.93,1.),K<1.5?step(.8,hs(vec3(sd,id.x,1.)))*fd:.35+.4*hs(vec3(sd,2.,2.)));
  eN+=wc*w*lit*night*(K>1.5?.62:.85)*(.45+.65*r*fd+.3*(1.-fd));
  col=mix(col,glass,w*(1.-.15*night));
  if(K>.5&&K<1.5)col*=1.-.20*fy*BX(.86,.98,f.y,e.y);
  float hg=exp(-vP.y/7.);eN+=vC*vec3(1.,.60,.32)*hg*night*.42;
 }
 col*=mix(.58,1.,smoothstep(-2.,22.,vP.y));diffuseColor.rgb=col;`).replace('#include <emissivemap_fragment>','totalEmissiveRadiance+=eN;').replace('varying vec3 vC;','varying vec3 vC;varying vec3 vWp;');
 s.vertexShader=s.vertexShader.replace('varying vec3 vC;','varying vec3 vC;varying vec3 vWp;').replace('#include <project_vertex>','#include <project_vertex>\nvWp=(modelMatrix*vec4(transformed,1.)).xyz;')};
const chunks=[],BI=[],LAMP=[];let RINGS,NB=0; // BI: 押した建物を調べるための表
async function buildings(rd,hd){const Q=4;const cap=1<<16;let bi=0;
 const N=hd.nb;BI.f=new Float32Array(N*6);BI.o=new Uint32Array(N+1);BI.e=new Uint8Array(N);let rp=new Int32Array(hd.nb*13),rn=0;
 for(let ci=0;ci<hd.nx*hd.nz;ci++){const cx=hd.box.x0+(ci%hd.nx+.5)*hd.ch,cz=hd.box.z0+(Math.floor(ci/hd.nx)+.5)*hd.ch,ox=Math.round(cx*Q),oz=Math.round(cz*Q);let lx=ox,lz=oz;const n=rd.uv();if(!n)continue;
  const P=[],AC=[],AI=[],IX=[],cut=[0];let vn=0,top=0;const maxN=PHONE?Math.ceil(n*.5):n;
  for(let i=0;i<n;i++,bi++){const fl=rd.u8(),k=fl&7,sh=fl>>6,hh=rd.uv(),h=Math.floor(hh/2)*2,est=hh&1,lo=(fl&32)?rd.uv()*2:0,rh=sh?rd.uv()*2:0;let c=PAL[k][Math.floor(rnd(bi)*PAL[k].length)],jit=.93+rnd(bi+999999)*.12;if(fl&8){c=[rd.u8(),rd.u8(),rd.u8()];jit=1}
   const nr=(fl&16)?rd.uv():1,F=[],hi=[];let px,pz,first=true,x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;const st=[];
   for(let r=0;r<nr;r++){const m=rd.uv();st.push(F.length/2);if(r)hi.push(F.length/2);for(let j=0;j<m;j++){let x,z;if(first){x=lx+rd.sv();z=lz+rd.sv();lx=x;lz=z;first=false}else{x=px+rd.sv();z=pz+rd.sv()}px=x;pz=z;F.push(x-ox,z-oz);if(x<x0)x0=x;if(x>x1)x1=x;if(z<z0)z0=z;if(z>z1)z1=z}}st.push(F.length/2);
   const nv=F.length/2;{const b=bi*6;BI.f[b]=x0/Q;BI.f[b+1]=x1/Q;BI.f[b+2]=z0/Q;BI.f[b+3]=z1/Q;BI.f[b+4]=lo/4;BI.f[b+5]=h/4;BI.e[bi]=est;BI.o[bi]=rn;const m=st[1];if(rn+m*2>rp.length){const q=new Int32Array(rp.length*1.5|0);q.set(rp);rp=q}for(let j=0;j<m*2;j++)rp[rn++]=F[j]+(j&1?oz:ox)}
   if(h/4>=100&&!sh)LAMP.push((x0+x1)/2/Q,h/4+3,(z0+z1)/2/Q);
   if(i>=maxN&&h<120)continue;top=Math.max(top,h/4);
   const seed=Math.floor(rnd(bi+5)*255),cr=Math.min(255,c[0]*jit),cg=Math.min(255,c[1]*jit),cb=Math.min(255,c[2]*jit),hc=Math.min(255,h/8);
   const lev=[[lo,1]];if(!sh)lev.push([h,1]);else{if(h-rh>lo)lev.push([h-rh,1]);if(sh===1)lev.push([h,.02]);else if(sh===2)for(let q=1;q<=5;q++)lev.push([h-rh+rh*Math.sin(q*Math.PI/10),Math.max(.02,Math.cos(q*Math.PI/10))]);else lev.push([h,.35])}
   let mx=0,mz=0;if(sh){for(let j=0;j<nv;j++){mx+=F[j*2];mz+=F[j*2+1]}mx/=nv;mz/=nv}
   const base=vn;for(const[y,s]of lev)for(let j=0;j<nv;j++){P.push(s===1?F[j*2]:mx+(F[j*2]-mx)*s,y,s===1?F[j*2+1]:mz+(F[j*2+1]-mz)*s,0);AC.push(cr,cg,cb,k);AI.push(seed,hc,0,0);vn++}
   for(let q=0;q<lev.length-1;q++){const A=base+q*nv,B=A+nv;for(let r=0;r<nr;r++)for(let j=st[r];j<st[r+1];j++){const j2=j+1<st[r+1]?j+1:st[r];IX.push(A+j,B+j,B+j2,A+j,B+j2,A+j2)}}
   const T=base+(lev.length-1)*nv;if(nv===4&&nr===1&&((F[2]-F[0])*(F[5]-F[1])-(F[4]-F[0])*(F[3]-F[1]))>0&&((F[4]-F[0])*(F[7]-F[1])-(F[6]-F[0])*(F[5]-F[1]))>0)IX.push(T,T+2,T+1,T,T+3,T+2);
   else{const t=earcut(F,hi);for(let q=0;q<t.length;q+=3){const a=t[q],b=t[q+1],d=t[q+2],s=(F[b*2]-F[a*2])*(F[d*2+1]-F[a*2+1])-(F[d*2]-F[a*2])*(F[b*2+1]-F[a*2+1]);s>0?IX.push(T+a,T+d,T+b):IX.push(T+a,T+b,T+d)}}
   if((i&63)===63)cut.push(IX.length)}
  cut.push(IX.length);const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(new Int16Array(P),4));g.setAttribute('aC',new THREE.BufferAttribute(new Uint8Array(AC),4,true));g.setAttribute('aI',new THREE.BufferAttribute(new Uint8Array(AI),4,true));g.setIndex(new THREE.BufferAttribute(vn>65535?new Uint32Array(IX):new Uint16Array(IX),1));
  g.boundingSphere=new THREE.Sphere(new THREE.Vector3(0,top*2,0),Math.hypot(hd.ch*.75,top/2)*4);g.boundingBox=new THREE.Box3(new THREE.Vector3(-3000,0,-3000),new THREE.Vector3(3000,top*4,3000));
  const m=new THREE.Mesh(g,bMat);m.position.set(ox/Q,0,oz/Q);m.scale.setScalar(.25);m.castShadow=m.receiveShadow=true;m.matrixAutoUpdate=false;m.updateMatrix();scene.add(m);chunks.push({m,x:cx,z:cz,cut,tot:IX.length});
  if(ci%6===0)await load(28+ci/(hd.nx*hd.nz)*52,`建物を建てています　${bi.toLocaleString()} / ${N.toLocaleString()} 棟`)}
 BI.o[N]=rn;RINGS=rp.subarray(0,rn);NB=bi}

// ===== 道路・線路 =====
const RA=geo.rainbow;const segD=(x,z)=>{const[ax,az]=RA.a,[bx,bz]=RA.b,dx=bx-ax,dz=bz-az,t=clamp(((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz),0,1);return Math.hypot(x-ax-dx*t,z-az-dz*t)};
const HR=(c,lv,x,z,rail)=>{let h=rail?(c===2?11:c===5?13:6.5):c<2?(lv?6+lv*4.5:0):lv>=2?7:0;if((rail?c===5:(lv&&(c<2||lv>=2)))){const d=segD(x,z);if(d<1000&&x>-900)h=Math.max(h,50*(1-sst(60,1000,d))-(rail||c>1?7:0))}return h};
function lines(rd,rail){const n=rd.uv(),L=[];for(let i=0;i<n;i++){const c=rd.u8(),lv=rd.u8(),f=rd.u8(),m=rd.uv(),p=[];let x=0,z=0;for(let j=0;j<m;j++){x+=rd.sv();z+=rd.sv();p.push([x/2,z/2])}L.push({c,lv,lanes:f&7,ow:!!(f&8),p})}
 const E=new Map(),k=p=>Math.round(p[0])+','+Math.round(p[1]);for(const l of L){l.d=[0];for(let i=1;i<l.p.length;i++)l.d.push(l.d[i-1]+Math.hypot(l.p[i][0]-l.p[i-1][0],l.p[i][1]-l.p[i-1][1]));l.len=l.d.at(-1);
   // 高さがなめらかに変わるよう、長い直線は細かく分ける
   const up=rail||l.c<2||l.lv>=2;if(up){const q=[l.p[0]];for(let i=1;i<l.p.length;i++){const s=l.d[i]-l.d[i-1],a=Math.ceil(s/45);for(let j=1;j<=a;j++)q.push([mix(l.p[i-1][0],l.p[i][0],j/a),mix(l.p[i-1][1],l.p[i][1],j/a)])}l.p=q;l.d=[0];for(let i=1;i<q.length;i++)l.d.push(l.d[i-1]+Math.hypot(q[i][0]-q[i-1][0],q[i][1]-q[i-1][1]))}
   l.h=l.p.map(p=>HR(l.c,l.lv,p[0],p[1],rail));if(up)for(const e of[0,l.p.length-1]){const q=k(l.p[e]);const o=E.get(q)||[0,0];o[0]+=l.h[e];o[1]++;E.set(q,o)}}
 for(const l of L){if(!(rail||l.c<2||l.lv>=2))continue;const a=E.get(k(l.p[0])),b=E.get(k(l.p.at(-1))),da=a[0]/a[1]-l.h[0],db=b[0]/b[1]-l.h.at(-1),r=Math.max(20,Math.min(140,l.len/2));l.h=l.h.map((h,i)=>h+da*(1-sst(0,r,l.d[i]))+db*(1-sst(0,r,l.len-l.d[i])))}
 return L}
function ribbon(L,wOf,colOf,lift){const P=[],CL=[],IX=[];for(const l of L){const w=wOf(l)/2,c=colOf(l),b=P.length/3,n=l.p.length;for(let i=0;i<n;i++){const a=l.p[Math.max(0,i-1)],e=l.p[Math.min(n-1,i+1)];let dx=e[0]-a[0],dz=e[1]-a[1],s=Math.hypot(dx,dz)||1;dx/=s;dz/=s;const[x,z]=l.p[i],h=l.h[i]*(lift?1:0),px=-dz*w,pz=dx*w;
   if(lift){for(const[sx,y]of[[1,-1.8],[1,.9],[1,.9],[-1,.9],[-1,.9],[-1,-1.8]])P.push(x+px*sx,Math.max(0,h+y-.9),z+pz*sx);const g=c.map(v=>v*1.5);CL.push(...g,...g,...c,...c,...g,...g)}else{P.push(x+px,0,z+pz,x-px,0,z-pz);CL.push(...c,...c)}}
  const s=lift?6:2;for(let i=0;i<n-1;i++){const o=b+i*s;for(let j=0;j<s-1;j+=2)lift?IX.push(o+j,o+j+1,o+j+s,o+j+1,o+j+s+1,o+j+s):IX.push(o+j,o+j+s,o+j+1,o+j+1,o+j+s,o+j+s+1)}}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('color',new THREE.Float32BufferAttribute(CL,3));if(!lift){const nn=new Float32Array(P.length);for(let i=1;i<nn.length;i+=3)nn[i]=1;g.setAttribute('normal',new THREE.BufferAttribute(nn,3))}g.setIndex(IX);return g}
const at=(l,s)=>{let a=0,b=l.d.length-1;while(b-a>1){const m=a+b>>1;l.d[m]<=s?a=m:b=m}const k=clamp((s-l.d[a])/((l.d[b]-l.d[a])||1),0,1);return[mix(l.p[a][0],l.p[b][0],k),mix(l.h[a],l.h[b],k),mix(l.p[a][1],l.p[b][1],k),l.p[b][0]-l.p[a][0],l.p[b][1]-l.p[a][1]]};
let cars,trains=[],tMesh,anim=true;
function traffic(L){const S=[];let tot=0;const use=L.filter(l=>l.len>60&&l.c<=3);for(const l of use){l.w=l.len*(l.c===0?2.2:l.c===2?1.5:.8);tot+=l.w}const N=PHONE?4500:11000;let id=0;for(const l of use){const n=l.w/tot*N;for(let i=0;i<Math.floor(n+rnd(id*7+3));i++)S.push({l,s:rnd(id++)*l.len,v:(l.c===0?19:11)*(.8+rnd(id)*.4),r:l.ow?1:rnd(id*3)>.5?1:-1,o:1.8+3.2*Math.floor(rnd(id*5)*Math.max(1,l.ow?l.lanes:l.lanes/2)),tone:rnd(id*11)})}
 const g=new THREE.BufferGeometry(),p=new Float32Array(S.length*3),d=new Float32Array(S.length*3);g.setAttribute('position',new THREE.BufferAttribute(p,3));g.setAttribute('dir',new THREE.BufferAttribute(d,3));
 const m=new THREE.Points(g,new THREE.ShaderMaterial({uniforms:{...U,px:{value:900}},transparent:true,depthWrite:false,
  vertexShader:'attribute vec3 dir;uniform float px,night;varying vec3 c;varying float a;void main(){vec4 v=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*v;float D=-v.z;float s=mix(4.2,7.,night)*px/D;gl_PointSize=clamp(s,mix(.8,1.6,night),26.);float f=dot(normalize(vec2(dir.x,dir.z)),normalize(cameraPosition.xz-position.xz));vec3 day=dir.y<.45?vec3(.85):dir.y<.7?vec3(.06):dir.y<.85?vec3(.32,.34,.37):dir.y<.93?vec3(.45,.05,.04):vec3(.05,.10,.30);c=mix(day,f>0.?vec3(1.,.90,.72)*1.7:vec3(1.,.09,.04)*1.3,night);a=clamp(s/1.6,.15,1.)*exp(-pow(D*.00009,2.));}',
  fragmentShader:'varying vec3 c;varying float a;uniform float night;void main(){float r=length(gl_PointCoord-.5)*2.;float k=mix(step(r,.85),exp(-r*r*4.)*(1.-smoothstep(.8,1.,r)),night);if(k<.02)discard;gl_FragColor=vec4(c,a*k);\n#include <colorspace_fragment>\n}'}));m.frustumCulled=false;m.renderOrder=5;scene.add(m);cars={S,p,d,m};moveCars(0)}
function moveCars(dt){const{S,p,d,m}=cars;for(let i=0;i<S.length;i++){const c=S[i];c.s+=c.v*c.r*dt;if(c.s>c.l.len)c.s-=c.l.len;else if(c.s<0)c.s+=c.l.len;const q=at(c.l,c.s),L=Math.hypot(q[3],q[4])||1,ux=q[3]/L*c.r,uz=q[4]/L*c.r,o=c.l.ow?c.o-c.l.lanes*1.6-.2:-c.o;const j=i*3;p[j]=q[0]-uz*o;p[j+1]=q[1]+1.4;p[j+2]=q[2]+ux*o;d[j]=ux;d[j+1]=c.tone;d[j+2]=uz}m.geometry.attributes.position.needsUpdate=m.geometry.attributes.dir.needsUpdate=true}
const TC=['#d8dcdf','#7fb83a','#f4f6f8','#ee7a2b','#3fa9d8','#e6e9ea'];
function rails(L){let n=0;const use=L.filter(l=>l.len>900).sort((a,b)=>b.len-a.len).slice(0,90);use.forEach((l,i)=>{const cars=l.c===2?14:l.c===5?6:10,k=Math.max(1,Math.min(5,Math.round(l.len/(l.c===1?2300:2600))));for(let j=0;j<k;j++){trains.push({l,s:(j+rnd(i*9+j)*.5)/k*l.len,v:(l.c===2?34:17)*(rnd(i)>.5?1:-1),n:cars,at:n});n+=cars}});
 tMesh=new THREE.InstancedMesh(new THREE.BoxGeometry(2.9,3.5,19),glow(new THREE.MeshLambertMaterial({}),'1.,.85,.55','.55'),n);tMesh.castShadow=false;tMesh.frustumCulled=false;for(const t of trains)for(let i=0;i<t.n;i++)tMesh.setColorAt(t.at+i,C(TC[t.l.c]));scene.add(tMesh);moveTrains(0)}
const O=new THREE.Object3D();function moveTrains(dt){for(const t of trains){t.s+=t.v*dt;const L=t.n*20;if(t.s>t.l.len+L)t.s=-L;if(t.s<-L)t.s=t.l.len+L;for(let i=0;i<t.n;i++){const s=t.s+(i-t.n/2)*20;if(s<8||s>t.l.len-8){O.position.set(0,-500,0);O.rotation.y=0}else{const q=at(t.l,s);O.position.set(q[0],q[1]+1.9,q[2]);O.rotation.y=Math.atan2(q[3],q[4])}O.updateMatrix();tMesh.setMatrixAt(t.at+i,O.matrix)}}tMesh.instanceMatrix.needsUpdate=true}

// ===== 組み立て =====
let landmarks,redLamps;
async function main(){setHour(hour);await load(4,'地図をひらいています');const buf=await unpack();const dv=new DataView(buf.buffer),hl=dv.getUint32(0,true),hd=JSON.parse(new TextDecoder().decode(buf.subarray(4,4+hl)));BI.names=hd.names;let o=4+hl;const bO=o;o+=hd.b;
 await load(18,'海と川をひいています');const un=(len,bytes,xy)=>{const r=new Rd(buf,o),a=xy?new Float32Array(len):new Uint32Array(len);let l=0;for(let i=0;i<len;i++){if(xy)a[i]=r.sv()+(i>1?a[i-2]:0);else a[i]=l=l+r.sv()}o+=bytes;if(xy)for(let i=0;i<len;i++)a[i]/=2;return a};
 const LY={};for(const k in hd.layers){const[a,b,c,d]=hd.layers[k];LY[k]=[un(a,b,true),un(c,d,false)]}
 const land=()=>glow(flatMat('#b3aea3'),'1.,.62,.34','.030'),B=hd.box;const G=70000;flat([-G,-G,G,-G,G,G,-G,G],[0,1,2,0,2,3],glow(flatMat('#8d8c86'),'1.,.62,.34','.05'));
 const bay=[[139.755,35.61],[139.80,35.55],[139.78,35.50],[139.66,35.45],[139.67,35.38],[139.70,35.30],[139.76,35.22],[139.82,35.32],[139.90,35.40],[140.06,35.53],[140.10,35.60],[139.98,35.67],[139.90,35.63],[139.86,35.64],[139.82,35.65]].flatMap(p=>geo(...p));flat(bay,earcut(bay),waterMat);
 flat([B.x0,B.z0,B.x1,B.z0,B.x1,B.z1,B.x0,B.z1],[0,1,2,0,2,3],land());flat(...LY.sea,waterMat);flat(...LY.island,land());flat(...LY.green,flatMat('#7f9660'));flat(...LY.pitch,flatMat('#a9a06f'));flat(...LY.water,waterMat);
 const tr=un(hd.trees[0],hd.trees[1],true);
 await load(24,'道路と線路をしいています');const rd=new Rd(buf,o),RL=lines(rd,false),TL=lines(rd,true);
 const rw=l=>l.lanes*3.3+(l.c<2?2:4),low=RL.filter(l=>l.h.every(h=>h<.5)),high=RL.filter(l=>!l.h.every(h=>h<.5));
 const col=l=>l.c<2?[.17,.175,.185]:l.c<4?[.21,.21,.215]:[.26,.26,.255];
 const roadGlow=(m,k)=>{m.onBeforeCompile=s=>{s.uniforms.night=U.night;s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform float night;').replace('#include <emissivemap_fragment>',`totalEmissiveRadiance+=vec3(1.,.56,.22)*night*${k};`)};m.customProgramCacheKey=()=>'r'+k;return m};
 low.sort((a,b)=>b.c-a.c);{const m=new THREE.Mesh(ribbon(low,rw,col,false),roadGlow(flatMat('#ffffff',{vertexColors:true}),'.17'));m.renderOrder=order++;m.receiveShadow=true;scene.add(m)}
 {const m=new THREE.Mesh(ribbon(high,rw,col,true),roadGlow(new THREE.MeshLambertMaterial({vertexColors:true,flatShading:true,side:THREE.DoubleSide}),'.24'));m.castShadow=m.receiveShadow=true;scene.add(m)}
 {const m=new THREE.Mesh(ribbon(TL,l=>l.c===2?6:4.4,()=>[.21,.19,.17],true),new THREE.MeshLambertMaterial({vertexColors:true,flatShading:true,side:THREE.DoubleSide}));m.castShadow=m.receiveShadow=true;scene.add(m)}
 {const q=[];for(const l of[...high.filter(l=>l.c<2),...TL.filter(l=>l.c===2||l.c===5)])for(let s=20;s<l.len;s+=l.c<2?42:30){const a=at(l,s);if(a[1]>5&&a[1]<30)q.push(a)}const m=new THREE.InstancedMesh(new THREE.BoxGeometry(2.4,1,2.4),new THREE.MeshLambertMaterial({color:'#a9a8a3'}),q.length);q.forEach((a,i)=>{O.position.set(a[0],a[1]/2-1,a[2]);O.scale.set(1,a[1]-2,1);O.rotation.y=Math.atan2(a[3],a[4]);O.updateMatrix();m.setMatrixAt(i,O.matrix)});O.scale.setScalar(1);scene.add(m)}
 await buildings(new Rd(buf,bO),hd);
 await load(82,'木を植えています');{const st=PHONE?3:1,n=Math.floor(tr.length/2/st),g=new THREE.IcosahedronGeometry(1,0),m=new THREE.InstancedMesh(g,new THREE.MeshLambertMaterial({flatShading:true}),n),q=['#55713c','#48642f','#64803f','#3f5a34','#6f8447'].map(C);for(let i=0;i<n;i++){const j=i*st*2,r=(3.6+rnd(i)*3)*(PHONE?1.35:1);O.position.set(tr[j],r*1.05,tr[j+1]);O.scale.set(r,r*1.25,r);O.rotation.y=rnd(i+7)*6;O.updateMatrix();m.setMatrixAt(i,O.matrix);m.setColorAt(i,q[Math.floor(rnd(i+3)*5)])}O.scale.setScalar(1);O.rotation.y=0;m.castShadow=!PHONE;m.receiveShadow=true;m.frustumCulled=false;scene.add(m)}
 await load(90,'東京タワーを組み立てています');landmarks=makeLandmarks(U);scene.add(landmarks);
 traffic(RL);rails(TL);{const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([...LAMP,...landmarks.userData.lamps],3));redLamps=new THREE.Points(g,new THREE.ShaderMaterial({uniforms:{...U,px:cars.m.material.uniforms.px},transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,vertexShader:'uniform float px,time;varying float a;void main(){vec4 v=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*v;gl_PointSize=clamp(11.*px/-v.z,3.,22.);a=(.35+.65*pow(.5+.5*sin(time*2.1+position.x*.02),2.))*exp(-pow(v.z*.00009,2.));}',fragmentShader:'uniform float night;varying float a;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(vec3(1.,.08,.05)*exp(-r*r*3.5)*(1.-smoothstep(.7,1.,r))*a*night*1.6,1.);}'}));redLamps.frustumCulled=false;redLamps.renderOrder=6;scene.add(redLamps)}
 ui(hd);await load(97,'影をおとしています');resize();home(true);R.compile(scene,cam);frame(performance.now());await load(100,'');$('#load').classList.add('done');setTimeout(()=>$('#load').remove(),900);ready=true;window.__tokyo={cam,ctl,setHour,R,chunks,pick,go:(i)=>go(PLACES[i],true),frame:()=>frame(performance.now()),PLACES}}

// ===== 動き =====
let ready=false,fly=null,tour=null,last=0,lastS=[0,0,0],acc=0,cnt=0,idle=0;
const V3=THREE.Vector3;
function pose(p){const[x,z]=geo(p.lon,p.lat),t=new V3(x,p.y||0,z),a=p.az*Math.PI/180,e=p.el*Math.PI/180,d=p.d*(innerWidth<innerHeight?1.35:1);return{t,c:new V3(x+Math.sin(a)*Math.cos(e)*d,t.y+Math.sin(e)*d,z+Math.cos(a)*Math.cos(e)*d)}}
function go(p,now){const q=pose(p);if(now||CALM){ctl.target.copy(q.t);cam.position.copy(q.c);ctl.update();fly=null;return}const D=ctl.target.distanceTo(q.t);fly={s:performance.now(),T:clamp(1500+D*.28,1600,4200),t0:ctl.target.clone(),o0:cam.position.clone().sub(ctl.target),t1:q.t,o1:q.c.clone().sub(q.t),up:Math.min(D*.22,1500)}}
const HOME={lon:139.7452,lat:35.6588,y:150,az:106,el:10,d:2000};const home=n=>{pick(null);mark(null);go(HOME,n)};
function resize(){const w=innerWidth,h=innerHeight;R.setSize(w,h,false);cam.aspect=w/h;cam.fov=w<h?54:42;cam.updateProjectionMatrix();if(cars)cars.m.material.uniforms.px.value=h*PR/(2*Math.tan(cam.fov*Math.PI/360))}
addEventListener('resize',resize);
function shadows(){const d=cam.position.distanceTo(ctl.target),S=clamp(d*.85,700,5200),t=ctl.target;if(!shadowDirty&&Math.hypot(t.x-lastS[0],t.z-lastS[1])<S*.12&&Math.abs(S-lastS[2])<S*.15)return;lastS=[t.x,t.z,S];shadowDirty=false;
 // 影を計算する範囲は、見ている先を中心に
 const f=new V3().subVectors(t,cam.position).setY(0).normalize().multiplyScalar(S*.25);sun.target.position.set(t.x+f.x,0,t.z+f.z);sun.position.copy(sun.target.position).addScaledVector(U.sunDir.value,9000);const c=sun.shadow.camera;c.left=c.bottom=-S;c.right=c.top=S;c.near=1000;c.far=17000;c.updateProjectionMatrix();sun.shadow.normalBias=S/900;sun.target.updateMatrixWorld();R.shadowMap.needsUpdate=true}
function lod(){const p=cam.position,q=PHONE?2200:4200;for(const c of chunks){const d=Math.hypot(p.x-c.x,p.y,p.z-c.z),k=clamp(q/Math.max(d-900,1),.14,1),i=Math.ceil(k*(c.cut.length-1));c.m.geometry.setDrawRange(0,k>=1?Infinity:c.cut[i])}}
function frame(now){const dt=Math.min(.05,(now-last)/1000||0);last=now;
 if(fly){let k=(now-fly.s)/fly.T;if(k>=1){k=1}const e=k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2;const a=new THREE.Spherical().setFromVector3(fly.o0),b=new THREE.Spherical().setFromVector3(fly.o1);let dth=b.theta-a.theta;dth=Math.atan2(Math.sin(dth),Math.cos(dth));const s=new THREE.Spherical(mix(a.radius,b.radius,e)+Math.sin(Math.PI*e)*fly.up,mix(a.phi,b.phi,e),a.theta+dth*e);ctl.target.lerpVectors(fly.t0,fly.t1,e);cam.position.setFromSpherical(s).add(ctl.target);if(k===1)fly=null}
 else if(tour){const o=cam.position.clone().sub(ctl.target).applyAxisAngle(new V3(0,1,0),dt*.07);cam.position.copy(ctl.target).add(o);if(now>tour.next){tour.i=(tour.i+1)%PLACES.length;visit(tour.i);tour.next=now+11500}}
 const t=ctl.target,B=6700;const ox=t.x,oz=t.z;t.x=clamp(t.x,-B,B);t.z=clamp(t.z,-B,B);cam.position.x+=t.x-ox;cam.position.z+=t.z-oz;ctl.update();if(cam.position.y<12)cam.position.y=12;
 const hgt=cam.position.y;cam.near=clamp(cam.position.distanceTo(t)*.02,2,80);cam.updateProjectionMatrix();scene.fog.density=U.fogD.value=mix(.00012,.000032,sst(500,7000,hgt));
 if(clockRun)setHour(hour+dt*.45);if(anim){U.time.value+=dt;if(cars){moveCars(dt);moveTrains(dt)}}
 lod();shadows();R.render(scene,cam);labels();$('#needle').style.transform=`rotate(${ctl.getAzimuthalAngle()}rad)`;
 // 動きが重い機械では、画面の細かさを少し下げる
 if(ready&&!document.hidden){acc+=dt;if(++cnt===90){const f=cnt/acc;if(f<26&&PR>1){PR=Math.max(1,PR-.25);R.setPixelRatio(PR);resize()}acc=cnt=0}}}
let raf;const loop=n=>{raf=requestAnimationFrame(loop);if(ready)frame(n)};raf=requestAnimationFrame(loop);

// ===== 画面の部品 =====
let clockRun=false,showL=true,cur=null;const LB=[];const pv=new V3();
function labels(){const w=innerWidth,h=innerHeight,used=[];for(const l of LB){pv.copy(l.p).project(cam);const d=cam.position.distanceTo(l.p),x=(pv.x+1)/2*w,y=(1-pv.y)/2*h;let on=showL&&pv.z<1&&x>0&&x<w-l.w/2&&y>30&&y<h-60&&x>(w>760?264+l.w/2:l.w/2)&&d<(l.i===cur?1e9:7500);if(on&&l.i!==cur)for(const u of used)if(Math.abs(u[0]-x)<(u[2]+l.w)/2+6&&Math.abs(u[1]-y)<26){on=false;break}if(on){used.push([x,y,l.w]);l.e.style.transform=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`}if(on!==l.on){l.on=on;l.e.classList.toggle('on',on)}}}
function mark(i){cur=i;document.querySelectorAll('#places button').forEach((b,j)=>{const a=j===i;b.setAttribute('aria-current',a);if(a)b.scrollIntoView({block:'nearest',inline:'center',behavior:CALM?'auto':'smooth'})});LB.forEach(l=>l.e.classList.toggle('sel',l.i===i))}
function visit(i){pick(null);mark(i);go(PLACES[i])}
const press=(b,v)=>b.setAttribute('aria-pressed',v);
function stopTour(){if(tour){tour=null;press($('#tour'),false)}}
function ui(hd){PLACES.forEach((p,i)=>{const b=document.createElement('button');b.type='button';b.innerHTML=`<span>${p.n}</span>`+(p.h?`<small>${p.h}<i>m</i></small>`:'');b.onclick=()=>{stopTour();visit(i)};$('#places').append(b);const e=document.createElement('div');e.className='lb';e.innerHTML=`<b>${p.n}</b>`;$('#labels').append(e);const[x,z]=geo(p.lon,p.lat);LB.push({e,i,p:new V3(x,(p.h||p.lh||40)+14,z),w:p.n.length*12+16,on:false})});LB.sort((a,b)=>(PLACES[b.i].pr||0)-(PLACES[a.i].pr||0));
 $('#time').oninput=e=>{clockRun=false;press($('#run'),false);setHour(+e.target.value)};$('#run').onclick=()=>{clockRun=!clockRun;press($('#run'),clockRun)};
 $('#tour').onclick=()=>{if(tour)return stopTour();tour={i:cur==null?0:cur,next:performance.now()+11500};visit(tour.i);press($('#tour'),true)};
 $('#home').onclick=()=>{stopTour();home()};$('#north').onclick=()=>{const o=new THREE.Spherical().setFromVector3(cam.position.clone().sub(ctl.target));o.theta=0;fly={s:performance.now(),T:CALM?1:700,t0:ctl.target.clone(),o0:cam.position.clone().sub(ctl.target),t1:ctl.target.clone(),o1:new V3().setFromSpherical(o),up:0}};
 $('#names').onclick=()=>{showL=!showL;press($('#names'),showL)};$('#move').onclick=()=>{anim=!anim;press($('#move'),anim)};
 const z=k=>{stopTour();const o=cam.position.clone().sub(ctl.target),o1=o.clone().setLength(clamp(o.length()*k,ctl.minDistance,ctl.maxDistance));fly={s:performance.now(),T:CALM?1:350,t0:ctl.target.clone(),o0:o,t1:ctl.target.clone(),o1,up:0}};$('#zin').onclick=()=>z(.6);$('#zout').onclick=()=>z(1.65);
 $('#cardx').onclick=()=>pick(null);$('#info').onclick=()=>$('#about').showModal();$('#aboutx').onclick=()=>$('#about').close();$('#about').onclick=e=>{if(e.target===$('#about'))$('#about').close()};$('#cnt').textContent=hd.nb.toLocaleString();$('#cntk').textContent=hd.nk.toLocaleString();
 if(CALM){anim=false;press($('#move'),false)}
 let dn=null;const cv=$('#c');cv.addEventListener('pointerdown',e=>{stopTour();fly=null;dn=dn?{m:1}:{x:e.clientX,y:e.clientY,t:performance.now(),b:e.button}});cv.addEventListener('wheel',()=>{stopTour();fly=null},{passive:true});cv.addEventListener('pointercancel',()=>dn=null);
 cv.addEventListener('pointerup',e=>{if(dn&&!dn.m&&dn.b===0&&Math.hypot(e.clientX-dn.x,e.clientY-dn.y)<6&&performance.now()-dn.t<450)tap(e.clientX,e.clientY);dn=null})}
// 建物を押したら、名前と高さを出す
const ray=new THREE.Raycaster();let hl;
function tap(x,y){ray.setFromCamera(new THREE.Vector2(x/innerWidth*2-1,1-y/innerHeight*2),cam);const o=ray.ray.origin,d=ray.ray.direction,f=BI.f;let best=1e9,bi=-1;
 for(let i=0;i<NB;i++){const b=i*6;let a=(f[b]-o.x)/d.x,c=(f[b+1]-o.x)/d.x;let t0=Math.min(a,c),t1=Math.max(a,c);a=(f[b+2]-o.z)/d.z;c=(f[b+3]-o.z)/d.z;t0=Math.max(t0,Math.min(a,c));t1=Math.min(t1,Math.max(a,c));a=(f[b+4]-o.y)/d.y;c=(f[b+5]-o.y)/d.y;t0=Math.max(t0,Math.min(a,c),0);t1=Math.min(t1,Math.max(a,c));if(t0>t1||t0>=best)continue;
  const s=BI.o[i],n=(BI.o[i+1]-s)/2,P=j=>[RINGS[s+j*2]/4,RINGS[s+j*2+1]/4];let hit=1e9;
  const inn=(px,pz)=>{let c=false;for(let q=0,r=n-1;q<n;r=q++){const A=P(q),B=P(r);if((A[1]>pz)!==(B[1]>pz)&&px<(B[0]-A[0])*(pz-A[1])/(B[1]-A[1])+A[0])c=!c}return c};
  if(d.y<0){const t=(f[b+5]-o.y)/d.y;if(t>0&&inn(o.x+d.x*t,o.z+d.z*t))hit=t}
  for(let q=0,r=n-1;q<n;r=q++){const A=P(r),B=P(q),ex=B[0]-A[0],ez=B[1]-A[1],D=d.x*ez-d.z*ex;if(Math.abs(D)<1e-9)continue;const t=((A[0]-o.x)*ez-(A[1]-o.z)*ex)/D,u=((A[0]-o.x)*d.z-(A[1]-o.z)*d.x)/D;if(u<0||u>1||t<0||t>=hit)continue;const yy=o.y+d.y*t;if(yy>=f[b+4]&&yy<=f[b+5])hit=t}
  if(hit<best){best=hit;bi=i}}
 const lm=landmarks.userData.hit(ray,best);if(lm)return pick(lm);pick(bi<0?null:bi)}
function pick(i){if(hl){scene.remove(hl);hl.geometry.dispose();hl=null}const c=$('#card');if(i==null){c.hidden=true;return}
 if(typeof i==='object'){c.hidden=false;$('#cn').textContent=i.n;$('#ch').textContent=i.h;$('#ce').textContent='実際の高さ';return}
 const b=i*6,s=BI.o[i],n=(BI.o[i+1]-s)/2,sh=new THREE.Shape();for(let j=0;j<n;j++)sh[j?'lineTo':'moveTo'](RINGS[s+j*2]/4,-RINGS[s+j*2+1]/4);const lo=BI.f[b+4],h=BI.f[b+5];const g=new THREE.ExtrudeGeometry(sh,{depth:h-lo+.8,bevelEnabled:false});g.rotateX(-Math.PI/2);g.translate(0,lo,0);const mx=(BI.f[b]+BI.f[b+1])/2,mz=(BI.f[b+2]+BI.f[b+3])/2;g.translate(-mx,0,-mz);
 hl=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color:'#ff5a36',transparent:true,opacity:.62,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));hl.position.set(mx,0,mz);hl.scale.set(1.012,1,1.012);hl.renderOrder=4;scene.add(hl);
 c.hidden=false;$('#cn').textContent=BI.names[i]||'名前の登録がない建物';$('#ch').textContent=Math.round(h);$('#ce').textContent=BI.e[i]?'高さは推定（広さと周りの建物から）':'地図に登録された高さ・階数から'}
main().catch(e=>{console.error(e);$('#loadmsg').textContent='読み込みに失敗しました。ページを開き直してください。（'+e.message+'）'});
