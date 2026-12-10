// node figtest.js    the rigged 3D figure on the plate at zoom 2: walk in 8 headings, idle, talk, pick-up, old sprites below
const { chromium } = require('playwright');
(async () => { const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }); const p = await b.newPage({ viewport: { width: 2000, height: 1560 } });
  p.on('pageerror', e => console.log('ERR', String(e).slice(0, 300))); p.on('console', m => m.type() === 'error' && console.log('console:', m.text().slice(0, 200)));
  await p.goto('http://localhost:8766/out/figtest.html'); await p.waitForFunction(() => /ready|error/.test(document.title), null, { timeout: 120000 });
  console.log(await p.title(), JSON.stringify(await p.evaluate(() => window.info))); await (await p.$('canvas')).screenshot({ path: 'out/fig3d_on_plate.png' }); await b.close(); })();
