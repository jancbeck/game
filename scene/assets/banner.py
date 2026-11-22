"""Hanging banner on an iron rod: red swallowtail cloth with a pale crown emblem.

Wall-mounted: the origin is the rod center on the wall surface (XZ plane at y = 0),
the banner sticks out toward -Y and hangs down to z = -2.4.
"""

import math

import bmesh

LIGHTS = []

WIDTH, HEIGHT = 0.9, 2.4
NX, NZ = 8, 24               # cloth grid cells; NX is even so a column sits on x = 0
NOTCH = 0.38                 # depth of the swallowtail cut at x = 0
CLOTH_Y = -0.05              # resting distance of the cloth from the wall
ROD_Y = -0.065

# painted shapes as (points in x/z meters, convex faces by point index)
CROWN = ([(-0.21, -0.10), (0.21, -0.10), (0.115, -0.01), (-0.115, -0.01),
          (0.23, 0.20), (0.0, 0.29), (-0.23, 0.20)],
         [(0, 1, 2, 3), (1, 4, 2), (2, 5, 3), (3, 6, 0)])
CHEVRON = ([(-0.19, -0.16), (0.0, -0.31), (0.19, -0.16), (0.19, -0.225), (0.0, -0.375),
            (-0.19, -0.225)],
           [(0, 1, 4, 5), (1, 2, 3, 4)])


def _decal(kit, name, shape, origin, scale, cloth_y, mat, parent):
    """Flat painted shape that follows the cloth surface, floating just in front of it."""
    points, polys = shape
    bm = bmesh.new()
    vs = [bm.verts.new((origin[0] + x * scale, 0.0, origin[1] + z * scale)) for x, z in points]
    for poly in polys:
        bm.faces.new([vs[i] for i in poly])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    verts = [(v.co.x, cloth_y(v.co.x, v.co.z) - 0.022, v.co.z) for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return kit.mesh(name, verts, faces, mat=mat, parent=parent)


def build(kit, mats, rng):
    root = kit.group("banner")
    iron = mats["iron"]
    phase = rng.uniform(0, 2 * math.pi)

    def cloth_y(x, z):
        """Gentle wave that grows from nothing at the rod to full strength lower down."""
        ramp = min(1.0, -z / 0.7)
        wave = 0.6 * math.sin(4.6 * x + 1.4 * z + phase) + 0.4 * math.sin(9.0 * x - 2.2 * z + 2 * phase)
        return CLOTH_Y - 0.032 * ramp * wave

    # cloth: quad grid whose bottom edge dips to a swallowtail
    verts, faces = [], []
    for j in range(NZ + 1):
        v = j / NZ
        for i in range(NX + 1):
            x = -WIDTH / 2 + WIDTH * i / NX
            z_bottom = -HEIGHT + NOTCH * (1 - abs(x) / (WIDTH / 2))
            z = z_bottom * v
            verts.append((x, cloth_y(x, z), z))
    for j in range(NZ):
        for i in range(NX):
            a = j * (NX + 1) + i
            faces.append((a, a + 1, a + NX + 2, a + NX + 1))
    cloth = kit.mesh("cloth", verts, faces, mat=mats["cloth_red"], parent=root)
    kit.solidify(cloth, 0.012)

    # painted emblem: crown over a chevron
    _decal(kit, "crown", CROWN, (0.0, -0.85), 1.25, cloth_y, mats["cloth_emblem"], root)
    _decal(kit, "chevron", CHEVRON, (0.0, -0.85), 1.25, cloth_y, mats["cloth_emblem"], root)

    # rod pocket sewn around the rod, rod, finials
    kit.cylinder("sleeve", 0.04, WIDTH - 0.04, (0, ROD_Y + 0.005, 0), rot_deg=(0, 90, 0),
                 mat=mats["cloth_red"], segments=10, parent=root)
    kit.cylinder("rod", 0.022, 1.14, (0, ROD_Y, 0), rot_deg=(0, 90, 0), mat=iron, segments=10,
                 parent=root)
    for side, name in ((1, "r"), (-1, "l")):
        kit.sphere(f"finial_{name}", 0.04, (side * 0.58, ROD_Y, 0), mat=iron, segments=10,
                   parent=root)
        kit.cylinder(f"spike_{name}", 0.026, 0.08, (side * 0.65, ROD_Y, 0),
                     rot_deg=(0, side * 90, 0), mat=iron, segments=8, radius_top=0.0, parent=root)

    # wall mounts: one at the rod center, one near each end
    for x, name in ((0.0, "c"), (0.5, "r"), (-0.5, "l")):
        kit.box(f"plate_{name}", (0.12, 0.02, 0.12), (x, -0.01, 0), mat=iron, bevel=0.004,
                parent=root)
        kit.beam(f"arm_{name}", (x, -0.02, 0), (x, ROD_Y, 0), section=(0.035, 0.035), mat=iron,
                 bevel=0.004, parent=root)
    return root
