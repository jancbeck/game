// Track BLOCK: 1:1 crops of the district scene as the page draws it. Usage: node blockshots.js shots.json outdir [&query]
// shots.json: [[name, zone, x, y, zoom, time, {extra sim.set keys}, [crop w, crop h]], ...]. The crop is cut from the page's own
// canvas around the figure, in canvas pixels (at zoom 2 with a 2x plate the canvas has twice the frame's pixels).
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const shots = JSON.parse(fs.readFileSync(process.argv[2])), dir = process.argv[3] || 'out';
  const b = await chromium.launch({ args: ['--js-flags=--max-old-space-size=8192'] }), p = await b.newPage({ viewport: { width: 1600, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://localhost:8765/index.html?scene=district&still' + (process.argv[4] || ''));
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 400000 });
  const out = [];
  for (const [name, zone, x, y, zoom, time, extra, size] of shots) {
    const r = await p.evaluate(async ([zone, x, y, zoom, time, extra, size]) => {
      const pr = sim.place(zone, x, y, 'front'); sim.set(Object.assign({ time, zoom }, extra || {}));
      await new Promise(ok => setTimeout(ok, 900));
      const cv = document.querySelector('canvas'), W = sim.scene().size[0], k = cv.width / W, [cw, ch] = size || [1400, 1000];
      const c = document.createElement('canvas'); c.width = cw; c.height = ch;
      const sx = Math.max(0, Math.min(cv.width - cw, Math.round(pr[0] * k - cw / 2))), sy = Math.max(0, Math.min(cv.height - ch, Math.round(pr[1] * k - ch * 0.6)));
      c.getContext('2d').drawImage(cv, sx, sy, cw, ch, 0, 0, cw, ch);
      return { blocked: sim.blocked(zone, x, y), k, at: [sx, sy], url: c.toDataURL('image/jpeg', 0.92) };
    }, [zone, x, y, zoom, time, extra, size]);
    fs.writeFileSync(`${dir}/${name}.jpg`, Buffer.from(r.url.split(',')[1], 'base64'));
    out.push([name, r.blocked, r.k, r.at]);
  }
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
