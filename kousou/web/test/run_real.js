// node web/test/run_real.js <port> <フォルダ> — フォルダ/batch.pdf（実際の束）をWeb版で読み、人ごとの分け方・読み取り・判定を表示する。結果は フォルダ/result.json（実データなのでリポジトリに入れない）
const { chromium } = require("playwright"); const fs = require("fs"), path = require("path");
(async () => {
  const [port, dir] = process.argv.slice(2); const t0 = Date.now();
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1500, height: 1000 } });
  await p.addInitScript(() => { window.__kousouNoAutoSplit = true; });
  await p.goto(`http://127.0.0.1:${port}/kousou/index.html`);
  await p.setInputFiles("#fileIn", path.join(dir, "batch.pdf"));
  await p.waitForFunction(() => /読込完了/.test(document.querySelector("#status").textContent), null, { timeout: 120000 });
  await p.evaluate(() => window.__kousou.splitByName());
  const res = await p.evaluate(async () => { const { S, groups, ocrCase, reviewAll } = window.__kousou; const G = groups(); for (const g of G) await ocrCase(g.key);
    const cases = reviewAll().cases;
    return { pages: S.pages.map((x, i) => `p${i + 1} ${x.blank ? "白紙" : x.type} [${(x.ocrNames || []).join("/")}] ${x.ocrKana || ""} seal=${JSON.stringify(((S.ocrMeta[x.key] || {}).sig || {}).seal)}`), ocr: S.pages.map(x => S.ocr[x.key] || ""),
      cases: cases.map(c => ({ pages: c.group.pages.map(x => S.pages.indexOf(x) + 1), d: S.data[c.id], f: c.findings.map(f => `${f.sev}|${f.item}|${f.msg.replace(/【[^】]*】/, "")}`) })) }; });
  await b.close(); fs.writeFileSync(path.join(dir, "result.json"), JSON.stringify(res));
  console.log(((Date.now() - t0) / 1000).toFixed(0) + "s"); res.pages.filter(x => !/白紙|裏面/.test(x)).forEach(x => console.log(x));
  for (const c of res.cases) { const d = c.d; console.log(`\n■ p${c.pages} 申込${d.app.apply_date} ${d.app.mission_code} 番号${d.app.staff_code} 申込者${d.app.applicant_name} 療養者${d.app.patient_name} 続柄${d.app.patient_relation} ⑨旧${d.app.consent9_old_wording}\n  診断${d.diag.issue_date} ${d.diag.staff_code} [${d.diag.disease}] 押印${d.diag.seal} 署名${d.diag.signature} / 指示${d.inst.issue_date} 押印${d.inst.seal}\n  薬: ${d.drugs.map(x => [x.name, x.strength + x.unit, x.diag, x.inst, x.days].join("|")).join(" / ")}`); c.f.forEach(f => console.log("   ▶ " + f.slice(0, 150))); }
  console.log("[]");
})().catch(e => { console.error(e); process.exit(1); });
