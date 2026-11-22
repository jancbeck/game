"""Wet garrison masonry: level courses of squared rubble on walls, dark wet slabs on tops.

Texture coordinates come from the object-space face normal. A wall face uses
(along-wall, height), a horizontal face uses (x, y), so one object shows
coursed stone on its sides and wet paving on its top. Object coordinates are meters
because kit.py keeps object scale at 1.

A material copy with the `dressed` value node set to 1 shows single chiseled stones
instead of the course pattern (used by the gate arch and the door cases).

Layers, bottom to top:
  1. course pattern: level beds 19-36 cm high, blocks 22-100 cm long (mostly 30-60), each stone with
     its own arris wear, face tilt and chance of a broken corner; mortar joints of uneven width,
     partly eroded and recessed
  2. repair patches: rectangles of other stone with their own coursing and a fresh mortar outline
  3. stone color: seven stone families, a few dark and pale outliers, mottle, grain, per-stone
     edge light, large soft light and dark areas
  4. mortar: pale lime where the pointing holds, dark where it has eroded, mud between flags
  5. damage: a few fallen stones, broken faces, cracks; putlog holes in scaffold rows
  6. water: dark tracks below the crenel gaps, fine runs, damp band under the wall top,
     soot above flames, runoff below arrow slits, window sills and door cases
  7. foot of the wall: ragged damp band 0.5-1.1 m high, splash, mud spatter, rising damp
  8. growth: green-black algae in the joints near the base and under runs, moss at the foot and
     along slab edges
  9. wetness: every face is darker and glossier where rain reaches it; tops are darkest

Object extents are read from the Generated coordinates. A centered box has half its height
at z / (2 gz - 1), so the distance below its own top edge needs no plan data.
Merlons, parapets and caps are small boxes. They are darker than the wall below them.
"""

import json
from pathlib import Path

PERIOD = 1.4  # height in m of one set of courses
COURSES = 5  # courses per period: 28 cm on average
COURSE_VAR = 0.9  # a course weighs 1 + COURSE_VAR x random, so heights run about 19-36 cm
BLOCK_LEN = (0.22, 1.05)  # nominal block length per course in m
BLOCK_LEN_POWER = 1.5  # bends the length distribution toward the short end
SPLIT = 0.26  # share of blocks longer than SPLIT_MIN that are cut in two by a vertical joint
SPLIT_MIN = 0.50
JITTER = 0.42  # how far vertical joints wander from the nominal spacing, as a share of the length
JOINT = 0.05  # soft edge band around each block in m; each stone scales it by JOINT_VAR
JOINT_VAR = (0.50, 1.70)  # crisp to worn arris: per-stone multiplier on the edge band
JOINT_CUT = (0.64, 0.88)  # edge value range that turns into mortar
JOINT_WIDTH = (-0.30, 0.34)  # shift of the edge value along a joint: hairline to wide
ERODE_WIDEN = 0.22  # an eroded joint is this much wider in edge value
CAVITY = (0.012, 0.09)  # distance from a joint over which a stone shades up from its recessed edge
CAVITY_VAR = (0.6, 1.7)  # per-stone multiplier on CAVITY
EDGE_WOBBLE = (0.050, 0.012)  # high-frequency edge wobble (along, up) in m
EDGE_WARP = (0.070, 0.030)  # low-frequency warp (along, up) in m: stones are not rectangles
FLAG_SCALE = 0.75  # tops use the wall pattern at this scale; slabs come out 40-100 cm
CAP_SCALE = 0.35  # small tops (merlons, caps) are one slab: the pattern is this much larger
QUOIN_ZONE = (1.1, 0.5)  # distance from a tower corner where long-and-short quoin work starts and is full
QUOIN_LEN = (0.46, 0.98)  # quoin stone lengths in m: short header, long stretcher
PLINTH_LEN = 1.45  # the plinth course has longer stones
PLINTH_OUT_Z = (-1.6, -0.9)  # outer faces: plinth below this world z
PLINTH_IN_Z = (0.6, 1.1)  # courtyard faces: plinth below this world z
COURTYARD = (-1.5, -3.5)  # x, y of the courtyard center: faces turned toward it are courtyard faces
YARD_Z, WARD_Z = 0.0, -3.0  # ground level of courtyard faces and of outer faces
RAIN_FROM = (-0.92, -0.38)  # horizontal direction the rain comes from (layout.json rain wind is +x, +y)
MOON_FROM = (-0.93, 0.16)  # horizontal direction toward the moon (layout.json moon direction)

CRENEL_STEP = 1.3  # merlon width + gap in plan.json: crenel gaps repeat at this pitch
CRENEL_GAP = 0.55  # width of one gap in m
PARAPET = 1.0  # parapet height: a gap track starts this far above the wall top
TRACK_PRESENT = 0.22  # share of crenel gaps without a track
TRACK_LEN = (1.8, 7.3)  # shortest and longest track in m
RUN_COLUMNS = 4.5  # fine wet runs per meter along the wall
RUN_LENGTH = (0.6, 3.0)  # shortest and longest fine run in m

PATCH_CELL = (3.2, 2.7)  # repair patches: one candidate per cell of this size in m (along, up)
PATCH_SHARE = 0.42  # share of cells that hold a patch
PATCH_SIZE = (0.50, 0.65, 0.34, 0.40)  # half width, its spread, half height, its spread in m
PATCH_SCALE = (0.80, 1.40)  # block size inside a patch relative to the wall: large squared to small neat
PUTLOG_PITCH = (1.5, 1.2)  # putlog holes: along the wall and between scaffold lifts, in m
PUTLOG_FIRST = 1.1  # height above the ground where the first lift starts
PUTLOG_HOLE = (0.078, 0.075)  # half width and half height of a hole: about 15 cm square
PUTLOG_ROWS = 0.75  # share of scaffold lifts that left holes
PUTLOG_OPEN = 0.50  # share of holes in such a lift that were never filled in
DAMP_BAND = (0.80, 0.32)  # ragged damp band: mean top height above the ground and its swing in m
CORNER_CHIP = 0.18  # share of stones that lost a corner

ALBEDO = 1.20  # overall value of the masonry: sets how bright walls read in the blue-hour light
# Colors are linear, before ALBEDO.
STONE_FAMILIES = [  # ramp over the per-stone random value
    (0.00, (0.091, 0.096, 0.105)),  # cool grey
    (0.17, (0.113, 0.105, 0.093)),  # warm grey
    (0.34, (0.085, 0.096, 0.080)),  # olive grey
    (0.50, (0.105, 0.093, 0.082)),  # brown grey
    (0.67, (0.076, 0.083, 0.094)),  # slate
    (0.84, (0.136, 0.126, 0.110)),  # pale sand
    (1.00, (0.096, 0.093, 0.090)),  # neutral
]
PATCH_STONES = [  # one stone per repair patch, chosen by its random pick
    (0.00, (0.130, 0.116, 0.088)),  # pale sandstone
    (0.25, (0.066, 0.072, 0.088)),  # dark blue-grey
    (0.50, (0.114, 0.084, 0.062)),  # rust brown
    (0.75, (0.120, 0.122, 0.118)),  # light limestone
]
STONE_GAIN = (0.60, 1.44)  # per-stone value multiplier: lowest, highest (the mean of two randoms)
OUTLIER = 0.06  # share of stones that are much darker, and the same share much paler
OUTLIER_GAIN = 0.28  # how far an outlier is off
PATCH_GAIN = (0.92, 1.08)  # stones inside a patch stay close to each other
MOTTLE = (0.86, 1.14)  # soft variation inside a stone
GRAIN = (0.92, 1.08)  # fine pits and pale grains
MACRO = (0.88, 1.14)  # large soft light and dark areas
HUE_COOL = (0.97, 0.995, 1.04)  # whole areas lean cool or warm
HUE_WARM = (1.035, 1.0, 0.96)
EDGE_LIGHT = (0.10, 0.17)  # top edge of a stone catches the sky, bottom edge falls into shadow
EDGE_LIGHT_VAR = (0.35, 1.9)  # per-stone multiplier on EDGE_LIGHT
REPLACED = 0.04  # share of stones that are newer and paler
REPLACED_GAIN = (1.22, 1.18, 1.10)
RUST = (1.20, 0.92, 0.72)  # iron-stained stones
RUST_SHARE = 0.06
DRESSED_GAIN = 1.08  # dressed stone (arch, jambs) is paler than the rubble around it
COOL = (1.09, 1.0, 0.89)
LIME = (0.118, 0.118, 0.112)  # wet lime pointing, a little lighter than the stone
LIME_NEW = (0.132, 0.130, 0.122)  # pointing of a repair patch
MORTAR = (0.052, 0.054, 0.052)  # eroded joint: dark and recessed
MUD = (0.052, 0.048, 0.040)  # dirt between flagstones, before the top is darkened
CHIP = (0.150, 0.147, 0.140)  # fresh broken stone along chipped edges
HOLE = (0.012, 0.011, 0.010)  # inside of a putlog hole
HOLE_SILL = (0.050, 0.046, 0.040)  # the bottom of the hole catches some sky

TOP_TINT = (0.50, 0.52, 0.56)  # wet horizontal stone is darker than the wall face
SMALL_TINT = (0.88, 0.89, 0.92)  # merlons, parapets and caps are wetter than the wall below
WET_TINT = (0.66, 0.69, 0.75)  # multiplier on fully wet vertical stone
TRACK_TINT = (0.26, 0.28, 0.32)  # under crenel tracks and runs
SPLASH_TINT = (0.34, 0.37, 0.39)  # foot of the wall, in the splash zone
DAMP_TINT = (0.64, 0.68, 0.69)  # rising damp above the splash band
BAND_TINT = (0.52, 0.55, 0.55)  # the damp band
MUD_SPLASH = (0.100, 0.078, 0.052)  # mud thrown up by rain and boots
FOOT_TINT = (0.52, 0.64, 0.50)  # green-black algae on the lowest stones
ALGAE_TINT = (0.64, 0.88, 0.58)  # green wash on shaded wall areas
ALGAE_BLACK = (0.026, 0.038, 0.022)  # green-black algae in the joints
STAIN_TINT = (0.62, 0.64, 0.68)  # blotches of old grime
SOOT_MAX = 0.8  # darkest a soot fan gets, as a share of the stone color
PLINTH_TINT = (0.62, 0.68, 0.62)  # plinth stones: darker with a green-black damp
MOSS = (0.070, 0.100, 0.040)
MOSS_DRY = (0.095, 0.108, 0.054)
CORE_COLORS = ((0.058, 0.054, 0.048), (0.115, 0.105, 0.092))  # exposed rubble core
MISSING = 0.008  # share of wall stones that have fallen out, leaving a dark hole
BREACH = (0.76, 0.10)  # noise level where a collapsed area starts, and how far single stones push it either way
SPALLED = (0.88, 0.985)  # damage range of stones with a broken face
CRACK_WIDTH = 0.010  # half width of a crack line in noise units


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


def _smooth(nt, value, lo, hi, to_lo=0.0, to_hi=1.0):
    return _range(nt, value, lo, hi, to_lo, to_hi, smooth=True)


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


def _max_of(nt, values):
    out = None
    for v in values:
        out = v if out is None else _math(nt, "MAXIMUM", out, v)
    return out if out is not None else 0.0


def _ramp(nt, fac, stops, constant=False):
    """Color ramp through (position, rgb) stops."""
    n = _node(nt, "ShaderNodeValToRGB", {"Fac": fac})
    els = n.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
    els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = els.new(p)
        e.color = (*c, 1)
    if constant:
        n.color_ramp.interpolation = "CONSTANT"
    return n.outputs["Color"]


def _plan():
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "plan.json").read_text())
    except (OSError, ValueError):
        return {}


def _soot_sources(plan):
    """World points (x, y, z, rise, strength) above which a real flame leaves a soot fan."""
    flames = {"torch_sconce": (0.5, 2.4, 1.0), "lantern_hanging": (0.1, 1.2, 0.35),
              "lit_window": (0.5, 1.4, 0.35)}  # lift above the mount, rise of the fan, relative strength
    out = []
    for key, m in plan.get("mounted", {}).items():
        if key.split("#")[0] in flames and "pos" in m:
            lift, rise, strength = flames[key.split("#")[0]]
            x, y, z = m["pos"]
            out.append((x, y, z + lift, rise, strength))
    return out


def _runoff_sources(plan):
    """World points (x, y, z, width, spread, length, strength) where water runs down the wall:
    below arrow slits on unrotated blocks and below window sills."""
    out = []
    for b in plan.get("blocks", {}).values():
        if not isinstance(b, dict) or "slits" not in b or b.get("rot_z", 0) != 0 or "center" not in b:
            continue
        cx, cy = b["center"]
        w, d = b["size"]
        for face, off, z in b["slits"]:
            x, y = {"-y": (cx + off, cy - d / 2), "+y": (cx + off, cy + d / 2),
                    "-x": (cx - w / 2, cy + off), "+x": (cx + w / 2, cy + off)}[face]
            out.append((x, y, z, 0.09, 0.06, 3.2, 0.75))
    for key, m in plan.get("mounted", {}).items():
        kind = key.split("#")[0]
        if kind == "lit_window" and "pos" in m:
            x, y, z = m["pos"]
            out.append((x, y, z - 0.35, 0.16, 0.05, 3.0, 0.65))
        if kind == "lit_door" and "pos" in m and m.get("rot_z", 0) == 0:
            x, y, z = m["pos"]
            k = m.get("scale", 1.0)  # the drip course above the door case sheds water at both ends
            for side in (-1, 1):
                out.append((x + side * 0.95 * k, y, z + 2.45 * k, 0.12, 0.05, 2.4, 0.6))
    return out


def _tower_rects(plan):
    """(cx, cy, half width, half depth) of the unrotated towers and the gatehouse."""
    out = []
    for name, b in plan.get("blocks", {}).items():
        if isinstance(b, dict) and "center" in b and b.get("rot_z", 0) == 0 and ("tower" in name or "gatehouse" in name):
            out.append((*b["center"], b["size"][0] / 2, b["size"][1] / 2))
    return out


def _plume(nt, wxy, wz, src, rise, width0, spread, length):
    """1 on a vertical plume that starts at src and rises (rise=1) or runs down (rise=-1)."""
    dh = _node(nt, "ShaderNodeVectorMath", {0: wxy, 1: (src[0], src[1], 0.0)}, operation="DISTANCE").outputs["Value"]
    dz = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", wz, src[2]), float(rise))
    width = _math(nt, "MULTIPLY_ADD", _math(nt, "MAXIMUM", dz, 0.0), spread, width0)
    across = _range(nt, _math(nt, "DIVIDE", dh, width), 0.0, 1.0, 1.0, 0.0, smooth=True)
    along = _math(nt, "MULTIPLY", _range(nt, dz, -0.05, 0.2), _range(nt, dz, length * 0.35, length, 1.0, 0.0, smooth=True))
    return _math(nt, "MULTIPLY", across, along)


def _quoin_zone(nt, wx, wy, rects):
    """1 within a metre of a vertical tower corner, where long-and-short quoin work goes."""
    zones = []
    for cx, cy, hx, hy in rects:
        ax = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", wx, cx)), hx))
        ay = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", wy, cy)), hy))
        zones.append(_smooth(nt, _math(nt, "ADD", ax, ay), *QUOIN_ZONE, 0.0, 1.0))
    return _max_of(nt, zones)


def _half_extent(nt, p, g):
    """Half the extent of a centered box along one axis, from its object and Generated coordinate."""
    d = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", g, 2.0), 1.0)
    return _math(nt, "DIVIDE", _math(nt, "ABSOLUTE", p), _math(nt, "MAXIMUM", _math(nt, "ABSOLUTE", d), 1e-4))


def _fine_runs(nt, u, below):
    """Narrow wet runs below the top edge. Each column along the wall may carry one run."""
    cols = _math(nt, "MULTIPLY_ADD", _noise(nt, _combine(nt, u, below), 0.7, 2.0), 0.35,
                 _math(nt, "MULTIPLY", u, RUN_COLUMNS))
    cid = _math(nt, "FLOOR", cols)
    r = [_hash(nt, cid, 32.0, 3.0 * k) for k in range(4)]
    present = _math(nt, "GREATER_THAN", r[0], 0.5)
    lo, hi = RUN_LENGTH
    length = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", r[1], 1.5), hi - lo, lo)
    centre = _math(nt, "MULTIPLY_ADD", r[2], 0.24, 0.38)
    half = _math(nt, "MULTIPLY_ADD", r[3], 0.10, 0.10)
    lateral = _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "FRACT", cols), centre)),
                     _math(nt, "MULTIPLY", half, 0.4), _math(nt, "ADD", half, 0.12), 1.0, 0.0, smooth=True)
    along = _math(nt, "MULTIPLY", _range(nt, below, -0.05, 0.12),
                  _range(nt, below, _math(nt, "MULTIPLY", length, 0.25), length, 1.0, 0.0, smooth=True))
    broken = _range(nt, _noise(nt, _combine(nt, cid, below), 1.8, 2.0), 0.28, 0.62, 0.45, 1.0)
    return _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", present, lateral), _math(nt, "MULTIPLY", along, broken))


def _crenel_tracks(nt, g, s, seed):
    """Dark water tracks below the crenel gaps.

    `g` is the position along the wall in gap pitches, whole numbers at the gap centers.
    `s` is the distance in m below the crenel sill. Each gap carries one track of random
    width and length: wide at the gap, narrower below, with breaks along its length.
    """
    k = _math(nt, "FLOOR", _math(nt, "ADD", g, 0.5))
    lateral = _math(nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", g, k)), CRENEL_STEP)
    lateral = _math(nt, "ADD", lateral, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, _combine(nt, _math(nt, "MULTIPLY", g, 3.1), _math(nt, "MULTIPLY", s, 2.0)), 3.0, 2.0), 0.5), 0.16))
    r = [_hash(nt, k, seed, 3.0 * i + 1.0) for i in range(4)]
    present = _math(nt, "GREATER_THAN", r[0], TRACK_PRESENT)
    lo, hi = TRACK_LEN
    length = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", r[1], 1.3), hi - lo, lo)
    half = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", r[2], 0.08, 0.10), _smooth(nt, s, 0.0, 1.2, 0.12, 0.0))
    across = _range(nt, _math(nt, "DIVIDE", lateral, half), 0.45, 1.0, 1.0, 0.0, smooth=True)
    along = _math(nt, "MULTIPLY", _range(nt, s, -0.05, 0.15),
                  _range(nt, s, _math(nt, "MULTIPLY", length, 0.3), length, 1.0, 0.0, smooth=True))
    broken = _range(nt, _noise(nt, _combine(nt, _math(nt, "MULTIPLY", g, 1.3), _math(nt, "MULTIPLY", s, 0.9)), 2.2, 3.0),
                    0.30, 0.60, 0.35, 1.0)
    strength = _math(nt, "MULTIPLY_ADD", r[3], 0.4, 0.6)
    return _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", present, across), _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", along, broken), strength))


def _patches(nt, u, hg, seed):
    """Repair patches: rectangles that were rebuilt in another stone.

    `u` is the position along the wall in m, `hg` the height above the ground. A cell grid
    holds at most one patch per cell; the grid shifts with `seed`, so every wall face differs.
    Returns (inside, edge, pick, size): `inside` is 1 within a patch, `edge` is 1 on the
    outline, `pick` (0..1) chooses the stone and `size` (0..1) the block scale.
    """
    cell_u, cell_v = PATCH_CELL
    lu = _math(nt, "ADD", u, _math(nt, "MULTIPLY", _hash(nt, seed, 1.5, 0.5), cell_u))
    lv = _math(nt, "ADD", hg, 0.9)
    iu = _math(nt, "FLOOR", _math(nt, "DIVIDE", lu, cell_u))
    iv = _math(nt, "FLOOR", _math(nt, "DIVIDE", lv, cell_v))
    key = _math(nt, "ADD", iu, _math(nt, "MULTIPLY", seed, 0.37))
    r = [_hash(nt, key, iv, 2.0 * k + 0.5) for k in range(7)]
    present = _math(nt, "GREATER_THAN", r[0], 1.0 - PATCH_SHARE)
    qu = _math(nt, "SUBTRACT", lu, _math(nt, "MULTIPLY", iu, cell_u))
    qv = _math(nt, "SUBTRACT", lv, _math(nt, "MULTIPLY", iv, cell_v))
    du = _math(nt, "SUBTRACT", qu, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY_ADD", r[1], 0.28, 0.36), cell_u))
    dv = _math(nt, "SUBTRACT", qv, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY_ADD", r[2], 0.28, 0.36), cell_v))
    hw = _math(nt, "MULTIPLY_ADD", r[3], PATCH_SIZE[1], PATCH_SIZE[0])
    hh = _math(nt, "MULTIPLY_ADD", r[4], PATCH_SIZE[3], PATCH_SIZE[2])
    d = _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", du), hw),
              _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", dv), hh))
    # the outline follows stones, not a ruler
    d = _math(nt, "ADD", d, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, _combine(nt, u, hg), 7.0, 2.0), 0.5), 0.14))
    inside = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", d, 0.0), present)
    edge = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ABSOLUTE", d), 0.0, 0.03, 1.0, 0.0, smooth=True), present)
    return inside, edge, r[6], r[5]


def _putlogs(nt, u, hg, seed):
    """Putlog holes: square recesses where scaffold poles once stood, in rows at lift height.

    Returns (hole, lip, low): `hole` is 1 inside a hole, `lip` is 1 just outside it and
    `low` is 1 at the bottom of the hole and 0 at the top.
    """
    pu, pv = PUTLOG_PITCH
    lu = _math(nt, "ADD", u, _math(nt, "MULTIPLY", _hash(nt, seed, 7.5, 1.5), pu))
    iu = _math(nt, "FLOOR", _math(nt, "DIVIDE", lu, pu))
    cu = _math(nt, "SUBTRACT", lu, _math(nt, "MULTIPLY", _math(nt, "ADD", iu, 0.5), pu))
    h0 = _math(nt, "SUBTRACT", hg, PUTLOG_FIRST)
    kz = _math(nt, "FLOOR", _math(nt, "DIVIDE", h0, pv))
    cz = _math(nt, "SUBTRACT", h0, _math(nt, "MULTIPLY", _math(nt, "ADD", kz, 0.5), pv))
    key = _math(nt, "ADD", iu, _math(nt, "MULTIPLY", seed, 0.71))
    lift = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", _hash(nt, kz, seed, 8.5), 1.0 - PUTLOG_ROWS),
                 _math(nt, "GREATER_THAN", kz, -0.5))
    open_ = _math(nt, "GREATER_THAN", _hash(nt, key, kz, 9.5), 1.0 - PUTLOG_OPEN)
    present = _math(nt, "MULTIPLY", lift, open_)
    jx = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, key, kz, 10.5), 0.5), 0.05)
    jz = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, key, kz, 11.5), 0.5), 0.04)
    grow = _math(nt, "MULTIPLY_ADD", _hash(nt, key, kz, 12.5), 0.3, 0.88)
    nx = _math(nt, "DIVIDE", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", cu, jx)), _math(nt, "MULTIPLY", grow, PUTLOG_HOLE[0]))
    nz_signed = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", cz, jz), _math(nt, "MULTIPLY", grow, PUTLOG_HOLE[1]))
    dd = _math(nt, "MAXIMUM", nx, _math(nt, "ABSOLUTE", nz_signed))
    dd = _math(nt, "ADD", dd, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, _combine(nt, u, hg), 38.0, 1.0), 0.5), 0.30))
    hole = _math(nt, "MULTIPLY", _range(nt, dd, 0.86, 1.0, 1.0, 0.0, smooth=True), present)
    lip = _math(nt, "MULTIPLY", _range(nt, dd, 1.0, 1.5, 1.0, 0.0, smooth=True), present)
    low = _range(nt, nz_signed, 0.7, -0.9, 0.0, 1.0, smooth=True)
    return hole, lip, low


def _courses(nt, u, v, quoin, plinth_of, wz, side, scale, fresh):
    """Level courses of random height, each with its own block length and wandering joints.

    `quoin` is 1 where long-and-short corner work starts; its edge is a mortar line.
    `plinth_of(z)` is 1 where the plinth begins at world height z; it is read at the course center,
    so a course keeps one block length. `wz` is the world height at the pixel, `side` is 1 on wall
    faces, `scale` is the pattern scale. `fresh` is 1 where the pointing is new and tight (repair patches).
    """
    # edges are not straight lines: a fast wobble and a slow warp, small across the beds
    wob = _split(nt, _noise(nt, _combine(nt, u, v), 11.0, 2.0, color=True))
    warp = _split(nt, _noise(nt, _combine(nt, u, v), 3.7, 2.0, color=True))
    u1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[0], 0.5), EDGE_WOBBLE[0],
               _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", warp[0], 0.5), EDGE_WARP[0], u))
    v1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[1], 0.5), EDGE_WOBBLE[1],
               _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", warp[1], 0.5), EDGE_WARP[1], v))

    # COURSES courses per period, with random shares of the period height
    t_full = _math(nt, "MULTIPLY", v1, 1.0 / PERIOD)
    period = _math(nt, "FLOOR", t_full)
    t = _math(nt, "SUBTRACT", t_full, period)
    w = [_math(nt, "MULTIPLY_ADD", _hash(nt, period, 10.0 + k), COURSE_VAR, 1.0) for k in range(COURSES)]
    total = w[0]
    for x in w[1:]:
        total = _math(nt, "ADD", total, x)
    cum, acc = [], None
    for x in w:
        acc = x if acc is None else _math(nt, "ADD", acc, x)
        cum.append(_math(nt, "DIVIDE", acc, total))
    above = [_math(nt, "GREATER_THAN", t, c) for c in cum[:-1]]  # above[k]: t is past the end of course k
    start, end, row = 0.0, cum[0], _math(nt, "MULTIPLY", period, float(COURSES))
    for k, a in enumerate(above):
        lower = cum[k - 1] if k else 0.0
        start = _math(nt, "ADD", start, _math(nt, "MULTIPLY", a, _math(nt, "SUBTRACT", cum[k], lower)))
        end = _math(nt, "ADD", end, _math(nt, "MULTIPLY", a, _math(nt, "SUBTRACT", cum[k + 1], cum[k])))
        row = _math(nt, "ADD", row, a)
    dv = _math(nt, "MULTIPLY", _math(nt, "MINIMUM", _math(nt, "SUBTRACT", t, start),
                                      _math(nt, "SUBTRACT", end, t)), PERIOD)

    # blocks along the course: nominal length, vertical joints jittered per joint
    length = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", _hash(nt, row, 1.5), BLOCK_LEN_POWER),
                   BLOCK_LEN[1] - BLOCK_LEN[0], BLOCK_LEN[0])
    # near a tower corner the courses alternate short headers and long stretchers: a hard change of
    # block length, so the zone edge carries a mortar line
    quoin_on = _math(nt, "GREATER_THAN", quoin, 0.5)
    parity = _math(nt, "MULTIPLY", _math(nt, "FRACT", _math(nt, "MULTIPLY", row, 0.5)), 2.0)
    quoin_len = _math(nt, "MULTIPLY_ADD", parity, QUOIN_LEN[1] - QUOIN_LEN[0], QUOIN_LEN[0])
    length = _lerp(nt, quoin_on, length, quoin_len)
    # the plinth course is read at the course center
    z_row = _math(nt, "ADD", wz, _math(nt, "DIVIDE", _math(nt, "SUBTRACT", _math(
        nt, "MULTIPLY", _math(nt, "ADD", period, _math(nt, "MULTIPLY", _math(nt, "ADD", start, end), 0.5)), PERIOD), v1), scale))
    plinth_row = _math(nt, "MULTIPLY", plinth_of(z_row), side)
    length = _math(nt, "MULTIPLY", length, _math(nt, "MULTIPLY_ADD", plinth_row, PLINTH_LEN - 1.0, 1.0))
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
    # long blocks are sometimes cut in two by a vertical joint
    cut_v = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", _hash(nt, block, row, 7.5), 1.0 - SPLIT),
                  _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", width, SPLIT_MIN), _math(nt, "SUBTRACT", 1.0, quoin_on)))
    mid_u = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "ADD", x0, x1), 0.5),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, block, row, 6.5), 0.5),
                        _math(nt, "MULTIPLY", width, 0.25)))
    du = _math(nt, "MINIMUM", du, _lerp(nt, cut_v, 9.0, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", p, mid_u))))
    piece = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", p, mid_u), cut_v)
    stone_id = _math(nt, "MULTIPLY_ADD", piece, 0.37, block)
    # extent of the single stone under p, after the optional cut
    px0 = _math(nt, "ADD", x0, _math(nt, "MULTIPLY", piece, _math(nt, "SUBTRACT", mid_u, x0)))
    px1 = _math(nt, "SUBTRACT", x1, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", cut_v, _math(nt, "SUBTRACT", 1.0, piece)),
                                           _math(nt, "SUBTRACT", x1, mid_u)))
    lx = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", p, px0), _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", px1, px0), 0.05), clamp=True)

    def stone_hash(k):
        return _hash(nt, stone_id, row, k)

    rand = stone_hash(9.5)
    tone = _math(nt, "MULTIPLY", _math(nt, "ADD", stone_hash(13.5), stone_hash(14.5)), 0.5)  # most stones sit mid-range
    outlier = stone_hash(16.5)
    damage = stone_hash(15.5)
    rust = stone_hash(19.5)
    wear = stone_hash(21.5)
    wear2 = stone_hash(23.5)
    tilt_u = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", stone_hash(25.5), 0.5), 2.0)
    tilt_v = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", stone_hash(27.5), 0.5), 2.0)
    replaced = _math(nt, "GREATER_THAN", stone_hash(11.5), 1.0 - REPLACED)
    # where the stone sits between its lower (0) and upper (1) edge
    vfrac = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", t, start), _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", end, start), 0.02),
                  clamp=True)

    # each stone wears its own arris: the soft edge band is wider on some stones than on others
    mind = _math(nt, "MINIMUM", du, dv)
    band = _math(nt, "MULTIPLY_ADD", wear, JOINT * (JOINT_VAR[1] - JOINT_VAR[0]), JOINT * JOINT_VAR[0])
    edge = _range(nt, mind, 0.0, band, 1.0, 0.0, smooth=True)  # 1 on joint lines
    grid = _combine(nt, p, v1)
    # joint width varies along its length; where the pointing has eroded the joint is wider and deeper
    wide = _range(nt, _noise(nt, grid, 14.0, 2.0), 0.25, 0.75, *JOINT_WIDTH)
    erode = _math(nt, "MULTIPLY", _range(nt, _noise(nt, grid, 2.3, 3.0), 0.42, 0.60, 0.0, 1.0, smooth=True),
                  _math(nt, "SUBTRACT", 1.0, fresh))
    joint = _range(nt, _math(nt, "ADD", _math(nt, "ADD", edge, wide), _math(nt, "MULTIPLY", erode, ERODE_WIDEN)),
                   *JOINT_CUT, smooth=True)
    joint = _math(nt, "MAXIMUM", joint, _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", quoin, 0.5)), 0.0, 0.03, 1.0, 0.0, smooth=True))
    rim = _math(nt, "MULTIPLY", _range(nt, edge, 0.04, 0.5), _math(nt, "SUBTRACT", 1.0, joint))
    # stones shade up from the recessed joint; the distance differs from stone to stone
    cav_k = _math(nt, "MULTIPLY_ADD", wear2, CAVITY_VAR[1] - CAVITY_VAR[0], CAVITY_VAR[0])
    cavity = _range(nt, mind, _math(nt, "MULTIPLY", cav_k, CAVITY[0]), _math(nt, "MULTIPLY", cav_k, CAVITY[1]), 0.0, 1.0, smooth=True)
    # block faces are slightly domed, some more than others
    dome = _math(nt, "SUBTRACT", 1.0, edge)

    # a corner of some stones has broken off: the break line is a diagonal with a ragged edge
    right = _math(nt, "GREATER_THAN", stone_hash(29.5), 0.5)
    topc = _math(nt, "GREATER_THAN", stone_hash(31.5), 0.5)
    dxc = _lerp(nt, right, _math(nt, "SUBTRACT", p, px0), _math(nt, "SUBTRACT", px1, p))
    dyc = _math(nt, "MULTIPLY", _lerp(nt, topc, _math(nt, "SUBTRACT", t, start), _math(nt, "SUBTRACT", end, t)), PERIOD)
    ca = _math(nt, "MULTIPLY_ADD", stone_hash(33.5), 0.20, 0.07)
    cb = _math(nt, "MULTIPLY_ADD", stone_hash(35.5), 0.10, 0.05)
    cm = _math(nt, "ADD", _math(nt, "ADD", _math(nt, "DIVIDE", dxc, ca), _math(nt, "DIVIDE", dyc, cb)),
               _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, grid, 19.0, 2.0), 0.5), 0.7))
    chip_on = _math(nt, "GREATER_THAN", stone_hash(37.5), 1.0 - CORNER_CHIP)
    corner = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", cm, 1.0), chip_on)
    corner_line = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", cm, 1.02)), 0.0, 0.2, 1.0, 0.0, smooth=True),
                        chip_on)
    return {"joint": joint, "rim": rim, "rand": rand, "tone": tone, "dome": dome, "grid": grid,
            "replaced": replaced, "vfrac": vfrac, "cavity": cavity, "damage": damage,
            "outlier": outlier, "rust": rust, "wear": wear, "wear2": wear2, "lx": lx,
            "tilt_u": tilt_u, "tilt_v": tilt_v, "erode": erode, "corner": corner, "corner_line": corner_line}


def build(mat, nt, bsdf):
    tc = _node(nt, "ShaderNodeTexCoord")
    pos, gen = tc.outputs["Object"], tc.outputs["Generated"]

    # ---- coordinates picked by face normal ----
    ax, ay, az = _split(nt, _node(
        nt, "ShaderNodeVectorMath", {0: tc.outputs["Normal"]}, operation="ABSOLUTE").outputs[0])
    x, y, z = _split(nt, pos)
    gx, gy, gz = _split(nt, gen)
    # along-wall: x on faces turned toward y or z, y on faces turned toward x
    u = _math(nt, "MULTIPLY_ADD", y, ax, _math(nt, "MULTIPLY", x, _math(nt, "ADD", ay, az)))
    gu = _math(nt, "MULTIPLY_ADD", gy, ax, _math(nt, "MULTIPLY", gx, _math(nt, "ADD", ay, az)))
    # height: z on walls, y on horizontal faces
    v = _math(nt, "MULTIPLY_ADD", y, az, _math(nt, "MULTIPLY", z, _math(nt, "SUBTRACT", 1.0, az)))
    top = _smooth(nt, az, 0.55, 0.80)  # 1 on horizontal faces
    side = _math(nt, "SUBTRACT", 1.0, top)

    # ---- the object's own extents: distance below its top edge, size class, crenel pitch ----
    half_h = _math(nt, "MINIMUM", _math(nt, "MAXIMUM", _half_extent(nt, z, gz), 0.02), 25.0)
    below = _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", half_h, z), 0.0)
    height_total = _math(nt, "MULTIPLY", half_h, 2.0)
    small = _range(nt, height_total, 1.2, 2.4, 1.0, 0.0, smooth=True)  # merlons, parapets, caps, loose stones
    tall = _smooth(nt, height_total, 2.0, 3.2)  # wall boxes: a track continues below the parapet
    half_l = _math(nt, "MINIMUM", _math(nt, "MAXIMUM", _half_extent(nt, u, gu), 0.1), 40.0)
    long_wall = _smooth(nt, half_l, 1.0, 1.7)
    gaps = _math(nt, "FLOOR", _math(nt, "DIVIDE", _math(nt, "ADD", _math(nt, "MULTIPLY", half_l, 2.0), CRENEL_GAP), CRENEL_STEP))
    gap_pos = _math(nt, "SUBTRACT", _math(nt, "DIVIDE", u, CRENEL_STEP), _math(nt, "FRACT", _math(nt, "MULTIPLY", gaps, 0.5)))

    # world position and normal: macro weathering uses them, so no two wall areas look alike
    geo = _node(nt, "ShaderNodeNewGeometry")
    wp = geo.outputs["Position"]
    wx, wy, wz = _split(nt, wp)
    wxy = _combine(nt, wx, wy)
    wnx, wny, wnz = _split(nt, geo.outputs["Normal"])
    up = _smooth(nt, wnz, 0.80, 0.95)  # 1 on faces that look at the sky
    topup = _math(nt, "MAXIMUM", top, up)
    shade = _range(nt, _math(nt, "ADD", _math(nt, "MULTIPLY", wnx, MOON_FROM[0]), _math(nt, "MULTIPLY", wny, MOON_FROM[1])),
                   0.7, -0.7, 0.5, 1.0)  # more algae on faces turned away from the moon
    # rain comes from the south-west: those faces are wetter
    windward = _range(nt, _math(nt, "ADD", _math(nt, "MULTIPLY", wnx, RAIN_FROM[0]), _math(nt, "MULTIPLY", wny, RAIN_FROM[1])),
                      -0.8, 0.8, 0.0, 1.0)
    # courtyard faces look toward the courtyard center; they stand on z 0, the others on the lower ward
    to_yard = _node(nt, "ShaderNodeVectorMath", {0: (*COURTYARD, 0.0), 1: wxy}, operation="SUBTRACT").outputs[0]
    dx, dy, _ = _split(nt, _node(nt, "ShaderNodeVectorMath", {0: to_yard}, operation="NORMALIZE").outputs[0])
    facing = _math(nt, "ADD", _math(nt, "MULTIPLY", dx, wnx), _math(nt, "MULTIPLY", dy, wny))
    inward = _smooth(nt, facing, -0.1, 0.3)
    ground = _lerp(nt, inward, WARD_Z, YARD_Z)
    hg = _math(nt, "SUBTRACT", wz, ground)  # height above the ground this face stands on

    # one seed per wall face: the plane the face lies in and the length of its box
    face_plane = _math(nt, "ADD", _math(nt, "MULTIPLY", wnx, wx), _math(nt, "MULTIPLY", wny, wy))
    seed = _math(nt, "ADD", _math(nt, "FLOOR", _math(nt, "MULTIPLY_ADD", half_l, 20.0, 0.5)),
                 _math(nt, "MULTIPLY", _math(nt, "FLOOR", _math(nt, "MULTIPLY_ADD", face_plane, 4.0, 0.5)), 1.13))

    plan = _plan()
    quoin = _math(nt, "MULTIPLY", _quoin_zone(nt, wx, wy, _tower_rects(plan)), side)
    # plinth: the lowest stones, larger and darker
    def plinth_of(z):
        low = _range(nt, z, *PLINTH_OUT_Z, 1.0, 0.0, smooth=True)
        yard = _math(nt, "MULTIPLY", _range(nt, z, *PLINTH_IN_Z, 1.0, 0.0, smooth=True), _range(nt, z, -0.6, -0.3))
        return _lerp(nt, inward, low, yard)

    plinth = _math(nt, "MULTIPLY", plinth_of(wz), side)
    scale = _lerp(nt, top, 1.0, _lerp(nt, small, FLAG_SCALE, CAP_SCALE))

    # ---- pattern: one evaluation, at wall scale on walls and flag scale on tops ----
    # `dressed` is 1 on stones that are single chiseled pieces (arch ring, jambs): no course
    # pattern, a paler tone and a random tone per object. Callers copy the material and set it.
    sw = nt.nodes.new("ShaderNodeValue")
    sw.name = "dressed"
    dressed = sw.outputs[0]
    plain = _math(nt, "SUBTRACT", 1.0, dressed)
    obj_rand = _node(nt, "ShaderNodeObjectInfo").outputs["Random"]
    wall_only = _math(nt, "MULTIPLY", side, plain)
    walls = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", wall_only, tall), _math(nt, "SUBTRACT", 1.0, small))  # big rubble walls

    # repair patches: another stone in a block size of its own, outlined by new mortar
    p_in, p_edge, p_pick, p_size = _patches(nt, u, hg, seed)
    pm = _math(nt, "MULTIPLY", p_in, walls)
    p_line = _math(nt, "MULTIPLY", p_edge, walls)
    p_scale = _math(nt, "MULTIPLY", scale, _lerp(nt, pm, 1.0, _math(nt, "MULTIPLY_ADD", p_size, PATCH_SCALE[1] - PATCH_SCALE[0], PATCH_SCALE[0])))
    p_shift = _math(nt, "MULTIPLY", pm, _math(nt, "MULTIPLY_ADD", p_pick, 7.0, 1.3))
    pat = _courses(nt, _math(nt, "ADD", _math(nt, "MULTIPLY", u, p_scale), p_shift),
                   _math(nt, "ADD", _math(nt, "MULTIPLY", v, p_scale), _math(nt, "MULTIPLY", p_shift, 0.43)),
                   quoin, plinth_of, wz, side, p_scale, pm)
    joint = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", pat["joint"], plain), p_line)
    rim = _math(nt, "MULTIPLY", pat["rim"], plain)
    rand = _lerp(nt, dressed, pat["rand"], obj_rand)
    tone_r = _lerp(nt, dressed, pat["tone"], _hash(nt, obj_rand, 3.0, 3.0))
    new = _math(nt, "MULTIPLY", pat["replaced"], _math(nt, "MULTIPLY", side, plain))  # newer stones, wall faces only
    grid = pat["grid"]
    wear, wear2 = pat["wear"], pat["wear2"]
    f_worn = _math(nt, "MULTIPLY", pat["dome"], _range(nt, rand, 0.4, 0.7))  # some slabs have sunk and hold water

    # putlog holes: rows at scaffold height on the big walls
    hole, hole_lip, hole_low = _putlogs(nt, u, hg, seed)
    below_ok = _range(nt, below, 0.6, 1.1)
    hole_gate = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", walls, below_ok), _math(nt, "SUBTRACT", 1.0, quoin))
    hole = _math(nt, "MULTIPLY", hole, hole_gate)
    hole_lip = _math(nt, "MULTIPLY", hole_lip, hole_gate)

    # ---- stone color: per-stone family and tone, mottling, grain, shaded edges, chipped rim ----
    fam = _mix(nt, pm, _ramp(nt, rand, STONE_FAMILIES), _ramp(nt, p_pick, PATCH_STONES, constant=True))
    outlier = pat["outlier"]
    pale = _math(nt, "GREATER_THAN", outlier, 1.0 - OUTLIER)
    dark = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", outlier, 1.0 - 2.0 * OUTLIER), _math(nt, "SUBTRACT", 1.0, pale))
    outlier_gain = _lerp(nt, plain, 1.0, _math(nt, "ADD", _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", dark, OUTLIER_GAIN)),
                                               _math(nt, "MULTIPLY", pale, OUTLIER_GAIN)))
    gain = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY_ADD", tone_r, STONE_GAIN[1] - STONE_GAIN[0], STONE_GAIN[0]), outlier_gain)
    gain = _lerp(nt, pm, gain, _math(nt, "MULTIPLY_ADD", pat["tone"], PATCH_GAIN[1] - PATCH_GAIN[0], PATCH_GAIN[0]))
    mottle_k = _math(nt, "MULTIPLY_ADD", wear, 1.1, 0.5)  # some stones are plain, some cloudy
    mottle = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", _range(nt, _noise(nt, grid, 5.5, 5.0, rough=0.6), 0.25, 0.75, *MOTTLE), 1.0),
                   mottle_k, 1.0)
    grain = _range(nt, _noise(nt, pos, 40.0, 3.0), 0.35, 0.65, *GRAIN)
    # the lit upper edge and shaded lower edge of each stone, and the shade in the recessed joint
    vf = pat["vfrac"]
    light_k = _math(nt, "MULTIPLY_ADD", wear2, EDGE_LIGHT_VAR[1] - EDGE_LIGHT_VAR[0], EDGE_LIGHT_VAR[0])
    shade_k = _math(nt, "MULTIPLY_ADD", wear, EDGE_LIGHT_VAR[1] - EDGE_LIGHT_VAR[0], EDGE_LIGHT_VAR[0])
    relief = _math(nt, "SUBTRACT",
                   _math(nt, "MULTIPLY_ADD", _range(nt, vf, 0.75, 1.0, 0.0, 1.0, smooth=True), _math(nt, "MULTIPLY", light_k, EDGE_LIGHT[0]), 1.0),
                   _math(nt, "MULTIPLY", _range(nt, vf, 0.25, 0.0, 0.0, 1.0, smooth=True), _math(nt, "MULTIPLY", shade_k, EDGE_LIGHT[1])))
    relief = _math(nt, "MULTIPLY", relief, _math(nt, "MULTIPLY_ADD", pat["cavity"], 0.20, 0.80))
    relief = _lerp(nt, plain, 1.0, relief)
    stone = _mix(nt, 1.0, fam, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", mottle, grain),
                                     _math(nt, "MULTIPLY", gain, relief)), "MULTIPLY")
    stone = _mix(nt, 1.0, stone, COOL, "MULTIPLY")
    stone = _mix(nt, dressed, stone, _mix(nt, 1.0, stone, (DRESSED_GAIN,) * 3, "MULTIPLY"))
    rust = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", pat["rust"], 1.0 - RUST_SHARE),
                 _math(nt, "MULTIPLY", _range(nt, _noise(nt, grid, 3.5, 3.0), 0.30, 0.65), _math(nt, "SUBTRACT", 1.0, pm)))
    stone = _mix(nt, _math(nt, "MULTIPLY", rust, plain), stone, _mix(nt, 1.0, stone, RUST, "MULTIPLY"))
    chip_k = _math(nt, "MULTIPLY_ADD", wear, 1.5, 0.3)  # worn arrises chip to different degrees
    chip = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", rim, _range(nt, _noise(nt, pos, 26.0, 3.0), 0.46, 0.64)), chip_k)
    stone = _mix(nt, _math(nt, "MULTIPLY", chip, 0.4), stone, CHIP)
    # large soft light and dark areas; whole areas lean cool or warm
    tone_sv = _scaled(nt, wp, (0.32, 0.32, 0.2))
    stone = _mix(nt, 1.0, stone, _range(nt, _noise(nt, tone_sv, 1.0, 3.0), 0.25, 0.75, *MACRO), "MULTIPLY")
    hue = _range(nt, _noise(nt, _scaled(nt, wp, (0.2, 0.2, 0.2), (8.0, 1.0, 15.0)), 1.0, 2.0), 0.35, 0.65)
    stone = _mix(nt, 1.0, stone, _mix(nt, hue, HUE_COOL, HUE_WARM), "MULTIPLY")
    stone = _mix(nt, new, stone, _mix(nt, 1.0, stone, REPLACED_GAIN, "MULTIPLY"))
    # mortar: pale lime where the pointing holds, darker where it has eroded; mud between flags
    lime = _mix(nt, pm, LIME, LIME_NEW)
    joint_col = _mix(nt, top, _mix(nt, pat["erode"], lime, MORTAR), MUD)
    color = _mix(nt, joint, stone, joint_col)
    # a corner broke off some stones: fresh stone in the break, a dark line along the edge
    corner = _math(nt, "MULTIPLY", pat["corner"], walls)
    color = _mix(nt, _math(nt, "MULTIPLY", corner, 0.8), color, CHIP)
    color = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", pat["corner_line"], walls), 0.7), color, (0.5, 0.5, 0.52), "MULTIPLY")

    # ---- damage: fallen stones, collapsed areas, broken faces, cracks ----
    dmg = pat["damage"]
    breach_noise = _noise(nt, _scaled(nt, wp, (0.30, 0.30, 0.30), (2.0, 13.0, 6.0)), 1.0, 2.0)
    breach = _range(nt, _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", dmg, 0.5), BREACH[1], breach_noise), BREACH[0], BREACH[0] + 0.01)
    gone = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "GREATER_THAN", dmg, 1.0 - MISSING), breach), wall_only)
    gone = _math(nt, "MULTIPLY", gone, _math(nt, "SUBTRACT", 1.0, pm))  # a repair is sound
    spall_zone = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", dmg, SPALLED[0]), _math(nt, "LESS_THAN", dmg, SPALLED[1])),
                       _math(nt, "SUBTRACT", 1.0, gone))
    spall_noise = _noise(nt, pos, 4.0, 1.0)
    spall = _math(nt, "MULTIPLY", _range(nt, spall_noise, 0.52, 0.56), _math(nt, "MULTIPLY", spall_zone, wall_only))
    spall_rim = _math(nt, "MULTIPLY", _range(nt, spall_noise, 0.46, 0.52), _math(nt, "SUBTRACT", 1.0, _range(nt, spall_noise, 0.52, 0.56)))
    spall_rim = _math(nt, "MULTIPLY", spall_rim, _math(nt, "MULTIPLY", spall_zone, wall_only))
    core_col = _mix(nt, _range(nt, _noise(nt, pos, 9.0, 4.0), 0.3, 0.7), CORE_COLORS[0], CORE_COLORS[1])
    color = _mix(nt, gone, color, core_col)
    color = _mix(nt, _math(nt, "MULTIPLY", spall, 0.7), color, (1.35, 1.35, 1.32), "MULTIPLY")  # fresh stone is paler
    color = _mix(nt, _math(nt, "MULTIPLY", spall_rim, 0.6), color, (0.55, 0.55, 0.57), "MULTIPLY")
    crack_region = _range(nt, _noise(nt, _scaled(nt, wp, (0.35, 0.35, 0.35), (5.0, 7.0, 1.0)), 1.0, 2.0), 0.62, 0.72)
    crack_n = _noise(nt, _scaled(nt, pos, (2.0, 2.0, 2.0), (4.0, 1.0, 9.0)), 1.0, 2.0, rough=0.5)
    crack = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", crack_n, 0.5)), CRACK_WIDTH, CRACK_WIDTH * 0.25, 0.0, 1.0),
                  _math(nt, "MULTIPLY", crack_region, wall_only))
    color = _mix(nt, _math(nt, "MULTIPLY", crack, 0.55), color, (0.45, 0.45, 0.48), "MULTIPLY")
    # putlog holes: a dark square, a little sky on its sill, a smudge of grime round it
    color = _mix(nt, _math(nt, "MULTIPLY", hole_lip, 0.35), color, (0.55, 0.57, 0.58), "MULTIPLY")
    color = _mix(nt, hole, color, _mix(nt, hole_low, HOLE, HOLE_SILL))

    # ---- water: tracks below the crenel gaps, fine runs, runoff below slits and sills ----
    # a wall box continues the track that starts on the parapet above it
    sill_dist = _math(nt, "MULTIPLY_ADD", tall, PARAPET, below)
    tracks = _math(nt, "MULTIPLY", _crenel_tracks(nt, gap_pos, sill_dist, seed), _math(nt, "MULTIPLY", long_wall, side))
    fine = _math(nt, "MULTIPLY", _fine_runs(nt, u, sill_dist), _math(nt, "MULTIPLY", side, _math(nt, "SUBTRACT", 1.0, small)))
    runoff = _max_of(nt, [_math(nt, "MULTIPLY", _plume(nt, wxy, wz, src, -1, *src[3:6]), src[6]) for src in _runoff_sources(plan)])
    runs = _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", tracks, _math(nt, "MULTIPLY", fine, 0.45)), _math(nt, "MULTIPLY", runoff, side))
    color = _mix(nt, _math(nt, "MULTIPLY", runs, 0.95), color, TRACK_TINT, "MULTIPLY")
    # wet band under the top edge, where the coping drips
    top_band = _math(nt, "MULTIPLY", _range(nt, below, 0.7, 0.0, 0.0, 0.30, smooth=True), side)
    color = _mix(nt, top_band, color, WET_TINT, "MULTIPLY")
    # blotches of old grime, soot above flames
    big_sv = _scaled(nt, wp, (0.5, 0.5, 0.22))
    stain = _math(nt, "MULTIPLY", _range(nt, _noise(nt, big_sv, 1.0, 4.0, rough=0.55), 0.48, 0.66, 0.0, 1.0, smooth=True), side)
    # long vertical stains where water has run for years
    vert = _range(nt, _noise(nt, _scaled(nt, wp, (1.6, 1.6, 0.22)), 1.0, 3.0), 0.42, 0.62, 0.0, 1.0, smooth=True)
    stain = _math(nt, "MAXIMUM", stain, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", vert, side), _range(nt, below, 0.2, 2.5, 0.2, 0.9)))
    stain = _math(nt, "MULTIPLY", stain, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", new, pm), 0.7)))
    color = _mix(nt, stain, color, STAIN_TINT, "MULTIPLY")
    soot = _max_of(nt, [_math(nt, "MULTIPLY", _plume(nt, wxy, wz, src, 1, 0.14, 0.2, src[3]), src[4])
                        for src in _soot_sources(plan)])  # narrow fans that widen as they rise
    color = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", soot, side), SOOT_MAX), color, (0.0, 0.0, 0.0))

    # ---- foot of the wall: damp band, splash, mud spatter, rising damp ----
    ragged = _math(nt, "SUBTRACT", _noise(nt, _scaled(nt, wp, (1.3, 1.3, 1.6)), 1.0, 3.0), 0.5)
    hg_r = _math(nt, "ADD", hg, _math(nt, "MULTIPLY", ragged, 0.30))
    splash = _math(nt, "MULTIPLY", _range(nt, hg_r, 0.36, 0.56, 1.0, 0.0, smooth=True), side)
    rising = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ADD", hg, _math(nt, "MULTIPLY", ragged, 1.2)), 0.5, 1.5, 1.0, 0.0, smooth=True), side)
    # the band's top edge wanders between about 0.5 and 1.1 m, follows single stones, and sends tongues upward
    band_n = _range(nt, _noise(nt, _scaled(nt, wp, (1.1, 1.1, 1.0), (3.0, 6.0, 0.0)), 1.0, 3.0), 0.30, 0.70, -1.0, 1.0)
    band_fine = _noise(nt, _scaled(nt, wp, (4.0, 4.0, 2.2), (1.0, 2.0, 5.0)), 1.0, 3.0)
    band_top = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", band_n, DAMP_BAND[1], DAMP_BAND[0]),
                     _math(nt, "MULTIPLY", _math(nt, "ADD", _math(nt, "SUBTRACT", band_fine, 0.5), _math(nt, "SUBTRACT", rand, 0.5)), 0.30))
    band = _math(nt, "MULTIPLY", _range(nt, hg, _math(nt, "SUBTRACT", band_top, 0.12), _math(nt, "ADD", band_top, 0.10), 1.0, 0.0, smooth=True), side)
    tongue_n = _range(nt, _noise(nt, _scaled(nt, wp, (2.8, 2.8, 0.30), (4.0, 1.0, 3.0)), 1.0, 3.0), 0.48, 0.66)
    tongue = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", tongue_n, _range(nt, hg, _math(nt, "ADD", band_top, 0.05),
                                                                         _math(nt, "ADD", band_top, 0.85), 1.0, 0.0, smooth=True)), side)
    damp = _math(nt, "MAXIMUM", band, _math(nt, "MULTIPLY", tongue, 0.75))
    damp_deep = _math(nt, "MULTIPLY", damp, _range(nt, hg, 1.0, 0.0, 0.50, 1.0, smooth=True))  # darkest at the ground
    tide = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", hg, band_top)), 0.0, 0.05, 1.0, 0.0, smooth=True), side)
    foot_patch = _range(nt, _noise(nt, _scaled(nt, wp, (1.1, 1.1, 0.8), (9.0, 1.0, 3.0)), 1.0, 3.0), 0.38, 0.58, 0.3, 1.0)
    color = _mix(nt, _math(nt, "MULTIPLY", rising, 0.75), color, DAMP_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", damp_deep, 0.75), color, BAND_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", tide, band), 0.30), color, (0.62, 0.64, 0.64), "MULTIPLY")
    color = _mix(nt, splash, color, SPLASH_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", splash, _math(nt, "MULTIPLY", rising, 0.5)), _math(nt, "MULTIPLY", foot_patch, 0.8)),
                 color, FOOT_TINT, "MULTIPLY")
    plinth_damp = _math(nt, "MULTIPLY", plinth, _range(nt, _noise(nt, _scaled(nt, wp, (1.4, 1.4, 1.0), (1.0, 4.0, 7.0)), 1.0, 4.0), 0.3, 0.6, 0.4, 1.0))
    color = _mix(nt, plinth_damp, color, PLINTH_TINT, "MULTIPLY")
    # mud thrown up from the ground: specks and short upward flicks, densest at the foot, mud packed into the joints
    specks = _range(nt, _noise(nt, pos, 24.0, 1.0), 0.56, 0.64)
    flicks = _range(nt, _noise(nt, _scaled(nt, pos, (20.0, 20.0, 5.0)), 1.0, 1.0), 0.58, 0.68)
    spatter_zone = _math(nt, "MULTIPLY", _range(nt, hg_r, 0.85, 0.02, 0.0, 1.0, smooth=True), side)
    spatter = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", specks, _math(nt, "MULTIPLY", flicks, 0.8)), spatter_zone)
    color = _mix(nt, _math(nt, "MULTIPLY", spatter, 0.85), color, MUD_SPLASH)
    mud_joint = _math(nt, "MULTIPLY", joint, _range(nt, hg_r, 1.1, 0.1, 0.0, 1.0, smooth=True))
    color = _mix(nt, _math(nt, "MULTIPLY", mud_joint, _math(nt, "MULTIPLY", side, 0.8)), color, MUD)
    packed = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ADD", hg, _math(nt, "MULTIPLY", ragged, 0.3)), 0.05, 0.22, 1.0, 0.0, smooth=True), side)
    color = _mix(nt, _math(nt, "MULTIPLY", packed, 0.8), color, _mix(nt, 1.0, MUD_SPLASH, (0.85,) * 3, "MULTIPLY"))

    # ---- growth: algae on faces turned away from the moon, green-black joints, moss ----
    # tops hold water and moss where they meet a parapet or a step: within 35 cm of the slab edge
    edge_dist = _math(nt, "MINIMUM", _math(nt, "SUBTRACT", _half_extent(nt, x, gx), _math(nt, "ABSOLUTE", x)),
                      _math(nt, "SUBTRACT", _half_extent(nt, y, gy), _math(nt, "ABSOLUTE", y)))
    corner_zone = _math(nt, "MULTIPLY", _range(nt, edge_dist, 0.05, 0.40, 1.0, 0.0, smooth=True), _math(nt, "SUBTRACT", 1.0, small))
    algae_sv = _scaled(nt, wp, (0.7, 0.7, 0.45), (3.0, 9.0, 2.0))
    algae = _math(nt, "MULTIPLY", _range(nt, _noise(nt, algae_sv, 1.0, 4.0), 0.40, 0.58, 0.0, 1.0, smooth=True),
                  _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", shade, side), _range(nt, hg, 7.0, 0.5, 0.2, 1.0)))
    streak_algae = _math(nt, "MULTIPLY", _math(nt, "MINIMUM", runs, 1.0),
                         _range(nt, _noise(nt, _scaled(nt, wp, (1.3, 1.3, 0.5), (7.0, 2.0, 5.0)), 1.0, 3.0), 0.38, 0.60, 0.25, 1.0))
    color = _mix(nt, _math(nt, "MULTIPLY", algae, 0.9), color, ALGAE_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", streak_algae, 0.6), color, ALGAE_TINT, "MULTIPLY")
    cover_sv = _noise(nt, pos, 2.2, 5.0, rough=0.6)
    mpatch = _range(nt, cover_sv, 0.40, 0.60)
    fuzz = _range(nt, _noise(nt, pos, 16.0, 3.0), 0.30, 0.70)
    in_joint = _math(nt, "MAXIMUM", joint, _math(nt, "MULTIPLY", rim, 0.6))
    cover = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", splash, _math(nt, "MULTIPLY_ADD", shade, 0.6, 0.55)),
                                                            _math(nt, "MULTIPLY", plinth, 0.7)),
                                        _math(nt, "MULTIPLY", algae, 0.4)),
                  mpatch)
    cover = _math(nt, "MAXIMUM", cover, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", top, corner_zone), _range(nt, cover_sv, 0.30, 0.50)))
    moss = _math(nt, "MULTIPLY", cover, _math(nt, "MULTIPLY_ADD", in_joint, 0.7, _math(nt, "MULTIPLY", fuzz, 0.5)), clamp=True)
    moss = _range(nt, moss, 0.05, 0.45, 0.0, 1.0, smooth=True)
    moss_col = _mix(nt, _range(nt, _noise(nt, pos, 7.0, 2.0), 0.3, 0.7), MOSS, MOSS_DRY)
    # green-black algae fills the joints and the arrises low on the wall and under every run
    low_zone = _math(nt, "MULTIPLY", _range(nt, hg, 2.0, 0.15, 0.0, 1.0, smooth=True),
                     _range(nt, _noise(nt, _scaled(nt, wp, (1.3, 1.3, 1.0), (6.0, 2.0, 8.0)), 1.0, 3.0), 0.34, 0.58, 0.15, 1.0))
    joint_zone = _math(nt, "MAXIMUM", low_zone, _math(nt, "MULTIPLY", _math(nt, "MINIMUM", runs, 1.0), 0.9))
    joint_zone = _math(nt, "MULTIPLY", joint_zone, _math(nt, "MULTIPLY", side, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", pm, 0.8))))
    joint_algae = _range(nt, _math(nt, "MULTIPLY", in_joint, joint_zone), 0.12, 0.60, 0.0, 1.0, smooth=True)
    color = _mix(nt, _math(nt, "MULTIPLY", joint_algae, 0.9), color, ALGAE_BLACK)
    moss = _math(nt, "MAXIMUM", moss, _math(nt, "MULTIPLY", joint_algae, _range(nt, fuzz, 0.40, 0.70, 0.0, 0.7)))
    color = _mix(nt, moss, color, moss_col)

    # ---- wetness: rain-facing and high stone is darker, tops darkest, small stones wetter ----
    wet_n = _noise(nt, _scaled(nt, wp, (0.35, 0.35, 0.5), (4.0, 2.0, 0.0)), 1.0, 3.0)
    wet = _math(nt, "MULTIPLY", _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", windward, 0.7, 0.10), _math(nt, "MULTIPLY", runs, 0.6)),
                _range(nt, wet_n, 0.25, 0.60, 0.7, 1.0))
    wet = _math(nt, "MAXIMUM", wet, _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", splash, _math(nt, "MULTIPLY", damp, 0.8)), _math(nt, "MULTIPLY", small, 0.4)), clamp=True)
    color = _mix(nt, _math(nt, "MULTIPLY", wet, side), color, WET_TINT, "MULTIPLY")
    color = _mix(nt, _math(nt, "MULTIPLY", small, wall_only), color, SMALL_TINT, "MULTIPLY")
    top_wet = _range(nt, _noise(nt, pos, 0.9, 3.0), 0.25, 0.50, 0.6, 1.0, smooth=True)  # some flags have dried a little
    color = _mix(nt, _math(nt, "MULTIPLY", topup, top_wet), color, TOP_TINT, "MULTIPLY")
    # puddles stand in the low middle of slabs where the wet patch is deep enough
    pud_sv = _scaled(nt, wp, (1.2, 1.2, 1.2), (5.0, 1.0, 4.0))
    puddle = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _range(nt, _noise(nt, pud_sv, 1.0, 3.0), 0.46, 0.58, 0.0, 1.0, smooth=True),
                                         _range(nt, f_worn, 0.5, 0.9, 0.0, 1.0, smooth=True)), _math(nt, "MULTIPLY", up, plain))
    color = _mix(nt, _math(nt, "MULTIPLY", puddle, 0.35), color, (0.8, 0.86, 0.95), "MULTIPLY")
    color = _mix(nt, 1.0, color, (ALBEDO,) * 3, "MULTIPLY")
    nt.links.new(color, bsdf.inputs["Base Color"])

    # ---- surface: glossy where wet, rough in dry joints, moss and broken faces ----
    # stones differ in how much water they hold: smoother ones shine, rougher ones stay matt
    sheen = _math(nt, "MULTIPLY_ADD", wear, 0.6, 0.7)
    gloss = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", wet, 0.8), sheen), _math(nt, "MULTIPLY", topup, top_wet))
    rough = _range(nt, gloss, 0.0, 1.0, 0.78, 0.36)
    rough = _lerp(nt, topup, rough, _range(nt, top_wet, 0.6, 1.0, 0.40, 0.14))
    rough = _lerp(nt, joint, rough, 0.85)
    rough = _lerp(nt, gone, rough, 1.0)
    rough = _lerp(nt, moss, rough, 0.9)
    rough = _lerp(nt, puddle, rough, 0.06)
    rough = _lerp(nt, hole, rough, 1.0)
    nt.links.new(rough, bsdf.inputs["Roughness"])
    # a thin water film reflects the sky at grazing angles; it is stronger on tops and where rain runs
    nt.links.new(_lerp(nt, topup, 0.22, 0.55), bsdf.inputs["Specular IOR Level"])
    film = _lerp(nt, topup, _math(nt, "MULTIPLY_ADD", gloss, 0.30, 0.08), _math(nt, "MULTIPLY_ADD", top_wet, 0.4, 0.2))
    film = _math(nt, "MULTIPLY", film, _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", moss, joint), _math(nt, "MAXIMUM", hole, _math(nt, "MULTIPLY", plinth, 0.6)))))
    nt.links.new(film, bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.12

    # ---- relief: domed blocks, tilted faces, dished flags, recessed joints, fuzzy moss, grain ----
    grain_h = _noise(nt, pos, 17.0, 5.0, rough=0.62)
    grain_k = _math(nt, "MULTIPLY_ADD", wear2, 0.55, 0.25)  # faces are smooth or pitted
    rustic = _math(nt, "MULTIPLY", _noise(nt, pos, 6.0, 3.0), plinth)  # coarse, rusticated face
    dome_k = _math(nt, "MULTIPLY_ADD", wear2, 1.0, 0.35)  # crisp stones are flat, worn ones are pillowed
    form = _math(nt, "MULTIPLY", _lerp(nt, top, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", pat["dome"], 0.5), dome_k),
                                       _math(nt, "MULTIPLY", pat["dome"], 0.35)), plain)
    # every stone leans a little differently, so each catches the light in its own way
    tilt = _math(nt, "MULTIPLY", _math(nt, "ADD", _math(nt, "MULTIPLY", pat["tilt_u"], _math(nt, "SUBTRACT", pat["lx"], 0.5)),
                                       _math(nt, "MULTIPLY", pat["tilt_v"], _math(nt, "SUBTRACT", pat["vfrac"], 0.5))),
                 _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, joint), _math(nt, "MULTIPLY", walls, 2.0)))
    height = _math(nt, "ADD", _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", grain_h, grain_k, _math(nt, "ADD", form, _math(nt, "MULTIPLY", rustic, 0.4))), tilt),
                   _math(nt, "MULTIPLY", moss, 0.35))
    # recessed joints; eroded ones are much deeper
    depth = _math(nt, "MULTIPLY", joint, _math(nt, "MULTIPLY_ADD", pat["erode"], 0.7, 0.45))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, depth))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", puddle, 0.8)))  # still water is flat
    height = _math(nt, "SUBTRACT", height, _math(nt, "ADD", _math(nt, "MULTIPLY", gone, 1.4),
                                                  _math(nt, "ADD", _math(nt, "MULTIPLY", spall, 0.9),
                                                        _math(nt, "ADD", _math(nt, "MULTIPLY", crack, 0.5),
                                                              _math(nt, "ADD", _math(nt, "MULTIPLY", corner, 1.1),
                                                                    _math(nt, "MULTIPLY", hole, 1.6))))))  # missing and broken stone sits low
    bump = _node(nt, "ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.03})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
