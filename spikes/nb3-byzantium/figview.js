// node figview.js <out.png> "<query>"   renders out/figview.html?<query> (a glb turned around, or one clip over time)
const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 2200, height: 400 } });
  p.on('pageerror', e => console.log('ERR', String(e).slice(0, 200)));
  await p.goto('http://localhost:8766/out/figview.html?' + process.argv[3]); await p.waitForFunction(() => /ready|error/.test(document.title), null, { timeout: 60000 });
  console.log(await p.title(), await p.evaluate(() => window.names)); await (await p.$('canvas')).screenshot({ path: process.argv[2] }); await b.close(); })();
