"""Crow-black plumage with a faint blue sheen toward grazing angles."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    barbs = w.noise(nt, obj, 90.0, 4.0, 0.6)
    patches = w.noise(nt, obj, 6.0, 3.0, 0.5)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3

    # sheen strength wanders over the body so it reads as iridescence, not a rim
    sheen = w.math(nt, "MULTIPLY", lw.outputs["Fresnel"], w.map_range(nt, patches, 0.3, 0.7, 0.4, 1.3))
    black = nt.nodes.new("ShaderNodeValToRGB")
    black.color_ramp.elements[0].color = (0.004, 0.004, 0.006, 1.0)
    black.color_ramp.elements[1].color = (0.020, 0.022, 0.030, 1.0)
    nt.links.new(barbs, black.inputs["Fac"])
    blue = nt.nodes.new("ShaderNodeValToRGB")
    blue.color_ramp.elements[0].color = (0.006, 0.014, 0.040, 1.0)
    blue.color_ramp.elements[1].color = (0.022, 0.034, 0.110, 1.0)
    nt.links.new(patches, blue.inputs["Fac"])
    nt.links.new(w.mix_color(nt, w.map_range(nt, sheen, 0.0, 1.0, 0.0, 0.75), black.outputs["Color"],
                             blue.outputs["Color"]), bsdf.inputs["Base Color"])
    nt.links.new(w.map_range(nt, barbs, 0.3, 0.7, 0.30, 0.45), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.8
    bsdf.inputs["Coat Weight"].default_value = 0.12
    bsdf.inputs["Coat Roughness"].default_value = 0.3
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(barbs, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
