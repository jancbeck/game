"""Things inside the shed: workbench, anvil, tool rack, shelves, jars, logs, crate, rope.

All positions are shed space (X east, Y toward the tower wall, Z up). The tower face is at
y = 2.13 for x < 1.35, the curtain wall at x = -2.15.
"""

import math

from . import _shed_geo as geo

WALL_Y = 2.13


# ---- small things --------------------------------------------------------------------------

def jar(kit, mats, root, name, loc, r=0.07, h=0.18, covered=True):
    """Dark crock, usually with a burlap cover tied down by a rope."""
    x, y, z = loc
    kit.cylinder(f"{name}_body", r, h, (x, y, z + h / 2), mat=mats["wood_dark"], radius_top=r * 0.82,
                 segments=12, bevel=0.004, parent=root)
    kit.torus(f"{name}_lip", r * 0.86, 0.012, (x, y, z + h), mat=mats["wood_dark"], major_segments=12,
              minor_segments=4, parent=root)
    if covered:
        kit.cylinder(f"{name}_cloth", r * 1.0, 0.03, (x, y, z + h + 0.012), mat=mats["burlap"], segments=12,
                     radius_top=r * 0.7, parent=root)
        kit.torus(f"{name}_tie", r * 0.9, 0.007, (x, y, z + h - 0.005), mat=mats["rope"], major_segments=12,
                  minor_segments=4, parent=root)


def pot(kit, mats, root, name, loc, r=0.12, h=0.16, handle=True):
    """Black iron cooking pot."""
    x, y, z = loc
    kit.cylinder(f"{name}_body", r, h, (x, y, z + h / 2), mat=mats["iron"], radius_top=r * 0.9, segments=14,
                 bevel=0.004, parent=root)
    kit.torus(f"{name}_rim", r * 0.9, 0.01, (x, y, z + h), mat=mats["iron"], major_segments=14,
              minor_segments=4, parent=root)
    if handle:
        kit.torus(f"{name}_bail", r * 0.9, 0.006, (x, y, z + h), (90, 0, 0), mats["iron"],
                  major_segments=14, minor_segments=4, parent=root)


def sack(kit, mats, root, name, loc, rot_z=0, s=1.0):
    """Slumped grain sack with a tied neck."""
    x, y, z = loc
    g = kit.group(name, (x, y, z), parent=root)
    g.rotation_euler = (0, 0, math.radians(rot_z))
    kit.sphere("belly", 0.26 * s, (0, 0, 0.22 * s), scale=(0.95, 0.7, 0.85), mat=mats["burlap"], segments=14,
               parent=g)
    kit.cylinder("neck", 0.07 * s, 0.1 * s, (0, 0, 0.45 * s), mat=mats["burlap"], radius_top=0.05 * s,
                 segments=8, parent=g)
    kit.torus("tie", 0.062 * s, 0.01, (0, 0, 0.42 * s), mat=mats["rope"], major_segments=10, minor_segments=4,
              parent=g)


def rope_coil_hanging(kit, mats, root, loc):
    """Coil hung on a peg in the curtain wall, plane facing the shed (+X)."""
    x, y, z = loc
    kit.cylinder("coil_peg", 0.016, 0.16, (x + 0.08, y, z + 0.17), (0, 90, 0), mats["iron"], segments=8,
                 parent=root)
    for i in range(7):
        r = 0.17 + 0.012 * (i % 3)
        kit.torus(f"coil_{i}", r, 0.017, (x + 0.05 + 0.028 * i, y + 0.004 * (i % 2), z + 0.01 - 0.01 * (i % 2)),
                  (0, 90, 0), mats["rope"], major_segments=18, minor_segments=5, parent=root)
    kit.torus("coil_band", 0.18, 0.01, (x + 0.15, y, z - 0.02), (0, 90, 0), mats["rope"], major_segments=18,
              minor_segments=4, parent=root)
    kit.beam("coil_tail", (x + 0.16, y, z - 0.17), (x + 0.2, y + 0.04, z - 0.5), (0.03, 0.03), mats["rope"],
             parent=root)


# ---- hung tools ----------------------------------------------------------------------------

def _peg(kit, mats, root, name, x, z, y=WALL_Y - 0.11):
    kit.cylinder(name, 0.012, 0.09, (x, y - 0.04, z), (90, 0, 0), mats["iron"], segments=8, parent=root)


def tool_rack(kit, mats, rng, root, x0=-0.1, x1=1.3, z=1.75):
    """Board on the tower wall with pegs and a hammer, tongs, saw and axe hung from it."""
    wd, wo, iron = mats["wood_dark"], mats["wood_old"], mats["iron"]
    y = WALL_Y - 0.05
    kit.box("rack_board", (x1 - x0, 0.045, 0.13), ((x0 + x1) / 2, y, z), (0, 0, 0), wd, bevel=0.008, parent=root)
    for n, xb in enumerate((x0 + 0.04, x1 - 0.04)):
        kit.cylinder(f"rack_nail_{n}", 0.014, 0.02, (xb, y - 0.03, z), (90, 0, 0), iron, segments=8, parent=root)
    yy = y - 0.09
    # hammer: handle down, iron head across the top
    xh = x0 + 0.15
    _peg(kit, mats, root, "peg_hammer", xh, z - 0.05, y - 0.02)
    kit.beam("hammer_handle", (xh, yy, z - 0.07), (xh + 0.01, yy, z - 0.48), (0.032, 0.026), wo, bevel=0.005,
             parent=root)
    kit.box("hammer_head", (0.15, 0.045, 0.055), (xh, yy, z - 0.1), (0, 0, 2), iron, bevel=0.006, parent=root)
    # tongs: two long jaws crossing at a rivet
    xt = x0 + 0.42
    _peg(kit, mats, root, "peg_tongs", xt, z - 0.05, y - 0.02)
    for s in (-1, 1):
        kit.beam(f"tong_arm_{s}", (xt + s * 0.012, yy, z - 0.07), (xt - s * 0.045, yy, z - 0.62), (0.016, 0.013),
                 iron, bevel=0.002, parent=root)
    kit.cylinder("tong_rivet", 0.011, 0.025, (xt, yy, z - 0.12), (90, 0, 0), iron, segments=8, parent=root)
    # saw: wooden grip over a long thin blade
    xs = x0 + 0.72
    _peg(kit, mats, root, "peg_saw", xs, z - 0.05, y - 0.02)
    kit.box("saw_grip", (0.035, 0.03, 0.13), (xs, yy, z - 0.14), (0, 0, 0), wo, bevel=0.005, parent=root)
    kit.box("saw_blade", (0.1, 0.006, 0.5), (xs + 0.045, yy, z - 0.42), (0, 0, -1.5), iron, parent=root)
    # axe
    xa = x0 + 1.05
    _peg(kit, mats, root, "peg_axe", xa, z - 0.05, y - 0.02)
    kit.beam("axe_handle", (xa, yy, z - 0.06), (xa - 0.01, yy, z - 0.66), (0.03, 0.025), wo, bevel=0.005,
             parent=root)
    kit.box("axe_head", (0.17, 0.03, 0.11), (xa + 0.06, yy, z - 0.1), (0, 0, -8), iron, bevel=0.006, parent=root)
    kit.box("axe_eye", (0.05, 0.05, 0.07), (xa, yy, z - 0.1), (0, 0, 0), iron, bevel=0.004, parent=root)


def wall_shelves(kit, mats, rng, root):
    """Two shelves on the tower wall over the bench and one on the curtain wall, loaded with crocks and pots."""
    wd, wo, iron = mats["wood_dark"], mats["wood_old"], mats["iron"]
    for n, (z, x0, x1) in enumerate(((1.42, -1.85, -0.35), (1.82, -1.7, -0.6))):
        w = x1 - x0
        xc = (x0 + x1) / 2
        kit.box(f"tower_shelf_{n}", (w, 0.24, 0.035), (xc, WALL_Y - 0.13, z), (0, 0, 0), wo, bevel=0.006,
                parent=root)
        for b, xb in enumerate((x0 + 0.12, x1 - 0.12)):
            kit.beam(f"tower_bracket_{n}_{b}", (xb, WALL_Y - 0.03, z - 0.2), (xb, WALL_Y - 0.22, z - 0.02),
                     (0.035, 0.035), wd, bevel=0.004, parent=root)
    # lower shelf: crocks and a pot
    z = 1.42 + 0.0175
    jar(kit, mats, root, "shelf_jar_a", (-1.7, WALL_Y - 0.14, z), 0.075, 0.2)
    jar(kit, mats, root, "shelf_jar_b", (-1.5, WALL_Y - 0.12, z), 0.06, 0.15)
    pot(kit, mats, root, "shelf_pot", (-1.1, WALL_Y - 0.15, z), 0.12, 0.15)
    jar(kit, mats, root, "shelf_jar_c", (-0.72, WALL_Y - 0.14, z), 0.07, 0.17, covered=False)
    kit.cylinder("shelf_keg", 0.09, 0.2, (-0.5, WALL_Y - 0.14, z + 0.1), mat=wo, segments=12, bevel=0.004,
                 parent=root)
    kit.torus("shelf_keg_hoop", 0.093, 0.008, (-0.5, WALL_Y - 0.14, z + 0.05), mat=iron, major_segments=12,
              minor_segments=4, parent=root)
    # upper shelf: jars and a leaning plank
    z = 1.82 + 0.0175
    jar(kit, mats, root, "up_jar_a", (-1.5, WALL_Y - 0.13, z), 0.06, 0.14)
    jar(kit, mats, root, "up_jar_b", (-1.32, WALL_Y - 0.14, z), 0.07, 0.19)
    pot(kit, mats, root, "up_pot", (-0.95, WALL_Y - 0.14, z), 0.1, 0.12, handle=False)
    # curtain wall shelf
    for n, z in enumerate((1.05, 1.55)):
        kit.box(f"wall_shelf_{n}", (0.26, 1.5 - 0.3 * n, 0.035), (-2.15 + 0.14, 0.6 + 0.15 * n, z), (0, 0, 0), wo,
                bevel=0.006, parent=root)
        for b, yb in enumerate((-0.05 + 0.15 * n, 1.25 + 0.0 * n)):
            kit.beam(f"wall_bracket_{n}_{b}", (-2.12, yb, z - 0.2), (-1.95, yb, z - 0.02), (0.035, 0.035), wd,
                     bevel=0.004, parent=root)
    jar(kit, mats, root, "wall_jar_a", (-1.98, 0.1, 1.0675), 0.07, 0.17)
    pot(kit, mats, root, "wall_pot_a", (-1.98, 0.5, 1.0675), 0.1, 0.13)
    jar(kit, mats, root, "wall_jar_b", (-1.98, 0.95, 1.0675), 0.065, 0.14, covered=False)
    jar(kit, mats, root, "wall_jar_c", (-1.98, 0.35, 1.5675), 0.06, 0.15)
    jar(kit, mats, root, "wall_jar_d", (-1.98, 0.75, 1.5675), 0.075, 0.2)


# ---- workbench -----------------------------------------------------------------------------

def workbench(kit, mats, rng, root):
    wo, wd, iron = mats["wood_old"], mats["wood_dark"], mats["iron"]
    x0, x1, y0, y1, top = -1.85, -0.1, 1.38, 2.0, 0.92
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    for n, (px, py) in enumerate(((x0 + 0.08, y0 + 0.07), (x1 - 0.08, y0 + 0.07), (x0 + 0.08, y1 - 0.07),
                                  (x1 - 0.08, y1 - 0.07))):
        kit.beam(f"bench_leg_{n}", (px, py, 0.0), (px + rng.uniform(-0.008, 0.008), py, top - 0.04), (0.09, 0.09),
                 wd, bevel=0.008, parent=root)
    for n, y in enumerate((y0 + 0.07, y1 - 0.07)):
        kit.box(f"bench_rail_{n}", (x1 - x0, 0.05, 0.1), (xc, y, top - 0.1), mat=wd, bevel=0.006, parent=root)
    kit.box("bench_stretcher", (x1 - x0, 0.05, 0.06), (xc, y0 + 0.07, 0.3), mat=wd, bevel=0.006, parent=root)
    for n, x in enumerate((x0 + 0.08, x1 - 0.08)):
        kit.box(f"bench_cross_{n}", (0.05, y1 - y0 - 0.1, 0.06), (x, yc, 0.3), mat=wd, bevel=0.006, parent=root)
    # under shelf: two loose boards
    for n, (dx, dy) in enumerate(((0.0, 0.0), (0.2, 0.02))):
        kit.box(f"bench_low_{n}", (0.7, 0.26, 0.03), (xc - 0.5 + dx + n * 0.8, yc - 0.02 + dy, 0.28), (0, 0, rng.uniform(-3, 3)),
                wo, bevel=0.005, parent=root)
    # top planks, one cracked and one cupped
    ws = (0.2, 0.19, 0.21)
    y = y0 - 0.01
    for n, w in enumerate(ws):
        kit.box(f"bench_top_{n}", (x1 - x0 + 0.05 - (0.14 if n == 1 else 0.0), w, 0.045),
                (xc - (0.07 if n == 1 else 0.0), y + w / 2, top), (rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3), 0),
                wo if n != 1 else wd, bevel=0.008, parent=root)
        y += w + 0.012
    # vise on the left end
    kit.box("vise_body", (0.1, 0.1, 0.17), (x0 + 0.15, y0 + 0.02, top + 0.11), mat=iron, bevel=0.008, parent=root)
    kit.box("vise_jaw", (0.1, 0.03, 0.12), (x0 + 0.15, y0 - 0.04, top + 0.17), mat=iron, bevel=0.005, parent=root)
    kit.cylinder("vise_screw", 0.014, 0.18, (x0 + 0.15, y0 - 0.1, top + 0.13), (90, 0, 0), iron, segments=8, parent=root)
    kit.box("vise_bar", (0.14, 0.02, 0.02), (x0 + 0.15, y0 - 0.19, top + 0.13), (0, 0, 0), iron, parent=root)
    # on the bench: plank half planed, hammer, chisels, a pot and a crock
    kit.box("work_plank", (0.7, 0.16, 0.03), (-1.0, 1.62, top + 0.037), (0, 0, 8), wo, bevel=0.006, parent=root)
    kit.beam("bench_hammer_h", (-0.55, 1.58, top + 0.035), (-0.38, 1.66, top + 0.035), (0.03, 0.026), wo, bevel=0.004,
             parent=root)
    kit.box("bench_hammer_head", (0.05, 0.12, 0.05), (-0.54, 1.575, top + 0.055), (0, 0, 35), iron, bevel=0.005,
            parent=root)
    for n in range(3):
        a = -20 + n * 14
        kit.box(f"chisel_{n}", (0.22, 0.02, 0.016), (-0.35 + 0.0 * n, 1.8 + 0.045 * n, top + 0.03), (0, 0, a), iron,
                parent=root)
        kit.box(f"chisel_grip_{n}", (0.09, 0.03, 0.03), (-0.2 + 0.0 * n, 1.8 + 0.045 * n + 0.015 * n, top + 0.04),
                (0, 0, a), wo, bevel=0.004, parent=root)
    pot(kit, mats, root, "bench_pot", (-1.55, 1.82, top + 0.0225), 0.1, 0.13)
    jar(kit, mats, root, "bench_jar", (-1.3, 1.85, top + 0.0225), 0.06, 0.15, covered=False)


# ---- smithy floor ----------------------------------------------------------------------------

def anvil(kit, mats, rng, root, loc=(-0.15, -0.55)):
    """Anvil on a stump, horn toward -X."""
    x, y = loc
    wo, iron = mats["wood_old"], mats["iron"]
    h = 0.52
    kit.cylinder("stump", 0.25, h, (x, y, h / 2), (rng.uniform(-1, 1), rng.uniform(-1, 1), 0), wo, segments=16,
                 radius_top=0.23, bevel=0.01, parent=root)
    for n, a in enumerate((20, 140, 250)):
        ax, ay = x + 0.25 * math.cos(math.radians(a)), y + 0.25 * math.sin(math.radians(a))
        kit.box(f"stump_gash_{n}", (0.035, 0.05, 0.12), (ax, ay, 0.12 + 0.12 * n), (0, 0, a), mats["wood_dark"], parent=root)
    kit.torus("stump_hoop", 0.245, 0.012, (x, y, 0.03), mat=iron, major_segments=16, minor_segments=4, parent=root)
    z = h
    kit.box("anvil_foot", (0.34, 0.2, 0.06), (x, y, z + 0.03), mat=iron, bevel=0.008, parent=root)
    kit.box("anvil_waist", (0.18, 0.14, 0.14), (x, y, z + 0.13), mat=iron, bevel=0.008, parent=root)
    kit.box("anvil_face", (0.46, 0.17, 0.07), (x + 0.02, y, z + 0.235), mat=iron, bevel=0.008, parent=root)
    kit.cylinder("anvil_horn", 0.07, 0.3, (x - 0.38, y, z + 0.235), (0, 90, 0), iron, segments=10, radius_top=0.012,
                 bevel=0.003, parent=root)
    kit.box("anvil_heel", (0.12, 0.15, 0.05), (x + 0.28, y, z + 0.19), mat=iron, bevel=0.006, parent=root)
    # a pair of tongs and a hammer left on the face
    kit.beam("anvil_tongs", (x - 0.05, y - 0.03, z + 0.28), (x + 0.3, y - 0.2, z + 0.1), (0.02, 0.016), iron,
             parent=root)
    kit.beam("anvil_hammer_h", (x + 0.1, y + 0.02, z + 0.285), (x + 0.28, y + 0.0, z + 0.285), (0.03, 0.025), wo,
             bevel=0.004, parent=root)
    kit.box("anvil_hammer_head", (0.05, 0.05, 0.1), (x + 0.1, y + 0.02, z + 0.31), (0, 0, 0), iron, bevel=0.005,
            parent=root)


def quench_tub(kit, mats, rng, root, loc=(-1.0, -0.95)):
    """Stave tub of dark water with a hoop or two."""
    x, y = loc
    wo, wd, iron = mats["wood_old"], mats["wood_dark"], mats["iron"]
    r, h = 0.27, 0.42
    kit.cylinder("tub_body", r, h, (x, y, h / 2), mat=wo, radius_top=r * 1.05, segments=18, bevel=0.006,
                 parent=root)
    kit.cylinder("tub_water", r * 1.0, 0.02, (x, y, h - 0.06), mat=wd, segments=18, parent=root)
    for n, z in enumerate((0.06, 0.34)):
        kit.torus(f"tub_hoop_{n}", r * (1.0 + 0.05 * z / h) + 0.008, 0.012, (x, y, z), mat=iron, major_segments=18,
                  minor_segments=4, parent=root)
    kit.beam("tub_tongs", (x - 0.15, y + 0.1, h + 0.0), (x + 0.33, y + 0.22, 0.17), (0.02, 0.016), iron, parent=root)


def chopping_block(kit, mats, rng, root, loc=(0.8, 0.45)):
    """Stump with an axe wedged in it, split kindling around."""
    x, y = loc
    wo, wd, iron = mats["wood_old"], mats["wood_dark"], mats["iron"]
    h = 0.42
    kit.cylinder("block", 0.22, h, (x, y, h / 2), (0, 0, 0), wo, segments=14, radius_top=0.2, bevel=0.01,
                 parent=root)
    kit.beam("block_axe_handle", (x + 0.02, y, h + 0.1), (x + 0.4, y - 0.05, h + 0.52), (0.03, 0.026), wo,
             bevel=0.005, parent=root)
    kit.box("block_axe_head", (0.04, 0.12, 0.15), (x + 0.0, y, h + 0.04), (0, 0, 0), iron, bevel=0.006, parent=root)
    for n in range(5):
        a = rng.uniform(0, 360)
        d = rng.uniform(0.3, 0.55)
        kit.beam(f"kindling_{n}", (x + d * math.cos(math.radians(a)), y + d * math.sin(math.radians(a)), 0.025),
                 (x + d * math.cos(math.radians(a)) + rng.uniform(-0.2, 0.2),
                  y + d * math.sin(math.radians(a)) + rng.uniform(-0.2, 0.2), 0.03), (0.05, 0.04),
                 wo if n % 2 else wd, bevel=0.005, parent=root)


def log_stack(kit, mats, rng, root, x=1.78, y0=-0.05, y1=0.95):
    """Split logs stacked against the right wall, ends facing the room."""
    wo, wd = mats["wood_old"], mats["wood_dark"]
    n = 0
    z = 0.075
    for row in range(4):
        cols = int((y1 - y0) / 0.15) - (row % 2)
        for c in range(cols):
            if row == 3 and rng.random() < 0.45:
                continue
            yy = y0 + 0.075 + c * 0.15 + (0.075 if row % 2 else 0.0)
            kit.cylinder(f"log_{n}", 0.068 + rng.uniform(-0.01, 0.012), 0.5 + rng.uniform(-0.08, 0.04),
                         (x + rng.uniform(-0.04, 0.03), yy, z), (0, 90, rng.uniform(-3, 3)),
                         wo if rng.random() < 0.65 else wd, segments=8, bevel=0.004, parent=root)
            n += 1
        z += 0.125


def crate_and_sacks(kit, mats, rng, root):
    wo, wd = mats["wood_old"], mats["wood_dark"]
    g = kit.group("crate", (1.55, 1.58, 0), parent=root)
    g.rotation_euler = (0, 0, math.radians(9))
    w, d, h = 0.7, 0.5, 0.42
    kit.box("crate_bottom", (w, d, 0.04), (0, 0, 0.02), mat=wo, bevel=0.008, parent=g)
    for sy in (-1, 1):
        kit.box(f"crate_side_{sy}", (w, 0.04, h), (0, sy * (d / 2 - 0.02), h / 2 + 0.02), mat=wo, bevel=0.01, parent=g)
    kit.box("crate_end_a", (0.04, d - 0.08, h), (-(w / 2 - 0.02), 0, h / 2 + 0.02), mat=wd, bevel=0.01, parent=g)
    kit.box("crate_end_b", (0.04, d - 0.08, h - 0.14), (w / 2 - 0.02, 0, (h - 0.14) / 2 + 0.02), mat=wo, bevel=0.01,
            parent=g)
    kit.box("crate_lid", (0.5, 0.17, 0.03), (0.1, -0.05, h + 0.06), (0, 5, 16), wo, bevel=0.008, parent=g)
    sack(kit, mats, root, "sack_a", (1.55, 0.95, 0.0), rot_z=-30, s=0.85)
    sack(kit, mats, root, "sack_b", (0.6, 1.85, 0.0), rot_z=15, s=0.8)


def leaning_planks(kit, mats, rng, root):
    wo, wd = mats["wood_old"], mats["wood_dark"]
    for n, (y, lean, wid) in enumerate(((-1.55, 0.28, 0.2), (-1.3, 0.32, 0.17), (-1.1, 0.25, 0.22))):
        top_z = 1.55 - 0.1 * n
        kit.beam(f"lean_plank_{n}", (-2.0 + lean, y, 0.03), (-2.08, y + 0.02 * n, top_z), (0.19 if n == 1 else wid, 0.028),
                 wo if n != 1 else wd, bevel=0.005, roll_deg=90, parent=root)


def litter(kit, mats, rng, root):
    """Straw bedding, wood chips and charcoal on the floor."""
    straw = geo.Mesh()
    for _ in range(110):
        a = rng.uniform(0, math.pi)
        r = 0.5 * math.sqrt(rng.random())
        t = rng.uniform(0, 2 * math.pi)
        px, py = -1.45 + r * math.cos(t) * 1.1, -1.25 + r * math.sin(t)
        ln = rng.uniform(0.18, 0.4)
        straw.box((ln, 0.008, 0.006), (px, py, 0.004 + 0.012 * rng.random() * (1.0 - r)), (0, rng.uniform(-8, 8), math.degrees(a)))
    straw.finish("straw_bedding", mats["straw"], root)
    chips = geo.Mesh()
    for _ in range(45):
        px, py = rng.gauss(-0.9, 0.55), rng.gauss(1.0, 0.5)
        if px > -0.3 or py < 0.4:
            continue
        chips.box((rng.uniform(0.03, 0.08), rng.uniform(0.012, 0.03), 0.006), (px, py, 0.004),
                  (rng.uniform(-10, 10), 0, rng.uniform(0, 180)))
    chips.finish("wood_chips", mats["wood_old"], root)
    coal = geo.Mesh()
    for _ in range(40):
        px, py = rng.gauss(-0.15, 0.3), rng.gauss(-0.55, 0.28)
        if (px + 0.15) ** 2 + (py + 0.55) ** 2 < 0.07:
            continue
        s = rng.uniform(0.012, 0.035)
        coal.box((s, s * rng.uniform(0.6, 1.2), s * 0.7), (px, py, s * 0.3), (rng.uniform(-30, 30), rng.uniform(-30, 30), rng.uniform(0, 180)))
    coal.finish("charcoal", mats["iron"], root)
