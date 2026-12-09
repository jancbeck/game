// Photograph the figure at named probe spots, in each occlusion mode. Usage:
//   node shots.js <outdir> [plate] [extra query]
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2] || 'out/shots', plate = process.argv[3] || 'morning', extra = process.argv[4] || '';
const PROBES = [
  // name, zone, x, y, face
  ['fountain_behind', 'road0', 0.3, 3.3, 'front'],
  ['fountain_side', 'square', -3.3, 0.6, 'right'],
  ['stair_low', 'stair', -2.0, 3.3, 'left'],
  ['stair_mid', 'stair', -3.6, 3.3, 'left'],
  ['stair_top', 'stair', -5.6, 3.3, 'left'],
  ['gallery_mid', 'gallery', -9.5, 3.2, 'left'],
  ['gallery_front', 'gallery', -11.5, 2.7, 'front'],
  ['under_gallery', 'under_gallery', -9.5, 3.3, 'left'],
  ['under_gallery_post', 'under_gallery', -8.3, 2.9, 'left'],
  ['in_front_of_posts', 'square', -8.4, 1.6, 'front'],
  ['awning_under', 'shopfront', -19.5, 0.2, 'left'],
  ['awning_front', 'shopfront', -19.5, -2.2, 'front'],
  ['passage_mouth', 'passage', -14.2, 4.5, 'back'],
  ['passage_deep', 'passage', -14.2, 9.5, 'back'],
  ['passage_deeper', 'passage', -14.2, 11.5, 'back'],
  ['passage_steps', 'passage_steps', -14.2, 13.0, 'back'],
  ['alley', 'alley', -8, 16.6, 'right'],
  ['alley_mouth', 'alley', -1.4, 16.6, 'right'],
  ['terrace_corner', 'terrace1', -0.4, 16.0, 'right'],
  ['flight_a', 'flight_a', 4, 9.0, 'back'],
  ['terrace2', 'terrace2', 4, 22.5, 'back'],
  ['tree_behind', 'road0', 6.6, 2.4, 'front'],
  ['tree_under', 'square', 6.5, 0.2, 'front'],
  ['tree_front', 'square', 6.4, -3.2, 'front'],
  ['cart_behind', 'square', -11.5, -0.6, 'front'],
  ['jars_behind', 'road0', 8.6, 3.4, 'front'],
];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 2560, height: 1474 }, deviceScaleFactor: 1 });
  p.on('console', m => { if (m.type() === 'error') console.log('console:', m.text()); });
  p.on('pageerror', e => console.log('pageerror:', e.message));
  await p.goto(`http://localhost:8765/index.html?still&plate=${plate}${extra}`);
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 60000 });
  const report = [];
  for (const [name, zone, x, y, face] of PROBES) {
    for (const mode of ['hybrid', 'layers', 'depth']) {
      const pos = await p.evaluate(([zone, x, y, face, mode]) => { window.sim.set({ mode }); return window.sim.place(zone, x, y, face); }, [zone, x, y, face, mode]);
      const cx = Math.max(0, Math.min(2560 - 440, Math.round(pos[0]) - 220)), cy = Math.max(0, Math.min(1440 - 360, Math.round(pos[1]) - 260));
      // crop in page space: the canvas is shown 1:1 at this viewport
      const box = await p.locator('#c').boundingBox();
      await p.screenshot({ path: `${out}/${name}_${mode}.png`, clip: { x: box.x + cx, y: box.y + cy, width: 440, height: 360 } });
      if (mode === 'layers') report.push({ name, zone, x, y, front: await p.evaluate(() => window.sim.front()) });
    }
  }
  fs.writeFileSync(`${out}/report.json`, JSON.stringify(report, null, 1));
  console.log(report.map(r => `${r.name}: ${r.front.join(',') || '-'}`).join('\n'));
  await b.close();
})();
