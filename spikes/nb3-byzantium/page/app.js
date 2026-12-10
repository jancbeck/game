// Painted scene test page, second version.
// ONE shadowless painting per scene. Everything that changes is laid on live:
//   occlusion   per figure pixel: a layer's alpha matte says WHERE an object is, its box proxy HOW FAR
//   shadows     a sun depth map rasterised here from the box model's faces, for any sun; soft edges
//               grow with the distance to what casts them; the figure casts its own silhouette
//   time, weather, night   colour grading (multiply), rain streaks, a hand lamp as a pool of light
//   patches     painted pieces over the plate (anim.json): "normal" (graded like the plate),
//               "emissive" (flames, drawn after grading), "add" (light only, added after grading)
//   walking     walk.json from walkmask.py: where the figure may stand, and where zones connect
'use strict';
const FIG_H = 1.8, SCREEN_W = 2560, SCREEN_H = 1440;
const q = new URLSearchParams(location.search);
let BASE = q.get('scene') ? `scenes/${q.get('scene')}/` : '';
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
let W = 2560, H = 1440;
const S = { occl: q.get('occl') || 'hybrid', shadow: !q.has('noshadow'), anim: !q.has('noanim'), time: +(q.get('time') || 15), weather: q.get('weather') || 'clear', day: 'stopped', cloud: 0, rainAmt: 0, wet: 0, mesh: false,
            lamp: 'auto', figure: q.get('figure') || '3d', tint: false, walkview: false, boxes: false, zoom: 1, clock: 0, groups: {},
            fig: { zone: 'square', x: -4, y: -3.2, face: 'front', heading: -1.57, walk: 0, dist: 0, moving: false }, path: [], tour: null };
let scene, cfg, cam, depth, walk, walkView, CE, SE, CY, SY;
const img = {}, layerData = {}, sprites = {}, anims = [];
let meshes = [];
let spriteAnim = null, sun = null, shadowKey = '', shadowDirtyAt = 0, shadowFine = true;

async function load(src) {       // through fetch and a blob address, so pixels can be read in a sandboxed frame
  try {
    const r = await fetch(src); if (!r.ok) return null;
    const u = URL.createObjectURL(await r.blob());
    return await new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = u; });
  } catch (e) { return null; }
}
const getJSON = (src) => fetch(src).then(r => r.ok ? r.json() : null).catch(() => null);
function canvas(w, h, read) { const c = document.createElement('canvas'); c.width = w; c.height = h; return [c, c.getContext('2d', read ? { willReadFrequently: true } : undefined)]; }
function grab(im, w, h) { const [, g] = canvas(w, h, true); g.drawImage(im, 0, 0, w, h); return g.getImageData(0, 0, w, h).data; }

// ---- camera maths -------------------------------------------------------------------------
function project(x, y, z) {
  const sx = x * CY + y * SY, dh = -x * SY + y * CY;
  return [(sx - cam.sx0) * cam.px_per_m, H - (dh * SE + z * CE - cam.su0) * cam.px_per_m, dh * CE - z * SE];
}
function unproject(px, py, z) {
  const sx = px / cam.px_per_m + cam.sx0, dh = ((H - py) / cam.px_per_m + cam.su0 - z * CE) / SE;
  return [sx * CY - dh * SY, sx * SY + dh * CY];
}
function depthAt(px, py) {
  px = Math.max(0, Math.min(W - 1, px | 0)); py = Math.max(0, Math.min(H - 1, py | 0));
  const i = (py * W + px) * 4;
  return cam.depth_near + (depth[i] * 256 + depth[i + 1]) / 65535 * (cam.depth_far - cam.depth_near);
}
function worldAt(px, py, out) {   // the box model's surface under a frame pixel
  const t = depthAt(px, py), sx = px / cam.px_per_m + cam.sx0, su = (H - py) / cam.px_per_m + cam.su0;
  const dh = su * SE + t * CE; out[0] = sx * CY - dh * SY; out[1] = sx * SY + dh * CY; out[2] = su * CE - t * SE; return out;
}
function zoneZ(zn, x, y) {
  const z = scene.zones[zn];
  if (!z.ramp) return z.z;
  const [ax, a0, z0, a1, z1] = z.ramp, a = ax === 'x' ? x : y;
  return z0 + Math.min(1, Math.max(0, (a - a0) / (a1 - a0))) * (z1 - z0);
}
function inRect(r, x, y, m = 0) { return x >= r[0] - m && x <= r[1] + m && y >= r[2] - m && y <= r[3] + m; }

// ---- walking: the grids of walk.json -------------------------------------------------------
function blocked(zn, x, y) {
  const g = walk.zones[zn]; if (!g) return false;
  const i = Math.round((x - g.x0) / g.cell), j = Math.round((y - g.y0) / g.cell);
  if (i < 0 || j < 0 || i >= g.nx || j >= g.ny) return true;
  return g.b[j * g.nx + i] === 1;
}
function pick(px, py) {
  let best = null;
  for (const zn in scene.zones) {
    const r = scene.zones[zn].rect;
    let z = zoneZ(zn, (r[0] + r[1]) / 2, (r[2] + r[3]) / 2), x, y;
    for (let k = 0; k < 24; k++) { [x, y] = unproject(px, py, z); z = zoneZ(zn, x, y); }
    if (!inRect(r, x, y)) continue;
    const t = project(x, y, z)[2], visible = t < depthAt(px, py) + 0.7;
    const score = (visible ? 0 : 1000) + t;
    if (!best || score < best.score) best = { zone: zn, x, y, score };
  }
  if (!best) {                    // a click outside every zone: the nearest zone on the ground
    let d0 = 1e9; const [x, y] = unproject(px, py, 0);
    for (const zn in scene.zones) { const r = scene.zones[zn].rect, cx = Math.max(r[0], Math.min(r[1], x)), cy = Math.max(r[2], Math.min(r[3], y)), d = Math.hypot(cx - x, cy - y); if (d < d0) { d0 = d; best = { zone: zn, x: cx, y: cy }; } }
  }
  if (best) [best.x, best.y] = nearestFree(best.zone, [best.x, best.y]);
  return best;
}
function gates(a, b) { return walk.gates[`${a}|${b}`] || walk.gates[`${b}|${a}`] || []; }
function neighbours(zn) {
  return scene.links.filter(l => (l[0] === zn || l[1] === zn) && gates(l[0], l[1]).length).map(l => l[0] === zn ? l[1] : l[0]);
}
function gate(a, b, from, aim) {   // the checked crossing that makes the shortest way from here to where he is going
  let best = null, d0 = 1e9;
  for (const g of gates(a, b)) { const d = Math.hypot(g[0] - from[0], g[1] - from[1]) + Math.hypot(g[0] - aim[0], g[1] - aim[1]); if (d < d0) { d0 = d; best = g; } }
  return best;
}
function crossing(a, b, at, aim) {  // where the straight line to the goal leaves zone a into zone b, if the ground is free and level on both sides
  const ra = scene.zones[a].rect, rb = scene.zones[b].rect, n = Math.ceil(Math.hypot(aim[0] - at[0], aim[1] - at[1]) / 0.1);
  let prev = at;
  for (let k = 1; k <= n; k++) {
    const p = [lerp(at[0], aim[0], k / n), lerp(at[1], aim[1], k / n)];
    if (!inRect(ra, p[0], p[1])) {
      if (!inRect(rb, p[0], p[1], 0.05)) return null;
      const pa = clampTo(a, prev), pb = clampTo(b, p);
      for (const d of [0, 0.25, 0.5]) { const qa = [pa[0] - (p[0] - prev[0]) * d * 10, pa[1] - (p[1] - prev[1]) * d * 10], qb = [pb[0] + (p[0] - prev[0]) * d * 10, pb[1] + (p[1] - prev[1]) * d * 10]; if ((inRect(ra, qa[0], qa[1]) && blocked(a, qa[0], qa[1])) || (inRect(rb, qb[0], qb[1]) && blocked(b, qb[0], qb[1]))) return null; }
      if (Math.abs(zoneZ(a, pa[0], pa[1]) - zoneZ(b, pb[0], pb[1])) > 0.15) return null;
      return [pa, pb];
    }
    prev = p;
  }
  return null;
}
function clampTo(zn, p) { const r = scene.zones[zn].rect; return [Math.max(r[0], Math.min(r[1], p[0])), Math.max(r[2], Math.min(r[3], p[1]))]; }
function freeLine(zn, a, b) {
  const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1);
  for (let k = 1; k < n; k++) { const u = k / n; if (blocked(zn, a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)) return false; }
  return true;
}
function nearestFree(zn, p) {
  p = clampTo(zn, p);
  if (!blocked(zn, p[0], p[1])) return p;
  const r = scene.zones[zn].rect;
  for (let rad = 0.125; rad < 8; rad += 0.125) for (let k = 0; k < 32; k++) {
    const x = p[0] + rad * Math.cos(k / 32 * 6.283), y = p[1] + rad * Math.sin(k / 32 * 6.283);
    if (inRect(r, x, y) && !blocked(zn, x, y)) return [x, y];
  }
  return p;
}
function pathIn(zn, a, b) {      // a way from a to b inside one zone, around whatever is blocked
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
    const aim = [goal.x, goal.y], cr = crossing(chain[k], chain[k + 1], at, aim); let ga, gb;
    if (cr) [ga, gb] = cr; else { const g = gate(chain[k], chain[k + 1], at, aim); ga = nearestFree(chain[k], g); gb = nearestFree(chain[k + 1], g); }
    for (const p of pathIn(chain[k], at, ga)) pts.push({ x: p[0], y: p[1], zone: chain[k] });
    pts.push({ x: gb[0], y: gb[1], zone: chain[k], enter: chain[k + 1] }); at = gb;
  }
  for (const p of pathIn(goal.zone, at, [goal.x, goal.y])) pts.push({ x: p[0], y: p[1], zone: goal.zone });
  return pts;
}

// ---- time of day, weather ------------------------------------------------------------------
const lerp = (a, b, u) => a + (b - a) * u, clamp01 = u => Math.max(0, Math.min(1, u)), smooth = (a, b, x) => { const u = clamp01((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const GRADE = [[0, [0.035, 0.045, 0.085]], [4.6, [0.035, 0.045, 0.085]], [5.8, [0.50, 0.44, 0.52]], [7, [0.96, 0.86, 0.76]], [9.5, [1, 0.98, 0.94]], [13, [1, 1, 1]],
  [16.5, [1, 0.96, 0.88]], [18.6, [1, 0.80, 0.60]], [19.7, [0.62, 0.52, 0.62]], [20.6, [0.22, 0.25, 0.42]], [21.6, [0.035, 0.045, 0.085]], [24, [0.035, 0.045, 0.085]]];
// Weather is two amounts that ease towards what the chosen weather asks for: rain starts within
// seconds, the sky closes over a longer time, the ground gets wet slowly and dries more slowly.
const WEATHER = { clear: [0, 0], shower: [0.2, 1], overcast: [1, 0], rain: [1, 1] };
function gradeNow() {
  let k = 0; while (k < GRADE.length - 2 && GRADE[k + 1][0] <= S.time) k++;
  const [t0, a] = GRADE[k], [t1, b] = GRADE[k + 1], u = clamp01((S.time - t0) / (t1 - t0));
  let c = [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
  if (S.cloud > 0.001) { const g = (c[0] + c[1] + c[2]) / 3, m = lerp(1, 0.86 - 0.14 * S.rainAmt, S.cloud), d = 0.6 * S.cloud; c = [lerp(c[0], g, d) * m, lerp(c[1], g, d) * m, lerp(c[2], g, d) * (m + 0.04 * S.cloud)]; }
  return c;
}
function sunAt(time) {            // where the sun stands: east in the morning, south at noon, west in the evening
  const f = (time - 6) / 14; if (f <= 0 || f >= 1) return null;
  const az = (360 - 180 * f) * Math.PI / 180, el = 55 * Math.sin(Math.PI * f) * Math.PI / 180;
  return { L: [Math.cos(az) * Math.cos(el), Math.sin(az) * Math.cos(el), Math.sin(el)], el: el * 180 / Math.PI, key: `${az.toFixed(3)}|${el.toFixed(3)}` };
}
// In "steps" the sun jumps once an hour and the shadows fade over, so nobody sees a shadow crawl.
const sunTime = () => S.day === 'steps' ? Math.floor(S.time) + 0.5 : S.time;
const sunStrength = (s) => s ? smooth(3, 13, s.el) * lerp(1, 0.2 - 0.12 * S.rainAmt, S.cloud) : 0;
const darkness = () => { const g = gradeNow(); return clamp01((0.75 - (g[0] + g[1] + g[2]) / 3) / 0.6); };
const lampLevel = () => S.lamp === 'off' ? 0 : S.lamp === 'on' ? 1 : smooth(0.04, 0.45, darkness());   // the hand lamp fades with the daylight instead of switching

// ---- what each frame pixel shows: surface, face and layer ----------------------------------------
// Rasterised here from the box model's faces at half size. A prop's box counts only where the prop's
// painted matte covers the pixel: next to the painted leaves the pixel is the ground behind, not the
// crown's box, so a building's shadow falls there as it should.
const RQ = 2; let recv = null, PROPS = new Set();
function rasterFaces(test, w, h, tb, fb) {
  for (let fi = 0; fi < scene.faces.length; fi++) {
    const [lay, pts] = scene.faces[fi]; if (!test(lay)) continue;
    const n = pts.length, X = new Float64Array(n), Y = new Float64Array(n), T = new Float64Array(n); let ya = 1e9, yb = -1e9;
    for (let k = 0; k < n; k++) { const p = project(pts[k][0], pts[k][1], pts[k][2]); X[k] = p[0] / RQ; Y[k] = p[1] / RQ; T[k] = p[2]; ya = Math.min(ya, Y[k]); yb = Math.max(yb, Y[k]); }
    let bestDen = 0, A = 0, B = 0;
    for (let k = 1; k + 1 < n; k++) {
      const ax = X[k] - X[0], ay = Y[k] - Y[0], at = T[k] - T[0], bx = X[k + 1] - X[0], by = Y[k + 1] - Y[0], bt = T[k + 1] - T[0], den = ax * by - ay * bx;
      if (Math.abs(den) > Math.abs(bestDen)) { bestDen = den; A = (at * by - ay * bt) / den; B = (ax * bt - at * bx) / den; }
    }
    if (Math.abs(bestDen) < 1e-6) continue;
    const C = T[0] - A * X[0] - B * Y[0];
    for (let py = Math.max(0, Math.ceil(ya - 0.5)); py <= Math.min(h - 1, Math.floor(yb - 0.5)); py++) {
      const yy = py + 0.5; let xa = 1e9, xb = -1e9;
      for (let k = 0; k < n; k++) { const m = (k + 1) % n; if ((Y[k] <= yy) === (Y[m] <= yy)) continue; const xx = X[k] + (yy - Y[k]) / (Y[m] - Y[k]) * (X[m] - X[k]); xa = Math.min(xa, xx); xb = Math.max(xb, xx); }
      for (let px = Math.max(0, Math.ceil(xa - 0.5)); px <= Math.min(w - 1, Math.floor(xb - 0.5)); px++) { const t = A * (px + 0.5) + B * yy + C, i = py * w + px; if (t < tb[i]) { tb[i] = t; fb[i] = fi; } }
    }
  }
}
function buildRecv() {
  const w = Math.ceil(W / RQ), h = Math.ceil(H / RQ), t = new Float32Array(w * h).fill(1e9), face = new Int32Array(w * h).fill(-1), tp = new Float32Array(w * h).fill(1e9), fp = new Int32Array(w * h).fill(-1);
  const layerOf = {}; for (const L of cfg.layers) for (const p of (L.prisms || [L.name])) layerOf[p] = L;
  PROPS = new Set(); for (const L of cfg.layers) if (L.height_m != null || ['fountain', 'cart', 'jars', 'tree', 'awning', 'screen'].includes(L.name)) for (const p of (L.prisms || [L.name])) PROPS.add(p);
  rasterFaces(l => !PROPS.has(l), w, h, t, face); rasterFaces(l => PROPS.has(l), w, h, tp, fp);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const k = j * w + i; if (fp[k] < 0 || tp[k] >= t[k]) continue;
    const L = layerOf[scene.faces[fp[k]][0]]; let on = !L;
    if (L) { const lx = i * RQ - L.x, ly = j * RQ - L.y; on = lx >= 0 && ly >= 0 && lx < L.w && ly < L.h && layerData[L.name].alpha[(ly * L.w + lx) * 4 + 3] > 90; }
    if (on) { t[k] = tp[k]; face[k] = fp[k]; }
  }
  const N = scene.faces.map(([, p]) => {        // unit normal of every face (Newell), turned towards the camera
    let x = 0, y = 0, z = 0; for (let k = 0; k < p.length; k++) { const a = p[k], b = p[(k + 1) % p.length]; x += (a[1] - b[1]) * (a[2] + b[2]); y += (a[2] - b[2]) * (a[0] + b[0]); z += (a[0] - b[0]) * (a[1] + b[1]); }
    const n = Math.hypot(x, y, z) || 1; x /= n; y /= n; z /= n;
    const vx = -SY * CE, vy = CY * CE, vz = -SE; if (x * vx + y * vy + z * vz > 0) { x = -x; y = -y; z = -z; }
    return [x, y, z];
  });
  recv = { w, h, t, face, N };
}
function recvAt(px, py, out) {     // world point under a frame pixel; returns the face index or -1
  const i = Math.min(recv.h - 1, Math.max(0, (py / RQ) | 0)) * recv.w + Math.min(recv.w - 1, Math.max(0, (px / RQ) | 0)), t = recv.t[i];
  if (t > 1e8) return -1;
  const sx = px / cam.px_per_m + cam.sx0, su = (H - py) / cam.px_per_m + cam.su0, dh = su * SE + t * CE;
  out[0] = sx * CY - dh * SY; out[1] = sx * SY + dh * CY; out[2] = su * CE - t * SE; return recv.face[i];
}

// ---- the sun's depth map, rasterised from the box model's faces ------------------------------
const SUN_RES = 20;
function buildSun(L) {
  const f = [-L[0], -L[1], -L[2]]; let r = [f[1], -f[0], 0]; const rn = Math.hypot(r[0], r[1]); r = [r[0] / rn, r[1] / rn, 0];
  const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const [lay, pts] of scene.faces) if (lay !== 'plate') for (const p of pts) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }
  x0 -= 8; x1 += 8; y0 -= 8; y1 += 8;
  let r0 = 1e9, r1 = -1e9, u0 = 1e9, u1 = -1e9;
  for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [0, 14]) { const a = x * r[0] + y * r[1], b = x * u[0] + y * u[1] + z * u[2]; r0 = Math.min(r0, a); r1 = Math.max(r1, a); u0 = Math.min(u0, b); u1 = Math.max(u1, b); }
  const w = Math.ceil((r1 - r0) * SUN_RES) + 1, h = Math.ceil((u1 - u0) * SUN_RES) + 1, zb = new Float32Array(w * h).fill(1e9);
  const put = (pts) => {
    const n = pts.length, X = new Float64Array(n), Y = new Float64Array(n), T = new Float64Array(n);
    let ya = 1e9, yb = -1e9;
    for (let k = 0; k < n; k++) { const p = pts[k]; X[k] = (p[0] * r[0] + p[1] * r[1] - r0) * SUN_RES; Y[k] = (p[0] * u[0] + p[1] * u[1] + p[2] * u[2] - u0) * SUN_RES; T[k] = p[0] * f[0] + p[1] * f[1] + p[2] * f[2]; ya = Math.min(ya, Y[k]); yb = Math.max(yb, Y[k]); }
    let bestDen = 0, A = 0, B = 0;
    for (let k = 1; k + 1 < n; k++) {
      const ax = X[k] - X[0], ay = Y[k] - Y[0], at = T[k] - T[0], bx = X[k + 1] - X[0], by = Y[k + 1] - Y[0], bt = T[k + 1] - T[0], den = ax * by - ay * bx;
      if (Math.abs(den) > Math.abs(bestDen)) { bestDen = den; A = (at * by - ay * bt) / den; B = (ax * bt - at * bx) / den; }
    }
    if (Math.abs(bestDen) < 1e-6) return;                   // seen edge-on by the sun
    const C = T[0] - A * X[0] - B * Y[0];
    for (let py = Math.max(0, Math.ceil(ya - 0.5)); py <= Math.min(h - 1, Math.floor(yb - 0.5)); py++) {
      const yy = py + 0.5; let xa = 1e9, xb = -1e9;
      for (let k = 0; k < n; k++) {
        const m = (k + 1) % n; if ((Y[k] <= yy) === (Y[m] <= yy)) continue;
        const xx = X[k] + (yy - Y[k]) / (Y[m] - Y[k]) * (X[m] - X[k]); xa = Math.min(xa, xx); xb = Math.max(xb, xx);
      }
      for (let px = Math.max(0, Math.ceil(xa - 0.5)); px <= Math.min(w - 1, Math.floor(xb - 0.5)); px++) {
        const t = A * (px + 0.5) + B * yy + C, i = py * w + px; if (t < zb[i]) zb[i] = t;
      }
    }
  };
  const meshed = new Set(meshes.map(m => m.layer));       // a prop with a mesh casts with the mesh, not with its box
  for (const [lay, pts] of scene.faces) if (!meshed.has(lay)) put(pts);
  for (const m of meshes) for (const tri of m.tris) put(tri);
  return { L, f, r, u, r0, u0, w, h, zb };
}
function sunDepth(s, x, y, z) {
  const lx = ((x * s.r[0] + y * s.r[1] - s.r0) * SUN_RES) | 0, ly = ((x * s.u[0] + y * s.u[1] + z * s.u[2] - s.u0) * SUN_RES) | 0;
  return (lx < 0 || ly < 0 || lx >= s.w || ly >= s.h) ? 1e9 : s.zb[ly * s.w + lx];
}
function lit(s, x, y, z, bias) { return sunDepth(s, x, y, z) >= x * s.f[0] + y * s.f[1] + z * s.f[2] - bias; }

// Shadows of the box model on everything: how much sun each pixel gets, 0..1. The edge is sharp
// near what casts it and soft far from it. A face turned away from the sun is dark without asking
// the depth map, which also keeps a low sun from speckling walls and roofs.
const TAPS = [[0.53, 0.27], [-0.31, 0.61], [-0.69, -0.12], [0.14, -0.71], [0.87, -0.32], [-0.52, -0.66], [0.33, 0.86], [-0.91, 0.36], [0.06, 0.18], [0.61, -0.78], [-0.18, -0.29], [-0.44, 0.93]];
const TONE = [0.50, 0.53, 0.64];
function shadowJob(s, scale) {     // the shadow picture for one sun, worked out a slice at a time so a moving sun never drops to a coarse picture
  const w = Math.ceil(W / scale), h = Math.ceil(H / scale), [c, g] = canvas(w, h), im = g.createImageData(w, h), a = im.data, P = [0, 0, 0], Lf = new Float32Array(w * h).fill(1);
  const zb = s.zb, sw = s.w, sh = s.h, L = s.L;
  let j = 0; const job = { out: null, step(ms) { const t0 = performance.now();
  for (; j < h; j++) { if (ms && (j & 3) === 0 && performance.now() - t0 > ms) return false; for (let i = 0; i < w; i++) {
    const o = (j * w + i) * 4; let l = 1; const fi = recvAt(i * scale + scale / 2, j * scale + scale / 2, P);
    if (fi >= 0) {
      const n = recv.N[fi], nl = n[0] * L[0] + n[1] * L[1] + n[2] * L[2], face = smooth(0.0, 0.14, nl);
      if (face <= 0) l = 0; else {
        const lx = (P[0] * s.r[0] + P[1] * s.r[1] - s.r0) * SUN_RES, ly = (P[0] * s.u[0] + P[1] * s.u[1] + P[2] * s.u[2] - s.u0) * SUN_RES;
        const rd = P[0] * s.f[0] + P[1] * s.f[1] + P[2] * s.f[2] - Math.min(0.9, 0.10 + 0.09 * Math.sqrt(Math.max(0, 1 - nl * nl)) / Math.max(nl, 0.08));
        let nb = 0, sb = 0;
        for (let k = 0; k < 12; k += 2) {
          const x = (lx + TAPS[k][0] * 7) | 0, y = (ly + TAPS[k][1] * 7) | 0; if (x < 0 || y < 0 || x >= sw || y >= sh) continue;
          const t = zb[y * sw + x]; if (t < rd) { nb++; sb += t; }
        }
        const x = lx | 0, y = ly | 0, tc = (x < 0 || y < 0 || x >= sw || y >= sh) ? 1e9 : zb[y * sw + x];
        if (tc < rd) { nb++; sb += tc; }
        if (nb) {
          const rad = Math.max(0.9, Math.min(11, (rd - sb / nb) * 0.05 * SUN_RES)); let m = 0;
          for (let k = 0; k < 12; k++) { const x2 = (lx + TAPS[k][0] * rad) | 0, y2 = (ly + TAPS[k][1] * rad) | 0; if (x2 < 0 || y2 < 0 || x2 >= sw || y2 >= sh || zb[y2 * sw + x2] >= rd) m++; }
          l = m / 12;
        }
        l *= face;
      }
    }
    Lf[j * w + i] = l;
    a[o] = 255 * lerp(TONE[0], 1, l); a[o + 1] = 255 * lerp(TONE[1], 1, l); a[o + 2] = 255 * lerp(TONE[2], 1, l); a[o + 3] = 255;
  }
  }
  g.putImageData(im, 0, 0); job.out = { c, L: Lf, w, h, scale, sun: s }; return true; } };
  return job;
}
function buildShadows(s, scale) { const jb = shadowJob(s, scale); jb.step(0); return jb.out; }
// The shadow picture at full strength per sun; its strength (clouds, low sun) and the fade from one
// hour's sun to the next are mixed into a second canvas, which is what gets multiplied on the plate.
let shNow = null, shPrev = null, shFade = 1, shFadeT = 4, shJob = null, timeSeen = -1, timeMovedAt = 0, mixC = null, mixG = null, sunStr = 0;
function updateShadows(now, dt) {
  if (S.time !== timeSeen) { timeSeen = S.time; timeMovedAt = now; }
  const moving = S.day === 'smooth' || now - timeMovedAt < 300;       // while the time moves the sun goes in steps of ten minutes, each faded in
  const tq = S.day === 'steps' ? Math.floor(S.time) + 0.5 : moving ? Math.round(S.time * 6) / 6 : S.time;
  const s0 = S.shadow && (sunAt(tq) || sunAt(S.time)); sunStr = sunStrength(S.shadow && sunAt(S.time));
  if (!s0 || sunStr < 0.015) { sun = null; shNow = shPrev = shJob = null; shadowKey = ''; return; }
  if (s0.key !== shadowKey) {
    if (!shNow || shadowKey === '' || shadowDirtyAt === -1e9) { sun = buildSun(s0.L); shNow = buildShadows(sun, RQ); shPrev = shJob = null; shFade = 1; shadowKey = s0.key; }
    else if (!shJob) { shJob = shadowJob(buildSun(s0.L), RQ); shJob.key = s0.key; }
  }
  shadowDirtyAt = 0;
  if (shJob && shJob.step(7)) { shPrev = shNow; shNow = shJob.out; sun = shNow.sun; shFade = 0; shFadeT = S.day === 'steps' ? 4 : 0.35; shadowKey = shJob.key; shJob = null; }
  if (shFade < 1) { shFade = Math.min(1, shFade + dt / shFadeT); if (shFade >= 1) shPrev = null; }
  const w = Math.ceil(W / RQ), h = Math.ceil(H / RQ); if (!mixC || mixC.width !== w || mixC.height !== h) [mixC, mixG] = canvas(w, h);
  mixG.globalAlpha = 1; mixG.fillStyle = '#fff'; mixG.fillRect(0, 0, w, h); mixG.imageSmoothingQuality = 'high';
  // one shadow picture fades into the next at full strength, then the whole is thinned to the sun's strength: a true dissolve, nothing gets lighter on the way
  if (shPrev) { mixG.drawImage(shPrev.c, 0, 0, w, h); mixG.globalAlpha = shFade * shFade * (3 - 2 * shFade); mixG.drawImage(shNow.c, 0, 0, w, h); }
  else mixG.drawImage(shNow.c, 0, 0, w, h);
  mixG.globalAlpha = 1 - sunStr; mixG.fillRect(0, 0, w, h);
  mixG.globalAlpha = 1;
}
function envLight(px, py) {        // how much sun the ground at a pixel gets (1 = full sun), from the shadow picture
  if (!shNow) return 1; const i = Math.min(shNow.h - 1, Math.max(0, (py / shNow.scale) | 0)) * shNow.w + Math.min(shNow.w - 1, Math.max(0, (px / shNow.scale) | 0));
  return shNow.L[i];
}

// The figure's shadow, from the sun or from a lamp that stands somewhere. For every frame pixel
// near the figure: go from the surface towards the light and see whether the figure's silhouette
// (turned to face the light) is in the way. The shadow is sharp at the feet and wider and fainter
// towards the head. It is mixed with the buildings' shadow as "the darker of the two", so nothing
// is cut where the two meet.
const [shc, shg] = canvas(8, 8);
function boxBlur(src, w, h, r) {
  if (r < 1) return src; const tmp = new Float32Array(w * h), out = new Float32Array(w * h), n = 2 * r + 1;
  for (let y = 0; y < h; y++) { let acc = 0; const o = y * w; for (let x = -r; x <= r; x++) acc += src[o + Math.min(w - 1, Math.max(0, x))]; for (let x = 0; x < w; x++) { tmp[o + x] = acc / n; acc += src[o + Math.min(w - 1, x + r + 1)] - src[o + Math.max(0, x - r)]; } }
  for (let x = 0; x < w; x++) { let acc = 0; for (let y = -r; y <= r; y++) acc += tmp[Math.min(h - 1, Math.max(0, y)) * w + x]; for (let y = 0; y < h; y++) { out[y * w + x] = acc / n; acc += tmp[Math.min(h - 1, y + r + 1) * w + x] - tmp[Math.max(0, y - r) * w + x]; } }
  return out;
}
function castShadow(light, fa, F, strength, tone, useEnv) {
  const ppm = cam.px_per_m, Q = 2;                       // worked out at half size: it is blurred anyway
  let hx, hy, reach;                                     // horizontal direction from the figure towards the light
  if (light.L) { const ce = Math.hypot(light.L[0], light.L[1]); hx = light.L[0] / ce; hy = light.L[1] / ce; reach = Math.min(8, (FIG_H + 1) / Math.max(0.12, light.L[2] / ce)); }
  else { const dx = light.pos[0] - F[0], dy = light.pos[1] - F[1], d = Math.hypot(dx, dy); if (d < 0.35) return; hx = dx / d; hy = dy / d; const up = light.pos[2] - F[2] - FIG_H; reach = up > 0.1 ? Math.min(6, FIG_H * d / up + 0.5) : 6; }
  let rx = -hy, ry = hx; if (rx * CY + ry * SY < 0) { rx = -rx; ry = -ry; }
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const d of [-0.3, reach]) for (const dz of [-3, FIG_H]) for (const w of [-0.9, 0.9]) {
    const p = project(F[0] - hx * d + rx * w, F[1] - hy * d + ry * w, F[2] + dz);
    x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]);
  }
  x0 = Math.max(0, Math.floor(x0 / Q)); y0 = Math.max(0, Math.floor(y0 / Q)); x1 = Math.min(Math.ceil(W / Q), Math.ceil(x1 / Q)); y1 = Math.min(Math.ceil(H / Q), Math.ceil(y1 / Q));
  if (x1 <= x0 || y1 <= y0) return;
  const w = x1 - x0, h = y1 - y0, K = new Float32Array(w * h), HQ = new Float32Array(w * h), P = [0, 0, 0]; let any = false;
  for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
    if (recvAt((x0 + X) * Q + 1, (y0 + Y) * Q + 1, P) < 0) continue;
    let Dx, Dy, Dz; if (light.L) { Dx = light.L[0]; Dy = light.L[1]; Dz = light.L[2]; } else { Dx = light.pos[0] - P[0]; Dy = light.pos[1] - P[1]; Dz = light.pos[2] - P[2]; }
    const den = Dx * hx + Dy * hy; if (den < 1e-4) continue;
    const s = ((F[0] - P[0]) * hx + (F[1] - P[1]) * hy) / den; if (s < 0.02 || (!light.L && s > 1)) continue;
    const hq = P[2] + Dz * s - F[2], i = Y * w + X; HQ[i] = Math.max(0, Math.min(FIG_H, hq));
    if (hq < -0.02 || hq > FIG_H + 0.6) continue;
    const lat = (P[0] + Dx * s - F[0]) * rx + (P[1] + Dy * s - F[1]) * ry, u = Math.round(FX + lat * ppm * FQ), v = Math.round(FY - hq * CE * ppm * FQ);
    if (u < 0 || u >= FW || v < 0 || v >= FH) continue;
    let al = fa[(v * FW + u) * 4 + 3];
    if (!light.L && hq < 0.95) { const g = Math.round(0.13 * ppm * FQ), r0 = (v * FW) * 4 + 3; al = Math.max(al, Math.min(fa[r0 + Math.max(0, u - g) * 4], fa[r0 + Math.min(FW - 1, u + g) * 4])); }   // a lamp: the gap between the legs is closed, so they throw one shadow, not two streaks
    if (!al) continue;
    K[i] = al / 255 * (1 - 0.35 * clamp01(hq / FIG_H)); any = true;
    if (!light.L) { const dd = Math.hypot(P[0] - F[0], P[1] - F[1]); K[i] *= 1 - 0.85 * smooth(1.0, 5.5, dd); HQ[i] = FIG_H * clamp01(dd / 2.2); }   // a lamp's shadow: soft and short, so legs do not throw separate streaks
  }
  if (!any) return;
  const br = light.L ? [1, 2, 4] : [1, 3, 5], B1 = boxBlur(K, w, h, br[0]), B2 = boxBlur(K, w, h, br[1]), B3 = boxBlur(K, w, h, br[2]);
  const im = shg.createImageData(w, h), a = im.data;
  for (let i = 0; i < w * h; i++) {
    const t = HQ[i] / FIG_H * 2, k = (t < 1 ? lerp(B1[i], B2[i], t) : lerp(B2[i], B3[i], t - 1)) * strength; let m = 1;
    if (k > 0.004) {
      if (useEnv) { const e = lerp(1, envLight(((i % w) + x0) * Q, (((i / w) | 0) + y0) * Q), sunStr), both = Math.min(e, 1 - k * sunStr); m = e > 0.001 ? both / e : 1; a[i * 4] = 255 * lerp(tone[0], 1, both) / lerp(tone[0], 1, e); a[i * 4 + 1] = 255 * lerp(tone[1], 1, both) / lerp(tone[1], 1, e); a[i * 4 + 2] = 255 * lerp(tone[2], 1, both) / lerp(tone[2], 1, e); }
      else { a[i * 4] = 255 * lerp(1, tone[0], k); a[i * 4 + 1] = 255 * lerp(1, tone[1], k); a[i * 4 + 2] = 255 * lerp(1, tone[2], k); }
    } else { a[i * 4] = a[i * 4 + 1] = a[i * 4 + 2] = 255; }
    a[i * 4 + 3] = 255;
  }
  if (shc.width < w || shc.height < h) { shc.width = Math.max(shc.width, w); shc.height = Math.max(shc.height, h); }
  shg.putImageData(im, 0, 0);
  ctx.save(); ctx.globalCompositeOperation = 'multiply'; ctx.imageSmoothingQuality = 'high'; ctx.drawImage(shc, 0, 0, w, h, x0 * Q, y0 * Q, w * Q, h * Q); ctx.restore();
}
function shadeFigure(s, d, F) {      // the figure itself goes dark where it stands in a building's shadow
  const a = d.data; let rx = -s.L[1], ry = s.L[0]; const n = Math.hypot(rx, ry); rx /= n; ry /= n;
  const c = new Float32Array(FH), tone = [lerp(1, TONE[0], sunStr), lerp(1, TONE[1], sunStr), lerp(1, TONE[2], sunStr)];
  for (let v = 0; v < FH; v++) {
    const h = Math.max(0, FY - v) / (cam.px_per_m * CE * FQ);
    for (const w of [-0.24, -0.12, 0, 0.12, 0.24]) if (lit(s, F[0] + rx * w, F[1] + ry * w, F[2] + h, 0.25)) c[v] += 0.2;
  }
  for (let v = 0; v < FH; v++) {
    let m = 0, n2 = 0; for (let k = Math.max(0, v - 28); k <= Math.min(FH - 1, v + 28); k++) { m += c[k]; n2++; }
    const l = m / n2; if (l > 0.995) continue;
    const kr = lerp(Math.min(1, tone[0] * 1.12), 1, l), kg = lerp(Math.min(1, tone[1] * 1.12), 1, l), kb = lerp(Math.min(1, tone[2] * 1.12), 1, l);
    for (let u = 0; u < FW; u++) { const i = (v * FW + u) * 4; if (!a[i + 3]) continue; a[i] *= kr; a[i + 1] *= kg; a[i + 2] *= kb; }
  }
}

// ---- lamps: light that walls stop ------------------------------------------------------------------
// Every upright face of the box model is a line on the plan with a height range. A lamp's light
// reaches a point only if no such line that spans the lamp's height lies between them.
let walls = [];
function buildWalls() {
  walls = [];
  for (const [lay, p] of scene.faces) {
    if (PROPS.has(lay) && lay !== 'inn_screen') continue;
    let z0 = 1e9, z1 = -1e9, a = null, b = null, dmax = 0; for (const q of p) { z0 = Math.min(z0, q[2]); z1 = Math.max(z1, q[2]); }
    if (z1 - z0 < 0.6) continue;
    for (const q of p) for (const r of p) { const d = Math.hypot(q[0] - r[0], q[1] - r[1]); if (d > dmax) { dmax = d; a = q; b = r; } }
    let flat = true; for (const q of p) { const cr = Math.abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / (dmax || 1); if (cr > 0.03) flat = false; }
    if (flat && dmax > 0.05) walls.push([a[0], a[1], b[0], b[1], z0, z1]);
  }
}
const VC = 0.1;
function wallGrid(cx, cy, R) {      // the walls around a lamp as a small grid: per cell the height range that is solid
  const n = Math.ceil(2 * R / VC) + 2, lo = new Float32Array(n * n).fill(1e9), hi = new Float32Array(n * n).fill(-1e9), x0 = cx - R - VC, y0 = cy - R - VC;
  for (const [ax, ay, bx, by, z0, z1] of walls) {
    if (Math.max(ax, bx) < x0 || Math.min(ax, bx) > x0 + n * VC || Math.max(ay, by) < y0 || Math.min(ay, by) > y0 + n * VC) continue;
    const len = Math.hypot(bx - ax, by - ay), steps = Math.ceil(len / (VC * 0.5));
    for (let k = 0; k <= steps; k++) { const i = ((ax + (bx - ax) * k / steps - x0) / VC) | 0, j = ((ay + (by - ay) * k / steps - y0) / VC) | 0; if (i >= 0 && j >= 0 && i < n && j < n) { const c = j * n + i; if (z0 < lo[c]) lo[c] = z0; if (z1 > hi[c]) hi[c] = z1; } }
  }
  return { lo, hi, n, x0, y0 };
}
function seen(G, lx, ly, lz, x, y, z) {    // 1 if the lamp at (lx, ly, lz) reaches (x, y, z), with a soft edge
  const dx = x - lx, dy = y - ly, d = Math.hypot(dx, dy); if (d < 0.3) return 1;
  const stop = d - 0.28, st = VC * 0.7; let hit = 0;
  for (const off of [-0.1, 0, 0.1]) {
    const ox = lx - dy / d * off, oy = ly + dx / d * off; let ok = 1;
    for (let s = 0.12; s < stop; s += st) {
      const i = ((ox + dx / d * s - G.x0) / VC) | 0, j = ((oy + dy / d * s - G.y0) / VC) | 0; if (i < 0 || j < 0 || i >= G.n || j >= G.n) continue;
      const c = j * G.n + i, zr = lz + (z - lz) * s / d; if (zr > G.lo[c] - 0.02 && zr < G.hi[c] - 0.03) { ok = 0; break; }
    }
    hit += ok;
  }
  return hit / 3;
}
// A pool of light as a small picture (quarter size), for a lamp at a place.
function lightPool(pos, R, col, power) {
  const c0 = project(pos[0], pos[1], pos[2]), rp = R * cam.px_per_m / LQ + 3, x0 = Math.max(0, Math.floor(c0[0] / LQ - rp)), x1 = Math.min(Math.ceil(W / LQ), Math.ceil(c0[0] / LQ + rp)), y0 = Math.max(0, Math.floor(c0[1] / LQ - rp)), y1 = Math.min(Math.ceil(H / LQ), Math.ceil(c0[1] / LQ + rp + pos[2] * CE * cam.px_per_m / LQ));
  if (x1 <= x0 || y1 <= y0) return null;
  const w = x1 - x0, h = y1 - y0, [c, g] = canvas(w, h), im = g.createImageData(w, h), a = im.data, P = [0, 0, 0], G = wallGrid(pos[0], pos[1], R);
  for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
    const i = (Y * w + X) * 4; a[i + 3] = 255; if (recvAt((x0 + X) * LQ + 2, (y0 + Y) * LQ + 2, P) < 0) continue;
    const dist = Math.hypot(P[0] - pos[0], P[1] - pos[1], (P[2] - pos[2]) * 0.8), u = clamp01(1 - dist / R); if (u <= 0) continue;
    const k = u * u * (0.35 + 0.65 * u) * power * seen(G, pos[0], pos[1], pos[2], P[0], P[1], P[2] + 0.05);
    a[i] = 255 * col[0] * k; a[i + 1] = 255 * col[1] * k; a[i + 2] = 255 * col[2] * k;
  }
  g.putImageData(im, 0, 0); return { c, x0, y0, w, h, G };
}

// ---- the figure ------------------------------------------------------------------------------
const FQ = 2, FW = 200 * FQ, FH = 240 * FQ, FX = 100 * FQ, FY = 215 * FQ;      // the figure is always drawn here first, at twice the frame's scale, feet at (FX, FY)
const [fc, fg] = canvas(FW, FH, true);
function drawFigure() {
  fg.setTransform(1, 0, 0, 1, 0, 0); fg.clearRect(0, 0, FW, FH); fg.setTransform(FQ, 0, 0, FQ, 0, 0); fg.imageSmoothingQuality = 'high';
  const f = S.fig, hpx = FIG_H * CE * cam.px_per_m;
  if (S.figure === '3d' && window.Char3D && Char3D.ok) {
    const c = Char3D.render(f.heading, f.moving ? 'walk' : (S.pose || 'idle'), f.moving ? f.dist / Char3D.stride_m * (Char3D.clips.walk || 1) : S.clock); if (c) { fg.drawImage(c, 0, 0, 200, 240); return; }
  }
  if (S.figure !== 'dummy' && spriteAnim && spriteAnim.views[f.face]) {      // painted frames: walk by distance, so the feet do not slide
    const v = spriteAnim.views[f.face], list = f.moving ? v.walkImg : v.idleImg;
    if (list && list.length) {
      const n = list.length, k = cam.px_per_m / spriteAnim.px_per_m;
      const sp = f.moving ? list[Math.floor(f.dist / (spriteAnim.stride_m || 1.4) * n) % n] : list[Math.floor(S.clock * (spriteAnim.idle_fps || 4)) % n];
      if (sp) { fg.drawImage(sp, 100 - (v.cx ?? sp.width / 2) * k, 215 - v.ground_y * k, sp.width * k, sp.height * k); return; }
    }
  }
  const top = 215 - hpx, bob = f.moving ? Math.sin(f.walk * 9) * 1.5 : 0;        // a plain stand-in
  fg.lineWidth = 3; fg.strokeStyle = '#1c1410';
  fg.fillStyle = '#2f4f8f'; fg.beginPath(); fg.roundRect(82, top + 20 - bob, 36, hpx * 0.56, 12); fg.fill(); fg.stroke();
  fg.fillStyle = '#6b4a2f'; fg.beginPath(); fg.roundRect(87, top + hpx * 0.6, 11, hpx * 0.4 - 2, 4); fg.fill(); fg.stroke();
  fg.beginPath(); fg.roundRect(102, top + hpx * 0.6 + bob, 11, hpx * 0.4 - 2 - bob, 4); fg.fill(); fg.stroke();
  fg.fillStyle = '#d9a67c'; fg.beginPath(); fg.arc(100, top + 12 - bob, 11, 0, 7); fg.fill(); fg.stroke();
}
function occlude(d, ox, oy, t) {   // cut the figure where a layer stands in front of it; returns those layers. ox, oy: frame pixel of the buffer's corner
  const a = d.data, hit = new Set(), rng = cam.depth_far - cam.depth_near;
  if (S.occl === 'boxes') {
    for (let v = 0; v < FH; v++) for (let u = 0; u < FW; u++) {
      const i = (v * FW + u) * 4; if (!a[i + 3]) continue;
      if (depthAt(ox + u / FQ, oy + v / FQ) < t - Math.max(0, (FY - v) / (cam.px_per_m * CE * FQ)) * SE - 0.12) a[i + 3] = 0;
    }
  } else if (S.occl === 'hybrid') for (const L of cfg.layers) {
    if (ox + 200 < L.x || ox > L.x + L.w || oy + 240 < L.y || oy > L.y + L.h) continue;
    const D = layerData[L.name];
    for (let v = 0; v < FH; v++) {
      const ly = (oy + v / FQ - L.y) | 0; if (ly < 0 || ly >= L.h) continue;
      const tf = t - Math.max(0, (FY - v) / (cam.px_per_m * CE * FQ)) * SE - 0.12;
      for (let u = 0; u < FW; u++) {
        const i = (v * FW + u) * 4; if (!a[i + 3]) continue;
        const lx = (ox + u / FQ - L.x) | 0; if (lx < 0 || lx >= L.w) continue;
        const j = (ly * L.w + lx) * 4, al = D.alpha[j + 3]; if (!al) continue;
        if (cam.depth_near + (D.depth[j] * 256 + D.depth[j + 1]) / 65535 * rng < tf) { a[i + 3] = a[i + 3] * (255 - al) / 255; hit.add(L); }
      }
    }
  }
  return [...hit];
}

// ---- drawing ---------------------------------------------------------------------------------
let lightC, lightG, R = 1, NAT = 1;   // R: canvas pixels per frame pixel (2 when zoomed in and a 2x plate exists). NAT: the plate's own scale
const LQ = 4, LAMP_R = 4.2, LAMP_COL = [1.0, 0.72, 0.42];
let lights = [], handPool = null, handKey = '';
function groupLevel(A) { if (!A.group) return 1; const g = S.groups[A.group]; return g ? g.level : 0; }
function patch(A, blend, alpha) {
  if (!S.anim || A.blend !== blend) return;
  let lv = (blend === 'normal' ? 1 : groupLevel(A)) * alpha; if (A.wet) lv *= S.wet; if (A.rain_only) lv *= S.rainAmt; else if (A.blend === 'add' && A.hasWet) lv *= 1 - S.wet;
  if (lv <= 0.003) return;
  const ph = S.clock * A.fps, n = A.frames.length, k = Math.floor(ph) % n;
  ctx.globalAlpha = lv; ctx.drawImage(A.frames[k], A.x, A.y, A.w, A.h);
  if (A.fade && blend === 'normal') { ctx.globalAlpha = lv * (ph - Math.floor(ph)); ctx.drawImage(A.frames[(k + 1) % n], A.x, A.y, A.w, A.h); }   // painted frames faded into each other: slower water without a low frame rate
  ctx.globalAlpha = 1;
}
const falloff = (dist, Rr) => { const u = clamp01(1 - dist / Rr); return u * u * (0.35 + 0.65 * u); };
const rain = Array.from({ length: 900 }, () => [Math.random(), Math.random(), 0.6 + Math.random() * 0.8]);
function draw(now, dt = 0.016) {
  const f = S.fig, zf = zoneZ(f.zone, f.x, f.y), F = [f.x, f.y, zf], [px, py, t] = project(f.x, f.y, zf);
  const grade = gradeNow(), dark = darkness(), lampLv = lampLevel() * smooth(0.02, 0.3, dark);
  const wantR = (NAT > 1 && S.zoom > 1.01) ? 2 : 1; if (wantR !== R || cv.width !== W * wantR) { R = wantR; cv.width = W * R; cv.height = H * R; }
  updateShadows(now, dt);
  ctx.setTransform(R, 0, 0, R, 0, 0); ctx.globalCompositeOperation = 'source-over'; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img.plate, 0, 0, W, H);
  if (S.wet > 0.004) { if (img.wet) { ctx.globalAlpha = S.wet; ctx.drawImage(img.wet, 0, 0, W, H); ctx.globalAlpha = 1; } else { ctx.fillStyle = `rgba(40,48,60,${0.16 * S.wet})`; ctx.fillRect(0, 0, W, H); } }
  for (const A of anims) patch(A, 'normal', 1);
  if (sun && mixC) { ctx.globalCompositeOperation = 'multiply'; ctx.drawImage(mixC, 0, 0, W, H); ctx.globalCompositeOperation = 'source-over'; }
  drawFigure();
  const d = fg.getImageData(0, 0, FW, FH), ox = px - 100, oy = py - 215;
  // the figure's shadows: from the sun, and away from every lamp that is lit near it
  let figLight = grade.slice(), near = 0; const lampShadows = [];
  if (sun && S.shadow) { castShadow(sun, d.data, F, 1.0, TONE, true); shadeFigure(sun, d, F); }
  for (const Lt of lights) {
    const lv = groupLevel(Lt) * clamp01(dark / 0.5); if (lv < 0.02 || !Lt.pool) continue;
    const dist = Math.hypot(F[0] - Lt.pos[0], F[1] - Lt.pos[1]), li = falloff(dist, Lt.r) * seen(Lt.pool.G, Lt.pos[0], Lt.pos[1], Lt.pos[2], F[0], F[1], F[2] + 1.0) * lv * Lt.power;
    figLight = figLight.map((c, k) => Math.min(1, c + Lt.col[k] * li * 1.15)); near = Math.max(near, li);
    if (S.shadow && li > 0.03) lampShadows.push([Lt.pos, Math.min(0.9, li * 3)]);
  }
  const contactA = S.shadow ? Math.max(0, 0.30 * (1 - sunStr / 0.3) * clamp01(1 - near * 1.5)) : 0;   // no sun and no lamp: a soft contact shadow, added to the figure's own picture below
  if (S.rainAmt > 0.01) {            // drops hitting the ground: drawn before the grade, so at night they show only where there is light
    ctx.fillStyle = `rgba(235,240,248,${0.30 * S.rainAmt})`;
    for (let k = 0; k < 110; k++) { const r = rain[(k * 7 + Math.floor(S.clock * 14) * 13) % rain.length]; ctx.beginPath(); ctx.ellipse(view.x0 + r[0] * (view.x1 - view.x0), view.y0 + r[1] * (view.y1 - view.y0), 5 * r[2], 2 * r[2], 0, 0, 7); ctx.fill(); }
  }
  // the grade as a small picture: daylight colour, plus a pool of light for every lamp, stopped by walls
  const lw = Math.ceil(W / LQ), lh = Math.ceil(H / LQ);
  lightG.globalCompositeOperation = 'source-over'; lightG.globalAlpha = 1; lightG.fillStyle = `rgb(${grade.map(c => Math.round(c * 255)).join(',')})`; lightG.fillRect(0, 0, lw, lh);
  lightG.globalCompositeOperation = 'lighter';
  for (const Lt of lights) { const lv = groupLevel(Lt) * clamp01(dark / 0.5); if (lv < 0.01 || !Lt.pool) continue; lightG.globalAlpha = Math.min(1, lv * (Lt.fire ? 1 + 0.07 * Math.sin(S.clock * 9) + 0.05 * Math.sin(S.clock * 17.3) : 1)); lightG.drawImage(Lt.pool.c, Lt.pool.x0, Lt.pool.y0); }
  if (lampLv > 0.01) {
    const lampP = [f.x, f.y, zf + 1.3], key = `${f.x.toFixed(2)}|${f.y.toFixed(2)}|${zf.toFixed(2)}`;
    if (key !== handKey) { handPool = lightPool(lampP, LAMP_R, LAMP_COL, 1); handKey = key; }
    if (handPool) { lightG.globalAlpha = Math.min(1, lampLv * (1 + 0.05 * Math.sin(S.clock * 11) + 0.03 * Math.sin(S.clock * 23.7))); lightG.drawImage(handPool.c, handPool.x0, handPool.y0); }
    figLight = figLight.map((c, k) => Math.min(1, c + LAMP_COL[k] * 0.85 * lampLv));
  }
  lightG.globalAlpha = 1; lightG.globalCompositeOperation = 'source-over';
  ctx.globalCompositeOperation = 'multiply'; ctx.drawImage(lightC, 0, 0, lw, lh, 0, 0, lw * LQ, lh * LQ); ctx.globalCompositeOperation = 'source-over';
  // what gives light is not darkened by the grade: flames, then the painted light around them
  for (const A of anims) patch(A, 'emissive', 1);
  ctx.globalCompositeOperation = 'lighter';
  for (const A of anims) patch(A, 'add', clamp01(dark / 0.62));
  ctx.globalCompositeOperation = 'source-over';
  for (const [pos, st] of lampShadows) castShadow({ pos }, d.data, F, st, [0.30, 0.28, 0.30], false);
  if (contactA > 0.01) { const a = d.data, rx = 22 * FQ, ry = 9 * FQ;
    for (let v = Math.max(0, FY - ry); v <= Math.min(FH - 1, FY + ry); v++) for (let u = FX - rx; u <= FX + rx; u++) {
      const ex = (u - FX) / rx, ey = (v - FY) / ry, e = 1 - ex * ex - ey * ey; if (e <= 0) continue;
      const i = (v * FW + u) * 4, fa = a[i + 3]; if (fa >= 255) continue;
      const ea = contactA * Math.min(1, e * 2.5) * (255 - fa), oa = fa + ea; a[i] = (a[i] * fa + 20 * ea) / oa; a[i + 1] = (a[i + 1] * fa + 16 * ea) / oa; a[i + 2] = (a[i + 2] * fa + 12 * ea) / oa; a[i + 3] = oa;
    } }
  // the figure: cut by what stands in front, lit like the ground it stands on
  const front = occlude(d, ox, oy, t);
  for (let i = 0; i < d.data.length; i += 4) if (d.data[i + 3]) { d.data[i] *= figLight[0]; d.data[i + 1] *= figLight[1]; d.data[i + 2] *= figLight[2]; }
  fg.setTransform(1, 0, 0, 1, 0, 0); fg.putImageData(d, 0, 0); ctx.drawImage(fc, ox, oy, 200, 240);
  if (S.rainAmt > 0.01) {
    ctx.strokeStyle = `rgba(200,210,225,${(0.10 + 0.25 * (1 - dark)) * S.rainAmt})`; ctx.lineWidth = 1.3; ctx.beginPath();
    const vx = view.x0, vw = view.x1 - view.x0, vy = view.y0, vh = view.y1 - view.y0;
    for (const r of rain) { const y = ((r[1] + S.clock * 1.5 * r[2]) % 1) * (vh + 80) - 60, x = vx + ((r[0] * vw + y * 0.12) % vw); ctx.moveTo(x, vy + y); ctx.lineTo(x - 4 * r[2], vy + y + 34 * r[2]); }
    ctx.stroke();
  }
  if (S.tint) for (const L of front) { ctx.save(); ctx.globalAlpha = 0.4; ctx.drawImage(tinted(L), L.x, L.y); ctx.restore(); }
  if (S.walkview) {
    if (walkView) ctx.drawImage(walkView, 0, 0, W, H);
    for (const zn in scene.zones) {
      const r = scene.zones[zn].rect, c = [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]];
      ctx.beginPath(); c.forEach(([x, y], k) => { const p = project(x, y, zoneZ(zn, x, y)); k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); });
      ctx.closePath(); ctx.strokeStyle = zn === f.zone ? '#ffe066' : '#39d0ff'; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.fillStyle = '#7dff8a'; for (const k in walk.gates) for (const g of walk.gates[k]) { const zn = k.split('|')[0], p = project(g[0], g[1], zoneZ(zn, g[0], g[1])); ctx.beginPath(); ctx.arc(p[0], p[1], 7, 0, 7); ctx.fill(); }
    if (S.path.length) { ctx.beginPath(); ctx.moveTo(px, py); for (const p of S.path) { const s = project(p.x, p.y, zoneZ(p.zone, p.x, p.y)); ctx.lineTo(s[0], s[1]); } ctx.strokeStyle = '#fff'; ctx.setLineDash([8, 6]); ctx.stroke(); ctx.setLineDash([]); }
  }
  if (S.boxes) for (const n in scene.objects) {
    const o = scene.objects[n]; if (n === 'ground') continue;
    for (const z of [o.z0, o.z1]) { ctx.beginPath(); o.footprint.forEach(([x, y], k) => { const p = project(x, y, z); k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); }); ctx.closePath(); ctx.strokeStyle = z === o.z0 ? '#ff9f1c' : '#ffd08a'; ctx.lineWidth = 2; ctx.stroke(); }
  }
  S.info = `${f.zone} (${f.x.toFixed(1)}, ${f.y.toFixed(1)}, z ${zf.toFixed(1)})  hidden by: ${front.map(L => L.name).join(', ') || '-'}`;
  fit(px, py);
}
const tintCache = {};
function tinted(L) {
  if (tintCache[L.name]) return tintCache[L.name];
  const [c, g] = canvas(L.w, L.h);
  g.fillStyle = '#ff2d55'; g.fillRect(0, 0, L.w, L.h); g.globalCompositeOperation = 'destination-in'; g.drawImage(img[L.name], 0, 0);
  return tintCache[L.name] = c;
}
// One "screen" is 2560 x 1440. A larger world scrolls both ways: the camera follows the figure.
const view = { x0: 0, x1: 2560, y0: 0, y1: 1440, cx: null, cy: null, z: null };
function fit(px, py) {
  const st = document.getElementById('stage'), sw = st.clientWidth, sh = st.clientHeight, zt = S.zoom || Math.min(1, SCREEN_W / W, SCREEN_H / H);
  const zooming = view.z !== null && Math.abs(view.z - zt) > 0.002; view.z = view.z === null ? zt : zooming ? view.z + (zt - view.z) * 0.14 : zt;
  const k = Math.min(sw / SCREEN_W, sh / SCREEN_H) * view.z;
  const want = (c, size, full) => full * k <= size ? (size - full * k) / 2 : Math.min(0, Math.max(size - full * k, size / 2 - c * k));
  const tx = want(px, sw, W), ty = want(py - 60, sh, H);
  const fol = zooming ? 1 : 0.08; view.cx = view.cx === null ? tx : view.cx + (tx - view.cx) * fol; view.cy = view.cy === null ? ty : view.cy + (ty - view.cy) * fol;
  if (Math.abs(view.cx - tx) < 0.5) view.cx = tx; if (Math.abs(view.cy - ty) < 0.5) view.cy = ty;
  cv.style.transform = `translate(${view.cx}px,${view.cy}px) scale(${k / R})`;
  view.x0 = Math.max(0, -view.cx / k); view.x1 = Math.min(W, (sw - view.cx) / k); view.y0 = Math.max(0, -view.cy / k); view.y1 = Math.min(H, (sh - view.cy) / k);
}

// ---- motion ----------------------------------------------------------------------------------
function step(dt) {
  const f = S.fig; let left = 1.5 * dt * (q.has('fast') ? 3 : 1); f.moving = S.path.length > 0;
  while (S.path.length && left > 0) {
    const p = S.path[0], dx = p.x - f.x, dy = p.y - f.y, d = Math.hypot(dx, dy);
    if (d > 1e-6) {
      const sxv = dx * CY + dy * SY, suv = (-dx * SY + dy * CY); f.heading = Math.atan2(dy, dx);
      f.face = Math.abs(sxv) > Math.abs(suv) * 0.8 ? (sxv > 0 ? 'right' : 'left') : (suv > 0 ? 'back' : 'front');
    }
    const go = Math.min(d, left);
    if (d <= left) { f.x = p.x; f.y = p.y; f.zone = p.enter || p.zone; S.path.shift(); } else { f.x += dx / d * left; f.y += dy / d * left; f.zone = p.zone; }
    left -= go; f.dist += go; f.walk += dt;
  }
  if (!S.path.length && S.tour) { const n = S.tour.shift(); if (n) S.path = route(n); else S.tour = null; }
  if (S.day !== 'stopped') S.time = (S.time + dt / 5) % 24;                       // one hour of the day in five seconds
  const [wc, wr] = WEATHER[S.weather] || WEATHER.clear, ease = (v, to, rate) => v + Math.sign(to - v) * Math.min(Math.abs(to - v), dt * rate);
  S.rainAmt = ease(S.rainAmt, wr, 1 / 3); S.cloud = ease(S.cloud, wc, 1 / 8); S.wet = ease(S.wet, S.rainAmt > 0.5 ? 1 : 0, S.rainAmt > 0.5 ? 1 / 12 : 1 / 30);
  const dk = darkness();
  for (const n in S.groups) { const g = S.groups[n], want = g.mode === 'on' || (g.mode === 'auto' && dk > 0.35) ? 1 : 0; g.level += Math.sign(want - g.level) * Math.min(Math.abs(want - g.level), dt / 2.5); }
}
const TOUR = [['road0', 0.6, 3.4], ['stair', -3.5, 3.3], ['gallery', -10, 3.2], ['square', -11.5, -4], ['shopfront', -19.5, 0.2], ['passage', -14.2, 8],
  ['alley', -8, 16.6], ['terrace1', 4, 14], ['road0', 6, 4], ['square', 6.6, 0.6], ['square', 8.2, -3.5], ['square', -4, -3.2]].map(([zone, x, y]) => ({ zone, x, y }));
function tour() { const t = TOUR.filter(p => scene.zones[p.zone]); if (t.length < 4) for (const zn in scene.zones) { const r = scene.zones[zn].rect; t.push({ zone: zn, x: (r[0] + r[1]) / 2, y: (r[2] + r[3]) / 2 }); } else for (const zn in scene.zones) if (/quay|pier|harbour/.test(zn)) { const r = scene.zones[zn].rect; t.push({ zone: zn, x: (r[0] + r[1]) / 2, y: (r[2] + r[3]) / 2 }); } return t; }

// ---- controls --------------------------------------------------------------------------------
const UI = [
  ['time', 'range', { min: 0, max: 24, step: 0.1, label: 'time of day', show: () => `${Math.floor(S.time)}:${String(Math.floor(S.time % 1 * 60)).padStart(2, '0')}` }],
  ['day', 'choice', { options: ['stopped', 'smooth', 'steps'], label: 'day runs' }],
  ['weather', 'choice', { options: ['clear', 'shower', 'overcast', 'rain'], label: 'weather' }],
  ['shadow', 'toggle', { label: 'shadows', key: 's' }],
  ['lamp', 'choice', { options: ['auto', 'on', 'off'], label: 'hand lamp' }],
  ['figure', 'choice', { options: ['3d', 'sprite', 'dummy'], label: 'figure' }],
  ['anim', 'toggle', { label: 'painted loops', key: 'a' }],
  ['zoom', 'choice', { options: [0, 1, 1.5, 2], names: { 0: 'whole place' }, label: 'zoom' }],
  ['walkview', 'toggle', { label: 'show walk area', key: 'z' }],
  ['tint', 'toggle', { label: 'tint what hides him', key: 't' }],
  ['boxes', 'toggle', { label: 'show box model', key: 'f' }],
  ['occl', 'choice', { options: ['hybrid', 'boxes', 'off'], label: 'hiding' }],
];
const SCENES = [['', 'inn corner: light, weather, zoom'], ['scenes/district/', 'district block: from the box model'], ['scenes/wide/', 'old harbour: water loop only']];
let haveScene = {};
function buildUI() {
  const bar = document.getElementById('bar'); bar.innerHTML = '';
  const add = (html) => { const s = document.createElement('span'); s.className = 'ctl'; s.innerHTML = html; bar.appendChild(s); return s; };
  for (const [key, kind, o] of UI) {
    if (kind === 'range') { const s = add(`${o.label} <input type="range" min="${o.min}" max="${o.max}" step="${o.step}" value="${S[key]}"> <b></b>`); s.querySelector('input').oninput = e => { S[key] = +e.target.value; }; s.dataset.key = key; }
    if (kind === 'toggle') { const s = add(`<button data-k="${key}">${o.label}${o.key ? ` <kbd>${o.key.toUpperCase()}</kbd>` : ''}</button>`); s.querySelector('button').onclick = () => { S[key] = !S[key]; }; }
    if (kind === 'choice') { const s = add(`${o.label} ` + o.options.map(v => `<button data-k="${key}" data-v="${v}">${(o.names || {})[v] ?? v}</button>`).join('')); s.querySelectorAll('button').forEach(b => b.onclick = () => { S[key] = typeof o.options[0] === 'number' ? +b.dataset.v : b.dataset.v; }); }
  }
  if (meshAll.length) add('<button data-k="mesh">tree shadow from mesh</button>').querySelector('button').onclick = () => { S.mesh = !S.mesh; meshes = S.mesh ? meshAll : []; shadowKey = ''; };
  for (const n in S.groups) { const s = add(`${n} ` + ['auto', 'on', 'off'].map(v => `<button data-g="${n}" data-v="${v}">${v}</button>`).join('')); s.querySelectorAll('button').forEach(b => b.onclick = () => { S.groups[n].mode = b.dataset.v; }); }
  add('<button id="tourb">walk a tour <kbd>R</kbd></button>').querySelector('button').onclick = () => { S.tour = tour(); };
  add('scene ' + SCENES.filter(s => haveScene[s[0]] !== false).map(s => `<button data-scene="${s[0]}">${s[1]}</button>`).join('')).querySelectorAll('button').forEach(b => { b.classList.toggle('on', b.dataset.scene === BASE); b.onclick = () => { if (b.dataset.scene !== BASE) { BASE = b.dataset.scene; main(); } }; });
  add('<a href="gallery.html">pictures from the tests</a>');
  add('<span id="info"></span>');
}
function showUI() {
  for (const b of document.querySelectorAll('#bar button')) {
    const d = b.dataset;
    if (d.k) b.classList.toggle('on', d.v === undefined ? !!S[d.k] : String(S[d.k]) === d.v);
    if (d.g) b.classList.toggle('on', S.groups[d.g].mode === d.v);
  }
  const r = document.querySelector('#bar [data-key="time"]'); if (r) { r.querySelector('b').textContent = UI[0][2].show(); const i = r.querySelector('input'); if (document.activeElement !== i) i.value = S.time; }
  const i = document.getElementById('info'); if (i) i.textContent = S.info || '';
}
let last = 0;
function frame(ts) { if (document.title !== 'ready') return requestAnimationFrame(frame); const dt = Math.min(0.05, (ts - last) / 1000 || 0); last = ts; S.clock += dt; step(dt); draw(ts, dt); showUI(); requestAnimationFrame(frame); }
cv.addEventListener('click', e => {
  const r = cv.getBoundingClientRect(), g = pick((e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height);
  if (g) { S.tour = null; S.path = route(g); }
});
addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') return;
  const k = e.key.toLowerCase(), t = UI.find(u => u[1] === 'toggle' && u[2].key === k);
  if (t) S[t[0]] = !S[t[0]];
  if (k === 'r') S.tour = tour();
  if (k === '2') S.zoom = S.zoom === 1 ? 2 : 1;
});

// ---- loading -----------------------------------------------------------------------------------
// With a plate at twice the size (plate_flat@2x.jpg) everything painted against the old plate is
// carried over by script: new picture = new plate + (old picture - old plate), enlarged. No repaint,
// so loops do not flicker against the sharper plate.
function rebased(picData, oldData, w, h, hi, hx, hy, alphaData) {   // -> canvas of size 2w x 2h
  const [c, g] = canvas(w * 2, h * 2, true); g.drawImage(hi, hx * 2, hy * 2, w * 2, h * 2, 0, 0, w * 2, h * 2);
  const id = g.getImageData(0, 0, w * 2, h * 2), a = id.data, W2 = w * 2;
  for (let y = 0; y < h * 2; y++) {
    const fy = Math.min(h - 1.001, Math.max(0, (y - 0.5) / 2)), y0 = fy | 0, wy = fy - y0, y1 = Math.min(h - 1, y0 + 1);
    for (let x = 0; x < W2; x++) {
      const fx = Math.min(w - 1.001, Math.max(0, (x - 0.5) / 2)), x0 = fx | 0, wx = fx - x0, x1 = Math.min(w - 1, x0 + 1);
      const i00 = (y0 * w + x0) * 4, i10 = (y0 * w + x1) * 4, i01 = (y1 * w + x0) * 4, i11 = (y1 * w + x1) * 4, o = (y * W2 + x) * 4, k00 = (1 - wx) * (1 - wy), k10 = wx * (1 - wy), k01 = (1 - wx) * wy, k11 = wx * wy;
      for (let ch = 0; ch < 3; ch++) a[o + ch] += (picData[i00 + ch] - oldData[i00 + ch]) * k00 + (picData[i10 + ch] - oldData[i10 + ch]) * k10 + (picData[i01 + ch] - oldData[i01 + ch]) * k01 + (picData[i11 + ch] - oldData[i11 + ch]) * k11;
      if (alphaData) a[o + 3] = alphaData[i00] * k00 + alphaData[i10] * k10 + alphaData[i01] * k01 + alphaData[i11] * k11;
    }
  }
  g.putImageData(id, 0, 0); return c;
}
let running = false, meshAll = [];
async function main() {
  document.title = 'loading'; anims.length = 0; lights = []; handKey = ''; sun = null; shNow = shPrev = null; shadowKey = ''; view.cx = view.cy = null; S.path = []; S.tour = null; S.groups = {}; meshes = []; meshAll = [];
  Object.assign(S.fig, { zone: 'square', x: -4, y: -3.2 }); for (const k in tintCache) delete tintCache[k];
  scene = await getJSON(BASE + 'geo/scene.json'); cfg = await getJSON(BASE + 'layers/layers.json'); walk = await getJSON(BASE + 'layers/walk.json');
  for (const s of SCENES) if (haveScene[s[0]] === undefined) haveScene[s[0]] = s[0] === BASE || !!(await getJSON(s[0] + 'layers/layers.json'));
  cam = scene.camera; [W, H] = scene.size; R = 1; cv.width = W; cv.height = H;
  const e = cam.elev_deg * Math.PI / 180, y = cam.yaw_deg * Math.PI / 180;
  CE = Math.cos(e); SE = Math.sin(e); CY = Math.cos(y); SY = Math.sin(y);
  [lightC, lightG] = canvas(Math.ceil(W / LQ), Math.ceil(H / LQ), true);
  for (const zn in walk.zones) { const g = walk.zones[zn], raw = atob(g.bits), b = new Uint8Array(g.nx * g.ny); for (let k = 0; k < b.length; k++) b[k] = (raw.charCodeAt(k >> 3) >> (7 - (k & 7))) & 1; g.b = b; }
  if (!scene.zones[S.fig.zone]) { const zn = Object.keys(scene.zones)[0], r = scene.zones[zn].rect; Object.assign(S.fig, { zone: zn, x: (r[0] + r[1]) / 2, y: (r[2] + r[3]) / 2 }); }
  const old = await load(`${BASE}img/plate_flat.jpg`), hi = q.has('lowres') ? null : await load(`${BASE}img/plate_flat@2x.jpg`), wet1 = await load(`${BASE}img/plate_wet.jpg`);
  NAT = hi ? 2 : 1; img.plate = hi || old; img.wet = null;
  const oldData = (hi || false) && grab(old, W, H);
  const crop = (x, y, w, h) => { const o = new Uint8ClampedArray(w * h * 4); for (let j = 0; j < h; j++) o.set(oldData.subarray(((y + j) * W + x) * 4, ((y + j) * W + x + w) * 4), j * w * 4); return o; };
  if (wet1) {
    if (!hi) img.wet = wet1; else {          // the wet plate at twice the size, in strips
      const [wc, wg] = canvas(W * 2, H * 2), wd = grab(wet1, W, H), SH = 240;
      for (let y0 = 0; y0 < H; y0 += SH) { const h = Math.min(SH, H - y0); wg.drawImage(rebased(wd.subarray(y0 * W * 4, (y0 + h) * W * 4), oldData.subarray(y0 * W * 4, (y0 + h) * W * 4), W, h, hi, 0, y0, null), 0, y0 * 2); }
      img.wet = wc;
    }
  }
  await Promise.all(cfg.layers.map(async L => {
    img[L.name] = await load(BASE + L.file); L.w = img[L.name].width; L.h = img[L.name].height;
    layerData[L.name] = { alpha: grab(img[L.name], L.w, L.h), depth: grab(await load(BASE + L.depth), L.w, L.h) };
  }));
  depth = grab(await load(BASE + 'geo/depth.png'), W, H);
  walkView = await load(BASE + 'layers/walk_view.png');
  const mt = await getJSON(BASE + 'geo/mesh_tree.json'); if (mt && mt.tris) meshAll = [mt];
  S.mesh = false;
  buildRecv(); buildWalls();
  spriteAnim = await getJSON('figure/sprites.json');
  if (spriteAnim) for (const n in spriteAnim.views) { const v = spriteAnim.views[n]; v.walkImg = await Promise.all((v.walk || []).map(f => load('figure/' + f))); v.idleImg = await Promise.all((v.idle || []).map(f => load('figure/' + f))); }
  if (window.Char3D) Char3D.ready.then(ok => { Char3D.ok = ok; if (ok) Char3D.setScale(FQ); }).catch(() => {});
  // painted patches: the scene's own, and the inn corner's where the scene contains it
  const lists = [[BASE, await getJSON(BASE + 'anim/anim.json')]]; if (BASE && cfg.include_root_anims !== false) lists.push(['', await getJSON('anim/anim.json')]);
  for (const [base, list] of lists) for (const A of (list || [])) {
    A.blend = A.blend || 'normal'; A.frames = [];
    const mask = A.mask && await load(`${base}anim/${A.name}/${A.mask}`), md = mask && grab(mask, A.w, A.h), carry = hi && A.blend === 'normal' && base === BASE, oc = carry && crop(A.x, A.y, A.w, A.h);
    for (let k = 0; k < A.frames_n; k++) {
      const fr = await load(`${base}anim/${A.name}/${String(k).padStart(2, '0')}.${A.ext}`); if (!fr) continue;
      if (carry) { A.frames.push(rebased(grab(fr, A.w, A.h), oc, A.w, A.h, hi, A.x, A.y, md)); continue; }
      const [c, g] = canvas(A.w, A.h, true); g.drawImage(fr, 0, 0, A.w, A.h);
      if (md) { const id = g.getImageData(0, 0, A.w, A.h); for (let i = 0; i < md.length; i += 4) id.data[i + 3] = md[i]; g.putImageData(id, 0, 0); }
      A.frames.push(c);
    }
    if (!A.frames.length) continue;
    if (A.group && !S.groups[A.group]) S.groups[A.group] = { mode: 'auto', level: 0 };
    if (A.solid_box) for (const zn in walk.zones) {            // a painted prop added later: solid, with the same margin as any prop
      const g = walk.zones[zn], [x0, x1, y0, y1] = A.solid_box, m = (walk.params && walk.params.grow_prop) || 0.5;
      for (let j = 0; j < g.ny; j++) for (let i = 0; i < g.nx; i++) { const x = g.x0 + i * g.cell, yy = g.y0 + j * g.cell; if (x > x0 - m && x < x1 + m && yy > y0 - m && yy < y1 + m) g.b[j * g.nx + i] = 1; }
    }
    anims.push(A);
  }
  for (const A of anims) if (A.blend === 'add' && !A.wet) A.hasWet = anims.some(B => B.wet && B.blend === 'add' && B.group === A.group);
  // every flame is a lamp: it lights the ground around it (stopped by walls) and the figure casts a shadow away from it
  for (const A of anims) if (A.blend === 'emissive' && A.group) {
    const pre = A.name.split('_')[0], body = anims.find(B => B.solid_box && B.name.split('_')[0] === pre), o = A.light || {}; let pos = o.pos;
    if (!pos && body) { const b = body.solid_box; pos = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] || 1) + 0.3]; }
    if (!pos) { const P = [0, 0, 0], fi = recvAt(A.x + A.w / 2, A.y + A.h / 2, P); if (fi < 0) continue; const n = recv.N[fi]; pos = [P[0] + n[0] * 0.3, P[1] + n[1] * 0.3, P[2] + n[2] * 0.3]; }
    const fire = !!body, Lt = { group: A.group, pos, fire, r: o.r || (fire ? 8 : 5.5), power: o.power || (fire ? 1.1 : 0.7), col: o.col || (fire ? [1, 0.60, 0.28] : [1, 0.72, 0.42]) };
    Lt.pool = lightPool(Lt.pos, Lt.r, Lt.col, Lt.power); lights.push(Lt);
  }
  buildUI();
  [S.fig.x, S.fig.y] = nearestFree(S.fig.zone, [S.fig.x, S.fig.y]);
  const snap = () => { const [wc, wr] = WEATHER[S.weather] || WEATHER.clear; S.cloud = wc; S.rainAmt = wr; S.wet = wr; shFade = 1; shPrev = null; for (const n in S.groups) S.groups[n].level = S.groups[n].mode === 'on' || (S.groups[n].mode === 'auto' && darkness() > 0.35) ? 1 : 0; };
  window.sim = {
    place(zone, x, y, face) { Object.assign(S.fig, { zone, x, y }); if (face) S.fig.face = face; S.path = []; S.tour = null; draw(performance.now()); return project(x, y, zoneZ(zone, x, y)); },
    set(o) { Object.assign(S, o); snap(); view.cx = view.cy = null; shadowDirtyAt = -1e9; draw(performance.now()); draw(performance.now() + 1000); showUI(); },
    walk(zone, x, y) { S.path = route({ zone, x, y }); return S.path; }, blocked, nearestFree, state: S, bench: () => { const t = performance.now(); buildShadows(sun, RQ); const a = performance.now() - t; buildShadows(sun, 6); return [a, performance.now() - t - a]; }, scene: () => scene, lights: () => lights,
  };
  snap();
  if (q.has('tour')) S.tour = tour();
  if (q.has('still')) { sim.set({}); document.title = 'ready'; } else { if (!running) { running = true; requestAnimationFrame(frame); } document.title = 'ready'; }
}
main();
