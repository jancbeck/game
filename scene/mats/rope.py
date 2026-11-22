"""Hemp rope: twisted strands as slanted stripes, plus loose fibre."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(obj, sep.inputs[0])
    # angle about local Z (round the rope, or along a coil) and height give a helix
    angle = nt.nodes.new("ShaderNodeMath")
    angle.operation = "ARCTAN2"
    nt.links.new(sep.outputs["Y"], angle.inputs[0])
    nt.links.new(sep.outputs["X"], angle.inputs[1])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(w.math(nt, "MULTIPLY", angle.outputs[0], 1.2), comb.inputs["X"])
    nt.links.new(w.math(nt, "MULTIPLY", sep.outputs["Z"], 4.0), comb.inputs["Y"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.wave_profile = "TRI"
    wave.inputs["Scale"].default_value = 1.0
    wave.inputs["Distortion"].default_value = 0.0
    nt.links.new(comb.outputs[0], wave.inputs["Vector"])

    fibre = w.noise(nt, obj, 140.0, 3.0, 0.6)
    strands = nt.nodes.new("ShaderNodeMix")
    strands.data_type = "FLOAT"
    strands.inputs[0].default_value = 0.35
    nt.links.new(wave.outputs["Fac"], strands.inputs[2])
    nt.links.new(fibre, strands.inputs[3])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.150, 0.110, 0.065, 1.0)
    ramp.color_ramp.elements[1].color = (0.460, 0.350, 0.200, 1.0)
    nt.links.new(strands.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Specular IOR Level"].default_value = 0.2

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.006
    nt.links.new(strands.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
