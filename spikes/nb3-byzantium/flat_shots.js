// Page shots of the gallery and awning ground with live shadows. Usage: node flat_shots.js <outdir> <tag>
// Reads the page canvas itself (at zoom 2 it is 5120 x 2880), so a shot is the game picture, not the browser's scaling.
const { chromium } = require('playwright');
const fs = require('fs');
const out = process.argv[2], tag = process.argv[3];
const AREAS = { gallery: [560, 640, 1000, 500], awning: [0, 760, 700, 400] };   // x, y, w, h in plate pixels
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 2560, height: 1500 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.log('pageerror:', e.message));
  await p.goto('http://localhost:8765/index.html?still&t=' + Date.now());
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 120000 });
  for (const time of [9, 15, 18]) for (const zoom of [1, 2]) {
    await p.evaluate(([time, zoom]) => { window.sim.set({ time, zoom, shadow: true, weather: 'clear' }); window.sim.place('square', 6.4, -3.2, 'front'); }, [time, zoom]);
    for (const [name, [x, y, w, h]] of Object.entries(AREAS)) {
      const url = await p.evaluate(([x, y, w, h]) => { const cv = document.getElementById('c'), r = cv.width / 2560, c = document.createElement('canvas'); c.width = w * r; c.height = h * r; c.getContext('2d').drawImage(cv, x * r, y * r, w * r, h * r, 0, 0, w * r, h * r); return c.toDataURL('image/jpeg', 0.92); }, [x, y, w, h]);
      fs.writeFileSync(`${out}/page_${name}_${String(time).padStart(2, '0')}h_z${zoom}_${tag}.jpg`, Buffer.from(url.split(',')[1], 'base64'));
    }
  }
  await b.close();
})();
