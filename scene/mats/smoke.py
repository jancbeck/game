"""Smoke: a soft, dim plume as a volume that rises, bends with the wind and thins out.

Put this material on a closed mesh made by assets/_fire.smoke(). The mesh is only a
bounding box: the shader works from Object coordinates (meters, origin at the base of
the plume) and fades to zero long before the box wall, so the box never shows.

Shape, all in the object's own space:

- Rise. The plume climbs `rise` meters and levels off. Height h is turned into the
  progress s = h / rise, and the axis is pushed sideways by -drift * ln(1 - s): slow
  at first, then bending over, the way smoke in a light crosswind does.
- Wind. The sideways direction is a world-space yaw (`ang0` at the base, `ang1` at the
  top), turned into object space, so a rotated prop keeps the same wind.
- Cross-section. A soft round profile around the bent axis whose radius grows from
  `r0` to `r1`. Noise carried along the axis breaks it into billows and eats it away
  more and more with height, so the top is wisps, not a smooth cone.
- Light. Albedo is a cool grey and the density is low: moonlight and sky only lift
  it a little, and the fire's point lights make it warm just above the flame. A very
  faint emission at the foot stands in for light from the flames.

Per-plume numbers are custom properties of the object (`rise`, `drift`, `r0`, `r1`,
`ang0`, `ang1`, `density`, `seed`), so every plume shares this one material.
The noise drifts upward with the scene time, so the plume moves when frames advance.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402

COLOR = (0.20, 0.22, 0.27)      # cool grey albedo
ANISOTROPY = 0.25
GLOW = (1.0, 0.34, 0.07)
GLOW_STRENGTH = 0.25
FILL = (0.42, 0.50, 0.65)
FILL_STRENGTH = 0.045
WARP = 0.9                      # how far the warp bends the puff cells, in cells
PUFF_SCALE = 1.15               # puff cells per plume radius
FLOW_SPEED = 0.45               # meters per second the billows climb along the plume
FPS = 24.0


def _smooth(nt, value, lo, hi, to_lo=0.0, to_hi=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.interpolation_type = "SMOOTHSTEP"
    m.inputs["From Min"].default_value = lo
    m.inputs["From Max"].default_value = hi
    m.inputs["To Min"].default_value = to_lo
    m.inputs["To Max"].default_value = to_hi
    nt.links.new(value, m.inputs["Value"])
    return m.outputs["Result"]


def _attr(nt, name):
    n = nt.nodes.new("ShaderNodeAttribute")
    n.attribute_type = "OBJECT"
    n.attribute_name = f'["{name}"]'
    return n.outputs["Fac"]


def _sep(nt, vec):
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vec, s.inputs[0])
    return s.outputs["X"], s.outputs["Y"], s.outputs["Z"]


def _comb(nt, x, y, z):
    c = nt.nodes.new("ShaderNodeCombineXYZ")
    for sock, v in zip(("X", "Y", "Z"), (x, y, z)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, c.inputs[sock])
        else:
            c.inputs[sock].default_value = v
    return c.outputs[0]


def _wind_dir(nt, yaw_deg):
    """Unit XY direction, in object space, of a world-space yaw (degrees)."""
    rad = w.math(nt, "RADIANS", yaw_deg)
    world = _comb(nt, w.math(nt, "COSINE", rad), w.math(nt, "SINE", rad), 0.0)
    xf = nt.nodes.new("ShaderNodeVectorTransform")
    xf.vector_type = "VECTOR"
    xf.convert_from, xf.convert_to = "WORLD", "OBJECT"
    nt.links.new(world, xf.inputs[0])
    unit = w.vm(nt, "NORMALIZE", xf.outputs[0])
    x, y, _ = _sep(nt, unit.outputs[0])
    return x, y


def _clock(nt):
    """Scene time in seconds, from the current frame."""
    v = nt.nodes.new("ShaderNodeValue")
    drv = v.outputs[0].driver_add("default_value")
    drv.driver.type = "SCRIPTED"
    drv.driver.expression = f"frame / {FPS}"
    return v.outputs[0]


def build(mat, nt, bsdf):
    nt.nodes.remove(bsdf)          # volume only: the box itself stays invisible
    out = nt.nodes["Material Output"]
    mul, add, sub, div = (lambda a, b: w.math(nt, "MULTIPLY", a, b),
                          lambda a, b: w.math(nt, "ADD", a, b),
                          lambda a, b: w.math(nt, "SUBTRACT", a, b),
                          lambda a, b: w.math(nt, "DIVIDE", a, b))

    rise, drift = _attr(nt, "rise"), _attr(nt, "drift")
    r0, r1 = _attr(nt, "r0"), _attr(nt, "r1")
    peak, seed = _attr(nt, "density"), _attr(nt, "seed")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    px, py, pz = _sep(nt, tc.outputs["Object"])

    # progress along the plume: raw for the fades, capped for the bend
    prog = div(pz, rise)
    s = w.math(nt, "MINIMUM", w.math(nt, "MAXIMUM", prog, 0.0), 0.93)

    # axis position: pushed downwind by -drift * ln(1 - s), turning from ang0 to ang1
    sway = mul(drift, mul(w.math(nt, "LOGARITHM", sub(1.0, s), 2.718281828), -1.0))
    d0x, d0y = _wind_dir(nt, _attr(nt, "ang0"))
    d1x, d1y = _wind_dir(nt, _attr(nt, "ang1"))
    turn = _smooth(nt, s, 0.0, 0.6)
    dx = add(mul(d0x, sub(1.0, turn)), mul(d1x, turn))
    dy = add(mul(d0y, sub(1.0, turn)), mul(d1y, turn))
    # the axis meanders a little, more so higher up
    clock = _clock(nt)
    phase = add(mul(pz, 2.3), sub(mul(seed, 3.1), mul(clock, 0.9)))
    meander = mul(mul(w.math(nt, "POWER", s, 1.2), r1), 0.45)
    ox = sub(px, add(mul(sway, dx), mul(w.math(nt, "SINE", phase), meander)))
    oy = sub(py, add(mul(sway, dy), mul(w.math(nt, "COSINE", mul(phase, 0.83)), meander)))

    # round cross-section that widens with height
    radius = w.math(nt, "MULTIPLY_ADD", w.math(nt, "POWER", s, 0.7), sub(r1, r0), r0)
    dist = w.math(nt, "SQRT", add(mul(ox, ox), mul(oy, oy)))
    q = div(dist, radius)
    core = _smooth(nt, q, 1.15, 0.05)

    # billows: noise in axis-following coordinates, drifting up with time, sized by the plume
    climb = mul(clock, FLOW_SPEED)
    fscale = div(1.0, w.math(nt, "MAXIMUM", r1, 0.05))
    coords = _comb(nt, mul(ox, fscale), mul(oy, fscale),
                   mul(sub(pz, climb), mul(fscale, 0.8)))
    coords = w.vm(nt, "ADD", coords, _comb(nt, seed, mul(seed, 1.7), mul(seed, 0.6))).outputs[0]
    # domain warp, then round puffs (cells of a Voronoi texture) with finer noise on top
    warp = nt.nodes.new("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 1.1
    warp.inputs["Detail"].default_value = 2.0
    nt.links.new(coords, warp.inputs["Vector"])
    bent = w.vm(nt, "ADD", coords,
                w.vm(nt, "MULTIPLY", w.vm(nt, "SUBTRACT", warp.outputs["Color"], (0.5, 0.5, 0.5)).outputs[0],
                     (WARP, WARP, WARP)).outputs[0])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = PUFF_SCALE
    nt.links.new(bent.outputs[0], vor.inputs["Vector"])
    puff = _smooth(nt, vor.outputs["Distance"], 0.70, 0.16)
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 5.0
    fine.inputs["Detail"].default_value = 3.0
    nt.links.new(bent.outputs[0], fine.inputs["Vector"])
    wisp = _smooth(nt, fine.outputs["Fac"], 0.35, 0.65)

    # eaten away with height: low smoke is a solid column, the top is wisps
    erode = mul(w.math(nt, "POWER", s, 1.3), 0.28)
    body = sub(mul(core, add(0.28, mul(puff, add(0.45, mul(wisp, 0.55))))), erode)
    shape = _smooth(nt, body, 0.0, 0.45)

    fade_in = _smooth(nt, prog, 0.02, 0.26)
    fade_out = _smooth(nt, prog, 0.40, 0.97, 1.0, 0.0)
    density = mul(mul(shape, mul(fade_in, fade_out)), peak)

    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*COLOR, 1.0)
    vol.inputs["Anisotropy"].default_value = ANISOTROPY
    nt.links.new(density, vol.inputs["Density"])
    # emission is scaled by density here, so the box can never show: a warm glow at the foot
    # and a very faint cool fill that stands in for scattered sky light
    glow = mul(density, _smooth(nt, prog, 0.0, 0.3, GLOW_STRENGTH, FILL_STRENGTH))
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs[6].default_value = (*GLOW, 1.0)
    tint.inputs[7].default_value = (*FILL, 1.0)
    nt.links.new(_smooth(nt, prog, 0.0, 0.3), tint.inputs[0])
    nt.links.new(tint.outputs[2], vol.inputs["Emission Color"])
    nt.links.new(glow, vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
