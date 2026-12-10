#!/usr/bin/env python3
"""Painted cast shadows in a "flat" plate: find them by rule, measure them, take them out, carry the change on.

    flat_shadows.py measure [PAGE_DIR] [--plate FILE] [--tag T]   how much painted cast shadow the plate holds
    flat_shadows.py paint                                         model calls on the crops around what was found
    flat_shadows.py fuse                                          the gain picture and the new 1x plate
    flat_shadows.py paint2x                                       the same model call on the 2x plate, where shadow was found
    flat_shadows.py carry                                         writes the plates: 1x, wet (same gain), 2x (its own gain)
    flat_shadows.py check                                         numbers: outside the mask, joints, sharpness

Why a rule can find them. The page draws the sun's shadows itself, so the plate must hold none. The box
model (geo/scene.json) says which pixels are open ground and where things stand that could cast a shadow.
A painted cast shadow is a band on open ground that is darker than the paving around it, keeps the
paving's colour (grass and moss are dark too, but greener), and is long and narrow. Soft dark at the foot of
a wall is not long and narrow and is left alone.

How they are taken out. The model repaints a crop without the shadows. Its paint is never used directly:
inside the feathered mask the OLD plate is multiplied by a smooth gain (low-passed new / low-passed old),
so every stone joint stays on its pixel and nothing outside the mask changes. The 2x plate and the wet
plate take the same gain, enlarged, so their fine detail is their own.
"""
import json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = pathlib.Path(__file__).resolve().parent
OUT, EV, BACKUP = HERE / "out", HERE / "evidence" / "flat", HERE / "out" / "flat_backup"
LUM = np.array([0.299, 0.587, 0.114], np.float32)

# the rule's numbers (metres are world metres on the ground)
REACH_M = 3.5        # a shadow is looked for this far from anything that stands up
JOINT_M = 0.18       # dark lines thinner than this are paving joints, not shadow
BAND_M = 0.6         # paving tone is the bright side of the ground within this radius. Small on purpose: a band or the
                     # rim of a hard-edged shadow is darker than the paving this close by, a soft ambient dark is not
FOOT_M = 0.12        # ground this close to the foot of anything upright is left out (contact dark is wanted)
CONTACT_M = 0.45     # a band that runs along a foot and stays this close to it is contact dark too, and wanted;
                     # under a roof of the model (gallery floor, awning) such a band is wanted at any distance
DARK = 0.11          # a shadow is at least this much darker (natural log of luminance; 0.11 = 10 %)
GREEN = 0.035        # ...and not greener than the paving around it by more than this (grass, moss)
MIN_LEN_M, MIN_ELONG = 0.9, 2.2   # long and narrow: main axis at least this long, and this many times the cross axis


def arr(im): return np.asarray(im.convert("RGB"), np.float32)
def img(a): return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))


class Scene:
    """The box model of one screen, and what it says about every plate pixel."""

    def __init__(self, page):
        self.page = page = pathlib.Path(page)
        self.s = s = json.loads((page / "geo" / "scene.json").read_text())
        self.cfg = json.loads((page / "layers" / "layers.json").read_text())
        self.W, self.H = s["size"]
        c = s["camera"]
        e, y = math.radians(c["elev_deg"]), math.radians(c["yaw_deg"])
        self.CE, self.SE, self.CY, self.SY = math.cos(e), math.sin(e), math.cos(y), math.sin(y)
        self.ppm, self.sx0, self.su0 = c["px_per_m"], c["sx0"], c["su0"]

    def project(self, P):
        P = np.asarray(P, np.float64)
        sx = P[..., 0] * self.CY + P[..., 1] * self.SY
        dh = -P[..., 0] * self.SY + P[..., 1] * self.CY
        su = dh * self.SE + P[..., 2] * self.CE
        return np.stack([(sx - self.sx0) * self.ppm, self.H - (su - self.su0) * self.ppm, dh * self.CE - P[..., 2] * self.SE], -1)

    def render(self, keep):
        """z-buffer over the faces whose layer passes keep(). -> depth, up (1 where the face is level)"""
        W, H = self.W, self.H
        z = np.full((H, W), np.inf, np.float32); up = np.zeros((H, W), bool)
        for lay, pts in self.s["faces"]:
            if not keep(lay):
                continue
            P = np.array(pts); pr = self.project(P); px, py, t = pr[:, 0], pr[:, 1], pr[:, 2]
            x0, x1 = int(max(0, math.floor(px.min()))), int(min(W, math.ceil(px.max()) + 1))
            y0, y1 = int(max(0, math.floor(py.min()))), int(min(H, math.ceil(py.max()) + 1))
            if x1 <= x0 or y1 <= y0:
                continue
            m = Image.new("1", (x1 - x0, y1 - y0)); ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in zip(px, py)], fill=1)
            m = np.array(m, bool)
            if not m.any():
                continue
            coef = np.linalg.lstsq(np.c_[px, py, np.ones(len(px))], t, rcond=None)[0]
            yy, xx = np.mgrid[y0:y1, x0:x1]
            tt = (coef[0] * xx + coef[1] * yy + coef[2]).astype(np.float32)
            sub = z[y0:y1, x0:x1]; win = m & (tt < sub - 1e-4)
            n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-9)
            sub[win] = tt[win]; up[y0:y1, x0:x1][win] = abs(n[2]) > 0.95
        return z, up

    def world(self, z):
        py, px = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        sx, su = px / self.ppm + self.sx0, (self.H - py) / self.ppm + self.su0
        dh = su * self.SE + z * self.CE
        return np.dstack([sx * self.CY - dh * self.SY, sx * self.SY + dh * self.CY, su * self.CE - z * self.SE])

    def mattes(self):
        """Every pixel a cut-out layer owns (the painted outline of what stands up)."""
        m = np.zeros((self.H, self.W), bool)
        for L in self.cfg["layers"]:
            a = np.asarray(Image.open(self.page / L["file"]).split()[-1]) > 24
            m[L["y"]:L["y"] + a.shape[0], L["x"]:L["x"] + a.shape[1]] |= a[:self.H - L["y"], :self.W - L["x"]]
        return m

    def ground(self):
        """Open ground: level faces of the plate layer, not covered by any cut-out. And how far, in metres on
        the ground, each such pixel is from the nearest thing that stands up."""
        z, up = self.render(lambda lay: lay == "plate")
        g = up & np.isfinite(z) & ~self.mattes()
        Pw = self.world(z)
        # plan of everything that stands up: faces that are not level, drawn as their footprint lines
        R = 20.0; x0, y0 = -45.0, -25.0; pw, ph = int(90 * R), int(70 * R)
        plan = Image.new("1", (pw, ph)); d = ImageDraw.Draw(plan)
        foot = Image.new("1", (pw, ph)); df = ImageDraw.Draw(foot)
        norm = lambda P: (lambda n: n / (np.linalg.norm(n) + 1e-9))(np.cross(P[1] - P[0], P[2] - P[0]))
        levels = {round(float(np.array(p)[:, 2].max()), 2) for lay, p in self.s["faces"] if lay == "plate" and abs(norm(np.array(p))[2]) > 0.95}
        for lay, pts in self.s["faces"]:
            P = np.array(pts); n = norm(P)
            if abs(n[2]) > 0.5 or min(abs(P[:, 2].min() - l) for l in levels) > 0.05:   # not upright, or it does not stand on the ground
                continue
            line = [((p[0] - x0) * R, (p[1] - y0) * R) for p in P]
            df.line(line, fill=1, width=2)
            if P[:, 2].max() - P[:, 2].min() >= 0.5:
                d.line(line, fill=1, width=2)
        ix = np.clip(((Pw[..., 0] - x0) * R).astype(int), 0, pw - 1); iy = np.clip(((Pw[..., 1] - y0) * R).astype(int), 0, ph - 1)
        dist = ndi.distance_transform_edt(~np.array(plan, bool)) / R
        fd = ndi.distance_transform_edt(~np.array(foot, bool)) / R
        self.foot = fd[iy, ix].astype(np.float32)
        gy, gx = np.gradient(ndi.gaussian_filter(fd, 2.0)); k = np.hypot(gx, gy) + 1e-9
        self.foot_dir = np.dstack([gx / k, gy / k])[iy, ix].astype(np.float32)     # on the ground: the way straight off the nearest foot
        return g, dist[iy, ix].astype(np.float32), Pw


def norm_blur(a, w, sigma):
    """Gaussian mean of a over the pixels where w is set."""
    return ndi.gaussian_filter(a * w, sigma) / np.maximum(ndi.gaussian_filter(w.astype(np.float32), sigma), 1e-4)


def darkening(sc, plate, g, joints=True):
    """How much darker each ground pixel is than the paving around it (natural log; negative = darker),
    with paving joints closed first, and how much greener."""
    a = arr(plate); L = np.log(np.maximum(a @ LUM, 1.0))
    k = max(3, int(round(JOINT_M * sc.ppm)) | 1)
    Lc = ndi.grey_closing(L, size=(k, k))                       # joints and ink lines filled from their sides
    Lc = ndi.gaussian_filter(Lc, 2.0)
    Lraw = ndi.gaussian_filter(L, 2.0)
    # paving tone: the 70th percentile of ground luminance around, from a coarse grid (fast, and robust to shadow)
    q = 4; Hs, Ws = sc.H // q, sc.W // q
    Ls = Lc[:Hs * q, :Ws * q].reshape(Hs, q, Ws, q).mean((1, 3)); gs = g[:Hs * q, :Ws * q].reshape(Hs, q, Ws, q).mean((1, 3)) > 0.5
    r = int(round(BAND_M * sc.ppm / q)); fp = np.hypot(*np.mgrid[-r:r + 1, -r:r + 1]) <= r
    Lm = np.where(gs, Ls, -1.0)                                   # -1 sorts below all ground; percentile is taken over ground only
    n = ndi.uniform_filter(gs.astype(np.float32), 2 * r + 1)      # share of ground in the window (approximate)
    # percentile over ground only: rank = (1 - share) + 0.7 * share of the window
    tone = np.zeros_like(Ls)
    for lo, hi in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.01)):   # few rank filters instead of one per pixel
        sel = (n >= lo) & (n < hi)
        if sel.any():
            share = (lo + min(hi, 1)) / 2
            pct = 100 * ((1 - share) + 0.7 * share)
            tone[sel] = ndi.percentile_filter(Lm, min(pct, 99), footprint=fp)[sel]
    tone = np.asarray(Image.fromarray(tone).resize((sc.W, sc.H), Image.BILINEAR))
    D = (Lc if joints else Lraw) - tone
    # greenness: g/(r+b) against the same of the paving around
    gr = np.log(np.maximum(a[..., 1], 1) * 2 / np.maximum(a[..., 0] + a[..., 2], 2))
    gr = ndi.gaussian_filter(gr, 2.0); grn = gr - norm_blur(gr, g, BAND_M * sc.ppm / 2)
    return D, grn


def find(sc, plate):
    """-> dict with the ground, the candidate bands (labelled), and the measure."""
    g, dist, Pw = sc.ground()
    D, grn = darkening(sc, plate, g)
    near = g & (dist < REACH_M) & (sc.foot > FOOT_M)
    cv = cover(sc, Pw, g)                                        # under a roof, dark that runs along the wall is ambient
    cand = near & (D < -DARK) & (grn < GREEN)
    cand = ndi.binary_opening(cand, iterations=2)
    # keep what is straight: the pixels of dark runs at least MIN_LEN_M long in some direction (a blob with a
    # tail keeps its tail, a dark stone goes)
    n = int(round(MIN_LEN_M * sc.ppm * 0.8)); straight = np.zeros_like(cand)
    for k in range(16):
        t = math.pi * k / 16; e = np.zeros((n | 1, n | 1), bool); c = n // 2
        for r in np.linspace(-c, c, 2 * n):
            e[int(round(c + r * math.sin(t))), int(round(c + r * math.cos(t)))] = True
        straight |= ndi.binary_opening(cand, structure=e)
    straight = ndi.binary_dilation(straight, iterations=3) & cand
    lab, n = ndi.label(straight)
    keep = np.zeros_like(cand); rows = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        m = lab[sl] == i; ys, xs = np.nonzero(m)
        if len(xs) < 40:
            continue
        P = Pw[sl][m][:, :2].astype(np.float64)                  # shape on the ground, in metres
        ev = np.sqrt(np.maximum(np.linalg.eigvalsh(np.cov(P.T)), 1e-6)) * 4   # about the full length across and along
        w, v = np.linalg.eigh(np.cov(P.T)); axis = v[:, 1]
        along = 1 - float(np.abs(sc.foot_dir[sl][m] @ axis).mean())  # 1 = runs along the nearest foot, 0 = straight off it
        contact = along > 0.65 and (float(np.percentile(sc.foot[sl][m], 95)) < CONTACT_M or float(cv[sl][m].mean()) > 0.5)
        if ev[1] >= MIN_LEN_M and ev[1] / ev[0] >= MIN_ELONG and not contact:
            keep[sl] |= m
            rows.append({"x": int(sl[1].start), "y": int(sl[0].start), "w": int(sl[1].stop - sl[1].start), "h": int(sl[0].stop - sl[0].start),
                         "px": int(len(xs)), "len_m": round(float(ev[1]), 2), "wide_m": round(float(ev[0]), 2), "darker": round(float(1 - np.exp(D[sl][m].mean())), 3)})
    m2 = sc.ppm ** 2 * sc.SE                                     # plate pixels per square metre of ground
    meas = {"bands": len(rows), "px": int(keep.sum()), "m2": round(float(keep.sum() / m2), 2),
            "mean_darker": round(float(1 - np.exp(D[keep].mean())), 3) if keep.any() else 0.0,
            "ground_px_searched": int(near.sum()), "share_of_searched_ground": round(float(keep.sum() / max(1, near.sum())), 4)}
    feet, fm = streaks_at_feet(sc, plate, g)
    meas.update(fm)
    return {"feet": feet, "ground": g, "near": near, "dist": dist, "D": D, "grn": grn, "cand": cand, "bands": keep, "rows": rows, "measure": meas, "Pw": Pw}


def uprights(sc, layers=None):
    """Feet of the thin uprights of the model (posts, poles): -> list of (layer, x, y, z)."""
    feet = {}
    for lay, pts in sc.s["faces"]:
        P = np.array(pts); n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-9)
        if lay == "plate" or (layers and lay not in layers) or abs(n[2]) > 0.5:
            continue
        if P[:, 2].max() - P[:, 2].min() < 1.5 or (P[:, :2].max(0) - P[:, :2].min(0)).max() > 0.25:
            continue
        c = P[:, :2].mean(0); key = (lay, round(float(c[0])), round(float(c[1])), round(float(P[:, 2].min()), 2))
        feet.setdefault(key, []).append(c)
    return [(k[0], float(np.mean(v, 0)[0]), float(np.mean(v, 0)[1]), k[3]) for k, v in feet.items()]


RINGS_M = (0.45, 0.65, 0.85)   # a streak leaves the foot of a post: it crosses these rings at the same compass angle
RING_DARK = 0.07               # ...and is this much darker there than the ring 30 degrees to both sides (log)


def streaks_at_feet(sc, plate, g, layers=None):
    """For each thin upright: the luminance of the ground on rings around its foot, by compass angle. A painted
    streak is a narrow dip at the same angle on all rings. -> one row per foot that can be judged."""
    L = np.log(np.maximum(arr(plate) @ LUM, 1.0))
    L = ndi.gaussian_filter(ndi.grey_closing(L, size=(7, 7)), 2.0)   # thin joints closed, a streak is wider
    th = np.radians(np.arange(0, 360, 3)); rows = []
    for lay, fx, fy, fz in uprights(sc, layers):
        dips = []
        for r in RINGS_M:
            pr = sc.project(np.c_[fx + r * np.cos(th), fy + r * np.sin(th), np.full(len(th), fz)])
            px, py = np.round(pr[:, 0]).astype(int), np.round(pr[:, 1]).astype(int)
            ok = (px >= 0) & (px < sc.W) & (py >= 0) & (py < sc.H); ok[ok] &= g[py[ok], px[ok]]
            v = np.where(ok, L[np.clip(py, 0, sc.H - 1), np.clip(px, 0, sc.W - 1)], np.nan)
            side = np.fmin(np.roll(v, 10), np.roll(v, -10))           # the darker of the two sides, 30 degrees off:
            dips.append(v - side)                                     # a band has paving on both sides, an edge has not
        d = np.array(dips); seen = np.isfinite(d).sum(0) >= 2
        if seen.sum() < 0.6 * len(th):
            continue                                                  # foot hidden, at a wall, or off the plate
        d = np.where(np.isfinite(d), d, 0.0)
        d = np.minimum.reduce([np.roll(d, k, 1) for k in (-1, 0, 1)])  # the same angle within 3 degrees
        second = d.max(0)                                             # the dip must be there on every ring: a streak runs
        second[~seen] = 0                                             # out from the foot, a dark strip along a wall does not
        rows.append({"layer": lay, "foot": [round(fx, 2), round(fy, 2)], "px": [int(v) for v in sc.project(np.array([fx, fy, fz]))[:2]],
                     "profile": np.minimum.reduce([np.roll(second, k) for k in (-2, -1, 0, 1, 2)])})
    # One dark line at a foot can be a joint. A painted sun throws the streaks of all uprights the same way: the
    # measure is how many uprights have a dip at one common compass angle (within 6 degrees), at the best angle.
    if not rows:
        return rows, {"uprights_judged": 0, "uprights_with_streak_one_way": 0}
    Pm = np.array([r["profile"] for r in rows]); hit = Pm < -RING_DARK
    score = hit.sum(0) + np.where(hit, -Pm, 0).sum(0) / 100.0; k = int(np.argmax(score))
    for r, p in zip(rows, Pm):
        r["streak"] = bool(p[k] < -RING_DARK); r["darker"] = round(float(1 - np.exp(min(p[k], 0))), 3); del r["profile"]
    n = int(hit[:, k].sum())
    return rows, {"uprights_judged": len(rows), "uprights_with_streak_one_way": n, "that_way_compass_deg": int(np.degrees(th[k])),
                  "streak_darker": round(float(1 - np.exp(Pm[hit[:, k], k].mean())), 3) if n else 0.0}


def overlay(plate, F):
    a = arr(plate).copy(); b = F["bands"]; c = F["cand"] & ~b
    a[~F["near"]] *= 0.45
    a[c] = a[c] * 0.5 + np.array([255, 200, 0]) * 0.5
    a[b] = a[b] * 0.4 + np.array([255, 0, 60]) * 0.6
    return img(a)


def region(sc, layers, reach=2.8):
    """Where the repaint may work: ground within `reach` metres of the thin uprights (posts, poles) of the named
    model layers. Cut-outs are left out, the strip at their feet is kept in (a streak starts at the foot)."""
    g, dist, Pw = sc.ground()
    R = 20.0; x0, y0 = -45.0, -25.0; pw, ph = int(90 * R), int(70 * R)
    plan = Image.new("1", (pw, ph)); d = ImageDraw.Draw(plan); n = 0
    for lay, pts in sc.s["faces"]:
        P = np.array(pts)
        if lay not in layers or P[:, 2].min() > 0.05 + min(Pw[..., 2][g].min(), 0) or P[:, 2].max() - P[:, 2].min() < 1.5:
            continue
        if (P[:, :2].max(0) - P[:, :2].min(0)).max() > 0.25:      # thin: a post or a pole, not a wall
            continue
        d.line([((p[0] - x0) * R, (p[1] - y0) * R) for p in P], fill=1, width=2); n += 1
    dd = ndi.distance_transform_edt(~np.array(plan, bool)) / R
    ix = np.clip(((Pw[..., 0] - x0) * R).astype(int), 0, pw - 1); iy = np.clip(((Pw[..., 1] - y0) * R).astype(int), 0, ph - 1)
    return g & (dd[iy, ix] < reach), n


PROMPT = """This is a crop of a hand-painted game background: stone paving in front of old houses. The painting is meant to be lit by flat, even, shadowless daylight, because the game draws the sun's shadows itself. But the painter left cast shadows on the paving. Repaint the picture with those cast shadows removed.

What to remove: every dark shadow streak or shadow shape that a wooden post, a pole or a cloth awning throws on the stone paving. They are darker, soft-edged diagonal bands that start at the foot of each post or pole and run across several paving stones, as far as the wall behind, and a darker shape on the paving under and beside the awning. A shadow band is not a stone and not a joint: the paving stones run on under it, and a stone that is half in the band is one stone of one colour. After the repaint a post or pole stands on evenly lit paving and throws nothing, and no diagonal dark band is left anywhere on the paving.

Where a shadow lay, the stones get the same colour and brightness as the same stones next to the shadow. Every stone, joint, crack, stain and grass tuft stays exactly where it is, to the pixel: only the darkness of the shadow goes.

Keep exactly as it is: the gentle dimness deep under the wooden gallery floor and deep under the awning, the soft dark line where a wall or post meets the ground, the dark narrow passage between the houses, and every post, pole, wall, door, cart and object. The camera and framing do not move. Add nothing, remove nothing else. Same gouache and oil style, same brush texture, same colours."""


TILE = (704, 396)    # plate pixels per model call; sent enlarged 3 times so a streak is a large thing in the picture
LAP = 64


def crops(sc, reg):
    """Tiles of TILE over the box around the region, overlapping by LAP; tiles with next to no region are dropped."""
    ys, xs = np.nonzero(reg); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    tw, th = TILE; out = []
    nx = max(1, math.ceil((x1 - x0 - LAP) / (tw - LAP))); ny = max(1, math.ceil((y1 - y0 - LAP) / (th - LAP)))
    for j in range(ny):
        for i in range(nx):
            x = x0 + (0 if nx == 1 else round(i * (x1 - x0 - tw) / (nx - 1))); y = y0 + (0 if ny == 1 else round(j * (y1 - y0 - th) / (ny - 1)))
            x = int(min(max(0, x), sc.W - tw)); y = int(min(max(0, y), sc.H - th))
            if reg[y:y + th, x:x + tw].mean() > 0.02:
                out.append((x, y, tw, th))
    return out


def cmd_paint(args):
    import nb3
    sc = Scene(HERE / "page"); layers = [a for a in args if not a.startswith("--")] or ["inn_screen", "awning"]
    tag = args[args.index("--tag") + 1] if "--tag" in args else "c"
    reg, n = region(sc, layers)
    reg = ndi.binary_closing(reg, iterations=4)
    Image.fromarray((reg * 255).astype(np.uint8)).save(OUT / "flat_region.png")
    plate = Image.open(sc.page / "img" / "plate_flat.jpg").convert("RGB")
    (HERE / "prompts" / "flatfix.txt").write_text(PROMPT + "\n")
    cs = crops(sc, reg); (OUT / f"flat_crops_{tag}.json").write_text(json.dumps(cs))
    for k, (x, y, w, h) in enumerate(cs):
        f = 3; src = OUT / f"flat_crop_{k}.png"
        plate.crop((x, y, x + w, y + h)).resize((w * f, h * f), Image.LANCZOS).save(src)
        print("crop", k, (x, y, w, h), "x", f)
        nb3.call(f"flatfix_{tag}{k}", PROMPT, [src], size=f"{w * f}x{h * f}", thinking="high")


SIGMA = 1.3          # the gain is the ratio of the two pictures low-passed this far (plate pixels)
G_LO, G_HI = 1.05, 1.10   # a brightening under G_LO is the model's drift and is dropped; from G_HI on it is taken in full
RIM = 32             # a tile's word fades to nothing over this many pixels at its rim
CAP_SLACK = 0.05     # under a roof a pixel is lifted to the paving tone around it (see BAND_M) plus this, not higher
AMBIENT_M = 0.25     # how softly "under a roof" ends
MIN_PEAK = 1.12      # the core of a painted shadow is lifted at least this much by the model
TAIL_M = 0.2         # a lift is used up to this far from such a core in full, and fades out over the same again
FEATHER = 14         # the gain fades to nothing over this many pixels inside the rim of the region


def best_shift(a, b, r=4):
    """Whole-pixel shift (dx, dy) of picture b against a, by the edges of both."""
    ga = ndi.gaussian_gradient_magnitude(a @ LUM, 1.2); gb = ndi.gaussian_gradient_magnitude(b @ LUM, 1.2)
    ga -= ga.mean(); gb -= gb.mean(); best = (-1e30, 0, 0); c = np.s_[r:-r, r:-r]
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            v = float((ga[c] * np.roll(gb, (dy, dx), (0, 1))[c]).sum())
            if v > best[0]:
                best = (v, dx, dy)
    return best[1], best[2]


def cover(sc, Pw, g):
    """1 on ground that has a floor, a roof or an awning of the model straight above it, fading over AMBIENT_M."""
    R = 20.0; x0, y0 = -45.0, -25.0; pw, ph = int(90 * R), int(70 * R)
    plan = Image.new("L", (pw, ph)); d = ImageDraw.Draw(plan)
    for lay, pts in sc.s["faces"]:
        P = np.array(pts); n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-9)
        if lay != "plate" and abs(n[2]) > 0.7 and P[:, 2].min() > 1.5:
            d.polygon([((p[0] - x0) * R, (p[1] - y0) * R) for p in P], fill=255)
    c = ndi.gaussian_filter(np.asarray(plan, np.float32) / 255, AMBIENT_M * R)
    ix = np.clip(((Pw[..., 0] - x0) * R).astype(int), 0, pw - 1); iy = np.clip(((Pw[..., 1] - y0) * R).astype(int), 0, ph - 1)
    return np.where(g, c[iy, ix], 0).astype(np.float32)


def gain_field(sc, plate, tags=("c",)):
    """-> gain (H, W, 3) >= 1, exactly 1 outside the region, and the numbers of the fit.
    Rules: a tile's word fades to nothing towards its own rim and the tiles are joined by the larger gain (a
    shadow one call took out is out). Under a roof of the model a pixel is lifted no higher than the paving
    tone close around it, so a streak goes and the soft dimness there stays. A lift far from any core of MIN_PEAK is the model's drift and is
    dropped."""
    P = arr(plate); reg = np.asarray(Image.open(OUT / "flat_region.png")) > 0
    bl = lambda a: np.dstack([ndi.gaussian_filter(a[..., c], SIGMA, mode="nearest") for c in range(3)])
    g = np.zeros(P.shape, np.float32); got = np.zeros(P.shape[:2], bool); info = []
    for tag in tags:
        for k, (x, y, w, h) in enumerate(json.loads((OUT / f"flat_crops_{tag}.json").read_text())):
            f = OUT / f"flatfix_{tag}{k}_0.jpg"
            if not f.exists():
                continue
            m = arr(Image.open(f).resize((w, h), Image.LANCZOS)); p = P[y:y + h, x:x + w]
            dx, dy = best_shift(p, m); m = np.roll(m, (dy, dx), (0, 1))
            r = np.log(np.maximum(bl(m), 1.0) / np.maximum(bl(p), 1.0))
            yy, xx = np.mgrid[0:h, 0:w]
            big = 10 ** 6                                          # no fade where the tile's rim is the plate's own edge
            wt = np.clip((np.minimum.reduce([xx + (big if x < 8 else 0), w - 1 - xx + (big if x + w > sc.W - 8 else 0),
                                             yy + (big if y < 8 else 0), h - 1 - yy + (big if y + h > sc.H - 8 else 0)]) - 4) / RIM, 0, 1).astype(np.float32)
            g[y:y + h, x:x + w] = np.maximum(g[y:y + h, x:x + w], r * wt[..., None]); got[y:y + h, x:x + w] = True
            info.append({"tile": f.name, "crop": [x, y, w, h], "shift_px": [dx, dy], "median_ratio": round(float(np.exp(np.median(r @ LUM))), 3)})
    gl = g @ LUM
    ground, dist, Pw = sc.ground()
    cv = cover(sc, Pw, reg)
    D, _ = darkening(sc, plate, ground, joints=False)             # thin streaks count here, so joints are not closed
    cap = np.clip(-ndi.gaussian_filter(D, 1.0) + CAP_SLACK, 0, None)   # log lift that brings a pixel to the paving tone around it
    lim = np.where(cv > 0.01, cap / np.maximum(cv, 0.01), np.inf)   # the cap holds under a roof and lets go beside it
    keep = np.where(gl > 1e-3, np.minimum(gl, lim) / np.maximum(gl, 1e-3), 0)
    keep = ndi.gaussian_filter(np.clip(keep, 0, 1), 1.5)
    t = np.clip((np.exp(gl * keep) - G_LO) / (G_HI - G_LO), 0, 1); wgt = t * t * (3 - 2 * t)
    inner = np.clip(ndi.distance_transform_edt(np.pad(reg & got, 1, constant_values=True))[1:-1, 1:-1] / FEATHER, 0, 1)
    wgt = ndi.gaussian_filter(wgt, 1.5) * inner * keep
    seed = (np.exp(gl * keep) >= MIN_PEAK) & (wgt > 0.5)          # a real shadow is lifted at least MIN_PEAK at its core
    far = ndi.distance_transform_edt(~seed) / (TAIL_M * sc.ppm)   # its soft rim reaches TAIL_M; farther out is drift
    wgt = wgt * np.clip(2 - far, 0, 1)
    G = 1 + (np.exp(np.clip(g, 0, 0.9)) - 1) * wgt[..., None]
    G[wgt < 0.02] = 1.0; wgt[wgt < 0.02] = 0
    np.save(OUT / "flat_wgt.npy", wgt.astype(np.float16))
    return G.astype(np.float32), info


def cmd_fuse(args):
    sc = Scene(HERE / "page"); src = sc.page / "img" / "plate_flat.jpg"
    BACKUP.mkdir(parents=True, exist_ok=True)
    old = BACKUP / "plate_flat.jpg"
    plate = Image.open(old if old.exists() else src).convert("RGB")      # always from the untouched plate
    G, info = gain_field(sc, plate, tags=[a for a in args if not a.startswith("--")] or ("c",))
    np.save(OUT / "flat_gain.npy", G.astype(np.float16))
    ch = (G != 1).any(2)
    Image.fromarray((ch * 255).astype(np.uint8)).save(OUT / "flat_mask.png")
    img(arr(plate) * G).save(OUT / "flat_new_1x.png")
    print(json.dumps({"crops": info, "changed_px": int(ch.sum()), "mean_gain_where_changed": round(float((G @ LUM)[ch].mean()), 3), "max_gain": round(float(G.max()), 2)}))


def tiles_over(mask, W, H):
    """Tiles of TILE that cover the box around a mask, as few as do it, overlapping evenly."""
    ys, xs = np.nonzero(mask); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    tw, th = TILE; nx = max(1, math.ceil((x1 - x0 - LAP) / (tw - LAP))); ny = max(1, math.ceil((y1 - y0 - LAP) / (th - LAP))); out = []
    for j in range(ny):
        for i in range(nx):
            x = (x0 + x1 - tw) // 2 if nx == 1 else x0 + round(i * (x1 - x0 - tw) / (nx - 1))
            y = (y0 + y1 - th) // 2 if ny == 1 else y0 + round(j * (y1 - y0 - th) / (ny - 1))
            out.append((int(min(max(0, x), W - tw)), int(min(max(0, y), H - th)), tw, th))
    return out


def cmd_paint2x(args):
    """The same repaint on the 2x plate itself, only where the 1x pass found shadow. The 2x plate was painted
    anew from the 1x plate, so its shadows have their own, crisper edges; the 1x gain leaves a ghost of them."""
    import nb3
    sc = Scene(HERE / "page"); wgt = np.load(OUT / "flat_wgt.npy").astype(np.float32)
    src = BACKUP / "plate_flat@2x.jpg"; hi = Image.open(src if src.exists() else sc.page / "img" / "plate_flat@2x.jpg").convert("RGB")
    k = hi.width // sc.W; cs = tiles_over(wgt > 0, sc.W, sc.H); (OUT / "flat_crops_h.json").write_text(json.dumps(cs))
    for i, (x, y, w, h) in enumerate(cs):
        p = OUT / f"flat_crop_h{i}.png"
        hi.crop((x * k, y * k, (x + w) * k, (y + h) * k)).resize((w * 3, h * 3), Image.LANCZOS).save(p)
        print("crop", i, (x, y, w, h))
        if not (OUT / f"flatfix_h{i}_0.jpg").exists():
            nb3.call(f"flatfix_h{i}", PROMPT, [p], size=f"{w * 3}x{h * 3}", thinking="high")


def gain_2x(sc, k=2):
    """Gain for the 2x plate from its own repaint, inside the weights of the 1x pass (so the changed area is the same)."""
    hi = arr(Image.open(BACKUP / "plate_flat@2x.jpg")); wgt = np.load(OUT / "flat_wgt.npy").astype(np.float32)
    w2 = np.clip(np.asarray(Image.fromarray(wgt).resize((sc.W * k, sc.H * k), Image.BICUBIC)), 0, 1); w2[w2 < 0.02] = 0
    bl = lambda a: np.dstack([ndi.gaussian_filter(a[..., c], SIGMA * k, mode="nearest") for c in range(3)])
    g = np.zeros(hi.shape, np.float32); info = []
    for i, (x, y, w, h) in enumerate(json.loads((OUT / "flat_crops_h.json").read_text())):
        m = arr(Image.open(OUT / f"flatfix_h{i}_0.jpg").resize((w * k, h * k), Image.LANCZOS)); p = hi[y * k:(y + h) * k, x * k:(x + w) * k]
        dx, dy = best_shift(p, m); m = np.roll(m, (dy, dx), (0, 1))
        r = np.log(np.maximum(bl(m), 1.0) / np.maximum(bl(p), 1.0))
        yy, xx = np.mgrid[0:h * k, 0:w * k]
        wt = np.clip((np.minimum.reduce([xx, w * k - 1 - xx, yy, h * k - 1 - yy]) - 4 * k) / (RIM * k), 0, 1).astype(np.float32)
        s = np.s_[y * k:(y + h) * k, x * k:(x + w) * k]; g[s] = np.maximum(g[s], r * wt[..., None])
        info.append({"tile": f"flatfix_h{i}_0.jpg", "shift_px": [dx, dy]})
    G1 = up2(np.load(OUT / "flat_gain.npy").astype(np.float32), k)
    lim = np.log(G1 @ LUM) + 0.10                                   # no more than the 1x pass lifted, plus a little for the crisper edge
    gl = g @ LUM; keep = np.where(gl > 1e-3, np.minimum(gl, lim) / np.maximum(gl, 1e-3), 0)
    G = 1 + (np.exp(np.clip(g * keep[..., None], 0, 0.9)) - 1) * w2[..., None]
    G[w2 == 0] = 1.0
    return G.astype(np.float32), info


def up2(G, f):
    """The gain picture enlarged f times, still exactly 1 where it was 1 (plus the 2 px the enlarging smears)."""
    H, W = G.shape[:2]
    out = np.dstack([np.asarray(Image.fromarray(G[..., c] - 1).resize((W * f, H * f), Image.BICUBIC)) for c in range(3)])
    out = np.clip(out, 0, None); out[out < 0.004] = 0
    return out + 1


def targets(page):
    """Every picture that holds the flat plate's paving: (file, scale, kind)."""
    t = [(page / "img" / "plate_flat.jpg", 1), (page / "img" / "plate_wet.jpg", 1), (page / "img" / "plate_flat@2x.jpg", 2)]
    return [(f, k) for f, k in t if f.exists()]


def cmd_carry(args):
    """The same gain on every picture that shows this paving. Each file is read from its backup (made once), so
    running this twice gives the same files."""
    import jpegpatch, shutil
    sc = Scene(HERE / "page"); G = np.load(OUT / "flat_gain.npy").astype(np.float32)
    BACKUP.mkdir(parents=True, exist_ok=True); rep = []
    for f, k in targets(sc.page):
        b = BACKUP / f.name
        if not b.exists():
            shutil.copy2(f, b)
        if k == 1:
            Gk = G
        elif f.name.startswith("plate_flat@") and (OUT / "flat_crops_h.json").exists():
            Gk, inf2 = gain_2x(sc, k); np.save(OUT / "flat_gain_2x.npy", Gk.astype(np.float16)); print(inf2)
        else:
            Gk = up2(G, k)
        old = np.asarray(Image.open(b).convert("RGB")); ch = (Gk != 1).any(2)
        new = old.copy(); new[ch] = np.clip(old[ch] * Gk[ch] + 0.5, 0, 255).astype(np.uint8)
        ch &= (new != old).any(2)
        info, mask = jpegpatch.patch(b, new, ch, f)
        Image.fromarray((mask * 255).astype(np.uint8)).save(OUT / f"flat_mask_{f.stem.replace('@', '_')}.png")
        info["file"] = str(f.relative_to(HERE)); info["scale"] = k; info["px_gain_not_1"] = int(ch.sum()); rep.append(info); print(json.dumps(info))
    # painted pieces that lie over the plate (anim.json, blend "normal") and the cut-out layers
    m = (G != 1).any(2); over = []
    anim = sc.page / "anim" / "anim.json"
    for e in (json.loads(anim.read_text()) if anim.exists() else []):
        sub = m[e["y"]:e["y"] + e["h"], e["x"]:e["x"] + e["w"]]
        if e.get("blend") != "normal" or not sub.any():
            continue
        a = np.asarray(Image.open(anim.parent / e["name"] / e["mask"]).convert("L").resize((e["w"], e["h"]))) > 8 if e.get("mask") else np.ones(sub.shape, bool)
        over.append({"patch": e["name"], "px_of_it_drawn_in_the_changed_area": int((sub & a).sum())})
    lay = []
    for L in sc.cfg["layers"]:
        im = Image.open(sc.page / L["file"]); a = np.asarray(im.split()[-1]) > 24
        rgb = np.asarray(im.convert("RGB")); sub = m[L["y"]:L["y"] + a.shape[0], L["x"]:L["x"] + a.shape[1]]
        lay.append({"layer": L["name"], "holds_colour": bool((rgb[a] != 255).any()), "px_in_changed_area": int((sub & a[:sub.shape[0], :sub.shape[1]]).sum())})
    (OUT / "flat_carry.json").write_text(json.dumps({"files": rep, "patches": over, "layers": lay}, indent=1))
    print("patches:", over); print("layers that hold colour:", [l for l in lay if l["holds_colour"]])
    assert not any(o["px_of_it_drawn_in_the_changed_area"] for o in over), "a painted patch lies in the changed area: carry the gain into its frames"


def fine(a, s=1.0):
    """Fine detail: how much the log luminance differs from itself low-passed by s pixels."""
    L = np.log(np.maximum(a @ LUM, 4.0)); return L - ndi.gaussian_filter(L, s)


def cmd_check(args):
    """Numbers on the finished files against the backups."""
    sc = Scene(HERE / "page"); out = {}
    for f, k in targets(sc.page):
        old = arr(Image.open(BACKUP / f.name)); new = arr(Image.open(f))
        mask = np.asarray(Image.open(OUT / f"flat_mask_{f.stem.replace('@', '_')}.png")) > 0
        G = np.load(OUT / "flat_gain.npy").astype(np.float32); core = (G @ LUM > 1.1) if k == 1 else (up2(G, k) @ LUM > 1.1)
        core &= mask
        ring = ndi.binary_dilation(mask, iterations=12 * k) & ~mask
        edge = ndi.binary_dilation(mask, iterations=6 * k) & ~ndi.binary_erosion(mask, iterations=6 * k)
        fo, fn = fine(old, 1.5 * k), fine(new, 1.5 * k)             # joints: the fine picture before and after
        cc = lambda m: round(float(np.corrcoef(fo[m], fn[m])[0, 1]), 4)
        do, dn = fine(old, 1.0), fine(new, 1.0)                     # sharpness at the file's own pixel
        out[f.name] = {"px_changed_outside_mask": int(((old != new).any(2) & ~mask).sum()), "mask_px": int(mask.sum()),
                       "px_changed_inside_mask": int(((old != new).any(2) & mask).sum()),
                       "joints_same_place_in_lifted_core": cc(core), "joints_same_place_across_mask_edge": cc(edge),
                       "fine_detail_core_before": round(float(do[core].std()), 4), "fine_detail_core_after": round(float(dn[core].std()), 4),
                       "fine_detail_ring_outside": round(float(dn[ring].std()), 4),
                       "shift_px_old_to_new_in_mask_box": list(best_shift(*(lambda b: (old[b], new[b]))(np.s_[slice(*np.nonzero(mask.any(1))[0][[0, -1]]), slice(*np.nonzero(mask.any(0))[0][[0, -1]])])))}
        print(f.name, json.dumps(out[f.name]))
    P0 = Image.open(BACKUP / "plate_flat.jpg").convert("RGB"); P1 = Image.open(sc.page / "img" / "plate_flat.jpg").convert("RGB")
    reg = np.asarray(Image.open(OUT / "flat_region.png")) > 0
    for tag, P in (("before", P0), ("after", P1)):
        F = find(sc, P); F["measure"]["band_px_in_region"] = int((F["bands"] & reg).sum()); out["painted_shadow_" + tag] = F["measure"]
        overlay(P, F).save(OUT / f"flat_find_{tag}.jpg", quality=88); print(tag, json.dumps(F["measure"]))
    out["spent_usd"] = spent()
    EV.mkdir(parents=True, exist_ok=True); (EV / "measure.json").write_text(json.dumps(out, indent=1))


def pair(a, b, box, label=("before", "after"), side=False, scale=1):
    """Two crops of the same box, stacked (or side by side), with a word on each."""
    A, B = [x.crop(box).resize(((box[2] - box[0]) * scale, (box[3] - box[1]) * scale), Image.LANCZOS) for x in (a, b)]
    w, h = A.size; o = Image.new("RGB", (w * 2 + 8, h) if side else (w, h * 2 + 8), (20, 20, 20))
    o.paste(A, (0, 0)); o.paste(B, (w + 8, 0) if side else (0, h + 8)); d = ImageDraw.Draw(o)
    for t, xy in zip(label, ((6, 4), (w + 14, 4) if side else (6, h + 12))):
        d.rectangle((xy[0] - 3, xy[1] - 2, xy[0] + 8 * len(t), xy[1] + 12), fill=(0, 0, 0)); d.text(xy, t, fill=(255, 255, 255))
    return o


def cmd_evidence(args):
    sc = Scene(HERE / "page"); EV.mkdir(parents=True, exist_ok=True); im = lambda p: Image.open(p).convert("RGB")
    o1, n1 = im(BACKUP / "plate_flat.jpg"), im(sc.page / "img" / "plate_flat.jpg")
    o2, n2 = im(BACKUP / "plate_flat@2x.jpg"), im(sc.page / "img" / "plate_flat@2x.jpg")
    ow, nw = im(BACKUP / "plate_wet.jpg"), im(sc.page / "img" / "plate_wet.jpg")
    GA, AW = (600, 860, 1200, 1080), (0, 900, 600, 1120)             # the two changed areas, plate pixels
    x2 = lambda b: tuple(v * 2 for v in b)
    show = []
    def put(name, picture, title, caption):
        picture.save(EV / name, quality=92); show.append({"file": name, "title": title, "caption": caption})
    put("01_gallery_1x.jpg", pair(o1, n1, GA), "Under the gallery, 1x plate, shown 1:1", "Top: before. Bottom: after. The diagonal streaks from the foot of each post are gone. The stones and joints are the old ones: the old pixels were only made brighter.")
    put("02_gallery_2x.jpg", pair(o2, n2, x2(GA)), "Under the gallery, 2x plate, shown 1:1", "Top: before. Bottom: after. This is what zoom 2 shows. The grain of the stone inside the changed area is the 2x plate's own.")
    put("03_awning_1x.jpg", pair(o1, n1, AW), "Under the awning, 1x plate, shown 1:1", "Top: before. Bottom: after. Both pole streaks and the awning's hard-edged shadow are gone. The dark under the awning cloth stays.")
    put("04_awning_2x.jpg", pair(o2, n2, x2(AW)), "Under the awning, 2x plate, shown 1:1", "Top: before. Bottom: after.")
    w = Image.new("RGB", (1208, 448), (20, 20, 20)); w.paste(pair(ow, nw, GA, side=True), (0, 0)); w.paste(pair(ow, nw, AW, side=True), (0, 228))
    put("05_wet_1x.jpg", w, "Wet plate, both areas, shown 1:1", "Left: before. Right: after. The wet plate got the same brightening as the dry plate, so the fade from dry to wet shows no shadow either.")
    m = np.asarray(Image.open(OUT / "flat_mask_plate_flat.png")) > 0; G = np.load(OUT / "flat_gain.npy").astype(np.float32)
    a = arr(n1) * 0.55; a[m] = a[m] + np.array([0, 60, 90]); lift = (G @ LUM) > 1.0; a[lift] = arr(n1)[lift] * 0.5 + np.array([255, 40, 80]) * 0.5
    put("06_mask.jpg", img(a).crop((0, 700, 1400, 1260)), "The mask", "Red: pixels that were made brighter. Blue: the JPEG blocks around them that were written anew (they hold the same picture, coded again). Everything else in the file is the old data, bit for bit.")
    f0, f1 = im(OUT / "flat_find_before.jpg"), im(OUT / "flat_find_after.jpg")
    put("07_found_by_rule.jpg", pair(f0, f1, (0, 760, 1400, 1160)), "What the rule finds", "Red: long narrow dark bands on open ground (the rule's painted shadows). Yellow: dark ground that is not long and narrow, or runs along a wall under a roof (wanted). Dimmed: not searched. Top: before. Bottom: after.")
    for area, (w_, h_) in (("gallery", (1000, 500)), ("awning", (700, 400))):
        o = Image.new("RGB", (w_ * 2 + 8, h_ * 3 + 16), (20, 20, 20)); d = ImageDraw.Draw(o)
        for j, t in enumerate(("09", "15", "18")):
            for i, tag in enumerate(("before", "after")):
                o.paste(im(EV / f"page_{area}_{t}h_z1_{tag}.jpg"), (i * (w_ + 8), j * (h_ + 8)))
                d.rectangle((i * (w_ + 8) + 3, j * (h_ + 8) + 2, i * (w_ + 8) + 110, j * (h_ + 8) + 16), fill=(0, 0, 0)); d.text((i * (w_ + 8) + 6, j * (h_ + 8) + 4), f"{t}:00 {tag}", fill=(255, 255, 255))
        put(f"0{8 if area == 'gallery' else 9}_page_{area}_zoom1.jpg", o, f"The page, {area}, zoom 1, shadows on", "Rows: 09:00, 15:00, 18:00. Left: before. Right: after. Only the page's own moving shadows are left on the ground.")
    for n_, area, box in (("10", "gallery", (0, 500, 1400, 1000)), ("11", "awning", (0, 250, 1400, 800))):
        o = Image.new("RGB", (box[2] - box[0], (box[3] - box[1]) * 2 + 8), (20, 20, 20))
        for i, tag in enumerate(("before", "after")):
            o.paste(im(EV / f"page_{area}_09h_z2_{tag}.jpg").crop(box), (0, i * (box[3] - box[1] + 8)))
        put(f"{n_}_page_{area}_zoom2_0900.jpg", o, f"The page, {area}, zoom 2, 09:00, shown 1:1", "Top: before, the painted streak crosses the live shadow. Bottom: after.")
    put("12_not_fixed.jpg", pair(n1.crop((1560, 950, 2360, 1440)), n1.crop((560, 640, 1360, 1130)), (0, 0, 800, 490), label=("tree and fountain", "wall and deck of the gallery"), side=True),
        "Painted shadows that are still in the plate", "Left: the soft grey shadow of the tree on the paving towards the jars, and a dark rim at the fountain. Right: thin shadows of the braces on the wall under the gallery and of the balusters on the gallery floor. None of these is on open ground next to a post, so this round did not touch them.")
    (EV / "show.json").write_text(json.dumps(show, indent=1))
    print(len(show), "pictures")


def spent():
    import csv
    return round(sum(float(r["usd"]) for r in csv.DictReader(open(HERE / "ledger.csv")) if r["name"].startswith("flatfix_")), 4)


def cmd_measure(args):
    page = pathlib.Path(args[0]) if args and not args[0].startswith("--") else HERE / "page"
    plate = pathlib.Path(args[args.index("--plate") + 1]) if "--plate" in args else page / "img" / "plate_flat.jpg"
    tag = args[args.index("--tag") + 1] if "--tag" in args else "now"
    sc = Scene(page); P = Image.open(plate).convert("RGB").resize((sc.W, sc.H), Image.LANCZOS)
    F = find(sc, P)
    EV.mkdir(parents=True, exist_ok=True)
    overlay(P, F).save(OUT / f"flat_find_{tag}.jpg", quality=88)
    reg = OUT / "flat_region.png"
    if reg.exists() and (sc.W, sc.H) == Image.open(reg).size:        # the same count inside the repaint region
        r = np.asarray(Image.open(reg)) > 0
        F["measure"]["band_px_in_region"] = int((F["bands"] & r).sum()); F["measure"]["dark_px_in_region"] = int((F["cand"] & r).sum())
    (OUT / f"flat_find_{tag}.json").write_text(json.dumps({"plate": str(plate), **F["measure"], "feet": F["feet"], "rows": F["rows"]}, indent=1))
    print(json.dumps(F["measure"])); [print(r) for r in F["feet"]]
    return sc, P, F


if __name__ == "__main__":
    {"measure": cmd_measure, "paint": cmd_paint, "fuse": cmd_fuse, "paint2x": cmd_paint2x, "carry": cmd_carry, "check": cmd_check, "evidence": cmd_evidence}[sys.argv[1]](sys.argv[2:])
