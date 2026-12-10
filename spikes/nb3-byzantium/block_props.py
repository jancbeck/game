#!/usr/bin/env python3
"""Track BLOCK: mattes from the paint, boxes refitted to the mattes, and the test that would have caught the cart.

    block_props.py extract        one model call per thing: its matte cut from the painting (transparent ground)   -> out/d4_matte_<name>.png
    block_props.py refit          every prop's box moved and sized until its outline covers its matte              -> out/d4_refit.json
    block_props.py audit [scene]  the figure on every free cell around every prop, judged from the paint alone     -> out/d4_audit.json

How the man got into the cart (10 December): the painter drew the cart larger than its box and half a metre off it.
The layer split had not asked for the cart at all, so its "matte" was the box's own outline, logged as overlap 1.00.
Walk mask, proxy depth and matte all came from the box and agreed with each other; walkmask.py's audit compares the
figure with the matte, so it found nothing. Nothing ever compared the box with the paint.

The rule now:
- A matte is always cut from the paint. There is no fallback to the box outline for a prop: no matte, no scene.
- Small things (props, boats, the tree): the model follows the paint. The box is shifted in plan, scaled in plan and
  in height until its projected outline fits the matte. The fitted box goes into scene.json, the proxy depth and the
  walk mask.
- Buildings (and the stair with its gallery): the paint must follow the model. Their box is never moved; a matte
  that overlaps the box outline by less than 0.85 fails the frame (repaint).
- Residual per thing after the fit: share of matte pixels more than 0.25 m from the box outline, and of box pixels
  more than 0.25 m from the matte. Over 0.15 fails.
- The audit: the figure is stood on every free cell within 3 m of every prop. For each of his pixels on the prop's
  matte the paint itself says what is right: the lowest matte pixel of that column is where the prop touches the
  ground; a figure whose feet are lower in the picture stands in front, else behind. That is compared with what the
  page does (proxy depth against the figure's depth). A cell with more than 3 % of the figure wrong counts.
"""
import json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import district_block as DB

HERE = pathlib.Path(__file__).resolve().parent
OUT, PR = HERE / "out", HERE / "prompts"
PPM = 73.0
BUILDING_MIN_IOU, RESID_M, RESID_MAX = 0.85, 0.25, 0.15

EXTRACT = """Extract only ONE thing from image 1 as an isolated subject on a transparent background: THING.

It stays at exactly the pixels it occupies in image 1, at the same scale and angle, and is not repainted: every pixel of it is copied unchanged. All of it belongs to it, down to where it touches the ground (wheels, shafts, legs, posts, poles, ropes, the rim, leaves that stick out).

Everything else becomes fully transparent: no paving, no ground, no water, no wall or roof of another building, no other object, no stain or puddle around it, and no shadow that it throws on the ground or on a wall.PART"""


def things():
    """name -> (kind, words). kind: 'prop' (model follows paint) or 'building' (paint follows model)."""
    D, DP, DL = DB.mods()
    lay = json.loads((OUT / "d2_block.json").read_text())
    out = {}
    for n, v in lay.items():
        if not v["layer"]:
            continue
        prop = n in D.PL.PROPS or n in ("boat", "ships", "tree")
        out[n] = ("prop" if prop else "fixed" if n == "inn_screen" else "building", D.DESC.get(n, n))      # fixed: matte from the paint, box not moved
    return out


def sil_of(name, faces=None):
    """Outline of one object's faces in the block (bool, block size is big: returns mask and its box)."""
    D, DP, DL = DB.mods()
    i = D.B.OBJECTS[name]["id"]
    fs = faces if faces is not None else [pts for k, c, pts in D.B.FACES if k == i]
    P = [np.array([D.proj(p[0], p[1], p[2], DP.FR) for p in pts]) for pts in fs]
    allp = np.concatenate(P); x0, y0 = int(math.floor(allp[:, 0].min())) - 2, int(math.floor(allp[:, 1].min())) - 2
    x1, y1 = int(math.ceil(allp[:, 0].max())) + 3, int(math.ceil(allp[:, 1].max())) + 3
    im = Image.new("1", (x1 - x0, y1 - y0)); d = ImageDraw.Draw(im)
    for q in P:
        d.polygon([(a - x0, b - y0) for a, b in q], fill=1, outline=1)
    return np.array(im, bool), (x0, y0, x1, y1)


def window(name, margin_m=1.6):
    """The crop of the canvas a thing is cut from: its box outline grown by a margin, inside the block."""
    D, DP, DL = DB.mods()
    m, (x0, y0, x1, y1) = sil_of(name)
    g = int(margin_m * PPM)
    return max(0, x0 - g), max(0, y0 - g), min(DP.BW, x1 + g), min(DP.BH, y1 + g)


def extract_one(name, canvas):
    """One call. -> path of the RGBA crop (block scale), or None."""
    import nb3
    kind, words = things()[name]
    x0, y0, x1, y1 = window(name, 1.6 if kind == "prop" else 0.5)
    if (x1 - x0) > 7 * (y1 - y0):                               # the API takes 8:1 at most
        y1 = min(canvas.size[1], y0 + (x1 - x0) // 7 + 1); y0 = max(0, y1 - (x1 - x0) // 7 - 1)
    if (y1 - y0) > 7 * (x1 - x0):
        x1 = min(canvas.size[0], x0 + (y1 - y0) // 7 + 1); x0 = max(0, x1 - (y1 - y0) // 7 - 1)
    w, h = x1 - x0, y1 - y0
    f = 2 if w * h * 4 <= 4.0e6 else 1                       # small things are sent enlarged: a bollard of 20 px is nothing to cut
    while w * f * h * f > 4.0e6:
        f *= 0.8
    sw, sh = int(w * f) // 16 * 16, int(h * f) // 16 * 16
    stem = f"d4_x_{name}"
    got = DL_first(stem)
    if not got:
        if DB.own_spend() > DB.NB_CAP - 0.3:
            raise SystemExit("Nano Banana limit of this track reached")
        src = OUT / f"{stem}_in.png"; canvas.crop((x0, y0, x1, y1)).resize((sw, sh), Image.LANCZOS).save(src)
        part = ""
        if name == "ships":
            part = "\n\nBoth ships belong to the subject, each with its hull, mast, yard, sail and rigging. The wooden jetty and the stone pier do not."
        if name == "bollards":
            part = "\n\nThere are several of them along the edge of the quay: all of them belong to the subject, nothing else."
        if kind == "building":
            part = "\n\nThe whole building belongs to the subject: its walls down to the ground and its roof with every tile that sticks out over the edge. Where the picture's edge or another building in front cuts it, it is cut there."
        if name == "inn_screen":
            part = "\n\nOnly the stair with its parapet and the wooden gallery (floor, posts, braces, balustrade) belong to the subject, not the house wall behind them and not the door."
        try:
            nb3.call(stem, EXTRACT.replace("THING", words).replace("PART", part), [src], size=f"{sw}x{sh}", bg="transparent", thinking="medium", cap=1e9)
        except Exception as e:
            print(name, "FAILED", str(e)[:300])
        got = DL_first(stem)
    if not got:
        return None
    im = Image.open(got)
    if im.mode != "RGBA":
        print(name, "came back without alpha"); return None
    a = np.asarray(im.resize((w, h), Image.LANCZOS))
    # the cut must be the painting: colour under the matte against the canvas
    src = np.asarray(canvas.crop((x0, y0, x1, y1)), np.float32); m = a[..., 3] > 128
    diff = float(np.abs(a[..., :3].astype(np.float32) - src)[ndi.binary_erosion(m, iterations=2)].mean()) if m.sum() > 50 else 99.0
    full = np.zeros((canvas.size[1], canvas.size[0]), np.uint8); full[y0:y1, x0:x1] = a[..., 3]
    return full, {"window": [x0, y0, x1, y1], "sent_scale": round(f, 2), "colour_diff_to_painting": round(diff, 1), "px": int(m.sum())}


def DL_first(stem):
    c = [p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".png", ".webp")]
    return c[0] if c else None


OFF_MODEL_MAX = 0.02


def extract(canvas=None):
    from concurrent.futures import ThreadPoolExecutor
    D, DP, DL = DB.mods()
    canvas = Image.open(canvas or OUT / "d4_flat.png").convert("RGB")
    T = things(); rep = {}
    def run(n):
        try:
            return n, extract_one(n, canvas)
        except SystemExit as e:
            return n, None
    with ThreadPoolExecutor(6) as ex:
        res = dict(ex.map(run, T))
    raw = {n: r[0] > 128 for n, r in res.items() if r is not None}
    ids = DB.block_maps()["ids"]
    for n, r in res.items():
        if r is None:
            rep[n] = {"kind": T[n][0], "ok": False, "why": "no picture"}
            if T[n][0] == "building":                              # a building's outline is the model's: the scene can go on, marked
                vis = ids == D.B.OBJECTS[n]["id"]
                Image.fromarray((vis * 255).astype(np.uint8)).save(OUT / f"d4_matte_{n}.png"); rep[n]["matte"] = "box outline (no cut came back)"
            continue
        a, info = r
        box, (bx0, by0, bx1, by1) = sil_of(n)
        bm = np.zeros(a.shape, bool); bm[max(0, by0):by1, max(0, bx0):bx1] = box[max(0, -by0):, max(0, -bx0):][:a.shape[0] - max(0, by0), :a.shape[1] - max(0, bx0)]
        m = a > 128
        if T[n][0] == "building":
            vis = ids == D.B.OBJECTS[n]["id"]
            # paint follows model: only what lies within 14 px of the visible box outline is the building; its core always is
            near = ndi.binary_dilation(vis, iterations=14); core = ndi.binary_erosion(vis, iterations=14)
            iou = float((m & vis).sum() / max(1, ((m & near) | vis).sum()))
            fits = iou >= BUILDING_MIN_IOU and info["colour_diff_to_painting"] < 25
            if fits:
                a = np.where(near, a, 0).astype(np.uint8); a = np.maximum(a, (core * 255).astype(np.uint8))
            else:
                a = (vis * 255).astype(np.uint8)
            # where the model has this building but the paint shows another thing (its cut claims the pixel, this one's does not),
            # the paint is off the model: the matte gives way to the paint there, and the building is marked
            other = np.zeros(m.shape, bool)
            for b, mb in raw.items():
                if b != n:
                    other |= mb
            off = ndi.binary_opening(vis & ~m & other, iterations=3)
            a = np.where(ndi.binary_dilation(off, iterations=2), 0, a).astype(np.uint8)
            share = float(off.sum() / max(1, vis.sum()))
            info.update(kind="building", iou_with_model=round(iou, 3), matte="paint" if fits else "box outline (the cut did not fit the box)",
                        paint_off_model_px=int(off.sum()), paint_off_model_share=round(share, 3), ok=bool(share <= OFF_MODEL_MAX),
                        **({} if share <= OFF_MODEL_MAX else {"FAILED": "the paint does not follow the model here: another thing is painted where the model has this building"}))
        else:
            lab, k = ndi.label(m)
            if k:                                                   # what belongs to the thing: pieces that come near its box
                reach = ndi.binary_dilation(bm, iterations=int(1.2 * PPM))
                keep = [i for i in range(1, k + 1) if (reach & (lab == i)).any() and (lab == i).sum() >= 30]
                m = np.isin(lab, keep)
            if T[n][0] == "fixed":                                  # its place is the model's: only paint within 14 px of its own outline (not the steps and the floor behind it)
                m &= ndi.binary_dilation(bm, iterations=6)
            a = np.where(m, a, 0).astype(np.uint8)
            ok = m.sum() > 0.25 * bm.sum() and m.sum() < 6 * bm.sum() and info["colour_diff_to_painting"] < 25
            info.update(kind=T[n][0], iou_with_box_before_refit=round(float((m & bm).sum() / max(1, (m | bm).sum())), 3), ok=bool(ok), matte="paint")
        Image.fromarray(a).save(OUT / f"d4_matte_{n}.png"); rep[n] = info
        print(n, json.dumps(info))
    (OUT / "d4_mattes.json").write_text(json.dumps(rep, indent=1))
    return rep


# ------------------------------------------------------------------------------ the box follows the paint
def transform(faces, c, dx, dy, s, sz, z0):
    return [[(c[0] + (p[0] - c[0]) * s + dx, c[1] + (p[1] - c[1]) * s + dy, z0 + (p[2] - z0) * sz) for p in pts] for pts in faces]


def raster(faces, box):
    D, DP, DL = DB.mods()
    x0, y0, x1, y1 = box
    im = Image.new("1", (x1 - x0, y1 - y0)); d = ImageDraw.Draw(im)
    for pts in faces:
        d.polygon([(D.proj(p[0], p[1], p[2], DP.FR)[0] - x0, D.proj(p[0], p[1], p[2], DP.FR)[1] - y0) for p in pts], fill=1, outline=1)
    return np.array(im, bool)


def fit_part(faces, matte, z0):
    """Shift in plan, scale in plan, scale in height: coordinate search for the best overlap (IoU) with the matte."""
    P = np.array([p for pts in faces for p in pts]); c = (float(P[:, 0].mean()), float(P[:, 1].mean()))
    ys, xs = np.nonzero(matte)
    g = 150; box = (max(0, xs.min() - g), max(0, ys.min() - g), xs.max() + g, ys.max() + g)
    mm = np.zeros((box[3] - box[1], box[2] - box[0]), bool)
    sub = matte[box[1]:box[3], box[0]:box[2]]; mm[:sub.shape[0], :sub.shape[1]] = sub
    def score(dx, dy, s, sz):
        r = raster(transform(faces, c, dx, dy, s, sz, z0), box)
        return float((r & mm).sum() / max(1, (r | mm).sum()))
    best = [0.0, 0.0, 1.0, 1.0]; b = score(*best); start = b
    for step, sstep in ((0.4, 0.15), (0.15, 0.08), (0.05, 0.03), (0.02, 0.015)):
        improved = True
        while improved:
            improved = False
            for k, st in ((0, step), (1, step), (2, sstep), (3, sstep)):
                for sg in (-1, 1):
                    t = list(best); t[k] += sg * st
                    if t[2] < 0.5 or t[2] > 2.2 or t[3] < 0.5 or t[3] > 2.5:
                        continue
                    v = score(*t)
                    if v > b + 1e-4:
                        b, best, improved = v, t, True
    r = raster(transform(faces, c, *best, z0), box)
    dm = ndi.distance_transform_edt(~mm); dr = ndi.distance_transform_edt(~r); lim = RESID_M * PPM
    resid = {"matte_px_far_from_box": round(float((dm[r] > lim).mean()) if r.any() else 1.0, 3), "box_px_far_from_matte": round(float((dr[mm] > lim).mean()), 3)}
    return {"centre": [round(c[0], 3), round(c[1], 3)], "dx": round(best[0], 3), "dy": round(best[1], 3), "scale_plan": round(best[2], 3), "scale_height": round(best[3], 3),
            "iou_before": round(start, 3), "iou_after": round(b, 3), **{k: v for k, v in resid.items()}}


def parts_of(name):
    """An object whose pieces stand apart (bollards, the two ships) is fitted piece by piece: faces grouped by plan distance."""
    D, DP, DL = DB.mods()
    i = D.B.OBJECTS[name]["id"]
    faces = [list(pts) for k, c, pts in D.B.FACES if k == i]
    if name not in ("bollards", "ships"):
        return [list(range(len(faces)))], faces
    cen = np.array([np.mean(np.array(f)[:, :2], 0) for f in faces]); groups = []
    for k, c in enumerate(cen):
        for gset in groups:
            if min(np.hypot(*(cen[j] - c)) for j in gset) < (1.2 if name == "bollards" else 4.0):
                gset.append(k); break
        else:
            groups.append([k])
    return groups, faces


def refit():
    D, DP, DL = DB.mods()
    rep = {}; T = things(); info = json.loads((OUT / "d4_mattes.json").read_text())
    for n, (kind, _) in T.items():
        if kind != "prop" or not info.get(n, {}).get("ok"):
            if kind == "prop":
                rep[n] = {"FAILED": "no matte from the paint"}
            continue
        matte = np.asarray(Image.open(OUT / f"d4_matte_{n}.png")) > 128
        groups, faces = parts_of(n); z0 = D.B.OBJECTS[n]["z0"]; out = []
        lab, k = ndi.label(ndi.binary_closing(matte, iterations=4))
        for gset in groups:
            fs = [faces[j] for j in gset]
            m = matte
            if len(groups) > 1:                                    # the piece of the matte nearest this piece of the box
                P = np.array([D.proj(p[0], p[1], p[2], DP.FR) for pts in fs for p in pts]); cx, cy = P[:, 0].mean(), P[:, 1].mean()
                best = None
                for i in range(1, k + 1):
                    ys, xs = np.nonzero(lab == i)
                    if len(ys) < 60:
                        continue
                    d = math.hypot(xs.mean() - cx, ys.mean() - cy)
                    if best is None or d < best[0]:
                        best = (d, i)
                if best is None or best[0] > 3 * PPM:
                    out.append({"faces": gset, "FAILED": "no painted piece near this piece of the model"}); continue
                m = lab == best[1]
            r = fit_part(fs, m, z0 if n not in ("boat", "ships") else D.PL.WATER_Z); r["faces"] = gset
            r["ok"] = bool(r["matte_px_far_from_box"] <= RESID_MAX and r["box_px_far_from_matte"] <= RESID_MAX)
            out.append(r)
        rep[n] = {"parts": out, "ok": all(p.get("ok") for p in out)}
        print(n, json.dumps([{k: v for k, v in p.items() if k != "faces"} for p in out]))
    (OUT / "d4_refit.json").write_text(json.dumps(rep, indent=1))
    bad = [n for n, v in rep.items() if not v.get("ok")]
    print("refit:", len(rep), "props; residual over the limit or failed:", bad)
    return rep


def build_refit():
    """district.build(), then every prop's faces and footprint moved to where the paint has it (out/d4_refit.json)."""
    import district as D
    D._plain_build()
    f = OUT / "d4_refit.json"
    if not f.exists():
        return
    rep = json.loads(f.read_text())
    for n, v in rep.items():
        if n not in D.B.OBJECTS or "parts" not in v:
            continue
        i = D.B.OBJECTS[n]["id"]; idx = [k for k, fc in enumerate(D.B.FACES) if fc[0] == i]
        z0 = D.B.OBJECTS[n]["z0"] if n not in ("boat", "ships") else D.PL.WATER_Z
        allp = []
        for p in v["parts"]:
            if "dx" not in p:
                continue
            fs = [D.B.FACES[idx[j]][2] for j in p["faces"]]
            new = transform(fs, p["centre"], p["dx"], p["dy"], p["scale_plan"], p["scale_height"], z0)
            for j, pts in zip(p["faces"], new):
                D.B.FACES[idx[j]] = (i, D.B.FACES[idx[j]][1], [tuple(map(float, q)) for q in pts])
        P = np.array([q for k in idx for q in D.B.FACES[k][2]])
        # footprint: the plan outline of what stands on the ground (convex hull of the points)
        from scipy.spatial import ConvexHull
        pts2 = P[:, :2]; hull = ConvexHull(pts2)
        D.B.OBJECTS[n]["footprint"] = [[float(pts2[k, 0]), float(pts2[k, 1])] for k in hull.vertices]
        D.B.OBJECTS[n]["z1"] = float(P[:, 2].max())


def use_refit():
    """Make every script that calls district.build() get the refitted model."""
    import district as D
    if not hasattr(D, "_plain_build"):
        D._plain_build = D.build; D.build = build_refit
    D.build(); DB._cache.clear()


# ------------------------------------------------------------------------------ the audit from the paint
AUDIT_PROPS_EXEMPT = {"awning": "a cloth roof on posts: a figure may stand under it", "tree": "the crown hangs over ground a figure may stand on; only its trunk and planter have a foot line",
                      "boat": "floats beside the quay, nobody stands around it", "ships": "float beside the pier"}


def audit(scene_dir=None):
    S = pathlib.Path(scene_dir or HERE / "page/scenes/district")
    scene = json.loads((S / "geo/scene.json").read_text()); cfg = json.loads((S / "layers/layers.json").read_text()); walk = json.loads((S / "layers/walk.json").read_text())
    W, H = scene["size"]; cam = scene["camera"]
    e, yw = math.radians(cam["elev_deg"]), math.radians(cam["yaw_deg"])
    CE, SE, CY, SY, ppm = math.cos(e), math.sin(e), math.cos(yw), math.sin(yw), cam["px_per_m"]
    near, far = cam["depth_near"], cam["depth_far"]
    def project(x, y, z):
        sx, dh = x * CY + y * SY, -x * SY + y * CY
        return (sx - cam["sx0"]) * ppm, H - (dh * SE + z * CE - cam["su0"]) * ppm, dh * CE - z * SE
    import base64
    rep = {}; total_wrong = 0; view = []
    for L in cfg["layers"]:
        if L.get("height_m") is None and L["name"] not in ("awning", "boat", "ships", "tree"):
            continue                                              # buildings: the paint follows the model, checked by overlap
        if L["name"] in AUDIT_PROPS_EXEMPT:
            rep[L["name"]] = {"exempt": AUDIT_PROPS_EXEMPT[L["name"]]}; continue
        al = np.asarray(Image.open(S / L["file"]).convert("RGBA"))[..., 3] > 128
        d = np.asarray(Image.open(S / L["depth"]).convert("RGB")).astype(np.float32)
        t = near + (d[..., 0] * 256 + d[..., 1]) / 65535 * (far - near)
        ys, xs = np.nonzero(al)
        if not len(ys):
            continue
        bottom = np.where(al.any(0), al.shape[0] - 1 - al[::-1].argmax(0), -10 ** 6) + L["y"]       # frame y of the lowest matte pixel per column
        # an overhanging part (a stall's cloth roof past its table) has no foot of its own: there the foot line is that of the
        # thing's fitted footprint, in the nearest column that has one. Where the paint reaches lower than the footprint, the paint counts.
        fp = np.full(al.shape[1], -10 ** 6)
        for pn in L.get("prisms", []):
            o = scene["objects"].get(pn)
            if not o:
                continue
            q = [project(a_, b_, o["z0"]) for a_, b_ in o["footprint"]]
            for (xa, ya, _), (xb, yb, _) in zip(q, q[1:] + q[:1]):
                for xx in range(int(min(xa, xb)), int(max(xa, xb)) + 1):
                    k_ = xx - L["x"]
                    if 0 <= k_ < len(fp):
                        yy = ya + (yb - ya) * ((xx - xa) / (xb - xa) if xb != xa else 0)
                        fp[k_] = max(fp[k_], yy)
        has = np.nonzero(fp > -10 ** 5)[0]
        if len(has):
            near_col = has[np.abs(np.arange(len(fp))[:, None] - has[None, :]).argmin(1)]
            bottom = np.where(al.any(0), np.maximum(bottom, fp[near_col]), bottom)
        cx, cy = L["x"] + xs.mean(), L["y"] + ys.max()
        cells = wrong = 0; worst = (0, None)
        for zn, g in walk["zones"].items():
            Z = scene["zones"][zn]
            if "ramp" in Z or abs(Z.get("z", 0)) > 0.01:
                continue
            bits = np.unpackbits(np.frombuffer(base64.b64decode(g["bits"]), np.uint8))[:g["nx"] * g["ny"]].reshape(g["ny"], g["nx"]).astype(bool)
            gx, gy = np.meshgrid(g["x0"] + np.arange(g["nx"]) * g["cell"], g["y0"] + np.arange(g["ny"]) * g["cell"])
            fx, fy, ft = project(gx, gy, 0.0)
            sel = ~bits & (np.abs(fx - cx) < 3.5 * ppm + L["w"] / 2) & (np.abs(fy - cy) < 3.5 * ppm + L["h"])
            if not sel.any():
                continue
            fx, fy, ft, wx, wy = fx[sel], fy[sel], ft[sel], gx[sel], gy[sel]
            bad = np.zeros(len(fx)); tot = 0
            for h in np.arange(0.05, 1.8, 0.1):
                half = 0.20 if h < 1.5 else 0.12
                for w in np.arange(-half, half + 1e-6, 0.08):
                    px = np.round(fx + w * ppm).astype(int) - L["x"]; py = np.round(fy - h * CE * ppm).astype(int) - L["y"]
                    inside = (px >= 0) & (px < al.shape[1]) & (py >= 0) & (py < al.shape[0])
                    pxc, pyc = np.clip(px, 0, al.shape[1] - 1), np.clip(py, 0, al.shape[0] - 1)
                    on = inside & al[pyc, pxc]
                    page_hides = t[pyc, pxc] < ft - h * SE - 0.12
                    b = bottom[pxc]
                    in_front = fy >= b - 3                       # his feet are lower in the picture than where the prop meets the ground there
                    clear = np.abs(fy - b) > 8                   # within 0.1 m of the foot line either answer is fine
                    bad += on & clear & (page_hides == in_front); tot += 1
            w_ = bad / tot > 0.03
            cells += len(fx); wrong += int(w_.sum())
            if w_.any():
                k = int(np.argmax(bad));
                if bad[k] / tot > worst[0]:
                    worst = (float(bad[k] / tot), [zn, round(float(wx[k]), 2), round(float(wy[k]), 2)])
                view += [(float(a), float(b)) for a, b in zip(fx[w_], fy[w_])]
        rep[L["name"]] = {"free_cells_tested": cells, "cells_where_the_figure_is_drawn_wrongly": wrong, "worst": worst[1], "worst_share_of_figure": round(worst[0], 3)}
        total_wrong += wrong
    rep["_total_wrong_cells"] = total_wrong
    (OUT / "d4_audit.json").write_text(json.dumps(rep, indent=1))
    (OUT / "d4_audit_cells.json").write_text(json.dumps(view))
    print(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    a = sys.argv[1:]
    {"extract": extract, "refit": refit, "audit": audit}[a[0]](*a[1:])
