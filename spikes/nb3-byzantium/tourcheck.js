// Walk the tour fast; report errors, steps taken on blocked cells, unreachable goals. Usage: node tourcheck.js [scene]
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1600, height: 1000 } });
  let errs = 0; p.on('pageerror', e => { errs++; console.log('pageerror:', e.message); });
  await p.goto(`http://localhost:8765/index.html?fast&tour${process.argv[2] ? '&scene=' + process.argv[2] : ''}`);
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 90000 });
  let bad = 0, n = 0, zones = new Set(), maxms = 0; const where = [];
  for (let k = 0; k < 900; k++) {
    await p.waitForTimeout(120);
    const r = await p.evaluate(() => { const f = sim.state.fig; return { x: f.x, y: f.y, z: f.zone, bl: sim.blocked(f.zone, f.x, f.y), done: !sim.state.tour && !sim.state.path.length }; });
    n++; zones.add(r.z); if (r.bl) { bad++; where.push([r.z, +r.x.toFixed(2), +r.y.toFixed(2)]); } if (r.done) break;
  }
  const fps = await p.evaluate(() => new Promise(ok => { let c = 0; const t0 = performance.now(); const f = () => { c++; performance.now() - t0 < 2000 ? requestAnimationFrame(f) : ok(c / 2); }; requestAnimationFrame(f); }));
  if (where.length) console.log('blocked at', JSON.stringify(where));
  console.log('samples', n, 'on blocked', bad, 'zones', [...zones].join(' '), 'errors', errs, 'fps', fps);
  await b.close();
})();
