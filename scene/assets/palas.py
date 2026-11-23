"""The commander's hall (palas): a stone range on the cliff edge at the south-west corner.

Why here: the south side of the castle rock is a cliff (see scene/terrain.py), so it needs no
curtain, only the breast-high parapet, and the one comfortable building of the outpost can stand on
the edge, with its big windows on the cliff side where no attacker can reach them. It is the
commander's quarters and the garrison's hall, so it is built better than the rest: dressed quoins
and window cases, two-light windows, a fireplace with an outside chimney stack, and a shingled roof
instead of planks. At dusk nobody is in it yet: no window is lit and the hearth is cold.

It stands on the rock shoulder south of the parapet, one storey below the courtyard: the hall floor
is at z = -3, level with the rock, and the roof rises only 3 m above the courtyard. So the parapet
stays in front of it, and the main camera sees just the ridge at the bottom edge of its frame. It is
entered from the courtyard through a doorway in the parapet near the west curtain, under a small
stair hood that covers the stair down into the hall.

Origin on the south parapet's center line at its west end (world -10.4, -12.9), at yard level, turned
like the parapet (rot_z 10.65). Local +X runs east along the parapet, -Y is the cliff side.

- Footprint 8.5 m (x -2.0 to 6.5) by 5.6 m (y -0.42, the back of the parapet, to -6.0); the west
  wall butts against the south end of the west curtain.
- Hall 3.6 m high (z -3.0 to the eaves at 0.6), an attic under the roof, ridge at about 3.1 m.
- The cliff-side wall and the gables are founded on the rock face; the back wall stands on the
  rock under the courtyard floor.
"""

import math

LIGHTS = []

X0, X1 = -2.0, 6.5            # local x extent
Y_YARD, Y_CLIFF = -0.42, -6.0  # outer faces
WALL = 0.8
FLOOR = -3.0                  # hall floor, on the rock
EAVE = 0.6
PITCH = math.radians(42)
OVERHANG = 0.35
FOUND_CLIFF = -9.0            # foot of the cliff-side wall and the gables, in the rock face
FOUND_YARD = -6.5
CHIMNEY_X = 2.6
WINDOWS_CLIFF = (0.6, 4.6)    # x of the two-light hall windows on the cliff side
WINDOW_Z = (FLOOR + 1.1, FLOOR + 2.65)
HOOD_X = (0.45, 1.55)         # the stair hood behind the doorway in the parapet


def _cut(kit, ob, name, size, loc):
    c = kit.box(f"cut_{name}", size, loc)
    c.parent = ob.parent
    mod = ob.modifiers.new(name, "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = c
    c.hide_render = True
    c.display_type = "WIRE"


def _window(kit, mats, dressed, root, name, x, y_face, out, two_light=True, z=WINDOW_Z):
    """Stone window case on a wall face at local x; `out` is +1 or -1, the face's outward y direction."""
    z0, z1 = z
    w = 1.0 if two_light else 0.55
    # case: jambs, head and a projecting sill
    for side in (-1, 1):
        kit.box(f"{name}_jamb_{side}", (0.16, 0.12, z1 - z0 + 0.1), (x + side * (w / 2 + 0.08), y_face + out * 0.04,
                (z0 + z1) / 2), mat=dressed, bevel=0.01, parent=root)
    kit.box(f"{name}_head", (w + 0.36, 0.14, 0.2), (x, y_face + out * 0.05, z1 + 0.1), mat=dressed, bevel=0.01,
            parent=root)
    kit.box(f"{name}_sill", (w + 0.4, 0.22, 0.09), (x, y_face + out * 0.09, z0 - 0.045), mat=dressed, bevel=0.01,
            parent=root)
    # leaded glazing set back in the opening, dark with no one inside
    kit.box(f"{name}_glass", (w, 0.03, z1 - z0), (x, y_face - out * 0.28, (z0 + z1) / 2), mat=mats["iron"],
            parent=root)
    if two_light:
        kit.box(f"{name}_mullion", (0.12, WALL * 0.55, z1 - z0), (x, y_face - out * 0.2, (z0 + z1) / 2),
                mat=dressed, bevel=0.008, parent=root)
    # a transom bar in each light
    kit.box(f"{name}_transom", (w, 0.1, 0.09), (x, y_face - out * 0.22, z0 + (z1 - z0) * 0.62), mat=dressed,
            bevel=0.006, parent=root)
    return (w + 0.02, WALL + 0.2, z1 - z0)


def _shingles(kit, mats, rng, root, side):
    """One roof slope of overlapping shingle courses; side -1 is the cliff side, +1 the yard side."""
    half = (Y_YARD - Y_CLIFF) / 2
    yc = (Y_YARD + Y_CLIFF) / 2
    run = half + OVERHANG
    length = run / math.cos(PITCH)
    ridge = EAVE + half * math.tan(PITCH)
    course = 0.24
    n = int(length / course) + 1
    tilt = -math.degrees(PITCH) * side
    for k in range(n):
        d = min(length, (k + 1) * course)          # distance from the ridge to this course's lower edge
        s_mid = d - 0.17                           # each shingle is 0.34 long: it laps the course below
        y = yc + side * s_mid * math.cos(PITCH)
        z = ridge - s_mid * math.sin(PITCH) + 0.12
        x = X0 - 0.35
        j = 0
        while x < X1 + 0.35:
            seg = min(rng.uniform(0.9, 2.6), X1 + 0.35 - x)
            mat = mats["wood_old"] if rng.random() < 0.85 else mats["wood_dark"]
            kit.box(f"shingle_{side}_{k}_{j}", (seg - 0.01, 0.34, 0.035),
                    (x + seg / 2, y + kit.jitter(rng, 0.01), z + kit.jitter(rng, 0.008)),
                    (tilt + kit.jitter(rng, 1.2), kit.jitter(rng, 0.6), kit.jitter(rng, 0.4)), mat=mat, bevel=0.004,
                    parent=root)
            x += seg
            j += 1
    return ridge


def build(kit, mats, rng):
    root = kit.group("palas")
    stone = mats["stone_wall"]
    from assets.gate_door import _dressed
    dressed = _dressed(stone)

    L = X1 - X0
    xc = (X0 + X1) / 2
    half = (Y_YARD - Y_CLIFF) / 2
    yc = (Y_YARD + Y_CLIFF) / 2
    ridge = EAVE + half * math.tan(PITCH)

    # walls
    cliff = kit.box("wall_cliff", (L, WALL, EAVE - FOUND_CLIFF), (xc, Y_CLIFF + WALL / 2, (EAVE + FOUND_CLIFF) / 2),
                    mat=stone, bevel=0.02, parent=root)
    yard = kit.box("wall_yard", (L, WALL, EAVE - FOUND_YARD), (xc, Y_YARD - WALL / 2, (EAVE + FOUND_YARD) / 2),
                   mat=stone, bevel=0.02, parent=root)
    gables = []
    for side, x in (("w", X0 + WALL / 2), ("e", X1 - WALL / 2)):
        # end wall with its gable: a pentagon prism from the foundation to the ridge
        y0, y1 = Y_CLIFF, Y_YARD
        prof = [(y0, FOUND_CLIFF), (y1, FOUND_CLIFF), (y1, EAVE), (yc, ridge), (y0, EAVE)]
        verts = [(x - WALL / 2, py, pz) for py, pz in prof] + [(x + WALL / 2, py, pz) for py, pz in prof]
        faces = [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]
        gables.append(kit.mesh(f"gable_{side}", verts, faces, mat=stone, bevel=0.02, parent=root))

    # quoins: dressed corner stones, alternately long and short, up the two cliff-side corners from the rock
    for cx, fx in ((X0, 1), (X1, -1)):
        z, k = FLOOR - 0.8, 0
        while z < EAVE - 0.1:
            h = rng.uniform(0.28, 0.36)
            a, b = (0.55, 0.3) if k % 2 else (0.3, 0.55)
            kit.box(f"quoin_{cx}_{k}", (a, b, h - 0.015), (cx + fx * (a / 2 - 0.03), Y_CLIFF + b / 2 - 0.03, z + h / 2),
                    mat=dressed, bevel=0.012, parent=root)
            z += h
            k += 1

    # cliff side: two two-light hall windows
    for i, x in enumerate(WINDOWS_CLIFF):
        size = _window(kit, mats, dressed, root, f"win_s{i}", x, Y_CLIFF, -1)
        _cut(kit, cliff, f"win_s{i}", size, (x, Y_CLIFF + WALL / 2, sum(WINDOW_Z) / 2))
    # east gable: a small attic window under the apex
    gx = X1 - WALL / 2
    wz = (EAVE + 0.25, EAVE + 1.0)
    kit.box("win_e_glass", (0.03, 0.4, wz[1] - wz[0]), (gx - 0.1, yc, sum(wz) / 2), mat=mats["iron"], parent=root)
    _cut(kit, gables[1], "win_e", (WALL + 0.2, 0.42, wz[1] - wz[0]), (gx, yc, sum(wz) / 2))
    for side in (-1, 1):
        kit.box(f"win_e_jamb_{side}", (0.12, 0.14, wz[1] - wz[0] + 0.1), (X1 + 0.04, yc + side * 0.28, sum(wz) / 2),
                mat=dressed, bevel=0.01, parent=root)
    kit.box("win_e_sill", (0.2, 0.76, 0.09), (X1 + 0.08, yc, wz[0] - 0.045), mat=dressed, bevel=0.01, parent=root)
    kit.box("win_e_head", (0.14, 0.76, 0.16), (X1 + 0.05, yc, wz[1] + 0.08), mat=dressed, bevel=0.01, parent=root)

    # chimney: a stack against the cliff-side wall, founded on the rock, from the hall fireplace
    cw, cd = 1.5, 0.65
    yb = Y_CLIFF - cd / 2
    top = ridge + 1.1
    z0 = FLOOR - 1.2
    kit.box("chimney_breast", (cw, cd + 0.1, top - z0), (CHIMNEY_X, yb + 0.05, (top + z0) / 2), mat=stone,
            bevel=0.02, parent=root)
    for k, z in enumerate((EAVE - 0.6, EAVE + 0.9)):
        # weathering courses
        kit.box(f"chimney_set_{k}", (cw + 0.06, cd + 0.16, 0.1), (CHIMNEY_X, yb + 0.05, z), mat=dressed, bevel=0.012,
                parent=root)
    kit.box("chimney_cap", (cw + 0.16, cd + 0.26, 0.12), (CHIMNEY_X, yb + 0.05, top + 0.06), mat=dressed,
            bevel=0.012, parent=root)
    for side in (-1, 1):
        kit.box(f"chimney_pot_{side}", (0.36, 0.36, 0.4), (CHIMNEY_X + side * 0.33, yb + 0.05, top + 0.32),
                mat=stone, bevel=0.02, parent=root)

    # stair hood: a small gabled timber hood on the yard slope over the stair down from the parapet doorway
    hx0, hx1 = HOOD_X
    hw, hc = hx1 - hx0, (hx0 + hx1) / 2
    hy0, hy1 = Y_YARD, Y_YARD - 1.8
    hood_eave = 2.15
    for sx in (-1, 1):
        x = hc + sx * (hw / 2 - 0.06)
        for k, y in enumerate((hy0 - 0.06, hy1 + 0.06)):
            kit.box(f"hood_post_{sx}_{k}", (0.12, 0.12, hood_eave), (x, y, hood_eave / 2), mat=mats["wood_dark"],
                    bevel=0.008, parent=root)
        # boarded sides down to the roof
        kit.box(f"hood_side_{sx}", (0.04, hy0 - hy1, hood_eave - 0.2), (x + sx * 0.07, (hy0 + hy1) / 2,
                0.2 + (hood_eave - 0.2) / 2), mat=mats["wood_old"], bevel=0.004, parent=root)
    hood_pitch = math.radians(38)
    rlen = (hw / 2 + 0.2) / math.cos(hood_pitch)
    for sx in (-1, 1):
        kit.box(f"hood_roof_{sx}", (rlen, hy0 - hy1 + 0.4, 0.05),
                (hc + sx * rlen / 2 * math.cos(hood_pitch), (hy0 + hy1) / 2 - 0.1,
                 hood_eave + (hw / 2 + 0.2) * math.tan(hood_pitch) / 2 + 0.03), (0, sx * math.degrees(hood_pitch), 0),
                mat=mats["wood_old"], bevel=0.004, parent=root)
    kit.box("hood_threshold", (hw + 0.1, 0.5, 0.06), (hc, hy0 + 0.25, 0.03), mat=dressed, bevel=0.01, parent=root)

    # roof: shingles on rafters, a ridge board, bargeboards on the gables
    _shingles(kit, mats, rng, root, -1)
    _shingles(kit, mats, rng, root, 1)
    kit.box("ridge", (L + 0.75, 0.22, 0.14), (xc, yc, ridge + 0.2), mat=mats["wood_dark"], bevel=0.01, parent=root)
    span = (half + OVERHANG) / math.cos(PITCH)
    for x in (X0 - 0.36, X1 + 0.36):
        for side in (-1, 1):
            kit.box(f"barge_{x}_{side}", (0.06, span, 0.2),
                    (x, yc + side * span / 2 * math.cos(PITCH), ridge - span / 2 * math.sin(PITCH) + 0.08),
                    (-math.degrees(PITCH) * side, 0, 0), mat=mats["wood_dark"], bevel=0.006, parent=root)
    return root
