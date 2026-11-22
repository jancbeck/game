"""Wall torch: iron back plate, arm and two rings hold a wooden torch tilted outward.

Origin is the mount point on the wall (XZ plane at y = 0); the torch sticks out toward -Y.
"""

import math

LIGHTS = [((0.0, -0.23, 0.50), (1.0, 0.45, 0.12), 400.0)]

TILT = 15.0          # degrees, top of the torch leans toward -Y
LENGTH = 0.55
BASE = (0.0, -0.07, -0.20)   # bottom end of the torch


def _flame(kit, mat, parent, name, base, height, radius, lean=(0.0, 0.0), twist=1.2, phase=0.0):
    """Tapered, slightly twisted flame tongue: elliptical rings that shrink to a point."""
    sides, rings = 6, 7
    bx, by, bz = base
    verts, faces = [], []
    for i in range(rings):
        t = i / rings
        r = radius * (1 - t) ** 0.7 * (0.65 + 0.35 * math.sin(min(1.0, t / 0.25) * math.pi / 2))
        cx = bx + lean[0] * t * t * height + 0.3 * radius * t * math.sin(5 * t + phase)
        cy = by + lean[1] * t * t * height + 0.3 * radius * t * math.cos(4 * t + phase)
        phi = twist * t
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ex, ey = r * math.cos(a), 0.6 * r * math.sin(a)
            verts.append((cx + ex * math.cos(phi) - ey * math.sin(phi),
                          cy + ex * math.sin(phi) + ey * math.cos(phi),
                          bz + t * height))
    verts.append((bx + lean[0] * height, by + lean[1] * height, bz + height))
    apex = len(verts) - 1
    for i in range(rings - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
    top = (rings - 1) * sides
    for k in range(sides):
        faces.append((top + k, top + (k + 1) % sides, apex))
    faces.append(tuple(range(sides))[::-1])
    return kit.mesh(name, verts, faces, mat=mat, parent=parent)


def build(kit, mats, rng):
    root = kit.group("torch_sconce")
    iron, wood, rope = mats["iron"], mats["wood_dark"], mats["rope"]
    fire, embers = mats["fire"], mats["embers"]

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

    # two rings hold the shaft, each on a short arm from the plate
    t_up = -BASE[2] / c
    up = along(t_up)
    low = along(0.08)
    kit.beam("arm_up", (0, -0.03, 0), (0, up[1] + 0.04, 0), section=(0.03, 0.03), mat=iron,
             bevel=0.004, parent=root)
    kit.torus("ring_up", 0.045, 0.01, up, rot_deg=tilt, mat=iron, major_segments=16,
              minor_segments=5, parent=root)
    kit.beam("arm_low", (0, -0.03, low[2]), (0, low[1] + 0.035, low[2]), section=(0.028, 0.028),
             mat=iron, bevel=0.004, parent=root)
    kit.torus("ring_low", 0.04, 0.009, low, rot_deg=tilt, mat=iron, major_segments=16,
              minor_segments=5, parent=root)

    # torch: tapered wooden shaft, rope wrap, iron cup, glowing fuel
    mid = along(LENGTH / 2)
    kit.cylinder("shaft", 0.032, LENGTH, mid, rot_deg=tilt, mat=wood, segments=10,
                 radius_top=0.045, bevel=0.003, parent=root)
    kit.torus("wrap", 0.046, 0.009, along(0.40), rot_deg=tilt, mat=rope, major_segments=14,
              minor_segments=5, parent=root)
    kit.cylinder("cup", 0.05, 0.10, along(0.52), rot_deg=tilt, mat=iron, segments=10,
                 radius_top=0.072, bevel=0.003, parent=root)
    top = along(0.58)
    kit.sphere("fuel", 0.06, top, scale=(1, 1, 0.55), mat=embers, segments=10, parent=root)

    # flame: one tall tongue and two shorter ones, leaning slightly outward
    base = (top[0], top[1], top[2] + 0.015)
    _flame(kit, fire, root, "flame_core", base, 0.32, 0.06, lean=(0.0, -0.12), twist=1.3, phase=0.4)
    _flame(kit, fire, root, "flame_l", (base[0] - 0.03, base[1] + 0.005, base[2] - 0.01), 0.20, 0.04,
           lean=(-0.2, -0.08), twist=-1.2, phase=2.0)
    _flame(kit, fire, root, "flame_r", (base[0] + 0.03, base[1] - 0.01, base[2] - 0.01), 0.17, 0.038,
           lean=(0.2, -0.1), twist=1.0, phase=4.0)
    return root
