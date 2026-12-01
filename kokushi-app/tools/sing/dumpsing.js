const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('http://localhost:8765/index.html');await p.waitForTimeout(3000);
const r=await p.evaluate(()=>{const out=[];
 for(const sub of SUBJECTS){if(!RAPLYR[sub])continue;const si=SUBJECTS.indexOf(sub);
  RAPLYR[sub].c.forEach((c,ci)=>c.forEach((x,li)=>out.push({id:`sP${si}_${ci}_${li}`,a:x[2],b:x[3],ch:0})));
  RAPLYR[sub].h.forEach((x,li)=>out.push({id:`sP${si}_h_${li}`,a:x[2],b:x[3],ch:1}));}
 for(const sub of Object.keys(RAPGEN)){RAPGEN[sub].forEach((g,k)=>{const base=sub==="_hot"?`M${k}`:`G${g[0][4]}`;g.forEach((x,li)=>out.push({id:`s${base}_${li}`,a:x[2],b:x[3],ch:0}))})}
 return out});
require('fs').writeFileSync(process.argv[2],JSON.stringify(r));console.log(r.length,JSON.stringify(r.slice(0,2)));await b.close()})();
