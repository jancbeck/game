const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 2560, height: 1560 } });
  p.on('pageerror', e => console.log('pageerror:', e.message));
  await p.goto('http://localhost:8765/index.html?still&scene=wide&time=10'); await p.waitForFunction(() => document.title === 'ready', null, { timeout: 90000 });
  const z = await p.evaluate(() => { const s = sim.scene().zones.quay.rect; return [(s[0] + s[1]) / 2, (s[2] + s[3]) / 2]; });
  await p.evaluate(([x, y]) => { const q = sim.nearestFree('quay', [x, y]); sim.place('quay', q[0], q[1]); for (let k = 0; k < 80; k++) sim.set({}); }, z);
  await p.screenshot({ path: 'out/lookw/quay.jpg', quality: 82 });
  await p.evaluate(() => document.getElementById('c').toDataURL('image/jpeg', 0.8)).then(u => require('fs').writeFileSync('out/lookw/world.jpg', Buffer.from(u.split(',')[1], 'base64')));
  await b.close();
})();
