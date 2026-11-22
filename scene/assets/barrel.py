"""Oak barrel: lathe-turned fluted staves, three iron hoops, plank-seamed lid.

0.62 m wide at the belly, 0.9 m tall, upright on Z = 0.
"""

import math

HEIGHT = 0.9
R_END = 0.265
R_BELLY = 0.300
STAVES = 20
LEVELS = (0.0, 0.07, 0.18, 0.31, 0.45, 0.59, 0.72, 0.83, 0.9)
RIM_DROP = 0.04          # the lid sits this far below the rim
HOOPS = (0.11, 0.45, 0.79)


def _radius(z):
    t = 2 * z / HEIGHT - 1
    return R_END + (R_BELLY - R_END) * (1 - t * t)


def _staves(kit, mat, parent):
    """One closed mesh: each stave has a raised center ridge between two edge rows."""
    verts, faces = [], []
    edge, mid = [], []
    for z in LEVELS:
        r = _radius(z)
        edge.append([])
        mid.append([])
        for i in range(STAVES):
            a0 = 2 * math.pi * i / STAVES
            a1 = 2 * math.pi * (i + 0.5) / STAVES
            edge[-1].append(len(verts))
            verts.append((0.975 * r * math.cos(a0), 0.975 * r * math.sin(a0), z))
            mid[-1].append(len(verts))
            verts.append((r * math.cos(a1), r * math.sin(a1), z))
    for k in range(len(LEVELS) - 1):
        for i in range(STAVES):
            n = (i + 1) % STAVES
            faces.append((edge[k][i], mid[k][i], mid[k + 1][i], edge[k + 1][i]))
            faces.append((mid[k][i], edge[k][n], edge[k + 1][n], mid[k + 1][i]))
    # bottom cap
    c = len(verts)
    verts.append((0, 0, 0))
    ring = [v for i in range(STAVES) for v in (edge[0][i], mid[0][i])]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        faces.append((c, a, b))
    # top: inner ring just below the rim, then a fan
    z_in = HEIGHT - RIM_DROP
    top = [v for i in range(STAVES) for v in (edge[-1][i], mid[-1][i])]
    inner = []
    for v in top:
        x, y, _ = verts[v]
        inner.append(len(verts))
        verts.append((0.93 * x, 0.93 * y, z_in))
    for n in range(len(top)):
        m = (n + 1) % len(top)
        faces.append((top[n], top[m], inner[m], inner[n]))
    c2 = len(verts)
    verts.append((0, 0, z_in))
    for a, b in zip(inner, inner[1:] + inner[:1]):
        faces.append((c2, a, b))
    return kit.mesh("staves", verts, faces, mat=mat, parent=parent, bevel=0.0)


def build(kit, mats, rng):
    root = kit.group("barrel")
    _staves(kit, mats["wood_old"], root)

    for n, z in enumerate(HOOPS):
        tilt = (kit.jitter(rng, 1.5), kit.jitter(rng, 1.5), 0)
        kit.torus(f"hoop_{n}", _radius(z) + 0.004, 0.02, (0, 0, z), tilt, mats["iron"],
                  major_segments=32, parent=root)

    # lid with plank seams
    lid_r = 0.93 * R_END - 0.004
    z_lid = HEIGHT - RIM_DROP + 0.015
    kit.cylinder("lid", lid_r, 0.03, (0, 0, z_lid), mat=mats["wood_old"], segments=20,
                 bevel=0.006, parent=root)
    for n, y in enumerate((-0.12, 0.0, 0.12)):
        chord = 2 * math.sqrt(lid_r ** 2 - y ** 2) - 0.01
        kit.box(f"seam_{n}", (chord, 0.012, 0.006), (0, y, z_lid + 0.015), mat=mats["wood_dark"],
                parent=root)
    return root
