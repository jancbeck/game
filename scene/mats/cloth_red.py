"""Deep desaturated maroon banner cloth, sheened, dirtier toward the hem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(obj, sep.inputs[0])
    # banner hangs from z = 0 down to z = -2.4
    hem = w.map_range(nt, sep.outputs["Z"], -2.4, -0.3, 1.0, 0.0)

    weave = w.noise(nt, obj, 70.0, 4.0, 0.55)
    stain = w.noise(nt, obj, 2.5, 5.0, 0.6)
    tone = nt.nodes.new("ShaderNodeMix")
    tone.data_type = "FLOAT"
    tone.inputs[0].default_value = 0.4
    nt.links.new(weave, tone.inputs[2])
    nt.links.new(stain, tone.inputs[3])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.034, 0.010, 0.015, 1.0)
    ramp.color_ramp.elements[1].color = (0.082, 0.020, 0.030, 1.0)
    nt.links.new(w.map_range(nt, tone.outputs[0], 0.3, 0.7), ramp.inputs["Fac"])

    dirt = w.math(nt, "MULTIPLY", hem, w.map_range(nt, stain, 0.3, 0.65, 0.35, 1.0), clamp=True)
    nt.links.new(w.mix_color(nt, dirt, ramp.outputs["Color"], (0.022, 0.016, 0.014)),
                 bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.86
    bsdf.inputs["Sheen Weight"].default_value = 0.5
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    bsdf.inputs["Sheen Tint"].default_value = (0.42, 0.15, 0.15, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(weave, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
