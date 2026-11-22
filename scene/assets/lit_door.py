"""Small tower door, ajar, with firelight from the room behind spilling out.

Origin: bottom center of the opening at ground level. The wall face is the XZ plane at y = 0 and
is not part of this prop; the wall is solid, so the door sits in a stone door-case that stands
0.5 m proud of it toward -Y.

Opening: 1.0 m wide, 2.0 m high, flat lintel. Case: jamb stones, lintel with a drip course, a
worn sill and one outer step; 1.8 m wide and 2.45 m high overall.

The plank leaf is hinged on the +X jamb and swung outward about 17 degrees, so a gap of about a
hand's width (0.11 m) opens along the -X jamb. Behind the leaf a glowing panel fills the opening
(the lit room). Two point lights: one in the pocket behind the leaf, one just outside the gap that
throws the warm pool onto the step and the ground.
"""

import math

HALF = 0.5               # half the opening width
HEIGHT = 2.0             # opening height
DEPTH = 0.5              # how far the case stands out from the wall
JAMB_W = (0.32, 0.46)    # alternating stone widths (long and short work)
AJAR_DEG = 17.0
LEAF_W = 0.90
HINGE = (HALF - 0.03, -0.10)   # hinge axis (x, y)

COLOR = (1.0, 0.42, 0.10)
LIGHTS = [
    ((-0.44, -0.16, 0.30), COLOR, 120.0),     # low in the room, right behind the gap: the leaf and
                                             # the jambs cut its light into a wedge across the step
    ((-0.60, -0.72, 0.25), COLOR, 20.0),     # low fill on the step just outside the gap
    ((-1.00, -1.55, 0.15), COLOR, 14.0),     # lengthens the pool toward the front left
]


def _case(kit, mats, rng, root):
    from assets.gate_door import _dressed  # the gate's chiseled-stone variant of the wall material
    stone = _dressed(mats["stone_wall"])
    courses = 5
    base = HEIGHT / courses
    for side in (-1, 1):
        z = 0.0
        for c in range(courses):
            h = base + (kit.jitter(rng, 0.04) if c < courses - 1 else 0.0)
            if c == courses - 1:
                h = HEIGHT - z
            w = JAMB_W[c % 2] + kit.jitter(rng, 0.02)
            d = DEPTH - abs(kit.jitter(rng, 0.03))
            kit.box(f"jamb_{'R' if side > 0 else 'L'}{c}", (w, d, h - 0.014),
                    (side * (HALF + w / 2), -d / 2, z + h / 2), mat=stone, bevel=0.02, parent=root)
            z += h

    # lintel with a drip course on top
    kit.box("lintel", (1.9, DEPTH + 0.02, 0.34), (0, -(DEPTH + 0.02) / 2, HEIGHT + 0.17),
            mat=stone, bevel=0.025, parent=root)
    kit.box("drip", (2.02, DEPTH + 0.12, 0.12), (0, -(DEPTH + 0.12) / 2, HEIGHT + 0.34 + 0.06),
            mat=stone, bevel=0.02, parent=root)
    # worn sill inside the case, one step outside it
    kit.box("sill", (2 * HALF, DEPTH, 0.07), (0, -DEPTH / 2, 0.035), mat=stone, bevel=0.012,
            parent=root)
    kit.box("step", (1.5, 0.42, 0.12), (0.04, -(DEPTH + 0.21 - 0.02), 0.06), rot_deg=(0, 0, 1.5),
            mat=stone, bevel=0.025, parent=root)


def _leaf(kit, mats, rng, root):
    wood, iron = mats["door_wood"], mats["iron"]
    pivot = kit.group("leaf", (HINGE[0], HINGE[1], 0.0), parent=root)
    pivot.rotation_euler = (0, 0, math.radians(AJAR_DEG))
    z0, z1 = 0.09, HEIGHT - 0.01
    n = 5
    pw = LEAF_W / n
    for k in range(n):
        top = z1 - abs(kit.jitter(rng, 0.012))
        kit.box(f"plank_{k}", (pw - 0.006, 0.07, top - z0), (-(k + 0.5) * pw, 0, (top + z0) / 2),
                mat=wood, bevel=0.01, parent=pivot)

    # three iron straps from the hinge, studded, each with a hinge eye on the jamb side
    for b, z in enumerate((0.38, 1.0, 1.62)):
        length = LEAF_W - 0.1
        kit.box(f"strap_{b}", (length, 0.022, 0.12), (-length / 2 - 0.01, -0.044, z), mat=iron,
                bevel=0.006, parent=pivot)
        kit.cylinder(f"eye_{b}", 0.035, 0.15, (0.01, -0.03, z), mat=iron, segments=8, bevel=0.006,
                     parent=pivot)
        for s in range(4):
            kit.cylinder(f"stud_{b}_{s}", 0.017, 0.022, (-0.14 - s * 0.19, -0.057, z),
                         rot_deg=(90, 0, 0), mat=iron, segments=6, parent=pivot)

    # ring handle with a boss and a lock plate on the free edge
    hx = -LEAF_W + 0.09
    kit.cylinder("boss", 0.04, 0.03, (hx, -0.052, 1.0), rot_deg=(90, 0, 0), mat=iron, segments=8,
                 parent=pivot)
    kit.torus("ring", 0.06, 0.011, (hx, -0.065, 0.94), rot_deg=(90, 0, 0), mat=iron,
              major_segments=14, minor_segments=5, parent=pivot)
    kit.box("lock", (0.09, 0.02, 0.16), (hx + 0.09, -0.048, 1.13), mat=iron, bevel=0.005,
            parent=pivot)


def build(kit, mats, rng):
    root = kit.group("lit_door")
    _case(kit, mats, rng, root)
    _leaf(kit, mats, rng, root)
    # the room behind the leaf: a dark void, a lit far wall with a slanted shadow edge, and a
    # bench in the dark
    z0 = 0.07
    void = [(-HALF + 0.005, -0.025, z0), (HALF - 0.005, -0.025, z0), (HALF - 0.005, -0.025, HEIGHT),
            (-HALF + 0.005, -0.025, HEIGHT)]
    kit.mesh("room_void", void, [(0, 1, 2, 3)], mat=mats["wood_dark"], parent=root)
    lit = [(-HALF + 0.01, -0.035, z0), (0.15, -0.035, z0), (0.15, -0.035, 1.25),
           (-HALF + 0.01, -0.035, 1.70)]
    kit.mesh("room_glow", lit, [(0, 1, 2, 3)], mat=mats["fire"], parent=root)
    kit.box("bench", (0.55, 0.2, 0.42), (0.12, -0.12, z0 + 0.21), mat=mats["wood_dark"],
            bevel=0.01, parent=root)
    return root
