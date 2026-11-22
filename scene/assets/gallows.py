"""Gallows: timber execution platform with stair, uprights, crossbeam and noose.

Footprint: deck 3.6 m (x) by 3.0 m (y), deck top at z = 1.6. The stair leaves
the front edge (-Y) and descends toward the camera. The two uprights stand on
the left and right deck edges slightly behind the middle and carry a crossbeam
along X. The noose hangs from the crossbeam over the deck.
"""

import math

HX, HY = 1.8, 1.5          # deck half extents
DECK_TOP = 1.6
LEG = 0.22                 # square leg section
LX, LY = HX - LEG / 2, HY - LEG / 2
UP_Y = 0.35                # uprights sit a little behind the deck middle
UP_W = 0.32
UP_TOP = 4.4
BEAM_Z = 4.55
NOOSE_X = -0.55

STAIR_STEPS = 7
STAIR_RISE = (DECK_TOP) / STAIR_STEPS
STAIR_RUN = 0.25
STAIR_X = -0.2             # stair centerline
STAIR_W = 1.12
FRONT_EDGE = -HY


def _stair_top(y):
    """Height of the stringer's upper edge at depth y (slightly under tread tops)."""
    slope = STAIR_RISE / STAIR_RUN
    return slope * (y - FRONT_EDGE) + 6.5 * STAIR_RISE - 0.03


def build(kit, mats, rng):
    wd, wo, rp = mats["wood_dark"], mats["wood_old"], mats["rope"]
    root = kit.group("gallows")
    J = lambda a: kit.jitter(rng, a)

    def post(name, x, y, top, size=LEG, bottom=0.0):
        return kit.box(name, (size, size, top - bottom),
                       (x + J(0.008), y + J(0.008), (top + bottom) / 2),
                       (J(0.4), J(0.4), J(1.5)), wd, 0.015, root)

    def timber(name, size, loc, rot=(0, 0, 0), mat=None, bevel=0.015):
        return kit.box(name, size, loc, (rot[0] + J(0.3), rot[1] + J(0.3), rot[2] + J(0.4)),
                       mat or wd, bevel, root)

    # --- deck frame ------------------------------------------------------------------
    front_xs = [-LX, -0.85, 0.45, LX]
    back_xs = [-LX, 0.0, LX]
    tall = {(-LX, -LY): 2.5, (-0.85, -LY): 2.5, (0.45, -LY): 2.5}
    for x in front_xs:
        post(f"leg_f_{x:+.2f}", x, -LY, tall.get((x, -LY), 1.95 if abs(x) == LX else 1.53))
    for x in back_xs:
        post(f"leg_b_{x:+.2f}", x, LY, 1.95 if abs(x) == LX else 1.53)

    # uprights double as the mid-side legs
    for sx in (-1, 1):
        kit.box(f"upright_{sx:+d}", (UP_W, UP_W, UP_TOP), (sx * LX + J(0.006), UP_Y, UP_TOP / 2),
                (J(0.3), J(0.3), J(1.0)), wd, 0.02, root)

    # rim beams under the boards and low girts
    for sy in (-1, 1):
        timber(f"rim_y{sy:+d}", (2 * HX, 0.14, 0.2), (0, sy * (HY - 0.07), 1.43))
        timber(f"girt_y{sy:+d}", (2 * LX, 0.1, 0.14), (0, sy * (LY + 0.0), 0.3))
    for sx in (-1, 1):
        timber(f"rim_x{sx:+d}", (0.14, 2 * HY - 0.28, 0.2), (sx * (HX - 0.07), 0, 1.43))
        timber(f"girt_x{sx:+d}", (0.1, 2 * LY, 0.14), (sx * LX, 0, 0.3))
    for i, x in enumerate((-1.2, -0.4, 0.4, 1.2)):
        timber(f"joist_{i}", (0.1, 2 * HY - 0.28, 0.14), (x, 0, 1.46))

    # X cross-bracing between legs on every face
    def x_brace(tag, along_x, fixed, a, b, la, lb):
        for k, (za, zb, off) in enumerate(((0.36, 1.36, 0.03), (1.36, 0.36, -0.03))):
            if along_x:
                p0, p1 = (a + la, fixed + off, za), (b - lb, fixed + off, zb)
            else:
                p0, p1 = (fixed + off, a + la, za), (fixed + off, b - lb, zb)
            kit.beam(f"brace_{tag}_{k}", p0, p1, (0.06, 0.1), wd, 0.01, parent=root)

    h = LEG / 2
    for i, (a, b) in enumerate(((-LX, -0.85), (0.45, LX))):
        x_brace(f"front{i}", True, -LY, a, b, h, h)
    for i, (a, b) in enumerate(((-LX, 0.0), (0.0, LX))):
        x_brace(f"back{i}", True, LY, a, b, h, h)
    for sx in (-1, 1):
        x_brace(f"side{sx:+d}a", False, sx * LX, -LY, UP_Y, h, UP_W / 2)
        x_brace(f"side{sx:+d}b", False, sx * LX, UP_Y, LY, UP_W / 2, h)

    # --- deck boards -----------------------------------------------------------------
    n_boards = 15
    for i in range(n_boards):
        y = -1.4 + i * 0.2 + J(0.006)
        length = 2 * HX - rng.uniform(0.0, 0.07)
        kit.box(f"board_{i:02d}", (length, 0.186 + J(0.006), 0.07),
                (J(0.03), y, DECK_TOP - 0.035 + J(0.006)),
                (J(0.5), J(0.4), J(0.35)), wo, 0.01, root)

    # --- stair -----------------------------------------------------------------------
    for i in range(1, STAIR_STEPS):
        yc = FRONT_EDGE - (6.5 - i) * STAIR_RUN
        kit.box(f"tread_{i}", (STAIR_W, STAIR_RUN - 0.015, 0.05),
                (STAIR_X + J(0.01), yc + J(0.01), i * STAIR_RISE - 0.025 + J(0.005)),
                (J(0.5), J(0.4), J(1.0)), wo, 0.008, root)

    y_far, y_near = FRONT_EDGE - 6 * STAIR_RUN - 0.02, FRONT_EDGE + 0.1
    thick = 0.30
    zu_near = _stair_top(y_near)
    y_foot = FRONT_EDGE + (thick - (_stair_top(FRONT_EDGE))) / (STAIR_RISE / STAIR_RUN)
    profile = [(y_far, 0.0), (y_far, max(_stair_top(y_far), 0.03)), (y_near, zu_near),
               (y_near, zu_near - thick), (y_foot, 0.0)]
    n = len(profile)
    side_x = (STAIR_X - STAIR_W / 2 - 0.06, STAIR_X + STAIR_W / 2 + 0.06)
    for sx in side_x:
        verts = [(sx - 0.04, y, z) for y, z in profile] + [(sx + 0.04, y, z) for y, z in profile]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        kit.mesh(f"stringer_{sx:+.2f}", verts, faces, mat=wd, parent=root, bevel=0.01)

    # stair rails: top posts are the tall front legs; bottom posts stand at the stair foot
    y_bot = FRONT_EDGE - 6 * STAIR_RUN + 0.2
    for sx in side_x:
        rail_hi = (sx, -LY, 2.37)
        rail_lo = (sx, y_bot, _stair_top(y_bot) + 0.82)
        kit.beam(f"rail_{sx:+.2f}", rail_hi, rail_lo, (0.08, 0.08), wd, 0.01, parent=root)
        kit.box(f"rail_post_{sx:+.2f}", (0.1, 0.1, rail_lo[2]),
                (sx, y_bot, rail_lo[2] / 2), (J(0.4), J(0.4), 0), wd, 0.01, root)
    kit.beam("rail_corner", (-LX, -LY, 2.3), (-0.85, -LY, 2.3), (0.09, 0.08), wd, 0.01, parent=root)

    # --- crossbeam, caps, braces -----------------------------------------------------
    kit.box("crossbeam", (4.3, 0.3, 0.34), (0, UP_Y, BEAM_Z), (J(0.3), J(0.4), 0.6), wd, 0.02, root)
    for sx in (-1, 1):
        kit.box(f"cap_{sx:+d}", (0.38, 0.36, 0.12), (sx * LX, UP_Y, BEAM_Z + 0.23),
                (0, 0, J(1.5)), wd, 0.015, root)
        # knee brace under the crossbeam, toward the middle
        kit.beam(f"knee_{sx:+d}", (sx * (LX - UP_W / 2), UP_Y, 3.45), (sx * 0.55, UP_Y, BEAM_Z - 0.12),
                 (0.11, 0.13), wd, 0.012, parent=root)
        # base strut from the upright down to the deck, toward the front
        kit.beam(f"strut_{sx:+d}", (sx * LX, UP_Y - UP_W / 2 + 0.03, 3.1), (sx * LX, -0.95, DECK_TOP + 0.05),
                 (0.12, 0.14), wd, 0.012, parent=root)

    # --- noose -----------------------------------------------------------------------
    nx, ny = NOOSE_X, UP_Y
    beam_bot = BEAM_Z - 0.17
    kit.cylinder("noose_rope", 0.034, beam_bot - 3.05, (nx, ny, (beam_bot + 3.05) / 2),
                 (1.5, 1.0, 0), rp, 8, parent=root)
    kit.cylinder("noose_knot", 0.052, 0.2, (nx, ny, 3.0), (1.5, 1.0, 0), rp, 8, parent=root)
    kit.torus("noose_loop", 0.2, 0.03, (nx, ny, 2.78), (90, 0, 28), rp, 20, 6, root)
    kit.cylinder("noose_tail", 0.022, 0.32, (nx + 0.03, ny, 2.82), (0, 12, 0), rp, 6, parent=root)
    for i in range(5):
        kit.torus(f"wrap_{i}", 0.178, 0.03, (nx - 0.11 + i * 0.055 + J(0.006), ny, BEAM_Z),
                  (J(2), 90 + J(5), J(2)), rp, 16, 5, root)
    return root
