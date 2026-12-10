#!/usr/bin/env python3
"""The wide world: the inn corner plus a quay to the east, 5120 x 1440 px, one camera.

    wide.py geo       box model, depth, scene.json, blockout pictures  -> page/scenes/wide/geo
    wide.py paint     the three seam tests for the right screen         -> out/wide_*
    wide.py plate M   assemble the plate from method M (a, b or c)      -> page/scenes/wide/img
    wide.py split     layer split of the right screen                   -> out/wide_dec_*
    wide.py layers    mattes, depths, layers.json                       -> page/scenes/wide/layers

The left screen (px 0..2560) is the inn corner and is never repainted: out/flat_a_0.jpg.
Everything is shadowless; the page lays shadows itself."""
import json, math, pathlib, sys, threading
import numpy as np
from PIL import Image
import blockout as B

HERE = pathlib.Path(__file__).resolve().parent
OUT, P = HERE / "out", HERE / "prompts"
ROOT = HERE / "page" / "scenes" / "wide"
GEO = ROOT / "geo"
W, H, HALF = 5120, 1440, 2560
B.W, B.GEO = W, GEO
LEFT = OUT / "flat_a_0.jpg"

QUAY_X = 36.0          # the quay's edge; east of it is water
WATER_Z = -1.2
BOLLARDS = [(35.3, 3.2), (35.3, 7.6), (35.3, 12.0)]
BEACON = (33.6, 5.0)
CRATES = (29.0, 30.8, 8.2, 9.8)
SHED = (28.0, 35.0, 15.0, 27.0)
BOAT = (37.0, 39.6, 4.0, 11.0)


def build():
    B.OBJECTS.clear(); B.FACES.clear()
    B.build()
    g = B.OBJECTS["ground"]["id"]
    # the ground plane ends at the quay's edge
    i, col, pts = B.FACES[0]
    assert i == g and len(pts) == 4
    B.FACES[0] = (g, col, [(-40.0, -20.0, 0.0), (QUAY_X, -20.0, 0.0), (QUAY_X, 60.0, 0.0), (-40.0, 60.0, 0.0)])
    B.quad(g, "water", [(QUAY_X, -30, WATER_Z), (80, -30, WATER_Z), (80, 70, WATER_Z), (QUAY_X, 70, WATER_Z)])
    B.quad(g, "stone", [(QUAY_X, -30, WATER_Z), (QUAY_X, 70, WATER_Z), (QUAY_X, 70, 0), (QUAY_X, -30, 0)])   # quay wall
    B.box(g, "stone", QUAY_X - 0.5, QUAY_X, -30, 70, 0, 0.02)                                              # coping stones

    x0, x1, y0, y1 = SHED
    s = B.obj("shed", "shed", B.rect(x0, x1, y0, y1), 0, 6.6)
    B.box(s, "wall2", x0, x1, y0, y1, 0, 4.6)
    B.gable(s, x0, x1, y0, y1, 4.6, 6.6)
    B.quad(s, "dark", [(30.2, y0 - 0.01, 0), (32.8, y0 - 0.01, 0), (32.8, y0 - 0.01, 2.8), (30.2, y0 - 0.01, 2.8)])

    be = B.obj("beacon", "beacon", [(BEACON[0] + 0.8 * math.cos(a), BEACON[1] + 0.8 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], 0, 2.1)
    B.cyl(be, "stone", *BEACON, 0.75, 0, 0.35, n=16)
    B.cyl(be, "stone", *BEACON, 0.45, 0.35, 1.35, n=14)
    B.cyl(be, "dark", *BEACON, 0.55, 1.35, 1.95, n=14)

    cx0, cx1, cy0, cy1 = CRATES
    cr = B.obj("crates", "crates", B.rect(cx0, cx1, cy0, cy1), 0, 1.5)
    B.box(cr, "wood", cx0, cx0 + 0.9, cy0, cy0 + 0.9, 0, 0.8)
    B.box(cr, "wood", cx0 + 0.95, cx1, cy0 + 0.1, cy0 + 0.9, 0, 0.7)
    B.box(cr, "wood", cx0 + 0.3, cx0 + 1.2, cy0 + 0.95, cy1, 0, 0.9)
    B.box(cr, "wood", cx0 + 0.15, cx0 + 0.8, cy0 + 0.1, cy0 + 0.75, 0.8, 1.4)

    bo = B.obj("bollards", "bollards", B.rect(35.05, 35.55, BOLLARDS[0][1] - 0.25, BOLLARDS[-1][1] + 0.25), 0, 0.75)
    for bx, by in BOLLARDS:
        B.cyl(bo, "stone", bx, by, 0.2, 0, 0.7, n=10)

    bx0, bx1, by0, by1 = BOAT
    bt = B.obj("boat", "boat", B.rect(bx0, bx1, by0, by1), WATER_Z, 5.5)
    B.box(bt, "wood", bx0, bx1, by0 + 0.8, by1 - 0.6, WATER_Z, -0.35, top="dark")
    B.box(bt, "wood", bx0 + 0.5, bx1 - 0.5, by0, by0 + 0.8, WATER_Z, -0.25)
    B.box(bt, "wood", bx0 + 0.4, bx1 - 0.4, by1 - 0.6, by1, WATER_Z, -0.25)
    B.cyl(bt, "wood", (bx0 + bx1) / 2, (by0 + by1) / 2 + 0.5, 0.09, -0.6, 5.5, n=8)
    B.box(bt, "cloth", (bx0 + bx1) / 2 - 0.12, (bx0 + bx1) / 2 + 0.12, by0 + 1.2, by1 - 1.0, 3.6, 3.95)   # furled sail on its yard


def zones():
    z = B.zones()
    z["square"]["blocks"] = z["square"]["blocks"]
    z["quay_south"] = {"rect": [9.0, 35.3, -5.5, 2.6], "z": 0.0,
                       "blocks": [{"rect": [9.0, 10.0, -0.5, 2.9], "of": "jars"}]}
    z["quay"] = {"rect": [26.6, 35.3, 2.6, 14.4], "z": 0.0,
                 "blocks": [{"circle": [BEACON[0], BEACON[1], 1.05], "of": "beacon"},
                            {"rect": [CRATES[0] - 0.2, CRATES[1] + 0.2, CRATES[2] - 0.2, CRATES[3] + 0.2], "of": "crates"}]
                 + [{"circle": [bx, by, 0.45], "of": "bollards"} for bx, by in BOLLARDS]}
    return z


LINKS = B.LINKS + [("square", "quay_south"), ("quay_south", "quay")]


def depth_png(zbuf, f):
    t = np.clip((np.where(np.isfinite(zbuf), zbuf, B.DEPTH_FAR) - B.DEPTH_NEAR) / (B.DEPTH_FAR - B.DEPTH_NEAR), 0, 1)
    v = (t * 65535).astype(np.uint16)
    Image.fromarray(np.dstack([v >> 8, v & 255, np.zeros_like(v)]).astype(np.uint8)).save(f, optimize=True)


def geo():
    GEO.mkdir(parents=True, exist_ok=True)
    build()
    Image.fromarray(B.render(amb=0.9, dif=0.0)[0]).resize((W, H), Image.LANCZOS).save(GEO / "blockout_flat.png")
    rgb, ids, zbuf = B.render()
    Image.fromarray(rgb).resize((W, H), Image.LANCZOS).save(GEO / "blockout.png")
    ids1 = ids[::B.SS, ::B.SS]
    Image.fromarray(ids1).save(GEO / "ids.png")
    depth_png(zbuf[::B.SS, ::B.SS], GEO / "depth.png")
    scene = {"size": [W, H], "camera": {"elev_deg": 38, "yaw_deg": 11, "px_per_m": B.PX_PER_M, "sx0": B.SX0, "su0": B.SU0,
                                        "depth_near": B.DEPTH_NEAR, "depth_far": B.DEPTH_FAR},
             "objects": B.OBJECTS, "zones": zones(), "links": LINKS, "suns": {}, "faces": B.faces_json(),
             "water": {"x0": QUAY_X, "z": WATER_Z}}
    (GEO / "scene.json").write_text(json.dumps(scene, indent=1))
    pal = np.array([[0, 0, 0]] + [[(37 * k) % 200 + 55, (91 * k) % 200 + 55, (53 * k) % 200 + 55] for k in range(1, 60)], np.uint8)
    Image.fromarray(pal[ids1]).save(GEO / "ids_view.png")
    # sanity: the left half of the new depth must equal the root scene's depth wherever the new things do not reach
    old = np.asarray(Image.open(HERE / "page" / "geo" / "depth.png"))[..., :2].astype(int)
    new = np.asarray(Image.open(GEO / "depth.png"))[:, :HALF, :2].astype(int)
    d = np.abs((old[..., 0] * 256 + old[..., 1]) - (new[..., 0] * 256 + new[..., 1]))
    print("objects:", list(B.OBJECTS), "faces:", len(B.FACES), "| left-half depth differs on", int((d > 8).sum()), "px")


# ------------------------------------------------------------------------------- painting
SZ = "2560x1440"


def crop(im, x0, w=HALF):
    return im.crop((x0, 0, x0 + w, H))


def run(name, prompt, images, **kw):
    import nb3
    try:
        nb3.call(name, prompt, images, thinking="high", **kw)
    except Exception as e:
        print(name, "FAILED", str(e)[:300])


def first(stem):
    return next(p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".jpg", ".png"))


def paint(which="abc"):
    blk = Image.open(GEO / "blockout_flat.png").convert("RGB")
    left = Image.open(LEFT).convert("RGB")
    desc = (P / "wide_scene.txt").read_text()
    jobs = []
    if "a" in which:        # (a) the right screen alone over its blockout, the left plate as a style reference
        f = OUT / "wide_in_a.png"; crop(blk, HALF).save(f)
        jobs.append(("wide_a", (P / "wide_a.txt").read_text().replace("SCENE", desc), [f, LEFT], dict(size=SZ)))
    if "b" in which:        # (b) a frame shifted left by 640 px: its left quarter is paint that exists already
        fr = crop(blk, HALF - 640); fr.paste(left.crop((HALF - 640, 0, HALF, H)), (0, 0))
        f = OUT / "wide_in_b1.png"; fr.save(f)
        jobs.append(("wide_b1", (P / "wide_b.txt").read_text().replace("SCENE", desc).replace("KEEP", "left quarter"), [f, LEFT], dict(size=SZ)))
    if "c" in which:        # (c) the whole world in one call, the left half filled in
        fr = blk.copy(); fr.paste(left, (0, 0))
        f = OUT / "wide_in_c.png"; fr.save(f)
        jobs.append(("wide_c", (P / "wide_c.txt").read_text().replace("SCENE", desc), [f], dict(size="5120x1440")))
    ts = [threading.Thread(target=run, args=j[:3], kwargs=j[3]) for j in jobs]
    [t.start() for t in ts]; [t.join() for t in ts]


def paint_b2():
    """Second step of (b): the last 640 px on the right, with the first step's paint as the kept part."""
    blk = Image.open(GEO / "blockout_flat.png").convert("RGB")
    b1 = Image.open(first("wide_b1")).convert("RGB").resize((HALF, H), Image.LANCZOS)
    fr = crop(blk, HALF); fr.paste(b1.crop((640, 0, HALF, H)), (0, 0))
    f = OUT / "wide_in_b2.png"; fr.save(f)
    desc = (P / "wide_scene.txt").read_text()
    run("wide_b2", (P / "wide_b.txt").read_text().replace("SCENE", desc).replace("KEEP", "left three quarters"), [f, LEFT], size=SZ)


# ---- method t ("trust"): like b, but an object that the edge of the painted area cuts is not kept.
# The painter drew it without seeing its whole shape, so its painted part is unreliable: in the
# frame it is shown as blockout again, and the new call paints the whole object.
CANVAS, KNOWN = OUT / "wide_canvas.png", OUT / "wide_known.png"
LAYER_OF = {"post_office": "post_office"}       # object -> old matte in page/layers, where one exists


def grow(m, r):
    from PIL import ImageFilter
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))) > 0


def cut_mask(known):
    """Pixels of the known area that belong to objects straddling the known border."""
    ids = np.asarray(Image.open(GEO / "ids.png"))
    objs = json.loads((GEO / "scene.json").read_text())["objects"]
    old = json.loads((HERE / "page" / "layers" / "layers.json").read_text())["layers"]
    out = np.zeros_like(known); names = []
    for name, o in objs.items():
        if name == "ground":
            continue
        m = ids == o["id"]
        if not ((m & known).any() and (m & ~known).any()):
            continue
        names.append(name)
        L = next((l for l in old if l["name"] == LAYER_OF.get(name)), None)
        if L:                                    # its painted outline is known: blockout shape or paint, grown a little
            a = np.zeros_like(known)
            a[L["y"]:L["y"] + L["h"], L["x"]:L["x"] + L["w"]] = np.asarray(Image.open(HERE / "page" / L["file"]))[..., 3] > 30
            out |= grow(m | a, 12)
        else:                                    # no matte yet: the blockout shape, grown generously
            out |= grow(m, 48)
    return out & known, names


def t_start():
    c = np.asarray(Image.open(GEO / "blockout_flat.png").convert("RGB")).copy()
    c[:, :HALF] = np.asarray(Image.open(LEFT).convert("RGB"))
    Image.fromarray(c).save(CANVAS)
    k = np.zeros((H, W), bool); k[:, :HALF] = True
    Image.fromarray((k * 255).astype(np.uint8)).save(KNOWN)


EDGE = 16       # the outermost pixels of a generated frame are not trusted (the model leaves a light line there)


def t_step(n, x0, reuse=""):
    """Paint the frame that starts at px x0. n is the step's number (names the call).
    With reuse, an existing result of that call is taken and no call is made."""
    x0 = int(x0)
    blk = np.asarray(Image.open(GEO / "blockout_flat.png").convert("RGB"))
    c = np.asarray(Image.open(CANVAS).convert("RGB")).copy()
    known = np.asarray(Image.open(KNOWN)) > 0
    cut, names = cut_mask(known)
    show = known & ~cut
    fr = np.where(show[..., None], c, blk)[:, x0:x0 + HALF]
    f = OUT / f"wide_in_t{n}.png"; Image.fromarray(fr).save(f)
    print("step", n, "frame", x0, "objects painted anew:", names)
    if not (reuse and list(OUT.glob(f"wide_t{n}_0.*"))):
        run(f"wide_t{n}", (P / "wide_t.txt").read_text().replace("SCENE", (P / "wide_scene.txt").read_text()), [f, LEFT], size=SZ)
    r = np.asarray(Image.open(first(f"wide_t{n}")).convert("RGB").resize((HALF, H), Image.LANCZOS), np.float32)
    # new paint goes where nothing trusted was shown; a soft edge of 8 px inside the untrusted side
    from PIL import ImageFilter
    w = np.asarray(Image.fromarray(((~show) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), np.float32)[:, x0:x0 + HALF, None] / 255
    w = np.where(show[:, x0:x0 + HALF, None], np.minimum(w, 0.0), w)          # trusted pixels are never touched
    keep_err = np.abs(r - c[:, x0:x0 + HALF])[show[:, x0:x0 + HALF]].mean() if show[:, x0:x0 + HALF].any() else 0
    c[:, x0:x0 + HALF] = np.clip(c[:, x0:x0 + HALF] * (1 - w) + r * w, 0, 255).astype(np.uint8)
    known[:, x0:x0 + HALF - (EDGE if x0 + HALF < W else 0)] = True
    Image.fromarray(c).save(CANVAS); Image.fromarray((known * 255).astype(np.uint8)).save(KNOWN)
    Image.fromarray((cut * 255).astype(np.uint8)).save(OUT / f"wide_cut_t{n}.png")
    print(f"kept part repainted by the model: mean abs diff {keep_err:.2f} of 255")


def fade(a, b, x0, x1):
    """a left of x0, b right of x1, a linear cross-fade between."""
    w = np.clip((np.arange(a.shape[1]) - x0) / max(1, x1 - x0), 0, 1)[None, :, None]
    return a * (1 - w) + b * w


def right_half(method):
    """The right screen (2560 x 1440, float) as method a, b or c painted it, and the left plate."""
    left = np.asarray(Image.open(LEFT).convert("RGB"), np.float32)
    if method == "a":
        r = np.asarray(Image.open(first("wide_a")).convert("RGB").resize((HALF, H), Image.LANCZOS), np.float32)
        return left, r, None
    if method == "c":
        c = np.asarray(Image.open(first("wide_c")).convert("RGB").resize((W, H), Image.LANCZOS), np.float32)
        return left, c[:, HALF:], c[:, :HALF]
    b1 = np.asarray(Image.open(first("wide_b1")).convert("RGB").resize((HALF, H), Image.LANCZOS), np.float32)
    b2 = np.asarray(Image.open(first("wide_b2")).convert("RGB").resize((HALF, H), Image.LANCZOS), np.float32)
    r = np.zeros((H, HALF, 3), np.float32)
    r[:, :1920] = b1[:, 640:]
    r[:, 1920 - 256:] = fade(b1[:, 640 + 1920 - 256:], b2[:, 1920 - 256:], 0, 256)   # b1 fades into b2 over its last 256 px
    return left, r, b1[:, :640]


def plate(method="b"):
    if method == "t":
        (ROOT / "img").mkdir(parents=True, exist_ok=True)
        Image.open(CANVAS).convert("RGB").save(ROOT / "img" / "plate_flat.jpg", quality=92)
        return print("plate from method t")
    left, r, redo = right_half(method)
    full = np.concatenate([left, r], 1)
    if redo is not None and method == "b":
        # the model repainted the kept strip a little; the real left plate stays, and the new paint
        # fades in over the last 96 px before the old frame edge so that no step is left at the join
        b1 = np.asarray(Image.open(first("wide_b1")).convert("RGB").resize((HALF, H), Image.LANCZOS), np.float32)
        full[:, HALF - 640:HALF] = fade(left[:, HALF - 640:], b1[:, :640], 640 - 96, 640)
    (ROOT / "img").mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(full, 0, 255).astype(np.uint8)).save(ROOT / "img" / "plate_flat.jpg", quality=92)
    Image.fromarray(np.clip(full, 0, 255).astype(np.uint8)).save(OUT / f"wide_plate_{method}.png")
    print("plate from method", method)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "geo": geo()
    elif cmd == "paint": paint(*sys.argv[2:])
    elif cmd == "b2": paint_b2()
    elif cmd == "plate": plate(*sys.argv[2:])
    elif cmd == "t_start": t_start()
    elif cmd == "t_step": t_step(*sys.argv[2:])
    elif cmd == "c2":      # the one retry of method c at the largest size of this shape the API may take
        blk = Image.open(GEO / "blockout_flat.png").convert("RGB"); blk.paste(Image.open(LEFT).convert("RGB"), (0, 0))
        f = OUT / "wide_in_c2.png"; blk.resize((4096, 1152), Image.LANCZOS).save(f)
        run("wide_c", (P / "wide_c.txt").read_text().replace("SCENE", (P / "wide_scene.txt").read_text()), [f], size="4096x1152")
    else:
        import wide_layers
        getattr(wide_layers, cmd)(*sys.argv[2:])
