"""Banner cloth: faded muted crimson, sun-bleached in streaks, grimy, dark and wet in the lower half, muddy hem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood as w  # noqa: E402


def build(mat, nt, bsdf):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    seed, _ = w.seed_of(nt)
    _, _, z = w.sep(nt, obj)
    # banner hangs from z = 0 down to z = -2.4
    hem = w.map_range(nt, z, -2.4, -0.5, 1.0, 0.0)           # 1 at the hem
    top = w.map_range(nt, z, -1.5, 0.0, 0.0, 1.0)            # 1 at the rod

    weave = w.noise(nt, obj, 70.0, 4.0, 0.55)
    stain = w.noise(nt, obj, 2.5, 5.0, 0.6, seed)
    # runoff: noise squeezed along Z gives vertical streaks
    runoff = w.noise(nt, w.vm(nt, "MULTIPLY", obj, (9.0, 9.0, 0.9)).outputs[0], 1.0, 4.0, 0.58, seed)
    runoff = w.map_range(nt, runoff, 0.35, 0.65)
    tone = w.lerp(nt, 0.4, weave, stain)
    base = w.ramp(nt, w.map_range(nt, tone, 0.3, 0.7), [(0.0, (0.060, 0.016, 0.022)), (1.0, (0.140, 0.034, 0.044))])

    # sun bleach: long pale pink-grey streaks, strongest near the rod
    bleach = w.math(nt, "MULTIPLY", w.math(nt, "MULTIPLY_ADD", runoff, 0.8, 0.1), w.math(nt, "MULTIPLY_ADD", top, 0.7, 0.3))
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", bleach, 0.65), base, (0.190, 0.085, 0.095))
    # grime: dark runoff streaks down the whole cloth
    soot = w.math(nt, "MULTIPLY", w.map_range(nt, w.math(nt, "SUBTRACT", 1.0, runoff), 0.4, 0.9), 0.45)
    base = w.mix_color(nt, soot, base, (0.026, 0.012, 0.015))
    # water stains: brown tide marks in the lower half
    tide = w.math(nt, "MULTIPLY", w.map_range(nt, stain, 0.45, 0.60), w.map_range(nt, z, -2.2, -0.4, 1.0, 0.1))
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", tide, 0.4), base, (0.055, 0.026, 0.024))
    # mildew: dark grey-green specks
    mould = w.math(nt, "MULTIPLY", w.map_range(nt, w.noise(nt, obj, 14.0, 5.0, 0.65, seed), 0.58, 0.64),
                   w.map_range(nt, z, -2.4, -0.3, 1.0, 0.2))
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", mould, 0.8), base, (0.028, 0.032, 0.024))
    # soaked lower half: dark and wet, darkest at the hem
    wet = w.math(nt, "MULTIPLY", w.map_range(nt, z, -2.4, -0.3, 1.0, 0.0), w.map_range(nt, stain, 0.2, 0.55, 0.7, 1.0), clamp=True)
    wet = w.math(nt, "MAXIMUM", wet, w.map_range(nt, w.noise(nt, obj, 3.0, 3.0, 0.55, seed), 0.55, 0.7, 0.0, 0.45))
    base = w.darken(nt, base, w.math(nt, "MULTIPLY", wet, 0.85), (0.34, 0.26, 0.27))
    # muddy hem: ragged band of floor mud splashed up the bottom
    ragged = w.noise(nt, obj, 6.0, 4.0, 0.6, seed)
    mud = w.map_range(nt, w.math(nt, "ADD", w.math(nt, "MULTIPLY", hem, 1.3), w.math(nt, "MULTIPLY", ragged, 0.45)), 1.05, 1.35)
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", mud, 0.6), base, (0.048, 0.034, 0.028))
    nt.links.new(base, bsdf.inputs["Base Color"])

    nt.links.new(w.lerp(nt, wet, 0.9, 0.45), bsdf.inputs["Roughness"])
    bsdf.inputs["Sheen Weight"].default_value = 0.12
    bsdf.inputs["Sheen Roughness"].default_value = 0.5
    bsdf.inputs["Sheen Tint"].default_value = (0.22, 0.14, 0.14, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(weave, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
