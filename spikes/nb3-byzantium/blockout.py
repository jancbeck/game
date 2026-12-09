#!/usr/bin/env python3
"""Blockout of the inn corner: a box scene, a true orthographic camera and a z-buffer.

No Blender needed. Writes to page/geo/:
  blockout.png   flat-shaded picture the painter paints over
  ids.png        object id per pixel (grey value = id)
  depth.png      distance along the view axis, 16 bit in R (high) and G (low)
  scene.json     camera, objects (footprint, height range, layer), walk zones

World: metres, origin at the fountain, x east, y north (uphill), z up.
"""
import json, math, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
GEO = HERE / "page" / "geo"
W, H = 2560, 1440
SS = 2                                   # supersampling of the rasteriser
ELEV, YAW = math.radians(38), math.radians(11)
PX_PER_M = 73.0
SX0, SU0 = -21.0, math.sin(ELEV) * -5.5  # left and bottom edge of the frame
CE, SE, CY, SY = math.cos(ELEV), math.sin(ELEV), math.cos(YAW), math.sin(YAW)
DEPTH_NEAR, DEPTH_FAR = -30.0, 60.0      # range of t stored in depth.png

COL = {"ground": (158, 150, 136), "steps": (140, 133, 120), "wall": (205, 187, 154),
       "wall2": (190, 170, 140), "roof": (166, 90, 58), "wood": (122, 90, 60),
       "stone": (170, 162, 148), "water": (79, 127, 143), "cloth": (176, 142, 92),
       "leaf": (92, 112, 70), "dark": (70, 56, 44), "earth": (130, 112, 88)}
LIGHT = np.array([-0.45, -0.55, 0.70]); LIGHT /= np.linalg.norm(LIGHT)
VIEW = np.array([-SY * CE, CY * CE, -SE])   # direction the camera looks along


def project(p):
    """World point -> (px, py, t). t grows away from the camera."""
    x, y, z = p
    sx = x * CY + y * SY
    dh = -x * SY + y * CY
    su = dh * SE + z * CE
    return (sx - SX0) * PX_PER_M, H - (su - SU0) * PX_PER_M, dh * CE - z * SE


OBJECTS = {}   # name -> {id, layer, footprint, z0, z1}
FACES = []     # (id, colour, [points])


def obj(name, layer, footprint, z0, z1):
    OBJECTS[name] = {"id": len(OBJECTS) + 1, "layer": layer,
                     "footprint": [list(p) for p in footprint], "z0": z0, "z1": z1}
    return OBJECTS[name]["id"]


def quad(i, col, pts):
    FACES.append((i, col, [tuple(map(float, p)) for p in pts]))


def box(i, col, x0, x1, y0, y1, z0, z1, top=None):
    quad(i, top or col, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
    quad(i, col, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)])   # south
    quad(i, col, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)])   # east
    quad(i, col, [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)])   # north
    quad(i, col, [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)])   # west


def gable(i, x0, x1, y0, y1, ze, zr, o=0.5):
    """Tiled roof with the ridge along x."""
    ym = (y0 + y1) / 2
    quad(i, "roof", [(x0 - o, y0 - o, ze - 0.15), (x1 + o, y0 - o, ze - 0.15), (x1 + o, ym, zr), (x0 - o, ym, zr)])
    quad(i, "roof", [(x0 - o, y1 + o, ze - 0.15), (x1 + o, y1 + o, ze - 0.15), (x1 + o, ym, zr), (x0 - o, ym, zr)])
    for x in (x0, x1):
        quad(i, "wall", [(x, y0, ze - 0.2), (x, y1, ze - 0.2), (x, ym, zr - 0.2)])


def cyl(i, col, cx, cy, r, z0, z1, n=28, top=None):
    ring = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    quad(i, top or col, [(x, y, z1) for x, y in ring])
    for k in range(n):
        (xa, ya), (xb, yb) = ring[k], ring[(k + 1) % n]
        quad(i, col, [(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)])
    return ring


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ---------------------------------------------------------------- the place
ROAD = (-1.0, 10.0)      # the north road, x range
FLIGHTS = [(8.0, 10.0, 0.0, 1.0), (19.0, 21.0, 1.0, 2.0)]   # y0, y1, z0, z1
STAIR = dict(x_top=-6.0, x_bottom=-1.0, y0=2.6, y1=4.0, rise=3.5)
GALLERY = dict(x0=-13.0, x1=-6.0, y0=2.3, y1=4.0, z=3.5)


def build():
    g = obj("ground", "plate", rect(-40, 40, -20, 40), 0, 0)
    quad(g, "ground", [(-40, -20, 0), (40, -20, 0), (40, 40, 0), (-40, 40, 0)])
    # the land west of the road lies 1 m higher behind the inn (alley level)
    box(g, "earth", -40, ROAD[0], 15.0, 40, 0, 1.0, top="ground")
    # north road: two flights of steps across its width
    for y0, y1, z0, z1 in FLIGHTS:
        n = 5
        for k in range(n):
            ya = y0 + (y1 - y0) * k / n
            box(g, "steps", ROAD[0], ROAD[1], ya, 40, z0, z0 + (z1 - z0) * (k + 1) / n)
    # steps in the passage between shop and inn, up to the alley
    for k in range(5):
        box(g, "steps", -15.5, -13.0, 12.0 + 0.4 * k, 15.0, 0, 0.2 * (k + 1))

    f = obj("fountain", "fountain", [(2.6 * math.cos(a), 2.6 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)], 0, 2.3)
    cyl(f, "stone", 0, 0, 2.5, 0, 0.75)
    cyl(f, "water", 0, 0, 2.15, 0.5, 0.6)
    cyl(f, "stone", 0, 0, 0.35, 0, 1.6)
    cyl(f, "stone", 0, 0, 0.95, 1.5, 1.7)
    cyl(f, "stone", 0, 0, 0.2, 1.7, 2.3)

    inn = obj("inn", "inn", rect(-13, -1, 4, 15), 0, 8.8)
    box(inn, "wall", -13, -1, 4, 15, 0, 6.5)
    gable(inn, -13, -1, 4, 15, 6.5, 8.8)
    quad(inn, "dark", [(-9.6, 3.99, 0), (-8.4, 3.99, 0), (-8.4, 3.99, 2.2), (-9.6, 3.99, 2.2)])      # ground door
    quad(inn, "dark", [(-10.6, 3.99, 3.5), (-9.5, 3.99, 3.5), (-9.5, 3.99, 5.6), (-10.6, 3.99, 5.6)])  # upper door
    # outside stair against the south wall, rising to the west, and the gallery it reaches
    deck = obj("inn_deck", "inn", rect(-13, -1, 2.3, 4), 0, 3.5)
    n = 18
    for k in range(n):
        xa = STAIR["x_bottom"] - (k + 1) * (5.0 / n)
        box(deck, "stone", xa, STAIR["x_bottom"] - k * (5.0 / n), STAIR["y0"], STAIR["y1"], 0, STAIR["rise"] * (k + 1) / n)
    box(deck, "wood", GALLERY["x0"], GALLERY["x1"], GALLERY["y0"] - 0.1, GALLERY["y1"], 3.3, 3.5)
    # what stands between the camera and somebody on the stair or the gallery
    scr = obj("inn_screen", "inn_screen", rect(-13, -1, 2.2, 2.6), 0, 4.5)
    for k in range(n):                                   # stair parapet, stepped
        xa = STAIR["x_bottom"] - (k + 1) * (5.0 / n)
        zt = STAIR["rise"] * (k + 1) / n
        box(scr, "stone", xa, STAIR["x_bottom"] - k * (5.0 / n), 2.38, 2.6, 0, zt + 0.95)
    for x in (-13.0, -10.7, -8.35, -6.0):                # gallery posts
        box(scr, "wood", x - 0.11, x + 0.11, 2.2, 2.42, 0, 4.5)
    box(scr, "wood", -13, -6, 2.26, 2.36, 4.35, 4.5)     # hand rail
    box(scr, "wood", -13, -6, 2.28, 2.34, 3.5, 3.6)      # bottom rail
    for x in np.arange(-12.7, -6.05, 0.3):               # balusters
        box(scr, "wood", x - 0.035, x + 0.035, 2.28, 2.34, 3.6, 4.35)

    shop = obj("shop", "shop", rect(-30, -15.5, 1, 13), 0, 8.0)
    box(shop, "wall2", -30, -15.5, 1, 13, 0, 6.0)
    gable(shop, -30, -15.5, 1, 13, 6.0, 8.0)
    quad(shop, "dark", [(-21.5, 0.99, 0), (-17.2, 0.99, 0), (-17.2, 0.99, 2.5), (-21.5, 0.99, 2.5)])   # open shop front
    aw = obj("awning", "awning", rect(-22.2, -16.6, -1.0, 1.0), 0, 2.9)
    quad(aw, "cloth", [(-22.2, 1.0, 2.9), (-16.6, 1.0, 2.9), (-16.6, -1.0, 2.3), (-22.2, -1.0, 2.3)])
    for x in (-22.0, -16.8):
        box(aw, "wood", x - 0.06, x + 0.06, -1.0, -0.88, 0, 2.3)

    po = obj("post_office", "post_office", rect(ROAD[1], 26, 3, 19), 0, 9.0)
    box(po, "wall", ROAD[1], 26, 3, 19, 0, 7.0)
    gable(po, ROAD[1], 26, 3, 19, 7.0, 9.2)

    res = obj("tenement", "plate", rect(-30, ROAD[0], 18, 32), 1, 10.5)
    box(res, "wall2", -30, ROAD[0], 18, 32, 1, 8.5)
    gable(res, -30, ROAD[0], 18, 32, 8.5, 10.5)

    tree = obj("tree", "tree", [(6.4 + 0.9 * math.cos(a), -1.4 + 0.9 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], 0, 6.0)
    cyl(tree, "stone", 6.4, -1.4, 0.9, 0, 0.45, top="earth")
    cyl(tree, "wood", 6.4, -1.4, 0.18, 0.45, 3.2, n=10)
    for dx, dy, dz, r in ((0, 0, 4.4, 1.7), (-0.9, 0.3, 3.9, 1.1), (0.9, -0.2, 4.0, 1.2), (0.2, 0.6, 5.2, 1.1)):
        for k in range(6):                               # a crown of stacked discs
            a = (k + 0.5) / 6
            rr = r * math.sin(math.pi * a)
            cyl(tree, "leaf", 6.4 + dx, -1.4 + dy, rr, dz - r + 2 * r * k / 6, dz - r + 2 * r * (k + 1) / 6, n=14)

    obj("tree_crown", "tree", [(6.4 + 2.0 * math.cos(a), -1.3 + 2.0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], 2.5, 6.4)

    cart = obj("cart", "cart", rect(-12.6, -10.4, -2.6, -1.4), 0, 1.3)
    box(cart, "wood", -12.6, -10.4, -2.6, -1.4, 0.45, 1.0)
    for x in (-12.2, -10.8):
        for y in (-2.68, -1.32):
            box(cart, "dark", x - 0.42, x + 0.42, y - 0.04, y + 0.04, 0, 0.84)
    jars = obj("jars", "jars", rect(9.0, 10.0, -0.5, 2.9), 0, 1.0)
    for k in range(5):
        cyl(jars, "roof", 9.5, -0.2 + 0.65 * k, 0.28, 0, 0.9, n=10)


def zones():
    """Where a figure can stand: convex rectangles in plan, a height at two ends, links."""
    s = STAIR
    return {
        "square":   {"rect": [-15.0, 9.0, -5.5, 2.2], "z": 0.0,
                     "blocks": [{"circle": [0, 0, 3.0], "of": "fountain"}, {"circle": [6.4, -1.4, 1.3], "of": "tree"},
                                {"rect": [-12.9, -10.1, -2.9, -1.1], "of": "cart"}]},
        "shopfront": {"rect": [-21.0, -15.0, -5.5, 0.8], "z": 0.0, "blocks": []},
        "under_gallery": {"rect": [-12.8, -6.2, 2.5, 3.9], "z": 0.0, "blocks": []},
        "stair":    {"rect": [s["x_top"], s["x_bottom"], 2.75, 3.9], "ramp": ["x", s["x_bottom"], 0.0, s["x_top"], s["rise"]]},
        "stair_foot": {"rect": [-1.0, 0.6, 2.2, 3.9], "z": 0.0, "blocks": []},
        "gallery":  {"rect": [-12.8, -6.0, 2.55, 3.9], "z": 3.5, "blocks": []},
        "road0":    {"rect": [-0.8, 9.0, 2.2, 8.0], "z": 0.0, "blocks": []},
        "flight_a": {"rect": [-0.8, 9.8, 8.0, 10.0], "ramp": ["y", 8.0, 0.0, 10.0, 1.0]},
        "terrace1": {"rect": [-0.8, 9.8, 10.0, 19.0], "z": 1.0, "blocks": []},
        "flight_b": {"rect": [-0.8, 9.8, 19.0, 21.0], "ramp": ["y", 19.0, 1.0, 21.0, 2.0]},
        "terrace2": {"rect": [-0.8, 9.8, 21.0, 23.5], "z": 2.0, "blocks": []},
        "alley":    {"rect": [-15.3, -0.8, 15.6, 17.6], "z": 1.0, "blocks": []},
        "passage_top": {"rect": [-15.2, -13.3, 14.0, 15.6], "z": 1.0, "blocks": []},
        "passage_steps": {"rect": [-15.2, -13.3, 12.0, 14.0], "ramp": ["y", 12.0, 0.0, 14.0, 1.0]},
        "passage":  {"rect": [-15.2, -13.3, 2.2, 12.0], "z": 0.0, "blocks": []},
    }


LINKS = [("square", "shopfront"), ("square", "under_gallery"), ("square", "stair_foot"),
         ("square", "road0"), ("square", "passage"), ("stair_foot", "stair"), ("stair_foot", "road0"),
         ("stair", "gallery"), ("road0", "flight_a"), ("flight_a", "terrace1"),
         ("terrace1", "flight_b"), ("flight_b", "terrace2"), ("terrace1", "alley"),
         ("alley", "passage_top"), ("passage_top", "passage_steps"), ("passage_steps", "passage"),
         ("shopfront", "passage")]


def layer_depth(layer):
    """Depth of one layer's proxy objects alone, at frame size; inf where the proxy is not."""
    if not OBJECTS:
        build()
    keep = {o["id"] for o in OBJECTS.values() if o["layer"] == layer}
    return render(keep)[2][::SS, ::SS]


def render(only=None, light=None, amb=0.58, dif=0.42):
    w, h = W * SS, H * SS
    zbuf = np.full((h, w), np.inf, np.float32)
    ids = np.zeros((h, w), np.uint8)
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:] = (120, 130, 140)
    for i, col, pts in FACES:
        if only is not None and i not in only:
            continue
        pr = np.array([project(p) for p in pts])
        px, py, t = pr[:, 0] * SS, pr[:, 1] * SS, pr[:, 2]
        x0, x1 = int(max(0, math.floor(px.min()))), int(min(w, math.ceil(px.max()) + 1))
        y0, y1 = int(max(0, math.floor(py.min()))), int(min(h, math.ceil(py.max()) + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        m = Image.new("1", (x1 - x0, y1 - y0))
        ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in zip(px, py)], fill=1)
        m = np.array(m, bool)
        if not m.any():
            continue
        a = np.c_[px, py, np.ones(len(px))]
        coef = np.linalg.lstsq(a, t, rcond=None)[0]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        tt = (coef[0] * xx + coef[1] * yy + coef[2]).astype(np.float32)
        sub = zbuf[y0:y1, x0:x1]
        win = m & (tt < sub - 1e-4)
        if not win.any():
            continue
        p3 = np.array(pts)
        nrm = np.cross(p3[1] - p3[0], p3[2] - p3[0])
        nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
        if nrm @ VIEW > 0:
            nrm = -nrm
        shade = amb + dif * max(0.0, float(nrm @ (LIGHT if light is None else light)))
        sub[win] = tt[win]
        ids[y0:y1, x0:x1][win] = i
        rgb[y0:y1, x0:x1][win] = np.clip(np.array(COL[col]) * shade, 0, 255).astype(np.uint8)
    return rgb, ids, zbuf


# where the sun stands, seen from the scene: compass angle (0 = east, 90 = north) and height.
# "afternoon" is fitted to the shadows the painter drew in the afternoon relight (sunfit.py).
# "early" is a second, free choice (a low sun in the south-east) to test a day cycle.
SUNS = {"afternoon": {"az_from_deg": 245.0, "elev_deg": 45.0}, "early": {"az_from_deg": 310.0, "elev_deg": 32.0}}
SUN_RES = 24.0                                                      # texels per metre of the sun's depth map


def sun_dir(name):
    az, el = math.radians(SUNS[name]["az_from_deg"]), math.radians(SUNS[name]["elev_deg"])
    return np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)])


def sun_map(name):
    """Depth of the scene seen from the sun (a parallel projection), for shadow tests.
    Returns the map and what is needed to look a world point up in it."""
    L = sun_dir(name)
    f = -L
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    box = np.array([[x, y, z] for x in (-36, 30) for y in (-22, 44) for z in (0, 12)])
    r0, r1, u0, u1 = (box @ r).min(), (box @ r).max(), (box @ u).min(), (box @ u).max()
    w, h = int((r1 - r0) * SUN_RES) + 1, int((u1 - u0) * SUN_RES) + 1
    zb = np.full((h, w), np.inf, np.float32)
    for i, col, pts in FACES:
        P = np.array(pts)
        px, py, t = (P @ r - r0) * SUN_RES, (P @ u - u0) * SUN_RES, P @ f
        x0, x1 = int(max(0, math.floor(px.min()))), int(min(w, math.ceil(px.max()) + 1))
        y0, y1 = int(max(0, math.floor(py.min()))), int(min(h, math.ceil(py.max()) + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        m = Image.new("1", (x1 - x0, y1 - y0))
        ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in zip(px, py)], fill=1, outline=1)
        m = np.array(m, bool)
        coef = np.linalg.lstsq(np.c_[px, py, np.ones(len(px))], t, rcond=None)[0]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        tt = (coef[0] * xx + coef[1] * yy + coef[2]).astype(np.float32)
        sub = zb[y0:y1, x0:x1]
        win = m & (tt < sub)
        sub[win] = tt[win]
    return zb, {"L": L.tolist(), "r": r.tolist(), "u": u.tolist(), "f": f.tolist(), "r0": float(r0),
                "u0": float(u0), "res": SUN_RES, "w": w, "h": h, "near": -60.0, "far": 60.0}


def world_of(zbuf):
    """World position of every frame pixel from the camera's depth buffer."""
    py, px = np.mgrid[0:H, 0:W].astype(np.float32)
    sx, su = px / PX_PER_M + SX0, (H - py) / PX_PER_M + SU0
    dh = su * SE + zbuf * CE
    z = su * CE - zbuf * SE
    return np.dstack([sx * CY - dh * SY, sx * SY + dh * CY, z])


def sun_lit(zbuf, zb, s, bias=0.15):
    Pw = world_of(zbuf)
    lx = np.clip(((Pw @ np.array(s["r"])) - s["r0"]) * s["res"], 0, s["w"] - 1).astype(int)
    ly = np.clip(((Pw @ np.array(s["u"])) - s["u0"]) * s["res"], 0, s["h"] - 1).astype(int)
    return zb[ly, lx] >= (Pw @ np.array(s["f"])) - bias


def suns(zcam):
    """For every sun: its depth map for the page, a lit mask, and a sunlit blockout picture
    that shows the painter where the shadows fall."""
    out = {}
    for name in SUNS:
        zb, s = sun_map(name)
        v = (np.clip((np.where(np.isfinite(zb), zb, s["far"]) - s["near"]) / (s["far"] - s["near"]), 0, 1) * 65535).astype(np.uint16)
        Image.fromarray(np.dstack([v >> 8, v & 255, np.zeros_like(v)]).astype(np.uint8)).save(GEO / f"sunmap_{name}.png", optimize=True)
        lit = sun_lit(zcam, zb, s)
        Image.fromarray((lit * 255).astype(np.uint8)).save(GEO / f"lit_{name}.png")
        L = np.array(s["L"])
        a = np.asarray(Image.fromarray(render(light=L, amb=0.42, dif=0.0)[0]).resize((W, H), Image.LANCZOS), np.float32)
        b = np.asarray(Image.fromarray(render(light=L, amb=0.50, dif=0.62)[0]).resize((W, H), Image.LANCZOS), np.float32)
        m = np.asarray(Image.fromarray((lit * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
        g = a * (1 - m) * np.array([0.86, 0.92, 1.08]) + b * m * np.array([1.06, 1.0, 0.9])
        Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).save(GEO / f"blockout_{name}.png")
        s["map"] = f"geo/sunmap_{name}.png"
        out[name] = s
    return out


def faces_json():
    """Every face of the box model as [layer name, [[x, y, z], ...]], so that the page can lay
    shadows for any sun by itself. The ground plane and its steps are layer "plate"."""
    lay = {o["id"]: o["layer"] for o in OBJECTS.values()}
    return [[lay[i], [[round(c, 3) for c in p] for p in pts]] for i, _, pts in FACES]


def main():
    GEO.mkdir(parents=True, exist_ok=True)
    build()
    # the same boxes with no direction of light at all: the base for a painting without cast shadows
    Image.fromarray(render(amb=0.9, dif=0.0)[0]).resize((W, H), Image.LANCZOS).save(GEO / "blockout_flat.png")
    rgb, ids, zbuf = render()
    Image.fromarray(rgb).resize((W, H), Image.LANCZOS).save(GEO / "blockout.png")
    ids1 = ids[::SS, ::SS]
    Image.fromarray(ids1).save(GEO / "ids.png")
    t = np.clip((zbuf[::SS, ::SS] - DEPTH_NEAR) / (DEPTH_FAR - DEPTH_NEAR), 0, 1)
    v = (t * 65535).astype(np.uint16)
    Image.fromarray(np.dstack([v >> 8, v & 255, np.zeros_like(v)]).astype(np.uint8)).save(GEO / "depth.png")
    scene = {"size": [W, H], "camera": {"elev_deg": 38, "yaw_deg": 11, "px_per_m": PX_PER_M,
                                        "sx0": SX0, "su0": SU0, "depth_near": DEPTH_NEAR, "depth_far": DEPTH_FAR},
             "objects": OBJECTS, "zones": zones(), "links": LINKS, "suns": suns(zbuf[::SS, ::SS]),
             "faces": faces_json()}
    (GEO / "scene.json").write_text(json.dumps(scene, indent=1))
    # a view with every object in its own colour, for looking at
    pal = np.array([[0, 0, 0]] + [[(37 * k) % 200 + 55, (91 * k) % 200 + 55, (53 * k) % 200 + 55] for k in range(1, 40)], np.uint8)
    Image.fromarray(pal[ids1]).save(GEO / "ids_view.png")
    print("objects:", {k: v["id"] for k, v in OBJECTS.items()}, "faces:", len(FACES))


if __name__ == "__main__":
    main()
