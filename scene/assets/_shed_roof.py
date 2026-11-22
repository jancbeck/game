"""Roof of the shed: sagging frame, open battens and overlapping split shingles.

Shed space: X east, Y toward the tower wall (+Y), Z up. The roof surface is a plane that
rises toward the wall, bowed by the front header and sagging between header and wall.
`surface(x, y)` is the top of the battens; everything on the roof is built from it.
"""

import math

from . import _shed_geo as geo

X_L, X_R = -2.15, 2.30        # left edge meets the curtain wall; right edge overhangs the side wall
Y_F, Y_W = -2.17, 2.12        # eave edge and tower wall
Y_P = -1.95                   # front posts and header
Z_EAVE, RISE = 2.86, 0.95     # batten top at the eave edge and its rise to the wall
SLOPE = RISE / (Y_W - Y_F)
RAFTER_X = (-2.0, -1.0, 0.0, 1.0, 2.0)
BATTEN_T, RAFTER_D, HEADER_H = 0.03, 0.14, 0.16
UNDER = BATTEN_T + RAFTER_D   # batten top down to the underside of the rafters
EXPOSURE, SHINGLE_L = 0.34, 0.74

# round holes where shingles are gone: (x, y, radius)
HOLES = [(-0.55, 0.5, 0.42), (1.55, 1.35, 0.22), (-1.2, -1.2, 0.26)]
# burlap patch pinned down with stones: x range, y range
TARP = ((0.55, 1.5), (-0.2, 0.7))
# wet, dark patches of the roof: (x, y, radius)
PATCHES = [(-1.0, -0.4, 0.85), (1.5, 1.0, 0.6), (-1.8, 0.9, 0.6), (0.2, -1.9, 0.55), (0.3, 1.6, 0.5),
           (1.9, -1.2, 0.45)]
# part of the eave where the fascia and shingles have gone: x range
EAVE_GAP = (0.35, 0.75)


def surface(x, y):
    z = Z_EAVE + (y - Y_F) * SLOPE
    bow = 0.05 * max(0.0, 1.0 - ((x - 0.025) / 1.975) ** 2)
    t = (y - Y_P) / (Y_W - Y_P)
    if t < 0:
        sag = bow + 0.03 * (t / ((Y_F - Y_P) / (Y_W - Y_P))) ** 2
    else:
        sag = bow * (1 - t) + 0.045 * 4 * t * (1 - t)
    bay = 0.02 * math.sin(math.pi * x) ** 2 * max(0.0, min(1.0, t * 1.5))
    return z - sag - bay + 0.01 * math.sin(x * 2.1 + y * 0.9)


def _steps(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def _in_zone(zones, x, y, scale=1.0):
    return any((x - cx) ** 2 + (y - cy) ** 2 < (r * scale) ** 2 for cx, cy, r in zones)


def frame(kit, mats, rng, root):
    """Rafters, header, wall ledger with iron straps, battens, fascia and barge boards."""
    wd = mats["wood_dark"]
    iron = mats["iron"]

    for k, x in enumerate(RAFTER_X):
        m = geo.Mesh()
        hw = 0.05 + rng.uniform(0, 0.01)
        secs = []
        for y in _steps(Y_F - 0.1, Y_W - 0.01, 10):
            zt = surface(x, y) - BATTEN_T
            secs.append([(x - hw, y, zt - RAFTER_D), (x + hw, y, zt - RAFTER_D),
                         (x + hw, y, zt), (x - hw, y, zt)])
        m.loft(secs)
        m.finish(f"rafter_{k}", wd, root, bevel=0.008)

    # header under the rafters: bowed by the roof's weight
    m = geo.Mesh()
    secs = []
    for x in _steps(-2.1, 2.1, 12):
        zt = surface(x, Y_P) - UNDER
        secs.append([(x, Y_P - 0.1, zt - HEADER_H), (x, Y_P + 0.1, zt - HEADER_H),
                     (x, Y_P + 0.1, zt), (x, Y_P - 0.1, zt)])
    m.loft(secs)
    m.finish("header", wd, root, bevel=0.012)

    # ledger bolted to the tower, with iron straps over the rafter ends
    m = geo.Mesh()
    secs = []
    for x in _steps(X_L + 0.02, X_R - 0.1, 12):
        zt = surface(x, Y_W) - UNDER
        secs.append([(x, Y_W - 0.14, zt - 0.2), (x, Y_W - 0.01, zt - 0.2),
                     (x, Y_W - 0.01, zt), (x, Y_W - 0.14, zt)])
    m.loft(secs)
    m.finish("ledger", wd, root, bevel=0.01)
    ledger_top = lambda x: surface(x, Y_W) - UNDER  # noqa: E731
    for n, x in enumerate((-1.5, -0.35, 0.8)):
        kit.box(f"ledger_strap_{n}", (0.07, 0.02, 0.3), (x, Y_W - 0.145, ledger_top(x) - 0.1), mat=iron,
                bevel=0.004, parent=root)
        for dz in (-0.08, 0.1):
            kit.cylinder(f"ledger_bolt_{n}_{dz}", 0.022, 0.03, (x, Y_W - 0.155, ledger_top(x) - 0.1 + dz),
                         (90, 0, 0), iron, segments=8, parent=root)

    # battens: one under every course, so missing shingles show them
    m = geo.Mesh()
    k = 0
    while True:
        y = Y_F + 0.04 + k * EXPOSURE
        if y > Y_W - 0.1:
            break
        hw = 0.026
        secs = []
        for x in _steps(X_L + 0.01, X_R - 0.02, 14):
            zt = surface(x, y) + rng.uniform(-0.002, 0.002)
            secs.append([(x, y - hw, zt - BATTEN_T), (x, y + hw, zt - BATTEN_T),
                         (x, y + hw, zt), (x, y - hw, zt)])
        m.loft(secs)
        k += 1
    m.finish("battens", wd, root)

    # fascia board along the eave, with one stretch rotted away
    for n, (xa, xb) in enumerate(((X_L + 0.02, EAVE_GAP[0]), (EAVE_GAP[1], X_R))):
        m = geo.Mesh()
        secs = []
        for x in _steps(xa, xb, 8):
            zt = surface(x, Y_F) + 0.02
            drop = 0.17 + 0.03 * math.sin(x * 5.0)
            secs.append([(x, Y_F - 0.035, zt - drop), (x, Y_F - 0.005, zt - drop),
                         (x, Y_F - 0.005, zt), (x, Y_F - 0.035, zt)])
        m.loft(secs)
        m.finish(f"fascia_{n}", wd, root, bevel=0.006)

    # barge board along the right edge
    m = geo.Mesh()
    secs = []
    for y in _steps(Y_F, Y_W - 0.05, 10):
        zt = surface(X_R, y) + 0.03
        secs.append([(X_R - 0.005, y, zt - 0.17), (X_R + 0.03, y, zt - 0.17),
                     (X_R + 0.03, y, zt), (X_R - 0.005, y, zt)])
    m.loft(secs)
    m.finish("barge_board", wd, root, bevel=0.008)

    # flashing board where the roof meets the tower
    m = geo.Mesh()
    secs = []
    for x in _steps(X_L + 0.02, X_R - 0.02, 12):
        z0 = surface(x, Y_W - 0.2) + 0.07
        z1 = surface(x, Y_W - 0.01) + 0.1
        secs.append([(x, Y_W - 0.24, z0), (x, Y_W - 0.01, z1), (x, Y_W - 0.01, z1 + 0.03),
                     (x, Y_W - 0.24, z0 + 0.03)])
    m.loft(secs)
    m.finish("flashing", wd, root, bevel=0.006)


def shingles(kit, mats, rng, root):
    """Split shingles in staggered, overlapping courses. Returns the shingle count."""
    wo, wd = mats["wood_old"], mats["wood_dark"]
    strips = {}
    dark = geo.Mesh()
    count = 0
    k = 0
    while True:
        base_y = Y_F + k * EXPOSURE
        if base_y > Y_W - 0.2:
            break
        x = X_L + (0.0 if k % 2 == 0 else rng.uniform(0.07, 0.14))
        while x < X_R - 0.03:
            w = rng.uniform(0.11, 0.21)
            gap = rng.uniform(0.004, 0.022)
            xl, xr = x, min(x + w, X_R)
            x += w + gap
            xc = (xl + xr) / 2
            y0 = base_y + rng.uniform(0.0, 0.035) + (rng.uniform(0.0, 0.09) if k == 0 else 0.0)
            length = SHINGLE_L + rng.uniform(-0.04, 0.04)
            if _in_zone(HOLES, xc, y0 + 0.3):
                continue
            if k <= 1 and EAVE_GAP[0] < xc < EAVE_GAP[1]:
                continue
            roll = rng.random()
            if roll < 0.035 and k > 0:
                continue                                    # lost
            lift = 0.045 + rng.uniform(-0.008, 0.01)
            if roll > 0.9:
                y0 += rng.uniform(0.05, 0.16)               # broken butt
            elif roll > 0.84 and k > 0:
                y0 -= rng.uniform(0.05, 0.12)               # slid down
                lift += 0.015
            elif roll > 0.79:
                lift += rng.uniform(0.015, 0.035)           # curled up
            if _in_zone(HOLES, xc, y0 + 0.3, 1.7) and rng.random() < 0.6:
                y0 += rng.uniform(0.06, 0.18)
            yt = min(y0 + length, Y_W - 0.03)
            if yt - y0 < 0.12:
                continue
            tb, tt = rng.uniform(0.028, 0.042), rng.uniform(0.008, 0.014)
            bl = rng.uniform(-0.015, 0.015)                  # ragged butt: left and right corners differ
            br = rng.uniform(-0.015, 0.015)
            roll_z = rng.uniform(-0.008, 0.008)

            def corner(xx, yy, dy, dz):
                f = (yy - y0) / max(yt - y0, 1e-3)
                return xx, yy + dy, surface(xx, yy + dy) + lift * (1 - f) + dz

            bottom = [corner(xl, y0, bl, -roll_z), corner(xr, y0, br, roll_z),
                      corner(xr, yt, 0, roll_z), corner(xl, yt, 0, -roll_z)]
            top = [(px, py, pz + (tb if i < 2 else tt)) for i, (px, py, pz) in enumerate(bottom)]
            wet = _in_zone(PATCHES, xc, y0 + 0.3) and rng.random() < 0.85
            if wet or rng.random() < 0.2:
                dark.prism(bottom, top)
            else:
                strips.setdefault(int((xc - X_L) / 0.2), geo.Mesh()).prism(bottom, top)
            count += 1
        k += 1
    for i, m in sorted(strips.items()):
        m.finish(f"shingles_{i}", wo, root)
    dark.finish("shingles_wet", wd, root)
    return count


def moss(kit, mats, rng, root):
    """Moss mats along the low edge, in the valley against the curtain and round the holes."""
    spots = [(-2.0 + 0.45 * i + rng.uniform(-0.15, 0.15), Y_F + rng.uniform(0.05, 0.4), 0.17) for i in range(10)
             if not EAVE_GAP[0] - 0.1 < -2.0 + 0.45 * i < EAVE_GAP[1] + 0.1]
    spots += [(X_L + rng.uniform(0.1, 0.4), rng.uniform(-1.7, 1.7), 0.2) for _ in range(5)]
    spots += [(HOLES[0][0] + rng.uniform(-0.6, 0.6), HOLES[0][1] + rng.uniform(-0.6, -0.3), 0.15) for _ in range(3)]
    spots += [(rng.uniform(-2.0, 2.2), rng.uniform(-1.4, 1.8), 0.13) for _ in range(5)]
    for n, (x, y, size) in enumerate(spots):
        if _in_zone(HOLES, x, y, 0.8) and rng.random() < 0.5:
            continue
        if TARP[0][0] - 0.1 < x < TARP[0][1] + 0.1 and TARP[1][0] - 0.1 < y < TARP[1][1] + 0.1:
            continue
        m = geo.Mesh()
        for _ in range(rng.randint(5, 9)):
            px = x + rng.uniform(-size, size) * 1.5
            py = y + rng.uniform(-size, size) * 0.9
            if not (X_L + 0.02 < px < X_R - 0.02):
                continue
            rr = rng.uniform(0.35, 0.8) * size
            m.dome((px, py, surface(px, py) + 0.035), (rr * 1.3, rr, rng.uniform(0.03, 0.06)), rng)
        m.finish(f"roof_moss_{n}", mats["moss"], root)


def tarp(kit, mats, rng, root):
    """Burlap sheet over the worst of the damage, roped down and weighted with stones."""
    (x0, x1), (y0, y1) = TARP
    nx, ny = 6, 5
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]

    def z(x, y):
        edge = min(x - x0, x1 - x, y - y0, y1 - y)
        lift = 0.1 * max(0.0, 1.0 - (x - x0) / 0.3) * max(0.0, 1.0 - (y - y0) / 0.3) ** 0.5   # one corner curls up
        return surface(x, y) + 0.075 + 0.02 * math.sin(x * 9.0) * math.cos(y * 7.0) - 0.018 * (edge < 0.12) + lift

    m = geo.Mesh()
    for i in range(nx):
        for j in range(ny):
            quad = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            m.prism([(a, b, z(a, b)) for a, b in quad], [(a, b, z(a, b) + 0.012) for a, b in quad])
    m.finish("tarp", mats["burlap"], root)
    # rope across the sheet, then stones on the corners and along the upper edge
    r = geo.Mesh()
    ym = (y0 + y1) / 2 + 0.05
    secs = []
    for x in [x0 - 0.1 + (x1 - x0 + 0.2) * i / 10 for i in range(11)]:
        zz = z(min(max(x, x0), x1), ym) + 0.014
        secs.append([(x, ym - 0.013, zz - 0.012), (x, ym + 0.013, zz - 0.012), (x, ym + 0.013, zz + 0.012),
                     (x, ym - 0.013, zz + 0.012)])
    r.loft(secs)
    r.finish("tarp_rope", mats["rope"], root)
    for n, (sx, sy) in enumerate(((x0 + 0.1, y0 + 0.12), (x1 - 0.1, y0 + 0.1), (x0 + 0.12, y1 - 0.1),
                                  (x1 - 0.1, y1 - 0.12), ((x0 + x1) / 2, y1 - 0.08))):
        kit.box(f"tarp_stone_{n}", (rng.uniform(0.14, 0.22), rng.uniform(0.11, 0.17), 0.09),
                (sx, sy, z(sx, sy) + 0.05), (rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(0, 180)),
                mats["stone_wall"], bevel=0.03, parent=root)


def eave_scraps(kit, mats, rng, root):
    """A split board hanging by one nail from the eave gap."""
    x = EAVE_GAP[0] + 0.08
    top = (x, Y_F - 0.03, surface(x, Y_F) - 0.02)
    kit.beam("hanging_board", top, (x + 0.1, Y_F - 0.3, top[2] - 0.5), (0.04, 0.2), mats["wood_dark"], bevel=0.005,
             roll_deg=8, parent=root)
