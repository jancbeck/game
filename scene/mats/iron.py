"""Dark forged iron with orange-brown rust patches that dull the metal."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    info = nt.nodes.new("ShaderNodeObjectInfo")
    seed = w.math(nt, "MULTIPLY", info.outputs["Random"], 50.0)

    patch = w.noise(nt, obj, 5.0, 5.0, 0.62, seed)
    rust = w.map_range(nt, patch, 0.50, 0.70)
    fine = w.noise(nt, obj, 45.0, 6.0, 0.6, seed)

    iron = nt.nodes.new("ShaderNodeValToRGB")
    iron.color_ramp.elements[0].color = (0.040, 0.040, 0.045, 1.0)
    iron.color_ramp.elements[1].color = (0.165, 0.155, 0.150, 1.0)
    nt.links.new(fine, iron.inputs["Fac"])
    flaked = nt.nodes.new("ShaderNodeValToRGB")
    flaked.color_ramp.elements[0].color = (0.17, 0.060, 0.022, 1.0)
    flaked.color_ramp.elements[1].color = (0.44, 0.165, 0.050, 1.0)
    nt.links.new(fine, flaked.inputs["Fac"])
    nt.links.new(w.mix_color(nt, rust, iron.outputs["Color"], flaked.outputs["Color"]),
                 bsdf.inputs["Base Color"])

    nt.links.new(w.map_range(nt, rust, 0.0, 1.0, 0.88, 0.25), bsdf.inputs["Metallic"])
    base_rough = w.map_range(nt, fine, 0.3, 0.7, 0.42, 0.62)
    nt.links.new(w.math(nt, "MULTIPLY_ADD", rust, 0.25, base_rough), bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(fine, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
