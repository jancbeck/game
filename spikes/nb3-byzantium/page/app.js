// Occlusion test for the inn corner.
// The plate is one painting. A figure walks on authored zones (metres). What hides the figure:
//   "hybrid"  per pixel: the model's alpha matte says WHERE an object is, the blockout proxy of
//             that object says HOW FAR it is. Paint decides the outline, geometry the order.
//   "layers"  the mattes drawn whole over the figure when the object's footprint is in front
//   "depth"   the blockout's depth buffer alone (the old way: geometry, not paint)
//   "none"    nothing
'use strict';
const W = 2560, H = 1440, FIG_H = 1.8;
const q = new URLSearchParams(location.search);
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
const S = { mode: q.get('mode') || 'hybrid', shadow: !q.has('noshadow'), solid: !q.has('nosolid'), anim: !q.has('noanim'), clock: 0, plate: 0, tint: false, zones: false, prisms: false, zoom: 1,
            fig: { zone: 'square', x: -4, y: -3.2, face: 'front', walk: 0 }, path: [], tour: null };
let solidView = null, spriteMeta = null;
let scene, cfg, cam, depth, solid, CE, SE, CY, SY, TANE;
const img = {}, layerCanvas = {}, sprites = {}, layerData = {}, sunData = {}, anims = [];

// Images go through fetch and a blob: address, so that their pixels can be read from a canvas even
// where the page runs in a sandboxed frame (a hosted preview).
async function load(src) {
  try {
    const r = await fetch(src); if (!r.ok) return null;
    const u = URL.createObjectURL(await r.blob());
    return await new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = u; });
  } catch (e) { return null; }
}

function project(x, y, z) {
  const sx = x * CY + y * SY, dh = -x * SY + y * CY;
  return [(sx - cam.sx0) * cam.px_per_m, H - (dh * SE + z * CE - cam.su0) * cam.px_per_m, dh * CE - z * SE];
}
function unproject(px, py, z) {
  const sx = px / cam.px_per_m + cam.sx0, dh = ((H - py) / cam.px_per_m + cam.su0 - z * CE) / SE;
  return [sx * CY - dh * SY, sx * SY + dh * CY];
}
function zoneZ(zn, x, y) {
  const z = scene.zones[zn];
  if (!z.ramp) return z.z;
  const [ax, a0, z0, a1, z1] = z.ramp, a = ax === 'x' ? x : y;
  return z0 + Math.min(1, Math.max(0, (a - a0) / (a1 - a0))) * (z1 - z0);
}
function inRect(r, x, y, m = 0) { return x >= r[0] - m && x <= r[1] + m && y >= r[2] - m && y <= r[3] + m; }
function circles(zn) {         // box-model obstacles; those that have a painted footprint are left to the mask
  return (scene.zones[zn].blocks || []).filter(b => !(S.solid && solid && cfg.solid.of.includes(b.of))).map(b => b.circle ? b.circle
    : [(b.rect[0] + b.rect[1]) / 2, (b.rect[2] + b.rect[3]) / 2, Math.hypot(b.rect[1] - b.rect[0], b.rect[3] - b.rect[2]) / 2]);
}
function blocked(zn, x, y) {
  if (circles(zn).some(c => Math.hypot(x - c[0], y - c[1]) < c[2])) return true;
  const z = scene.zones[zn]; if (!S.solid || !solid || z.ramp || z.z !== 0) return false;
  const p = project(x, y, 0), px = Math.round(p[0]), py = Math.round(p[1]);
  return px >= 0 && py >= 0 && px < W && py < H && solid[(py * W + px) * 4] > 127;      // the painted props' footprints
}
function sceneT(px, py) {
  px = Math.max(0, Math.min(W - 1, px | 0)); py = Math.max(0, Math.min(H - 1, py | 0));
  const i = (py * W + px) * 4;
  return cam.depth_near + (depth[i] * 256 + depth[i + 1]) / 65535 * (cam.depth_far - cam.depth_near);
}

// ---- picking and paths --------------------------------------------------------------------
function pick(px, py) {
  let best = null;
  for (const zn in scene.zones) {
    const r = scene.zones[zn].rect;
    let z = zoneZ(zn, (r[0] + r[1]) / 2, (r[2] + r[3]) / 2), x, y;
    for (let k = 0; k < 24; k++) { [x, y] = unproject(px, py, z); z = zoneZ(zn, x, y); }
    if (!inRect(r, x, y)) continue;
    const t = project(x, y, z)[2], visible = t < sceneT(px, py) + 0.7;
    const score = (visible ? 0 : 1000) + t;
    if (!best || score < best.score) best = { zone: zn, x, y, score, visible };
  }
  if (best) [best.x, best.y] = nearestFree(best.zone, [best.x, best.y]);
  return best;
}
function neighbours(zn) {
  return scene.links.filter(l => l[0] === zn || l[1] === zn).map(l => l[0] === zn ? l[1] : l[0]);
}
function gate(a, b, from) {
  const A = scene.zones[a].rect, B = scene.zones[b].rect, m = 0.45;
  let x0 = Math.max(A[0], B[0]), x1 = Math.min(A[1], B[1]), y0 = Math.max(A[2], B[2]), y1 = Math.min(A[3], B[3]);
  if (x0 > x1) { const c = (x0 + x1) / 2; x0 = x1 = c; } else { x0 += Math.min(m, (x1 - x0) / 2); x1 -= Math.min(m, (x1 - x0) / 2); }
  if (y0 > y1) { const c = (y0 + y1) / 2; y0 = y1 = c; } else { y0 += Math.min(m, (y1 - y0) / 2); y1 -= Math.min(m, (y1 - y0) / 2); }
  let x = Math.max(x0, Math.min(x1, from[0])), y = Math.max(y0, Math.min(y1, from[1]));
  for (const p of (scene.posts || [])) if (Math.abs(y - p[1]) < 0.6 && Math.abs(x - p[0]) < 0.5) x = p[0] + (x >= p[0] ? 0.55 : -0.55);
  return [x, y];
}
function freeLine(zn, a, b) {
  const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1);
  for (let k = 1; k < n; k++) { const u = k / n; if (blocked(zn, a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)) return false; }
  return true;
}
function nearestFree(zn, p) {
  if (!blocked(zn, p[0], p[1])) return p;
  const r = scene.zones[zn].rect;
  for (let rad = 0.15; rad < 6; rad += 0.15) for (let k = 0; k < 24; k++) {
    const x = p[0] + rad * Math.cos(k / 24 * 6.283), y = p[1] + rad * Math.sin(k / 24 * 6.283);
    if (inRect(r, x, y) && !blocked(zn, x, y)) return [x, y];
  }
  return p;
}
function pathIn(zn, a, b) {      // a way from a to b inside one zone, around whatever blocked() reports
  b = nearestFree(zn, b);
  if (freeLine(zn, a, b)) return [b];
  const r = scene.zones[zn].rect, C = 0.25, nx = Math.ceil((r[1] - r[0]) / C) + 1, ny = Math.ceil((r[3] - r[2]) / C) + 1;
  const cell = p => [Math.max(0, Math.min(nx - 1, Math.round((p[0] - r[0]) / C))), Math.max(0, Math.min(ny - 1, Math.round((p[1] - r[2]) / C)))];
  const pos = (i, j) => [r[0] + i * C, r[2] + j * C], id = (i, j) => j * nx + i;
  const [si, sj] = cell(a), [gi, gj] = cell(b);
  const g = new Float32Array(nx * ny).fill(Infinity), from = new Int32Array(nx * ny).fill(-1), open = [[0, si, sj]];
  g[id(si, sj)] = 0;
  while (open.length) {
    let bi = 0; for (let k = 1; k < open.length; k++) if (open[k][0] < open[bi][0]) bi = k;
    const [, i, j] = open.splice(bi, 1)[0];
    if (i === gi && j === gj) break;
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      const u = i + di, v = j + dj; if ((!di && !dj) || u < 0 || v < 0 || u >= nx || v >= ny) continue;
      const p = pos(u, v); if (blocked(zn, p[0], p[1]) && !(u === gi && v === gj)) continue;
      const c = g[id(i, j)] + Math.hypot(di, dj);
      if (c < g[id(u, v)]) { g[id(u, v)] = c; from[id(u, v)] = id(i, j); open.push([c + Math.hypot(gi - u, gj - v), u, v]); }
    }
  }
  if (!isFinite(g[id(gi, gj)])) return [b];
  const cells = []; for (let k = id(gi, gj); k !== -1 && k !== id(si, sj); k = from[k]) cells.unshift(pos(k % nx, (k / nx) | 0));
  cells.push(b);
  const out = []; let at = a, k = 0;                      // pull the string tight
  while (k < cells.length) {
    let far = k; for (let m = cells.length - 1; m > k; m--) if (freeLine(zn, at, cells[m])) { far = m; break; }
    out.push(cells[far]); at = cells[far]; k = far + 1;
  }
  return out;
}
function route(goal) {
  const start = S.fig.zone, prev = { [start]: null }, queue = [start];
  while (queue.length) { const z = queue.shift(); if (z === goal.zone) break; for (const n of neighbours(z)) if (!(n in prev)) { prev[n] = z; queue.push(n); } }
  if (!(goal.zone in prev)) return [];
  const chain = []; for (let z = goal.zone; z; z = prev[z]) chain.unshift(z);
  const pts = []; let at = [S.fig.x, S.fig.y];
  for (let k = 0; k < chain.length - 1; k++) {
    const g = gate(chain[k], chain[k + 1], at);
    for (const p of pathIn(chain[k], at, g)) pts.push({ x: p[0], y: p[1], zone: chain[k] });
    pts[pts.length - 1].enter = chain[k + 1]; at = g;
  }
  for (const p of pathIn(goal.zone, at, [goal.x, goal.y])) pts.push({ x: p[0], y: p[1], zone: goal.zone });
  return pts;
}

// ---- which layers stand in front of the figure ---------------------------------------------
function rayHits(poly, z0, z1, x, y, zf) {
  const cx = SY, cy = -CY;                       // horizontal direction toward the camera
  const hits = [];
  for (let i = 0; i < poly.length; i++) {
    const a = poly[i], b = poly[(i + 1) % poly.length], ex = b[0] - a[0], ey = b[1] - a[1];
    const den = cx * ey - cy * ex; if (Math.abs(den) < 1e-9) continue;
    const s = ((a[0] - x) * ey - (a[1] - y) * ex) / den, u = ((a[0] - x) * cy - (a[1] - y) * cx) / den;
    if (u >= 0 && u < 1) hits.push(s);
  }
  hits.sort((p, r) => p - r);
  const pos = hits.filter(s => s > 0);
  if (pos.length === 0) return false;
  const spans = [];
  if (pos.length % 2 === 1) spans.push([0, pos[0]]);           // the figure stands inside the footprint
  for (let i = pos.length % 2; i + 1 < pos.length; i += 2) spans.push([pos[i], pos[i + 1]]);
  for (const h of [0.05, 0.9, FIG_H - 0.05])
    for (const [sa, sb] of spans) if (zf + h + sa * TANE <= z1 && zf + h + sb * TANE >= z0) return true;
  return false;
}
function frontLayers() {
  const f = S.fig, zf = zoneZ(f.zone, f.x, f.y), rule = cfg.zone_rules[f.zone] || {};
  return cfg.layers.filter(L => {
    if ((rule.front || []).includes(L.name)) return true;
    if ((rule.behind || []).includes(L.name)) return false;
    return L.prisms.some(n => { const o = scene.objects[n]; return o && rayHits(o.footprint, o.z0, o.z1, f.x, f.y, zf); });
  });
}

// ---- sun and shadow: everything here reads the hidden blockout, never the painting ---------
function sunNow() { const n = S.shadow && cfg.plate_sun && cfg.plate_sun[cfg.plates[S.plate]]; return n ? scene.suns[n] : null; }
function lit(s, x, y, z, bias) {     // does the sun reach this world point? (the sun's own depth map)
  const lx = Math.round((x * s.r[0] + y * s.r[1] + z * s.r[2] - s.r0) * s.res), ly = Math.round((x * s.u[0] + y * s.u[1] + z * s.u[2] - s.u0) * s.res);
  if (lx < 0 || ly < 0 || lx >= s.w || ly >= s.h) return true;
  const j = (ly * s.w + lx) * 4, tm = s.near + (s.data[j] * 256 + s.data[j + 1]) / 65535 * (s.far - s.near);
  return tm >= x * s.f[0] + y * s.f[1] + z * s.f[2] - bias;
}
// The figure's shadow. For every frame pixel near the figure: take the world point of the visible
// blockout surface, walk towards the sun, and see whether the figure (its own silhouette, turned
// to face the sun) is in the way. The receiver is whatever surface is visible, so the shadow lies
// on the ground, climbs a wall, bends over steps, and cannot appear behind a wall.
function castShadow(s, fa, F, strength) {
  const ppm = cam.px_per_m, L = s.L, ce = Math.hypot(L[0], L[1]), nx = L[0] / ce, ny = L[1] / ce;
  let rx = -ny, ry = nx; if (rx * CY + ry * SY < 0) { rx = -rx; ry = -ry; }
  const reach = Math.min(7, (FIG_H + 4) / (L[2] / ce));
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const d of [0, reach]) for (const dz of [-4, FIG_H]) for (const w of [-0.7, 0.7]) {
    const p = project(F[0] - nx * d + rx * w, F[1] - ny * d + ry * w, F[2] + dz);
    x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]);
  }
  x0 = Math.max(0, Math.floor(x0)); y0 = Math.max(0, Math.floor(y0)); x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(H, Math.ceil(y1));
  if (x1 <= x0 || y1 <= y0) return;
  const im = ctx.getImageData(x0, y0, x1 - x0, y1 - y0), a = im.data, rng = cam.depth_far - cam.depth_near;
  for (let Y = y0; Y < y1; Y++) {
    const su = (H - Y) / ppm + cam.su0;
    for (let X = x0; X < x1; X++) {
      const k = (Y * W + X) * 4, t = cam.depth_near + (depth[k] * 256 + depth[k + 1]) / 65535 * rng;
      const sx = X / ppm + cam.sx0, dh = su * SE + t * CE, z = su * CE - t * SE, x = sx * CY - dh * SY, y = sx * SY + dh * CY;
      const sdist = ((F[0] - x) * nx + (F[1] - y) * ny) / ce; if (sdist < 0.06) continue;
      const hq = z + L[2] * sdist - F[2]; if (hq < 0 || hq > FIG_H + 0.7) continue;
      const lat = (x + L[0] * sdist - F[0]) * rx + (y + L[1] * sdist - F[1]) * ry;
      const u = Math.round(100 + lat * ppm), v = Math.round(215 - hq * CE * ppm);
      if (u < 0 || u >= 200 || v < 0 || v >= 240) continue;
      const al = fa[(v * 200 + u) * 4 + 3]; if (!al) continue;
      if (!lit(s, x, y, z, 0.2)) continue;                           // already in a building's shadow
      if (!lit(s, F[0], F[1], F[2] + hq, 0.2)) continue;             // that part of the figure gets no sun
      const kk = 1 - strength * al / 255, i = ((Y - y0) * (x1 - x0) + (X - x0)) * 4;
      a[i] *= kk; a[i + 1] *= kk; a[i + 2] *= kk + (1 - kk) * 0.22;
    }
  }
  ctx.putImageData(im, x0, y0);
}
function shadeFigure(s, d, F) {      // the figure itself goes dark where it stands in a building's shadow
  const a = d.data; let rx = -s.L[1], ry = s.L[0]; const n = Math.hypot(rx, ry); rx /= n; ry /= n;
  const c = new Float32Array(240);
  for (let v = 0; v < 240; v++) {
    const h = Math.max(0, 215 - v) / (cam.px_per_m * CE);
    for (const w of [-0.24, -0.12, 0, 0.12, 0.24]) if (lit(s, F[0] + rx * w, F[1] + ry * w, F[2] + h, 0.25)) c[v] += 0.2;
  }
  for (let v = 0; v < 240; v++) {                 // smooth over about 0.3 m so the edge of a shadow is soft on the body
    let m = 0, n2 = 0; for (let k = Math.max(0, v - 9); k <= Math.min(239, v + 9); k++) { m += c[k]; n2++; }
    const kk = 0.58 + 0.42 * m / n2; if (kk > 0.995) continue;
    for (let u = 0; u < 200; u++) { const i = (v * 200 + u) * 4; if (!a[i + 3]) continue; a[i] *= kk; a[i + 1] *= kk; a[i + 2] *= kk + (1 - kk) * 0.25; }
  }
}

// ---- drawing ------------------------------------------------------------------------------
function bakeLayers() {            // layer colour = the current plate seen through the layer's alpha
  const plate = img['plate' + S.plate];
  for (const L of cfg.layers) {
    const c = layerCanvas[L.name] || (layerCanvas[L.name] = document.createElement('canvas'));
    c.width = L.w; c.height = L.h;
    const g = c.getContext('2d');
    g.globalCompositeOperation = 'source-over'; g.drawImage(plate, L.x, L.y, L.w, L.h, 0, 0, L.w, L.h);
    g.globalCompositeOperation = 'destination-in'; g.drawImage(img[L.name], 0, 0);
  }
}
const fc = document.createElement('canvas'); fc.width = 200; fc.height = 240; const fg = fc.getContext('2d', { willReadFrequently: true });
function drawFigureSprite(blob) {  // into fc, feet at (100, 215)
  fg.clearRect(0, 0, 200, 240);
  const hpx = FIG_H * CE * cam.px_per_m, bob = Math.sin(S.fig.walk * 9) * 1.5;
  if (blob) { fg.fillStyle = 'rgba(20,16,12,0.38)'; fg.beginPath(); fg.ellipse(104, 216, 26, 10, 0, 0, 7); fg.fill(); }
  const sp = sprites[S.fig.face];
  if (sp && !q.has('dummy')) {
    // painted views share one scale; each names the row of its ground point (between the feet)
    const m = spriteMeta && spriteMeta.views[S.fig.face], k = m ? cam.px_per_m / spriteMeta.px_per_m_in_sprite : hpx / sp.height;
    fg.drawImage(sp, 100 - sp.width * k / 2, 215 - (m ? m.ground_y : sp.height) * k - Math.abs(bob), sp.width * k, sp.height * k);
  } else {                         // a plain stand-in: easy to judge edges against
    const top = 215 - hpx;
    fg.lineWidth = 3; fg.strokeStyle = '#1c1410';
    fg.fillStyle = '#2f4f8f'; fg.beginPath(); fg.roundRect(82, top + 20 - bob, 36, hpx * 0.56, 12); fg.fill(); fg.stroke();
    fg.fillStyle = '#6b4a2f'; fg.beginPath(); fg.roundRect(87, top + hpx * 0.6, 11, hpx * 0.4 - 2, 4); fg.fill(); fg.stroke();
    fg.beginPath(); fg.roundRect(102, top + hpx * 0.6 + bob, 11, hpx * 0.4 - 2 - bob, 4); fg.fill(); fg.stroke();
    fg.fillStyle = '#d9a67c'; fg.beginPath(); fg.arc(100, top + 12 - bob, 11, 0, 7); fg.fill(); fg.stroke();
  }
}
function draw() {
  const f = S.fig, zf = zoneZ(f.zone, f.x, f.y), [px, py, t] = project(f.x, f.y, zf);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(img['plate' + S.plate], 0, 0);
  for (const A of anims) if (S.anim && A.plate === cfg.plates[S.plate]) ctx.drawImage(A.frames[Math.floor(S.clock * A.fps) % A.frames.length], A.x, A.y);
  const sun = sunNow();
  drawFigureSprite(!sun);
  const ox = Math.round(px) - 100, oy = Math.round(py) - 215;
  let front = [];
  if (sun) {
    const d = fg.getImageData(0, 0, 200, 240);
    castShadow(sun, d.data, [f.x, f.y, zf], 0.5);
    shadeFigure(sun, d, [f.x, f.y, zf]); fg.putImageData(d, 0, 0);
  }
  if (S.mode === 'depth') {
    const d = fg.getImageData(0, 0, 200, 240), a = d.data;
    for (let v = 0; v < 240; v++) for (let u = 0; u < 200; u++) {
      const i = (v * 200 + u) * 4; if (!a[i + 3]) continue;
      const h = Math.max(0, (215 - v) / (cam.px_per_m * CE));
      if (sceneT(ox + u, oy + v) < t - h * SE - 0.12) a[i + 3] = 0;
    }
    fg.putImageData(d, 0, 0);
  }
  if (S.mode === 'hybrid') {
    const d = fg.getImageData(0, 0, 200, 240), a = d.data, hit = new Set();
    for (const L of cfg.layers) {
      if (ox + 200 < L.x || ox > L.x + L.w || oy + 240 < L.y || oy > L.y + L.h) continue;
      const D = layerData[L.name];
      for (let v = 0; v < 240; v++) {
        const ly = oy + v - L.y; if (ly < 0 || ly >= L.h) continue;
        const h = Math.max(0, (215 - v) / (cam.px_per_m * CE)), tf = t - h * SE - 0.12;
        for (let u = 0; u < 200; u++) {
          const i = (v * 200 + u) * 4; if (!a[i + 3]) continue;
          const lx = ox + u - L.x; if (lx < 0 || lx >= L.w) continue;
          const j = (ly * L.w + lx) * 4, al = D.alpha[j + 3]; if (!al) continue;
          const tl = cam.depth_near + (D.depth[j] * 256 + D.depth[j + 1]) / 65535 * (cam.depth_far - cam.depth_near);
          if (tl < tf) { a[i + 3] = a[i + 3] * (255 - al) / 255; hit.add(L); }
        }
      }
    }
    fg.putImageData(d, 0, 0); front = [...hit];
  }
  ctx.drawImage(fc, ox, oy);
  if (S.mode === 'layers') {
    front = frontLayers();
    for (const L of front) ctx.drawImage(layerCanvas[L.name], L.x, L.y);
  }
  if (S.mode === 'layers' || S.mode === 'hybrid') {
    if (S.tint) for (const L of front) { ctx.save(); ctx.globalAlpha = 0.4; ctx.drawImage(tinted(L), L.x, L.y); ctx.restore(); }
  }
  if (S.zones) for (const zn in scene.zones) {
    const r = scene.zones[zn].rect, c = [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]];
    ctx.beginPath(); c.forEach(([x, y], k) => { const p = project(x, y, zoneZ(zn, x, y)); k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); });
    ctx.closePath(); ctx.strokeStyle = zn === f.zone ? '#ffe066' : '#39d0ff'; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = 'rgba(57,208,255,0.08)'; ctx.fill();
    for (const cc of circles(zn)) { ctx.beginPath(); for (let k = 0; k <= 24; k++) { const p = project(cc[0] + cc[2] * Math.cos(k / 24 * 6.283), cc[1] + cc[2] * Math.sin(k / 24 * 6.283), 0); k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); } ctx.strokeStyle = '#ff5d5d'; ctx.stroke(); }
  }
  if (S.zones && S.solid && solidView) { ctx.save(); ctx.globalAlpha = 0.45; ctx.drawImage(solidView, 0, 0); ctx.restore(); }
  if (S.prisms) for (const n in scene.objects) {
    const o = scene.objects[n]; if (n === 'ground') continue;
    for (const z of [o.z0, o.z1]) { ctx.beginPath(); o.footprint.forEach(([x, y], k) => { const p = project(x, y, z); k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); }); ctx.closePath(); ctx.strokeStyle = z === o.z0 ? '#ff9f1c' : '#ffd08a'; ctx.lineWidth = 2; ctx.stroke(); }
  }
  if (S.path.length && (S.zones || S.prisms)) { ctx.beginPath(); ctx.moveTo(px, py); for (const p of S.path) { const s = project(p.x, p.y, zoneZ(p.zone, p.x, p.y)); ctx.lineTo(s[0], s[1]); } ctx.strokeStyle = '#fff'; ctx.setLineDash([8, 6]); ctx.stroke(); ctx.setLineDash([]); }
  document.getElementById('mode').textContent = S.mode;
  document.getElementById('plate').textContent = cfg.plates[S.plate];
  document.getElementById('info').textContent = `${f.zone} (${f.x.toFixed(1)}, ${f.y.toFixed(1)}, z ${zf.toFixed(1)})  in front: ${front.map(L => L.name).join(', ') || '-'}`;
  fit(px, py);
}
const tintCache = {};
function tinted(L) {
  if (tintCache[L.name]) return tintCache[L.name];
  const c = document.createElement('canvas'); c.width = L.w; c.height = L.h; const g = c.getContext('2d');
  g.fillStyle = '#ff2d55'; g.fillRect(0, 0, L.w, L.h); g.globalCompositeOperation = 'destination-in'; g.drawImage(img[L.name], 0, 0);
  return tintCache[L.name] = c;
}
function fit(px, py) {
  const st = document.getElementById('stage'), k = Math.min(st.clientWidth / W, st.clientHeight / H) * S.zoom;
  let tx = (st.clientWidth - W * k) / 2, ty = (st.clientHeight - H * k) / 2;
  if (S.zoom > 1) { tx = Math.min(0, Math.max(st.clientWidth - W * k, st.clientWidth / 2 - px * k)); ty = Math.min(0, Math.max(st.clientHeight - H * k, st.clientHeight / 2 - py * k)); }
  cv.style.transform = `translate(${tx}px,${ty}px) scale(${k})`;
}

// ---- motion -------------------------------------------------------------------------------
function step(dt) {
  const f = S.fig; let left = 1.7 * dt * (q.has('fast') ? 3 : 1);
  while (S.path.length && left > 0) {
    const p = S.path[0], dx = p.x - f.x, dy = p.y - f.y, d = Math.hypot(dx, dy);
    if (d > 1e-6) {                              // facing, in screen terms
      const sxv = dx * CY + dy * SY, suv = (-dx * SY + dy * CY);
      f.face = Math.abs(sxv) > Math.abs(suv) * 0.8 ? (sxv > 0 ? 'right' : 'left') : (suv > 0 ? 'back' : 'front');
    }
    if (d <= left) { f.x = p.x; f.y = p.y; left -= d; f.zone = p.enter || p.zone; S.path.shift(); }
    else { f.x += dx / d * left; f.y += dy / d * left; f.zone = p.zone; left = 0; }
    f.walk += dt;
  }
  if (!S.path.length && S.tour) { const n = S.tour.shift(); if (n) S.path = route(n); else S.tour = null; }
}
const TOUR = [['road0', 0.6, 3.4], ['stair', -3.5, 3.3], ['gallery', -10, 3.2], ['under_gallery', -9, 3.2], ['square', -11.5, -4],
  ['shopfront', -19.5, 0.2], ['passage', -14.2, 8], ['alley', -8, 16.6], ['terrace1', 4, 14], ['terrace2', 4, 22.5],
  ['road0', 6, 4], ['square', 6.6, 0.4], ['square', 8.2, -3.5], ['square', -4, -3.2]].map(([zone, x, y]) => ({ zone, x, y }));

let last = 0;
function frame(ts) { const dt = Math.min(0.05, (ts - last) / 1000 || 0); last = ts; S.clock += dt; step(dt); draw(); requestAnimationFrame(frame); }

cv.addEventListener('click', e => {
  const r = cv.getBoundingClientRect(), g = pick((e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height);
  if (g) { S.tour = null; S.path = route(g); }
});
addEventListener('keydown', e => {
  const k = e.key.toLowerCase();
  if (k === 'm') S.mode = { hybrid: 'layers', layers: 'depth', depth: 'none', none: 'hybrid' }[S.mode];
  if (k === 'p') { S.plate = (S.plate + 1) % cfg.plates.length; bakeLayers(); }
  if (k === 't') S.tint = !S.tint;
  if (k === 'z') S.zones = !S.zones;
  if (k === 'f') S.prisms = !S.prisms;
  if (k === '2') S.zoom = S.zoom === 1 ? 2 : 1;
  if (k === 'r') S.tour = TOUR.slice();
  if (k === 's') S.shadow = !S.shadow;
  if (k === 'b') S.solid = !S.solid;
  if (k === 'a') S.anim = !S.anim;
});

(async function main() {
  scene = await (await fetch('geo/scene.json')).json();
  cfg = await (await fetch('layers/layers.json')).json();
  cam = scene.camera;
  const e = cam.elev_deg * Math.PI / 180, y = cam.yaw_deg * Math.PI / 180;
  CE = Math.cos(e); SE = Math.sin(e); CY = Math.cos(y); SY = Math.sin(y); TANE = Math.tan(e);
  scene.posts = [[-13, 2.3], [-10.7, 2.3], [-8.35, 2.3], [-6, 2.3], [-22, -0.94], [-16.8, -0.94]];
  for (let k = 0; k < cfg.plates.length; k++) img['plate' + k] = await load(`img/plate_${cfg.plates[k]}.jpg`);
  const grab = (im, w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); return g.getImageData(0, 0, w, h).data; };
  for (const L of cfg.layers) {
    img[L.name] = await load(L.file);
    layerData[L.name] = { alpha: grab(img[L.name], L.w, L.h), depth: grab(await load(L.depth), L.w, L.h) };
  }
  for (const n of ['front', 'back', 'left', 'right']) sprites[n] = await load(`figure/${n}.png`);
  spriteMeta = await fetch('figure/probe_sprites.json').then(r => r.ok ? r.json() : null).catch(() => null);
  const d = await load('geo/depth.png'), dc = document.createElement('canvas'); dc.width = W; dc.height = H;
  const dg = dc.getContext('2d', { willReadFrequently: true }); dg.drawImage(d, 0, 0); depth = dg.getImageData(0, 0, W, H).data;
  if (cfg.solid) { const m = await load(cfg.solid.file); if (m) { solid = grab(m, W, H); solidView = document.createElement('canvas'); solidView.width = W; solidView.height = H; const g = solidView.getContext('2d'); g.fillStyle = '#ff5d5d'; g.fillRect(0, 0, W, H); const d = g.getImageData(0, 0, W, H); for (let i = 0; i < d.data.length; i += 4) d.data[i + 3] = solid[i]; g.putImageData(d, 0, 0); } }
  for (const n in scene.suns) { const s = scene.suns[n], m = await load(s.map); s.data = grab(m, s.w, s.h); }
  for (const A of (await fetch('anim/anim.json').then(r => r.ok ? r.json() : []).catch(() => []))) {   // looping patches painted over the plate
    const mask = A.mask && await load(`anim/${A.name}/${A.mask}`); A.frames = []; A.plate = A.plate || cfg.plates[0];
    for (let k = 0; k < A.frames_n; k++) {
      const fr = await load(`anim/${A.name}/${String(k).padStart(2, '0')}.${A.ext}`), c = document.createElement('canvas'); c.width = A.w; c.height = A.h;
      const g = c.getContext('2d'); g.drawImage(fr, 0, 0);
      if (mask) { const mc = document.createElement('canvas'); mc.width = A.w; mc.height = A.h; const mg = mc.getContext('2d'); mg.drawImage(mask, 0, 0);
        const md = mg.getImageData(0, 0, A.w, A.h), id = g.getImageData(0, 0, A.w, A.h); for (let i = 0; i < md.data.length; i += 4) id.data[i + 3] = md.data[i]; g.putImageData(id, 0, 0); }
      A.frames.push(c);
    }
    anims.push(A);
  }
  if (q.has('plate')) S.plate = Math.max(0, cfg.plates.indexOf(q.get('plate')));
  bakeLayers();
  // hooks for scripted shots
  window.sim = {
    place(zone, x, y, face) { S.fig.zone = zone; S.fig.x = x; S.fig.y = y; if (face) S.fig.face = face; S.path = []; S.tour = null; draw(); const z = zoneZ(zone, x, y); return project(x, y, z); },
    set(o) { Object.assign(S, o); if ('plate' in o) bakeLayers(); draw(); },
    front() { return frontLayers().map(L => L.name); }, walk(zone, x, y) { S.path = route({ zone, x, y }); return S.path; }, state: S,
  };
  if (q.has('tour')) S.tour = TOUR.slice();
  if (q.has('still')) { draw(); document.title = 'ready'; } else { requestAnimationFrame(frame); document.title = 'ready'; }
})();
