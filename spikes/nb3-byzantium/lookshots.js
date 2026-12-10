// Screenshots of the district scene in the page for evidence/look. Usage: node lookshots.js  (server on 8765)
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1600, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto('http://localhost:8765/index.html?scene=district&still');
  await p.waitForFunction(() => document.title === 'ready', null, { timeout: 180000 });
  const info = await p.evaluate(() => ({ nat: typeof NAT !== 'undefined' ? NAT : null, cv: [document.querySelector('canvas').width, document.querySelector('canvas').height] }));
  const shots = [['d3_game_1', 'square', 3, -2, 1], ['d3_game_2', 'square', -3.5, -3.5, 2], ['d3_game_3', 'apron', 6, -30, 1], ['d3_game_4', 'west_road', -15, -2, 1]];
  for (const [name, zone, x, y, zoom] of shots) {
    await p.evaluate(([zone, x, y, zoom]) => { sim.place(zone, x, y, 'front'); sim.set({ time: 15, zoom }); }, [zone, x, y, zoom]);
    await p.waitForTimeout(1500);
    await p.locator('canvas').first().screenshot({ path: `out/${name}.jpg`, type: 'jpeg', quality: 90 });
  }
  console.log(JSON.stringify({ info, errs }));
  await b.close();
})();
