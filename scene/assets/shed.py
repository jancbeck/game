"""Open lean-to shed that stands against the castle wall on its +Y side.

Roof falls from 3.4 m at the wall to 2.5 m at the front and sags between its
supports. The front (-Y) and left (-X) are open; a board wall closes the right
side. Under the roof: a plank partition, a crate, leaning tools and scraps.
The castle wall, fire, brazier and barrel come from other modules.
"""

import math

Y_FRONT, Y_BACK = -1.4, 1.4
Z_FRONT, Z_BACK = 2.5, 3.4
SLOPE = (Z_BACK - Z_FRONT) / (Y_BACK - Y_FRONT)
SLOPE_DEG = math.degrees(math.atan(SLOPE))
ROOF_W = 4.3                 # roof width along X
COLUMNS = 13                 # roof planks across
THICK = 0.045                # roof plank thickness
RAFTER = (0.10, 0.16)        # width, depth
UNDER = THICK + RAFTER[1]    # roof surface to underside of rafters


def roof_z(y):
    """Top of the straight roof surface above ground position y."""
    return Z_FRONT + (y - Y_FRONT) * SLOPE


def sag(y):
    """How far the roof dips below the straight line; zero at the supports."""
    t = (y - 0.0) / 1.5
    return 0.06 * max(0.0, 1 - t * t)


def _course(kit, mat, root, rng, tag, y_top, y_front, y_ragged, angle, lift, skip=()):
    """One course of down-slope planks. The front edge is uneven by up to `y_ragged`."""
    w = ROOF_W / COLUMNS
    for i in range(COLUMNS):
        if i in skip:
            continue
        yf = y_front + rng.uniform(0, y_ragged)
        length = (y_top - yf) / math.cos(math.radians(angle))
        yc = (y_top + yf) / 2
        zc = roof_z(yc) - sag(yc) - THICK / 2 + lift + (0.015 if i % 2 else 0.0)
        x = -ROOF_W / 2 + w * (i + 0.5) + kit.jitter(rng, 0.01)
        kit.box(f"roof_{tag}_{i}", (w - 0.012 + kit.jitter(rng, 0.01), length, THICK),
                (x, yc, zc), (angle + kit.jitter(rng, 1.0), kit.jitter(rng, 1.5),
                              kit.jitter(rng, 0.8)), mat, bevel=0.01, parent=root)


def _crate(kit, mats, rng, root):
    g = kit.group("crate", (1.25, 0.15, 0), parent=root)
    g.rotation_euler = (0, 0, math.radians(14))
    wo, wd = mats["wood_old"], mats["wood_dark"]
    w, d, h = 0.75, 0.55, 0.45
    kit.box("crate_bottom", (w, d, 0.04), (0, 0, 0.02), mat=wo, bevel=0.008, parent=g)
    for sy in (-1, 1):
        kit.box(f"crate_side_{sy}", (w, 0.04, h), (0, sy * (d / 2 - 0.02), h / 2 + 0.02),
                mat=wo, bevel=0.01, parent=g)
    kit.box("crate_end_a", (0.04, d - 0.08, h), (-(w / 2 - 0.02), 0, h / 2 + 0.02), mat=wo,
            bevel=0.01, parent=g)
    kit.box("crate_end_b", (0.04, d - 0.08, h - 0.15), (w / 2 - 0.02, 0, (h - 0.15) / 2 + 0.02),
            mat=wo, bevel=0.01, parent=g)
    for n, x in enumerate((-0.3, 0.3)):
        kit.box(f"crate_batten_{n}", (0.06, d + 0.01, 0.05), (x, 0, h + 0.02), mat=wd, bevel=0.008,
                parent=g)
    # lid plank slid half across the top
    kit.box("crate_lid", (0.5, 0.2, 0.03), (0.15, -0.1, h + 0.07), (0, 4, 18), wo, bevel=0.008,
            parent=g)


def build(kit, mats, rng):
    wo, wd, iron, rope = mats["wood_old"], mats["wood_dark"], mats["iron"], mats["rope"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    root = kit.group("shed")

    # supports: two front posts under a header, three back posts under a wall plate
    header_y = -1.25
    header_z = roof_z(header_y) - UNDER - 0.11
    for n, x in enumerate((-1.9, 1.9)):
        kit.beam(f"front_post_{n}", (x, header_y, 0), (x + j(0.03), header_y + j(0.03),
                 header_z - 0.11), (0.18, 0.18), wd, bevel=0.015, parent=root)
        kit.beam(f"brace_{n}", (x * 0.99, header_y, 1.55), (x * 0.68, header_y, header_z - 0.05),
                 (0.1, 0.1), wd, bevel=0.012, parent=root)
    kit.box("header", (ROOF_W, 0.2, 0.22), (0, header_y, header_z), (0, 0, j(0.6)), wd,
            bevel=0.015, parent=root)
    plate_y = 1.3
    plate_z = roof_z(plate_y) - UNDER - 0.1
    kit.box("wall_plate", (ROOF_W, 0.2, 0.2), (0, plate_y, plate_z), mat=wd, bevel=0.015,
            parent=root)
    for n, x in enumerate((-1.95, 0.0, 1.95)):
        kit.beam(f"back_post_{n}", (x, plate_y, 0), (x, plate_y, plate_z - 0.1), (0.16, 0.16),
                 wd, bevel=0.015, parent=root)

    # rafters
    for n, x in enumerate((-1.95, -0.97, 0.0, 0.97, 1.95)):
        y0, y1 = -1.55, 1.4
        kit.beam(f"rafter_{n}", (x, y0, roof_z(y0) - 0.12), (x, y1, roof_z(y1) - 0.12), RAFTER,
                 wd, bevel=0.01, parent=root)

    # roof: upper course overlaps the lower one; one lower plank missing, one stub left
    _course(kit, wo, root, rng, "up", 1.45, -0.15, 0.08, SLOPE_DEG + 1.5, 0.03)
    _course(kit, wo, root, rng, "lo", 0.0, -1.5, 0.2, SLOPE_DEG - 1.5, 0.0, skip=(5,))
    yc = -0.15 + 0.0
    kit.box("roof_stub", (0.31, 0.5, THICK), (-ROOF_W / 2 + 0.346 * 5.5, yc, roof_z(yc) - sag(yc) - 0.03),
            (SLOPE_DEG - 1.5, 0, 6), wo, bevel=0.01, parent=root)

    # right wall: upright boards of uneven height
    for k in range(9):
        y = -1.15 + k * 0.285
        full = roof_z(y) - UNDER
        h = full * (rng.uniform(0.9, 1.0) if k not in (2, 6, 7) else rng.uniform(0.5, 0.7))
        kit.box(f"wall_board_{k}", (0.045, 0.26, h), (2.05, y + j(0.01), h / 2),
                (j(1.0), j(1.0), j(2.0)), wo, bevel=0.01, parent=root)

    # plank partition: three stakes and four horizontal boards, forming a bin by the right wall
    for n, y in enumerate((-0.5, 0.4, 1.2)):
        kit.beam(f"partition_stake_{n}", (0.7, y, 0), (0.7 + j(0.02), y, 1.0 + j(0.08)),
                 (0.07, 0.07), wd, bevel=0.01, parent=root)
    for k in range(4):
        length = 1.7 - rng.uniform(0, 0.15)
        kit.box(f"partition_board_{k}", (0.04, length, 0.17),
                (0.76, 0.4 + (1.7 - length) / 2 * rng.choice((-1, 1)), 0.2 + 0.2 * k + j(0.01)),
                (j(1.5), j(1.0), j(1.5)), wo, bevel=0.01, parent=root)

    _crate(kit, mats, rng, root)

    # tools leaning on the right wall: two long poles, one with a pick head, one with a blade
    for n, (y, h) in enumerate(((0.75, 1.95), (0.95, 1.8), (1.15, 1.9))):
        bx = 1.55 + 0.1 * n
        top = (1.98, y + 0.05, h)
        kit.beam(f"tool_{n}", (bx, y, 0.04), top, (0.05, 0.05), wo if n != 1 else wd, bevel=0.008,
                 parent=root)
    kit.box("pick_head", (0.04, 0.34, 0.06), (1.97, 1.0, 1.95), (0, 0, 8), iron, bevel=0.008,
            parent=root)
    kit.box("blade", (0.04, 0.2, 0.26), (1.95, 1.18, 1.93 - 0.14), (4, 0, 0), iron, bevel=0.008,
            parent=root)

    # scraps: boards against the right front post, loose boards, a rope coil
    kit.beam("leaning_board_a", (1.45, -1.0, 0.05), (1.82, -1.2, 1.35), (0.04, 0.2), wo, bevel=0.01,
             parent=root)
    kit.beam("leaning_board_b", (1.35, -1.0, 0.05), (1.72, -1.18, 1.2), (0.04, 0.17), wd,
             bevel=0.01, parent=root)
    kit.box("loose_board_a", (0.9, 0.16, 0.035), (-0.9, 0.85, 0.018), (0, 0, 22), wo, bevel=0.008,
            parent=root)
    kit.box("loose_board_b", (0.6, 0.14, 0.035), (-1.3, 0.55, 0.018), (0, 0, -35), wd, bevel=0.008,
            parent=root)
    kit.torus("rope_coil", 0.2, 0.035, (-0.5, 0.95, 0.07), (j(6), j(6), 0), rope, major_segments=18,
              parent=root)
    return root
