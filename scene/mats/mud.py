"""Trodden mud outside the walls: lumpy dark earth, dead grass, standing water, cart ruts.

One height field drives everything. Water fills the low ground, so lumps
stand out of puddles as islands. Dead grass tints the higher, drier mud. A
cart track of two ruts runs north-south and holds water. Puddles share the
ripples and rain rings of cobble_wet.py, so their reflections streak the same way.

Object coordinates are meters; the terrain mesh sits at the origin, so they
are world coordinates.
"""

from mats.cobble_wet import _math, _mix, _mix_vec, _node, _noise, _range, _vec, _xyz, water_ripples

LUMP_SCALE = 0.32  # big lumps are about 1 / this meters across
PUDDLE_SCALE = 0.11  # standing water pools are about 1 / this meters across
PUDDLE_LEVEL = 0.58  # raise for fewer pools
GRASS_SCALE = 0.45  # dead grass patches are about 1 / this meters across
GRASS_LEVEL = 0.47  # raise for less grass
TRACK_X = 17.0  # center of the cart track, meters east
TRACK_WANDER = 4.0  # how far the track meanders, meters
RUT_GAUGE = 1.4  # distance between the two ruts
RUT_WIDTH = 0.16  # half-width of a rut
RELIEF = 0.12  # meters of bump height for the lumps

MUD_DARK = (0.045, 0.030, 0.012)
MUD_LIGHT = (0.115, 0.075, 0.030)
GRASS_DARK = (0.090, 0.070, 0.028)
GRASS_LIGHT = (0.220, 0.170, 0.070)  # bleached straw
WATER_TINT = (0.50, 0.48, 0.40)  # earth seen through the water
WATER_COLOR = (0.060, 0.058, 0.048)  # silt suspended in the water
TURBIDITY = 0.5  # how much of the water color is silt rather than the earth below
ROUGH_DRY, ROUGH_WET, ROUGH_WATER = 0.88, 0.40, 0.045
WATER_SPECULAR = 1.0  # Specular IOR Level in standing water (0.5 is the neutral default)


def build(mat, nt, bsdf):
    pos = _node(nt, "ShaderNodeTexCoord").outputs["Object"]
    x, y, _ = _xyz(nt, pos)

    # ---- ground height: broad lumps, small clods, grit ----
    lumps = _noise(nt, pos, LUMP_SCALE, 5.0, "2D", rough=0.55, distortion=0.2)
    clods = _noise(nt, pos, 3.2, 4.0, "2D")
    grit = _noise(nt, pos, 30.0, 3.0, "2D")
    height = _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", lumps, 0.72, _math(nt, "MULTIPLY", clods, 0.22)),
                   _math(nt, "MULTIPLY", grit, 0.06))

    # ---- cart ruts: two channels along y, following a slow wander ----
    wander = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, _math_to_vec(nt, y, 0.04), 1.0, 2.0, "2D"), 0.5),
                   TRACK_WANDER * 2)
    across = _math(nt, "SUBTRACT", _math(nt, "SUBTRACT", x, TRACK_X), wander)
    offset = _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", across), RUT_GAUGE / 2)
    ruts = _range(nt, _math(nt, "ABSOLUTE", offset), RUT_WIDTH * 0.5, RUT_WIDTH * 1.6, 1.0, 0.0, smooth=True)
    ruts = _math(nt, "MULTIPLY", ruts, _range(nt, _noise(nt, _math_to_vec(nt, y, 0.15), 1.0, 2.0, "2D"), 0.3, 0.6))
    height = _math(nt, "SUBTRACT", height, _math(nt, "MULTIPLY", ruts, 0.35))

    # ---- standing water: pools plus low ground ----
    pools = _noise(nt, pos, PUDDLE_SCALE, 4.0, "2D", rough=0.55, distortion=0.3)
    wetness = _math(nt, "SUBTRACT", pools, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", height, 0.5), 0.35))
    water = _range(nt, wetness, PUDDLE_LEVEL - 0.03, PUDDLE_LEVEL + 0.03, smooth=True)
    water = _math(nt, "MAXIMUM", water, _math(nt, "MULTIPLY", ruts, _range(nt, pools, 0.35, 0.5)))
    wet = _range(nt, wetness, PUDDLE_LEVEL - 0.14, PUDDLE_LEVEL, smooth=True)  # glossy trodden mud around pools

    # ---- color: mud, dead grass on the higher dry ground ----
    tone = _node(nt, "ShaderNodeValToRGB", {"Fac": _math(nt, "ADD", _math(nt, "MULTIPLY", clods, 0.6),
                                                          _math(nt, "MULTIPLY", grit, 0.4))})
    tone.color_ramp.elements[0].color = (*MUD_DARK, 1)
    tone.color_ramp.elements[1].color = (*MUD_LIGHT, 1)
    blades = _node(nt, "ShaderNodeValToRGB", {"Fac": _noise(nt, pos, 70.0, 3.0, "2D", rough=0.7)})
    blades.color_ramp.elements[0].color = (*GRASS_DARK, 1)
    blades.color_ramp.elements[1].color = (*GRASS_LIGHT, 1)
    grass_field = _noise(nt, pos, GRASS_SCALE, 4.0, "2D", distortion=0.2)
    grass = _math(nt, "MULTIPLY", _range(nt, grass_field, GRASS_LEVEL - 0.05, GRASS_LEVEL + 0.08, smooth=True),
                  _math(nt, "MULTIPLY", _range(nt, wetness, PUDDLE_LEVEL - 0.10, PUDDLE_LEVEL - 0.30), 0.85))
    grass = _math(nt, "MULTIPLY", grass, _range(nt, grit, 0.35, 0.6, 0.5, 1.0))
    color = _mix(nt, grass, tone.outputs["Color"], blades.outputs["Color"])
    color = _mix(nt, wet, color, (0.7, 0.68, 0.62), "MULTIPLY")
    submerged = _mix(nt, 1.0, color, WATER_TINT, "MULTIPLY")
    color = _mix(nt, water, color, _mix(nt, TURBIDITY, submerged, WATER_COLOR))
    nt.links.new(color, bsdf.inputs["Base Color"])

    rough = _range(nt, wet, 0.0, 1.0, ROUGH_DRY, ROUGH_WET)
    rough = _range(nt, water, 0.0, 1.0, rough, ROUGH_WATER)
    nt.links.new(rough, bsdf.inputs["Roughness"])
    nt.links.new(_range(nt, water, 0.0, 1.0, 0.5, WATER_SPECULAR), bsdf.inputs["Specular IOR Level"])

    # ---- relief: lumpy ground, flat rippled water ----
    ground = _node(nt, "ShaderNodeBump", {"Height": height, "Distance": RELIEF, "Strength": 1.0}).outputs["Normal"]
    ripples = _node(nt, "ShaderNodeBump", {"Height": water_ripples(nt, pos), "Distance": 0.03,
                                            "Strength": 1.0}).outputs["Normal"]
    normal = _mix_vec(nt, _range(nt, water, 0.2, 0.8, smooth=True), ground, ripples)
    nt.links.new(_vec(nt, "NORMALIZE", normal), bsdf.inputs["Normal"])


def _math_to_vec(nt, value, scale):
    """Vector (value * scale, 0, 0): a 1D coordinate for a noise that varies along one axis only."""
    return _node(nt, "ShaderNodeCombineXYZ", {"X": _math(nt, "MULTIPLY", value, scale)}).outputs[0]
