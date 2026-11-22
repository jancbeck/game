"""Wall torch: iron back plate, arm and two rings hold a wooden stick tilted outward.

The stick ends in a rag-wrapped, pitch-soaked head that burns with soft flame tongues,
a few embers and a thin wisp of smoke.
Origin is the mount point on the wall (XZ plane at y = 0); the torch sticks out toward -Y.
"""

import math

from . import _fire

LIGHTS = [((0.0, -0.40, 0.58), (1.0, 0.36, 0.07), 150.0)]

TILT = 15.0          # degrees, top of the torch leans toward -Y
LENGTH = 0.64
BASE = (0.0, -0.07, -0.20)   # bottom end of the torch
WIND = (0.12, -0.34)         # lateral drift in meters per meter of height


def build(kit, mats, rng):
    root = kit.group("torch_sconce")
    iron, wood, rope = mats["iron"], mats["wood_dark"], mats["rope"]
    burlap, fire, embers = mats["burlap"], mats["fire"], mats["embers"]

    s, c = math.sin(math.radians(TILT)), math.cos(math.radians(TILT))

    def along(t):
        """Point on the torch axis, t meters up from its bottom end."""
        return (BASE[0], BASE[1] - t * s, BASE[2] + t * c)

    tilt = (TILT, 0, 0)

    # back plate and rivets
    kit.box("plate", (0.14, 0.03, 0.30), (0, -0.015, 0), mat=iron, bevel=0.006, parent=root)
    for i, (x, z) in enumerate(((-0.045, 0.11), (0.045, 0.11), (-0.045, -0.11), (0.045, -0.11))):
        kit.cylinder(f"rivet_{i}", 0.012, 0.014, (x, -0.036, z), rot_deg=(90, 0, 0), mat=iron,
                     segments=8, parent=root)

    # two rings hold the stick, each on a short arm from the plate
    t_up = -BASE[2] / c
    up = along(t_up)
    low = along(0.08)
    kit.beam("arm_up", (0, -0.03, 0), (0, up[1] + 0.04, 0), section=(0.03, 0.03), mat=iron,
             bevel=0.004, parent=root)
    kit.torus("ring_up", 0.040, 0.010, up, rot_deg=tilt, mat=iron, major_segments=16,
              minor_segments=5, parent=root)
    kit.beam("arm_low", (0, -0.03, low[2]), (0, low[1] + 0.035, low[2]), section=(0.028, 0.028),
             mat=iron, bevel=0.004, parent=root)
    kit.torus("ring_low", 0.036, 0.009, low, rot_deg=tilt, mat=iron, major_segments=16,
              minor_segments=5, parent=root)

    # wooden stick, slightly thicker toward the head
    kit.cylinder("stick", 0.026, 0.46, along(0.23), rot_deg=tilt, mat=wood, segments=10,
                 radius_top=0.032, bevel=0.003, parent=root)

    # wrapped head: burlap bulb bound with rope, scorched at the top, rag ends hanging
    kit.sphere("head", 0.062, along(0.50), scale=(1.0, 1.0, 1.55), rot_deg=tilt, mat=burlap,
               segments=14, parent=root)
    for i, (t, r) in enumerate(((0.43, 0.050), (0.48, 0.060), (0.53, 0.062), (0.58, 0.052))):
        kit.torus(f"wrap_{i}", r, 0.008, along(t), rot_deg=tilt, mat=rope, major_segments=14,
                  minor_segments=5, parent=root)
    kit.cylinder("char", 0.052, 0.045, along(0.585), rot_deg=tilt, mat=wood, segments=12,
                 radius_top=0.058, parent=root)
    for i in range(3):
        a = 2 * math.pi * i / 3 + kit.jitter(rng, 0.5)
        p = along(0.44)
        kit.cylinder(f"rag_{i}", 0.009, 0.07, (p[0] + 0.055 * math.cos(a), p[1] + 0.055 * math.sin(a),
                                               p[2] - 0.02), rot_deg=(8 * math.sin(a), -8 * math.cos(a), 0),
                     mat=burlap, segments=5, radius_top=0.004, parent=root)
    top = along(0.605)
    kit.sphere("fuel", 0.052, top, scale=(1, 1, 0.5), rot_deg=tilt, mat=embers, segments=12,
               parent=root)

    # flame: a tall tongue, two side tongues and a few short licks around the rim
    base = (top[0], top[1], top[2] + 0.01)
    _fire.flame(kit, fire, root, "flame_core", base, 0.52, 0.075, lean=(0.06, -0.14), twist=1.4,
                phase=0.4)
    _fire.flame(kit, fire, root, "flame_l", (base[0] - 0.03, base[1] + 0.01, base[2] - 0.01), 0.34,
                0.054, lean=(-0.22, -0.06), twist=-1.2, phase=2.0)
    _fire.flame(kit, fire, root, "flame_r", (base[0] + 0.03, base[1] - 0.012, base[2] - 0.01), 0.29,
                0.050, lean=(0.24, -0.12), twist=1.0, phase=4.0)
    _fire.flame(kit, fire, root, "flame_b", (base[0] + 0.005, base[1] - 0.04, base[2] - 0.01), 0.24,
                0.042, lean=(0.05, -0.3), twist=0.8, phase=5.3)

    # embers and a thin wisp of smoke
    _fire.sparks(kit, embers, root, "sparks", rng, 9, (base[0], base[1], base[2] + 0.15), 1.0, 0.05,
                 WIND, 0.035)
    _fire.smoke(kit, mats["smoke"], root, "smoke", (base[0], base[1], base[2] + 0.15), 1.6, 0.30,
                WIND, 8.0)
    return root
