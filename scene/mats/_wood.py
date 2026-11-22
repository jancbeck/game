"""Shared wood recipe for wood_old, wood_dark and door_wood.

Boards, posts and beams point along different local axes, so one fixed grain
axis would be wrong on some parts. The shader works out the long axis itself:

- Generated coordinates run 0..1 over the object's bounding box and Object
  coordinates are meters, so |object| / |generated - 0.5| is the box size on each
  axis (clamped so the centre lines stay finite).
- The axis along the face normal is dropped, and the longest remaining axis wins.
  Weights are raised to a power so the choice is sharp but blends at ties.
- The weights set how much the noise is stretched along each axis: low frequency
  along the grain, high frequency across it.

The same size estimate gives the distance to each face, which drives optional
worn, lighter edges (`edge_amount` above zero). Merged meshes share one bounding
box, so there the grain falls back to horizontal and the edge wear sits on the
outer corners only.
"""

import bpy


def vm(nt, op, *args):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    for i, a in enumerate(args):
        if a is None:
            continue
        if isinstance(a, bpy.types.NodeSocket):
            nt.links.new(a, n.inputs[i])
        else:
            n.inputs[i].default_value = tuple(a) if isinstance(a, (tuple, list)) else (a, a, a)
    return n


def math(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def map_range(nt, value, lo, hi, to_lo=0.0, to_hi=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.inputs["From Min"].default_value = lo
    m.inputs["From Max"].default_value = hi
    m.inputs["To Min"].default_value = to_lo
    m.inputs["To Max"].default_value = to_hi
    nt.links.new(value, m.inputs["Value"])
    return m.outputs["Result"]


def mix_color(nt, fac, a, b, blend="MIX"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    for idx, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, m.inputs[idx])
        elif idx == 0:
            m.inputs[idx].default_value = v
        else:
            m.inputs[idx].default_value = (*v, 1.0)
    return m.outputs[2]


def noise(nt, vec, scale, detail, roughness=0.55, w=None):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = "4D" if w is not None else "3D"
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    nt.links.new(vec, n.inputs["Vector"])
    if w is not None:
        nt.links.new(w, n.inputs["W"])
    return n.outputs["Fac"]


def build(nt, bsdf, *, dark, light, rough, bump, edge=(0.0, 0.0, 0.0), edge_amount=0.0,
          along=3.0, across=30.0, blotch=2.2, edge_width=0.03):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    obj, gen, nrm = tc.outputs["Object"], tc.outputs["Generated"], tc.outputs["Normal"]
    info = nt.nodes.new("ShaderNodeObjectInfo")
    rnd = info.outputs["Random"]

    # bounding-box size per axis, and which axes lie in the face plane
    half = vm(nt, "MAXIMUM", vm(nt, "ABSOLUTE", vm(nt, "SUBTRACT", gen, 0.5).outputs[0]).outputs[0], 0.004)
    size = vm(nt, "DIVIDE", vm(nt, "ABSOLUTE", obj).outputs[0], half.outputs[0])
    in_plane = vm(nt, "MAXIMUM",
                  vm(nt, "MULTIPLY_ADD", vm(nt, "ABSOLUTE", nrm).outputs[0], -1.6,
                     (1.0, 1.0, 0.85)).outputs[0], 0.0)
    score = vm(nt, "POWER", vm(nt, "MULTIPLY", size.outputs[0], in_plane.outputs[0]).outputs[0], 3.0)
    total = vm(nt, "DOT_PRODUCT", score.outputs[0], (1.0, 1.0, 1.0))
    weight = vm(nt, "DIVIDE", score.outputs[0], total.outputs["Value"])

    # grain noise: frequency `along` on the long axis, `across` on the other two
    freq = vm(nt, "MULTIPLY_ADD", weight.outputs[0], -(across - along), across)
    stretched = vm(nt, "MULTIPLY", obj, freq.outputs[0])
    seed = math(nt, "MULTIPLY", rnd, 40.0)
    grain = noise(nt, stretched.outputs[0], 1.0, 4.0, 0.6, seed)
    stain = noise(nt, obj, blotch, 3.0, 0.6, seed)
    mixed = nt.nodes.new("ShaderNodeMix")
    mixed.data_type = "FLOAT"
    mixed.inputs[0].default_value = 0.35
    nt.links.new(grain, mixed.inputs[2])
    nt.links.new(stain, mixed.inputs[3])
    t = mixed.outputs[0]

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*dark, 1.0)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (*light, 1.0)
    nt.links.new(t, ramp.inputs["Fac"])
    base = ramp.outputs["Color"]

    if edge_amount:
        # worn edges: distance to the nearest in-plane face
        dist = vm(nt, "MULTIPLY", size.outputs[0],
                  vm(nt, "SUBTRACT", (0.5, 0.5, 0.5), half.outputs[0]).outputs[0])
        near = vm(nt, "MAXIMUM",
                  vm(nt, "MULTIPLY_ADD", dist.outputs[0], -1.0 / edge_width, 1.0).outputs[0], 0.0)
        edge_raw = vm(nt, "DOT_PRODUCT", near.outputs[0], in_plane.outputs[0])
        edge_fac = map_range(nt, edge_raw.outputs["Value"], 0.0, 1.0, 0.0, edge_amount)
        base = mix_color(nt, edge_fac, base, edge)
    nt.links.new(base, bsdf.inputs["Base Color"])

    nt.links.new(map_range(nt, t, 0.3, 0.7, rough[1], rough[0]), bsdf.inputs["Roughness"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 1.0
    b.inputs["Distance"].default_value = bump
    nt.links.new(t, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
