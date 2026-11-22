"""Faded pale grey-ochre paint: cracked and partly flaked through to the cloth, streaked with grime, filthy toward the hem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    seed, _ = w.seed_of(nt)
    _, _, z = w.sep(nt, obj)
    hem = w.map_range(nt, z, -1.4, -0.4, 1.0, 0.0)

    flake = w.noise(nt, obj, 11.0, 6.0, 0.65, seed)
    worn = w.map_range(nt, flake, 0.54, 0.68)
    grain = w.noise(nt, obj, 80.0, 4.0, 0.55)
    blotch = w.noise(nt, obj, 4.0, 4.0, 0.6, seed)
    runoff = w.map_range(nt, w.noise(nt, w.vm(nt, "MULTIPLY", obj, (9.0, 9.0, 0.9)).outputs[0], 1.0, 4.0, 0.58, seed), 0.35, 0.65)
    paint = w.ramp(nt, grain, [(0.0, (0.190, 0.165, 0.125)), (1.0, (0.330, 0.290, 0.225))])
    # ochre-stained, blotchy paint; dirt streaks and grime toward the hem
    aged = w.mix_color(nt, w.map_range(nt, blotch, 0.4, 0.65, 0.0, 0.55), paint, (0.110, 0.090, 0.060))
    aged = w.mix_color(nt, w.math(nt, "MULTIPLY", w.math(nt, "SUBTRACT", 1.0, runoff), 0.4), aged, (0.045, 0.040, 0.032))
    aged = w.mix_color(nt, w.math(nt, "MULTIPLY", hem, 0.65), aged, (0.045, 0.038, 0.028))
    # worn through to the dark faded cloth
    nt.links.new(w.mix_color(nt, worn, aged, (0.070, 0.026, 0.032)), bsdf.inputs["Base Color"])
    nt.links.new(w.lerp(nt, hem, 0.9, 0.5), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(flake, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
