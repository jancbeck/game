"""Burlap grain sacks: a cluster of two to four, lumpy, with tied tops.

A full sack stands 0.9 m tall and about 0.52 m wide. One slumps against it, a
half-empty one lies on its side in front, and sometimes another lies across
that one. Each sack is one smooth mesh with a rope tie and a loose cord end.
The standing sack is at the origin; the cluster is about 1.6 x 1.3 m.
"""

import math

from mathutils import Euler, Vector

# (height fraction, radius factor): flat foot, belly, pinched neck, flared top
PROFILE = ((0.0, 0.78), (0.04, 0.95), (0.12, 1.0), (0.35, 1.02), (0.55, 0.93), (0.66, 0.68),
           (0.73, 0.30), (0.77, 0.20), (0.82, 0.30), (0.9, 0.52), (0.97, 0.58), (1.0, 0.50))
NECK_U = 0.77
RINGS, SEGS = 24, 20


def _profile(u):
    for (u0, r0), (u1, r1) in zip(PROFILE, PROFILE[1:]):
        if u <= u1:
            t = 0.5 - 0.5 * math.cos(math.pi * (u - u0) / (u1 - u0))
            return r0 + (r1 - r0) * t
    return PROFILE[-1][1]


def _smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _sack_mesh(rng, h, rx, ry, bend):
    p = [rng.uniform(0, 2 * math.pi) for _ in range(5)]
    verts, faces, rows = [], [], []
    for k in range(RINGS + 1):
        u = k / RINGS
        pr = _profile(u)
        neck = math.exp(-((u - NECK_U) / 0.09) ** 2)
        aspect = ry / rx + (1 - ry / rx) * neck      # the section turns round at the tie
        cx = bend * u * u
        frill = _smooth(0.78, 1.0, u)
        row = []
        for i in range(SEGS):
            a = 2 * math.pi * i / SEGS
            lump = (1 + 0.06 * math.sin(2 * a + p[0] + 5 * u) + 0.05 * math.sin(3 * a + p[1] - 7 * u)
                    + 0.025 * math.sin(5 * a + p[2] + 11 * u) + frill * 0.14 * math.sin(6 * a + p[3]))
            lump = 1 + (lump - 1) * (1 - 0.8 * neck)
            r = rx * pr * lump
            z = u * h + frill * rng.uniform(-0.02, 0.02)
            row.append(len(verts))
            verts.append((cx + r * math.cos(a), r * aspect * math.sin(a), z))
        rows.append(row)
    for k in range(RINGS):
        for i in range(SEGS):
            n = (i + 1) % SEGS
            faces.append((rows[k][i], rows[k][n], rows[k + 1][n], rows[k + 1][i]))
    bottom, top = len(verts), len(verts) + 1
    verts += [(0, 0, 0), (bend, 0, h - 0.03)]
    for i in range(SEGS):
        n = (i + 1) % SEGS
        faces.append((bottom, rows[0][n], rows[0][i]))
        faces.append((top, rows[-1][i], rows[-1][n]))
    return verts, faces


def _sack(kit, mats, rng, root, name, loc, yaw, tilt, h, rx, ry, bend, lift=0.0):
    """One sack. `tilt` (x, y) degrees is applied before `yaw`; it rests on Z = 0 plus `lift`."""
    verts, faces = _sack_mesh(rng, h, rx, ry, bend)
    g = kit.group(name, (loc[0], loc[1], 0), parent=root)
    g.rotation_euler = Euler([math.radians(a) for a in (tilt[0], tilt[1], yaw)])
    rot = g.rotation_euler.to_matrix()
    g.location.z = -min((rot @ Vector(v)).z for v in verts) + lift - 0.004
    ob = kit.mesh(f"{name}_body", verts, faces, mat=mats["burlap"], parent=g)
    for poly in ob.data.polygons:
        poly.use_smooth = True

    # two turns of rope at the neck and a loose end
    r_tie = rx * _profile(NECK_U) + 0.004
    cx, z = bend * NECK_U ** 2, NECK_U * h
    for n, dz in enumerate((-0.014, 0.014)):
        kit.torus(f"{name}_tie_{n}", r_tie, 0.011, (cx, 0, z + dz), mat=mats["rope"],
                  major_segments=14, parent=g)
    kit.beam(f"{name}_cord", (cx + r_tie, 0.0, z), (cx + r_tie + 0.04, 0.03, z - 0.14), (0.011, 0.011),
             mats["rope"], parent=g)
    return g


def build(kit, mats, rng):
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    root = kit.group("sacks")
    side = rng.choice((-1, 1))

    _sack(kit, mats, rng, root, "sack_stand", (0, 0), j(25), (j(2), j(2)),
          0.9 + j(0.04), 0.26 + j(0.02), 0.16 + j(0.015), j(0.05))
    # settled, half-empty, leaning toward the standing one
    _sack(kit, mats, rng, root, "sack_slump", (side * 0.58, 0.06 + j(0.04)), j(15),
          (j(3), -side * (24 + j(4))), 0.72 + j(0.04), 0.30, 0.19, -side * 0.1)
    # lying on its side in front
    _sack(kit, mats, rng, root, "sack_lying", (-side * 0.15, -0.58), rng.choice((-1, 1)) * (30 + j(20)),
          (90, 0), 0.82 + j(0.05), 0.26, 0.15, j(0.05))
    if rng.random() < 0.55:
        _sack(kit, mats, rng, root, "sack_top", (-side * 0.1, -0.52), 100 + j(30), (90, 0),
              0.7 + j(0.05), 0.24, 0.14, j(0.04), lift=0.25)
    return root
