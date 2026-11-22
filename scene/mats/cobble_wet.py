"""Wet cobbles: rounded stones with mud joints and large glossy puddles.

Stones are Voronoi cells of about 0.18 m. A low-frequency noise decides where
the ground is wet; its edge is jittered per stone so puddles follow stone
outlines. Dry stones sit at roughness 0.6, puddles at about 0.07.
Object coordinates are meters because kit.py keeps object scale at 1.
"""

CELLS_PER_M = 4.2  # stone size is about 1 / this
PUDDLE_SCALE = 0.26  # puddle blobs are about 1 / this meters across
PUDDLE_LEVEL = 0.545  # noise value where puddles begin; raise for fewer puddles

JOINT_MUD = (0.016, 0.013, 0.010)
STONE_COLORS = [  # ramp over the per-stone random value
    (0.20, (0.058, 0.050, 0.041)),  # dark brown-grey
    (0.40, (0.100, 0.088, 0.072)),  # warm brown-grey
    (0.58, (0.138, 0.122, 0.100)),  # light warm grey
    (0.74, (0.098, 0.102, 0.112)),  # bluish grey
    (0.84, (0.080, 0.085, 0.096)),
]
DAMP_TINT = (0.80, 0.80, 0.85)
PUDDLE_TINT = (0.46, 0.54, 0.72)
ROUGH_DRY, ROUGH_WET = 0.62, 0.12
# Floor points where the camera sees the wall torches mirrored (torch x, y minus
# height / tan(camera elevation) along the view direction). Puddles are pulled
# toward them so the torchlight shows up as glossy streaks.
TORCH_MIRRORS = [(-4.6, 0.1), (1.9, 0.1)]
MIRROR_RADIUS = 2.0
MIRROR_PULL = 0.22
# Puddles also pick up a faint sky glow because
# the dark world alone leaves them reading as holes. Set SKY_SHEEN to 0 to turn it off.
SKY_SHEEN = 0.11
SKY_COLOR = (0.30, 0.42, 0.62)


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


def _range(nt, value, lo, hi, to_lo=0.0, to_hi=1.0, smooth=False, name=None):
    n = _node(nt, "ShaderNodeMapRange",
              {"Value": value, "From Min": lo, "From Max": hi, "To Min": to_lo, "To Max": to_hi},
              interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
    if name:
        n.name = name
    return n.outputs["Result"]


def _mix(nt, fac, a, b, blend="MIX"):
    n = _node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[6], a)
    _link(nt, n.inputs[7], b)
    return n.outputs[2]


def _noise(nt, vec, scale, detail=2.0, dims="3D", rough=0.5, distortion=0.0):
    n = _node(nt, "ShaderNodeTexNoise",
              {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": distortion},
              noise_dimensions=dims)
    return n.outputs["Fac"]


def build(mat, nt, bsdf):
    pos = _node(nt, "ShaderNodeTexCoord").outputs["Object"]

    # ---- stones: one Voronoi for the joints, one for a random value per stone ----
    edge = _node(nt, "ShaderNodeTexVoronoi", {"Vector": pos, "Scale": CELLS_PER_M, "Randomness": 0.85},
                 voronoi_dimensions="2D", feature="DISTANCE_TO_EDGE").outputs["Distance"]
    cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": pos, "Scale": CELLS_PER_M, "Randomness": 0.85},
                 voronoi_dimensions="2D", feature="F1").outputs["Color"]

    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": cell})
    ramp.color_ramp.elements[0].position = STONE_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*STONE_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = STONE_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*STONE_COLORS[-1][1], 1)
    for p, c in STONE_COLORS[1:-1]:
        ramp.color_ramp.elements.new(p).color = (*c, 1)

    # ---- wet ground: blobs, jittered per stone, pulled toward the torch mirrors ----
    blobs = _noise(nt, pos, PUDDLE_SCALE, 3.0, "2D", rough=0.5, distortion=0.15)
    wetness = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", cell, 0.5), 0.05, blobs)
    for x, y in TORCH_MIRRORS:
        dist = _node(nt, "ShaderNodeVectorMath", {0: pos, 1: (x, y, 0.0)}, operation="DISTANCE").outputs["Value"]
        pull = _range(nt, dist, 0.0, MIRROR_RADIUS, 1.0, 0.0, smooth=True)
        wetness = _math(nt, "MULTIPLY_ADD", pull, MIRROR_PULL, wetness)
    puddle = _range(nt, wetness, PUDDLE_LEVEL - 0.03, PUDDLE_LEVEL + 0.03, smooth=True, name="PUDDLE_MASK")
    damp = _range(nt, wetness, PUDDLE_LEVEL - 0.20, PUDDLE_LEVEL, smooth=True)

    # ---- color: stones, mud joints (shallower under water), damp and puddle tint ----
    grain = _range(nt, _noise(nt, pos, 38.0, 3.0, "2D"), 0.25, 0.75, 0.75, 1.2)
    stone = _mix(nt, 1.0, ramp.outputs["Color"], grain, "MULTIPLY")
    joint = _math(nt, "MULTIPLY", _range(nt, edge, 0.07, 0.14, 1.0, 0.0, smooth=True),
                  _range(nt, puddle, 0.0, 1.0, 1.0, 0.55))  # 1 in the mud between stones
    color = _mix(nt, joint, stone, JOINT_MUD)
    color = _mix(nt, damp, color, DAMP_TINT, "MULTIPLY")
    color = _mix(nt, puddle, color, PUDDLE_TINT, "MULTIPLY")
    nt.links.new(color, bsdf.inputs["Base Color"])
    nt.links.new(_range(nt, puddle, 0.0, 1.0, ROUGH_DRY, ROUGH_WET), bsdf.inputs["Roughness"])
    # water film over the stone: sharp reflections in puddles
    nt.links.new(_math(nt, "MULTIPLY", puddle, 0.4), bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.12

    # ---- relief: each stone is a low dome; water fills it flat ----
    dome = _range(nt, edge, 0.05, 0.32, smooth=True)
    height = _math(nt, "MULTIPLY_ADD", _noise(nt, pos, 60.0, 2.0, "2D"), 0.15, dome)
    # ripples narrow along y (the view direction) smear puddle glints into streaks
    ripple = _noise(nt, _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (3.0, 22.0, 1.0)}).outputs[0],
                    1.0, 1.0, "2D")
    height = _math(nt, "MULTIPLY_ADD", _math(nt, "MULTIPLY", ripple, puddle), 0.3, height)
    bump = _node(nt, "ShaderNodeBump", {
        "Height": height, "Distance": 0.03,
        "Strength": _range(nt, puddle, 0.0, 1.0, 1.0, 0.3)})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Coat Normal"])

    # ---- sky sheen: brighter on the crown of each stone, varying from stone to stone ----
    stone_gain = _range(nt, cell, 0.25, 0.75, 0.35, 1.0)
    sheen = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", puddle, stone_gain), _math(nt, "MULTIPLY_ADD", dome, 0.5, 0.5))
    bsdf.inputs["Emission Color"].default_value = (*SKY_COLOR, 1.0)
    nt.links.new(_math(nt, "MULTIPLY", sheen, SKY_SHEEN), bsdf.inputs["Emission Strength"])
