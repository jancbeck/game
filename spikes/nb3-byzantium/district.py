#!/usr/bin/env python3
"""The harbour district from ONE box model (harbour_plan.py). Everything is cut from it.

    district.py model            build, check the ground rules, print the numbers          -> out/d2_model.json
    district.py overview         box render of the whole district, one frame               -> out/d2_over_*.png
    district.py paint_over M     paint it (M = nb3 or gpt)                                  -> out/d2_overview_<M>.*
    district.py fit              how well each painted overview follows the model         -> out/d2_fit.json
    district.py block            box render, ids, depth of the 2 x 2 block of screens      -> out/d2_block_*.png
    district.py screen I J       paint frame I, J of the block (0 0, 1 0, 0 1, 1 1)        -> out/d2_canvas.png
    district.py split            layer mattes, one call per window                        -> out/d2_dec_*
    district.py scene            page/scenes/district (plate, depth, scene.json, layers)
    district.py check            joins, layer fit                                         -> out/d2_check.json
    district.py evidence         pictures and show.json                                   -> evidence/district2

Same camera as the game everywhere: orthographic, 38 degrees down, turned 11 degrees."""
import json, math, pathlib, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import blockout as B
import harbour_plan as PL

HERE = pathlib.Path(__file__).resolve().parent
OUT, PR = HERE / "out", HERE / "prompts"
ROOT = HERE / "page" / "scenes" / "district"
EV = HERE / "evidence" / "district2"
PPM = 73.0
SCREEN = (2560, 1440)
BLOCK = dict(sx0=-26.0, su0=-25.5, w=5120, h=2880)          # 2 x 2 screens: square, inn, post office, quay, pier
NEAR, FAR = -70.0, 70.0
B.COL.update({"quaywall": (96, 98, 92), "rock": (150, 140, 124), "roof2": (150, 84, 60), "pave": (166, 158, 144), "sea": (70, 118, 136), "plaster": (214, 190, 150),
              "brick": (168, 106, 80), "hull": (110, 82, 58), "sail": (196, 180, 150), "cypress": (66, 92, 62), "earth2": (120, 106, 86)})
CE, SE, CY, SY = B.CE, B.SE, B.CY, B.SY
DESC = {}            # object name -> words for the painter


# ------------------------------------------------------------------------------ shapes
def rot_pts(pts, cx, cy, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) + tuple(r) for x, y, *r in pts]


def rquad(i, col, pts, cx, cy, deg):
    B.quad(i, col, rot_pts(pts, cx, cy, deg) if deg else pts)


def rbox(i, col, x0, x1, y0, y1, z0, z1, deg=0, c=None, top=None):
    cx, cy = c or ((x0 + x1) / 2, (y0 + y1) / 2)
    rquad(i, top or col, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], cx, cy, deg)
    rquad(i, col, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], cx, cy, deg)
    rquad(i, col, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], cx, cy, deg)
    rquad(i, col, [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], cx, cy, deg)
    rquad(i, col, [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], cx, cy, deg)


def roof(i, kind, axis, rh, x0, x1, y0, y1, ze, deg, col, wall, o=0.45):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    q = lambda c, pts: rquad(i, c, pts, cx, cy, deg)
    zr = ze + rh
    if kind == "gable" and axis == "x":
        q(col, [(x0 - o, y0 - o, ze - 0.15), (x1 + o, y0 - o, ze - 0.15), (x1 + o, cy, zr), (x0 - o, cy, zr)])
        q(col, [(x0 - o, y1 + o, ze - 0.15), (x1 + o, y1 + o, ze - 0.15), (x1 + o, cy, zr), (x0 - o, cy, zr)])
        for x in (x0, x1):
            q(wall, [(x, y0, ze - 0.2), (x, y1, ze - 0.2), (x, cy, zr - 0.2)])
    elif kind == "gable":
        q(col, [(x0 - o, y0 - o, ze - 0.15), (x0 - o, y1 + o, ze - 0.15), (cx, y1 + o, zr), (cx, y0 - o, zr)])
        q(col, [(x1 + o, y0 - o, ze - 0.15), (x1 + o, y1 + o, ze - 0.15), (cx, y1 + o, zr), (cx, y0 - o, zr)])
        for y in (y0, y1):
            q(wall, [(x0, y, ze - 0.2), (x1, y, ze - 0.2), (cx, y, zr - 0.2)])
    elif kind == "shed":              # one slope, high at the north wall
        q(col, [(x0 - o, y0 - o, ze - 0.15), (x1 + o, y0 - o, ze - 0.15), (x1 + o, y1, zr), (x0 - o, y1, zr)])
        q(wall, [(x0, y1, ze - 0.2), (x1, y1, ze - 0.2), (x1, y1, zr), (x0, y1, zr)])
        for x in (x0, x1):
            q(wall, [(x, y0, ze - 0.2), (x, y1, ze - 0.2), (x, y1, zr)])
    elif kind == "hip":
        for a, b in (((x0 - o, y0 - o), (x1 + o, y0 - o)), ((x1 + o, y0 - o), (x1 + o, y1 + o)), ((x1 + o, y1 + o), (x0 - o, y1 + o)), ((x0 - o, y1 + o), (x0 - o, y0 - o))):
            q(col, [a + (ze - 0.15,), b + (ze - 0.15,), (cx, cy, zr)])
    elif kind == "domes":             # flat roof with a low parapet, two domes and a chimney
        rbox(i, wall, x0, x1, y0, y1, ze, ze + 0.5, deg, top="plaster")
        for dx in (-0.25, 0.22):
            px, py = cx + dx * (x1 - x0), cy + 1.0
            for k, (r, h) in enumerate(((4.2, 0.9), (3.6, 1.6), (2.7, 2.2), (1.5, 2.6))):
                B.cyl(i, col, px, py, r, ze + 0.5 + (0 if k == 0 else (0.9, 1.6, 2.2)[k - 1]), ze + 0.5 + h, n=16)
        rbox(i, "brick", x0 + 2, x0 + 3.4, y1 - 3.4, y1 - 2, ze, ze + 4.2, deg, c=(cx, cy))
    elif kind == "chapel":
        roof(i, "gable", "x", rh, x0, x1, y0, y1, ze, deg, col, wall)
        B.cyl(i, wall, cx, cy, 2.6, ze + 0.6, zr + 1.6, n=16)
        for k, (r, h) in enumerate(((2.8, 0.6), (2.2, 1.2), (1.3, 1.7))):
            B.cyl(i, col, cx, cy, r, zr + 1.6 + (0, 0.6, 1.2)[k], zr + 1.6 + h, n=16)
        B.cyl(i, wall, x1, cy, 3.0, ze - 7.5, ze - 1.2, n=14)               # the apse at the east end
        B.cyl(i, col, x1, cy, 3.2, ze - 1.2, ze - 0.6, n=14)


def seg(i, col, a, b, w, z0, z1, off=0.0, top=None):
    """A straight piece of wall or mole from a to b, w wide, shifted sideways by off."""
    L = math.hypot(b[0] - a[0], b[1] - a[1]); deg = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
    cx, cy = (a[0] + b[0]) / 2 + nx * off, (a[1] + b[1]) / 2 + ny * off
    rbox(i, col, cx - L / 2 - w / 2, cx + L / 2 + w / 2, cy - w / 2, cy + w / 2, z0, z1, deg, c=(cx, cy), top=top)
    return rot_pts([(cx - L / 2, cy - w / 2), (cx + L / 2, cy - w / 2), (cx + L / 2, cy + w / 2), (cx - L / 2, cy + w / 2)], cx, cy, deg)


def tree(i, x, y, z, tall=False, rnd=None):
    s = 0.8 + 0.5 * rnd.random() if rnd else 1.0
    B.cyl(i, "wood", x, y, 0.2, z, z + 2.6 * s, n=8)
    if tall:                            # a cypress
        for k, r in enumerate((1.0, 1.25, 1.1, 0.8, 0.45)):
            B.cyl(i, "cypress", x, y, r * s, z + (1.2 + 1.7 * k) * s, z + (1.2 + 1.7 * (k + 1)) * s, n=10)
    else:
        for dx, dy, dz, r in ((0, 0, 4.3, 1.8), (0.9, 0.3, 3.7, 1.2), (-0.8, -0.2, 3.9, 1.2)):
            for k in range(4):
                rr = r * math.sin(math.pi * (k + 0.5) / 4) * s
                B.cyl(i, "leaf", x + dx * s, y + dy * s, rr, z + (dz - r + 2 * r * k / 4) * s, z + (dz - r + 2 * r * (k + 1) / 4) * s, n=12)


# ------------------------------------------------------------------------------ the model
def land_z(x, y):
    """Height of the ground at a point, from the plan (the model is built from the same list)."""
    z = None
    for x0, x1, y0, y1, zz, _ in PL.LAND:
        if x0 <= x <= x1 and y0 <= y <= y1:
            z = zz if z is None else max(z, zz)
    return PL.WATER_Z if z is None else z


def build():
    B.OBJECTS.clear(); B.FACES.clear(); DESC.clear()
    rnd = random.Random(542)
    g = B.obj("ground", "plate", B.rect(-110, 100, -110, 110), PL.WATER_Z, 0)
    B.quad(g, "sea", [(-140, -140, PL.WATER_Z), (130, -140, PL.WATER_Z), (130, 40, PL.WATER_Z), (-140, 40, PL.WATER_Z)])
    for x0, x1, y0, y1, z, kind in PL.LAND:
        B.box(g, "quaywall" if kind == "ground" else "rock", x0, x1, y0, y1, PL.WATER_Z - 1.5, z, top="pave" if kind == "ground" else "rock")
    for zn, (r, h) in PL.ZONES.items():                       # flights of steps, from the zones that are ramps
        if isinstance(h, list):
            ax, a0, z0, a1, z1 = h; assert ax == "y"
            n = max(2, round((z1 - z0) / 0.2))
            for k in range(n):
                B.box(g, "steps", r[0], r[1], a0 + (a1 - a0) * k / n, a1, z0, z0 + (z1 - z0) * (k + 1) / n)
    # the stone pier and the wooden jetties
    x0, x1, y0, y1 = PL.PIER
    B.box(g, "quaywall", x0, x1, y0, y1 + 0.01, PL.WATER_Z - 1.5, 0, top="pave")
    for k, (x0, x1, y0, y1) in enumerate(PL.JETTIES):
        B.box(g, "wood", x0, x1, y0, y1, -0.3, 0)
        for x in np.arange(x0 + 0.5, x1, 2.4):
            for y in (y0 + 0.15, y1 - 0.15):
                B.box(g, "dark", x - 0.14, x + 0.14, y - 0.14, y + 0.14, PL.WATER_Z - 1, -0.3)

    # houses
    for k, (name, x0, x1, y0, y1, zb, h, rf, deg, col, words) in enumerate(PL.HOUSES):
        i = B.obj(name, name, rot_pts(B.rect(x0, x1, y0, y1), (x0 + x1) / 2, (y0 + y1) / 2, deg), min(zb, 0), zb + h + rf[2])
        DESC[name] = words
        rbox(i, col, x0, x1, y0, y1, min(zb, 0) - 0.5, zb + h, deg)
        roof(i, rf[0], rf[1], rf[2], x0, x1, y0, y1, zb + h, deg, "roof" if k % 3 else "roof2", col)
    I = B.OBJECTS
    inn = I["inn"]["id"]                                         # the inn's balcony and doors
    # the outside stair and the gallery it reaches, as in the inn corner scene; the parapet, posts and rail are a layer
    # of their own ("inn_screen"): they stand between the camera and somebody on the stair or the gallery
    ST, GA = PL.INN_STAIR, PL.INN_GALLERY
    B.quad(inn, "dark", [(-9.6, 3.99, 0), (-8.4, 3.99, 0), (-8.4, 3.99, 2.2), (-9.6, 3.99, 2.2)])
    B.quad(inn, "dark", [(-10.6, 3.99, 3.5), (-9.5, 3.99, 3.5), (-9.5, 3.99, 5.6), (-10.6, 3.99, 5.6)])
    n, run = 18, ST["x_bottom"] - ST["x_top"]
    for k in range(n):
        B.box(inn, "stone", ST["x_bottom"] - (k + 1) * run / n, ST["x_bottom"] - k * run / n, ST["y0"], ST["y1"], 0, ST["rise"] * (k + 1) / n)
    B.box(inn, "wood", GA["x0"], GA["x1"], GA["y0"] - 0.1, GA["y1"], GA["z"] - 0.2, GA["z"])
    scr = B.obj("inn_screen", "inn_screen", B.rect(GA["x0"], ST["x_bottom"], GA["y0"] - 0.1, ST["y0"]), 0, GA["z"] + 1.0)
    for k in range(n):                                             # the stair's stone parapet, stepped
        B.box(scr, "stone", ST["x_bottom"] - (k + 1) * run / n, ST["x_bottom"] - k * run / n, ST["y0"] - 0.22, ST["y0"], 0, ST["rise"] * (k + 1) / n + 0.95)
    for x in GA["posts"]:
        B.box(scr, "wood", x - 0.11, x + 0.11, GA["y0"] - 0.1, GA["y0"] + 0.12, 0, GA["z"] + 1.0)
    B.box(scr, "wood", GA["x0"], GA["x1"], GA["y0"] - 0.1, GA["y0"], GA["z"] + 0.85, GA["z"] + 1.0)       # hand rail
    B.box(scr, "wood", GA["x0"], GA["x1"], GA["y0"] - 0.06, GA["y0"] - 0.02, GA["z"], GA["z"] + 0.85)    # balusters, as one thin panel
    B.box(scr, "wood", GA["x0"], GA["x0"] + 0.1, GA["y0"], GA["y1"], GA["z"], GA["z"] + 1.0)             # rail at the west end
    DESC["inn_screen"] = ("the inn's outside stair and gallery: a straight flight of stone steps with a solid stepped stone parapet, built against the inn's front wall and "
                          "rising to the left (west) from the ground to a wooden gallery; the gallery is a plank floor on four wooden posts with a wooden balustrade, along the left part of the inn's upper storey")
    B.quad(I["shop_5"]["id"], "dark", [(-24.2, 0.99, 0), (-18.4, 0.99, 0), (-18.4, 0.99, 2.5), (-24.2, 0.99, 2.5)])
    B.quad(I["post_office"]["id"], "dark", [(13.99, 9.5, 1), (13.99, 11, 1), (13.99, 11, 3.3), (13.99, 9.5, 3.3)])
    B.quad(I["office_tower"]["id"], "dark", [(27.99, -11.2, 0), (27.99, -9, 0), (27.99, -9, 2.8), (27.99, -11.2, 2.8)])
    for y in (-19, -12.5):                                         # warehouse doors to the square (the wall is turned a little: put them just outside it)
        B.quad(I["warehouse_1"]["id"], "dark", [(-3.3, y, 0), (-3.3, y + 3, 0), (-3.3, y + 3, 3.4), (-3.3, y, 3.4)])
    bk = I["bakery"]["id"]
    for x in (44, 56):
        rbox(bk, "brick", x, x + 1.2, 50, 51.2, 9, 12.5, 1.5, c=(49.5, 47.7))
    ov = B.obj("ovens", "ovens", B.rect(64, 75, 41, 54), 3, 5)
    for y in (43.5, 47.5, 51.5):
        B.cyl(ov, "brick", 69, y, 1.7, 3, 4.1, n=12); B.cyl(ov, "brick", 69, y, 1.1, 4.1, 4.8, n=12)
    wp = B.obj("woodpiles", "woodpiles", B.rect(16, 24, 26.5, 28), 2, 3.2)
    for x in (16, 19, 22):
        B.box(wp, "wood", x, x + 2.4, 26.5, 27.7, 2, 3.1)

    # walls, gates, aqueduct
    for name, x0, x1, y0, y1, z0, z1 in PL.WALLS:
        i = I[name]["id"] if name in I else B.obj(name, name, B.rect(x0, x1, y0, y1), z0, z1)
        B.box(i, "stone", x0, x1, y0, y1, z0 - 2, z1)
        if "gate" in name:
            xs = x1 + 0.01 if name == "west_gate" else x0 - 0.01
            B.quad(i, "dark", [(xs, y0 + 1.6, 0), (xs, y1 - 1.6, 0), (xs, y1 - 1.6, 4.6), (xs, y0 + 1.6, 4.6)])
    A = PL.AQUEDUCT
    aq = B.obj("aqueduct", "aqueduct", B.rect(A["x0"], A["x1"], A["y0"], A["y1"]), 0, A["deck1"])
    B.box(aq, "brick", A["x0"], A["x1"], A["y0"], A["y1"], A["deck0"], A["deck1"], top="plaster")
    for px in list(A["piers_w"]) + list(A["piers_e"]):
        B.box(aq, "plaster", px - 1.3, px + 1.3, A["y0"], A["y1"], 0, A["deck0"])
        B.box(aq, "brick", px - 2.6, px + 2.6, A["y0"] + 0.2, A["y1"] - 0.2, A["deck0"] - 2.2, A["deck0"])
    DESC["aqueduct"] = "the aqueduct: a tall arcade of weathered stone piers and round brick arches that carries a water channel across the whole north edge"
    ng = B.obj("north_gate", "north_gate", B.rect(1.3, 13.7, 73.2, 74.8), 4, 12.9)
    B.box(ng, "stone", 1.3, 13.7, 73.2, 74.8, 4, 12.9)
    B.quad(ng, "dark", [(5, 73.19, 4), (10, 73.19, 4), (10, 73.19, 9), (5, 73.19, 9)])
    DESC["north_gate"] = "the north gate: a gate wall with one arched gateway, built between two piers of the aqueduct"

    # breakwater with its wall, lighthouse
    mo = B.obj("mole", "mole", [p for p in PL.MOLE] + [(p[0] + 0.1, p[1] - 0.1) for p in reversed(PL.MOLE)], PL.WATER_Z, 3.0)
    for a, b in zip(PL.MOLE, PL.MOLE[1:]):
        seg(mo, "stone", a, b, 5.0, PL.WATER_Z - 1.5, 0.4, top="pave")
        seg(mo, "stone", a, b, 0.9, 0.4, 2.9, off=-2.05)          # the wall on the seaward side
    DESC["mole"] = "the breakwater: a stone mole that curves out through the water to the lighthouse, with a walkway on top and a high stone wall along its outer side"
    lx, ly = PL.LIGHTHOUSE
    lh = B.obj("lighthouse", "lighthouse", B.rect(lx - 3.5, lx + 3.5, ly - 3.5, ly + 3.5), PL.WATER_Z, 16)
    B.box(lh, "stone", lx - 3.5, lx + 3.5, ly - 3.5, ly + 3.5, PL.WATER_Z - 1.5, 3.0, top="pave")
    B.cyl(lh, "plaster", lx, ly, 2.1, 3.0, 12.5, n=14); B.cyl(lh, "stone", lx, ly, 2.6, 12.5, 13.0, n=14)
    B.cyl(lh, "dark", lx, ly, 1.3, 13.0, 14.8, n=10); B.cyl(lh, "roof", lx, ly, 1.7, 14.8, 15.4, n=10)
    DESC["lighthouse"] = "the small lighthouse at the end of the breakwater: a round plastered tower on a square stone base with an iron fire cage on top"

    # ships at the jetties
    sh = B.obj("ships", "ships", B.rect(15, 27, -44.4, -40.4), PL.WATER_Z, 9)
    for (cx, cy, L, wd, deg, mast) in ((20.5, -42.4, 13, 4.0, 2, 9.0), (4.5, -49.8, 9, 3.0, -3, 7.0)):
        rbox(sh, "hull", cx - L / 2, cx + L / 2, cy - wd / 2, cy + wd / 2, PL.WATER_Z, -0.2, deg, top="dark")
        rbox(sh, "hull", cx + L / 2, cx + L / 2 + 1.6, cy - wd / 4, cy + wd / 4, PL.WATER_Z, 0.4, deg, c=(cx, cy))
        B.cyl(sh, "wood", cx, cy, 0.14, -0.5, mast, n=8)
        rbox(sh, "sail", cx - L * 0.3, cx + L * 0.3, cy - 0.18, cy + 0.18, mast - 2.4, mast - 1.9, deg)
    DESC["ships"] = "two wooden cargo ships with one mast each and a furled sail, moored at the wooden jetties"

    # trees: the one on the square is a prop, the others belong to the plate
    tr = None
    for x, y, name in PL.TREES:
        if name:
            t = B.obj("tree", "tree", [(x + 1.9 * math.cos(a), y + 1.9 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], 0, 6.2)
            B.cyl(t, "stone", x, y, 0.9, 0, 0.45, n=14, top="earth"); tree(t, x, y, 0.45)
        else:
            tr = tr or B.obj("trees", "trees", B.rect(-95, 72, 25, 71), 0, 20)
            tree(tr, x, y, land_z(x, y), tall=(x < -33 or rnd.random() < 0.5), rnd=rnd)

    # the neighbouring quarters beyond the walls and the aqueduct: plain houses, only so that the picture does not end in nothing
    ct = B.obj("city", "city", B.rect(-110, 100, -30, 110), 0, 22)
    for (ax0, ax1, ay0, ay1) in ((-108, -88, -27, 27), (-106, 96, 79, 106), (83, 98, -20, 70)):
        for _ in range(int((ax1 - ax0) * (ay1 - ay0) / 260)):
            w, d = rnd.uniform(8, 14), rnd.uniform(7, 12)
            x, y = rnd.uniform(ax0, ax1 - w), rnd.uniform(ay0, ay1 - d)
            zb = land_z(x + w / 2, y + d / 2); h = rnd.uniform(4.5, 8)
            deg = rnd.uniform(-8, 8)
            rbox(ct, rnd.choice(["wall", "wall2", "plaster"]), x, x + w, y, y + d, zb - 1, zb + h, deg)
            roof(ct, "gable", rnd.choice("xy"), rnd.uniform(1.6, 2.4), x, x + w, y, y + d, zb + h, deg, rnd.choice(["roof", "roof2"]), "wall")

    props()
    assert len(B.OBJECTS) < 250, len(B.OBJECTS)


def props():
    f = B.obj("fountain", "fountain", [(2.6 * math.cos(a), 2.6 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)], 0, 2.3)
    B.cyl(f, "stone", 0, 0, 2.5, 0, 0.75); B.cyl(f, "water", 0, 0, 2.15, 0.5, 0.6); B.cyl(f, "stone", 0, 0, 0.35, 0, 1.6)
    B.cyl(f, "stone", 0, 0, 0.95, 1.5, 1.7); B.cyl(f, "stone", 0, 0, 0.2, 1.7, 2.3)
    cx, cy = 1.5, -8.5
    c = B.obj("cart", "cart", rot_pts(B.rect(cx - 2.7, cx + 1.4, cy - 0.75, cy + 0.75), cx, cy, 14), 0, 1.3)
    rbox(c, "wood", cx - 1.0, cx + 1.2, cy - 0.6, cy + 0.6, 0.45, 1.0, 14, c=(cx, cy))
    for sgn in (-1, 1):
        rbox(c, "dark", cx - 0.3, cx + 0.5, cy + sgn * 0.68 - 0.04, cy + sgn * 0.68 + 0.04, 0, 0.84, 14, c=(cx, cy))
        rbox(c, "wood", cx - 2.6, cx - 1.0, cy + sgn * 0.45 - 0.04, cy + sgn * 0.45 + 0.04, 0.5, 0.6, 14, c=(cx, cy))
    aw = B.obj("awning", "awning", B.rect(-24.4, -18.2, -0.9, 1.0), 0, 2.9)
    B.quad(aw, "cloth", [(-24.4, 1.0, 2.9), (-18.2, 1.0, 2.9), (-18.2, -0.9, 2.3), (-24.4, -0.9, 2.3)])
    for x in (-24.2, -18.4):
        B.box(aw, "wood", x - 0.06, x + 0.06, -0.9, -0.78, 0, 2.3)
    j = B.obj("jars", "jars", B.rect(15.2, 19.4, 1.9, 2.9), 0, 1.0)
    for k in range(6):
        B.cyl(j, "roof", 15.6 + 0.68 * k, 2.45 if k % 2 else 2.3, 0.28, 0, 0.9, n=10)
    cr = B.obj("crates", "crates", B.rect(17.0, 19.2, -29.6, -27.6), 0, 1.5)
    B.box(cr, "wood", 17.0, 17.9, -29.6, -28.7, 0, 0.8); B.box(cr, "wood", 18.0, 19.2, -29.5, -28.6, 0, 0.7)
    B.box(cr, "wood", 17.3, 18.3, -28.6, -27.6, 0, 0.9); B.box(cr, "wood", 17.15, 17.8, -29.5, -28.85, 0.8, 1.4)
    s = B.obj("sacks", "sacks", B.rect(-2.9, -0.9, -16.2, -14.6), 0, 1.0)
    B.box(s, "cloth", -2.9, -0.9, -16.2, -14.6, 0, 0.55); B.box(s, "cloth", -2.6, -1.3, -15.9, -14.9, 0.55, 0.95)
    st = B.obj("stall", "stall", B.rect(20.4, 24.0, -10.2, -8.4), 0, 2.5)
    B.box(st, "wood", 20.6, 23.8, -10.0, -8.9, 0, 0.9)
    B.quad(st, "cloth", [(20.4, -10.2, 2.1), (24.0, -10.2, 2.1), (24.0, -8.4, 2.5), (20.4, -8.4, 2.5)])
    for x in (20.5, 23.9):
        B.box(st, "wood", x - 0.05, x + 0.05, -8.5, -8.4, 0, 2.5)
    be = B.obj("beacon", "beacon", [(8.0 + 0.8 * math.cos(a), -30.3 + 0.8 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], 0, 2.1)
    B.cyl(be, "stone", 8.0, -30.3, 0.75, 0, 0.35, n=16); B.cyl(be, "stone", 8.0, -30.3, 0.45, 0.35, 1.35, n=14); B.cyl(be, "dark", 8.0, -30.3, 0.55, 1.35, 1.95, n=14)
    bx = [-1.5, 3.5, 20.0, 25.5]
    bo = B.obj("bollards", "bollards", B.rect(bx[0] - 0.3, bx[-1] + 0.3, -31.75, -31.25), 0, 0.75)
    for x in bx:
        B.cyl(bo, "stone", x, -31.5, 0.2, 0, 0.7, n=10)
    bt = B.obj("boat", "boat", B.rect(2.0, 8.6, -34.5, -32.6), PL.WATER_Z, 4.6)
    B.box(bt, "hull", 2.6, 8.0, -34.5, -32.6, PL.WATER_Z, -0.55, top="dark"); B.box(bt, "hull", 2.0, 2.6, -34.0, -33.1, PL.WATER_Z, -0.4)
    B.box(bt, "hull", 8.0, 8.6, -34.0, -33.1, PL.WATER_Z, -0.4); B.cyl(bt, "wood", 5.3, -33.55, 0.08, -0.8, 4.6, n=8)
    B.box(bt, "sail", 3.4, 7.2, -33.65, -33.45, 3.2, 3.5)
    for n, (h, w) in PL.PROPS.items():
        DESC[n] = w


# ------------------------------------------------------------------------------ zones and the ground rules
def zone_z(zn, x, y):
    r, h = PL.ZONES[zn]
    if not isinstance(h, list):
        return h
    ax, a0, z0, a1, z1 = h
    return z0 + min(1, max(0, ((x if ax == "x" else y) - a0) / (a1 - a0))) * (z1 - z0)


def step_z(x, y):
    """Ground height including the flights of steps and the pier and jetties."""
    z = land_z(x, y)
    for zn, (r, h) in PL.ZONES.items():
        if isinstance(h, list) and r[0] <= x <= r[1] and r[2] <= y <= r[3]:
            ax, a0, z0, a1, z1 = h; n = max(2, round((z1 - z0) / 0.2))
            z = max(z, z0 + (z1 - z0) * min(n, math.floor((y - a0) / (a1 - a0) * n) + 1) / n)
    for x0, x1, y0, y1 in [PL.PIER] + PL.JETTIES:
        if x0 <= x <= x1 and y0 <= y <= y1:
            z = max(z, 0.0)
    return z


def inside(poly, x, y):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) / (y2 - y1) * (x2 - x1):
            c = not c
    return c


def blocker(x, y, z, r=0.3):
    """Does something at least 0.9 m high stand at this point (or within r of it)?"""
    for n, o in B.OBJECTS.items():
        if n in ("ground", "trees", "city", "mole", "ships", "boat") or o["z1"] < z + 0.9 or o["z0"] > z + 0.5:
            continue
        fp = [tuple(p) for p in o["footprint"]]
        xs, ys = [p[0] for p in fp], [p[1] for p in fp]
        if x < min(xs) - r or x > max(xs) + r or y < min(ys) - r or y > max(ys) + r:
            continue
        if any(inside(fp, x + dx, y + dy) for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))):
            return True
    return False


def touching():
    """Pairs of zones whose rectangles share an edge (or overlap), with that shared stretch."""
    names = list(PL.ZONES); out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, Bz = PL.ZONES[a][0], PL.ZONES[b][0]
            ox0, ox1, oy0, oy1 = max(A[0], Bz[0]), min(A[1], Bz[1]), max(A[2], Bz[2]), min(A[3], Bz[3])
            if ox1 - ox0 < -1e-6 or oy1 - oy0 < -1e-6 or max(ox1 - ox0, oy1 - oy0) < 0.3:
                continue
            out.append((a, b, (ox0, ox1, oy0, oy1)))
    return out


def rules():
    """The ground rules. Every count must be 0.
    A  the ground under a walk zone has the zone's height (a flight of steps: within one step)
    B  where two zones meet, their heights agree, or something stands between them
    C  a zone's edge has no open drop of more than 0.5 m onto land (a quay edge onto water is allowed)
    D  (district_hidden.py, reported by `model`) no walkable place where more than 80 % of a figure is behind a building"""
    A = Bv = C = 0; where = {}
    for zn, (r, h) in PL.ZONES.items():
        tol = 0.23 if isinstance(h, list) else 0.03
        for x in np.arange(r[0] + 0.1, r[1], 0.25):
            for y in np.arange(r[2] + 0.1, r[3], 0.25):
                if abs(step_z(x, y) - zone_z(zn, x, y)) > tol and not blocker(x, y, zone_z(zn, x, y), 0):
                    A += 1; where.setdefault("A " + zn, [round(float(x), 2), round(float(y), 2), step_z(x, y)])
        edges = [[(x, r[2] - 0.4) for x in np.arange(r[0] + 0.2, r[1], 0.25)], [(x, r[3] + 0.4) for x in np.arange(r[0] + 0.2, r[1], 0.25)],
                 [(r[0] - 0.4, y) for y in np.arange(r[2] + 0.2, r[3], 0.25)], [(r[1] + 0.4, y) for y in np.arange(r[2] + 0.2, r[3], 0.25)]]
        for e in edges:
            for x, y in e:
                xi, yi = min(max(x, r[0] + 0.05), r[1] - 0.05), min(max(y, r[2] + 0.05), r[3] - 0.05)
                zi = zone_z(zn, xi, yi)
                if any(R[0] <= x <= R[1] and R[2] <= y <= R[3] for n2, (R, _) in PL.ZONES.items() if n2 != zn):
                    continue
                zo = step_z(x, y)
                if zo < zi - 0.5 and zo > PL.WATER_Z + 0.01 and not blocker(x, y, zi) and not blocker(xi, yi, zi):
                    C += 1; where.setdefault("C " + zn, [round(float(x), 2), round(float(y), 2), zo])
    links = []
    for a, b, (ox0, ox1, oy0, oy1) in touching():
        along_x = (ox1 - ox0) >= (oy1 - oy0)
        pts = [(v, (oy0 + oy1) / 2) for v in np.arange(ox0 + 0.1, ox1, 0.25)] if along_x else [((ox0 + ox1) / 2, v) for v in np.arange(oy0 + 0.1, oy1, 0.25)]
        ok = 0
        for x, y in pts:
            za, zb = zone_z(a, x, y), zone_z(b, x, y)
            bl = blocker(x, y, min(za, zb))
            if abs(za - zb) > 0.06 and not bl:
                Bv += 1; where.setdefault(f"B {a}|{b}", [round(float(x), 2), round(float(y), 2), za, zb])
            elif not bl:
                ok += 1
        if ok * 0.25 >= 1.0:
            links.append([a, b])
    return {"A_ground_under_zone": A, "B_zone_meets_zone": Bv, "C_open_drop": C, "first_cases": where}, links


# ------------------------------------------------------------------------------ rendering
def frame(sx0, su0, w, h, ppm=PPM, ss=2):
    B.SX0, B.SU0, B.W, B.H, B.PX_PER_M, B.SS, B.DEPTH_NEAR, B.DEPTH_FAR = sx0, su0, w, h, ppm, ss, NEAR, FAR


def shot(sx0, su0, w, h, ppm=PPM, ss=2, only=None, amb=0.86, dif=0.10):
    """Flat picture (almost no light direction), ids and depth of a frame, at frame size."""
    frame(sx0, su0, w, h, ppm, ss)
    rgb, ids, zb = B.render(only=only, amb=amb, dif=dif)
    return Image.fromarray(rgb).resize((w, h), Image.LANCZOS), ids[::ss, ::ss], zb[::ss, ::ss]


def depth_png(zbuf, f):
    t = np.clip((np.where(np.isfinite(zbuf), zbuf, FAR) - NEAR) / (FAR - NEAR), 0, 1)
    v = (t * 65535).astype(np.uint16)
    Image.fromarray(np.dstack([v >> 8, v & 255, np.zeros_like(v)]).astype(np.uint8)).save(f, optimize=True)


def proj(x, y, z, fr):
    sx, dh = x * CY + y * SY, -x * SY + y * CY
    return (sx - fr["sx0"]) * fr["ppm"], fr["h"] - (dh * SE + z * CE - fr["su0"]) * fr["ppm"]


def overview_frame():
    """The frame that holds the whole district, at most about 4 MP."""
    xs, ys = [], []
    for x in (-88, 82):
        for y in (-84, 78):
            for z in (0, 17):
                sx, dh = x * CY + y * SY, -x * SY + y * CY
                xs.append(sx); ys.append(dh * SE + z * CE)
    sx0, sx1, su0, su1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    asp = (sx1 - sx0) / (su1 - su0)
    h = int(math.sqrt(4.09e6 / asp) // 16 * 16); w = int(h * asp // 16 * 16)
    ppm = min(w / (sx1 - sx0), h / (su1 - su0))
    return dict(sx0=(sx0 + sx1) / 2 - w / ppm / 2, su0=(su0 + su1) / 2 - h / ppm / 2, w=w, h=h, ppm=ppm)


def cmd_model():
    build()
    res, links = rules()
    res.update({"objects": len(B.OBJECTS), "faces": len(B.FACES), "zones": len(PL.ZONES), "links": len(links)})
    import district_hidden                      # rule D: walk area hidden behind buildings (measured and shown, not a stop)
    d = district_hidden.main(quiet=True)
    res["D_walk_area_hidden_behind_buildings_m2"] = d["total"]["hidden_over_80pct_m2"]
    res["D_zones"] = {k: v["hidden_over_80pct_m2"] for k, v in d["zones_with_hidden_area"].items() if v["hidden_over_80pct_m2"] >= 3}
    OUT.mkdir(exist_ok=True); (OUT / "d2_model.json").write_text(json.dumps({**res, "link_list": links}, indent=1))
    print(json.dumps(res, indent=1))
    return res, links


def grid():
    """The district as a grid of game screens: (column, row) -> frame, with the block at columns 0..1, rows 0..1."""
    o = overview_frame()
    w, h = SCREEN[0] / PPM, SCREEN[1] / PPM
    c0, c1 = math.floor((o["sx0"] - BLOCK["sx0"]) / w), math.ceil((o["sx0"] + o["w"] / o["ppm"] - BLOCK["sx0"]) / w)
    r0, r1 = math.floor((o["su0"] - BLOCK["su0"]) / h), math.ceil((o["su0"] + o["h"] / o["ppm"] - BLOCK["su0"]) / h)
    return [(c, r, BLOCK["sx0"] + c * w, BLOCK["su0"] + r * h) for r in range(r0, r1) for c in range(c0, c1)]


def cmd_overview():
    build()
    o = overview_frame()
    im, ids, zb = shot(o["sx0"], o["su0"], o["w"], o["h"], o["ppm"], ss=3)
    im.save(OUT / "d2_over_blk.png"); Image.fromarray(ids).save(OUT / "d2_over_ids.png")
    np.save(OUT / "d2_over_z.npy", zb.astype(np.float16))
    (OUT / "d2_over_frame.json").write_text(json.dumps(o))
    # the same with the screen grid and the walk zones drawn in, for looking at
    v = im.copy(); d = ImageDraw.Draw(v, "RGBA")
    for zn, (r, h) in PL.ZONES.items():
        pts = [proj(x, y, zone_z(zn, x, y), o) for x, y in ((r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3]))]
        d.polygon(pts, fill=(60, 200, 120, 70), outline=(20, 120, 60, 255))
    n = cont = 0
    for c, r, sx0, su0 in grid():
        x0, y1 = (sx0 - o["sx0"]) * o["ppm"], o["h"] - (su0 - o["su0"]) * o["ppm"]
        x1, y0 = x0 + SCREEN[0] / PPM * o["ppm"], y1 - SCREEN[1] / PPM * o["ppm"]
        sub = ids[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))]
        land = sub.size and ((sub > 1) | (np.isfinite(zb[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))]))).mean()
        zsub = zb[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))]
        n += 1
        blk = 0 <= c <= 1 and 0 <= r <= 1
        d.rectangle([x0, y0, x1, y1], outline=(255, 60, 60, 255) if blk else (255, 255, 255, 110), width=4 if blk else 1)
    v.save(OUT / "d2_over_grid.jpg", quality=90)
    print("overview frame", o, "| screens in the grid:", n)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if "cmd_" + cmd in globals():
        globals()["cmd_" + cmd](*sys.argv[2:])
    else:
        import district_paint as DP
        getattr(DP, cmd)(*sys.argv[2:])
