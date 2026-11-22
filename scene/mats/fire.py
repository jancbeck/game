"""Flame: white-yellow core grading to orange-red tips, ragged and see-through at the edges.

Flame meshes are tall tongues, so Generated Z runs 0 at the base to 1 at the tip
whatever the mesh's own position. Heat falls with height, rises where the surface
faces the camera, and is broken up by noise that streaks upward.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    gen = tc.outputs["Generated"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(gen, sep.inputs[0])
    info = nt.nodes.new("ShaderNodeObjectInfo")
    seed = w.math(nt, "MULTIPLY", info.outputs["Random"], 30.0)

    streaks = w.noise(nt, w.vm(nt, "MULTIPLY", gen, (7.0, 7.0, 2.2)).outputs[0], 1.0, 4.0, 0.62, seed)
    facing = nt.nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5

    by_height = w.map_range(nt, sep.outputs["Z"], 0.0, 1.0, 0.78, -0.30)
    by_view = w.map_range(nt, facing.outputs["Facing"], 0.0, 1.0, 0.52, -0.22)
    by_noise = w.map_range(nt, streaks, 0.3, 0.7, -0.26, 0.26)
    heat = w.math(nt, "ADD", w.math(nt, "ADD", by_height, by_view), by_noise, clamp=True)

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, (0.75, 0.040, 0.004, 1.0)
    e1 = cr.elements.new(0.35)
    e1.color = (1.0, 0.20, 0.012, 1.0)
    e2 = cr.elements.new(0.65)
    e2.color = (1.0, 0.52, 0.045, 1.0)
    cr.elements[3].position, cr.elements[3].color = 1.0, (1.0, 0.88, 0.34, 1.0)
    nt.links.new(heat, ramp.inputs["Fac"])

    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(w.map_range(nt, heat, 0.0, 1.0, 0.9, 3.3), bsdf.inputs["Emission Strength"])

    # opaque where the surface faces the camera, ragged and clear at the silhouette and tip
    a_view = w.map_range(nt, facing.outputs["Facing"], 0.0, 1.0, 1.5, -0.25)
    a_tip = w.map_range(nt, sep.outputs["Z"], 0.5, 1.0, 0.0, -0.9)
    alpha = w.math(nt, "ADD", w.math(nt, "ADD", a_view, a_tip), by_noise, clamp=True)
    nt.links.new(alpha, bsdf.inputs["Alpha"])
