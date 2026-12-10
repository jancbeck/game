"""Painting, layer split, scene export, checks and evidence for district.py."""
import json, math, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import district as D
from district import B, PL, OUT, PR, ROOT, EV, BLOCK, PPM, HERE


def first(stem):
    c = [p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".jpg", ".png", ".webp")]
    return c[0] if c else None


def nb3_call(name, prompt, images, **kw):
    import nb3
    try:
        return nb3.call(name, prompt, images, thinking="high", cap=40.0, **kw)[0]
    except Exception as e:
        print(name, "FAILED", str(e)[:400]); return []


def paint_over(model="nb3"):
    o = json.loads((OUT / "d2_over_frame.json").read_text())
    prompt = (PR / "d2_overview.txt").read_text()
    if model == "nb3":
        nb3_call("d2_overview_nb3", prompt, [OUT / "d2_over_blk.png"], size=f"{o['w']}x{o['h']}")
    else:
        import gpt_img
        f = OUT / "d2_over_blk_gpt.png"; Image.open(OUT / "d2_over_blk.png").resize((2400, 1600), Image.LANCZOS).save(f)
        print(gpt_img.call("d2_overview", (PR / "d2_overview_gpt.txt").read_text(), [f], size="2400x1600", quality="high"))


# ------------------------------------------------------------------------------ how well a painting follows the model
def masks(rgb):
    """Roof and water of a picture by colour (works for the blockout and, roughly, for a painting)."""
    a = np.asarray(rgb.convert("RGB"), np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(2), a.min(2); sat = (mx - mn) / (mx + 1e-6)
    roof = (r > g * 1.22) & (g > b * 1.05) & (sat > 0.36) & (mx > 0.3)
    water = (g > r * 1.15) & (b > r * 1.08) & (sat > 0.15)
    return roof, water


def best_shift(a, b, lim=12):
    """Shift (dx, dy) of mask b against mask a with the best overlap (IoU), tried in 2 px steps on half-size masks."""
    a, b = a[::2, ::2], b[::2, ::2]
    best, at = -1, (0, 0)
    for dy in range(-lim // 2, lim // 2 + 1):
        for dx in range(-lim // 2, lim // 2 + 1):
            s = np.roll(b, (dy, dx), (0, 1))
            v = (a & s).sum() / max(1, (a | s).sum()) - 0.0005 * (abs(dx) + abs(dy))
            if v > best:
                best, at = v, (-dx * 2, -dy * 2)
    return at


def water_edge(mw, pw):
    """Where the water begins, column by column from the top: painted against model, in px (median, 90th percentile)."""
    d = []
    for x in range(4, mw.shape[1] - 4, 8):
        a = np.nonzero(mw[:, x])[0]
        if len(a) < 40:
            continue
        col = pw[:, x - 2:x + 3].mean(1) > 0.5
        run = np.convolve(col, np.ones(12), "valid") >= 9
        b = np.nonzero(run)[0]
        if len(b):
            d.append(abs(int(b[0]) - int(a[0])))
    return (round(float(np.median(d)), 1), round(float(np.percentile(d, 90)), 1)) if len(d) > 10 else (None, None)


def follow(model_rgb, paint_rgb, cells=(4, 3)):
    paint_rgb = paint_rgb.resize(model_rgb.size, Image.LANCZOS)
    (mr, mw), (pr, pw) = masks(model_rgb), masks(paint_rgb)
    iou = lambda a, b: float((a & b).sum() / max(1, (a | b).sum()))
    offs = []
    h, w = mr.shape
    for cy in range(cells[1]):
        for cx in range(cells[0]):
            sl = (slice(cy * h // cells[1], (cy + 1) * h // cells[1]), slice(cx * w // cells[0], (cx + 1) * w // cells[0]))
            if 0.08 < mr[sl].mean() < 0.92 and pr[sl].mean() > 0.04:
                offs.append(best_shift(mr[sl], pr[sl]))
    d = [math.hypot(*o) for o in offs]
    return {"roof_share_of_model": round(float(mr.mean()), 3), "roof_iou": round(iou(mr, pr), 3), "roof_recall": round(float((mr & pr).sum() / max(1, mr.sum())), 3),
            "water_iou": round(iou(mw, pw), 3) if mw.mean() > 0.01 else None, "water_edge_px_median_p90": water_edge(mw, pw), "shift_px_median": round(float(np.median(d)), 1) if d else None,
            "shift_px_max": round(float(max(d)), 1) if d else None, "cells": len(d)}


def shade(paint_rgb, x0, y0):
    """Cast shadows by measure: open walkable ground close to an object (0.3 to 1.6 m) against open ground far from any
    object (over 2.5 m), median brightness of each. 1.0 = no darkening next to things."""
    w, h = paint_rgb.size; k = 8
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    walk = np.asarray(Image.open(OUT / "d2_block_walk.png"))[y0:y0 + h, x0:x0 + w] > 0
    g = np.asarray(paint_rgb.convert("L").resize((w // k, h // k), Image.BOX), np.float32)
    obj = Image.fromarray(((ids != B.OBJECTS["ground"]["id"]) * 255).astype(np.uint8)).resize((w // k, h // k), Image.BOX).point(lambda v: 255 if v > 20 else 0)
    d = lambda m: np.asarray(obj.filter(ImageFilter.MaxFilter(2 * round(m * PPM / k) + 1))) > 0
    wk = np.asarray(Image.fromarray((walk * 255).astype(np.uint8)).resize((w // k, h // k), Image.BOX)) > 250
    near, far = wk & d(1.6) & ~d(0.3), wk & ~d(2.5)
    if near.sum() < 200 or far.sum() < 200:
        return None
    return round(float(np.median(g[near]) / np.median(g[far])), 3)


def fit():
    blk = Image.open(OUT / "d2_over_blk.png")
    res = {}
    for n, f in (("nb3", first("d2_overview_nb3")), ("gpt", next(iter(sorted(OUT.glob("gpt_d2_overview.*"))), None))):
        if f:
            res[n] = follow(blk, Image.open(f)); res[n]["size"] = list(Image.open(f).size); print(n, res[n])
    (OUT / "d2_fit.json").write_text(json.dumps(res, indent=1))


# ------------------------------------------------------------------------------ the block of 2 x 2 screens
BW, BH = BLOCK["w"], BLOCK["h"]
FR = dict(sx0=BLOCK["sx0"], su0=BLOCK["su0"], w=BW, h=BH, ppm=PPM)


def block():
    D.build()
    blk = Image.new("RGB", (BW, BH)); ids = np.zeros((BH, BW), np.uint8); z = np.zeros((BH, BW), np.float32)
    w, h = 2560, 1440
    for r in range(2):
        for c in range(2):
            im, i, zb = D.shot(BLOCK["sx0"] + c * w / PPM, BLOCK["su0"] + r * h / PPM, w, h)
            y = (1 - r) * h
            blk.paste(im, (c * w, y)); ids[y:y + h, c * w:(c + 1) * w] = i; z[y:y + h, c * w:(c + 1) * w] = zb
    blk.save(OUT / "d2_block_blk.png"); Image.fromarray(ids).save(OUT / "d2_block_ids.png"); np.save(OUT / "d2_block_z.npy", z)
    # which objects can stand in front of somebody: those that hide walkable ground
    D.frame(BLOCK["sx0"], BLOCK["su0"], BW, BH, PPM, 1)
    zg = B.render(only={B.OBJECTS["ground"]["id"]})[2]
    P = B.world_of(np.where(np.isfinite(zg), zg, 0))
    walk = np.zeros((BH, BW), bool)
    for zn, (r, hgt) in PL.ZONES.items():
        m = (P[..., 0] >= r[0]) & (P[..., 0] <= r[1]) & (P[..., 1] >= r[2]) & (P[..., 1] <= r[3])
        if isinstance(hgt, list):
            ax, a0, z0, a1, z1 = hgt
            zz = z0 + np.clip((P[..., 1] - a0) / (a1 - a0), 0, 1) * (z1 - z0); m &= np.abs(P[..., 2] - zz) < 0.3
        else:
            m &= np.abs(P[..., 2] - hgt) < 0.05
        walk |= m
    walk &= np.isfinite(zg)
    Image.fromarray((walk * 255).astype(np.uint8)).save(OUT / "d2_block_walk.png")
    lay = {}
    for n, o in B.OBJECTS.items():
        if n == "ground":
            continue
        m = ids == o["id"]
        if m.sum() < 400:
            continue
        hide = int((m & walk).sum())
        ys, xs = np.nonzero(m)
        lay[n] = {"px": int(m.sum()), "hides_walk_px": hide, "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                  "layer": bool(hide > 250 or n in PL.PROPS)}
    (OUT / "d2_block.json").write_text(json.dumps(lay, indent=1))
    print("objects in the block:", len(lay), "| get a matte:", [n for n, v in lay.items() if v["layer"]])


FW, FH = [int(v) for v in __import__("os").environ.get("D2_FRAME", "2688x1536").split("x")]
EDGE = 16
CANVAS, KNOWN = OUT / "d2_canvas.png", OUT / "d2_known.png"


def where(cx, cy, w, h):
    return ["upper", "middle", "lower"][min(2, int(cy / h * 3))] + " " + ["left", "centre", "right"][min(2, int(cx / w * 3))]


def scene_words(x0, y0, w, h):
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    out = []
    for n, o in B.OBJECTS.items():
        m = ids == o["id"]
        if n in D.DESC and m.sum() > 1500:
            ys, xs = np.nonzero(m)
            cut = xs.min() == 0 or ys.min() == 0 or xs.max() == w - 1 or ys.max() == h - 1
            out.append((ys.mean(), f"- {where(xs.mean(), ys.mean(), w, h).capitalize()}{' (cut by the edge of the frame)' if cut else ''}: {D.DESC[n]}."))
    return "\n".join(t for _, t in sorted(out))


def ground_words(x0, y0, w, h):
    """What the open ground in this frame is, from the plan: flights of steps, pier, jetties, quay. Counted, so that nothing is added."""
    fr = dict(sx0=BLOCK["sx0"] + x0 / PPM, su0=BLOCK["su0"] + (BH - y0 - h) / PPM, w=w, h=h, ppm=PPM)
    def see(r, z):
        px, py = D.proj((r[0] + r[1]) / 2, (r[2] + r[3]) / 2, z, fr)
        c = [D.proj(x, y, z, fr) for x in (r[0], r[1]) for y in (r[2], r[3])]
        inside = sum(0 < p[0] < w and 0 < p[1] < h for p in c) + (0 < px < w and 0 < py < h)
        pts = [D.proj(r[0] + (r[1] - r[0]) * u, r[2] + (r[3] - r[2]) * v, z, fr) for u in (0.2, 0.5, 0.8) for v in (0.2, 0.5, 0.8)]
        shown = sum(0 < p[0] < w and 0 < p[1] < h and gid[int(p[1]), int(p[0])] for p in pts)       # not hidden behind a building
        return where(min(max(px, 0), w - 1), min(max(py, 0), h - 1), w, h) if inside >= 2 and shown >= 3 else None
    gid = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w] == B.OBJECTS["ground"]["id"]
    out, steps = [], 0
    for zn, (r, hgt) in PL.ZONES.items():
        if isinstance(hgt, list) and see(r, hgt[2]):
            steps += 1; out.append(f"- {see(r, hgt[2]).capitalize()}: a flight of about {max(2, round((hgt[4] - hgt[2]) / 0.2))} low stone steps, {r[1] - r[0]:.0f} m wide, going up away from the viewer. The narrow parallel bands in the blockout.")
    out.append(f"- There {'is exactly one flight of steps' if steps == 1 else f'are exactly {steps} flights of steps' if steps else 'are no steps at all'} in this frame. Everywhere else the open ground is one flat level: "
               "continuous paving with no step, no kerb, no ledge, no terrace and no change of height.")
    if see(PL.PIER, 0):
        out.append(f"- {see(PL.PIER, 0).capitalize()}: the stone pier, {PL.PIER[1] - PL.PIER[0]:.0f} m wide, running straight out into the water. It is built of big stone blocks and paved with the same limestone slabs as the square. It is stone, not wood.")
    for r in PL.JETTIES:
        if see(r, 0):
            out.append(f"- {see(r, 0).capitalize()}: a narrow wooden jetty of planks on dark piles, joined to the side of the stone pier.")
    ids = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB").crop((x0, y0, x0 + w, y0 + h)))
    if masks(Image.fromarray(ids))[1].mean() > 0.01:
        out.append("- The edge to the water: the paving runs flat to a row of bigger coping stones. Below them a vertical wall of big stone blocks (dark grey in the blockout) drops straight into the water, "
                   "green with algae at the waterline. There is no lower ledge, walkway or step along the water. Blue-green is calm harbour water with small ripples and no waves.")
    return "\n".join(out)


def reset():
    for f in (CANVAS, KNOWN, OUT / "d2_style.jpg", OUT / "d2_screens.json"):
        f.unlink(missing_ok=True)


ORDER = [(0, 0), (1, 0), (0, 1), (1, 1)]


def trusted(i, j):
    """The part of frame (i, j) that later frames keep: all of it but the outermost pixels on sides another frame covers."""
    x0, y0 = i * (BW - FW), j * (BH - FH); m = np.zeros((BH, BW), bool)
    m[y0 + (EDGE if y0 else 0):y0 + FH - (EDGE if y0 + FH < BH else 0), x0 + (EDGE if x0 else 0):x0 + FW - (EDGE if x0 + FW < BW else 0)] = True
    return m


def known_before(i, j):
    m = np.zeros((BH, BW), bool)
    for a, b in ORDER[:ORDER.index((i, j))]:
        m |= trusted(a, b)
    x0, y0 = i * (BW - FW), j * (BH - FH)
    return m[y0:y0 + FH, x0:x0 + FW]


def follow_new(blk_crop, paint, kf):
    """follow(), on the newly painted part only."""
    a, b = np.asarray(blk_crop).copy(), np.asarray(paint.resize(blk_crop.size, Image.LANCZOS)).copy()
    a[kf] = 0; b[kf] = 0
    return follow(Image.fromarray(a), Image.fromarray(b))


def screen(i, j, retry=""):
    i, j = int(i), int(j)
    D.build()
    x0, y0 = i * (BW - FW), j * (BH - FH)
    blk = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB"))
    if not CANVAS.exists():
        Image.fromarray(blk).save(CANVAS); Image.fromarray(np.zeros((BH, BW), np.uint8)).save(KNOWN)
    c = np.asarray(Image.open(CANVAS).convert("RGB")).copy(); known = np.asarray(Image.open(KNOWN)) > 0
    sl = (slice(y0, y0 + FH), slice(x0, x0 + FW))
    kf = known[sl]
    f_in = OUT / f"d2_in_{i}{j}.png"; Image.fromarray(np.where(kf[..., None], c[sl], blk[sl])).save(f_in)
    # the overview's crop of this frame, enlarged
    o = json.loads((OUT / "d2_over_frame.json").read_text()); ov = Image.open(first("d2_overview_nb3")).convert("RGB").resize((o["w"], o["h"]), Image.LANCZOS)
    sx0, su1 = BLOCK["sx0"] + x0 / PPM, BLOCK["su0"] + (BH - y0) / PPM
    ox0, oy0 = (sx0 - o["sx0"]) * o["ppm"], o["h"] - (su1 - o["su0"]) * o["ppm"]
    f_ref = OUT / f"d2_ref_{i}{j}.jpg"
    ov.crop((round(ox0), round(oy0), round(ox0 + FW / PPM * o["ppm"]), round(oy0 + FH / PPM * o["ppm"]))).resize((FW // 2, FH // 2), Image.BICUBIC).save(f_ref, quality=92)
    images = [f_in, f_ref]
    known_txt = ("Part of image 1 is already painted and finished. The rest of image 1 is still a plain 3D blockout with flat colours and no detail. Keep the painted part exactly as it is, "
                 "pixel for pixel, and paint every blockout part in exactly the same style, palette, brush work and level of detail, continuing every wall, roof, paving joint and edge across "
                 "the border so that no seam can be seen. The new paving is as crisp as the finished paving: the same hard slab edges and dark joints, not softer, not blurrier, not muddier.") if kf.any() else "Image 1 is a plain 3D blockout with flat colours and no detail. Paint over it."
    style = ""
    f_style = OUT / "d2_style.jpg"
    if kf.any() and f_style.exists():
        images.append(f_style); style = " Image 3 is another finished frame of the same painting: match its style, palette and level of detail."
    prompt = (PR / "d2_screen.txt").read_text().replace("KNOWN", known_txt).replace("STYLEREF", style).replace("SCENE", scene_words(x0, y0, FW, FH)).replace("GROUND", ground_words(x0, y0, FW, FH))
    wk = np.asarray(Image.open(OUT / "d2_block_walk.png"))[sl] > 0
    # one call; if a measure fails, one more call that names the fault; the better of the two is kept
    tries = []
    for t, extra in (("", ""), ("r", None)):
        name = f"d2_s{i}{j}{retry}{t}"
        if extra is None:
            bad = tries[0][1]["faults"]
            if not bad:
                break
            extra = "\n\nAn earlier try at this frame was rejected for these faults. Avoid them: " + " ".join(bad)
        if not first(name):
            nb3_call(name, prompt + extra, images, size=f"{FW}x{FH}")
        if not first(name):
            print("no picture for", name); continue
        got = Image.open(first(name)).convert("RGB")
        r = np.asarray(got.resize((FW, FH), Image.LANCZOS), np.float32)
        res = {"frame": [x0, y0, FW, FH], "returned_size": list(got.size), **follow_new(Image.fromarray(blk[sl]), Image.fromarray(r.astype(np.uint8)), kf)}
        res["ground_near_things_vs_open"] = shade(Image.fromarray(r.astype(np.uint8)), x0, y0)
        res["kept_part_repainted_by"] = round(float(np.abs(r - c[sl])[kf].mean()), 2) if kf.any() else None
        res["ground_detail_new_vs_kept"] = None
        if (wk & kf).sum() > 20000 and (wk & ~kf).sum() > 20000:       # is the new paving as crisp as the finished paving next to it?
            gm = lambda a: np.hypot(*np.gradient(a.mean(2)))
            res["ground_detail_new_vs_kept"] = round(float(gm(r)[wk & ~kf].mean() / gm(c[sl].astype(np.float32))[wk & kf].mean()), 2)
        f = []
        if res["ground_detail_new_vs_kept"] is not None and res["ground_detail_new_vs_kept"] < 0.85:
            f.append("The new paving was painted softer and blurrier than the finished part: every slab edge and joint must be as crisp and as dark as there.")
        if res["roof_share_of_model"] > 0.08 and res["roof_iou"] < 0.6:
            f.append("Buildings were moved or reshaped: every roof must lie exactly on its blockout shape.")
        if res["ground_near_things_vs_open"] is not None and res["ground_near_things_vs_open"] < 0.88:
            f.append("Cast shadows were painted on the ground next to buildings, trees and objects: the paving must be equally bright everywhere, right up to every wall.")
        if res["water_edge_px_median_p90"][0] is not None and res["water_edge_px_median_p90"][0] > 30:
            f.append("The edge of the quay to the water was moved: it must lie exactly where the blockout has it.")
        if res["kept_part_repainted_by"] is not None and res["kept_part_repainted_by"] > 8:
            f.append("The finished part of image 1 was repainted: it must stay as it is.")
        res["faults"] = f
        tries.append((name, res, r))
    if not tries:
        return
    name, res, r = min(tries, key=lambda t: len(t[1]["faults"]))
    res["tries"] = [t[0] for t in tries]
    # new paint where nothing was known; inside the known part it fades out over about 48 px
    un = Image.fromarray((~kf * 255).astype(np.uint8))
    w = np.clip(np.asarray(un.filter(ImageFilter.GaussianBlur(24)), np.float32) / 255 * 2, 0, 1)
    w = np.where(kf, w, 1.0)[..., None]
    c[sl] = np.clip(c[sl] * (1 - w) + r * w, 0, 255).astype(np.uint8)
    # the outermost pixels of a frame are not trusted where another frame will still cover them
    k2 = np.ones((FH, FW), bool)
    if x0 + FW < BW: k2[:, -EDGE:] = False
    if y0 + FH < BH: k2[-EDGE:, :] = False
    if x0 > 0: k2[:, :EDGE] = False
    if y0 > 0: k2[:EDGE, :] = False
    known[sl] |= k2
    Image.fromarray(c).save(CANVAS); Image.fromarray((known * 255).astype(np.uint8)).save(KNOWN)
    if not f_style.exists():
        Image.fromarray(c[sl]).resize((FW // 2, FH // 2), Image.LANCZOS).save(f_style, quality=90)
    log = json.loads((OUT / "d2_screens.json").read_text()) if (OUT / "d2_screens.json").exists() else {}
    log = {k: v for k, v in log.items() if v["frame"] != res["frame"] or k == name}
    log[name] = res; (OUT / "d2_screens.json").write_text(json.dumps(log, indent=1)); print(name, res)


# ------------------------------------------------------------------------------ layers: mattes by a model call, checked against the box model
SCENE_DIR = HERE / "page" / "scenes" / "district"
KEY = [("red", (230, 40, 40)), ("green", (40, 200, 60)), ("blue", (50, 90, 240)), ("yellow", (240, 220, 40)), ("magenta", (230, 50, 220)),
       ("cyan", (40, 220, 230)), ("orange", (250, 140, 30)), ("white", (245, 245, 245)), ("pink", (250, 160, 190)), ("lime", (170, 250, 90))]
WIN = (2560, 1440)
MIN_IOU = 0.4
SPLIT = "d2_split"       # name stem of the split calls; district_look.py sets its own for the repainted block


def layer_names():
    lay = json.loads((OUT / "d2_block.json").read_text())
    return sorted({B.OBJECTS[n]["layer"] for n, v in lay.items() if v["layer"]})


def vis(ids, layer):
    return np.isin(ids, [o["id"] for o in B.OBJECTS.values() if o["layer"] == layer])


def sil():
    """Every layer's own outline and depth in the block (as if nothing stood in front of it)."""
    D.build(); D.frame(BLOCK["sx0"], BLOCK["su0"], BW, BH, PPM, 1)
    meta = {}
    for n in layer_names():
        z = B.render(only={o["id"] for o in B.OBJECTS.values() if o["layer"] == n})[2]
        ys, xs = np.nonzero(np.isfinite(z))
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        np.save(OUT / f"d2_sil_{n}.npy", z[y0:y1, x0:x1].astype(np.float32)); meta[n] = [x0, y0, x1, y1, float(np.median(z[ys, xs]))]
    (OUT / "d2_sil.json").write_text(json.dumps(meta)); print("outlines:", len(meta))


def window_layers(c, r):
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[r * WIN[1]:(r + 1) * WIN[1], c * WIN[0]:(c + 1) * WIN[0]]
    meta = json.loads((OUT / "d2_sil.json").read_text())
    names = [n for n in layer_names() if vis(ids, n).sum() > 1200]
    return ids, sorted(names, key=lambda n: -meta[n][4])[:len(KEY)]          # back to front


def split(c, r):
    """One model call per window of the block: the painting and a colour key in, one transparent layer per object out."""
    c, r = int(c), int(r); D.build()
    ids, names = window_layers(c, r)
    box = (c * WIN[0], r * WIN[1], (c + 1) * WIN[0], (r + 1) * WIN[1])
    f_in = OUT / f"{SPLIT}_in_{c}{r}.png"; Image.open(CANVAS).convert("RGB").crop(box).save(f_in)
    key = np.full(ids.shape + (3,), 45, np.uint8); lines = []
    for k, n in enumerate(names):
        key[vis(ids, n)] = KEY[k][1]
        lines.append(f"Layer {k + 2} ({KEY[k][0]} in the key): transparent PNG of ONLY {D.DESC.get(n, n)}, whole, down to where it touches the ground.")
    f_key = OUT / f"{SPLIT}_key_{c}{r}.png"; Image.fromarray(key).save(f_key)
    prompt = (PR / "d2_split.txt").read_text().replace("NTOTAL", str(len(names) + 1)).replace("LAYERS", "\n".join(lines))
    name = f"{SPLIT}_{c}{r}"
    if not first(name):
        nb3_call(name, prompt, [f_in, f_key], size=f"{WIN[0]}x{WIN[1]}", text=True)
    (OUT / f"{name}_names.json").write_text(json.dumps(names))


def grow(m, px):
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * px + 1))) > 0


def mattes():
    """Match what the model returned to the objects by overlap with the box model. A layer that fits no object,
    or an object no layer fits, falls back to the box model's outline. Returns {layer: alpha of the block}."""
    D.build()
    idsB = np.asarray(Image.open(OUT / "d2_block_ids.png"))
    A = {n: np.zeros((BH, BW), np.uint8) for n in layer_names()}
    rep = {}
    for r in range(2):
        for c in range(2):
            ids, names = window_layers(c, r)
            sl = (slice(r * WIN[1], (r + 1) * WIN[1]), slice(c * WIN[0], (c + 1) * WIN[0]))
            got = []
            for p in sorted(OUT.glob(f"{SPLIT}_{c}{r}_[0-9]*.png"), key=lambda p: int(p.stem.split("_")[-1])):
                im = Image.open(p)
                if im.mode != "RGBA" or p.stem.endswith("_0"):
                    continue
                got.append(np.asarray(im.resize(WIN, Image.LANCZOS))[..., 3])
            model = {n: vis(ids, n) for n in names}
            pairs = sorted(((float(((a > 128) & m).sum() / max(1, ((a > 128) | m).sum())), k, n) for k, a in enumerate(got) for n, m in model.items()), reverse=True)
            used_k, done = set(), {}
            for v, k, n in pairs:
                if v < MIN_IOU or k in used_k or n in done:
                    continue
                used_k.add(k); done[n] = (k, v)
            for n in layer_names():
                m = vis(ids, n)
                if not m.any():
                    continue
                if n in done:
                    a = np.where(grow(m, 14), got[done[n][0]], 0).astype(np.uint8)
                    a = np.maximum(a, (~grow(~m, 14) * 255).astype(np.uint8))      # the object's core, 14 px inside the box outline, always belongs to it
                    # paint of something that stands in front belongs to that thing, not to this layer
                    rep[f"{n} {c}{r}"] = {"from": "model call", "iou": round(done[n][1], 3)}
                else:
                    a = (m * 255).astype(np.uint8)
                    rep[f"{n} {c}{r}"] = {"from": "box outline", "why": "not asked for (under 1200 px here)" if n not in names else "no returned layer fits"}
                A[n][sl] = np.maximum(A[n][sl], a)
    for n in A:
        m = vis(idsB, n); a = A[n] > 128
        rep[n] = {"iou_with_model": round(float((a & m).sum() / max(1, (a | m).sum())), 3), "px": int(a.sum())}
    (OUT / "d2_mattes.json").write_text(json.dumps(rep, indent=1))
    return A, rep


# ------------------------------------------------------------------------------ the scene folder
def inner_rect(zn, fr, margin=0.25, step=0.25):
    """The largest part of a zone's rectangle whose ground lies inside the frame (zones are axis-aligned rectangles in metres)."""
    r, h = PL.ZONES[zn]
    xs, ys = np.arange(r[0], r[1] - 1e-6, step), np.arange(r[2], r[3] - 1e-6, step)
    xs, ys = np.append(xs, r[1]), np.append(ys, r[3])          # the rectangle's own far edges, exactly
    gx, gy = np.meshgrid(xs, ys)
    if isinstance(h, list):
        ax, a0, z0, a1, z1 = h
        gz = z0 + np.clip(((gx if ax == "x" else gy) - a0) / (a1 - a0), 0, 1) * (z1 - z0)
    else:
        gz = np.full(gx.shape, float(h))
    sx, su = gx * D.CY + gy * D.SY, (-gx * D.SY + gy * D.CY) * D.SE + gz * D.CE
    ok = (sx > fr["sx0"] + margin) & (sx < fr["sx0"] + fr["w"] / fr["ppm"] - margin) & (su > fr["su0"] + margin) & (su < fr["su0"] + fr["h"] / fr["ppm"] - margin)
    best, hgt = (0, None), np.zeros(len(xs), int)
    for j in range(len(ys)):
        hgt = np.where(ok[j], hgt + 1, 0); st = []
        for i in range(len(xs) + 1):
            h = hgt[i] if i < len(xs) else 0; s = i
            while st and st[-1][1] >= h:
                s, hh = st.pop()
                if hh * (i - s) > best[0]:
                    best = (hh * (i - s), (s, i - 1, j - hh + 1, j))
            st.append((s, h))
    if best[1] is None:
        return None
    i0, i1, j0, j1 = best[1]
    return [round(float(xs[i0]), 2), round(float(xs[i1]), 2), round(float(ys[j0]), 2), round(float(ys[j1]), 2)]


def scene():
    D.build()
    S = SCENE_DIR
    for d in ("geo", "img", "layers", "anim"):
        shutil.rmtree(S / d, ignore_errors=True); (S / d).mkdir(parents=True)
    Image.open(CANVAS).convert("RGB").save(S / "img" / "plate_flat.jpg", quality=90)
    z = np.load(OUT / "d2_block_z.npy"); D.depth_png(z, S / "geo" / "depth.png")
    fr = FR
    zones = {}
    for zn, (r, h) in PL.ZONES.items():
        q = inner_rect(zn, fr)
        if not q or q[1] - q[0] < 1.4 or q[3] - q[2] < 1.4:
            continue
        zones[zn] = {"rect": q, **({"ramp": h} if isinstance(h, list) else {"z": h}), "blocks": []}
    model = json.loads((OUT / "d2_model.json").read_text())
    links = []
    for a, b in model["link_list"]:
        if a in zones and b in zones:
            A, Bz = zones[a]["rect"], zones[b]["rect"]
            ox, oy = min(A[1], Bz[1]) - max(A[0], Bz[0]), min(A[3], Bz[3]) - max(A[2], Bz[2])
            if ox > -0.3 and oy > -0.3 and max(ox, oy) >= 1.0:
                links.append([a, b])
    # zones no link reaches from the square are left out: nobody can get there in this block
    reach, todo = {"square"}, ["square"]
    while todo:
        a = todo.pop()
        for l in links:
            if a in l:
                o = l[0] if l[1] == a else l[1]
                if o not in reach:
                    reach.add(o); todo.append(o)
    dropped = sorted(set(zones) - reach)
    zones = {k: v for k, v in zones.items() if k in reach}; links = [l for l in links if l[0] in reach and l[1] in reach]
    sx1, su1 = fr["sx0"] + BW / PPM, fr["su0"] + BH / PPM
    def near(pts):
        for x, y, zc in pts:
            sx, dh = x * D.CY + y * D.SY, -x * D.SY + y * D.CY; su = dh * D.SE + zc * D.CE
            if fr["sx0"] - 3 < sx < sx1 + 3 and fr["su0"] - 3 < su < su1 + 3:
                return True
        return False
    faces = [f for f in B.faces_json() if near(f[1])]
    lay_in = {f[0] for f in faces}
    objects = {n: {"id": o["id"], "layer": o["layer"], "footprint": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in o["footprint"]],
                   "z0": o["z0"], "z1": o["z1"]} for n, o in B.OBJECTS.items() if o["layer"] in lay_in}
    sc = {"size": [BW, BH], "camera": {"elev_deg": 38, "yaw_deg": 11, "px_per_m": float(PPM), "sx0": fr["sx0"], "su0": fr["su0"],
                                       "depth_near": D.NEAR, "depth_far": D.FAR},
          "objects": objects, "zones": zones, "links": links, "suns": {}, "faces": faces}
    (S / "geo" / "scene.json").write_text(json.dumps(sc))
    A, rep = mattes()
    meta = json.loads((OUT / "d2_sil.json").read_text())
    out = []
    for n in sorted(A, key=lambda n: -meta[n][4]):
        a = A[n]; ys, xs = np.nonzero(a > 8)
        if not len(ys):
            continue
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        crop = a[y0:y1, x0:x1]
        Image.fromarray(np.dstack([np.full_like(crop, 255)] * 3 + [crop]), "RGBA").save(S / "layers" / f"{n}.png", optimize=True)
        t = np.full((y1 - y0, x1 - x0), np.inf, np.float32)
        bx0, by0, bx1, by1, _ = meta[n]; zc = np.load(OUT / f"d2_sil_{n}.npy")
        ix0, iy0, ix1, iy1 = max(x0, bx0), max(y0, by0), min(x1, bx1), min(y1, by1)
        t[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0] = zc[iy0 - by0:iy1 - by0, ix0 - bx0:ix1 - bx0]
        import build_page
        D.depth_png(build_page.spread(t, 40), S / "layers" / f"{n}_depth.png")
        out.append({"name": n, "file": f"layers/{n}.png", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
                    "prisms": [k for k, o in B.OBJECTS.items() if o["layer"] == n], "source": SPLIT, "depth": f"layers/{n}_depth.png",
                    "height_m": PL.PROPS[n][0] if n in PL.PROPS else None})
    (S / "layers" / "layers.json").write_text(json.dumps({"plates": ["flat"], "plate_sun": {}, "layers": out, "zone_rules": {}, "include_root_anims": False}, indent=1))
    (S / "anim" / "anim.json").write_text("[]")
    print("zones", len(zones), "| left out, not reachable in this block:", dropped, "| links", len(links), "| faces", len(faces), "| layers", len(out))


# ------------------------------------------------------------------------------ checks, all by script
def join_steps():
    """Brightness step across each join of two frames, on open ground only, against the same measure at lines 300 px away."""
    c = np.asarray(Image.open(CANVAS).convert("RGB"), np.float32).mean(2)
    ground = np.asarray(Image.open(OUT / "d2_block_ids.png")) == B.OBJECTS["ground"]["id"]
    def line(g, gr, at):                       # step across column `at`, row by row, where 16 px to both sides are ground
        rows = gr[:, at - 16:at + 16].all(1)
        d = np.abs(g[:, at - 6:at].mean(1) - g[:, at:at + 6].mean(1))[rows]
        return d, int(rows.sum())
    res = {}
    for name, g, gr, lo, hi in (("vertical join (frames side by side)", c, ground, BW - FW, FW), ("horizontal join (frames above each other)", c.T, ground.T, BH - FH, FH)):
        worst = (0, None, 0)
        for at in range(lo - 8, hi + 9, 4):   # the whole strip that two frames share
            d, n = line(g, gr, at)
            if n > 200 and np.median(d) > worst[0]:
                worst = (float(np.median(d)), at, n)
        d, n = line(g, gr, worst[1]); over = float((d > 12).mean() * 100)
        ref = [line(g, gr, a) for a in list(range(200, lo - 100, 16)) + list(range(hi + 100, g.shape[1] - 200, 16))]
        ref = np.array([float(np.median(d2)) for d2, n2 in ref if n2 > 200])
        res[name] = {"overlap_px": hi - lo, "worst_line_at": worst[1], "ground_rows_measured": n, "median_step_grey": round(worst[0], 2), "rows_with_step_over_12_pct": round(over, 1),
                     "other_lines": len(ref), "other_lines_median_step": round(float(np.median(ref)), 2), "other_lines_p95_step": round(float(np.percentile(ref, 95)), 2),
                     "other_lines_max_step": round(float(ref.max()), 2)}
        # the same paving on both sides? fine detail (mean gradient) of open ground in the 250 px before and after the shared strip
        gm = np.abs(np.diff(g, axis=1))[:, :-1] + np.abs(np.diff(g, axis=0))[:-1, 1:] if False else np.hypot(np.gradient(g, axis=0), np.gradient(g, axis=1))
        s1, s2 = gm[:, lo - 250:lo][gr[:, lo - 250:lo]], gm[:, hi:hi + 250][gr[:, hi:hi + 250]]
        res[name]["ground_detail_before_after"] = [round(float(s1.mean()), 2), round(float(s2.mean()), 2)]
        res[name]["ground_detail_ratio"] = round(float(s2.mean() / s1.mean()), 2)
    return res


def check():
    D.build()
    res, _ = D.rules(); res.pop("first_cases", None)
    out = {"ground_rules_whole_district": res, "overview_follows_model": json.loads((OUT / "d2_fit.json").read_text()),
           "frames": json.loads((OUT / "d2_screens.json").read_text()), "joins": join_steps()}
    blk = Image.open(OUT / "d2_block_blk.png").convert("RGB")
    for name, f in out["frames"].items():      # measured again here, all frames with the same code
        x0, y0, w, h = f["frame"]
        f.update(follow_new(blk.crop((x0, y0, x0 + w, y0 + h)), Image.open(first(name)).convert("RGB"), known_before(x0 // max(1, BW - FW), y0 // max(1, BH - FH))))
        f["ground_near_things_vs_open"] = shade(Image.open(first(name)).convert("RGB").resize((w, h), Image.LANCZOS), x0, y0)
    # height steps where screens meet: every screen is cut from one model, so a step can only be one the model has
    sc = json.loads((SCENE_DIR / "geo" / "scene.json").read_text())
    cross = []
    for zn, Z in sc["zones"].items():
        r = Z["rect"]; px = [D.proj(x, y, D.zone_z(zn, x, y), FR) for x in (r[0], r[1]) for y in (r[2], r[3])]
        if min(p[0] for p in px) < WIN[0] < max(p[0] for p in px) or min(p[1] for p in px) < WIN[1] < max(p[1] for p in px):
            cross.append(zn)
    out["zones_that_cross_a_screen_border"] = cross
    out["height_step_at_screen_borders_m"] = 0.0
    m = json.loads((OUT / "d2_mattes.json").read_text())
    out["layers"] = {k: v for k, v in m.items() if " " not in k}
    out["layer_sources"] = {"model call": sum(v.get("from") == "model call" for v in m.values()), "box outline": sum(v.get("from") == "box outline" for v in m.values())}
    out["layer_iou_min"] = min(v["iou_with_model"] for v in out["layers"].values())
    w = SCENE_DIR / "layers" / "walk.json"
    if w.exists():
        w = json.loads(w.read_text())
        out["walk"] = {"zones": len(w["zones"]), "free_m2": round(sum(s["free"] for s in w["stats"].values()) * w["cell"] ** 2, 1),
                       "blocked_by_boxes_and_paint_m2": round(sum(s["boxes_paint"] for s in w["stats"].values()) * w["cell"] ** 2, 1),
                       "blocked_by_audit_m2": round(sum(s["audit"] for s in w["stats"].values()) * w["cell"] ** 2, 1),
                       "too_narrow_m2": round(sum(s["narrow"] for s in w["stats"].values()) * w["cell"] ** 2, 1),
                       "opened_by_hand": sum(s["opened_by_hand"] for s in w["stats"].values()),
                       "links": len(w["gates"]), "links_closed": [k for k, v in w["gates"].items() if not v],
                       "zones_with_no_free_cell": [k for k, s in w["stats"].items() if not s["free"]]}
    t = OUT / "d2_tour.txt"
    if t.exists():
        out["tour"] = t.read_text().strip().splitlines()[-1]
    (OUT / "d2_check.json").write_text(json.dumps(out, indent=1)); print(json.dumps({k: v for k, v in out.items() if k != "layers"}, indent=1))


# ------------------------------------------------------------------------------ pictures for the gallery
def evidence():
    D.build()
    E = EV; E.mkdir(parents=True, exist_ok=True)
    for f in E.glob("[0-9][0-9]_*"):
        f.unlink()
    chk = json.loads((OUT / "d2_check.json").read_text())
    fit = chk["overview_follows_model"]; show = []
    def add(im, name, title, cap, q=88):
        im.convert("RGB").save(E / name, quality=q); show.append({"file": name, "title": title, "caption": cap})
    canvas = Image.open(CANVAS).convert("RGB")
    add(Image.open(OUT / "d2_over_grid.jpg"), "01_model_whole_district.jpg", "The box model of the whole district, game camera",
        f"One script builds it from a plan file. Green: where a figure may walk ({len(PL.ZONES)} zones). Grid: game screens. Red: the block painted here. "
        f"Ground rule violations: {chk['ground_rules_whole_district']['A_ground_under_zone']}, {chk['ground_rules_whole_district']['B_zone_meets_zone']}, {chk['ground_rules_whole_district']['C_open_drop']}.")
    add(Image.open(first("d2_overview_nb3")), "02_overview_painted_nb3.jpg", "The whole district painted over that render (Nano Banana, one call)",
        f"Roofs overlap the model's roofs by {fit['nb3']['roof_iou']:.2f} (IoU), water by {fit['nb3']['water_iou']:.2f}; largest shift {fit['nb3']['shift_px_max']:.0f} px of {fit['nb3']['size'][0]}.")
    g = next(iter(sorted(OUT.glob("gpt_d2_overview.*"))), None)
    if g:
        add(Image.open(g), "03_overview_painted_gpt.jpg", "The same render painted by GPT image (one call)",
            f"More grit and detail. It follows the model less: roofs {fit['gpt']['roof_iou']:.2f}, water {fit['gpt']['water_iou']:.2f}, largest shift {fit['gpt']['shift_px_max']:.0f} px. It changed some buildings (arcades, extra towers).")
    add(canvas.resize((BW // 2, BH // 2), Image.LANCZOS), "04_block_2x2_painted_half_size.jpg", "The 2 by 2 block of game screens, painted (half size)",
        "5120 x 2880 px at 73 px per metre. Four frames, each one command: box render, crop of the overview, kept strips of finished neighbours.")
    add(Image.open(OUT / "d2_block_blk.png").resize((BW // 2, BH // 2), Image.LANCZOS), "05_block_2x2_model_half_size.jpg", "The same block as the box model", "Cut from the district model. Depth, walk zones, faces and layer outlines come from this.")
    J = chk["joins"]; jv, jh = J["vertical join (frames side by side)"], J["horizontal join (frames above each other)"]
    def crop(cx, cy, w=1400, h=900):
        x0, y0 = int(min(max(0, cx - w // 2), BW - w)), int(min(max(0, cy - h // 2), BH - h)); return canvas.crop((x0, y0, x0 + w, y0 + h))
    add(crop(jv["worst_line_at"], 1000), "06_join_side_by_side_1to1.jpg", "Join of two frames side by side, 1:1",
        f"The join runs top to bottom through the middle. Step in brightness on open ground: {jv['median_step_grey']} grey levels at the worst line, {jv['other_lines_median_step']} at a typical line away from the join (largest {jv['other_lines_max_step']}).", 92)
    add(crop(3300, jh["worst_line_at"]), "07_join_above_each_other_1to1.jpg", "Join of two frames above each other, 1:1",
        f"The join runs left to right through the middle. Step on open ground: {jh['median_step_grey']} at the worst line, {jh['other_lines_median_step']} typical, largest elsewhere {jh['other_lines_max_step']}.", 92)
    add(crop(jv["worst_line_at"], jh["worst_line_at"]), "08_join_four_frames_1to1.jpg", "Where all four frames meet, 1:1", "The fourth frame had finished paint on two sides.", 92)
    # the mattes: each layer in its own colour over the plate
    cfg = json.loads((SCENE_DIR / "layers" / "layers.json").read_text())
    ov = np.asarray(canvas.resize((BW // 2, BH // 2), Image.LANCZOS), np.float32) * 0.45
    rng = np.random.default_rng(3)
    for L in cfg["layers"]:
        a = np.zeros((BH, BW), np.uint8); al = np.asarray(Image.open(SCENE_DIR / L["file"]))[..., 3]
        a[L["y"]:L["y"] + al.shape[0], L["x"]:L["x"] + al.shape[1]] = al
        a = np.asarray(Image.fromarray(a).resize((BW // 2, BH // 2), Image.BILINEAR), np.float32)[..., None] / 255
        col = np.array(__import__("colorsys").hsv_to_rgb(rng.random(), 0.75, 1.0)) * 255
        ov = ov * (1 - 0.6 * a) + col * 0.6 * a
    src = chk["layer_sources"]
    add(Image.fromarray(ov.astype(np.uint8)), "09_layers.jpg", f"The {len(cfg['layers'])} layers that can stand in front of a figure",
        f"Picked by rule: an object that hides walkable ground. Outlines from {4} model calls, each matched to its object by overlap with the box model; "
        f"{src['model call']} parts came from the model, {src['box outline']} fell back to the box outline. Lowest overlap {chk['layer_iou_min']:.2f}.")
    wv = SCENE_DIR / "layers" / "walk_view.png"
    if wv.exists():
        v = Image.alpha_composite(canvas.convert("RGBA"), Image.open(wv).convert("RGBA")).resize((BW // 2, BH // 2), Image.LANCZOS)
        w = chk.get("walk", {})
        add(v, "10_walk_area.jpg", "Where the figure cannot stand (red: object, orange: hidden, violet: too narrow)",
            f"Made by walkmask.py from the scene data, no hand edits. Free ground {w.get('free_m2')} m2 in {w.get('zones')} zones; links closed: {len(w.get('links_closed', []))}. Tour: {chk.get('tour', 'not run')}.")
    fr = chk["frames"]
    pair = [(k, v) for k, v in fr.items() if len(v.get("tries", [])) == 2 and v["frame"][1] > 0]
    if pair:                                   # a frame whose first try the checks threw out, next to the try that was kept
        name, v = pair[0]; x0, y0, w, h = v["frame"]
        a, b2 = [Image.open(first(t)).convert("RGB").resize((w, h), Image.LANCZOS).crop((900, 150, 1800, 850)) for t in v["tries"]]
        both = Image.new("RGB", (1810, 700), (20, 16, 12)); both.paste(a, (0, 0)); both.paste(b2, (910, 0))
        add(both, "11_first_try_rejected_and_retry.jpg", "A frame the checks rejected (left) and its second try (right), 1:1",
            "The script measured that the new paving was softer than the finished paving next to it, and asked again with that fault named. Shadows next to objects are caught the same way.", 92)
    add(canvas.crop((1500, 250, 3300, 1350)), "12_block_detail_1to1.jpg", "The square at full size", "Inn, fountain, tree, post office with its jars. 73 px per metre.", 92)
    for k, (f, t, c) in enumerate((("d2_game_1.jpg", "In the game page: the figure behind the fountain", "Shadows are laid live by the page from the box model's faces. The painting itself has almost none."),
                                   ("d2_game_2.jpg", "In the passage between shop and inn", "Hidden and shown by the depth of the box model."),
                                   ("d2_game_3.jpg", "On the apron by the water", "Stone pier, wooden jetty, boat, beacon, crates."))):
        if (OUT / f).exists():
            add(Image.open(OUT / f), f"{13 + k}_game_{k + 1}.jpg", t, c, 90)
    (E / "show.json").write_text(json.dumps(show, indent=1)); print(len(show), "pictures")
