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

    by_height = w.map_range(nt, sep.outputs["Z"], 0.0, 1.0, 0.58, -0.42)
    by_view = w.map_range(nt, facing.outputs["Facing"], 0.0, 1.0, 0.36, -0.22)
    by_noise = w.map_range(nt, streaks, 0.3, 0.7, -0.26, 0.26)
    heat = w.math(nt, "ADD", w.math(nt, "ADD", by_height, by_view), by_noise, clamp=True)

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, (0.75, 0.12, 0.0, 1.0)
    for pos, col in ((0.28, (1.0, 0.28, 0.0, 1.0)), (0.55, (1.0, 0.48, 0.02, 1.0)),
                     (0.78, (1.0, 0.66, 0.06, 1.0))):
        cr.elements.new(pos).color = col
    cr.elements[4].position, cr.elements[4].color = 1.0, (1.0, 0.85, 0.25, 1.0)
    nt.links.new(heat, ramp.inputs["Fac"])

    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(w.map_range(nt, heat, 0.0, 1.0, 0.45, 1.8), bsdf.inputs["Emission Strength"])

    # opaque where the surface faces the camera, ragged and clear at the silhouette and tip
    a_view = w.map_range(nt, facing.outputs["Facing"], 0.0, 1.0, 2.2, -0.45)
    a_tip = w.map_range(nt, sep.outputs["Z"], 0.55, 1.0, 0.0, -0.85)
    alpha = w.math(nt, "ADD", w.math(nt, "ADD", a_view, a_tip), by_noise, clamp=True)
    nt.links.new(alpha, bsdf.inputs["Alpha"])
