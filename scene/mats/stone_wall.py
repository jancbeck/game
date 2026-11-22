"""Old castle masonry: irregular coursed rubble on walls, worn flagstones on tops.

Texture coordinates come from the object-space face normal. A wall face uses
(along-wall, height), a horizontal face uses (x, y), so one object shows
ashlar on its sides and flagstones on its top. Object coordinates are meters
because kit.py keeps object scale at 1.

Layers, bottom to top:
  1. block or flag pattern: joint mask, chipped rim, per-stone random, height
  2. cool grey stone color with per-stone and within-stone variation
  3. grime: vertical rain streaks and a dark band under the top edge
  4. damp: dark, glossy stone near the ground, patchy wet flags on tops
  5. moss: in joints and on block edges near the base, patches on tops
"""

COURSE = 0.27  # nominal course height in m (the warp makes it about 0.18-0.38)
BLOCK = 0.50  # nominal block length in m (the warp makes it about 0.25-0.85)
JOINT = 0.05  # width of the soft edge band around each block, in m
JOINT_CUT = (0.55, 0.82)  # edge value range that turns into dark mortar
EDGE_WOBBLE = (0.07, 0.05)  # high-frequency edge wobble (along, up) in m
FLAG = (0.95, 0.70)  # nominal flagstone size on tops, in m
GROUND_Z = (0.0, 1.1)  # wet and mossy base fades out between these world z
LOWER_WARD_Z = (-3.0, -1.4)  # same for faces that stand on the lower ward
STREAK_SCALE = (6.0, 0.55)  # rain streak noise frequency across and along

MORTAR = (0.018, 0.017, 0.016)
MUD = (0.030, 0.027, 0.019)  # dirt in flagstone joints
CHIP = (0.200, 0.205, 0.210)  # fresh broken stone along chipped edges
MOSS = (0.030, 0.046, 0.018)
MOSS_DRY = (0.060, 0.072, 0.034)
GRIME = (0.38, 0.40, 0.42)  # multiplier under streaks
DAMP = (0.46, 0.50, 0.55)  # multiplier on wet stone
BLOCK_COLORS = [  # ramp over the per-block random value
    (0.00, (0.040, 0.043, 0.050)),  # slate
    (0.25, (0.082, 0.086, 0.092)),  # mid grey
    (0.45, (0.130, 0.130, 0.130)),  # pale grey
    (0.62, (0.076, 0.082, 0.074)),  # olive grey
    (0.80, (0.098, 0.088, 0.078)),  # brown grey
    (1.00, (0.060, 0.068, 0.084)),  # blue grey
]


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


def _coursed_blocks(nt, u, v):
    """Wavy courses of varying height, staggered blocks of varying length."""
    # high-frequency wobble keeps block edges from being straight lines
    wob = _split(nt, _noise(nt, _combine(nt, u, v), 11.0, 2.0, color=True))
    u1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[0], 0.5), EDGE_WOBBLE[0], u)
    v1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[1], 0.5), EDGE_WOBBLE[1], v)
    # slow warp of the courses: thick and thin bands
    v_w = _math(nt, "MULTIPLY_ADD", _noise(nt, v, 2.6, 1.0, "1D"), 0.42, v1)
    row = _math(nt, "FLOOR", _math(nt, "MULTIPLY", v_w, 1.0 / COURSE))
    row_rand = _node(nt, "ShaderNodeTexWhiteNoise", {"W": row}, noise_dimensions="1D").outputs["Value"]
    u_row = _math(nt, "MULTIPLY_ADD", row_rand, 0.5, u1)
    shift = _noise(nt, _combine(nt, u_row, _math(nt, "MULTIPLY", row, 5.3)), 2.2, 0.0, "2D")
    u_w = _math(nt, "MULTIPLY_ADD", shift, 0.9, u_row)
    grid = _combine(nt, u_w, v_w)

    brick = _node(nt, "ShaderNodeTexBrick", {
        "Vector": grid, "Scale": 1.0, "Brick Width": BLOCK, "Row Height": COURSE,
        "Mortar Size": JOINT, "Mortar Smooth": 1.0,
        "Color1": (0, 0, 0, 1), "Color2": (1, 1, 1, 1), "Mortar": (0, 0, 0, 1),
    }, offset=0.5, offset_frequency=2)
    edge = brick.outputs["Fac"]  # 0 inside a block, 1 on the joint line, soft ramp between
    # joint width varies along its length
    wide = _noise(nt, grid, 14.0, 2.0)
    joint = _range(nt, _math(nt, "ADD", edge, _math(nt, "MULTIPLY_ADD", wide, 0.5, -0.25)),
                   *JOINT_CUT, smooth=True)
    rim = _math(nt, "MULTIPLY", _range(nt, edge, 0.04, 0.5), _math(nt, "SUBTRACT", 1.0, joint))
    # block faces are slightly domed
    dome = _math(nt, "SUBTRACT", 1.0, edge)
    return joint, rim, brick.outputs["Color"], dome, grid


def _flagstones(nt, u, v):
    """Irregular flagstones: voronoi cells wider than deep."""
    wob = _split(nt, _noise(nt, _combine(nt, u, v), 1.4, 3.0, color=True))
    p = _combine(nt,
                 _math(nt, "MULTIPLY", _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[0], 0.5), 0.35, u),
                       1.0 / FLAG[0]),
                 _math(nt, "MULTIPLY", _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[1], 0.5), 0.35, v),
                       1.0 / FLAG[1]))
    edge = _node(nt, "ShaderNodeTexVoronoi", {"Vector": p, "Scale": 1.0, "Randomness": 1.0},
                 voronoi_dimensions="2D", feature="DISTANCE_TO_EDGE").outputs["Distance"]
    cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": p, "Scale": 1.0, "Randomness": 1.0},
                 voronoi_dimensions="2D", feature="F1").outputs["Color"]
    rand = _split(nt, cell)[0]
    joint = _range(nt, edge, 0.035, 0.075, 1.0, 0.0, smooth=True)
    rim = _math(nt, "MULTIPLY", _range(nt, edge, 0.07, 0.22, 1.0, 0.0), _math(nt, "SUBTRACT", 1.0, joint))
    worn = _range(nt, edge, 0.03, 0.30, 0.0, 1.0, smooth=True)  # flag faces dish toward the middle
    return joint, rim, rand, worn, p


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

    # ---- patterns ----
    w_joint, w_rim, w_rand, w_dome, grid = _coursed_blocks(nt, u, v)
    f_joint, f_rim, f_rand, f_worn, fgrid = _flagstones(nt, u, v)
    joint = _lerp(nt, top, w_joint, f_joint)
    rim = _lerp(nt, top, w_rim, f_rim)
    rand = _lerp(nt, top, w_rand, f_rand)
    pat = _combine(nt, _lerp(nt, top, _split(nt, grid)[0], _split(nt, fgrid)[0]),
                   _lerp(nt, top, _split(nt, grid)[1], _split(nt, fgrid)[1]))

    # ---- stone color: per-stone tone, mottling, fine speckle, chipped rim ----
    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": rand})
    ramp.color_ramp.elements[0].position = BLOCK_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*BLOCK_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = BLOCK_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*BLOCK_COLORS[-1][1], 1)
    for p, c in BLOCK_COLORS[1:-1]:
        e = ramp.color_ramp.elements.new(p)
        e.color = (*c, 1)
    mottle = _range(nt, _noise(nt, pat, 4.5, 5.0, rough=0.6), 0.25, 0.75, 0.65, 1.25)
    speckle = _range(nt, _noise(nt, pos, 48.0, 2.0), 0.3, 0.7, 0.80, 1.20)
    stone = _mix(nt, 1.0, ramp.outputs["Color"], _math(nt, "MULTIPLY", mottle, speckle), "MULTIPLY")
    chip = _math(nt, "MULTIPLY", rim, _range(nt, _noise(nt, pos, 26.0, 3.0), 0.46, 0.64))
    stone = _mix(nt, _math(nt, "MULTIPLY", chip, 0.75), stone, CHIP)
    # flagstone joints hold mud, wall joints hold dark mortar
    joint_col = _mix(nt, top, MORTAR, MUD)
    color = _mix(nt, joint, stone, joint_col)

    # ---- grime: vertical rain streaks, darker under the top edge ----
    sv = _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (STREAK_SCALE[0], STREAK_SCALE[0],
                                                                  STREAK_SCALE[1])}).outputs[0]
    streak_a = _range(nt, _noise(nt, sv, 1.0, 3.0, rough=0.55), 0.46, 0.68, 0.0, 1.0, smooth=True)
    sv2 = _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (19.0, 19.0, 1.6)}).outputs[0]
    streak_b = _range(nt, _noise(nt, sv2, 1.0, 2.0, rough=0.5), 0.55, 0.70, 0.0, 1.0)
    top_band = _range(nt, _split(nt, gen)[2], 0.93, 1.0, 0.0, 0.8, smooth=True)
    grime = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", streak_a, 0.8),
                                                             _math(nt, "MULTIPLY", streak_b, 0.55)), top_band),
                  side)
    color = _mix(nt, grime, color, GRIME, "MULTIPLY")

    # ---- damp: wet near the ground (courtyard and lower ward), wet patches on tops ----
    world_z = _split(nt, _node(nt, "ShaderNodeNewGeometry").outputs["Position"])[2]
    near_ward = _range(nt, world_z, *LOWER_WARD_Z, 1.0, 0.0)
    near_yard = _math(nt, "MULTIPLY", _range(nt, world_z, *GROUND_Z, 1.0, 0.0),
                      _range(nt, world_z, -0.6, -0.3))
    base = _math(nt, "MAXIMUM", near_ward, near_yard)
    wet_top = _range(nt, _noise(nt, pos, 0.9, 3.0), 0.38, 0.58, 0.35, 1.0, smooth=True)
    damp = _math(nt, "MAXIMUM", _lerp(nt, top, _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", grime, 0.8),
                                                    _math(nt, "MULTIPLY", base, 0.9)), wet_top),
                 _math(nt, "MULTIPLY", base, 0.6))
    color = _mix(nt, _math(nt, "MULTIPLY", damp, 0.9), color, DAMP, "MULTIPLY")

    # ---- moss: joints and block edges near the base, patches on tops ----
    patch = _range(nt, _noise(nt, pos, 2.2, 5.0, rough=0.6), 0.40, 0.60)
    fuzz = _range(nt, _noise(nt, pos, 16.0, 3.0), 0.30, 0.70)
    in_joint = _math(nt, "MAXIMUM", joint, _math(nt, "MULTIPLY", rim, 0.6))
    cover = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", base, _math(nt, "MULTIPLY", top, 0.55)), patch)
    moss = _math(nt, "MULTIPLY", cover, _math(nt, "MULTIPLY_ADD", in_joint, 0.8, _math(nt, "MULTIPLY", fuzz, 0.25)),
                 clamp=True)
    moss = _range(nt, moss, 0.05, 0.45, 0.0, 1.0, smooth=True)
    moss_col = _mix(nt, _range(nt, _noise(nt, pos, 7.0, 2.0), 0.3, 0.7), MOSS, MOSS_DRY)
    color = _mix(nt, moss, color, moss_col)
    nt.links.new(color, bsdf.inputs["Base Color"])

    # ---- surface: glossy where damp, matte in joints and moss ----
    rough = _range(nt, damp, 0.0, 1.0, 0.90, 0.38)
    rough = _lerp(nt, joint, rough, 0.95)
    rough = _lerp(nt, moss, rough, 0.92)
    nt.links.new(rough, bsdf.inputs["Roughness"])

    # ---- relief: domed blocks, dished flags, recessed joints, fuzzy moss, grain ----
    grain = _noise(nt, pos, 17.0, 5.0, rough=0.62)
    form = _lerp(nt, top, _math(nt, "MULTIPLY", w_dome, 0.9), _math(nt, "MULTIPLY", f_worn, 0.9))
    height = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", grain, 0.45, form),
                   _math(nt, "MULTIPLY", moss, 0.35))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", joint, 0.6)))
    bump = _node(nt, "ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.035})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
