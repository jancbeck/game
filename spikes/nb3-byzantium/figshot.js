const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  p.on('pageerror', e => console.log('pageerror:', e.message)); p.on('console', m => m.type() === 'error' && console.log('console:', m.text()));
  await p.goto('http://localhost:8765/index.html?time=15'); await p.waitForFunction(() => document.title === 'ready', null, { timeout: 90000 });
  await p.evaluate(() => { sim.state.zoom = 2; });
  for (const fig of ['sprite', '3d']) {
    await p.evaluate((fig) => { sim.state.figure = fig; sim.place('square', -6, -3.5); sim.walk('square', 4, -4.6); }, fig);
    for (let k = 0; k < 3; k++) { await p.waitForTimeout(900); await p.screenshot({ path: `out/look/fig_${fig}_${k}.jpg`, quality: 85, clip: { x: 240, y: 150, width: 800, height: 450 } }); }
    console.log(fig, await p.evaluate(() => [window.Char3D && Char3D.ok, window.Char3D && Char3D.kind]));
  }
  await b.close();
})();
