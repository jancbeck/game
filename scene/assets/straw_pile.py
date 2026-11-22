"""Loose wet straw: a low lumpy heap, strands draped over it and strewn around.

The heap is about 1.2 m across and 0.15 m high. About 500 thin ribbon strands
(2 to 3 cm wide, 12 to 50 cm long) follow the heap surface, a few stick up,
and a loose scatter plus small flattened clumps trail off onto the floor.
Everything is two meshes in `straw`. Heap center at the origin.
"""

import math

HEAP_STRANDS = 380
SCATTER_STRANDS = 90
CLUMPS = 12


def _ribbon(rng, hfun, x, y, yaw, length, nseg, width, lift, verts, faces):
    pts = []
    step = length / nseg
    for k in range(nseg + 1):
        t = k / nseg
        pts.append((x, y, hfun(x, y) + 0.006 + rng.uniform(0, 0.006) + lift * t * t))
        yaw += rng.uniform(-0.25, 0.25)
        x += math.cos(yaw) * step
        y += math.sin(yaw) * step
    roll = rng.uniform(-0.7, 0.7)
    base = len(verts)
    for k, (px, py, pz) in enumerate(pts):
        # width direction: horizontal and across the strand, rolled a little off the ground
        d = pts[min(k + 1, nseg)], pts[max(k - 1, 0)]
        ang = math.atan2(d[0][1] - d[1][1], d[0][0] - d[1][0])
        wx, wy, wz = -math.sin(ang) * math.cos(roll), math.cos(ang) * math.cos(roll), math.sin(roll)
        w = width / 2 * (1 - 0.6 * k / nseg)
        verts.append((px + wx * w, py + wy * w, pz + wz * w))
        verts.append((px - wx * w, py - wy * w, pz - wz * w))
    for k in range(nseg):
        a = base + 2 * k
        faces.append((a, a + 1, a + 3, a + 2))


def build(kit, mats, rng):
    root = kit.group("straw_pile")
    R = rng.uniform(0.45, 0.65)
    H = rng.uniform(0.11, 0.17)
    ex = rng.uniform(1.0, 1.25)
    yaw0 = rng.uniform(0, math.pi)
    c0, s0 = math.cos(yaw0), math.sin(yaw0)
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(2)]

    def hfun(x, y):
        u = (x * c0 + y * s0) / (R * ex)
        v = (-x * s0 + y * c0) / (R / ex)
        d2 = u * u + v * v
        if d2 >= 1.0:
            return 0.0
        return H * (1 - d2) ** 0.7 + 0.012 * math.sin(9 * x + ph[0]) * math.sin(8 * y + ph[1]) * (1 - d2)

    # heap body: polar grid over the dome footprint, ragged at the rim
    verts, faces = [], []
    rhos = (0.0, 0.28, 0.52, 0.74, 0.9, 1.0)
    segs = 18
    rows = []
    for rho in rhos:
        row = []
        for i in range(segs if rho else 1):
            a = 2 * math.pi * i / segs
            rr = rho * (1 + (0.1 * rng.uniform(-1, 1) if rho == 1.0 else 0))
            lx, ly = rr * R * ex * math.cos(a), rr * R / ex * math.sin(a)
            x, y = lx * c0 - ly * s0, lx * s0 + ly * c0
            row.append(len(verts))
            verts.append((x, y, hfun(x, y) if rho < 1 else 0.0))
        rows.append(row)
    for i in range(segs):
        n = (i + 1) % segs
        faces.append((rows[0][0], rows[1][i], rows[1][n]))
        for k in range(1, len(rhos) - 1):
            faces.append((rows[k][i], rows[k + 1][i], rows[k + 1][n], rows[k][n]))
    kit.mesh("heap", verts, faces, mat=mats["straw"], parent=root)

    sv, sf = [], []

    def point_in_heap(scale):
        a = rng.uniform(0, 2 * math.pi)
        rr = math.sqrt(rng.random()) * scale
        lx, ly = rr * R * ex * math.cos(a), rr * R / ex * math.sin(a)
        return lx * c0 - ly * s0, lx * s0 + ly * c0

    for _ in range(HEAP_STRANDS):
        x, y = point_in_heap(0.95)
        lift = rng.uniform(0.02, 0.05) if rng.random() < 0.08 else 0.0
        _ribbon(rng, hfun, x, y, rng.uniform(0, 2 * math.pi), rng.uniform(0.18, 0.45), 4,
                rng.uniform(0.018, 0.034), lift, sv, sf)
    for _ in range(SCATTER_STRANDS):
        a = rng.uniform(0, 2 * math.pi)
        d = R * rng.uniform(0.8, 1.6)
        x, y = d * math.cos(a), d * math.sin(a) * 0.8
        _ribbon(rng, hfun, x, y, a + rng.uniform(-0.8, 0.8), rng.uniform(0.12, 0.3), 3,
                rng.uniform(0.016, 0.028), 0.0, sv, sf)
    for _ in range(CLUMPS):
        a = rng.uniform(0, 2 * math.pi)
        d = R * rng.uniform(0.9, 1.8)
        cx, cy, yaw = d * math.cos(a), d * math.sin(a) * 0.8, rng.uniform(0, math.pi)
        for m in range(6):
            off = (m - 2.5) * 0.022
            _ribbon(rng, hfun, cx - math.sin(yaw) * off, cy + math.cos(yaw) * off,
                    yaw + rng.uniform(-0.1, 0.1), rng.uniform(0.25, 0.4), 3, 0.028, 0.0, sv, sf)
    kit.mesh("strands", sv, sf, mat=mats["straw"], parent=root)
    return root
