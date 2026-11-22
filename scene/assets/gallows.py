"""Gallows: timber execution platform with stair, uprights, crossbeam, trapdoor and noose.

Footprint: deck 3.6 m (x) by 3.0 m (y), deck top at z = 1.6. The stair leaves
the front edge (-Y) and descends toward the camera. The two uprights stand on
the left and right deck edges slightly behind the middle and carry a crossbeam
along X. A hinged trapdoor with a bolt and lever sits under the noose. The noose is
a laid hemp rope (3 cm thick) wrapped four times round the crossbeam, hanging in front
of it to a hangman's knot (a coil of wraps) and an oval loop. Iron straps and bolts
join the timber joints.
"""

import math

from ._sweep import rope

HX, HY = 1.8, 1.5          # deck half extents
DECK_TOP = 1.6
LEG = 0.22                 # square leg section
LX, LY = HX - LEG / 2, HY - LEG / 2
UP_Y = 0.35                # uprights sit a little behind the deck middle
UP_W = 0.32
UP_TOP = 4.4
BEAM_Z = 4.55
NOOSE_X = -0.55

TRAP_X0, TRAP_X1 = -1.05, -0.05    # trapdoor leaf, hinged on the -X edge
TRAP_BOARDS = (6, 7, 8, 9)         # deck boards (by index) that form the leaf
TRAP_GAP = 0.027                   # open seam round the leaf
ROPE_R = 0.015                     # 3 cm rope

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
    wd, wo, rp, iron = mats["wood_dark"], mats["wood_old"], mats["rope"], mats["iron"]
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

    # --- deck boards and trapdoor ----------------------------------------------------
    n_boards = 15
    for i in range(n_boards):
        y = -1.4 + i * 0.2 + J(0.006)
        w = 0.186 + J(0.006)
        length = 2 * HX - rng.uniform(0.0, 0.07)
        if i in TRAP_BOARDS:
            # the board is cut into a left piece, the hinged leaf and a right piece
            x_l, x_r = TRAP_X0 - TRAP_GAP, TRAP_X1 + TRAP_GAP
            kit.box(f"board_{i:02d}_l", (x_l + HX, w, 0.07), ((x_l - HX) / 2, y, DECK_TOP - 0.035 + J(0.004)),
                    (J(0.5), J(0.4), J(0.35)), wo, 0.01, root)
            kit.box(f"board_{i:02d}_r", (HX - x_r, w, 0.07), ((x_r + HX) / 2, y, DECK_TOP - 0.035 + J(0.004)),
                    (J(0.5), J(0.4), J(0.35)), wo, 0.01, root)
            inset = 0.013 if i in (TRAP_BOARDS[0], TRAP_BOARDS[-1]) else 0.0
            ly = y + inset * (1 if i == TRAP_BOARDS[0] else -1 if i == TRAP_BOARDS[-1] else 0)
            kit.box(f"leaf_{i:02d}", (TRAP_X1 - TRAP_X0 - 0.01, w - inset * 2, 0.066),
                    ((TRAP_X0 + TRAP_X1) / 2, ly, DECK_TOP - 0.037),
                    (J(0.3), J(0.3), J(0.3)), wd, 0.008, root)
            continue
        kit.box(f"board_{i:02d}", (length, w, 0.07), (J(0.03), y, DECK_TOP - 0.035 + J(0.006)),
                (J(0.5), J(0.4), J(0.35)), wo, 0.01, root)

    ty0 = -1.4 + TRAP_BOARDS[0] * 0.2 - 0.093 + 0.013
    ty1 = -1.4 + TRAP_BOARDS[-1] * 0.2 + 0.093 - 0.013
    tcy = (ty0 + ty1) / 2
    tcx = (TRAP_X0 + TRAP_X1) / 2
    # dark frame timbers under the seams make the outline read
    for sy, ye in ((-1, ty0), (1, ty1)):
        timber(f"trap_frame_y{sy:+d}", (TRAP_X1 - TRAP_X0 + 0.16, 0.08, 0.1), (tcx, ye + sy * TRAP_GAP / 2, 1.48))
    for sx, xe in ((-1, TRAP_X0), (1, TRAP_X1)):
        timber(f"trap_frame_x{sx:+d}", (0.08, ty1 - ty0 + 0.16, 0.1), (xe + sx * TRAP_GAP / 2, tcy, 1.48))
    # hinges on the -X edge, bolt housing on the +X edge, hasp bar toward the lever
    for hy in (ty0 + 0.12, ty1 - 0.12):
        kit.box(f"hinge_strap_{hy:+.2f}", (0.34, 0.05, 0.012), (TRAP_X0 + 0.12, hy, DECK_TOP + 0.002),
                mat=iron, bevel=0.003, parent=root)
        kit.cylinder(f"hinge_pin_{hy:+.2f}", 0.017, 0.07, (TRAP_X0 - 0.04, hy, DECK_TOP - 0.004),
                     (90, 0, 0), iron, 8, parent=root)
        for dx in (0.0, 0.14, 0.28):
            kit.cylinder(f"hinge_rivet_{hy:+.2f}_{dx}", 0.011, 0.01, (TRAP_X0 - 0.02 + dx, hy, DECK_TOP + 0.012),
                         mat=iron, segments=6, parent=root)
    kit.box("bolt_housing", (0.10, 0.16, 0.045), (TRAP_X1 + 0.06, tcy, DECK_TOP + 0.022), mat=iron,
            bevel=0.004, parent=root)
    LEV_X = 0.34
    kit.box("hasp_bar", (LEV_X - TRAP_X1 - 0.08, 0.03, 0.012), ((LEV_X + TRAP_X1 + 0.08) / 2, tcy, DECK_TOP + 0.006),
            mat=iron, bevel=0.003, parent=root)

    # lever: slotted base plate, two cheeks with a pivot bolt, a tapered handle with an iron cap
    kit.box("lever_plate", (0.22, 0.16, 0.014), (LEV_X, tcy, DECK_TOP + 0.007), mat=iron, bevel=0.003, parent=root)
    for sy in (-1, 1):
        kit.box(f"lever_cheek_{sy:+d}", (0.14, 0.014, 0.13), (LEV_X, tcy + sy * 0.035, DECK_TOP + 0.07),
                mat=iron, bevel=0.003, parent=root)
    kit.cylinder("lever_pivot", 0.014, 0.1, (LEV_X, tcy, DECK_TOP + 0.09), (90, 0, 0), iron, 8, parent=root)
    top = (LEV_X + 0.42, tcy, DECK_TOP + 0.98)
    kit.beam("lever_handle", (LEV_X - 0.01, tcy, DECK_TOP + 0.09), top, (0.055, 0.045), wd, 0.008, parent=root)
    kit.box("lever_cap", (0.075, 0.065, 0.05), (top[0], top[1], top[2] + 0.015), (0, 24, 0), iron, 0.006, root)
    kit.box("lever_band", (0.07, 0.06, 0.03), (LEV_X + 0.15, tcy, DECK_TOP + 0.43), (0, 24, 0), iron, 0.004, root)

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

    # --- crossbeam, caps, braces, iron -----------------------------------------------
    kit.box("crossbeam", (4.3, 0.3, 0.34), (0, UP_Y, BEAM_Z), (J(0.3), J(0.4), 0.0), wd, 0.02, root)
    for sx in (-1, 1):
        kit.box(f"cap_{sx:+d}", (0.38, 0.36, 0.12), (sx * LX, UP_Y, BEAM_Z + 0.23),
                (0, 0, J(1.5)), wd, 0.015, root)
        # knee brace under the crossbeam, toward the middle
        kit.beam(f"knee_{sx:+d}", (sx * (LX - UP_W / 2), UP_Y, 3.45), (sx * 0.55, UP_Y, BEAM_Z - 0.12),
                 (0.11, 0.13), wd, 0.012, parent=root)
        # base struts from the upright down to the deck, front and back
        kit.beam(f"strut_{sx:+d}", (sx * LX, UP_Y - UP_W / 2 + 0.03, 3.1), (sx * LX, -0.95, DECK_TOP + 0.05),
                 (0.12, 0.14), wd, 0.012, parent=root)
        kit.beam(f"strut_back_{sx:+d}", (sx * LX, UP_Y + UP_W / 2 - 0.03, 3.1), (sx * LX, 1.15, DECK_TOP + 0.05),
                 (0.12, 0.14), wd, 0.012, parent=root)

        # iron: top plate over the cap, straps through the beam-to-upright joint, bands on the
        # upright, bolts at both ends of the knee brace
        kit.box(f"cap_plate_{sx:+d}", (0.40, 0.38, 0.012), (sx * LX, UP_Y, BEAM_Z + 0.296), mat=iron,
                bevel=0.003, parent=root)
        for sy in (-1, 1):
            yf = UP_Y + sy * (UP_W / 2 + 0.008)
            kit.box(f"joint_strap_{sx:+d}{sy:+d}", (0.44, 0.016, 0.62), (sx * (LX - 0.02), yf, BEAM_Z - 0.04),
                    mat=iron, bevel=0.004, parent=root)
            for bx in (-0.15, 0.15):
                for bz in (-0.26, 0.2):
                    kit.cylinder(f"joint_bolt_{sx:+d}{sy:+d}_{bx}_{bz}", 0.019, 0.02,
                                 (sx * (LX - 0.02) + bx, yf + sy * 0.012, BEAM_Z - 0.04 + bz),
                                 (90, 0, 0), iron, 8, parent=root)
            for ex, ez in ((sx * (LX - UP_W / 2 - 0.01), 3.52), (sx * 0.62, BEAM_Z - 0.2)):
                kit.cylinder(f"knee_bolt_{sx:+d}{sy:+d}_{ez:.2f}", 0.017, 0.016,
                             (ex, UP_Y + sy * 0.071, ez), (90, 0, 0), iron, 8, parent=root)
        for bz in (2.05, 3.25):
            kit.box(f"upright_band_{sx:+d}_{bz}", (UP_W + 0.024, UP_W + 0.024, 0.06), (sx * LX, UP_Y, bz),
                    mat=iron, bevel=0.005, parent=root)
    # bands round the deck legs where the rim beams meet them
    for x in front_xs:
        kit.box(f"leg_band_f_{x:+.2f}", (LEG + 0.02, LEG + 0.02, 0.05), (x, -LY, 1.30), mat=iron,
                bevel=0.004, parent=root)
    for x in back_xs:
        kit.box(f"leg_band_b_{x:+.2f}", (LEG + 0.02, LEG + 0.02, 0.05), (x, LY, 1.30), mat=iron,
                bevel=0.004, parent=root)

    # --- noose: laid hemp rope --------------------------------------------------------
    nx = NOOSE_X
    hy, hz = 0.15, 0.17                     # crossbeam half section (y, z)
    a, b = hy + ROPE_R + 0.001, hz + ROPE_R + 0.001
    sup = lambda c, e=0.2: math.copysign(abs(c) ** e, c)  # noqa: E731  rounded-rectangle profile
    turns, per = 4.0, 22
    wrap = []
    for i in range(int(turns * per) + 1):
        t = math.pi - 2 * math.pi * (turns - i / per)
        wrap.append((nx - 0.032 * (turns - i / per) + 0.0, UP_Y + a * sup(math.cos(t)), BEAM_Z + b * sup(math.sin(t))))
    y_h = UP_Y - a                          # the rope hangs in front of the beam
    x_h = wrap[-1][0]
    psi = math.radians(rng.uniform(15, 40))  # loop plane turned a little toward the camera
    e1, e2 = (math.cos(psi), math.sin(psi)), (-math.sin(psi), math.cos(psi))
    z_k = 3.12                              # knot center
    z_top, A, Bz = z_k - 0.06, 0.12, 0.17
    sway = lambda z: 0.012 * math.sin((BEAM_Z - z) * 2.1) + 0.010 * (BEAM_Z - z)  # noqa: E731

    def at(lx, z, ln=0.0):
        return (x_h + e1[0] * lx + e2[0] * ln + sway(z), y_h + e1[1] * lx + e2[1] * ln, z)

    path = [wrap[-1]]
    for z in (4.30, 4.05, 3.80, 3.55, 3.32):
        path.append(at(0.0, z))
    path += [at(0.0, z_k + 0.10), at(-0.016, z_k + 0.04), at(-0.016, z_top)]
    for i in range(1, 24):                  # down the left side, round the bottom, up the right
        th = math.pi * i / 24
        path.append(at(-(A * math.sin(th) + 0.016 * math.cos(th / 2) ** 2), z_top - Bz + Bz * math.cos(th)))
    path.append(at(0.0, z_top - 2 * Bz))
    for i in range(1, 24):
        th = math.pi + math.pi * i / 24
        path.append(at(-A * math.sin(th) + 0.016 * math.cos(th / 2) ** 2, z_top - Bz + Bz * math.cos(th)))
    path += [at(0.016, z_top), at(0.018, z_k + 0.06), at(0.028, z_k + 0.105), at(0.036, z_k + 0.125)]

    rope(kit, "noose_wraps", wrap, ROPE_R, rp, root, lay=0.09, step=0.012, sides=5,
         origin=(nx, UP_Y, BEAM_Z))
    rope(kit, "noose_rope", path, ROPE_R, rp, root, lay=0.09, step=0.011, sides=6,
         origin=(x_h, y_h, 0.0))

    # hangman's knot: six wraps of thinner line round the doubled rope
    coil = []
    for i in range(6 * 20 + 1):
        t = 2 * math.pi * i / 20
        coil.append(at(0.040 * math.cos(t), z_k + 0.056 - 0.112 * i / (6 * 20), 0.026 * math.sin(t)))
    rope(kit, "noose_knot", coil, 0.0095, rp, root, lay=0.04, step=0.008, sides=5,
         origin=at(0.0, z_k))
    return root
