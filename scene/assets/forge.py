"""Open-air smithy corner: stone hearth with a hood and chimney, bellows, anvil, quench tub, tool rack.

Footprint 3.6 m wide (X, from -1.65 to 1.9) and 2.0 m deep (Y, from -1.1 to 0.9), resting on Z = 0.
The front faces -Y, toward the camera. The hearth is at the back, in the middle: a 0.86 m stone table with cheek
walls, a back wall and a corbelled hood that narrows into a chimney stack 3.3 m tall. A coal bed
with a small flame and a hot bar glows under the hood. Left of the hearth a leather bellows on a
trestle blows through an iron tuyere, and a sack of charcoal leans in front of it. Right of the
hearth, in front, an anvil stands on an oak stump with a glowing horseshoe on its face, and a
quench tub stands next to it. A tool rack with a small roof and a shelf of horseshoes is behind
the anvil, and a work lamp hangs from it. Flagstones, charcoal and a dropped horseshoe lie in front
of the fire.

Wind blows toward +X, slightly +Y: the flames lean that way and the smoke bends over after it
leaves the stack. Only the coals, the flames, the glowing iron and the embers emit light.
"""

import math

import bpy

from . import _fire

# the fire under the hood, and the work lamp that hangs over the anvil and the tool rack
LAMP = (1.75, 0.40)
LIGHTS = [((0.0, 0.22, 1.18), (1.0, 0.36, 0.07), 320.0),
          ((LAMP[0], LAMP[1], 1.38), (1.0, 0.50, 0.16), 50.0)]

HEARTH_Y = 0.30
TABLE_Z = 0.86
WIND = (0.24, 0.05)
SPARK_WIND = (0.9, 0.2)
STACK_TOP = 3.30
SMOKE = dict(base=(0.0, 0.575, STACK_TOP + 0.12), rise=2.4, drift=0.9, r0=0.12, r1=0.5, density=0.9)


def _water_material():
    mat = bpy.data.materials.get("forge_water")
    if mat is None:
        mat = bpy.data.materials.new("forge_water")
        mat.use_nodes = True
        b = mat.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.02, 0.025, 0.03, 1.0)
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["Specular IOR Level"].default_value = 1.0
    return mat


def _stone(kit, mats, rng, root, name, size, loc, rot=(0, 0, 0)):
    return kit.box(name, size, loc, rot, mats["stone_wall"], bevel=0.025, parent=root)


def _hearth(kit, mats, rng, root):
    wd = mats["wood_dark"]
    hy = HEARTH_Y
    _stone(kit, mats, rng, root, "table", (1.30, 0.90, TABLE_Z), (0, hy, TABLE_Z / 2))
    cheek_h = 1.38 - TABLE_Z
    for sx in (-1, 1):
        _stone(kit, mats, rng, root, f"cheek_{sx}", (0.14, 0.90, cheek_h), (sx * 0.58, hy, TABLE_Z + cheek_h / 2))
    _stone(kit, mats, rng, root, "back", (1.02, 0.28, cheek_h), (0, hy + 0.31, TABLE_Z + cheek_h / 2))
    # lintel over the opening; the hood corbels out above it
    kit.box("lintel", (1.46, 0.17, 0.16), (0, hy - 0.52, 1.46), (0, 0, 0), wd, bevel=0.012, parent=root)
    y0, y1 = hy - 0.45, hy + 0.45
    z0, z1 = 1.38, 2.35
    sx0, sx1 = 0.65, 0.25
    by0, by1 = hy + 0.12, hy + 0.45
    verts = [(-sx0, y0, z0), (sx0, y0, z0), (sx0, y1, z0), (-sx0, y1, z0),
             (-sx1, by0, z1), (sx1, by0, z1), (sx1, by1, z1), (-sx1, by1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    kit.mesh("hood", verts, faces, mat=mats["stone_wall"], parent=root, bevel=0.025)
    # stack and cap
    h = STACK_TOP - z1
    _stone(kit, mats, rng, root, "stack", (0.50, 0.33, h), (0, hy + 0.285, z1 + h / 2))
    _stone(kit, mats, rng, root, "cap", (0.64, 0.47, 0.09), (0, hy + 0.285, STACK_TOP + 0.045))
    kit.box("flue", (0.28, 0.17, 0.02), (0, hy + 0.285, STACK_TOP + 0.092), mat=mats["iron"], parent=root)
    # a few stones knocked loose from the stack top, soot-dark
    for i in range(3):
        s = rng.uniform(0.08, 0.12)
        _stone(kit, mats, rng, root, f"fallen_{i}", (s, s * 0.8, s * 0.6),
               (rng.uniform(-0.9, 0.9), rng.uniform(-0.55, -0.3), s * 0.28), (0, 0, rng.uniform(0, 90)))


def _fire_bed(kit, mats, rng, root):
    embers, fire, char = mats["embers"], mats["fire"], mats["wood_dark"]
    hy = HEARTH_Y
    zt = TABLE_Z
    # rim stones round the bed and a low front lip
    for i in range(7):
        a = math.radians(200 + i * 22)
        _stone(kit, mats, rng, root, f"rim_{i}", (0.1, 0.1, 0.07),
               (0.0 + 0.42 * math.cos(a), hy + 0.05 + 0.3 * math.sin(a) * 0.9 - 0.02, zt + 0.03),
               (0, 0, math.degrees(a)))
    _stone(kit, mats, rng, root, "lip", (0.86, 0.09, 0.07), (0, hy - 0.40, zt + 0.03))
    # coal bed: a flat glowing mound, lumps of coal and burnt-down logs
    kit.sphere("coals", 0.3, (0, hy - 0.02, zt + 0.015), scale=(1.35, 1.0, 0.28), mat=embers, segments=14,
               parent=root)
    for i in range(8):
        a = 2 * math.pi * i / 8 + rng.uniform(-0.3, 0.3)
        r = rng.uniform(0.12, 0.3)
        kit.sphere(f"lump_{i}", rng.uniform(0.04, 0.065),
                   (r * math.cos(a) * 1.2, hy - 0.02 + r * math.sin(a) * 0.8, zt + 0.07),
                   scale=(1.1, 0.9, 0.7), mat=embers, segments=8, parent=root)
    for i in range(5):
        a = 2 * math.pi * i / 5 + rng.uniform(-0.4, 0.4)
        r = rng.uniform(0.25, 0.4)
        kit.sphere(f"coal_{i}", rng.uniform(0.04, 0.06),
                   (r * math.cos(a) * 1.15, hy - 0.02 + r * math.sin(a) * 0.7, zt + 0.06),
                   scale=(1.2, 0.9, 0.7), mat=char, segments=8, parent=root)
    kit.cylinder("log", 0.032, 0.5, (0.12, hy + 0.1, zt + 0.1), (88, 6, 74), char, segments=8, bevel=0.003,
                 parent=root)
    # flames lick up under the hood; a coke fire burns low
    zb = zt + 0.07
    for i, (dx, dy, h, rad, ph) in enumerate(((0.0, 0.0, 0.46, 0.075, 0.3), (-0.2, 0.06, 0.30, 0.06, 1.9),
                                              (0.2, -0.04, 0.34, 0.065, 3.4), (0.05, 0.15, 0.40, 0.06, 4.6),
                                              (-0.08, -0.14, 0.2, 0.05, 2.7))):
        _fire.flame(kit, fire, root, f"flame_{i}", (dx, hy + dy - 0.02, zb), h, rad,
                    lean=(0.16 + WIND[0] * 0.4, 0.22 + WIND[1]), twist=1.2 + i * 0.5, phase=ph)
    # iron bar heating in the fire, tip white-hot, the rest resting on the front lip
    bar_a, bar_b = (0.02, hy - 0.05, zt + 0.1), (0.36, hy - 0.78, zt - 0.02)
    kit.beam("hot_bar", bar_a, bar_b, (0.03, 0.03), mats["iron"], parent=root)
    kit.beam("hot_tip", bar_a, (bar_a[0] + 0.1, bar_a[1] - 0.2, bar_a[2] + 0.02), (0.034, 0.034), fire, parent=root)


def _bellows(kit, mats, rng, root):
    wo, wd, iron, leather = mats["wood_old"], mats["wood_dark"], mats["iron"], mats["door_wood"]
    y = HEARTH_Y + 0.05
    hx = -0.80                  # hinge end, toward the hearth
    length, width = 0.62, 0.40
    zl = 0.74                   # top of the lower board
    # trestle
    for i, x in enumerate((-0.85, -1.32)):
        for j, sy in enumerate((-1, 1)):
            kit.beam(f"trestle_{i}_{j}", (x, y + sy * 0.19, 0.0), (x + rng.uniform(-0.02, 0.02), y + sy * 0.2, zl - 0.02),
                     (0.06, 0.06), wd, bevel=0.006, parent=root)
    kit.beam("trestle_rail_a", (-0.85, y - 0.19, 0.4), (-0.85, y + 0.19, 0.4), (0.045, 0.045), wd, parent=root)
    kit.beam("trestle_rail_b", (-1.32, y - 0.19, 0.4), (-1.32, y + 0.19, 0.4), (0.045, 0.045), wd, parent=root)
    kit.box("bellows_low", (length, width, 0.04), (hx - length / 2, y, zl - 0.02), mat=wo, bevel=0.006, parent=root)
    tilt = 15.0
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    kit.box("bellows_top", (length, width, 0.04), (hx - length / 2 * c, y, zl + 0.05 + length / 2 * s),
            (0, tilt, 0), wo, bevel=0.006, parent=root)
    # leather: pleated side panels and the rear cap
    n = 4
    rear = hx - length
    for sy in (-1, 1):
        verts, faces = [], []
        for i in range(n):
            x = hx + (rear - hx) * i / (n - 1)
            zu = zl + 0.05 + (hx - x) * s / c * 1.0
            off = width / 2 + 0.012 + (0.025 if i % 2 else 0.0)
            verts += [(x, y + sy * off, zl + 0.0), (x, y + sy * off, zu)]
        for i in range(n - 1):
            a = 2 * i
            faces.append((a, a + 2, a + 3, a + 1) if sy > 0 else (a, a + 1, a + 3, a + 2))
        kit.mesh(f"bellows_side_{sy}", verts, faces, mat=leather, parent=root)
    zu = zl + 0.05 + length * s / c
    kit.mesh("bellows_rear", [(rear, y - width / 2, zl), (rear, y + width / 2, zl), (rear, y + width / 2, zu),
                              (rear, y - width / 2, zu)], [(0, 3, 2, 1)], mat=leather, parent=root)
    for i in range(3):
        x = hx + (rear - hx) * (i + 0.5) / 3
        zr = zl + 0.05 + (hx - x) * s / c
        kit.box(f"bellows_rib_{i}", (0.022, width + 0.05, zr - zl + 0.03), (x, y, (zl + zr) / 2), mat=wd,
                parent=root)
    # handle pole with a rope loop, and the nozzle and tuyere that reach into the cheek
    kit.beam("bellows_handle", (rear + 0.05, y, zu), (rear - 0.18, y, zu + 0.72), (0.04, 0.04), wo, bevel=0.005,
             parent=root)
    kit.torus("handle_loop", 0.05, 0.009, (rear - 0.17, y, zu + 0.62), (90, 0, 0), mats["rope"], major_segments=10,
              minor_segments=4, parent=root)
    kit.cylinder("nozzle", 0.03, 0.2, (hx + 0.08, y, zl + 0.05), (0, 90, 0), iron, segments=10,
                 radius_top=0.018, parent=root)
    kit.cylinder("tuyere", 0.026, 0.56, (-0.42, y, TABLE_Z + 0.11), (0, 90, 0), iron, segments=10, parent=root)
    kit.beam("tuyere_elbow", (hx + 0.17, y, zl + 0.05), (-0.74, y, TABLE_Z + 0.11), (0.03, 0.03), iron, parent=root)


def _anvil(kit, mats, rng, root):
    wd, iron, fire = mats["wood_dark"], mats["iron"], mats["fire"]
    x0, y0 = 0.75, -0.5
    sh = 0.52
    kit.cylinder("stump", 0.27, sh, (x0, y0, sh / 2), mat=wd, segments=12, radius_top=0.25, bevel=0.012, parent=root)
    kit.cylinder("stump_flare", 0.34, 0.1, (x0, y0, 0.05), mat=wd, segments=12, radius_top=0.27, parent=root)
    kit.box("anvil_base", (0.34, 0.22, 0.06), (x0, y0, sh + 0.03), (0, 0, 4), iron, bevel=0.01, parent=root)
    kit.box("anvil_waist", (0.17, 0.12, 0.17), (x0, y0, sh + 0.145), (0, 0, 4), iron, bevel=0.01, parent=root)
    kit.box("anvil_face", (0.50, 0.15, 0.08), (x0, y0, sh + 0.29), (0, 0, 4), iron, bevel=0.008, parent=root)
    kit.cylinder("anvil_horn", 0.065, 0.28, (x0 - 0.38, y0 + 0.02, sh + 0.29), (0, -90, 4), iron, segments=10,
                 radius_top=0.012, parent=root)
    kit.box("anvil_heel", (0.10, 0.14, 0.07), (x0 + 0.3, y0 - 0.02, sh + 0.285), (0, 0, 4), iron, bevel=0.008,
            parent=root)
    # a glowing horseshoe on the face and a hammer left on the stump
    kit.torus("horseshoe", 0.05, 0.011, (x0 - 0.04, y0 + 0.0, sh + 0.335), mat=fire, major_segments=14,
              minor_segments=5, parent=root)
    kit.beam("hammer_handle", (x0 + 0.14, y0 - 0.17, sh + 0.025), (x0 - 0.1, y0 - 0.13, sh + 0.02), (0.028, 0.03), mats["wood_old"],
             parent=root)
    kit.box("hammer_head", (0.05, 0.05, 0.12), (x0 - 0.1, y0 - 0.13, sh + 0.05), (0, 0, 7), iron, bevel=0.005, parent=root)
    # sparks flying off the hot iron
    _fire.sparks(kit, mats["embers"], root, "anvil_sparks", rng, 8, (x0 - 0.04, y0, sh + 0.36), 0.45, 0.12,
                 (0.4, 0.1), 0.035)


def _tub(kit, mats, rng, root):
    wd, iron = mats["wood_dark"], mats["iron"]
    x0, y0 = 1.5, -0.38
    h = 0.62
    kit.cylinder("tub", 0.27, h, (x0, y0, h / 2), mat=wd, segments=16, radius_top=0.32, bevel=0.008, parent=root)
    for i, z in enumerate((0.10, 0.34, 0.56)):
        r = 0.27 + (0.32 - 0.27) * z / h + 0.008
        kit.torus(f"tub_hoop_{i}", r, 0.014, (x0, y0, z), mat=iron, major_segments=18, minor_segments=4, parent=root)
    n = 28
    zw = h - 0.07
    rw = 0.27 + 0.05 * zw / h - 0.012
    verts = [(x0, y0, zw)] + [(x0 + rw * math.cos(2 * math.pi * j / n), y0 + rw * math.sin(2 * math.pi * j / n), zw)
                              for j in range(n)]
    faces = [(0, 1 + (j + 1) % n, 1 + j) for j in range(n)]
    kit.mesh("quench_water", verts, faces, mat=_water_material(), parent=root)
    # tongs resting across the rim
    kit.beam("tongs_a", (x0 - 0.3, y0 + 0.02, h + 0.02), (x0 + 0.42, y0 + 0.12, h + 0.04), (0.02, 0.022), iron, parent=root)
    kit.beam("tongs_b", (x0 - 0.3, y0 + 0.05, h + 0.045), (x0 + 0.42, y0 + 0.1, h + 0.06), (0.02, 0.022), iron, parent=root)


def _rack(kit, mats, rng, root):
    wo, wd, iron, rope = mats["wood_old"], mats["wood_dark"], mats["iron"], mats["rope"]
    y = 0.84
    xl, xr = 0.55, 1.75
    for i, x in enumerate((xl, xr)):
        kit.beam(f"rack_post_{i}", (x, y, 0.0), (x + rng.uniform(-0.015, 0.015), y, 1.82), (0.09, 0.09), wd,
                 bevel=0.008, parent=root)
    kit.beam("rack_rail", (xl - 0.05, y - 0.07, 1.46), (xr + 0.05, y - 0.07, 1.46), (0.06, 0.07), wo, parent=root)
    kit.beam("rack_mid", (xl, y - 0.07, 1.0), (xr, y - 0.07, 1.0), (0.05, 0.05), wo, parent=root)
    kit.box("rack_shelf", (xr - xl + 0.1, 0.3, 0.04), (0.5 * (xl + xr), y - 0.1, 0.6), (0, 0, 0), wo, bevel=0.006,
            parent=root)
    # small rain roof of boards over the top rail
    for k in range(5):
        kit.beam(f"rack_roof_{k}", (xl - 0.1 + k * 0.25, y + 0.05, 1.86 - 0.0), (xl - 0.1 + k * 0.25 + rng.uniform(-0.01, 0.01), y - 0.42, 1.68),
                 (0.24, 0.025), wo, bevel=0.004, parent=root)
    # tools on pegs: three pairs of tongs, two hammers, a rasp, a punch
    for i, x in enumerate((0.72, 0.9, 1.08)):
        kit.beam(f"tong_{i}", (x, y - 0.1, 1.44), (x + rng.uniform(-0.02, 0.02), y - 0.1, 0.82 - 0.06 * i), (0.022, 0.015),
                 iron, parent=root)
        kit.beam(f"tong_b_{i}", (x + 0.02, y - 0.11, 1.44), (x + 0.045, y - 0.11, 0.84 - 0.06 * i), (0.022, 0.015), iron,
                 parent=root)
    for i, x in enumerate((1.3, 1.47)):
        kit.beam(f"hammer_{i}", (x, y - 0.1, 1.4), (x, y - 0.1, 1.0 - 0.1 * i), (0.03, 0.025), wo, parent=root)
        kit.box(f"hammer_head_{i}", (0.1, 0.05, 0.05), (x, y - 0.1, 1.4 + 0.02), mat=iron, bevel=0.005, parent=root)
    kit.beam("rasp", (1.62, y - 0.1, 1.42), (1.64, y - 0.1, 1.02), (0.045, 0.012), iron, parent=root)
    # horseshoes stacked on the shelf, a nail pot, a wire coil
    for i in range(6):
        kit.torus(f"shoe_{i}", 0.055, 0.011, (0.8 + rng.uniform(-0.015, 0.015), y - 0.1, 0.63 + i * 0.022),
                  mat=iron, major_segments=12, minor_segments=4, parent=root)
    kit.cylinder("nail_pot", 0.07, 0.11, (1.2, y - 0.1, 0.675), mat=wd, segments=10, radius_top=0.06, parent=root)
    kit.torus("wire_coil", 0.09, 0.012, (1.5, y - 0.1, 0.63), mat=iron, major_segments=14, minor_segments=4,
              parent=root)
    for sx in (0.0, 0.1):
        kit.torus(f"coil_rope_{sx}", 0.1 - sx * 0.2, 0.01, (xr - 0.03, y - 0.14, 1.28), (90, 0, 0), rope,
                  major_segments=12, minor_segments=4, parent=root)


def _lamp(kit, mats, rng, root):
    """Small iron work lamp on an arm from the right rack post: lit horn panes and a stub of flame."""
    iron, fire = mats["iron"], mats["fire"]
    x, y = LAMP
    kit.beam("lamp_arm", (x, 0.87, 1.58), (x, y, 1.58), (0.026, 0.026), iron, bevel=0.004, parent=root)
    kit.beam("lamp_brace", (x, 0.87, 1.28), (x, y + 0.14, 1.58), (0.018, 0.018), iron, parent=root)
    for i in range(3):
        rot = (90, 0, 0) if i % 2 == 0 else (0, 90, 0)
        kit.torus(f"lamp_link_{i}", 0.016, 0.0045, (x, y, 1.555 - i * 0.026), rot, iron, major_segments=10,
                  minor_segments=4, parent=root)
    g = kit.group("lamp", (x, y, 1.2), parent=root)
    kit.box("lamp_pan", (0.16, 0.16, 0.02), (0, 0, 0.01), mat=iron, bevel=0.003, parent=g)
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        kit.beam(f"lamp_post_{i}", (sx * 0.062, sy * 0.062, 0.02), (sx * 0.062, sy * 0.062, 0.26), (0.014, 0.014),
                 iron, parent=g)
    for i, sgn in enumerate((-1, 1)):
        kit.box(f"lamp_pane_y{i}", (0.1, 0.004, 0.2), (0, sgn * 0.058, 0.14), mat=fire, parent=g)
        kit.box(f"lamp_pane_x{i}", (0.004, 0.1, 0.2), (sgn * 0.058, 0, 0.14), mat=fire, parent=g)
    kit.cylinder("lamp_cap", 0.11, 0.06, (0, 0, 0.29), (0, 0, 45), iron, segments=4, radius_top=0.03, parent=g)
    kit.torus("lamp_handle", 0.04, 0.006, (0, 0, 0.34), (90, 0, 0), iron, major_segments=12, minor_segments=4,
              parent=g)
    _fire.flame(kit, fire, g, "lamp_flame", (0, 0, 0.05), 0.1, 0.022, lean=(0.03, -0.02), twist=1.0,
                phase=rng.uniform(0, 3), rings=10, sides=8)


def _ground(kit, mats, rng, root):
    """Flagstones in front of the fire, a soot stain and a heap of charcoal at the hearth foot."""
    stone = mats["stone_wall"]
    for i in range(11):
        x = rng.uniform(-1.05, 1.5)
        y = rng.uniform(-0.95, 0.0)
        kit.box(f"flag_{i}", (rng.uniform(0.35, 0.6), rng.uniform(0.3, 0.5), 0.05), (x, y, 0.012),
                (0, 0, rng.uniform(-14, 14)), stone, bevel=0.012, parent=root)
    for i in range(9):
        a = rng.uniform(0, 2 * math.pi)
        kit.sphere(f"charcoal_{i}", rng.uniform(0.03, 0.055),
                   (-0.35 + 0.25 * math.cos(a), -0.3 + 0.12 * math.sin(a), 0.03), scale=(1.2, 1.0, 0.7),
                   mat=mats["wood_dark"], segments=8, parent=root)
    # a dropped horseshoe and a spent bar
    kit.torus("dropped_shoe", 0.055, 0.011, (0.32, -0.9, 0.012), mat=mats["iron"], major_segments=12, minor_segments=4,
              parent=root)
    kit.beam("spent_bar", (-0.2, -1.0, 0.03), (0.5, -0.85, 0.025), (0.03, 0.03), mats["iron"], parent=root)


def _charcoal_sack(kit, mats, rng, root):
    """Slumped sack of charcoal at the front left, spilling a little onto the flagstones."""
    bur = mats["burlap"]
    x, y = -1.05, -0.15
    kit.sphere("sack_belly", 0.24, (x, y, 0.2), scale=(0.95, 0.75, 0.85), mat=bur, segments=14, parent=root)
    kit.cylinder("sack_neck", 0.07, 0.12, (x + 0.03, y, 0.42), (0, 8, 0), bur, segments=8, radius_top=0.05, parent=root)
    kit.torus("sack_tie", 0.062, 0.01, (x + 0.03, y, 0.39), mat=mats["rope"], major_segments=10, minor_segments=4,
              parent=root)
    for i in range(7):
        a = rng.uniform(-1.0, 1.0) - 1.57
        r = rng.uniform(0.28, 0.5)
        kit.sphere(f"spill_{i}", rng.uniform(0.025, 0.045), (x + r * math.cos(a), y + r * math.sin(a) * 0.9, 0.025),
                   scale=(1.2, 1.0, 0.7), mat=mats["wood_dark"], segments=8, parent=root)


def build(kit, mats, rng):
    root = kit.group("forge")
    _ground(kit, mats, rng, root)
    _hearth(kit, mats, rng, root)
    _fire_bed(kit, mats, rng, root)
    _bellows(kit, mats, rng, root)
    _anvil(kit, mats, rng, root)
    _tub(kit, mats, rng, root)
    _charcoal_sack(kit, mats, rng, root)
    _rack(kit, mats, rng, root)
    _lamp(kit, mats, rng, root)
    # embers leave the flue, the smoke follows them; guarded so a change in the shared effect
    # signature drops the plume instead of the whole prop
    _fire.sparks(kit, mats["embers"], root, "flue_sparks", rng, 18, (0.0, HEARTH_Y + 0.285, STACK_TOP + 0.1), 1.8,
                 0.15, SPARK_WIND, 0.05)
    try:
        _fire.smoke(kit, mats["smoke"], root, "smoke", seed=rng.uniform(0, 50), **SMOKE)
    except TypeError:
        pass
    return root
