"""Stone spire for a tower roof: plinth with cap, slender four-sided pyramid, iron finial.

Origin at the base center on Z = 0. The 0.9 m plinth is 0.6 m tall including its
cap, the pyramid rises 3.0 m above it to a point (z = 3.6) and the finial adds
about 0.35 m. Two string courses ring the pyramid.
"""

PLINTH = 0.9
PLINTH_H = 0.6
CAP = 0.96
CAP_H = 0.08
BASE_HW = 0.30           # pyramid half-width at the plinth top
PYRAMID_H = 3.0
BANDS = (0.34, 0.68)     # string-course heights as a fraction of the pyramid


def _half_width(t):
    return BASE_HW * (1 - t)


def _pyramid(kit, mat, parent):
    z0, z1 = PLINTH_H, PLINTH_H + PYRAMID_H
    h = BASE_HW
    verts = [(-h, -h, z0), (h, -h, z0), (h, h, z0), (-h, h, z0), (0, 0, z1)]
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)]
    return kit.mesh("pyramid", verts, faces, mat=mat, parent=parent)


def build(kit, mats, rng):
    root = kit.group("spire")
    stone, iron = mats["stone_wall"], mats["iron"]

    kit.box("plinth", (PLINTH, PLINTH, PLINTH_H - CAP_H), (0, 0, (PLINTH_H - CAP_H) / 2),
            mat=stone, bevel=0.015, parent=root)
    kit.box("plinth_cap", (CAP, CAP, CAP_H), (0, 0, PLINTH_H - CAP_H / 2),
            mat=stone, bevel=0.012, parent=root)
    _pyramid(kit, stone, root)

    for n, t in enumerate(BANDS):
        w = 2 * _half_width(t) + 0.06
        kit.box(f"band_{n}", (w, w, 0.07), (0, 0, PLINTH_H + t * PYRAMID_H),
                mat=stone, bevel=0.008, parent=root)

    tip = PLINTH_H + PYRAMID_H
    kit.sphere("finial_ball", 0.05, (0, 0, tip + 0.02), mat=iron, segments=12, parent=root)
    kit.cylinder("finial_spike", 0.022, 0.30, (0, 0, tip + 0.19), mat=iron, segments=8,
                 radius_top=0.004, parent=root)
    return root
