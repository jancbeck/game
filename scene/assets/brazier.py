"""Iron fire basket on four splayed legs, with charred logs, glowing coals and flames.

Footprint is centered on X/Y = 0, rests on Z = 0, rim at about 0.8 m.
"""

import math

LIGHTS = [((0.0, 0.0, 1.15), (1.0, 0.45, 0.12), 600.0)]

BOWL_Z0, BOWL_Z1 = 0.38, 0.77
BOWL_R0, BOWL_R1 = 0.24, 0.35


def _bowl_radius(z):
    return BOWL_R0 + (z - BOWL_Z0) / (BOWL_Z1 - BOWL_Z0) * (BOWL_R1 - BOWL_R0)


def _flame(kit, mat, parent, name, base, height, radius, lean=(0.0, 0.0), twist=1.2, phase=0.0):
    """Tapered, slightly twisted flame tongue: elliptical rings that shrink to a point."""
    sides, rings = 6, 7
    bx, by, bz = base
    verts, faces = [], []
    cx = cy = 0.0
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
    root = kit.group("brazier")
    iron, embers, fire = mats["iron"], mats["embers"], mats["fire"]
    char = mats["wood_dark"]

    # bowl: tapered shell, rim ring and two hoops
    mid_z = (BOWL_Z0 + BOWL_Z1) / 2
    kit.cylinder("bowl", BOWL_R0, BOWL_Z1 - BOWL_Z0, (0, 0, mid_z), mat=iron, segments=16,
                 radius_top=BOWL_R1, bevel=0.006, parent=root)
    kit.torus("rim", BOWL_R1 + 0.005, 0.028, (0, 0, BOWL_Z1 + 0.005), mat=iron,
              major_segments=20, minor_segments=6, parent=root)
    for i, z in enumerate((0.47, 0.60)):
        kit.torus(f"hoop_{i}", _bowl_radius(z) + 0.008, 0.022, (0, 0, z), mat=iron,
                  major_segments=20, minor_segments=5, parent=root)

    # legs: four splayed iron bars tied together by a low ring
    for i in range(4):
        a = math.radians(45 + 90 * i + kit.jitter(rng, 4))
        top = (0.25 * math.cos(a), 0.25 * math.sin(a), 0.52)
        foot = (0.35 * math.cos(a), 0.35 * math.sin(a), 0.0)
        kit.beam(f"leg_{i}", top, foot, section=(0.055, 0.055), mat=iron, bevel=0.006, parent=root)
    kit.torus("leg_ring", 0.325, 0.016, (0, 0, 0.14), mat=iron, major_segments=20,
              minor_segments=5, parent=root)

    # fuel: coal mound, two charred logs, a few bright lumps
    kit.sphere("coals", 0.31, (0, 0, BOWL_Z1 - 0.01), scale=(1, 1, 0.5), mat=embers,
               segments=14, parent=root)
    for i, (yaw, pitch, off) in enumerate(((30, 74, (0.04, -0.03)), (-50, 78, (-0.05, 0.05)))):
        kit.cylinder(f"log_{i}", 0.04, 0.40, (off[0], off[1], 0.9), rot_deg=(pitch, 0, yaw),
                     mat=char, segments=8, bevel=0.004, parent=root)
    for i in range(5):
        a = 2 * math.pi * i / 5 + kit.jitter(rng, 0.4)
        r = 0.17 + kit.jitter(rng, 0.03)
        kit.sphere(f"lump_{i}", 0.055 + kit.jitter(rng, 0.012),
                   (r * math.cos(a), r * math.sin(a), 0.855), scale=(1.1, 0.9, 0.7),
                   mat=embers, segments=8, parent=root)

    # flames: tall central tongue and four leaning around it
    zb = 0.86
    _flame(kit, fire, root, "flame_core", (0, 0, zb), 0.66, 0.15, lean=(0.05, 0.0), twist=1.4, phase=0.3)
    for i, (ang, h, rad) in enumerate(((20, 0.44, 0.10), (110, 0.38, 0.09),
                                       (200, 0.50, 0.095), (290, 0.36, 0.085))):
        a = math.radians(ang)
        _flame(kit, fire, root, f"flame_{i}", (0.12 * math.cos(a), 0.12 * math.sin(a), zb - 0.02),
               h, rad, lean=(0.35 * math.cos(a), 0.35 * math.sin(a)), twist=-1.2 + i * 0.5,
               phase=i * 1.7)
    return root
