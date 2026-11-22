"""Dressed ashlar: irregular blocks in staggered courses, damp streaks, wet base.

Texture coordinates come from the face normal, so a wall face uses (along-wall,
height) and a horizontal face uses (x, y). Every wall, tower, merlon cap and
curb then shows blocks or flat paving instead of stripes. Object coordinates
are meters because kit.py keeps object scale at 1.
"""

COURSE = 0.31  # nominal course height in m (the warp below makes it 0.23-0.40)
BLOCK = 0.62  # nominal block length in m (the warp below makes it 0.40-0.90)
JOINT = 0.016  # mortar half-width in m; a joint is twice this

MORTAR = (0.028, 0.025, 0.022)
BLOCK_COLORS = [  # ramp over the per-block random value
    (0.0, (0.062, 0.060, 0.056)),  # dark grey
    (0.35, (0.108, 0.106, 0.099)),  # warm grey
    (0.62, (0.152, 0.148, 0.138)),  # light warm grey
    (0.80, (0.100, 0.108, 0.126)),  # cool blue-grey
    (1.0, (0.084, 0.092, 0.110)),
]
DAMP_TINT = (0.40, 0.42, 0.47)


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


def _combine(nt, x, y, z=0.0):
    n = _node(nt, "ShaderNodeCombineXYZ", {"X": x, "Y": y, "Z": z})
    return n.outputs[0]


def _noise(nt, vec, scale, detail=2.0, dims="3D", rough=0.5):
    n = _node(nt, "ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough},
              noise_dimensions=dims)
    _link(nt, n.inputs["W" if dims == "1D" else "Vector"], vec)
    return n.outputs["Fac"]


def build(mat, nt, bsdf):
    tc = _node(nt, "ShaderNodeTexCoord")
    pos = tc.outputs["Object"]

    # ---- coordinates picked by face normal ----
    ax, ay, az = _node(nt, "ShaderNodeSeparateXYZ", {"Vector": _node(
        nt, "ShaderNodeVectorMath", {0: tc.outputs["Normal"]}, operation="ABSOLUTE").outputs[0]}).outputs
    x, y, z = _node(nt, "ShaderNodeSeparateXYZ", {"Vector": pos}).outputs
    # along-wall: x on faces turned toward y or z, y on faces turned toward x
    u = _math(nt, "MULTIPLY_ADD", y, ax, _math(nt, "MULTIPLY", x, _math(nt, "ADD", ay, az)))
    # height: z on walls, y on horizontal faces
    v = _math(nt, "MULTIPLY_ADD", y, az, _math(nt, "MULTIPLY", z, _math(nt, "SUBTRACT", 1.0, az)))

    # ---- irregular courses and block lengths ----
    v_w = _math(nt, "MULTIPLY_ADD", _noise(nt, v, 3.0, 0.0, "1D"), 0.36, v)
    row = _math(nt, "FLOOR", _math(nt, "MULTIPLY", v_w, 1.0 / COURSE))
    row_rand = _node(nt, "ShaderNodeTexWhiteNoise", {"W": row}, noise_dimensions="1D").outputs["Value"]
    u_row = _math(nt, "MULTIPLY_ADD", row_rand, 0.20, u)
    shift = _noise(nt, _combine(nt, u_row, _math(nt, "MULTIPLY", row, 5.3)), 1.8, 0.0, "2D")
    u_w = _math(nt, "MULTIPLY_ADD", shift, 0.70, u_row)
    grid = _combine(nt, u_w, v_w)

    brick = _node(nt, "ShaderNodeTexBrick", {
        "Vector": grid, "Scale": 1.0, "Brick Width": BLOCK, "Row Height": COURSE,
        "Mortar Size": JOINT, "Mortar Smooth": 0.6,
        "Color1": (0, 0, 0, 1), "Color2": (1, 1, 1, 1), "Mortar": (0, 0, 0, 1),
    }, offset=0.5, offset_frequency=2)
    in_mortar = brick.outputs["Fac"]  # 1 in the joints, soft ramp at block edges
    block_rand = brick.outputs["Color"]  # grey value, one per block

    # ---- block color, per-block and within-block variation ----
    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": block_rand})
    ramp.color_ramp.elements[0].position = BLOCK_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*BLOCK_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = BLOCK_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*BLOCK_COLORS[-1][1], 1)
    for p, c in BLOCK_COLORS[1:-1]:
        e = ramp.color_ramp.elements.new(p)
        e.color = (*c, 1)
    mottle = _range(nt, _noise(nt, grid, 5.0, 4.0), 0.25, 0.75, 0.70, 1.20)
    stone = _mix(nt, 1.0, ramp.outputs["Color"], mottle, "MULTIPLY")
    color = _mix(nt, in_mortar, stone, MORTAR)

    # ---- damp: streaks running down, wet stone near the ground ----
    streak_vec = _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (7.0, 7.0, 0.8)}).outputs[0]
    streak = _range(nt, _noise(nt, streak_vec, 1.0, 3.0, rough=0.55), 0.50, 0.72, 0.0, 0.75, smooth=True)
    world_z = _node(nt, "ShaderNodeSeparateXYZ", {
        "Vector": _node(nt, "ShaderNodeNewGeometry").outputs["Position"]}).outputs["Z"]
    ground = _range(nt, world_z, -0.5, 2.6, 0.85, 0.0)
    damp = _math(nt, "MAXIMUM", streak, ground)
    nt.links.new(_mix(nt, _math(nt, "MULTIPLY", damp, 0.9), color, DAMP_TINT, "MULTIPLY"),
                 bsdf.inputs["Base Color"])
    nt.links.new(_range(nt, damp, 0.0, 1.0, 0.90, 0.55), bsdf.inputs["Roughness"])

    # ---- relief: recessed joints, worn block faces ----
    grain = _noise(nt, pos, 16.0, 4.0)
    height = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", grain, 0.8), in_mortar)
    bump = _node(nt, "ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.03})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
