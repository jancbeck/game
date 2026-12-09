// Walk the tour in the page and save a frame every few steps. Usage: node tour.js <outdir> [mode]
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2] || 'out/tour', mode = process.argv[3] || 'hybrid';
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 2560, height: 1474 } });
  const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  await p.goto(`http://localhost:8765/index.html?still&mode=${mode}`);
  await p.waitForFunction(() => document.title === 'ready');
  // drive the simulation by hand so the run does not depend on frame timing
  const TOUR = [['road0', 0.6, 3.4], ['stair', -3.5, 3.3], ['gallery', -10, 3.2], ['under_gallery', -9, 3.2], ['square', -11.5, -4],
    ['shopfront', -19.5, 0.2], ['passage', -14.2, 8], ['alley', -8, 16.6], ['terrace1', 4, 14], ['terrace2', 4, 22.5],
    ['road0', 6, 4], ['square', 6.6, 0.4], ['square', 8.2, -3.5], ['square', -4, -3.2]];
  let n = 0, since = 0;
  const box = await p.locator('#c').boundingBox();
  for (const [zone, x, y] of TOUR) {
    const leg = await p.evaluate(([z, a, b]) => window.sim.walk(z, a, b).map(q => [q.x, q.y, q.zone, q.enter || null]), [zone, x, y]);
    console.log(`${zone}: via ${[...new Set(leg.map(q => q[2]))].join(' > ')}`);
    let pos = await p.evaluate(() => [window.sim.state.fig.x, window.sim.state.fig.y]);
    for (const [wx, wy, wz, enter] of leg) {
      const d = Math.hypot(wx - pos[0], wy - pos[1]), steps = Math.max(1, Math.ceil(d / 0.3));
      const face = Math.abs(wx - pos[0]) > Math.abs(wy - pos[1]) ? (wx > pos[0] ? 'right' : 'left') : (wy > pos[1] ? 'back' : 'front');
      for (let k = 1; k <= steps; k++) {
        const s = await p.evaluate(([z, a, b, f]) => window.sim.place(z, a, b, f), [wz, pos[0] + (wx - pos[0]) * k / steps, pos[1] + (wy - pos[1]) * k / steps, face]);
        since += d / steps;
        if (since >= 1.2) {
          since = 0;
          const bx = Math.max(0, Math.min(2560 - 520, Math.round(s[0]) - 260)), by = Math.max(0, Math.min(1440 - 400, Math.round(s[1]) - 280));
          await p.screenshot({ path: `${out}/${String(n++).padStart(3, '0')}.jpg`, quality: 88, type: 'jpeg', clip: { x: box.x + bx, y: box.y + by, width: 520, height: 400 } });
        }
      }
      pos = [wx, wy];
      await p.evaluate(([z, a, b]) => window.sim.place(z, a, b), [enter || wz, wx, wy]);
    }
  }
  console.log('frames', n, 'errors', errs.length, errs.slice(0, 3).join(' | '));
  await b.close();
})();
