"""Old castle masonry: irregular coursed rubble on walls, worn flagstones on tops.

Texture coordinates come from the object-space face normal. A wall face uses
(along-wall, height), a horizontal face uses (x, y), so one object shows
rubble on its sides and flagstones on its top. Object coordinates are meters
because kit.py keeps object scale at 1.

A material copy with the `dressed` value node set to 1 shows single chiseled stones
instead of the block pattern (used by the gate arch).

Layers, bottom to top:
  1. block or flag pattern: joint mask, chipped rim, per-stone randoms, position in the stone;
     courses of random height, some blocks cut in two, stone size changing by wall area
  2. stone color: per-stone hue family and tone, lit upper edge, shaded lower edge,
     large-area light and dark, cool and warm areas, newer and repaired stone
  3. damage: fallen stones, collapsed areas, broken faces, cracks
  4. rain: dark wet runs below the top edge, fine streaks, dry pale patches
  5. staining: runoff tongues, soot, algae, green-black foot of the wall
  6. damp: dark, glossy stone near the ground, patchy wet flags on tops
  7. moss: in joints and on block edges near the base, patches on tops

Faces that look up (world normal z) are wet and glossy; vertical faces stay rough and damp.
Wall boxes start at the lower ward (z -3), which gives every wall point its
distance below the top edge from the Generated coordinates.
"""

import json
from pathlib import Path

LOWER_WARD = -3.0  # z of the lower ward, where every wall box starts
PERIOD = 1.4  # height in m that holds 4 courses, each period splits it differently
COURSE_MIN = 0.32  # a course weighs COURSE_MIN + 1.2 x random squared, so heights run about 0.1-0.7 m
BLOCK_LEN = (0.36, 1.25)  # nominal block length per course in m: many 40-60 cm stones, a few long ones
BLOCK_LEN_POWER = 1.5  # bends the length distribution toward the short end
SPLIT = (0.28, 0.20)  # share of wide blocks cut in two by a vertical joint, of tall blocks by a horizontal one
JITTER = 0.40  # how far vertical joints wander from the nominal spacing, as a share of the length
JOINT = 0.055  # width of the soft edge band around each block, in m
JOINT_CUT = (0.66, 0.90)  # edge value range that turns into mortar: joints of 1.5-3.5 cm
CAVITY = (0.015, 0.115)  # distance from a joint over which a stone shades up from its recessed edge, in m
EDGE_WOBBLE = (0.05, 0.035)  # high-frequency edge wobble (along, up) in m
EDGE_WARP = (0.075, 0.05)  # low-frequency warp (along, up) in m: stones are not rectangles
FLAG_SCALE = 0.8  # tops use the wall pattern at this scale; stones come out 40-130 cm
ZONES = (0.45, 0.56, 1.45, 0.66)  # zone noise below a: finer rubble at scale c; above b: large blocks at scale d
GROUND_Z = (0.0, 1.6)  # wet and mossy base fades out between these world z
LOWER_WARD_Z = (-3.0, -1.4)  # same for faces that stand on the lower ward
STREAK_SCALE = (6.0, 0.55)  # rain streak noise frequency across and along
REPLACED = 0.07  # share of stones that are newer, lighter replacements
QUOIN_ZONE = (1.1, 0.7)  # distance from a tower corner where large quoin stones start and are full
PLINTH_TINT = (0.52, 0.60, 0.52)  # plinth stones are darker with a green-black damp
SOOT_MAX = 0.32  # darkest a soot fan gets, as a share of the stone color
STAIN_TINT = (0.60, 0.62, 0.66)  # multiplier under water stains and runoff tongues
RUN_TINT = (0.58, 0.60, 0.64)  # multiplier under wet runs below the wall top
RUN_COLUMNS = (1.7, 6.5)  # wet runs per meter along the wall: broad runs, fine runs
RUN_LENGTH = ((1.2, 6.0), (0.6, 3.0))  # shortest and longest run in m, per kind
DRY_TINT = (1.30, 1.25, 1.14)  # multiplier on dry, bleached patches
ALGAE_TINT = (0.78, 0.92, 0.76)  # green wash on shaded wall areas
FOOT_TINT = (0.56, 0.64, 0.54)  # green-black stain on the lowest stones

MORTAR = (0.044, 0.043, 0.040)  # eroded joint, dark and recessed
LIME = (0.170, 0.162, 0.145)  # intact lime pointing: pale, in small patches and repairs only
PATCH = (0.635, 0.650)  # noise range of repaired areas: a hard edge, a tenth of the wall
MUD = (0.022, 0.019, 0.013)  # dirt in flagstone joints
CHIP = (0.200, 0.196, 0.190)  # fresh broken stone along chipped edges
MOSS = (0.042, 0.050, 0.032)
MOSS_DRY = (0.075, 0.080, 0.056)
GRIME = (0.58, 0.60, 0.63)  # multiplier under streaks
DAMP = (0.46, 0.50, 0.55)  # multiplier on wet stone
BLOCK_COLORS = [  # ramp over the per-block random value: each stop is a stone family
    (0.00, (0.064, 0.068, 0.076)),  # dark slate
    (0.14, (0.074, 0.066, 0.056)),  # dark brown grey
    (0.28, (0.095, 0.097, 0.100)),  # cool grey
    (0.42, (0.170, 0.158, 0.136)),  # pale warm sandstone
    (0.56, (0.075, 0.082, 0.063)),  # olive grey
    (0.70, (0.130, 0.108, 0.086)),  # ochre brown
    (0.84, (0.160, 0.160, 0.165)),  # light cool grey
    (1.00, (0.082, 0.060, 0.046)),  # iron-stained brown
]
STONE_GAIN = (0.68, 1.48, 1.4)  # per-stone value multiplier: lowest, highest, bend toward the dark end
REPAIR_COLORS = [(0.00, (0.140, 0.132, 0.116)), (1.00, (0.215, 0.198, 0.168))]  # repaired areas use other stone
EDGE_LIGHT = (0.20, 0.28)  # top edge of a stone catches the sky, bottom edge falls into shadow
COOL = (1.06, 1.0, 0.90)  # multiplier on stone color, keeps torch-lit faces from going orange
HUE_COOL = (0.94, 0.99, 1.08)  # multiplier on stone color in cool areas of the wall
HUE_WARM = (1.07, 1.0, 0.90)  # and in warm areas
MISSING = 0.012  # share of wall stones that have fallen out, leaving a dark hole
BREACH = (0.70, 0.10)  # noise level where a collapsed area starts, and how far single stones push it either way
SPALLED = (0.93, 0.985)  # damage range of stones with a broken face
CORE_COLORS = ((0.048, 0.045, 0.041), (0.120, 0.110, 0.095))  # exposed rubble core: dark earth and pale mortar
CRACK_WIDTH = 0.012  # half width of a crack line in noise units, about 3 cm on the wall
DRESSED_GAIN = 1.12  # dressed stone (arch, jambs) is paler than the rubble around it


def _link(nt, sock, value):
    if hasattr(value, "node"):
        nt.links.new(value, sock)
    elif value is not None:
        if sock.type == "RGBA" and len(value) == 3:
            value = (*value, 1.0)
        sock.default_value = value


def _node(nt, idname, inputs=None, **attrs):
    n = nt.nodes.new(idname)
    for k, v in attrs.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        _link(nt, n.inputs[k], v)
    return n


def _math(nt, op, a, b=None, c=None, clamp=False):
    n = _node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)):
        _link(nt, n.inputs[i], v)
    return n.outputs[0]


def _range(nt, value, lo, hi, to_lo=0.0, to_hi=1.0, smooth=False):
    n = _node(nt, "ShaderNodeMapRange",
              {"Value": value, "From Min": lo, "From Max": hi, "To Min": to_lo, "To Max": to_hi},
              interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
    return n.outputs["Result"]


def _mix(nt, fac, a, b, blend="MIX"):
    n = _node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[6], a)
    _link(nt, n.inputs[7], b)
    return n.outputs[2]


def _lerp(nt, fac, a, b):
    """Float mix: a where fac is 0, b where fac is 1."""
    n = _node(nt, "ShaderNodeMix", data_type="FLOAT")
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[2], a)
    _link(nt, n.inputs[3], b)
    return n.outputs[0]


def _combine(nt, x, y, z=0.0):
    return _node(nt, "ShaderNodeCombineXYZ", {"X": x, "Y": y, "Z": z}).outputs[0]


def _split(nt, vec):
    return _node(nt, "ShaderNodeSeparateXYZ", {"Vector": vec}).outputs


def _noise(nt, vec, scale, detail=2.0, dims="3D", rough=0.5, color=False):
    n = _node(nt, "ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough},
              noise_dimensions=dims)
    _link(nt, n.inputs["W" if dims == "1D" else "Vector"], vec)
    return n.outputs["Color" if color else "Fac"]


def _hash(nt, x, y, z=0.0):
    """Random value in 0..1 from three numbers."""
    return _node(nt, "ShaderNodeTexWhiteNoise", {"Vector": _combine(nt, x, y, z)},
                 noise_dimensions="3D").outputs["Value"]


def _scaled(nt, vec, scale, location=(0.0, 0.0, 0.0)):
    """Vector times a per-axis scale, shifted by a location."""
    return _node(nt, "ShaderNodeMapping", {"Vector": vec, "Scale": scale, "Location": location}).outputs[0]


def _plan():
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "plan.json").read_text())
    except (OSError, ValueError):
        return {}


def _soot_sources(plan):
    """World points (x, y, z, rise, strength) above which a real flame leaves a faint soot fan."""
    flames = {"torch_sconce": (0.5, 2.0, 1.0), "lantern_hanging": (0.1, 1.0, 0.2),
              "lit_window": (0.5, 1.2, 0.2)}  # lift above the mount, rise of the fan, relative strength
    out = []
    for key, m in plan.get("mounted", {}).items():
        if key.split("#")[0] in flames and "pos" in m:
            lift, rise, strength = flames[key.split("#")[0]]
            x, y, z = m["pos"]
            out.append((x, y, z + lift, rise, strength))
    return out


def _slit_sources(plan):
    """World points of arrow slits on unrotated blocks; runoff tongues run down from them."""
    out = []
    for b in plan.get("blocks", {}).values():
        if not isinstance(b, dict) or "slits" not in b or b.get("rot_z", 0) != 0 or "center" not in b:
            continue
        cx, cy = b["center"]
        w, d = b["size"]
        for face, off, z in b["slits"]:
            x, y = {"-y": (cx + off, cy - d / 2), "+y": (cx + off, cy + d / 2),
                    "-x": (cx - w / 2, cy + off), "+x": (cx + w / 2, cy + off)}[face]
            out.append((x, y, z))
    return out


def _tower_rects(plan):
    """(cx, cy, half width, half depth) of the unrotated towers and the gatehouse."""
    out = []
    for name, b in plan.get("blocks", {}).items():
        if isinstance(b, dict) and "center" in b and b.get("rot_z", 0) == 0 and ("tower" in name or "gatehouse" in name):
            out.append((*b["center"], b["size"][0] / 2, b["size"][1] / 2))
    return out


def _max_of(nt, values):
    out = None
    for v in values:
        out = v if out is None else _math(nt, "MAXIMUM", out, v)
    return out if out is not None else 0.0


def _plume(nt, wxy, wz, src, rise, width0, spread, length):
    """1 on a vertical plume that starts at src and rises (rise=1) or runs down (rise=-1)."""
    dh = _node(nt, "ShaderNodeVectorMath", {0: wxy, 1: (src[0], src[1], 0.0)}, operation="DISTANCE").outputs["Value"]
    dz = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", wz, src[2]), float(rise))
    width = _math(nt, "MULTIPLY_ADD", _math(nt, "MAXIMUM", dz, 0.0), spread, width0)
    across = _range(nt, _math(nt, "DIVIDE", dh, width), 0.0, 1.0, 1.0, 0.0, smooth=True)
    along = _math(nt, "MULTIPLY", _range(nt, dz, -0.05, 0.2), _range(nt, dz, length * 0.35, length, 1.0, 0.0, smooth=True))
    return _math(nt, "MULTIPLY", across, along)


def _quoin_zone(nt, wx, wy, rects):
    """1 within a metre of a vertical tower corner, where large alternating quoin stones go."""
    zones = []
    for cx, cy, hx, hy in rects:
        ax = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", wx, cx)), hx))
        ay = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", wy, cy)), hy))
        zones.append(_range(nt, _math(nt, "ADD", ax, ay), *QUOIN_ZONE, 0.0, 1.0, smooth=True))
    return _max_of(nt, zones)


def _runs(nt, u, below, kind):
    """Wet runs that start at the top edge: broad runs (kind 0) and fine ones (kind 1).

    Each column along the wall may carry one run of random width and length. `below` is the
    distance under the top edge in m.
    """
    cols = _math(nt, "MULTIPLY_ADD", _noise(nt, _combine(nt, u, below), 0.7, 2.0), 0.35,
                 _math(nt, "MULTIPLY", u, RUN_COLUMNS[kind]))
    cid = _math(nt, "FLOOR", cols)
    r = [_hash(nt, cid, 31.0 + kind, 3.0 * k) for k in range(4)]
    present = _math(nt, "GREATER_THAN", r[0], 0.45)
    lo, hi = RUN_LENGTH[kind]
    length = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", r[1], 1.5), hi - lo, lo)
    centre = _math(nt, "MULTIPLY_ADD", r[2], 0.24, 0.38)
    half = _math(nt, "MULTIPLY_ADD", r[3], 0.12, 0.12)
    lateral = _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "FRACT", cols), centre)),
                     _math(nt, "MULTIPLY", half, 0.4), _math(nt, "ADD", half, 0.14), 1.0, 0.0, smooth=True)
    along = _math(nt, "MULTIPLY", _range(nt, below, -0.05, 0.12),
                  _range(nt, below, _math(nt, "MULTIPLY", length, 0.25), length, 1.0, 0.0, smooth=True))
    broken = _range(nt, _noise(nt, _combine(nt, cid, below), 1.8, 2.0), 0.28, 0.62, 0.45, 1.0)
    return _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", present, lateral), _math(nt, "MULTIPLY", along, broken))


def _coursed_blocks(nt, u, v, quoin, patch, plinth):
    """Courses of random height, each with its own block length and wandering joints."""
    # high-frequency wobble keeps block edges from being straight lines
    wob = _split(nt, _noise(nt, _combine(nt, u, v), 11.0, 2.0, color=True))
    warp = _split(nt, _noise(nt, _combine(nt, u, v), 3.7, 2.0, color=True))
    u1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[0], 0.5), EDGE_WOBBLE[0],
               _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", warp[0], 0.5), EDGE_WARP[0], u))
    v1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[1], 0.5), EDGE_WOBBLE[1],
               _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", warp[1], 0.5), EDGE_WARP[1], v))
    # wavy courses: they rise and fall along the wall too
    v_w = _math(nt, "MULTIPLY_ADD", _noise(nt, v, 0.9, 1.0, "1D"), 0.2, v1)
    v_w = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", _noise(nt, _combine(nt, u, v), 0.5, 2.0), 0.5), 0.55, v_w)

    # four courses per period, with random shares of the period height
    t_full = _math(nt, "MULTIPLY", v_w, 1.0 / PERIOD)
    period = _math(nt, "FLOOR", t_full)
    t = _math(nt, "SUBTRACT", t_full, period)
    w = [_math(nt, "MULTIPLY_ADD", _math(nt, "POWER", _hash(nt, period, 10.0 + k), 2.0), 1.2, COURSE_MIN) for k in range(4)]
    total = _math(nt, "ADD", _math(nt, "ADD", w[0], w[1]), _math(nt, "ADD", w[2], w[3]))
    c1 = _math(nt, "DIVIDE", w[0], total)
    c2 = _math(nt, "DIVIDE", _math(nt, "ADD", w[0], w[1]), total)
    c3 = _math(nt, "DIVIDE", _math(nt, "ADD", _math(nt, "ADD", w[0], w[1]), w[2]), total)
    g1, g2, g3 = (_math(nt, "GREATER_THAN", t, c) for c in (c1, c2, c3))
    start = _math(nt, "ADD", _math(nt, "MULTIPLY", g1, c1),
                  _math(nt, "ADD", _math(nt, "MULTIPLY", g2, _math(nt, "SUBTRACT", c2, c1)),
                        _math(nt, "MULTIPLY", g3, _math(nt, "SUBTRACT", c3, c2))))
    end = _math(nt, "ADD", c1, _math(nt, "ADD", _math(nt, "MULTIPLY", g1, _math(nt, "SUBTRACT", c2, c1)),
                                      _math(nt, "ADD", _math(nt, "MULTIPLY", g2, _math(nt, "SUBTRACT", c3, c2)),
                                            _math(nt, "MULTIPLY", g3, _math(nt, "SUBTRACT", 1.0, c3)))))
    row = _math(nt, "MULTIPLY_ADD", period, 4.0, _math(nt, "ADD", g1, _math(nt, "ADD", g2, g3)))
    dv = _math(nt, "MULTIPLY", _math(nt, "MINIMUM", _math(nt, "SUBTRACT", t, start),
                                      _math(nt, "SUBTRACT", end, t)), PERIOD)

    # blocks along the course: nominal length, vertical joints jittered per joint
    length = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", _hash(nt, row, 1.5), BLOCK_LEN_POWER),
                   BLOCK_LEN[1] - BLOCK_LEN[0], BLOCK_LEN[0])
    # near a tower corner the courses alternate long and short quoin stones
    parity = _math(nt, "MULTIPLY", _math(nt, "FRACT", _math(nt, "MULTIPLY", row, 0.5)), 2.0)
    length = _math(nt, "MULTIPLY", length, _math(nt, "MULTIPLY_ADD", quoin, _math(nt, "MULTIPLY_ADD", parity, 0.9, 0.25), 1.0))
    # a repaired area uses shorter stones, so the pattern jumps along its edge
    length = _math(nt, "MULTIPLY", length, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", patch, 0.3)))
    # the plinth course has larger stones
    length = _math(nt, "MULTIPLY", length, _math(nt, "MULTIPLY_ADD", plinth, 0.7, 1.0))
    p = _math(nt, "MULTIPLY_ADD", _hash(nt, row, 2.5), 9.0, u1)
    c = _math(nt, "FLOOR", _math(nt, "DIVIDE", p, length))

    def joint_x(i):
        return _math(nt, "MULTIPLY", length, _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", _hash(nt, i, row, 5.5), 0.5),
                                                    JITTER, i))

    # index of the block under p: jittered joints can move into the neighbouring slot either way
    block = _math(nt, "ADD", _math(nt, "SUBTRACT", c, _math(nt, "LESS_THAN", p, joint_x(c))),
                  _math(nt, "GREATER_THAN", p, joint_x(_math(nt, "ADD", c, 1.0))))
    x0, x1 = joint_x(block), joint_x(_math(nt, "ADD", block, 1.0))
    du = _math(nt, "MINIMUM", _math(nt, "SUBTRACT", p, x0), _math(nt, "SUBTRACT", x1, p))
    width = _math(nt, "SUBTRACT", x1, x0)
    # wide blocks are sometimes cut in two by a vertical joint, tall ones by a horizontal joint
    cut_v = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", _hash(nt, block, row, 7.5), 1.0 - SPLIT[0]),
                  _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", width, 0.45), _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", quoin, patch))))
    mid_u = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "ADD", x0, x1), 0.5),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, block, row, 6.5), 0.5),
                        _math(nt, "MULTIPLY", width, 0.25)))
    du = _math(nt, "MINIMUM", du, _lerp(nt, cut_v, 9.0, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", p, mid_u))))
    height_m = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", end, start), PERIOD)
    cut_h = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", _hash(nt, block, row, 3.3), 1.0 - SPLIT[1]),
                  _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", height_m, 0.28), _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", quoin, patch), plinth))))
    mid_t = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "ADD", start, end), 0.5),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, block, row, 4.5), 0.5),
                        _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", end, start), 0.25)))
    dv = _math(nt, "MINIMUM", dv, _lerp(nt, cut_h, 9.0, _math(
        nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", t, mid_t)), PERIOD)))
    # each piece of a cut block is its own stone
    above_v = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", p, mid_u), cut_v)
    above_h = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", t, mid_t), cut_h)
    piece = _math(nt, "ADD", above_v, _math(nt, "MULTIPLY", above_h, 2.0))
    stone_id = _math(nt, "MULTIPLY_ADD", piece, 0.37, block)
    rand = _hash(nt, stone_id, row, 9.5)
    tone = _hash(nt, stone_id, row, 13.5)
    damage = _hash(nt, stone_id, row, 15.5)
    replaced = _math(nt, "GREATER_THAN", _hash(nt, stone_id, row, 11.5), 1.0 - REPLACED)
    # where the stone sits between its lower (0) and upper (1) edge
    lo = _math(nt, "MULTIPLY_ADD", above_h, _math(nt, "SUBTRACT", mid_t, start), start)
    hi = _math(nt, "MULTIPLY_ADD", _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, above_h), cut_h),
               _math(nt, "SUBTRACT", mid_t, end), end)
    vfrac = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", t, lo), _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", hi, lo), 0.02), clamp=True)

    edge = _range(nt, _math(nt, "MINIMUM", du, dv), 0.0, JOINT, 1.0, 0.0, smooth=True)  # 1 on joint lines
    grid = _combine(nt, p, v_w)
    # joint width varies along its length
    wide = _noise(nt, grid, 14.0, 2.0)
    joint = _range(nt, _math(nt, "ADD", edge, _math(nt, "MULTIPLY_ADD", wide, 0.5, -0.25)),
                   *JOINT_CUT, smooth=True)
    rim = _math(nt, "MULTIPLY", _range(nt, edge, 0.04, 0.5), _math(nt, "SUBTRACT", 1.0, joint))
    # stones shade up from the recessed joint
    cavity = _range(nt, _math(nt, "MINIMUM", du, dv), *CAVITY, 0.0, 1.0, smooth=True)
    # block faces are slightly domed
    dome = _math(nt, "SUBTRACT", 1.0, edge)
    return {"joint": joint, "rim": rim, "rand": rand, "tone": tone, "dome": dome, "grid": grid,
            "replaced": replaced, "vfrac": vfrac, "cavity": cavity, "damage": damage}


def build(mat, nt, bsdf):
    tc = _node(nt, "ShaderNodeTexCoord")
    pos, gen = tc.outputs["Object"], tc.outputs["Generated"]

    # ---- coordinates picked by face normal ----
    ax, ay, az = _split(nt, _node(
        nt, "ShaderNodeVectorMath", {0: tc.outputs["Normal"]}, operation="ABSOLUTE").outputs[0])
    x, y, z = _split(nt, pos)
    # along-wall: x on faces turned toward y or z, y on faces turned toward x
    u = _math(nt, "MULTIPLY_ADD", y, ax, _math(nt, "MULTIPLY", x, _math(nt, "ADD", ay, az)))
    # height: z on walls, y on horizontal faces
    v = _math(nt, "MULTIPLY_ADD", y, az, _math(nt, "MULTIPLY", z, _math(nt, "SUBTRACT", 1.0, az)))
    top = _range(nt, az, 0.55, 0.80, smooth=True)  # 1 on horizontal faces
    side = _math(nt, "SUBTRACT", 1.0, top)

    # world position and normal: macro weathering uses them, so no two wall areas look alike
    geo = _node(nt, "ShaderNodeNewGeometry")
    wp = geo.outputs["Position"]
    wx, wy, wz = _split(nt, wp)
    wxy = _combine(nt, wx, wy)
    _, wny, wnz = _split(nt, geo.outputs["Normal"])
    up = _range(nt, wnz, 0.80, 0.95, smooth=True)  # 1 on faces that look at the sky
    shade = _range(nt, wny, -0.9, 0.9, 0.6, 1.0)  # a little more algae on north-facing faces
    gz = _split(nt, gen)[2]
    # distance below the top edge of this wall box in m (walls are boxes from the lower ward up)
    height_est = _math(nt, "MINIMUM", _math(nt, "MAXIMUM", _math(nt, "DIVIDE", _math(nt, "SUBTRACT", wz, LOWER_WARD),
                                                                 _math(nt, "MAXIMUM", gz, 0.02)), 0.3), 14.0)
    below = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, gz), height_est)

    plan = _plan()
    quoin = _quoin_zone(nt, wx, wy, _tower_rects(plan))
    # plinth: the bottom 2 m of each wall, above the courtyard floor (z 0) and the lower ward (z -3)
    plinth = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _range(nt, wz, -1.0, -1.5, 0.0, 1.0, smooth=True),
                                         _math(nt, "MULTIPLY", _range(nt, wz, 2.0, 2.5, 1.0, 0.0, smooth=True),
                                               _range(nt, wz, -0.6, -0.3))), side)
    cells = _node(nt, "ShaderNodeVectorMath", {0: _scaled(nt, wp, (2.2, 2.2, 2.2))}, operation="FLOOR").outputs[0]  # 45 cm cells: repairs have square edges
    patch = _range(nt, _noise(nt, _scaled(nt, cells, (0.14, 0.14, 0.14), (11.0, 5.0, 2.0)), 1.0, 3.0), *PATCH, smooth=True)  # repaired areas
    patch = _math(nt, "MULTIPLY", patch, side)
    # stone size changes by wall area: finer rubble, ordinary courses, large blocks
    zone = _noise(nt, _scaled(nt, wp, (0.22, 0.22, 0.30), (4.0, 17.0, 9.0)), 1.0, 2.0)
    scale = _math(nt, "SUBTRACT", 1.0, _math(nt, "ADD",
                  _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", zone, ZONES[0]), 1.0 - ZONES[2]),
                  _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", zone, ZONES[1]), 1.0 - ZONES[3])))
    scale = _lerp(nt, top, scale, FLAG_SCALE)

    # ---- pattern: one evaluation, at wall scale on walls and flag scale on tops ----
    # `dressed` is 1 on stones that are single chiseled pieces (arch ring, jambs): no block
    # pattern, a paler tone and a random tone per object. Callers copy the material and set it.
    sw = nt.nodes.new("ShaderNodeValue")
    sw.name = "dressed"
    dressed = sw.outputs[0]
    plain = _math(nt, "SUBTRACT", 1.0, dressed)
    obj_rand = _node(nt, "ShaderNodeObjectInfo").outputs["Random"]
    pat = _coursed_blocks(nt, _math(nt, "MULTIPLY", u, scale), _math(nt, "MULTIPLY", v, scale),
                          _math(nt, "MULTIPLY", quoin, side), patch, plinth)
    joint = _math(nt, "MULTIPLY", pat["joint"], plain)
    rim = _math(nt, "MULTIPLY", pat["rim"], plain)
    rand = _lerp(nt, dressed, pat["rand"], obj_rand)
    tone_r = _lerp(nt, dressed, pat["tone"], _hash(nt, obj_rand, 3.0, 3.0))
    new = _math(nt, "MULTIPLY", pat["replaced"], _math(nt, "MULTIPLY", side, plain))  # replaced stones, wall faces only
    grid = pat["grid"]
    f_worn = _math(nt, "MULTIPLY", pat["dome"], _range(nt, rand, 0.4, 0.7))  # some stones have sunk and hold water

    # ---- stone color: per-stone family and tone, mottling, speckle, shaded edges, chipped rim ----
    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": rand})
    ramp.color_ramp.elements[0].position = BLOCK_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*BLOCK_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = BLOCK_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*BLOCK_COLORS[-1][1], 1)
    for p, c in BLOCK_COLORS[1:-1]:
        e = ramp.color_ramp.elements.new(p)
        e.color = (*c, 1)
    gain = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", tone_r, STONE_GAIN[2]), STONE_GAIN[1] - STONE_GAIN[0], STONE_GAIN[0])
    mottle = _range(nt, _noise(nt, grid, 5.5, 5.0, rough=0.6), 0.25, 0.75, 0.70, 1.30)
    speckle = _range(nt, _noise(nt, pos, 40.0, 3.0), 0.35, 0.65, 0.70, 1.20)  # dark pits and pale grains
    # the lit upper edge and shaded lower edge of each stone, and the shade in the recessed joint
    vf = pat["vfrac"]
    relief = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY_ADD", _range(nt, vf, 0.70, 1.0, 0.0, 1.0, smooth=True), EDGE_LIGHT[0], 1.0),
                   _math(nt, "MULTIPLY", _range(nt, vf, 0.30, 0.0, 0.0, 1.0, smooth=True), EDGE_LIGHT[1]))
    relief = _math(nt, "MULTIPLY", relief, _math(nt, "MULTIPLY_ADD", pat["cavity"], 0.38, 0.62))
    relief = _lerp(nt, plain, 1.0, relief)
    stone = _mix(nt, 1.0, ramp.outputs["Color"], _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", mottle, speckle),
                                                       _math(nt, "MULTIPLY", gain, relief)), "MULTIPLY")
    stone = _mix(nt, 1.0, stone, COOL, "MULTIPLY")
    stone = _mix(nt, dressed, stone, _mix(nt, 1.0, stone, (DRESSED_GAIN,) * 3, "MULTIPLY"))
    chip = _math(nt, "MULTIPLY", rim, _range(nt, _noise(nt, pos, 26.0, 3.0), 0.46, 0.64))
    stone = _mix(nt, _math(nt, "MULTIPLY", chip, 0.5), stone, CHIP)
    # large areas lighter and darker; replaced stones paler and warmer; repairs use other stone
    tone_sv = _scaled(nt, wp, (0.32, 0.32, 0.2))
    stone = _mix(nt, 1.0, stone, _range(nt, _noise(nt, tone_sv, 1.0, 3.0), 0.25, 0.75, 0.60, 1.42), "MULTIPLY")
    stone = _mix(nt, 1.0, stone, _range(nt, _noise(nt, _scaled(nt, wp, (1.3, 1.3, 1.1), (6.0, 2.0, 8.0)), 1.0, 3.0), 0.3, 0.7, 0.82, 1.18), "MULTIPLY")
    stone = _mix(nt, 1.0, stone, _range(nt, _noise(nt, _scaled(nt, wp, (0.15, 0.15, 0.12), (3.0, 12.0, 5.0)), 1.0, 2.0), 0.35, 0.65, 0.76, 1.26), "MULTIPLY")
    # whole areas lean cool or warm
    hue = _range(nt, _noise(nt, _scaled(nt, wp, (0.2, 0.2, 0.2), (8.0, 1.0, 15.0)), 1.0, 2.0), 0.35, 0.65)
    stone = _mix(nt, 1.0, stone, _mix(nt, hue, HUE_COOL, HUE_WARM), "MULTIPLY")
    stone = _mix(nt, new, stone, _mix(nt, 1.0, stone, (1.5, 1.4, 1.25), "MULTIPLY"))
    repair = _node(nt, "ShaderNodeValToRGB", {"Fac": rand})
    repair.color_ramp.elements[0].color = (*REPAIR_COLORS[0][1], 1)
    repair.color_ramp.elements[1].color = (*REPAIR_COLORS[1][1], 1)
    repair_stone = _mix(nt, 1.0, repair.outputs["Color"], _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", mottle, relief), gain), "MULTIPLY")
    stone = _mix(nt, patch, stone, repair_stone)
    stone = _mix(nt, _math(nt, "MULTIPLY", quoin, side), stone, _mix(nt, 1.0, stone, (1.22, 1.20, 1.15), "MULTIPLY"))
    # flagstone joints hold mud, wall joints hold dark mortar
    point_sv = _scaled(nt, wp, (1.1, 1.1, 1.1), (2.0, 8.0, 5.0))
    pointing = _math(nt, "MAXIMUM", _range(nt, _noise(nt, point_sv, 1.0, 3.0), 0.64, 0.72), _math(nt, "MULTIPLY", patch, 0.45))  # intact pointing
    joint_col = _mix(nt, top, _mix(nt, pointing, MORTAR, LIME), MUD)
    color = _mix(nt, joint, stone, joint_col)

    # ---- damage: fallen stones, collapsed areas, broken faces, cracks ----
    wall_only = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", side, plain), _math(nt, "SUBTRACT", 1.0, patch))  # repairs are intact
    dmg = pat["damage"]
    breach_noise = _noise(nt, _scaled(nt, wp, (0.30, 0.30, 0.30), (2.0, 13.0, 6.0)), 1.0, 2.0)
    breach = _range(nt, _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", dmg, 0.5), BREACH[1], breach_noise), BREACH[0], BREACH[0] + 0.01)
    gone = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "GREATER_THAN", dmg, 1.0 - MISSING), breach), wall_only)
    spall_zone = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", dmg, SPALLED[0]), _math(nt, "LESS_THAN", dmg, SPALLED[1])),
                       _math(nt, "SUBTRACT", 1.0, gone))
    spall_noise = _noise(nt, pos, 4.5, 1.0)
    spall = _math(nt, "MULTIPLY", _range(nt, spall_noise, 0.52, 0.56), _math(nt, "MULTIPLY", spall_zone, wall_only))
    spall_rim = _math(nt, "MULTIPLY", _range(nt, spall_noise, 0.46, 0.52), _math(nt, "SUBTRACT", 1.0, _range(nt, spall_noise, 0.52, 0.56)))
    spall_rim = _math(nt, "MULTIPLY", spall_rim, _math(nt, "MULTIPLY", spall_zone, wall_only))
    core_col = _mix(nt, _range(nt, _noise(nt, pos, 9.0, 4.0), 0.3, 0.7), CORE_COLORS[0], CORE_COLORS[1])
    color = _mix(nt, gone, color, core_col)
    color = _mix(nt, _math(nt, "MULTIPLY", spall, 0.85), color, (1.55, 1.55, 1.5), "MULTIPLY")  # fresh stone is paler
    color = _mix(nt, _math(nt, "MULTIPLY", spall_rim, 0.7), color, (0.40, 0.40, 0.42), "MULTIPLY")
    crack_region = _range(nt, _noise(nt, _scaled(nt, wp, (0.35, 0.35, 0.35), (5.0, 7.0, 1.0)), 1.0, 2.0), 0.58, 0.68)
    crack_n = _noise(nt, _scaled(nt, pos, (2.0, 2.0, 2.0), (4.0, 1.0, 9.0)), 1.0, 2.0, rough=0.5)
    crack = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", crack_n, 0.5)), CRACK_WIDTH, CRACK_WIDTH * 0.25, 0.0, 1.0),
                  _math(nt, "MULTIPLY", crack_region, wall_only))
    color = _mix(nt, _math(nt, "MULTIPLY", crack, 0.85), color, (0.30, 0.30, 0.32), "MULTIPLY")

    # ---- rain: dark runs below the top edge, fine streaks, dry pale patches ----
    runs_a = _runs(nt, u, below, 0)
    runs_b = _runs(nt, u, below, 1)
    runs = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", runs_a, _math(nt, "MULTIPLY", runs_b, 0.7)),
                 _math(nt, "MULTIPLY", side, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", patch, 0.7))))
    color = _mix(nt, _math(nt, "MULTIPLY", runs, 0.92), color, RUN_TINT, "MULTIPLY")
    sv = _scaled(nt, pos, (STREAK_SCALE[0], STREAK_SCALE[0], STREAK_SCALE[1]))
    streak_a = _range(nt, _noise(nt, sv, 1.0, 3.0, rough=0.55), 0.46, 0.68, 0.0, 1.0, smooth=True)
    sv2 = _scaled(nt, pos, (19.0, 19.0, 1.6))
    streak_b = _range(nt, _noise(nt, sv2, 1.0, 2.0, rough=0.5), 0.55, 0.70, 0.0, 1.0)
    top_band = _range(nt, below, 0.6, 0.0, 0.0, 0.45, smooth=True)  # darker right under the top edge
    grime = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", streak_a, 0.55),
                                                             _math(nt, "MULTIPLY", streak_b, 0.3)), top_band),
                  side)
    color = _mix(nt, grime, color, GRIME, "MULTIPLY")

    # ---- staining: blotches, runoff tongues, soot, dry patches, algae ----
    big_sv = _scaled(nt, wp, (0.5, 0.5, 0.22))
    stain = _math(nt, "MULTIPLY", _range(nt, _noise(nt, big_sv, 1.0, 4.0, rough=0.55), 0.50, 0.68, 0.0, 0.9, smooth=True), side)
    tongue_sv = _scaled(nt, wp, (1.7, 1.7, 0.17))
    tongue = _range(nt, _noise(nt, tongue_sv, 1.0, 3.0, rough=0.55), 0.48, 0.60, 0.0, 1.0, smooth=True)
    near_top = _range(nt, below, 6.0, 0.5, 0.35, 1.0, smooth=True)  # tongues start at the top edge
    tongue = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", tongue, near_top), side)
    soot = _max_of(nt, [_math(nt, "MULTIPLY", _plume(nt, wxy, wz, src, 1, 0.10, 0.12, src[3]), src[4])
                        for src in _soot_sources(plan)])  # narrow fans that widen as they rise
    slit = _max_of(nt, [_plume(nt, wxy, wz, src, -1, 0.09, 0.06, 3.2) for src in _slit_sources(plan)])
    stains = _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", stain, _math(nt, "MULTIPLY", tongue, 0.6)),
                   _math(nt, "MULTIPLY", slit, 0.75))
    stains = _math(nt, "MULTIPLY", stains, _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", new, 0.7), _math(nt, "MULTIPLY", patch, 0.6))))  # new stones and repairs are cleaner
    color = _mix(nt, stains, color, STAIN_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", soot, side), SOOT_MAX), color, (0.0, 0.0, 0.0))
    # dry, pale patches: sheltered stone that rain does not reach, mostly high on the wall
    dry_sv = _scaled(nt, wp, (0.6, 0.6, 0.45), (7.0, 3.0, 1.0))
    dry_noise = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", tone_r, 0.5), 0.3, _noise(nt, dry_sv, 1.0, 3.0))  # whole stones
    dry = _math(nt, "MULTIPLY", _range(nt, dry_noise, 0.56, 0.68, 0.0, 1.0, smooth=True),
                _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", runs, stains)), _range(nt, below, 0.3, 2.5, 0.6, 1.0)))
    color = _mix(nt, _math(nt, "MULTIPLY", dry, side), color, DRY_TINT, "MULTIPLY")
    # algae wash on faces, strongest low down
    algae_sv = _scaled(nt, wp, (0.7, 0.7, 0.45), (3.0, 9.0, 2.0))
    algae = _math(nt, "MULTIPLY", _range(nt, _noise(nt, algae_sv, 1.0, 4.0), 0.46, 0.64, 0.0, 1.0, smooth=True),
                  _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", shade, side), _range(nt, wz, 7.0, 0.5, 0.25, 1.0)))
    color = _mix(nt, _math(nt, "MULTIPLY", algae, 0.9), color, ALGAE_TINT, "MULTIPLY")
    # plinth: dark stones with a green-black damp that climbs unevenly
    damp_sv = _scaled(nt, wp, (1.4, 1.4, 1.0), (1.0, 4.0, 7.0))
    plinth_damp = _math(nt, "MULTIPLY", plinth, _range(nt, _noise(nt, damp_sv, 1.0, 4.0), 0.3, 0.6, 0.5, 1.0))
    color = _mix(nt, plinth_damp, color, PLINTH_TINT, "MULTIPLY")

    # ---- damp: wet near the ground (courtyard and lower ward), wet patches on tops ----
    # the damp line is ragged: rising damp climbs higher in some places than others
    ragged = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, _scaled(nt, wp, (0.8, 0.8, 0.3)), 1.0, 3.0), 0.5), 1.4)
    world_z = _math(nt, "ADD", wz, ragged)
    near_ward = _range(nt, world_z, *LOWER_WARD_Z, 1.0, 0.0)
    near_yard = _math(nt, "MULTIPLY", _range(nt, world_z, *GROUND_Z, 1.0, 0.0),
                      _range(nt, wz, -0.6, -0.3))
    base = _math(nt, "MAXIMUM", near_ward, near_yard)
    # green-black foot of the wall, in patches
    foot = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", base, side),
                 _range(nt, _noise(nt, _scaled(nt, wp, (1.1, 1.1, 0.8), (9.0, 1.0, 3.0)), 1.0, 3.0), 0.38, 0.55, 0.35, 1.0))
    color = _mix(nt, _math(nt, "MULTIPLY", foot, 0.8), color, FOOT_TINT, "MULTIPLY")
    wet_top = _range(nt, _noise(nt, pos, 0.9, 3.0), 0.30, 0.50, 0.55, 1.0, smooth=True)
    damp = _math(nt, "MAXIMUM", _lerp(nt, top, _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", grime, 0.7),
                                                    _math(nt, "MULTIPLY", base, 0.9)), wet_top),
                 _math(nt, "MULTIPLY", base, 0.6))
    # gloss follows the ground wetness, the wet runs and the wet flags: only a little on walls,
    # because glossy walls turn into pale ice where they are seen at a grazing angle
    gloss = _math(nt, "MAXIMUM", _lerp(nt, top, _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", grime, runs), 0.3), wet_top),
                  _math(nt, "MULTIPLY", base, 0.7))
    # puddles stand in the low middle of flags where the wet patch is deep enough
    pud_sv = _scaled(nt, wp, (1.2, 1.2, 1.2), (5.0, 1.0, 4.0))
    puddle = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _range(nt, _noise(nt, pud_sv, 1.0, 3.0), 0.48, 0.58, 0.0, 1.0, smooth=True),
                                         _range(nt, f_worn, 0.5, 0.9, 0.0, 1.0, smooth=True)), _math(nt, "MULTIPLY", up, plain))
    gloss = _math(nt, "MAXIMUM", gloss, puddle)
    color = _mix(nt, _math(nt, "MULTIPLY", damp, side), color, DAMP, "MULTIPLY")  # wet horizontal stone is not darkened: it takes the sky sheen
    color = _mix(nt, _math(nt, "MULTIPLY", puddle, 0.4), color, (0.8, 0.86, 0.95), "MULTIPLY")

    # ---- moss: joints and block edges near the base, patches on tops ----
    cover_sv = _noise(nt, pos, 2.2, 5.0, rough=0.6)
    mpatch = _range(nt, cover_sv, 0.40, 0.60)
    fuzz = _range(nt, _noise(nt, pos, 16.0, 3.0), 0.30, 0.70)
    in_joint = _math(nt, "MAXIMUM", joint, _math(nt, "MULTIPLY", rim, 0.6))
    cover = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", base, _math(nt, "MULTIPLY_ADD", shade, 0.6, 0.55)), _math(nt, "MULTIPLY", plinth, 0.8)),
                                        _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", top, 0.55), _math(nt, "MULTIPLY", algae, 0.5))),
                  mpatch)
    moss = _math(nt, "MULTIPLY", cover, _math(nt, "MULTIPLY_ADD", in_joint, 0.8, _math(nt, "MULTIPLY", fuzz, 0.25)),
                 clamp=True)
    moss = _range(nt, moss, 0.05, 0.45, 0.0, 1.0, smooth=True)
    moss_col = _mix(nt, _range(nt, _noise(nt, pos, 7.0, 2.0), 0.3, 0.7), MOSS, MOSS_DRY)
    color = _mix(nt, moss, color, moss_col)
    nt.links.new(color, bsdf.inputs["Base Color"])

    # ---- surface: wet and glossy on tops, rough and damp on walls, matte in joints and moss ----
    rough = _range(nt, gloss, 0.0, 1.0, 0.90, 0.42)
    rough = _lerp(nt, up, rough, _range(nt, wet_top, 0.55, 1.0, 0.40, 0.08))  # wet tops: glossy film
    rough = _lerp(nt, joint, rough, 0.95)
    rough = _lerp(nt, gone, rough, 1.0)
    rough = _lerp(nt, moss, rough, 0.92)
    rough = _lerp(nt, puddle, rough, 0.06)
    nt.links.new(rough, bsdf.inputs["Roughness"])
    # rough walls keep little sheen at grazing angles; wet tops reflect the sky and carry a thin water film
    nt.links.new(_lerp(nt, up, 0.25, 0.8), bsdf.inputs["Specular IOR Level"])
    nt.links.new(_math(nt, "MULTIPLY", _math(nt, "MULTIPLY", up, _range(nt, wet_top, 0.55, 1.0)), 0.7), bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.06

    # ---- relief: domed blocks, dished flags, recessed joints, fuzzy moss, grain ----
    grain = _noise(nt, pos, 17.0, 5.0, rough=0.62)
    rustic = _math(nt, "MULTIPLY", _noise(nt, pos, 6.0, 3.0), plinth)  # coarse, rusticated face
    form = _math(nt, "MULTIPLY", _lerp(nt, top, _math(nt, "MULTIPLY", pat["dome"], 0.5), _math(nt, "MULTIPLY", pat["dome"], 0.35)), plain)
    height = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", grain, 0.45, _math(nt, "ADD", form, _math(nt, "MULTIPLY", rustic, 0.8))),
                   _math(nt, "MULTIPLY", moss, 0.35))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", joint, 0.5)))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", puddle, 0.8)))  # still water is flat
    height = _math(nt, "SUBTRACT", height, _math(nt, "ADD", _math(nt, "MULTIPLY", gone, 1.4),
                                                  _math(nt, "ADD", _math(nt, "MULTIPLY", spall, 0.6), _math(nt, "MULTIPLY", crack, 0.5))))  # missing and broken stone sits low
    bump = _node(nt, "ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.03})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

