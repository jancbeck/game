#!/usr/bin/env python3
"""Track BLOCK: the painted water loop for all water of the district block (water.py's guided method, strip by strip).

    block_water.py mask            all water up to the shore: model sea and painted water, minus every matte   -> out/d4w_mask.png
    block_water.py paint [jobs]    one guided sheet of 8 frames per strip of 704 px (one call each)
    block_water.py build           frames, masks and entries (fps 2.5, fade) into page/scenes/district/anim

Never a simulated ripple: every frame is painted. The guide (where crests are in each frame) is one field over the
whole block, so the ripples run on from strip to strip; strips overlap by 48 px and fade into each other there.
"""
import json, pathlib, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
import district_block as DB, flip_lib as L, water as WA

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"; SCENE = HERE / "page" / "scenes" / "district"
STRIP, LAP, N, SC = 704, 48, 8, 0.65
PROMPT = WA.GUIDED2.replace("Every cell shows the same stone quay with a moored boat, seen from above.",
                            "Every cell shows the same piece of a harbour seen from above: open water and, where the piece has them, the stone quay wall, wooden jetties, a stone pier, moored ships and a boat.") \
    .replace("the quay and its stones, the bollards, the ropes, the boat with mast and sail, the building and its roof.",
             "the quay and its stones, the jetties and their posts, the pier, the bollards, the ropes, every hull, mast and sail. Nothing new appears on the water: no boat, no bird, no foam.")


def plate():
    return Image.open(SCENE / "img" / "plate_flat.jpg").convert("RGB")


def mask():
    D, DP, DL = DB.mods(); M = DB.block_maps()
    p = plate(); a = np.asarray(p, np.float32)
    sea = np.array(D.B.COL["sea"]); model = (M["ids"] == M["gid"]) & (np.abs(M["blk"].astype(int) - sea).max(2) < 40)
    model[:1800] = False                                           # the fountain's bowl is not harbour water
    b = ndi.gaussian_filter(a, (3, 3, 0))
    painted = ((b[..., 2] > b[..., 0] * 1.02) & (b[..., 1] > b[..., 0] * 1.0) & (b.max(2) < 190)) | \
              ((b.max(2) < 105) & (b[..., 1] > b[..., 0] * 1.03) & (b[..., 2] > b[..., 0] * 0.85))     # blue-green, or the dark green of a reflection under the wall: not stone, not wood
    m = ndi.binary_dilation(model, iterations=14) & painted
    m |= ndi.binary_erosion(model, iterations=10) & painted
    solid = np.zeros(m.shape, bool)
    for l in json.loads((SCENE / "layers" / "layers.json").read_text())["layers"]:
        al = np.asarray(Image.open(SCENE / l["file"]).convert("RGBA"))[..., 3] > 40
        solid[l["y"]:l["y"] + al.shape[0], l["x"]:l["x"] + al.shape[1]] |= al
    m &= ~ndi.binary_dilation(solid, iterations=4)
    m = ndi.binary_opening(m, iterations=2)
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(m, lab, range(1, n + 1)); m = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 3000])
    holes, nh = ndi.label(ndi.binary_fill_holes(m) & ~m & ~ndi.binary_dilation(solid, iterations=4))     # a dark reflection enclosed by water is water
    if nh:
        hs = ndi.sum(np.ones_like(holes), holes, range(1, nh + 1)); m |= np.isin(holes, [i + 1 for i, v in enumerate(hs) if v < 5000])
    mi = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(2.5))
    mi.save(OUT / "d4w_mask.png")
    ys, xs = np.nonzero(m)
    info = {"water_px": int(m.sum()), "model_sea_px": int(model.sum()), "share_of_model_sea_covered": round(float((m & model).sum() / model.sum()), 3),
            "box": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}
    (OUT / "d4w_mask.json").write_text(json.dumps(info)); print(info)
    return info


def strips():
    info = json.loads((OUT / "d4w_mask.json").read_text()); x0, y0, x1, y1 = info["box"]
    y0 = max(0, y0 - 24)
    out = []; x = x0
    while x < x1:
        out.append((x, y0, min(x1, x + STRIP), y1)); x += STRIP - LAP
        if x1 - x < LAP + 40 and x < x1:
            break
    return out


def look():
    """A piece of the plate's own open water, mirrored: the look, not the layout."""
    f = OUT / "d4w_look.png"
    if f.exists():
        return f
    m = np.asarray(Image.open(OUT / "d4w_mask.png")) > 250
    s = 360; I = np.pad(m.astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    full = I[s:, s:] - I[:-s, s:] - I[s:, :-s] + I[:-s, :-s]
    y, x = np.unravel_index(full.argmax(), full.shape)
    plate().crop((x, y, x + s, y + s)).transpose(Image.FLIP_LEFT_RIGHT).transpose(Image.FLIP_TOP_BOTTOM).save(f)
    return f


def cells(k):
    """The eight guided cells of strip k at plate size, with the block-wide guide."""
    x0, y0, x1, y1 = strips()[k]; w, h = x1 - x0, y1 - y0
    s = plate().crop((x0, y0, x1, y1)); mk = Image.open(OUT / "d4w_mask.png").crop((x0, y0, x1, y1))
    wat = np.asarray(mk, np.float64)[..., None] / 255
    wm = mk.point(lambda v: 255 if v > 200 else 0)
    num = np.asarray(Image.composite(s, Image.new("RGB", s.size), wm).filter(ImageFilter.GaussianBlur(22)), np.float64)
    den = np.asarray(wm.filter(ImageFilter.GaussianBlur(22)), np.float64)[..., None] / 255
    base = num / np.maximum(den, 0.02)
    out = []
    for i in range(N):
        f = WA.guide(i, N, (5120, 2880))[y0:y1, x0:x1, None]
        crest = np.clip(f / 0.55, 0, 1) ** 1.6; trough = np.clip(-f / 0.6, 0, 1) ** 1.3
        sk = base + crest * np.array([24, 25, 22]) - trough * np.array([13, 12, 10])
        out.append(Image.fromarray(np.clip(np.asarray(s, np.float64) * (1 - wat) + sk * wat, 0, 255).astype(np.uint8)))
    return s, mk, out


def paint_one(k):
    import nb3
    tag = f"d4w_{k}"
    if list(OUT.glob(f"{tag}_0.*")):
        return
    if DB.own_spend() > DB.NB_CAP - 0.3:
        print("Nano Banana limit of this track reached"); return
    s, mk, cs = cells(k); cw, ch = round(s.width * SC) // 8 * 8, round(s.height * SC) // 8 * 8
    g = Image.new("RGB", (cw * N, ch))
    for i, c in enumerate(cs):
        g.paste(c.resize((cw, ch), Image.LANCZOS), (i * cw, 0))
    g.save(OUT / f"{tag}_in.png")
    try:
        nb3.call(tag, PROMPT.format(c=N, r=1, n=N), [OUT / f"{tag}_in.png", look()], size=f"{g.width}x{g.height}", thinking="high", cap=1e9)
    except Exception as e:
        print(tag, "FAILED", str(e)[:300])


def paint(jobs=4):
    from concurrent.futures import ThreadPoolExecutor
    look()
    with ThreadPoolExecutor(int(jobs)) as ex:
        list(ex.map(paint_one, range(len(strips()))))


def frames(k):
    x0, y0, x1, y1 = strips()[k]; s = plate().crop((x0, y0, x1, y1)); mk = Image.open(OUT / "d4w_mask.png").crop((x0, y0, x1, y1))
    got = list(OUT.glob(f"d4w_{k}_0.*"))
    if not got:
        return None
    im = Image.open(got[0]).convert("RGB"); cw = im.width / N; fr = []
    sa = np.asarray(s, np.float32); w = np.asarray(mk, np.float32)[..., None] / 255
    for i in range(N):
        c = np.asarray(im.crop((round(i * cw), 0, round((i + 1) * cw), im.height)).resize(s.size, Image.LANCZOS), np.float32)
        # the patch keeps the plate's own low tones: only what is finer than 40 px comes from the frame's mean over the loop
        fr.append(c)
    mean = np.mean(fr, 0)
    low = lambda a: ndi.gaussian_filter(a, (40, 40, 0))
    shift = low(sa) - low(mean)                                    # the loop's mean tone is the plate's tone: no seam, no colour jump
    out = [Image.fromarray(np.clip(sa * (1 - w) + (c + shift) * w, 0, 255).astype(np.uint8)) for c in fr]
    return s, mk, out


def build(fps=2.5):
    aj = SCENE / "anim" / "anim.json"; A = [a for a in json.loads(aj.read_text()) if not a["name"].startswith("water")]
    rep = {}; S = strips()
    for k, (x0, y0, x1, y1) in enumerate(S):
        r = frames(k)
        if r is None:
            rep[k] = "no sheet: this strip stays still"; continue
        s, mk, fr = r
        m = np.asarray(mk, np.float32)
        if k > 0:                                                  # fade in over the lap; the strip before is whole there
            ramp = np.clip(np.arange(m.shape[1]) / LAP, 0, 1); m = m * ramp[None, :]
        wat, still = np.asarray(mk) > 200, np.asarray(mk) < 5
        if wat.sum() < 2000:
            continue
        meas = L.measure(fr, s, still if still.sum() > 500 else ~wat, wat)
        name = f"water_{k}"; d = SCENE / "anim" / name; d.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(fr):
            f.save(d / f"{i:02d}.jpg", quality=88)
        Image.fromarray(m.astype(np.uint8)).save(d / "mask.png", optimize=True)
        A.append({"name": name, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0, "ext": "jpg", "fps": float(fps), "mask": "mask.png", "frames_n": len(fr), "blend": "normal", "fade": True})
        rep[k] = {key: meas.get(key) for key in ("water_pair", "seam_water", "seam_ratio", "still_vs_ref", "shift_vs_ref", "water_lag_curve")}
        print(name, json.dumps(rep[k], default=str))
    aj.write_text(json.dumps(A, indent=1)); (OUT / "d4w_measure.json").write_text(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    a = sys.argv[1:]
    {"mask": mask, "paint": paint, "build": build}[a[0]](*a[1:])
