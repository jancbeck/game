"""Smoke: a soft, leaning plume as a volume, shaped inside a plain closed cylinder.

Put this material on a closed cylinder (axis = object Z). Generated coordinates give
the position inside its bounding box, so the plume is the same on any cylinder size:

- z = 0..1 is the height. The plume is narrow at the base, widens with height and bends
  toward the object's +X; density fades in over the first tenth and out over the top half.
- Radial distance from the bent axis, in units of the local plume radius, sets a smooth
  fall-off to zero well before the cylinder wall, so the mesh never shows as an edge.
- Warped, vertically stretched noise breaks the column into billows.

Smoke is dark grey, so it shows only where the scene lights it: warm near the fire's
point lights, a little cool from the moon. A faint orange glow at the foot stands in for
light bounced up from the flames.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402

DENSITY = 3.0            # peak density per meter
BEND = 0.30              # axis offset at the top, in cylinder radii
RADIUS_BASE, RADIUS_TOP = 0.28, 0.66   # plume radius as a fraction of the cylinder radius
COLOR = (0.24, 0.22, 0.20)   # dark grey: moonlight alone barely lifts it
GLOW = (1.0, 0.36, 0.08)
GLOW_STRENGTH = 0.07


def _smooth(nt, value, lo, hi, to_lo=0.0, to_hi=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.interpolation_type = "SMOOTHSTEP"
    m.inputs["From Min"].default_value = lo
    m.inputs["From Max"].default_value = hi
    m.inputs["To Min"].default_value = to_lo
    m.inputs["To Max"].default_value = to_hi
    nt.links.new(value, m.inputs["Value"])
    return m.outputs["Result"]


def _noise(nt, vec, scale, detail, roughness, distortion):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def build(mat, nt, bsdf):
    # volume only: no surface, so the cylinder is invisible
    nt.nodes.remove(bsdf)
    out = nt.nodes["Material Output"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    gen, obj = tc.outputs["Generated"], tc.outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(gen, sep.inputs[0])
    z = sep.outputs["Z"]

    # distance from the bent axis in units of the local plume radius
    nx = w.math(nt, "MULTIPLY", w.math(nt, "SUBTRACT", sep.outputs["X"], 0.5), 2.0)
    ny = w.math(nt, "MULTIPLY", w.math(nt, "SUBTRACT", sep.outputs["Y"], 0.5), 2.0)
    bent = w.math(nt, "SUBTRACT", nx, w.math(nt, "MULTIPLY", w.math(nt, "POWER", z, 1.6), BEND))
    dist = w.math(nt, "SQRT", w.math(nt, "ADD", w.math(nt, "MULTIPLY", bent, bent),
                                      w.math(nt, "MULTIPLY", ny, ny)))
    radius = w.map_range(nt, w.math(nt, "POWER", z, 0.8), 0.0, 1.0, RADIUS_BASE, RADIUS_TOP)
    q = w.math(nt, "DIVIDE", dist, radius)
    edge = _smooth(nt, q, 0.15, 1.0, 1.0, 0.0)

    fade_in = _smooth(nt, z, 0.0, 0.10)
    fade_out = _smooth(nt, z, 0.45, 1.0, 1.0, 0.0)

    # billows: noise stretched along the plume, warped by its own distortion
    stretch = w.vm(nt, "MULTIPLY", obj, (1.15, 1.15, 0.55))
    billow = _smooth(nt, _noise(nt, stretch.outputs[0], 1.0, 6.0, 0.55, 0.9), 0.30, 0.72)
    shape = w.math(nt, "ADD", 0.08, w.math(nt, "MULTIPLY", billow, 0.92))

    density = w.math(nt, "MULTIPLY",
                     w.math(nt, "MULTIPLY", w.math(nt, "MULTIPLY", edge, fade_in), fade_out),
                     w.math(nt, "MULTIPLY", shape, DENSITY))

    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*COLOR, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.15
    nt.links.new(density, vol.inputs["Density"])
    vol.inputs["Emission Color"].default_value = (*GLOW, 1.0)
    glow = w.map_range(nt, z, 0.0, 0.5, GLOW_STRENGTH, 0.0)
    nt.links.new(glow, vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
