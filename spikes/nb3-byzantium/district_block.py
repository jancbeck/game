#!/usr/bin/env python3
"""Track BLOCK: the district block as one complete scene at the inn corner's quality.

    district_block.py paint [sfx]        all six frames (2 x 3, 2880 x 1440, wide overlap), one method, checks, one retry  -> out/d4_canvas.png
    district_block.py frame X0 Y0 [sfx]  one frame of it
    district_block.py shadows            measure painted cast shadows (ground and walls)                                  -> out/d4_shadow.json
    district_block.py flat               take them out by rule (gain only, no pixel moves)                               -> out/d4_flat.png
    district_block.py joins              brightness and stone size across the frame joins                                -> out/d4_joins.json
    (props, scene, audit, loops: block_props.py, block_scene.py, block_loops.py)

What differs from district_look.screen:
- All frames come from one method: the box render plus the inn plate as the standard for the finish, no draft.
- Frames overlap by 640 px side by side and 720 px above each other (was 256 and 192): a frame sees a third to a
  half of its picture as finished paint of its neighbours, so stone size and tone are given, not guessed.
- Painted cast shadows are measured per frame where they lie (not one brightness ratio), named in the retry, and what
  is left is taken out by rule afterwards.
- Things the model does not have are looked for by a vision model's list against the model's list (block_see.py).
- Stone size is measured against the inn plate.
"""
import csv, json, math, pathlib, sys, time
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
HERE = pathlib.Path(__file__).resolve().parent
OUT, PR = HERE / "out", HERE / "prompts"
INN1 = HERE / "page/img/plate_flat.jpg"
CANVAS, KNOWN, LOG = OUT / "d4_canvas.png", OUT / "d4_known.png", OUT / "d4_screens.json"
FW, FH, EDGE = 2880, 1440, 16
XS, YS = (0, 2240), (0, 720, 1440)
NB_CAP = 9.0
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def own_spend(prefix="d4"):
    return sum(float(r["usd"]) for r in csv.DictReader((HERE / "ledger.csv").open()) if r["name"].startswith(prefix))


def mods():
    import district as D, district_paint as DP, district_look as DL
    if not D.B.OBJECTS:
        D.build()
    return D, DP, DL


_cache = {}


def block_maps():
    """ids, box render, world position of every pixel of the block, and masks that follow from them."""
    if _cache:
        return _cache
    D, DP, DL = mods()
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png")); blk = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB"))
    z = np.load(OUT / "d2_block_z.npy")
    D.frame(D.BLOCK["sx0"], D.BLOCK["su0"], DP.BW, DP.BH, D.PPM, 1)
    P = D.B.world_of(np.where(np.isfinite(z), z, 0)).astype(np.float32)
    gid = D.B.OBJECTS["ground"]["id"]
    g = ids == gid
    # level paving: the most common colour of the ground object
    cols, cnt = np.unique(blk[g].reshape(-1, 3), axis=0, return_counts=True); pave = cols[cnt.argmax()].astype(int)
    paving = g & (np.abs(blk.astype(int) - pave).max(2) <= 3)
    # ground that has a roof of the model above it (gallery floor, awning, stall cloth): dim there is wanted
    R = 20.0; x0, y0 = -60.0, -70.0; pw, ph = int(130 * R), int(110 * R)
    plan = Image.new("L", (pw, ph)); d = __import__("PIL.ImageDraw", fromlist=["x"]).Draw(plan)
    trees = {o["id"] for n_, o in D.B.OBJECTS.items() if n_.startswith("tree")}
    for i, col, pts in D.B.FACES:
        if i == gid:
            continue
        Q = np.array(pts); n = np.cross(Q[1] - Q[0], Q[2] - Q[0]); n = n / (np.linalg.norm(n) + 1e-9)
        if abs(n[2]) > 0.5 and 1.5 < Q[:, 2].min() < 4.5 and i not in trees:            # a gallery floor, an awning, a stall's cloth: not eaves, not a tree's crown
            d.polygon([((p[0] - x0) * R, (p[1] - y0) * R) for p in Q], fill=255)
    cov = np.asarray(plan.filter(ImageFilter.MaxFilter(11))) > 0
    ix = np.clip(((P[..., 0] - x0) * R).astype(int), 0, pw - 1); iy = np.clip(((P[..., 1] - y0) * R).astype(int), 0, ph - 1)
    cols2 = sorted(zip(cnt, map(tuple, cols)), reverse=True)
    sea = np.array(D.B.COL["sea"])
    stepc = next((np.array(c, int) for k, c in cols2 if np.abs(np.array(c, int) - pave).max() > 8 and np.abs(np.array(c, int) - sea).max() > 40
                  and abs(c[0] / max(1, c[2]) - pave[0] / pave[2]) < 0.05), None)                    # the flights of steps: paving colour, shaded
    steps = g & (np.abs(blk.astype(int) - stepc).max(2) <= 4) if stepc is not None else np.zeros_like(g)
    _cache.update(steps=steps)
    _cache.update(ids=ids, blk=blk, P=P, z=z, ground=g, paving=paving, covered=paving & cov[iy, ix], gid=gid, names={o["id"]: n for n, o in D.B.OBJECTS.items()})
    return _cache


def lum(a):
    return np.asarray(a, np.float32) @ LUM


def nblur(a, w, s):
    return ndi.gaussian_filter(a * w, s) / np.maximum(ndi.gaussian_filter(w.astype(np.float32), s), 1e-4)


# ------------------------------------------------------------------------------ painted cast shadows, by measure
DARK = 0.10          # a painted shadow is at least this much darker than the paving around (log; 0.10 = 9.5 %)
CONTACT_PX = 16      # 0.22 m at the foot of things: contact dark is wanted
REACH_PX = 44        # a cast shadow starts within 0.6 m of the thing that throws it
MIN_M2 = 0.25
PPM = 73.0


def shadow_ground(rgb, x0=0, y0=0, with_field=False, cls="paving"):
    """Painted cast shadow on level paving of a frame (block pixels x0, y0). A shadow is a patch at least DARK darker
    than the paving tone 4 m around it, with the paving's own colour (mud and moss are browner or greener), that
    begins at the foot of something of the model. Not counted: the 0.22 m at a foot, ground under a roof of the model.
    -> {m2, share_of_paving_pct, places: [{by, m2, where}]}, mask, and the darkening field (log) for the cure."""
    M = block_maps()
    a = np.asarray(rgb, np.float32); h, w = a.shape[:2]
    sl = (slice(y0, y0 + h), slice(x0, x0 + w))
    pav, ids, cov = M[cls][sl], M["ids"][sl], M["covered"][sl]
    obj = (ids != M["gid"])
    g = lum(a)
    gj = ndi.grey_closing(g, size=(7, 7))                         # paving joints closed
    L = np.log(np.maximum(gj, 4.0))
    dist = ndi.distance_transform_edt(~obj)
    wloc = pav.astype(np.float32)
    Ls = nblur(L, wloc, 7.0)
    far = (pav & (dist > 110)).astype(np.float32)                 # paving more than 1.5 m from everything: the tone of the place
    if far.sum() < 20000:
        far = wloc
    k = 6                                                         # the wide tone at 1/6 size: sigma 4 m
    sm = lambda m: np.asarray(Image.fromarray(m.astype(np.float32)).resize((w // k, h // k), Image.BOX))
    num, den = ndi.gaussian_filter(sm(L * far), 292 / k), ndi.gaussian_filter(sm(far), 292 / k)
    ref = np.where(den > 0.02, num / np.maximum(den, 1e-4), np.median(L[far > 0]))
    ref = np.asarray(Image.fromarray(ref.astype(np.float32)).resize((w, h), Image.BILINEAR))
    Dk = np.where(pav, Ls - ref, 0)
    # colour: red to blue and green to red against the place's own
    def ratio(c1, c2):
        v = np.log(np.maximum(a[..., c1], 4) / np.maximum(a[..., c2], 4))
        loc = nblur(v, wloc, 7.0); wide = np.median(v[far > 0])
        return loc - wide
    rb, gr = ratio(0, 2), ratio(1, 0)
    cand = pav & (Dk < -DARK) & (rb < 0.07) & (gr < 0.035) & (dist > CONTACT_PX) & ~cov
    cand = ndi.binary_opening(cand, iterations=3)
    lab, n = ndi.label(cand)
    near = ndi.binary_dilation(obj, iterations=1) | (dist <= REACH_PX)
    places, mask = [], np.zeros((h, w), bool)
    if n:
        sizes = ndi.sum(np.ones_like(lab), lab, range(1, n + 1)); touch = ndi.maximum(near, lab, range(1, n + 1))
        _, (iy, ix) = ndi.distance_transform_edt(~obj, return_indices=True)
        for i in range(1, n + 1):
            m2 = sizes[i - 1] / (PPM * PPM * 0.616)               # a pixel of level ground is 1/73 m by 1/(73 sin 38) m
            if not touch[i - 1] or m2 < MIN_M2:
                continue
            m = lab == i; mask |= m
            ys, xs = np.nonzero(m); j = np.argmin(dist[ys, xs])
            by = M["names"].get(int(ids[iy[ys[j], xs[j]], ix[ys[j], xs[j]]]), "?")
            places.append({"by": by, "m2": round(float(m2), 2), "darker_pct": round(float((1 - np.exp(Dk[m].mean())) * 100), 1),
                           "where": ["upper", "middle", "lower"][min(2, int(ys.mean() / h * 3))] + " " + ["left", "centre", "right"][min(2, int(xs.mean() / w * 3))],
                           "box": [int(xs.min()) + x0, int(ys.min()) + y0, int(xs.max()) + x0, int(ys.max()) + y0]})
    res = {"m2": round(sum(p["m2"] for p in places), 2), "share_of_paving_pct": round(float(mask.sum() / max(1, pav.sum()) * 100), 2),
           "places": sorted(places, key=lambda p: -p["m2"])}
    return (res, mask, Dk, ref, far > 0) if with_field else (res, mask)


def wall_faces():
    """Every wall face of the model in the block that is large enough to measure: (object, face colour) -> mask.
    A face is the pixels of one building that the box render shows in one flat wall tone."""
    M = block_maps(); D, DP, DL = mods()
    if "faces" in M:
        return M["faces"]
    out = {}
    wallcols = [np.array(D.B.COL[c]) for c in ("wall", "wall2", "plaster", "stone")]
    for hs in D.PL.HOUSES:
        n = hs[0]
        if n not in D.B.OBJECTS:
            continue
        m = M["ids"] == D.B.OBJECTS[n]["id"]
        if m.sum() < 30000:
            continue
        ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        sub = M["blk"][y0:y1, x0:x1].astype(int); ms = m[y0:y1, x0:x1]
        cols, cnt = np.unique(sub[ms].reshape(-1, 3), axis=0, return_counts=True)
        for c, k in zip(cols, cnt):
            if k < 12000:
                continue
            # a wall tone: one of the wall colours times a shade (same ratios), and not a roof
            if not any(np.abs(c / max(1, c.max()) - wc / wc.max()).max() < 0.03 for wc in wallcols):
                continue
            f = np.zeros(m.shape, bool); f[y0:y1, x0:x1] = ms & (np.abs(sub - c).max(2) <= 2)
            out[(n, tuple(int(v) for v in c))] = f
    M["faces"] = out
    return out


def shadow_walls(rgb):
    """Walls of the whole block: the model lights every face of a house alike. Measured per face:
    - side: its median brightness against the brightest face of the same house (1.0 = alike);
    - eave: how dark the 0.7 m under its upper edge is against the wall below (1.0 = no band)."""
    a = np.asarray(rgb, np.float32); g = lum(a)
    F = wall_faces(); res = {}; med = {}
    for (n, c), f in F.items():
        v = g[f]; m0 = np.median(v); med[(n, c)] = float(np.median(v[v > 0.6 * m0]))      # without openings
    for (n, c), f in F.items():
        best = max(v for (n2, c2), v in med.items() if n2 == n)
        prof = eave_profile(g, f, med[(n, c)])
        res[f"{n} {'%02x%02x%02x' % c}"] = {"px": int(f.sum()), "side": round(med[(n, c)] / best, 3), "eave": round(float(prof[:40].mean()), 3) if prof is not None else None}
    return res


def eave_profile(g, f, m0, depth=120):
    """Median brightness of a wall face by distance below its own upper edge (in px), over the face's columns, as a
    share of the face's median. None for a face without an upper edge of its own (hidden behind a roof)."""
    ys, xs = np.nonzero(f)
    if len(ys) < 12000:
        return None
    x0, x1 = xs.min(), xs.max() + 1; y0, y1 = ys.min(), ys.max() + 1
    sub = f[y0:y1, x0:x1]; top = sub.argmax(0); has = sub.any(0)
    hgt = sub.sum(0)
    cols = np.nonzero(has & (hgt > depth + 30))[0]
    if len(cols) < 60:
        return None
    rows = top[cols][None, :] + np.arange(depth)[:, None]
    v = g[y0:y1, x0:x1][np.clip(rows, 0, y1 - y0 - 1), cols[None, :]]
    ok = sub[np.clip(rows, 0, y1 - y0 - 1), cols[None, :]]
    v = np.where(ok & (v > 0.6 * m0), v, np.nan)
    with np.errstate(all="ignore"):
        p = np.nanmedian(v, 1) / np.nanmedian(v[60:], axis=None)
    return np.nan_to_num(p, nan=1.0)


def flat(src=None, dst=None, with_mattes=True):
    """The cure by rule: multiply, never move.
    Ground: each found shadow has one depth k (its median darkening). A pixel in and 8 px around it is lifted by k
    times how far it is dark itself (0..1, from its own tone with the joints closed), so the lift ends exactly at the
    shadow's painted edge and a stone that was not in shade is left alone. The shadow's colour cast goes the same way.
    Steps: the same with a smooth lift (treads and risers differ too much for a per-pixel rule).
    Walls: a face darker than its house's brightest face is lifted to it, pixel by pixel only as far as the pixel is
    darker than that face; the band under the eaves is lifted by 70 % of what it lacks (soft dark under a roof edge stays)."""
    src = pathlib.Path(src or CANVAS); dst = pathlib.Path(dst or OUT / "d4_flat.png")
    im = Image.open(src).convert("RGB"); a = np.asarray(im, np.float32); M = block_maps()
    res0, mask, Dk, ref, far = shadow_ground(a, with_field=True)
    obj = M["ids"] != M["gid"]; dist = ndi.distance_transform_edt(~obj)
    # second pass, once the things are cut from the paint (block_props.py extract): the paint's own outlines say where a thing
    # ends and its shadow begins. Nothing inside a matte is lifted, and nothing within 4 px of one (the contact line stays).
    paint_obj = None
    if with_mattes and (OUT / "d4_mattes.json").exists():
        paint_obj = np.zeros(obj.shape, bool)
        for f in OUT.glob("d4_matte_*.png"):
            paint_obj |= np.asarray(Image.open(f)) > 100
        dist_p = ndi.distance_transform_edt(~paint_obj)
    g = lum(a); L1 = ndi.gaussian_filter(np.log(np.maximum(ndi.grey_closing(g, size=(7, 7)), 4.0)), 1.5)
    D1 = np.clip(ref - L1, 0, 0.8)
    lift = np.zeros(g.shape, np.float32); cast = np.zeros(g.shape + (3,), np.float32)
    la = np.log(np.maximum(a, 4.0)); chroma = la - la.mean(2, keepdims=True); c_far = np.median(chroma[far], 0)
    chs = ndi.gaussian_filter(chroma, (2, 2, 0)); dist_in = ndi.distance_transform_edt(obj)
    lab, n = ndi.label(mask)
    for i, slc in enumerate(ndi.find_objects(lab), 1):
        pad = 64; sl = (slice(max(0, slc[0].start - pad), slc[0].stop + pad), slice(max(0, slc[1].start - pad), slc[1].stop + pad))
        m = lab[sl] == i; k = float(np.median(D1[sl][m]))
        if k < 0.03:
            continue
        cc = np.median(chroma[sl][m], 0) - c_far
        zone = ndi.binary_dilation(m, iterations=8) & M["paving"][sl] & ~M["covered"][sl] & (dist[sl] > 6)
        # the foot of the thing that throws it: the paint's wall is seldom exactly on the model's, so ground-coloured dark
        # paint within 0.4 m of the shadow, up to 0.4 m inside the model's outline, is the same shadow
        like = np.abs(chs[sl] - (c_far + cc)[None, None, :]).max(2) < 0.07
        zone |= ndi.binary_dilation(m, iterations=60) & (dist[sl] <= 6) & (dist_in[sl] < 70) & like & ~M["covered"][sl]
        if paint_obj is not None:
            zone &= dist_p[sl] > 4
        w = np.clip(ndi.gaussian_filter(zone.astype(np.float32), 2.0) * 1.5, 0, 1) * zone
        member = np.clip(D1[sl] / k, 0, 1.6) * w
        new = k * member
        better = new > lift[sl]
        lift[sl] = np.where(better, new, lift[sl])
        cast[sl] = np.where(better[..., None], np.minimum(member, 1)[..., None] * cc[None, None, :], cast[sl])
    G3 = np.exp(lift[..., None] - cast)
    # steps: smooth lift
    res0s, mask_s, Dks, refs, fars = shadow_ground(a, with_field=True, cls="steps")
    grow = ndi.binary_dilation(mask_s, iterations=10) & M["steps"]
    wgt = ndi.gaussian_filter(grow.astype(np.float32), 5.0) * M["steps"]
    G3 *= np.exp(np.clip(-ndi.gaussian_filter(Dks, 2.0), 0, 0.5) * np.clip(wgt * 1.6, 0, 1))[..., None]
    G = np.ones(a.shape[:2], np.float32)
    walls0 = shadow_walls(a); log = {}; F = wall_faces(); med = {}
    for (n_, c), f in F.items():
        v = g[f]; med[(n_, c)] = float(np.median(v[v > 0.6 * np.median(v)]))
    for (n_, c), f in F.items():
        key = f"{n_} {'%02x%02x%02x' % c}"; side = walls0[key]["side"]
        if side < 0.94:
            target = max(v for (n2, c2), v in med.items() if n2 == n_)
            gain = min(1.0 / side, 1.5)
            fe = ndi.binary_erosion(f, iterations=4); wf = np.clip(ndi.gaussian_filter(fe.astype(np.float32), 2.5) * 1.3, 0, 1) * f
            tone = nblur(g, f.astype(np.float32), 5.0)
            gpx = np.clip(np.minimum(gain, target * 1.04 / np.maximum(tone, 1.0)), 1.0, None)     # a pixel already as bright as the lit face is not a shaded wall
            G *= 1 + (gpx - 1) * wf; log[key] = {"side_gain": round(gain, 3)}
        prof = eave_profile(g, f, med[(n_, c)])
        if prof is not None and prof[:40].mean() < 0.95:
            p = ndi.gaussian_filter1d(np.minimum(prof, 1.0), 4)
            gain1d = 1 + 0.7 * (1 / np.maximum(p, 0.6) - 1); gain1d[-20:] = 1 + (gain1d[-20] - 1) * np.linspace(1, 0, 20)
            ys, xs = np.nonzero(f); x0, x1 = xs.min(), xs.max() + 1; y0, y1 = ys.min(), ys.max() + 1
            sub = f[y0:y1, x0:x1]; top = np.where(sub.any(0), sub.argmax(0), 10 ** 6)
            dpt = np.arange(y1 - y0)[:, None] - top[None, :]
            gg = np.where((dpt >= 0) & (dpt < len(gain1d)) & sub, gain1d[np.clip(dpt, 0, len(gain1d) - 1)], 1.0)
            # only where the paint is darker than the wall below: a roof edge the painter drew lower is not lifted
            tone = g[y0:y1, x0:x1] / med[(n_, c)]
            gg = np.where(tone < 1.0, gg, 1.0)
            G[y0:y1, x0:x1] *= gg; log.setdefault(key, {})["eave_gain_max"] = round(float(gain1d.max()), 3)
    G = ndi.gaussian_filter(G, 1.2)
    out = np.clip(a * G[..., None] * G3 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(out).save(dst)
    res1, _ = shadow_ground(out); res1s, _ = shadow_ground(out, cls="steps"); walls1 = shadow_walls(out)
    Gt = G * G3.mean(2)
    rep = {"ground_before": res0, "ground_after": res1, "steps_before": res0s, "steps_after": res1s, "walls_before": walls0, "walls_after": walls1, "wall_gains": log,
           "pixels_changed_pct": round(float((np.abs(Gt - 1) > 0.01).mean() * 100), 2), "largest_gain": round(float(Gt.max()), 3), "pixels_moved": 0}
    (OUT / "d4_flat.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({"ground_m2": [res0["m2"], res1["m2"]], "steps_m2": [res0s["m2"], res1s["m2"]], "faces_side_under_0.94": [sum(v["side"] < 0.94 for v in walls0.values()), sum(v["side"] < 0.94 for v in walls1.values())],
                      "faces_eave_under_0.95": [sum((v["eave"] or 1) < 0.95 for v in walls0.values()), sum((v["eave"] or 1) < 0.95 for v in walls1.values())], "changed_pct": rep["pixels_changed_pct"]}))
    return rep


# ------------------------------------------------------------------------------ stone size
def stone_size(rgb, mask):
    """Size of the paving's pattern in px along x and y (lag_size)."""
    r = lag_size(lum(np.asarray(rgb, np.float32)), mask)
    return {"along_x_px": r[0], "along_y_px": r[1]} if r and r[0] and r[1] else None


def inn_stone():
    f = OUT / "d4_inn_stone.json"
    if f.exists():
        return json.loads(f.read_text())
    import flat_shadows as FS
    sc = FS.Scene(HERE / "page"); g, dist, Pw = sc.ground()
    r = stone_size(Image.open(INN1).convert("RGB"), g & (dist > 0.4))
    f.write_text(json.dumps(r)); return r


def joins(canvas=None):
    """Across every inner frame border: step of brightness on paving (as district_paint.join_steps) and stone size
    in the 300 px before and after the shared strip."""
    D, DP, DL = mods(); M = block_maps()
    c = Image.open(canvas or CANVAS).convert("RGB"); a = np.asarray(c, np.float32); g = lum(a); pav = M["paving"]
    res = {}
    def step(gg, pp, lo, hi):
        worst = (0, None)
        for at in range(lo, hi, 4):
            rows = pp[:, at - 16:at + 16].all(1)
            if rows.sum() > 200:
                d = np.median(np.abs(gg[:, at - 6:at].mean(1) - gg[:, at:at + 6].mean(1))[rows])
                if d > worst[0]:
                    worst = (float(d), at)
        return worst
    def others(gg, pp, lo, hi):
        v = []
        for at in list(range(200, lo - 100, 16)) + list(range(hi + 100, gg.shape[1] - 200, 16)):
            rows = pp[:, at - 16:at + 16].all(1)
            if rows.sum() > 200:
                v.append(float(np.median(np.abs(gg[:, at - 6:at].mean(1) - gg[:, at:at + 6].mean(1))[rows])))
        return round(float(np.median(v)), 2) if v else None
    borders = [("side by side", "x", XS[1], XS[0] + FW)] + [(f"above each other {k}", "y", YS[k + 1], YS[k] + FH) for k in range(len(YS) - 1)]
    for name, ax, lo, hi in borders:
        gg, pp, aa = (g, pav, a) if ax == "x" else (g.T, pav.T, a.transpose(1, 0, 2))
        w, at = step(gg, pp, lo + 8, hi - 8)
        s1 = stone_size(aa[:, max(0, lo - 500):lo], pp[:, max(0, lo - 500):lo]); s2 = stone_size(aa[:, hi:hi + 500], pp[:, hi:hi + 500])
        res[name] = {"shared_px": hi - lo, "worst_step_grey": round(w, 2), "at": at, "other_lines_median_step": others(gg, pp, lo, hi), "stone_before": s1, "stone_after": s2,
                     "stone_ratio_x": round(s2["along_x_px"] / s1["along_x_px"], 2) if s1 and s2 else None, "stone_ratio_y": round(s2["along_y_px"] / s1["along_y_px"], 2) if s1 and s2 else None}
    res["inn"] = inn_stone(); res["block_all"] = stone_size(a, pav)
    (OUT / "d4_joins.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
    return res


# ------------------------------------------------------------------------------ painting
def paint_blockout():
    """The box render the painter gets. Not the one the measures use: here the little light there is comes from
    above and from behind the camera, so no wall is the "shade side" and a shadow could only fall behind things.
    (With the standard render east walls were 10 % darker than south walls and the painter laid every cast shadow
    to the east.) Hair lines between ground pieces are taken out as in district_look.clean_blockout."""
    f = OUT / "d4_block_paint.png"
    if f.exists():
        return np.asarray(Image.open(f).convert("RGB"))
    D, DP, DL = mods()
    hv = np.array([D.B.VIEW[0], D.B.VIEW[1], 0.0]); hv /= np.linalg.norm(hv)
    light = -0.45 * hv + np.array([0, 0, 1.0]); light /= np.linalg.norm(light)
    blk = Image.new("RGB", (DP.BW, DP.BH)); w, h = 2560, 1440
    for r in range(2):
        for c in range(2):
            D.frame(D.BLOCK["sx0"] + c * w / D.PPM, D.BLOCK["su0"] + r * h / D.PPM, w, h, D.PPM, 2)
            rgb = D.B.render(amb=0.80, dif=0.20, light=light)[0]
            blk.paste(Image.fromarray(rgb).resize((w, h), Image.LANCZOS), (c * w, (1 - r) * h))
    ground = block_maps()["ids"] == block_maps()["gid"]
    a = np.asarray(blk).copy(); a[ground] = np.asarray(blk.filter(ImageFilter.MedianFilter(9)))[ground]
    Image.fromarray(a).save(f)
    return a


def lag_size(g, mask):
    """How large the paving's pattern is: the distance (px) at which two points of the paving differ by 80 % of what
    two far points differ, along x and along y. Grows with slab size; needs no joint detector."""
    g = ndi.gaussian_filter(g, 1.5); out = []
    for ax in (1, 0):
        lags = np.arange(2, 122, 3); A = []
        for d in lags:
            a, b = (g[:, d:], g[:, :-d]) if ax == 1 else (g[d:], g[:-d])
            m = (mask[:, d:] & mask[:, :-d]) if ax == 1 else (mask[d:] & mask[:-d])
            A.append(float(np.abs(a - b)[m].mean()) if m.sum() > 5000 else np.nan)
        A = np.array(A)
        if np.isnan(A).any():
            return None
        pl = A[-8:].mean(); k = np.nonzero(A >= 0.8 * pl)[0]
        out.append(float(lags[k[0]]) if len(k) else None)
    return out


def cut_small(x0, y0):
    """district_look.cut_small_objects for a frame at any place: a small thing the frame's edge cuts and shows less
    than half of is left for a later frame."""
    D, DP, DL = mods(); M = block_maps()
    ids = M["ids"][y0:y0 + FH, x0:x0 + FW]; m = np.zeros(ids.shape, bool); names = []
    for n, o in D.B.OBJECTS.items():
        if not (n in D.PL.PROPS or o["layer"] in ("ships", "boat") or n.startswith("tree")):
            continue
        s = ids == o["id"]
        if s.sum() < 200:
            continue
        ys, xs = np.nonzero(s)
        cut = (xs.max() >= FW - 2 and x0 + FW < DP.BW) or (ys.max() >= FH - 2 and y0 + FH < DP.BH) or (xs.min() <= 1 and x0 > 0) or (ys.min() <= 1 and y0 > 0)
        if n == "ships":                                            # two hulls in one object: judged hull by hull
            lab, k = ndi.label(ndi.binary_closing(M["ids"] == o["id"], iterations=8))
            for i in range(1, k + 1):
                whole = lab == i; part = whole[y0:y0 + FH, x0:x0 + FW]
                if part.any() and part.sum() < 0.5 * whole.sum():
                    yy, xx = np.nonzero(part); m[max(0, yy.min() - 146):yy.max() + 146, max(0, xx.min() - 146):xx.max() + 146] = True; names.append(f"ships#{i}")
            continue
        if cut and s.sum() < 0.5 * (M["ids"] == o["id"]).sum():
            m[max(0, ys.min() - 146):ys.max() + 146, max(0, xs.min() - 146):xs.max() + 146] = True; names.append(n)
    return m, names


def measure(x0, y0, got, c, kf):
    """All checks of one painted frame. Faults are sentences the retry prompt can use."""
    D, DP, DL = mods(); M = block_maps()
    sl = (slice(y0, y0 + FH), slice(x0, x0 + FW))
    blk = M["blk"][sl]
    got = got.resize((FW, FH), Image.LANCZOS); r = np.asarray(got, np.float32)
    res = {"frame": [x0, y0, FW, FH], **DP.follow_new(Image.fromarray(blk), got, kf)}
    res["kept_part_repainted_by"] = round(float(np.abs(r - c[sl])[kf].mean()), 2) if kf.any() else None
    mroof, mwater = DP.masks(Image.fromarray(blk)); ids = M["ids"][sl]
    ground = (ids == M["gid"]) & ~mwater
    er = lambda m: ndi.binary_erosion(m & ~kf, iterations=5)
    fin = DL.finish(got, masks={"roof": er(mroof), "ground": er(ground & ~mroof), "wall": er(~ground & ~mroof & ~mwater)})
    R = DL.inn_ref()["inn_1x"]
    res["finish_vs_inn"] = {k: round(v["fine"] / R["roof" if k == "roof" else "rest"]["fine"], 2) for k, v in fin.items()}
    res["ink_pct"] = {k: v["ink_pct"] for k, v in fin.items()}
    a = r / 255; pr = ndi.gaussian_filter(((a[..., 0] > a[..., 1] * 1.15) & (a[..., 1] > a[..., 2]) & ((a.max(2) - a.min(2)) / (a.max(2) + 1e-6) > 0.3) & (a.max(2) > 0.25)).astype(np.float32), 8) > 0.5
    mn = mroof & ~kf
    res["model_roof_not_painted_as_roof"] = round(float((mn & ~pr).sum() / max(1, mn.sum())), 3) if mn.sum() > 50000 else None
    res["painted_roof_off_model_roof"] = round(float((pr & ~ndi.binary_dilation(mroof, iterations=12) & ~kf).sum() / max(1, mn.sum())), 3) if mn.sum() > 50000 else None
    sh, smask = shadow_ground(r, x0, y0)
    new = ~kf
    sh["places"] = [p for p in sh["places"] if new[min(FH - 1, (p["box"][1] + p["box"][3]) // 2 - y0), min(FW - 1, (p["box"][0] + p["box"][2]) // 2 - x0)]]
    sh["m2"] = round(sum(p["m2"] for p in sh["places"]), 2); res["painted_shadow"] = sh
    st = stone_size(r, M["paving"][sl] & ~kf); res["stone"] = st; inn = inn_stone()
    f = []
    if res["model_roof_not_painted_as_roof"] is not None and res["model_roof_not_painted_as_roof"] > 0.08:
        f.append("Roofs were moved, shrunk or lowered, so that ground or wall shows where the blockout has roof: every roof must cover exactly its blockout shape, also where it hides the house behind it.")
    if "roof" in fin and res["finish_vs_inn"]["roof"] < 0.75:
        f.append("The roofs were painted too coarse and soft: every single clay tile must be formed as crisply as in image 2.")
    if any(res["finish_vs_inn"].get(k, 1) < 0.75 for k in ("ground", "wall")):
        f.append("Walls and paving were painted softer and with less detail than image 2: single stones, bricks, chips and joints must be as crisp as there.")
    if any(v > 1.2 for k, v in res["ink_pct"].items() if k != "roof"):
        f.append("Dark drawn outlines were painted around roofs, walls, objects or stones: there must be no ink lines at all, edges are only the meeting of two colours.")
    if res["roof_share_of_model"] > 0.08 and res["roof_iou"] < 0.6:
        f.append("Buildings were moved or reshaped: every roof must lie exactly on its blockout shape.")
    if sh["m2"] > 2.0:
        words = "; ".join(f"beside {D.DESC.get(p['by'], p['by']).split(':')[0].split(',')[0]} ({p['where']})" for p in sh["places"][:5])
        f.append(f"Cast shadows were painted on the paving: {words}. The paving there must be exactly as bright as the open paving far from everything. No dark shape lies beside or under anything.")
    if res["water_edge_px_median_p90"][0] is not None and res["water_edge_px_median_p90"][0] > 30:
        f.append("The edge of the quay to the water was moved: it must lie exactly where the blockout has it.")
    if res["kept_part_repainted_by"] is not None and res["kept_part_repainted_by"] > 8:
        f.append("The finished part of image 1 was repainted: it must stay as it is.")
    if st and (st["along_x_px"] / inn["along_x_px"] < 0.8 or st["along_x_px"] / inn["along_x_px"] > 1.25):
        f.append(f"The paving slabs were painted {'smaller' if st['along_x_px'] < inn['along_x_px'] else 'larger'} than in image 2 and in the finished part: a slab is as large in pixels as there.")
    res["stray_paint_on_water_px"] = DL.stray_on_water(r, x0, y0); res["stray_paint_on_ground_px"] = DL.stray_on_ground(r, x0, y0)
    if res["stray_paint_on_ground_px"] > 4000:
        f.append("Something was built on open ground where the blockout has only flat paving: the open ground carries nothing but what the blockout shows.")
    if res["stray_paint_on_water_px"] > 6000:
        f.append("Something was painted on open water where the blockout has only water (a second boat, a mast, a hull): boats and ships are only where the blockout has them.")
    res["faults"] = f
    return res


def see_frame(name, path, x0, y0, kf):
    """Things the model does not have (block_see.py), in the new part of the frame."""
    import block_see as BS
    D, DP, DL = mods()
    try:
        r, items = BS.frame(path, x0, y0, "d4see_" + name)
    except Exception as e:
        return {"error": str(e)[:200]}, []
    inv = [v for v in r["invented"] if not kf[min(FH - 1, max(0, (v["box"][1] + v["box"][3]) // 2 - y0)), min(FW - 1, max(0, (v["box"][0] + v["box"][2]) // 2 - x0))]]
    f = []
    wh = lambda b: ["upper", "middle", "lower"][min(2, max(0, int(((b[1] + b[3]) / 2 - y0) / FH * 3)))] + " " + ["left", "centre", "right"][min(2, max(0, int(((b[0] + b[2]) / 2 - x0) / FW * 3)))]
    if inv:
        f.append("Things were painted that the blockout does not have: " + "; ".join(f"a {v['label']} ({wh(v['box'])})" for v in inv[:6]) + ". Leave them out: there is only what the blockout shows.")
    if r["missing"]:
        f.append("Things of the blockout were not painted: " + ", ".join(D.DESC.get(n.split('#')[0], n).split(":")[0] for n in r["missing"]) + ".")
    return {"invented": inv, "small_extra": r["small_extra"], "missing": r["missing"]}, f


def frame(x0, y0, sfx=""):
    D, DP, DL = mods(); M = block_maps()
    x0, y0 = int(x0), int(y0); BW, BH = DP.BW, DP.BH
    if not CANVAS.exists():
        Image.fromarray(M["blk"]).save(CANVAS); Image.fromarray(np.zeros((BH, BW), np.uint8)).save(KNOWN)
    c = np.asarray(Image.open(CANVAS).convert("RGB")).copy(); known = np.asarray(Image.open(KNOWN)) > 0
    sl = (slice(y0, y0 + FH), slice(x0, x0 + FW)); kf = known[sl]
    if kf.mean() > 0.97:
        print("frame", x0, y0, "is painted already"); return
    blk = paint_blockout()[sl]
    f_in = OUT / f"d4_in_{x0}_{y0}.png"; Image.fromarray(np.where(kf[..., None], c[sl], blk)).save(f_in)
    known_txt = ("Part of image 1 is already painted and finished. The rest of image 1 is still a plain 3D blockout with flat colours and no detail. Keep the painted part exactly as it is, "
                 "pixel for pixel, and paint every blockout part in exactly the same style, palette, brush work and level of detail, continuing every wall, roof, tile row, paving joint and edge across "
                 "the border so that no seam can be seen: the paving slabs go on at the same size, the same tone and the same pattern as in the finished part.") if kf.any() else "Image 1 is a plain 3D blockout with flat colours and no detail. Paint over it."
    prompt = ((PR / "d4_screen.txt").read_text().replace("KNOWN", known_txt).replace("SCENE", DL.scene_words(x0, y0, FW, FH)).replace("GROUND", DP.ground_words(x0, y0, FW, FH))
              .replace("HIDDEN", "\n".join(t for t in (DL.hidden_words(x0, y0, FW, FH), DL.height_words(x0, y0, FW, FH)) if t)))
    import nb3
    tries = []
    for t, extra in (("", ""), ("r", None)):
        name = f"d4_s{x0}_{y0}{sfx}{t}"
        if extra is None:
            bad = tries[0][1]["faults"] if tries else ["No picture came back."]
            # painted shadows and slab size did not change with a retry (four tries at frame 0,0): the rule cure takes them, no paid retry
            if not [b for b in bad if not b.startswith(("Cast shadows", "The paving slabs"))]:
                break
            extra = "\n\nAn earlier try at this frame was rejected for these faults. Avoid them: " + " ".join(bad)
        p = DL.DPfirst(name)
        if not p:
            if own_spend() > NB_CAP - 0.4:
                raise SystemExit("Nano Banana limit of this track reached")
            try:
                nb3.call(name, prompt + extra, [f_in, INN1], thinking="high", cap=1e9, size=f"{FW}x{FH}")
            except Exception as e:
                print(name, "FAILED", str(e)[:400])
            p = DL.DPfirst(name)
        if not p:
            continue
        got = Image.open(p).convert("RGB")
        res = measure(x0, y0, got, c, kf)
        res["objects"], f2 = see_frame(name, p, x0, y0, kf); res["faults"] += f2
        tries.append((name, res, np.asarray(got.resize((FW, FH), Image.LANCZOS), np.float32)))
        print(name, json.dumps(res["faults"]))
    if not tries:
        return
    name, res, r = min(tries, key=lambda t: (len(t[1]["faults"]), len(t[1]["objects"].get("invented", [])), t[1]["painted_shadow"]["m2"]))
    res["tries"] = [t[0] for t in tries]; res["faults_of_tries"] = {t[0]: t[1]["faults"] for t in tries}
    if kf.mean() > 0.5 and (res["objects"].get("invented") or res["objects"].get("missing")):
        # a repair of a painted block: a try that invents or loses things is never laid into the painting
        print("REJECTED, the painting stays as it was:", name, json.dumps(res["faults"])); return
    un = Image.fromarray((~kf * 255).astype(np.uint8))
    w = np.clip(np.asarray(un.filter(ImageFilter.GaussianBlur(24)), np.float32) / 255 * 2, 0, 1)
    w = np.where(kf, w, 1.0)[..., None]
    c[sl] = np.clip(c[sl] * (1 - w) + r * w, 0, 255).astype(np.uint8)
    k2 = np.ones((FH, FW), bool)
    if x0 + FW < BW: k2[:, -EDGE:] = False
    if y0 + FH < BH: k2[-EDGE:, :] = False
    if x0 > 0: k2[:, :EDGE] = False
    if y0 > 0: k2[:EDGE, :] = False
    cut, names = cut_small(x0, y0)
    k2 &= ~cut | kf
    res["left_for_a_later_frame"] = names
    known[sl] |= k2
    Image.fromarray(c).save(CANVAS); Image.fromarray((known * 255).astype(np.uint8)).save(KNOWN)
    log = json.loads(LOG.read_text()) if LOG.exists() else {}
    log = {k: v for k, v in log.items() if v["frame"] != res["frame"]}
    log[name] = res; LOG.write_text(json.dumps(log, indent=1))
    print("kept", name, json.dumps({k: v for k, v in res.items() if k not in ("faults_of_tries",)})[:1500])


def paint(sfx=""):
    for y0 in YS:
        for x0 in XS:
            t0 = time.time(); frame(x0, y0, sfx); print(f"frame {x0} {y0}: {time.time() - t0:.0f} s")


def shadows(src=None):
    a = np.asarray(Image.open(src or CANVAS).convert("RGB"), np.float32)
    res, mask = shadow_ground(a); walls = shadow_walls(a)
    out = {"ground": res, "walls": walls}
    (OUT / "d4_shadow.json").write_text(json.dumps(out, indent=1))
    ov = a.copy(); ov[mask] = ov[mask] * 0.45 + np.array([255, 0, 60]) * 0.55
    Image.fromarray(ov.astype(np.uint8)).resize((2560, 1440), Image.LANCZOS).save(OUT / "d4_shadow_view.jpg", quality=88)
    print(json.dumps({"ground_m2": res["m2"], "share_pct": res["share_of_paving_pct"], "places": [(p["by"], p["m2"], p["darker_pct"]) for p in res["places"][:14]]}))
    print(json.dumps({k: (v["side"], v["eave"]) for k, v in walls.items()}))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    {"paint": paint, "frame": frame, "shadows": shadows, "flat": flat, "joins": joins}[a[0]](*a[1:])
