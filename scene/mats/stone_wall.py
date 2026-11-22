"""Old castle masonry: irregular coursed rubble on walls, worn flagstones on tops.

Texture coordinates come from the object-space face normal. A wall face uses
(along-wall, height), a horizontal face uses (x, y), so one object shows
ashlar on its sides and flagstones on its top. Object coordinates are meters
because kit.py keeps object scale at 1.

A material copy with the `dressed` value node set to 1 shows single chiseled stones
instead of the block pattern (used by the gate arch).

Layers, bottom to top:
  1. block or flag pattern: joint mask, chipped rim, per-stone random, height;
     courses of random height, some blocks cut in two
  2. cool grey stone color with per-stone and within-stone variation
  3. grime: vertical rain streaks and a dark band under the top edge
  4. damp: dark, glossy stone near the ground, patchy wet flags on tops
  5. moss: in joints and on block edges near the base, patches on tops
"""

PERIOD = 1.5  # height in m that holds 4 courses, each period splits it differently
COURSE_MIN = 0.40  # a course weighs COURSE_MIN + random, so heights run about 0.2-0.7 m
BLOCK_LEN = (0.50, 1.15)  # nominal block length per course in m
SPLIT = (0.38, 0.30)  # share of wide blocks cut in two by a vertical joint, of tall blocks by a horizontal one
JITTER = 0.40  # how far vertical joints wander from the nominal spacing, as a share of the length
JOINT = 0.05  # width of the soft edge band around each block, in m
JOINT_CUT = (0.55, 0.82)  # edge value range that turns into dark mortar
EDGE_WOBBLE = (0.07, 0.05)  # high-frequency edge wobble (along, up) in m
FLAG = (0.80, 0.58)  # nominal flagstone size on tops, in m
GROUND_Z = (0.0, 1.6)  # wet and mossy base fades out between these world z
LOWER_WARD_Z = (-3.0, -1.4)  # same for faces that stand on the lower ward
STREAK_SCALE = (6.0, 0.55)  # rain streak noise frequency across and along

MORTAR = (0.010, 0.010, 0.010)
MUD = (0.018, 0.016, 0.011)  # dirt in flagstone joints
CHIP = (0.210, 0.214, 0.220)  # fresh broken stone along chipped edges
MOSS = (0.030, 0.046, 0.018)
MOSS_DRY = (0.060, 0.072, 0.034)
GRIME = (0.40, 0.42, 0.45)  # multiplier under streaks
DAMP = (0.46, 0.50, 0.55)  # multiplier on wet stone
BLOCK_COLORS = [  # ramp over the per-block random value; a narrow value range keeps the wall calm
    (0.00, (0.040, 0.046, 0.054)),  # dark slate
    (0.25, (0.062, 0.069, 0.078)),  # cool grey
    (0.45, (0.090, 0.094, 0.100)),  # pale cool grey
    (0.62, (0.056, 0.067, 0.058)),  # olive grey
    (0.80, (0.078, 0.073, 0.068)),  # brown grey
    (1.00, (0.048, 0.056, 0.070)),  # blue grey
]
COOL = (0.92, 1.0, 1.08)  # multiplier on stone color, keeps torch-lit faces from going orange
DRESSED_GAIN = 1.35  # dressed stone (arch, jambs) is paler than the rubble around it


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


def _coursed_blocks(nt, u, v):
    """Courses of random height, each with its own block length and wandering joints."""
    # high-frequency wobble keeps block edges from being straight lines
    wob = _split(nt, _noise(nt, _combine(nt, u, v), 11.0, 2.0, color=True))
    u1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[0], 0.5), EDGE_WOBBLE[0], u)
    v1 = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", wob[1], 0.5), EDGE_WOBBLE[1], v)
    v_w = _math(nt, "MULTIPLY_ADD", _noise(nt, v, 0.9, 1.0, "1D"), 0.18, v1)  # gently wavy courses

    # four courses per period, with random shares of the period height
    t_full = _math(nt, "MULTIPLY", v_w, 1.0 / PERIOD)
    period = _math(nt, "FLOOR", t_full)
    t = _math(nt, "SUBTRACT", t_full, period)
    w = [_math(nt, "ADD", _hash(nt, period, 10.0 + k), COURSE_MIN) for k in range(4)]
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
    length = _math(nt, "MULTIPLY_ADD", _hash(nt, row, 1.5), BLOCK_LEN[1] - BLOCK_LEN[0], BLOCK_LEN[0])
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
                  _math(nt, "GREATER_THAN", width, 0.6))
    mid_u = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "ADD", x0, x1), 0.5),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, block, row, 6.5), 0.5),
                        _math(nt, "MULTIPLY", width, 0.25)))
    du = _math(nt, "MINIMUM", du, _lerp(nt, cut_v, 9.0, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", p, mid_u))))
    height_m = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", end, start), PERIOD)
    cut_h = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", _hash(nt, block, row, 3.3), 1.0 - SPLIT[1]),
                  _math(nt, "GREATER_THAN", height_m, 0.34))
    mid_t = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "ADD", start, end), 0.5),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _hash(nt, block, row, 4.5), 0.5),
                        _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", end, start), 0.25)))
    dv = _math(nt, "MINIMUM", dv, _lerp(nt, cut_h, 9.0, _math(
        nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", t, mid_t)), PERIOD)))
    # each piece of a cut block is its own stone
    piece = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", p, mid_u), cut_v),
                  _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", t, mid_t), cut_h), 2.0))
    rand = _hash(nt, _math(nt, "MULTIPLY_ADD", piece, 0.37, block), row, 9.5)

    edge = _range(nt, _math(nt, "MINIMUM", du, dv), 0.0, JOINT, 1.0, 0.0, smooth=True)  # 1 on joint lines
    grid = _combine(nt, p, v_w)
    # joint width varies along its length
    wide = _noise(nt, grid, 14.0, 2.0)
    joint = _range(nt, _math(nt, "ADD", edge, _math(nt, "MULTIPLY_ADD", wide, 0.5, -0.25)),
                   *JOINT_CUT, smooth=True)
    rim = _math(nt, "MULTIPLY", _range(nt, edge, 0.04, 0.5), _math(nt, "SUBTRACT", 1.0, joint))
    # block faces are slightly domed
    dome = _math(nt, "SUBTRACT", 1.0, edge)
    return joint, rim, rand, dome, grid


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
    joint = _range(nt, edge, 0.045, 0.095, 1.0, 0.0, smooth=True)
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
    # `dressed` is 1 on stones that are single chiseled pieces (arch ring, jambs): no block
    # pattern, a paler tone and a random tone per object. Callers copy the material and set it.
    sw = nt.nodes.new("ShaderNodeValue")
    sw.name = "dressed"
    dressed = sw.outputs[0]
    plain = _math(nt, "SUBTRACT", 1.0, dressed)
    obj_rand = _node(nt, "ShaderNodeObjectInfo").outputs["Random"]
    w_joint, w_rim, w_rand, w_dome, grid = _coursed_blocks(nt, u, v)
    f_joint, f_rim, f_rand, f_worn, fgrid = _flagstones(nt, u, v)
    joint = _math(nt, "MULTIPLY", _lerp(nt, top, w_joint, f_joint), plain)
    rim = _math(nt, "MULTIPLY", _lerp(nt, top, w_rim, f_rim), plain)
    rand = _lerp(nt, dressed, _lerp(nt, top, w_rand, f_rand), obj_rand)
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
    mottle = _range(nt, _noise(nt, pat, 5.5, 5.0, rough=0.6), 0.25, 0.75, 0.68, 1.30)
    speckle = _range(nt, _noise(nt, pos, 40.0, 3.0), 0.35, 0.65, 0.62, 1.20)  # dark pits and pale grains
    stone = _mix(nt, 1.0, ramp.outputs["Color"], _math(nt, "MULTIPLY", mottle, speckle), "MULTIPLY")
    stone = _mix(nt, 1.0, stone, COOL, "MULTIPLY")
    stone = _mix(nt, dressed, stone, _mix(nt, 1.0, stone, (DRESSED_GAIN,) * 3, "MULTIPLY"))
    chip = _math(nt, "MULTIPLY", rim, _range(nt, _noise(nt, pos, 26.0, 3.0), 0.46, 0.64))
    stone = _mix(nt, _math(nt, "MULTIPLY", chip, 0.7), stone, CHIP)
    # old repairs and weathering: large patches lighter and darker
    stone = _mix(nt, 1.0, stone, _range(nt, _noise(nt, pat, 0.45, 3.0), 0.3, 0.7, 0.72, 1.25), "MULTIPLY")
    # flagstone joints hold mud, wall joints hold dark mortar
    joint_col = _mix(nt, top, MORTAR, MUD)
    stone = _mix(nt, _math(nt, "MULTIPLY", top, 0.35), stone, (0.0, 0.0, 0.0))  # worn tops read darker than faces
    color = _mix(nt, joint, stone, joint_col)

    # ---- grime: vertical rain streaks, darker under the top edge ----
    sv = _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (STREAK_SCALE[0], STREAK_SCALE[0],
                                                                  STREAK_SCALE[1])}).outputs[0]
    streak_a = _range(nt, _noise(nt, sv, 1.0, 3.0, rough=0.55), 0.46, 0.68, 0.0, 1.0, smooth=True)
    sv2 = _node(nt, "ShaderNodeMapping", {"Vector": pos, "Scale": (19.0, 19.0, 1.6)}).outputs[0]
    streak_b = _range(nt, _noise(nt, sv2, 1.0, 2.0, rough=0.5), 0.55, 0.70, 0.0, 1.0)
    top_band = _range(nt, _split(nt, gen)[2], 0.93, 1.0, 0.0, 0.8, smooth=True)
    grime = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", streak_a, 0.6),
                                                             _math(nt, "MULTIPLY", streak_b, 0.35)), top_band),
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
    # gloss follows the ground wetness and the wet flags only: glossy streaks would turn into
    # pale ice where a wall is seen at a grazing angle
    gloss = _math(nt, "MAXIMUM", _lerp(nt, top, _math(nt, "MULTIPLY", grime, 0.25), wet_top),
                  _math(nt, "MULTIPLY", base, 0.7))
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
    bsdf.inputs["Specular IOR Level"].default_value = 0.25  # rough stone: little sheen at grazing angles

    # ---- surface: glossy where damp, matte in joints and moss ----
    rough = _range(nt, gloss, 0.0, 1.0, 0.90, 0.42)
    rough = _lerp(nt, joint, rough, 0.95)
    rough = _lerp(nt, moss, rough, 0.92)
    nt.links.new(rough, bsdf.inputs["Roughness"])

    # ---- relief: domed blocks, dished flags, recessed joints, fuzzy moss, grain ----
    grain = _noise(nt, pos, 17.0, 5.0, rough=0.62)
    form = _math(nt, "MULTIPLY", _lerp(nt, top, _math(nt, "MULTIPLY", w_dome, 0.55), _math(nt, "MULTIPLY", f_worn, 0.9)), plain)
    height = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", grain, 0.45, form),
                   _math(nt, "MULTIPLY", moss, 0.35))
    height = _math(nt, "MULTIPLY", height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", joint, 0.45)))
    bump = _node(nt, "ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.025})
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
