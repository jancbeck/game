"""Iron fire basket on four splayed legs: staves, charred logs, glowing coals, a big fire.

Footprint is centered on X/Y = 0, rests on Z = 0, rim at about 0.8 m. Above the fire:
flame tongues, drifting embers and a smoke plume. The plume rises under the shed roof,
slides out below the eave over the open front (-Y) and drifts on toward +X, about 4 m in
all. Every effect part is its own object with its pivot at its base or emitter.
"""

import math

from . import _fire

# main fire light, plus a lower, redder light in front that spills onto the floor and posts
LIGHTS = [((0.0, 0.0, 1.10), (1.0, 0.36, 0.07), 340.0),
          ((0.0, -0.45, 0.95), (1.0, 0.27, 0.04), 120.0)]

BOWL_Z0, BOWL_Z1 = 0.38, 0.77
BOWL_R0, BOWL_R1 = 0.24, 0.35

WIND = (0.12, -0.34)          # flame lean in meters per meter of height
SPARK_WIND = (0.35, -0.85)    # embers drift out under the eave: meters per meter, at the top
FLAME_SCALE = 1.15
# smoke: a steep part inside the shed, then a shallow part that leaves under the eave
SMOKE_RISE = dict(base=(0, 0, 1.05), height=1.9, radius=0.7, wind=(0.15, -0.99), lean_deg=30.0)
SMOKE_DRIFT = dict(height=3.4, radius=0.95, wind=(0.85, -0.50), lean_deg=62.0)
EMBER_COUNT = 70


def _bowl_radius(z):
    return BOWL_R0 + (z - BOWL_Z0) / (BOWL_Z1 - BOWL_Z0) * (BOWL_R1 - BOWL_R0)


def build(kit, mats, rng):
    root = kit.group("brazier")
    iron, embers, fire = mats["iron"], mats["embers"], mats["fire"]
    char = mats["wood_dark"]

    # bowl: tapered shell, rim ring, hoops and twelve staves that make it a basket
    mid_z = (BOWL_Z0 + BOWL_Z1) / 2
    kit.cylinder("bowl", BOWL_R0, BOWL_Z1 - BOWL_Z0, (0, 0, mid_z), mat=iron, segments=16,
                 radius_top=BOWL_R1, bevel=0.006, parent=root)
    kit.torus("rim", BOWL_R1 + 0.005, 0.028, (0, 0, BOWL_Z1 + 0.005), mat=iron,
              major_segments=20, minor_segments=6, parent=root)
    for i, z in enumerate((0.47, 0.60)):
        kit.torus(f"hoop_{i}", _bowl_radius(z) + 0.008, 0.022, (0, 0, z), mat=iron,
                  major_segments=20, minor_segments=5, parent=root)
    for i in range(12):
        a = 2 * math.pi * i / 12
        r0, r1 = _bowl_radius(BOWL_Z0) + 0.03, _bowl_radius(BOWL_Z1) + 0.03
        kit.beam(f"stave_{i}", (r0 * math.cos(a), r0 * math.sin(a), BOWL_Z0),
                 (r1 * math.cos(a), r1 * math.sin(a), BOWL_Z1 + 0.02), section=(0.022, 0.022),
                 mat=iron, bevel=0.003, parent=root)

    # legs: four splayed iron bars tied together by a low ring
    for i in range(4):
        a = math.radians(45 + 90 * i + kit.jitter(rng, 4))
        top = (0.25 * math.cos(a), 0.25 * math.sin(a), 0.52)
        foot = (0.35 * math.cos(a), 0.35 * math.sin(a), 0.0)
        kit.beam(f"leg_{i}", top, foot, section=(0.055, 0.055), mat=iron, bevel=0.006, parent=root)
    kit.torus("leg_ring", 0.325, 0.016, (0, 0, 0.14), mat=iron, major_segments=20,
              minor_segments=5, parent=root)

    # fuel: coal mound heaped over the rim, three charred logs, bright lumps
    kit.sphere("coals", 0.33, (0, 0, BOWL_Z1 - 0.02), scale=(1, 1, 0.6), mat=embers,
               segments=16, parent=root)
    for i, (yaw, pitch, off) in enumerate(((30, 74, (0.04, -0.03)), (-50, 78, (-0.05, 0.05)),
                                           (130, 80, (0.0, 0.07)))):
        kit.cylinder(f"log_{i}", 0.04, 0.42, (off[0], off[1], 0.93), rot_deg=(pitch, 0, yaw),
                     mat=char, segments=8, bevel=0.004, parent=root)
    for i in range(7):
        a = 2 * math.pi * i / 7 + kit.jitter(rng, 0.4)
        r = 0.19 + kit.jitter(rng, 0.04)
        kit.sphere(f"lump_{i}", 0.055 + kit.jitter(rng, 0.012),
                   (r * math.cos(a), r * math.sin(a), 0.875), scale=(1.1, 0.9, 0.7),
                   mat=embers, segments=8, parent=root)

    # flames: a tall core tongue, a ring of medium ones, and short licks over the rim
    zb = 0.90
    f = FLAME_SCALE
    _fire.flame(kit, fire, root, "flame_core", (0, 0, zb), 0.95 * f, 0.17 * f, lean=(0.10, -0.06),
                twist=1.5, phase=0.3)
    ring = ((15, 0.62, 0.12, 0.30), (85, 0.50, 0.11, 0.28), (150, 0.68, 0.12, 0.34),
            (215, 0.46, 0.10, 0.26), (275, 0.58, 0.11, 0.30), (335, 0.42, 0.10, 0.24))
    for i, (ang, h, rad, out) in enumerate(ring):
        a = math.radians(ang)
        _fire.flame(kit, fire, root, f"flame_{i}", (0.13 * math.cos(a), 0.13 * math.sin(a), zb - 0.03),
                    h * f, rad * f, lean=(out * math.cos(a) + WIND[0], out * math.sin(a) + WIND[1]),
                    twist=-1.4 + i * 0.55, phase=i * 1.9)
    for i, (dx, dy, h) in enumerate(((0.04, 0.02, 0.62), (-0.05, -0.03, 0.50))):
        _fire.flame(kit, fire, root, f"inner_{i}", (dx, dy, zb + 0.02), h * f, 0.085 * f,
                    lean=(0.12 + dx, -0.05 + dy), twist=1.0 + i, phase=3.1 + i * 2.0)
    for i in range(4):
        a = 2 * math.pi * i / 4 + 0.6
        _fire.flame(kit, fire, root, f"lick_{i}", (0.27 * math.cos(a), 0.27 * math.sin(a), zb - 0.05),
                    (0.26 + kit.jitter(rng, 0.05)) * f, 0.06 * f, lean=(0.5 * math.cos(a), 0.5 * math.sin(a)),
                    twist=1.0, phase=i * 2.3)

    # rising embers and the smoke plume
    _fire.sparks(kit, embers, root, "sparks", rng, EMBER_COUNT, (0, 0, 1.0), 3.2, 0.2, SPARK_WIND,
                 0.055)
    _fire.smoke(kit, mats["smoke"], root, "smoke_rise", **SMOKE_RISE)
    # the drifting part starts 55 % of the way up the rising part, so the two overlap
    start = _fire.plume_point(frac=0.55, **{k: SMOKE_RISE[k] for k in ("base", "height", "wind", "lean_deg")})
    _fire.smoke(kit, mats["smoke"], root, "smoke_drift", base=tuple(start), **SMOKE_DRIFT)
    return root
