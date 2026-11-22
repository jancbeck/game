"""Small arched window with a warm glow behind iron bars, set in a stone surround.

Origin: center of the opening on the wall face (XZ plane at y = 0, the wall is not part of this
prop). The opening is 0.40 m wide and 0.80 m high: straight sides from z = -0.4 to the springing
line at z = 0.2, then a round arch to z = 0.4. The surround stands 0.18 m proud toward -Y and the
sill 0.3 m, so the glowing panel sits recessed in the reveal.

The room is only hinted at: a dark void fills the opening, a lit patch of far wall shows in it
with a slanted shadow edge, a ceiling beam crosses it and a plank shutter stands half open on one
side. Three vertical bars and two cross bars guard the opening. One point light just under the
sill washes the stone around the window.
"""

import math

HALF = 0.2               # half the opening width, also the arch radius
Z_BOT = -0.4
SPRING = 0.2             # z of the springing line
REVEAL = 0.18            # how far the surround stands out from the wall
STONES = 7               # voussoirs; the middle one is the keystone

LIGHTS = [((0.0, -0.32, -0.12), (1.0, 0.45, 0.12), 24.0)]


def _wedge(kit, name, a0, a1, r0, r1, y0, y1, mat, parent):
    """Arch stone between angles a0..a1 (radians from +X) and radii r0..r1, from y0 to y1."""
    verts = []
    for a in (a0, a1):
        for r in (r0, r1):
            for y in (y0, y1):
                verts.append((r * math.cos(a), y, SPRING + r * math.sin(a)))
    v = lambda i, j, k: i * 4 + j * 2 + k  # noqa: E731
    faces = [
        (v(0, 0, 0), v(0, 1, 0), v(0, 1, 1), v(0, 0, 1)),
        (v(1, 0, 0), v(1, 0, 1), v(1, 1, 1), v(1, 1, 0)),
        (v(0, 0, 0), v(0, 0, 1), v(1, 0, 1), v(1, 0, 0)),
        (v(0, 1, 0), v(1, 1, 0), v(1, 1, 1), v(0, 1, 1)),
        (v(0, 0, 0), v(1, 0, 0), v(1, 1, 0), v(0, 1, 0)),
        (v(0, 0, 1), v(0, 1, 1), v(1, 1, 1), v(1, 0, 1)),
    ]
    return kit.mesh(name, verts, faces, mat=mat, parent=parent, bevel=0.012)


def _surround(kit, mats, rng, root):
    stone = mats["stone_wall"]
    step = math.pi / STONES
    for i in range(STONES):
        r1 = HALF + 0.12 + kit.jitter(rng, 0.015) + (0.03 if i % 2 == 0 else 0.0)
        if i == STONES // 2:
            r1 = HALF + 0.17
        _wedge(kit, f"voussoir_{i}", i * step + 0.01, (i + 1) * step - 0.01,
               HALF + kit.jitter(rng, 0.004), r1, -REVEAL + kit.jitter(rng, 0.02), 0.0, stone, root)

    # jamb stones, alternating widths, from the sill to the springing line
    courses = 3
    h = (SPRING - Z_BOT) / courses
    for side in (-1, 1):
        for c in range(courses):
            w = (0.13, 0.20)[(c + (side > 0)) % 2] + kit.jitter(rng, 0.01)
            d = REVEAL - abs(kit.jitter(rng, 0.02))
            kit.box(f"jamb_{'R' if side > 0 else 'L'}{c}", (w, d, h - 0.012),
                    (side * (HALF + w / 2), -d / 2, Z_BOT + c * h + h / 2), mat=stone, bevel=0.012,
                    parent=root)

    # sill: one long stone that projects past the surround
    kit.box("sill", (0.8, 0.30, 0.07), (0, -0.15, Z_BOT - 0.035), mat=stone, bevel=0.014,
            parent=root)


def _arch_outline(n=14):
    pts = [(-HALF, Z_BOT), (HALF, Z_BOT)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((HALF * math.cos(a), SPRING + HALF * math.sin(a)))
    return pts


def _glow(kit, mats, rng, root):
    """Dark room void with a lit patch of far wall in it, a ceiling beam and a half-open shutter."""
    flip = rng.choice((-1, 1))
    void = [(x, -0.025, z) for x, z in _arch_outline()]
    kit.mesh("void", void, [tuple(range(len(void)))], mat=mats["wood_dark"], parent=root)

    # lit far wall seen at an angle: smaller than the opening, low on one side, with a slanted
    # shadow edge from above; a dark ledge hides its brightest bottom strip
    patch = [(0.0, -0.40), (0.19, -0.40), (0.19, 0.18), (0.14, 0.31), (0.06, 0.33),
             (-0.08, 0.08)]
    tilt = math.radians(25.0)
    verts = [(flip * x, -0.03 - x * math.sin(tilt) * 0.5, z) for x, z in patch]
    faces = [tuple(range(len(verts)))] if flip > 0 else [tuple(range(len(verts)))[::-1]]
    kit.mesh("glow", verts, faces, mat=mats["fire"], parent=root)
    kit.box("ledge", (2 * HALF - 0.01, 0.10, 0.17), (0, -0.075, Z_BOT + 0.085), mat=mats["wood_dark"],
            bevel=0.004, parent=root)

    # ceiling beam seen across the opening, a little off level
    kit.box("beam", (2 * HALF + 0.12, 0.05, 0.055), (0, -0.07, 0.10 + kit.jitter(rng, 0.03)),
            rot_deg=(0, kit.jitter(rng, 3.0), 0), mat=mats["wood_dark"], bevel=0.004, parent=root)

    # plank shutter hinged on one jamb, swung out into the reveal
    pivot = kit.group("shutter", (-flip * (HALF - 0.005), -0.06, 0.0), parent=root)
    pivot.rotation_euler = (0, 0, math.radians(-flip * 20.0))
    for k in range(2):
        kit.box(f"shutter_plank_{k}", (0.085, 0.025, 0.62),
                (flip * (0.045 + k * 0.088), 0, Z_BOT + 0.31), mat=mats["door_wood"], bevel=0.004,
                parent=pivot)
    kit.box("shutter_strap", (0.17, 0.012, 0.04), (flip * 0.09, -0.016, -0.2), mat=mats["iron"],
            parent=pivot)


def _bars(kit, mats, root):
    iron = mats["iron"]
    for i, x in enumerate((-0.1, 0.0, 0.1)):
        top = SPRING + math.sqrt(max(HALF ** 2 - x ** 2, 0.0)) + 0.02
        kit.beam(f"bar_{i}", (x, -0.15, Z_BOT - 0.03), (x, -0.15, top), section=(0.014, 0.014),
                 mat=iron, bevel=0.002, parent=root)
    kit.box("cross_bar", (2 * HALF + 0.06, 0.012, 0.014), (0, -0.15, -0.05), mat=iron, parent=root)
    kit.box("cross_bar_hi", (2 * HALF + 0.06, 0.012, 0.014), (0, -0.15, 0.22), mat=iron,
            parent=root)


def build(kit, mats, rng):
    root = kit.group("lit_window")
    _surround(kit, mats, rng, root)
    _glow(kit, mats, rng, root)
    _bars(kit, mats, root)
    return root
