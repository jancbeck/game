"""Wet cobbles: small worn setts, olive mud in the joints and in patches, a few puddles.

Stones are warped Voronoi cells of about 0.13 m. Each stone has its own height
and tilt, so wet stones glint one by one. Mud fills the joints and spreads in
patches. A low-frequency noise decides where water stands: it pools in the low
stones first, so stone crowns stay dry at a puddle's edge.

Puddles are flat water with rain rings and ripples stretched along the camera's
view direction on the ground. Ripples narrow along the view direction break a
reflected light into a long streak, which reads as the vertical torch
reflections of a wet night street. The reflections themselves are raytraced.

The whole floor is damp: dark, satin stones. Standing water is limited to a
few irregular puddles, a rill that runs to the drain grate, the fire
reflection spots and the cart ruts that lead from the gate.

Silt collects along the wall bases (distance to the block footprints in
plan.json) and in a shallow dip around the drain grate, where water pools.

Object coordinates are meters because kit.py keeps object scale at 1.
"""

import json
import math
from pathlib import Path

STONES_PER_M = 9.5  # stone size is about 1 / this
STONE_RANDOMNESS = 0.6  # 1 gives spiky cells, lower gives rounder, more even stones
STONE_WARP = 0.045  # meters of domain warp: makes the outlines irregular
JOINT_HALF = 0.06  # mud half-width between stones, in stone-cell units
PUDDLE_SCALE = 0.20  # puddle blobs are about 1 / this meters across
PUDDLE_LEVEL = 0.63  # noise value where water begins; raise for fewer puddles
DAMP_BASE = 0.85  # how wet the floor is away from puddles: 1 is fully damp, 0 dry
MUD_PATCH_SCALE = 0.33  # mud patches are about 1 / this meters across
MUD_PATCH_LEVEL = 0.56  # raise for fewer patches
CAMERA_YAW_DEG = 11.0  # ground direction the camera looks along, from north toward east
STONE_RELIEF = 0.014  # meters from joint to crown
STONE_TILT = 0.12  # how much each stone slants; more reads as gravel
RIPPLE_FREQ = (1.3, 9.0)  # ripple noise per meter across and along the view direction
RIPPLE_TILT = 0.016  # meters of height of the stretched ripples
RING_LAYERS = [(1.15, (0.0, 0.0), 0.28), (0.8, (13.7, 7.3), 0.22)]  # rain rings: (cells per m, offset, share of cells with a ring)
RING_TILT = 0.010  # meters of height of the rings

FIRE_HEIGHT = 1.0  # flame height of standing fires, meters; sets where their reflection falls
MIRROR_RADIUS, MIRROR_WETNESS = 1.3, 0.38  # puddle seeded where the camera sees a fire's reflection
RILL_FROM = (-5.2, -4.4)  # where the drain rill starts; it runs to the grate
RILL_WIDTH = 0.13  # meters of half-width of the rill
RUT_GAUGE, RUT_WIDTH = 1.3, 0.17  # cart ruts from the gate to the cart: wheel distance, rut half-width, meters
TRAIL_HALF = 0.55  # half-width of the trampled paths from the gate to the forge and to the gallows, meters
TRAIL_END_OFFSETS = {"brazier": (0.0, 0.0), "gallows": (-1.8, 0.2)}  # where a path ends, relative to the prop
BEND_SCALE, BEND_AMOUNT = 0.4, 0.7  # low-frequency warp (noise per meter, meters) that bends ruts, rill, paths and pools
STRAW_PER_M = 26.0  # straw flecks: cells per meter
STRAW_COLOR = (0.20, 0.165, 0.075)

APRON_FULL, APRON_FADE = 0.25, 0.85  # silt apron along wall bases: solid to here, gone by there, in meters
APRON_WOBBLE = 0.22  # meters the apron edge wanders
APRON_DRYING = 0.22  # water level lowered at the wall base, so silt shows instead of puddles
DIP_RADIUS = 1.5  # meters from the grate rim over which the floor sags toward it
DIP_DEPTH = 3.0  # stone height units of sag at the rim; the bump distance turns it into centimeters
DIP_WETNESS = 0.22  # extra water level at the rim, so puddles collect around the grate
SILT_RING = (0.06, 0.6)  # darker silt from this to that many meters outside the grate rim

STONE_COLORS = [  # ramp over the per-stone random value; grey-brown and olive, warmth comes from the fires
    (0.00, (0.052, 0.049, 0.040)),  # dark brown-grey
    (0.30, (0.088, 0.086, 0.066)),  # olive grey-brown
    (0.55, (0.118, 0.116, 0.098)),  # light worn grey
    (0.78, (0.100, 0.100, 0.092)),  # neutral grey
    (1.00, (0.070, 0.071, 0.072)),  # dark grey
]
MUD_DARK = (0.034, 0.031, 0.020)
MUD_LIGHT = (0.066, 0.062, 0.038)
DAMP_TINT = (0.72, 0.70, 0.62)
PUDDLE_TINT = (0.50, 0.50, 0.44)  # submerged stone and mud seen through the water
WATER_COLOR = (0.085, 0.082, 0.068)  # silt suspended in the puddle, lit by the sky
TURBIDITY = 0.55  # how much of a puddle's color is silt rather than the stones below
ROUGH_DRY, ROUGH_CROWN, ROUGH_JOINT, ROUGH_WET = 0.72, 0.6, 0.3, 0.045  # dry stone, damp crowns, damp joints, water
DAMP_SPECULAR = 0.55  # Specular IOR Level of damp stone: a satin sheen
PUDDLE_SPECULAR = 1.0  # Specular IOR Level in puddles (0.5 is the neutral default)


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


def _vec(nt, op, a, b=None, c=None):
    n = _node(nt, "ShaderNodeVectorMath", operation=op)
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


def _mix_vec(nt, fac, a, b):
    n = _node(nt, "ShaderNodeMix", data_type="VECTOR")
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[4], a)
    _link(nt, n.inputs[5], b)
    return n.outputs[1]


def _noise(nt, vec, scale, detail=2.0, dims="3D", rough=0.5, distortion=0.0):
    n = _node(nt, "ShaderNodeTexNoise",
              {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": distortion},
              noise_dimensions=dims)
    return n.outputs["Fac"]


def _xyz(nt, vec):
    n = _node(nt, "ShaderNodeSeparateXYZ", {"Vector": vec})
    return n.outputs["X"], n.outputs["Y"], n.outputs["Z"]


def _stones(nt, pos):
    """Warped Voronoi stones: joint distance, per-stone random value and height, tilt."""
    wobble = _node(nt, "ShaderNodeTexNoise", {"Vector": pos, "Scale": 7.0, "Detail": 2.0, "Roughness": 0.5},
                   noise_dimensions="3D").outputs["Color"]
    warped = _vec(nt, "MULTIPLY_ADD", _vec(nt, "SUBTRACT", wobble, (0.5, 0.5, 0.5)),
                  (STONE_WARP * 2, STONE_WARP * 2, 0.0), pos)
    args = {"Vector": warped, "Scale": STONES_PER_M, "Randomness": STONE_RANDOMNESS}
    edge = _node(nt, "ShaderNodeTexVoronoi", args, voronoi_dimensions="2D",
                 feature="DISTANCE_TO_EDGE").outputs["Distance"]
    cell = _node(nt, "ShaderNodeTexVoronoi", args, voronoi_dimensions="2D", feature="F1")
    rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": cell.outputs["Color"]})
    value, tilt_x, tilt_y = rnd.outputs["Red"], rnd.outputs["Green"], rnd.outputs["Blue"]

    # offset from the stone center in cell units; tilt makes each stone a slanted plane
    scaled = _node(nt, "ShaderNodeVectorMath", {0: warped, 3: STONES_PER_M}, operation="SCALE").outputs[0]
    lx, ly, _ = _xyz(nt, _vec(nt, "SUBTRACT", scaled, cell.outputs["Position"]))
    tilt = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tilt_x, 0.5), lx),
                 _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tilt_y, 0.5), ly))
    return edge, value, tilt, warped


def water_ripples(nt, pos):
    """Height (0.03 m bump distance) of a puddle surface; also used by mud.py.

    Ripples are long across the camera's ground direction and short along it,
    so a reflected light smears into a streak that runs up the image. Rain
    rings come from two sparse Voronoi layers, each ring with its own size and wavelength.
    """
    yaw = _node(nt, "ShaderNodeVectorRotate", {"Vector": pos, "Angle": math.radians(CAMERA_YAW_DEG)},
                rotation_type="Z_AXIS").outputs[0]  # +y of the result is the camera's ground direction
    streak = _noise(nt, _vec(nt, "MULTIPLY", yaw, (*RIPPLE_FREQ, 1.0)), 1.0, 2.0, "2D", rough=0.6)
    rings = 0.0
    for scale, offset, cover in RING_LAYERS:
        cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": _vec(nt, "ADD", pos, (*offset, 0.0)), "Scale": scale,
                                                   "Randomness": 1.0}, voronoi_dimensions="2D", feature="F1")
        rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": cell.outputs["Color"]})
        r = cell.outputs["Distance"]  # 0 at the center, about 0.5 at the cell edge
        on = _range(nt, rnd.outputs["Red"], 1.0 - cover - 0.03, 1.0 - cover)
        radius = _math(nt, "MULTIPLY_ADD", rnd.outputs["Green"], 0.22, 0.18)  # each ring has its own size
        waves = _math(nt, "MULTIPLY_ADD", rnd.outputs["Blue"], 3.0, 4.0)  # and its own wavelength
        wave = _math(nt, "SINE", _math(nt, "MULTIPLY", r, _math(nt, "MULTIPLY", waves, 2 * math.pi)))
        fade = _range(nt, r, 0.04, radius, 1.0, 0.0, smooth=True)
        rings = _math(nt, "ADD", rings, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", wave, fade), on))
    return _math(nt, "ADD", _math(nt, "MULTIPLY", streak, RIPPLE_TILT / 0.03),
                 _math(nt, "MULTIPLY", rings, RING_TILT / 0.03))


def _plan():
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "plan.json").read_text())
    except (OSError, ValueError):
        return {}


def _wall_rects(plan):
    """(cx, cy, half width, half depth, rotation in radians) of every wall block, as build_block lays them out."""
    out = []
    for b in plan.get("blocks", {}).values():
        if not isinstance(b, dict):
            continue
        if "from" in b:
            ax, ay = b["from"]
            bx, by = b["to"]
            out.append(((ax + bx) / 2, (ay + by) / 2, (math.hypot(bx - ax, by - ay) + b["t"] * 0.5) / 2, b["t"] / 2,
                        math.atan2(by - ay, bx - ax)))
        elif "center" in b:
            out.append((*b["center"], b["size"][0] / 2, b["size"][1] / 2, math.radians(b.get("rot_z", 0))))
    return out


def _rect_distance(nt, x, y, rect):
    """Meters from (x, y) to a rotated rectangle (0 inside)."""
    cx, cy, hx, hy, rot = rect
    px, py = _math(nt, "SUBTRACT", x, cx), _math(nt, "SUBTRACT", y, cy)
    c, s = math.cos(rot), math.sin(rot)
    lx = _math(nt, "MULTIPLY_ADD", px, c, _math(nt, "MULTIPLY", py, s))
    ly = _math(nt, "MULTIPLY_ADD", px, -s, _math(nt, "MULTIPLY", py, c))
    qx = _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", lx), hx), 0.0)
    qy = _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", ly), hy), 0.0)
    return _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", qx, qx), _math(nt, "MULTIPLY", qy, qy)))


def _segment_distance(nt, x, y, a, b):
    """Meters from (x, y) to the segment a-b."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    t = _math(nt, "DIVIDE", _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", x, a[0]), abx),
                                   _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", y, a[1]), aby)), abx * abx + aby * aby)
    t = _math(nt, "MINIMUM", _math(nt, "MAXIMUM", t, 0.0), 1.0)
    dx = _math(nt, "SUBTRACT", x, _math(nt, "MULTIPLY_ADD", t, abx, a[0]))
    dy = _math(nt, "SUBTRACT", y, _math(nt, "MULTIPLY_ADD", t, aby, a[1]))
    return _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx), _math(nt, "MULTIPLY", dy, dy)))


def _fire_mirrors(plan):
    """Floor points where the camera sees standing fires and wall torches mirrored in water."""
    yaw = math.radians(CAMERA_YAW_DEG)
    toward_camera = (-math.sin(yaw), -math.cos(yaw))
    reach = 1.0 / math.tan(math.radians(38.0))  # ground distance per meter of height at the camera's elevation
    out = []
    for key, p in plan.get("props", {}).items():
        if key.split("#")[0] == "brazier":
            out.append((p["pos"][0], p["pos"][1], FIRE_HEIGHT))
    for key, m in plan.get("mounted", {}).items():
        if key.split("#")[0] == "torch_sconce":
            out.append((m["pos"][0], m["pos"][1], m["pos"][2]))
    return [(x + toward_camera[0] * h * reach, y + toward_camera[1] * h * reach) for x, y, h in out]


def _nearest(nt, x, y, rects):
    """Distance to the closest of several rectangles."""
    out = None
    for r in rects:
        d = _rect_distance(nt, x, y, r)
        out = d if out is None else _math(nt, "MINIMUM", out, d)
    return out


def build(mat, nt, bsdf):
    pos = _node(nt, "ShaderNodeTexCoord").outputs["Object"]
    edge, stone_value, tilt, warped = _stones(nt, pos)
    x, y, _ = _xyz(nt, pos)
    plan = _plan()
    bend = _node(nt, "ShaderNodeTexNoise", {"Vector": pos, "Scale": BEND_SCALE, "Detail": 2.0, "Roughness": 0.5},
                 noise_dimensions="3D").outputs["Color"]
    bent = _vec(nt, "MULTIPLY_ADD", _vec(nt, "SUBTRACT", bend, (0.5, 0.5, 0.5)), (BEND_AMOUNT * 2, BEND_AMOUNT * 2, 0.0), pos)
    bx, by, _ = _xyz(nt, bent)  # position pushed around, so straight lines become wandering ones

    # ---- wall bases: a wandering band of silt along every block footprint ----
    walls = _wall_rects(plan)
    wander = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, pos, 1.6, 3.0, "2D"), 0.5), APRON_WOBBLE * 2)
    apron = 0.0
    if walls:
        apron = _range(nt, _math(nt, "ADD", _nearest(nt, x, y, walls), wander), APRON_FULL, APRON_FADE, 1.0, 0.0, smooth=True)

    # ---- drain grate: the floor dips toward it and silt rings the rim ----
    dip, silt_ring = 0.0, 0.0
    grate = plan.get("props", {}).get("grate")
    if grate:
        half = 0.62 * grate.get("scale", 1.0)
        rim = _rect_distance(nt, bx, by, (*grate["pos"], half, half, math.radians(grate.get("rot_z", 0))))
        dip = _range(nt, rim, 0.0, DIP_RADIUS, 1.0, 0.0, smooth=True)
        silt_ring = _math(nt, "MULTIPLY", _range(nt, rim, SILT_RING[0], SILT_RING[0] + 0.15, smooth=True),
                          _range(nt, _math(nt, "ADD", rim, wander), SILT_RING[1] - 0.3, SILT_RING[1], 1.0, 0.0, smooth=True))

    # ---- cart ruts from the gate to the cart, the drain rill, and trampled paths ----
    ruts, rill, trails = 0.0, 0.0, 0.0
    props = plan.get("props", {})
    gate, cart = props.get("gate_door"), props.get("cart")
    if gate and cart:
        a = (gate["pos"][0], gate["pos"][1] - 0.4)
        b = (cart["pos"][0], cart["pos"][1] + 1.0)
        norm = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, ny = -(b[1] - a[1]) / norm * RUT_GAUGE / 2, (b[0] - a[0]) / norm * RUT_GAUGE / 2
        d = _math(nt, "MINIMUM",
                  _segment_distance(nt, bx, by, (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny)),
                  _segment_distance(nt, bx, by, (a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny)))
        broken = _math(nt, "MULTIPLY", _range(nt, _noise(nt, pos, 1.7, 3.0, "2D"), 0.36, 0.52),
                       _range(nt, _noise(nt, pos, 0.5, 2.0, "2D"), 0.3, 0.5))  # ruts fade in and out at two scales
        ruts = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ADD", d, _math(nt, "MULTIPLY", wander, 1.5)),
                                            RUT_WIDTH * 0.4, RUT_WIDTH * 1.6, 1.0, 0.0, smooth=True), broken)
    if grate:
        flow = _math(nt, "ADD", _segment_distance(nt, bx, by, RILL_FROM, grate["pos"]),
                     _math(nt, "MULTIPLY", wander, 0.7))
        rill = _math(nt, "MULTIPLY", _range(nt, flow, RILL_WIDTH * 0.6, RILL_WIDTH * 1.4, 1.0, 0.0, smooth=True),
                     _range(nt, _noise(nt, pos, 2.4, 2.0, "2D"), 0.25, 0.42))
    if gate:
        start = (gate["pos"][0], gate["pos"][1] - 1.0)
        for name, (ox, oy) in TRAIL_END_OFFSETS.items():
            end = props.get(name)
            if not end:
                continue
            d = _segment_distance(nt, bx, by, start, (end["pos"][0] + ox, end["pos"][1] + oy))
            trails = _math(nt, "MAXIMUM", trails, _range(nt, _math(nt, "ADD", d, wander), TRAIL_HALF * 0.5, TRAIL_HALF * 1.4,
                                                          1.0, 0.0, smooth=True))
        trails = _math(nt, "MULTIPLY", trails, _range(nt, _noise(nt, pos, 2.0, 3.0, "2D"), 0.18, 0.36))  # trodden in patches

    # ---- where it is wet or muddy: blobs, lowered stones go under first ----
    blobs = _noise(nt, pos, PUDDLE_SCALE, 4.0, "2D", rough=0.55, distortion=0.35)
    mid = _noise(nt, pos, 1.1, 3.0, "2D")
    wetness = _math(nt, "ADD", blobs, _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", mid, 0.5), 0.14,
                                              _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", stone_value, 0.5), 0.10)))
    wetness = _math(nt, "MULTIPLY_ADD", dip, DIP_WETNESS, wetness)
    wetness = _math(nt, "SUBTRACT", wetness, _math(nt, "MULTIPLY", apron, APRON_DRYING))  # washed-in silt stands higher
    wetness = _math(nt, "MULTIPLY_ADD", ruts, 0.10, wetness)
    for mx, my in _fire_mirrors(plan):
        dist = _node(nt, "ShaderNodeVectorMath", {0: bent, 1: (mx, my, 0.0)}, operation="DISTANCE").outputs["Value"]
        wetness = _math(nt, "ADD", wetness, _range(nt, dist, 0.0, MIRROR_RADIUS, MIRROR_WETNESS, 0.0, smooth=True))
    puddle = _math(nt, "MAXIMUM", _range(nt, wetness, PUDDLE_LEVEL - 0.025, PUDDLE_LEVEL + 0.025, smooth=True), rill)
    damp = _math(nt, "MAXIMUM", _range(nt, wetness, PUDDLE_LEVEL - 0.16, PUDDLE_LEVEL, smooth=True),
                 _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", apron, 0.8), DAMP_BASE))

    patch = _range(nt, _noise(nt, pos, MUD_PATCH_SCALE, 4.0, "2D", distortion=0.25),
                   MUD_PATCH_LEVEL - 0.06, MUD_PATCH_LEVEL + 0.06, smooth=True)
    smear = _range(nt, _noise(nt, pos, 14.0, 3.0, "2D"), 0.35, 0.6, smooth=True)

    # ---- mud: fills the joints, widens in patches, smears over stone tops ----
    joint = _range(nt, _math(nt, "SUBTRACT", edge, _math(nt, "MULTIPLY_ADD", trails, 0.12, _math(nt, "MULTIPLY", patch, 0.10))),
                   JOINT_HALF, JOINT_HALF + 0.07, 1.0, 0.0, smooth=True)
    mud = _math(nt, "MAXIMUM", joint, _math(nt, "MULTIPLY", patch, smear))
    silt = _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", apron, silt_ring), ruts)
    mud = _math(nt, "MAXIMUM", mud, _math(nt, "MULTIPLY", silt, _range(nt, _noise(nt, pos, 22.0, 3.0, "2D"), 0.25, 0.5, 0.75, 1.0)))
    mud = _math(nt, "MAXIMUM", mud, _math(nt, "MULTIPLY", trails, _range(nt, _noise(nt, pos, 17.0, 3.0, "2D"), 0.3, 0.55, 0.5, 1.0)))

    # ---- color ----
    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": stone_value})
    ramp.color_ramp.elements[0].position = STONE_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*STONE_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = STONE_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*STONE_COLORS[-1][1], 1)
    for p, c in STONE_COLORS[1:-1]:
        ramp.color_ramp.elements.new(p).color = (*c, 1)
    grain = _range(nt, _noise(nt, pos, 34.0, 3.0, "2D"), 0.25, 0.75, 0.7, 1.2)
    worn = _range(nt, edge, 0.12, 0.45, 0.80, 1.12, smooth=True)  # crowns are lighter, edges darker
    stone = _mix(nt, 1.0, _mix(nt, 1.0, ramp.outputs["Color"], grain, "MULTIPLY"), worn, "MULTIPLY")

    mud_tone = _node(nt, "ShaderNodeValToRGB", {"Fac": _noise(nt, pos, 9.0, 4.0, "2D")})
    mud_tone.color_ramp.elements[0].color = (*MUD_DARK, 1)
    mud_tone.color_ramp.elements[1].color = (*MUD_LIGHT, 1)
    straw_cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": _vec(nt, "MULTIPLY", pos, (1.0, 0.45, 1.0)), "Scale": STRAW_PER_M,
                                                    "Randomness": 1.0}, voronoi_dimensions="2D", feature="F1")
    straw_rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": straw_cell.outputs["Color"]}).outputs["Red"]
    straw = _math(nt, "MULTIPLY", _range(nt, straw_rnd, 0.84, 0.86),
                  _range(nt, straw_cell.outputs["Distance"], 0.14, 0.34, 1.0, 0.0, smooth=True))
    straw = _math(nt, "MULTIPLY", straw, _math(nt, "MULTIPLY_ADD", trails, 0.9, 0.05))  # sparse everywhere, dense on the paths
    silt_tone = _mix(nt, silt, mud_tone.outputs["Color"], (0.55, 0.55, 0.55), "MULTIPLY")  # silt is the darkest mud
    color = _mix(nt, mud, stone, silt_tone)
    color = _mix(nt, straw, color, STRAW_COLOR)
    color = _mix(nt, damp, color, DAMP_TINT, "MULTIPLY")
    submerged = _mix(nt, 1.0, color, PUDDLE_TINT, "MULTIPLY")
    color = _mix(nt, puddle, color, _mix(nt, TURBIDITY, submerged, WATER_COLOR))
    nt.links.new(color, bsdf.inputs["Base Color"])

    # ---- roughness and specular: dry stone, damp film, mirror water ----
    rough_dry = _range(nt, grain, 0.7, 1.2, ROUGH_DRY + 0.08, ROUGH_DRY - 0.12)
    crown_mask = _range(nt, edge, 0.05, 0.28, smooth=True)  # 1 on a stone's crown, 0 in the joint
    rough_stone = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", stone_value, 0.5), 0.2,
                        _range(nt, crown_mask, 0.0, 1.0, ROUGH_JOINT, ROUGH_CROWN))
    rough_damp = _range(nt, damp, 0.0, 1.0, rough_dry, rough_stone)
    rough = _range(nt, puddle, 0.0, 1.0, rough_damp, ROUGH_WET)
    nt.links.new(rough, bsdf.inputs["Roughness"])
    nt.links.new(_range(nt, puddle, 0.0, 1.0, _range(nt, damp, 0.0, 1.0, 0.5, DAMP_SPECULAR), PUDDLE_SPECULAR),
                 bsdf.inputs["Specular IOR Level"])

    # ---- relief of the stones: pillow crowns, per-stone height and tilt ----
    crown = _math(nt, "POWER", _range(nt, edge, 0.0, 0.30, smooth=True), 0.6)  # rounded shoulders
    stone_height = _math(nt, "MULTIPLY", crown, _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", stone_value, 0.25, 0.6),
                                                      _math(nt, "MULTIPLY", tilt, STONE_TILT)))
    stone_height = _math(nt, "MULTIPLY_ADD", _noise(nt, pos, 55.0, 2.0, "2D"), 0.08, stone_height)
    stone_height = _math(nt, "SUBTRACT", stone_height, _math(nt, "MULTIPLY", dip, DIP_DEPTH))
    stone_height = _math(nt, "SUBTRACT", stone_height, _math(nt, "MULTIPLY", ruts, 1.0))
    stone_normal = _node(nt, "ShaderNodeBump", {"Height": stone_height, "Distance": STONE_RELIEF, "Strength": 1.0}) \
        .outputs["Normal"]

    # ---- relief of the water: ripples and rain rings, flat water hides the stones ----
    water_normal = _node(nt, "ShaderNodeBump", {"Height": water_ripples(nt, pos), "Distance": 0.03,
                                                 "Strength": 1.0}).outputs["Normal"]

    normal = _mix_vec(nt, _range(nt, puddle, 0.2, 0.8, smooth=True), stone_normal, water_normal)
    nt.links.new(_vec(nt, "NORMALIZE", normal), bsdf.inputs["Normal"])
