"""Three tools leaning side by side: a pitchfork, a shovel and a twig broom.

They lean toward +Y, so the tops touch a wall that is 0.36 m behind the
origin (place the prop with its +Y side to the wall). The bases stand on
Z = 0 and are spread over about 0.8 m of the wall. The pitchfork stands tines
up, the shovel blade down, the broom bristles down; the highest point of each
is about 1.4 to 1.95 m.
"""

import math

LEAN_TOP_Y = 0.34


def _plate(kit, name, outline, thick, mat, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Flat metal plate from a convex (x, z) outline, `thick` along Y."""
    n = len(outline)
    verts = [(x, -thick / 2, z) for x, z in outline] + [(x, thick / 2, z) for x, z in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        k = (i + 1) % n
        faces.append((i, k, n + k, n + i))
    return kit.mesh(name, verts, faces, loc, rot, mat, parent)


def _tilted(kit, name, root, x, top_z, yaw, rng):
    g = kit.group(name, (x, 0, 0), parent=root)
    tilt = math.degrees(math.asin(LEAN_TOP_Y / top_z))
    g.rotation_euler = (math.radians(-tilt), 0, math.radians(yaw))
    return g


def _pitchfork(kit, mats, rng, root, x):
    wo, iron = mats["wood_old"], mats["iron"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    g = _tilted(kit, "pitchfork", root, x, 1.95, j(3), rng)
    L = 1.5
    kit.cylinder("fork_shaft", 0.017, L, (0, 0, L / 2), mat=wo, segments=8, parent=g)
    kit.cylinder("fork_socket", 0.017, 0.14, (0, 0, L + 0.03), mat=iron, segments=8, radius_top=0.024,
                 parent=g)
    kit.box("fork_crown", (0.23, 0.022, 0.03), (0, 0, L + 0.11), mat=iron, bevel=0.004, parent=g)
    for n, tx in enumerate((-0.1, 0.0, 0.1)):
        kit.cylinder(f"tine_{n}", 0.011, 0.34, (tx, 0, L + 0.27), (0, tx * 25, 0), iron, segments=5,
                     radius_top=0.003, parent=g)
    return g


def _shovel(kit, mats, rng, root, x):
    wo, iron = mats["wood_old"], mats["iron"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    g = _tilted(kit, "shovel", root, x, 1.42, j(3), rng)
    top = 0.28
    outline = [(0, 0), (0.04, 0.015), (0.11, 0.1), (0.125, 0.2), (0.12, top),
               (-0.12, top), (-0.125, 0.2), (-0.11, 0.1), (-0.04, 0.015)]
    pivot = kit.group("blade_pivot", (0, 0, top), parent=g)
    pivot.rotation_euler = (math.radians(9), 0, 0)
    _plate(kit, "blade", [(px, pz - top) for px, pz in outline], 0.009, iron, pivot)
    kit.cylinder("shovel_socket", 0.02, 0.16, (0, 0, top + 0.02), mat=iron, segments=8, radius_top=0.027,
                 parent=g)
    shaft_top = 1.28
    kit.cylinder("shovel_shaft", 0.0165, shaft_top - top, (0, 0, (shaft_top + top) / 2), mat=wo,
                 segments=8, parent=g)
    # D grip
    for sx in (-1, 1):
        kit.beam(f"grip_side_{sx}", (sx * 0.1, 0, shaft_top - 0.01), (sx * 0.1, 0, shaft_top + 0.14),
                 (0.03, 0.03), wo, bevel=0.006, parent=g)
    kit.beam("grip_bar", (-0.115, 0, shaft_top + 0.14), (0.115, 0, shaft_top + 0.14), (0.03, 0.03), wo,
             bevel=0.006, parent=g)
    kit.beam("grip_base", (-0.115, 0, shaft_top - 0.01), (0.0, 0, shaft_top - 0.01), (0.03, 0.03), wo,
             bevel=0.006, parent=g)
    return g


def _broom(kit, mats, rng, root, x):
    wo, straw, rope = mats["wood_old"], mats["straw"], mats["rope"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    g = _tilted(kit, "broom", root, x, 1.55, j(3), rng)
    kit.cylinder("broom_shaft", 0.014, 1.2, (0, 0, 0.95), mat=wo, segments=8, parent=g)
    kit.cylinder("broom_core", 0.078, 0.42, (0, 0, 0.36), mat=straw, segments=12, radius_top=0.04,
                 parent=g)
    for n in range(26):
        a = 2 * math.pi * n / 26 + j(0.1)
        r1 = rng.uniform(0.1, 0.15)
        kit.beam(f"twig_{n}", (0.065 * math.cos(a), 0.065 * math.sin(a), 0.3),
                 (r1 * math.cos(a), r1 * math.sin(a), rng.uniform(0.0, 0.06)), (0.012, 0.006), straw,
                 roll_deg=math.degrees(a), parent=g)
    for n, z in enumerate((0.34, 0.45)):
        kit.torus(f"binding_{n}", 0.062 - 0.012 * n, 0.01, (0, 0, z), mat=rope, major_segments=12,
                  parent=g)
    return g


def build(kit, mats, rng):
    root = kit.group("tools")
    spread = 0.28
    order = [_pitchfork, _shovel, _broom]
    rng.shuffle(order)
    for n, fn in enumerate(order):
        fn(kit, mats, rng, root, (n - 1) * spread + kit.jitter(rng, 0.03))
    return root
