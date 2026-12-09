// Photograph the figure's shadow at spots that test the hidden geometry. Usage: node shadowshots.js <outdir> [extra query]
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2] || 'out/shadow', extra = process.argv[3] || '&dummy';
const PROBES = [
  ['open_square', 'square', -4, -3.2, 'front'],
  ['stair_wall', 'square', -3.2, 1.7, 'front'],
  ['stair_wall_close', 'square', -2.6, 2.2, 'right'],
  ['stair_foot', 'square', -0.2, 1.9, 'front'],
  ['fountain_rim', 'square', -1.0, -3.0, 'right'],
  ['road_steps', 'road0', 6.5, 7.2, 'back'],
  ['on_flight', 'flight_a', 6.5, 9.0, 'back'],
  ['gallery_wall', 'gallery', -9.5, 3.1, 'left'],
  ['stair_mid', 'stair', -3.6, 3.3, 'left'],
  ['in_inn_shadow', 'road0', 0.2, 6.5, 'front'],
  ['shadow_edge', 'road0', 2.4, 6.5, 'front'],
  ['under_gallery', 'under_gallery', -9.5, 3.3, 'left'],
  ['tree_shade', 'square', 7.6, -0.6, 'front'],
  ['cart', 'square', -12.2, -3.2, 'front'],
];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 2560, height: 1500 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.log('pageerror:', e.message));
  await p.goto(`http://localhost:8765/index.html?still&plate=${process.argv[4] || 'afternoon'}${extra}`);
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 60000 });
  for (const [name, zone, x, y, face] of PROBES) for (const shadow of [true, false]) {
    const t0 = Date.now();
    const pos = await p.evaluate(([zone, x, y, face, shadow]) => { window.sim.set({ shadow }); return window.sim.place(zone, x, y, face); }, [zone, x, y, face, shadow]);
    const cx = Math.max(0, Math.min(2560 - 520, Math.round(pos[0]) - 220)), cy = Math.max(0, Math.min(1440 - 420, Math.round(pos[1]) - 300));
    const box = await p.locator('#c').boundingBox();
    await p.screenshot({ path: `${out}/${name}_${shadow ? 'on' : 'off'}.png`, clip: { x: box.x + cx, y: box.y + cy, width: 520, height: 420 } });
  }
  const ms = await p.evaluate(() => { window.sim.set({ shadow: true }); const t = performance.now(); for (let i = 0; i < 20; i++) window.sim.place('square', -4, -3.2, 'front'); return (performance.now() - t) / 20; });
  console.log('draw ms per frame with shadow:', ms.toFixed(1));
  await b.close();
})();
