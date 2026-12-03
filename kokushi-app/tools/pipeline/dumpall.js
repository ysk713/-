const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('http://localhost:8765/index.html');await p.waitForTimeout(3000);
const r=await p.evaluate(()=>{const out=[];
 for(const sub of SUBJECTS){if(!RAPLYR[sub])continue;const si=SUBJECTS.indexOf(sub);
  RAPLYR[sub].c.forEach((c,ci)=>c.forEach((x,li)=>out.push({id:`P${si}_${ci}_${li}`,t:x[0],y:x[1],a:x[2],b:x[3]})));
  RAPLYR[sub].h.forEach((x,li)=>out.push({id:`P${si}_h_${li}`,t:x[0],y:x[1],a:x[2],b:x[3]}));}
 for(const sub of Object.keys(RAPGEN)){RAPGEN[sub].forEach((g,k)=>{const base=sub==="_hot"?`M${k}`:`G${g[0][4]}`;g.forEach((x,li)=>out.push({id:`${base}_${li+(g[0][5]!=null?g[0][5]:(g.length>2?4:0))}`,t:x[0],y:x[1],a:x[2],b:x[3]}))})}
 return out});
require('fs').writeFileSync(process.argv[2],JSON.stringify(r,null,0));console.log(r.length);await b.close()})();
