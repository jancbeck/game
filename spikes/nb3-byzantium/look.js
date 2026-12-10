// Shots of the page in several states. Usage: node look.js <outdir> [scene]
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2] || 'out/look', scene = process.argv[3] ? `&scene=${process.argv[3]}` : '';
const SHOTS = [
  ['t09', { time: 9 }], ['t13', { time: 13 }], ['t16', { time: 16 }], ['t1850', { time: 18.8 }], ['t20', { time: 20.2 }], ['night_lamp', { time: 22 }],
  ['overcast', { time: 13, weather: 'overcast' }], ['rain', { time: 16, weather: 'rain' }], ['walkview', { time: 13, weather: 'clear', walkview: true }],
];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 2560, height: 1560 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.log('pageerror:', e.message)); p.on('console', m => m.type() === 'error' && console.log('console:', m.text()));
  await p.goto(`http://localhost:8765/index.html?still${scene}`);
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 90000 });
  for (const [name, st] of SHOTS) {
    const t0 = Date.now();
    await p.evaluate((st) => { window.sim.set(Object.assign({ weather: 'clear', walkview: false }, st)); }, st);
    const ms = Date.now() - t0;
    await p.screenshot({ path: `${out}/${name}.jpg`, quality: 80 });
    console.log(name, ms, 'ms');
  }
  await b.close();
})();
