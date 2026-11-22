"""Old broken two-wheeled hand cart.

Long axis along X, shafts toward -X, near wheel on the -Y side. The bed pitches
forward on the axle until the left shaft rests on the ground; the right shaft is
snapped off. The 3.4 m footprint (bed plus shafts) is centered on the origin.
"""

import math

AXLE_X = 0.44        # axle position in the root frame
AXLE_Z = 0.5         # equals the wheel radius, so the tyre touches Z = 0
TILT = -8.0          # bed pitch about Y in degrees; negative lowers the shafts
WHEEL_Y = 0.72       # wheel centers sit outside the bed sides
X0, X1 = -1.0, 1.2   # bed ends relative to the axle
FLOOR = 0.12         # top of the floor planks relative to the axle


def _wheel(kit, mats, rng, root, side):
    name = "near" if side < 0 else "far"
    g = kit.group(f"wheel_{name}", (AXLE_X, side * WHEEL_Y, AXLE_Z), parent=root)
    g.rotation_euler = (0, 0, math.radians(side * 1.5))
    phase = rng.uniform(0, 36)
    kit.cylinder("hub", 0.075, 0.17, rot_deg=(90, 0, 0), mat=mats["wood_dark"], segments=12,
                 parent=g)
    kit.cylinder("hub_band", 0.088, 0.035, (0, side * 0.07, 0), (90, 0, 0), mats["iron"],
                 segments=12, parent=g)
    kit.torus("felloe", 0.425, 0.04, rot_deg=(90, 0, 0), mat=mats["wood_old"], major_segments=28,
              parent=g)
    kit.torus("tyre", 0.475, 0.025, rot_deg=(90, 0, 0), mat=mats["iron"], major_segments=28,
              parent=g)
    for i in range(10):
        a = math.radians(phase + i * 36 + kit.jitter(rng, 1.5))
        c, s = math.cos(a), math.sin(a)
        kit.beam(f"spoke_{i}", (0.07 * c, 0, 0.07 * s), (0.41 * c, 0, 0.41 * s), (0.045, 0.035),
                 mats["wood_old"], bevel=0.008, parent=g)


def build(kit, mats, rng):
    wo, wd, iron, rope = mats["wood_old"], mats["wood_dark"], mats["iron"], mats["rope"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    root = kit.group("cart")
    bed = kit.group("cart_bed", (AXLE_X, 0, AXLE_Z), parent=root)
    bed.rotation_euler = (0, math.radians(TILT), 0)

    # axle and wheels
    kit.cylinder("axle", 0.035, 1.5, (AXLE_X, 0, AXLE_Z), (90, 0, 0), wd, segments=8, parent=root)
    _wheel(kit, mats, rng, root, -1)
    _wheel(kit, mats, rng, root, 1)

    # frame: two rails that continue forward as shafts, one crossbar
    for side in (-1, 1):
        y = side * 0.42
        kit.beam(f"rail_{side}", (X0 - 0.05, y, 0.04), (X1 + 0.1, y, 0.04), (0.10, 0.08), wd,
                 bevel=0.012, parent=bed)
    kit.beam("shaft_left", (X0 - 0.05, -0.42, 0.04), (-2.2, -0.42, -0.14), (0.10, 0.09), wd,
             bevel=0.012, parent=bed)
    kit.beam("shaft_right_stub", (X0 - 0.05, 0.42, 0.04), (-1.55, 0.42, -0.03), (0.10, 0.09), wd,
             bevel=0.012, parent=bed)
    kit.box("crossbar", (0.1, 0.96, 0.07), (-0.85, 0, 0.04), mat=wd, bevel=0.01, parent=bed)
    # snapped shaft end lying on the ground
    kit.box("shaft_right_broken", (0.7, 0.09, 0.1), (-1.35, 0.85, 0.05), (0, 0, 18), wd,
            bevel=0.012, parent=root)

    # floor planks
    for i, y in enumerate((-0.45, -0.15, 0.15, 0.45)):
        length = 2.2 - rng.uniform(0, 0.12)
        kit.box(f"floor_{i}", (length, 0.285, 0.04), (0.1 + j(0.03), y, FLOOR - 0.02 + j(0.006)),
                (0, 0, j(1.0)), wo, bevel=0.01, parent=bed)

    # sides: three planks high, near side top plank is split and hanging
    for side in (-1, 1):
        y = side * 0.58
        for k, z in enumerate((0.205, 0.365, 0.525)):
            if side < 0 and k == 2:
                kit.box("side_near_top_a", (1.1, 0.04, 0.15), (-0.45, y, z + j(0.01)),
                        (0, 0, 0), wo, bevel=0.01, parent=bed)
                kit.box("side_near_top_b", (0.9, 0.04, 0.15), (0.73, y - 0.03, z - 0.08),
                        (6, 14, 0), wo, bevel=0.01, parent=bed)
                continue
            length = 2.2 - (rng.uniform(0.1, 0.35) if k == 2 else rng.uniform(0, 0.06))
            kit.box(f"side_{side}_{k}", (length, 0.04, 0.15),
                    (0.1 - (2.2 - length) / 2 * rng.choice((-1, 1)), y, z + j(0.008)),
                    (side * j(3.0), j(1.2), 0), wo, bevel=0.01, parent=bed)

    # stakes outside the sides
    for side in (-1, 1):
        for n, x in enumerate((-0.97, -0.3, 0.45, 1.17)):
            h = 0.56 - (rng.uniform(0.05, 0.12) if rng.random() < 0.3 else 0)
            kit.box(f"stake_{side}_{n}", (0.07, 0.07, h), (x + j(0.02), side * 0.64, 0.12 + h / 2),
                    (side * j(2.5), j(1.5), 0), wd, bevel=0.01, parent=bed)

    # front board (two planks) and rear tailgate (one plank in place, one ajar)
    for k, z in enumerate((0.205, 0.365)):
        kit.box(f"front_{k}", (0.04, 1.16, 0.15), (X0 - 0.02, j(0.01), z + j(0.008)),
                (j(1.5), 0, j(1.5)), wo, bevel=0.01, parent=bed)
    kit.box("tail_low", (0.04, 1.16, 0.15), (X1 + 0.02, 0, 0.205), mat=wo, bevel=0.01, parent=bed)
    kit.box("tail_ajar", (0.04, 1.16, 0.15), (X1 + 0.08, 0.02, 0.33), (0, -28, 3), wo,
            bevel=0.01, parent=bed)

    # debris inside the bed: broken boards, shards and a rope coil
    for i in range(8):
        length = rng.uniform(0.5, 1.0) if i < 5 else rng.uniform(0.2, 0.4)
        kit.box(f"board_{i}", (length, rng.uniform(0.09, 0.15), 0.03),
                (rng.uniform(-0.6, 0.9), rng.uniform(-0.3, 0.3), FLOOR + 0.03 + rng.uniform(0, 0.1)),
                (j(10), j(25), rng.uniform(0, 180)), wo, bevel=0.008, parent=bed)
    for i in range(2):
        kit.box(f"shard_{i}", (0.3, 0.06, 0.05),
                (rng.uniform(-0.5, 0.7), rng.uniform(-0.25, 0.25), FLOOR + 0.18),
                (j(30), j(30), rng.uniform(0, 180)), wd, bevel=0.008, parent=bed)
    kit.torus("rope_coil", 0.1, 0.025, (0.75, -0.2, FLOOR + 0.03), (j(8), j(8), 0), rope,
              major_segments=14, parent=bed)
    return root
