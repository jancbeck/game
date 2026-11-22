"""Faded bone-grey paint: cracked, worn through to the cloth, stained, filthy toward the hem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    seed, _ = w.seed_of(nt)
    _, _, z = w.sep(nt, obj)
    hem = w.map_range(nt, z, -1.3, -0.45, 0.85, 0.0)

    flake = w.noise(nt, obj, 12.0, 6.0, 0.65, seed)
    worn = w.map_range(nt, flake, 0.50, 0.66)
    grain = w.noise(nt, obj, 80.0, 4.0, 0.55)
    blotch = w.noise(nt, obj, 4.0, 4.0, 0.6, seed)
    paint = w.ramp(nt, grain, [(0.0, (0.200, 0.180, 0.150)), (1.0, (0.360, 0.325, 0.270))])
    # yellowed, blotchy paint; grime and rain toward the hem
    aged = w.mix_color(nt, w.map_range(nt, blotch, 0.4, 0.65, 0.0, 0.7), paint, (0.130, 0.105, 0.070))
    aged = w.mix_color(nt, hem, aged, (0.050, 0.040, 0.030))
    # worn through to the dark red cloth
    nt.links.new(w.mix_color(nt, worn, aged, (0.085, 0.024, 0.026)), bsdf.inputs["Base Color"])
    nt.links.new(w.lerp(nt, hem, 0.88, 0.55), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(flake, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
