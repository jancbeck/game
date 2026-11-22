"""Perched raven, about 0.4 m from beak to tail tip, head toward -Y. Origin at the feet."""

import math

LIGHTS = []

TILT = -28.0                 # body pitch about X: negative lifts the chest and drops the tail
BODY = (0.0, 0.0, 0.135)     # body center


def _to_world(p):
    """Map a point from the tilted body frame to root space."""
    c, s = math.cos(math.radians(TILT)), math.sin(math.radians(TILT))
    x, y, z = p
    return (BODY[0] + x, BODY[1] + y * c - z * s, BODY[2] + y * s + z * c)


def _tail(kit, mat, parent):
    """Flat wedge fanning out from the rump, ending in a rounded point."""
    outline = [(-0.032, 0.09), (0.032, 0.09), (0.056, 0.24), (0.0, 0.275), (-0.056, 0.24)]
    n = len(outline)
    verts = [_to_world((x, y, 0.006)) for x, y in outline] + \
            [_to_world((x, y, -0.006)) for x, y in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return kit.mesh("tail", verts, faces, mat=mat, parent=parent)


def build(kit, mats, rng):
    root = kit.group("crow")
    bird, beak = mats["feather"], mats["iron"]
    tilt = (TILT, 0, 0)

    # torso: body, chest, neck
    kit.sphere("body", 1.0, BODY, scale=(0.062, 0.125, 0.07), rot_deg=tilt, mat=bird,
               segments=14, parent=root)
    kit.sphere("chest", 1.0, _to_world((0, -0.085, 0.012)), scale=(0.058, 0.07, 0.062),
               rot_deg=tilt, mat=bird, segments=12, parent=root)
    kit.sphere("neck", 1.0, _to_world((0, -0.115, 0.05)), scale=(0.038, 0.04, 0.045),
               rot_deg=tilt, mat=bird, segments=10, parent=root)

    # head and beak
    turn = kit.jitter(rng, 0.008)
    hx, hy, hz = _to_world((0, -0.125, 0.07))
    hx += turn
    kit.sphere("head", 1.0, (hx, hy, hz), scale=(0.036, 0.042, 0.037), mat=bird, segments=12,
               parent=root)
    droop = math.radians(8)
    blen = 0.07
    bx, by, bz = hx, hy - 0.032, hz - 0.006
    kit.cylinder("beak", 0.021, blen,
                 (bx, by - math.cos(droop) * blen / 2, bz - math.sin(droop) * blen / 2),
                 rot_deg=(90 + 8, 0, 0), mat=beak, segments=8, radius_top=0.0, parent=root)

    # folded wings and tail
    for side, name in ((1, "wing_r"), (-1, "wing_l")):
        kit.sphere(name, 1.0, _to_world((side * 0.058, 0.035, 0.012)), scale=(0.022, 0.14, 0.055),
                   rot_deg=(TILT, 0, -side * 5), mat=bird, segments=12, parent=root)
    _tail(kit, bird, root)

    # legs and feet
    for side, name in ((1, "r"), (-1, "l")):
        foot = (side * 0.03, 0.0, 0.006)
        hip = _to_world((side * 0.032, 0.0, -0.045))
        kit.beam(f"leg_{name}", foot, hip, section=(0.011, 0.011), mat=bird, parent=root)
        kit.box(f"foot_{name}", (0.03, 0.065, 0.012), (side * 0.03, -0.012, 0.006), mat=bird,
                parent=root)
    return root
