"""Faded off-white paint: cracked and worn through to the cloth, dirty toward the hem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(obj, sep.inputs[0])
    hem = w.map_range(nt, sep.outputs["Z"], -1.6, -0.4, 0.6, 0.0)

    flake = w.noise(nt, obj, 16.0, 6.0, 0.65)
    worn = w.map_range(nt, flake, 0.52, 0.68)
    grain = w.noise(nt, obj, 80.0, 4.0, 0.55)
    paint = nt.nodes.new("ShaderNodeValToRGB")
    paint.color_ramp.elements[0].color = (0.30, 0.27, 0.22, 1.0)
    paint.color_ramp.elements[1].color = (0.52, 0.47, 0.39, 1.0)
    nt.links.new(grain, paint.inputs["Fac"])
    aged = w.mix_color(nt, hem, paint.outputs["Color"], (0.08, 0.06, 0.045))
    nt.links.new(w.mix_color(nt, worn, aged, (0.13, 0.035, 0.035)), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(flake, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
