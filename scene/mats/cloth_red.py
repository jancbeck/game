"""Banner cloth: faded maroon, water-stained and mildewed, dark and wet toward the hem."""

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
    hem = w.map_range(nt, z, -2.4, -0.4, 1.0, 0.0)
    top = w.map_range(nt, z, -1.4, 0.0, 0.0, 1.0)

    weave = w.noise(nt, obj, 70.0, 4.0, 0.55)
    stain = w.noise(nt, obj, 2.5, 5.0, 0.6, seed)
    # runoff: noise squeezed along Z gives vertical streaks
    runoff = w.noise(nt, w.vm(nt, "MULTIPLY", obj, (9.0, 9.0, 1.0)).outputs[0], 1.0, 3.0, 0.55, seed)
    tone = w.lerp(nt, 0.4, weave, stain)
    base = w.ramp(nt, w.map_range(nt, tone, 0.3, 0.7), [(0.0, (0.050, 0.013, 0.015)), (1.0, (0.118, 0.028, 0.030))])

    # sun fade: dull pink-grey in streaks, strongest near the rod
    fade = w.math(nt, "MULTIPLY", w.map_range(nt, runoff, 0.45, 0.7, 0.1, 0.8), top)
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", fade, 0.7), base, (0.150, 0.082, 0.075))
    # water stains: brown tide marks in the lower half
    tide = w.math(nt, "MULTIPLY", w.map_range(nt, stain, 0.48, 0.62), w.map_range(nt, z, -2.2, -0.5, 1.0, 0.1))
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", tide, 0.75), base, (0.070, 0.045, 0.028))
    # mildew: dark grey-green specks
    mould = w.math(nt, "MULTIPLY", w.map_range(nt, w.noise(nt, obj, 14.0, 5.0, 0.65, seed), 0.60, 0.66),
                   w.map_range(nt, z, -2.4, -0.3, 1.0, 0.2))
    base = w.mix_color(nt, w.math(nt, "MULTIPLY", mould, 0.8), base, (0.030, 0.034, 0.026))
    # rain-soaked hem: much darker, filthy
    soak = w.math(nt, "MULTIPLY", hem, w.map_range(nt, stain, 0.25, 0.6, 0.55, 1.0), clamp=True)
    base = w.darken(nt, base, soak, (0.30, 0.27, 0.25))
    nt.links.new(base, bsdf.inputs["Base Color"])

    nt.links.new(w.lerp(nt, soak, 0.88, 0.5), bsdf.inputs["Roughness"])
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    bsdf.inputs["Sheen Tint"].default_value = (0.30, 0.14, 0.14, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(weave, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
