"""Hanging banner: wet red cloth on an iron rod, ringed tabs, torn swallowtail hem, raised crown.

Wall-mounted. The origin is the center of the wall plate (the wall is the XZ plane at
y = 0); +Y points into the wall, the rod stands 7 cm out from it and the cloth hangs in
front of the rod down to about z = -2.4.

The cloth is one subdivided sheet. It is gathered at six tabs that loop over the rod, so
the top edge sags in scallops between the rings. Wet cloth is heavy: folds hang straight
down from the rings, the hem swings out a little in the wind, and the lower edge is cut
into a swallowtail with ragged teeth and two gashes. The crown and chevron are separate
thicker patches that follow the folds.
"""

import math

import bmesh

LIGHTS = []

WIDTH, HEIGHT = 0.9, 2.4
NX, NZ = 48, 110
NOTCH = 0.38                 # depth of the swallowtail cut at x = 0
ROD_Y = -0.07                # rod axis, in front of the wall
ROD_R = 0.022
TAB_R = 0.032                # tab and ring radius around the rod
CLOTH_Y = ROD_Y - 0.030      # cloth plane at the rod
CLOTH_T = 0.008
RING_DX = 0.144
RINGS = [(i - 2.5) * RING_DX for i in range(6)]
TOP = -0.035                 # top edge of the cloth below the rod, before the scallop sag

# painted shapes as (points in x/z meters, convex faces by point index)
CROWN = ([(-0.21, -0.10), (0.21, -0.10), (0.115, -0.01), (-0.115, -0.01),
          (0.23, 0.20), (0.0, 0.29), (-0.23, 0.20)],
         [(0, 1, 2, 3), (1, 4, 2), (2, 5, 3), (3, 6, 0)])
CHEVRON = ([(-0.19, -0.16), (0.0, -0.31), (0.19, -0.16), (0.19, -0.225), (0.0, -0.375),
            (-0.19, -0.225)],
           [(0, 1, 4, 5), (1, 2, 3, 4)])


def _smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _cloth_shape(rng):
    """Returns pos(x, z) -> (x, y, z) for a point on the flat cloth, plus the hem line."""
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(4)]
    k1, k2, k0 = 2 * math.pi / 0.29, 2 * math.pi / 0.185, 2 * math.pi / RING_DX

    def pos(x, z):
        s = min(max(-z / HEIGHT, 0.0), 1.0)
        # wind: the hem swings out and drifts sideways, the rod end stays put
        sway = 0.055 * s ** 1.7
        xs = x + 0.035 * s ** 1.5 * math.sin(ph[3])
        # folds hang straight; they grow in over the first half meter below the rings
        grow = min(1.0, max(0.0, -z - 0.03) / 0.5)
        grow = grow * grow * (3 - 2 * grow)
        drift = 0.18 * s
        f = (math.cos(k1 * xs + ph[0] + drift) + 0.5 * math.cos(k2 * xs + ph[1] - 1.3 * drift)
             + 0.25 * math.cos(2 * k1 * xs + ph[2]))
        fold = 0.019 * grow * f
        # gathered at the rings: belly out between them, pinned at the tabs
        gather = -0.014 * (1 - math.cos(k0 * (xs - RINGS[0]))) * math.exp(-max(-z, 0.0) / 0.28)
        # the weight of the wet hem pulls the cloth taut: folds ease off near the bottom
        fold *= 1.0 - 0.35 * s ** 2
        return xs, CLOTH_Y - sway + fold + gather, z

    return pos


def _hem(rng):
    """Bottom edge z(x): swallowtail cut, ragged teeth, two gashes where the cloth has torn up."""
    cols = NX + 1
    teeth = [rng.uniform(0.0, 0.035) for _ in range(cols)]
    for _ in range(2):
        c = rng.randrange(6, cols - 6)
        depth = rng.uniform(0.12, 0.24)
        for k in range(-3, 4):
            teeth[c + k] += depth * (1 - abs(k) / 3.5) ** 1.2
    # one long torn strip hangs lower on a side
    side = rng.choice((-1, 1))

    def z_bottom(i):
        x = -WIDTH / 2 + WIDTH * i / NX
        z = -HEIGHT + NOTCH * (1 - abs(x) / (WIDTH / 2)) ** 1.15
        z += teeth[i]
        if side * x > 0.33:
            z -= 0.07
        return z

    return z_bottom


def _top(x):
    """Top edge: sags in scallops between the rings."""
    return TOP - 0.03 * math.sin(math.pi * (x - RINGS[0]) / RING_DX) ** 2


def _cloth(kit, mats, rng, root, pos):
    z_bottom = _hem(rng)
    verts, faces = [], []
    for j in range(NZ + 1):
        v = j / NZ
        for i in range(NX + 1):
            x = -WIDTH / 2 + WIDTH * i / NX
            z0, z1 = _top(x), z_bottom(i)
            verts.append(pos(x, z0 + (z1 - z0) * v))
    for j in range(NZ):
        for i in range(NX):
            a = j * (NX + 1) + i
            faces.append((a, a + 1, a + NX + 2, a + NX + 1))
    ob = kit.mesh("cloth", verts, faces, mat=mats["cloth_red"], parent=root)
    kit.solidify(ob, CLOTH_T).modifiers[-1].offset = 0.0
    return _smooth(ob)


def _decal(kit, name, shape, origin, scale, pos, mat, parent):
    """Painted patch: a thicker piece of the cloth surface, raised in front of it."""
    points, polys = shape
    bm = bmesh.new()
    vs = [bm.verts.new((origin[0] + x * scale, 0.0, origin[1] + z * scale)) for x, z in points]
    for poly in polys:
        bm.faces.new([vs[i] for i in poly])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
    verts = []
    for v in bm.verts:
        x, y, z = pos(v.co.x, v.co.z)
        verts.append((x, y - CLOTH_T / 2 - 0.0045, z))
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    ob = kit.mesh(name, verts, faces, mat=mat, parent=parent)
    kit.solidify(ob, 0.007).modifiers[-1].offset = 0.0
    return _smooth(ob)


def _tab(kit, mats, rng, root, x, pos):
    """Cloth strip sewn on the front of the cloth, over the rod and down the back."""
    pts = []
    xc, yc, zc = pos(x, -0.16)
    pts.append((yc - CLOTH_T - 0.002, zc))
    pts.append((yc - CLOTH_T - 0.002, -0.07))
    for a in (-35, 0, 35, 70, 90, 110, 145, 180, 215):
        r = math.radians(a)
        pts.append((ROD_Y - TAB_R * math.cos(r), TAB_R * math.sin(r)))
    pts.append((ROD_Y + TAB_R, -0.085))
    hw = 0.026
    verts, faces = [], []
    for k, (y, z) in enumerate(pts):
        verts.append((x - hw, y, z))
        verts.append((x + hw, y, z))
        if k:
            a = 2 * (k - 1)
            faces.append((a, a + 1, a + 3, a + 2))
    ob = kit.mesh("tab", verts, faces, mat=mats["cloth_red"], parent=root)
    kit.solidify(ob, 0.006).modifiers[-1].offset = 0.0
    return _smooth(ob)


def build(kit, mats, rng):
    root = kit.group("banner")
    iron = mats["iron"]
    pos = _cloth_shape(rng)

    _cloth(kit, mats, rng, root, pos)
    for x in RINGS:
        _tab(kit, mats, rng, root, x, pos)
        kit.torus("ring", TAB_R + 0.013, 0.0055, (x, ROD_Y, -0.004), rot_deg=(0, 90, rng.uniform(-8, 8)),
                  mat=iron, major_segments=20, minor_segments=5, parent=root)

    # emblem: crown over a chevron, raised patches
    _decal(kit, "crown", CROWN, (0.0, -0.85), 1.25, pos, mats["cloth_emblem"], root)
    _decal(kit, "chevron", CHEVRON, (0.0, -0.85), 1.25, pos, mats["cloth_emblem"], root)

    # rod with collars, ball finials and spikes
    kit.cylinder("rod", ROD_R, 1.14, (0, ROD_Y, 0), rot_deg=(0, 90, 0), mat=iron, segments=12, parent=root)
    for side, name in ((1, "r"), (-1, "l")):
        kit.cylinder(f"collar_{name}", 0.032, 0.025, (side * 0.545, ROD_Y, 0), rot_deg=(0, 90, 0),
                     mat=iron, segments=12, parent=root)
        kit.sphere(f"finial_{name}", 0.038, (side * 0.585, ROD_Y, 0), mat=iron, segments=10, parent=root)
        kit.cylinder(f"spike_{name}", 0.022, 0.09, (side * 0.665, ROD_Y, 0), rot_deg=(0, side * 90, 0),
                     mat=iron, segments=8, radius_top=0.0, parent=root)

    # wall mounts: a plate and an arm at the center and near each end
    for x, name in ((0.0, "c"), (0.5, "r"), (-0.5, "l")):
        kit.box(f"plate_{name}", (0.12, 0.02, 0.12), (x, -0.01, 0), mat=iron, bevel=0.004, parent=root)
        kit.beam(f"arm_{name}", (x, -0.02, 0), (x, ROD_Y, 0), section=(0.035, 0.035), mat=iron,
                 bevel=0.004, parent=root)
        for sx in (-1, 1):
            for sz in (-1, 1):
                kit.cylinder(f"bolt_{name}", 0.008, 0.008, (x + sx * 0.04, -0.022, sz * 0.04),
                             rot_deg=(90, 0, 0), mat=iron, segments=6, parent=root)
    return root
