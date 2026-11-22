"""Coals: dark charred crust cracked open to deep-orange glow."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    info = nt.nodes.new("ShaderNodeObjectInfo")
    seed = w.math(nt, "MULTIPLY", info.outputs["Random"], 30.0)

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 24.0
    nt.links.new(obj, vor.inputs["Vector"])
    cracks = w.map_range(nt, vor.outputs["Distance"], 0.0, 0.11, 1.0, 0.0)
    hot = w.noise(nt, obj, 9.0, 4.0, 0.6, seed)
    # cracks glow everywhere; larger hot patches open the crust up as well
    glow = w.math(nt, "ADD", cracks, w.map_range(nt, hot, 0.52, 0.78, -0.2, 0.55), clamp=True)

    bsdf.inputs["Base Color"].default_value = (0.014, 0.011, 0.010, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.45, 0.025, 0.003, 1.0)
    ramp.color_ramp.elements[1].color = (1.0, 0.27, 0.035, 1.0)
    nt.links.new(glow, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(w.map_range(nt, glow, 0.0, 1.0, 0.0, 1.5), bsdf.inputs["Emission Strength"])
