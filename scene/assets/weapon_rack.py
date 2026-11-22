"""Guard post weapon rack under its own small roof: spears, a bill and shields, out of the rain.

Footprint 1.6 m wide (X) by 0.9 m deep (Y), 2.7 m at the roof's high edge. The wall side is +Y
and the front faces -Y, so place it with its back 0.45 m from the wall (rot_z 0 against a wall
that faces south). Origin is the center of the footprint on the ground.

Four posts carry a plank roof that slopes down toward the front, with a fascia board along the
eave. Two rails run along the back: the upper one at 1.45 m is what the spears lean on, and a foot
board on the ground keeps their butts from sliding. Five spears of slightly different length and
lean stand in the left bay with an iron-headed bill beside them. A round shield hangs from a peg in
the right bay and a second one leans against the front, resting on its rim. Straps, the socket
rings of the heads and the shield bosses are iron; the shield faces are faded paint that has
chipped back to the planks.
"""

import math

import bpy

POST_X = 0.62            # posts stand at x = +-POST_X
FRONT_Y, REAR_Y = -0.38, 0.40
ROOF_FRONT = (-0.62, 2.42)       # (y, z) of the eave
ROOF_REAR = (0.47, 2.70)         # (y, z) at the wall
RAIL_Y = 0.33
RAIL_Z = 1.45
SPEAR_FOOT_Y = 0.166
SPEAR_TILT = 4.5         # degrees, tops lean toward the wall


def _paint(name, color):
    """Faded paint over bare planks: noise decides where the paint has chipped off."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.40, (0.075, 0.055, 0.04, 1.0)    # bare, wet wood
    cr.elements[1].position, cr.elements[1].color = 0.52, (*color, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Specular IOR Level"].default_value = 0.15
    return mat


def _slab(kit, name, poly, thick, mat, parent, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0):
    """Closed prism from a 2D outline in the XZ plane, `thick` deep along Y (centered)."""
    n = len(poly)
    t0, t1 = -thick / 2, thick / 2
    verts = [(x, t0, z) for x, z in poly] + [(x, t1, z) for x, z in poly]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return kit.mesh(name, verts, faces, loc=loc, rot_deg=rot, mat=mat, parent=parent, bevel=bevel)


def _blade(kit, mat, parent, name, z0, length=0.27, width=0.046, thick=0.012):
    """Leaf-shaped spear blade with a diamond cross-section, widest a third of the way up."""
    rings = [(0.0, 0.017, 0.017), (0.30, width / 2, thick / 2), (0.75, width * 0.28, thick * 0.35)]
    verts, faces = [], []
    for t, hx, hy in rings:
        z = z0 + t * length
        verts += [(hx, 0, z), (0, hy, z), (-hx, 0, z), (0, -hy, z)]
    tip = len(verts)
    verts.append((0, 0, z0 + length))
    for r in range(len(rings) - 1):
        a, b = r * 4, (r + 1) * 4
        for k in range(4):
            faces.append((a + k, a + (k + 1) % 4, b + (k + 1) % 4, b + k))
    last = (len(rings) - 1) * 4
    for k in range(4):
        faces.append((last + k, last + (k + 1) % 4, tip))
    faces.append((3, 2, 1, 0))
    return kit.mesh(name, verts, faces, mat=mat, parent=parent)


def _spear(kit, mats, rng, parent, name, x, length):
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    g = kit.group(name, (x + j(0.01), SPEAR_FOOT_Y + j(0.02), 0.0), parent=parent)
    g.rotation_euler = (math.radians(-SPEAR_TILT + j(1.2)), math.radians(j(1.5)), 0)
    kit.cylinder(f"{name}_shaft", 0.0155, length, (0, 0, length / 2), mat=mats["wood_old"], segments=8,
                 radius_top=0.0135, parent=g)
    kit.cylinder(f"{name}_socket", 0.021, 0.09, (0, 0, length + 0.01), mat=mats["iron"], segments=8,
                 radius_top=0.017, bevel=0.002, parent=g)
    _blade(kit, mats["iron"], g, f"{name}_blade", length + 0.045)
    # a worn grip band of rope-wrapped leather at hand height
    kit.cylinder(f"{name}_grip", 0.0185, 0.16, (0, 0, 1.12 + j(0.1)), mat=mats["burlap"], segments=8, parent=g)
    return g


def _bill(kit, mats, rng, parent, name, x, length):
    g = kit.group(name, (x, SPEAR_FOOT_Y + 0.005, 0.0), parent=parent)
    g.rotation_euler = (math.radians(-SPEAR_TILT - 0.5), math.radians(1.0), 0)
    kit.cylinder(f"{name}_shaft", 0.0165, length, (0, 0, length / 2), mat=mats["wood_old"], segments=8,
                 radius_top=0.015, parent=g)
    kit.cylinder(f"{name}_socket", 0.023, 0.14, (0, 0, length + 0.02), mat=mats["iron"], segments=8,
                 radius_top=0.019, bevel=0.002, parent=g)
    # hooked blade with a back spike, in the XZ plane
    outline = [(-0.015, 0.0), (0.02, 0.0), (0.075, 0.10), (0.085, 0.21), (0.055, 0.30), (0.02, 0.27),
               (0.012, 0.19), (-0.014, 0.12)]
    _slab(kit, f"{name}_blade", outline, 0.011, mats["iron"], g, loc=(0, 0, length + 0.09), bevel=0.001)
    _slab(kit, f"{name}_spike", [(-0.012, 0.0), (0.012, 0.0), (0.0, 0.2)], 0.012, mats["iron"], g,
          loc=(0, 0, length + 0.09 + 0.28))
    _slab(kit, f"{name}_hook", [(-0.012, 0.0), (-0.012, 0.05), (-0.07, 0.11), (-0.085, 0.07), (-0.04, 0.0)],
          0.011, mats["iron"], g, loc=(0, 0, length + 0.16))
    return g


def _shield(kit, mats, rng, parent, name, loc, rot, radius, paint):
    """Round plank shield: painted face, iron rim and boss, leather grip strap at the back."""
    g = kit.group(name, loc, parent=parent)
    g.rotation_euler = tuple(math.radians(a) for a in rot)
    # the disc axis is the group's Y axis and the painted face looks toward -Y, the front of the rack
    kit.cylinder(f"{name}_face", radius, 0.028, (0, 0, 0), rot_deg=(90, 0, 0), mat=paint, segments=28,
                 bevel=0.003, parent=g)
    kit.torus(f"{name}_rim", radius, 0.011, (0, -0.002, 0), rot_deg=(90, 0, 0), mat=mats["iron"],
              major_segments=28, minor_segments=5, parent=g)
    kit.sphere(f"{name}_boss", 0.07, (0, -0.02, 0), scale=(1, 0.45, 1), mat=mats["iron"], segments=12, parent=g)
    # two plank seams across the face
    for k, dx in enumerate((-0.12, 0.12)):
        kit.box(f"{name}_seam_{k}", (0.006, 0.004, radius * 1.7), (dx * radius / 0.34, -0.015, 0),
                mat=mats["wood_dark"], parent=g)
    kit.box(f"{name}_grip", (0.18, 0.03, 0.035), (0, 0.03, 0), mat=mats["wood_dark"], parent=g)
    return g


def _frame(kit, mats, rng, root):
    wd, wo, iron = mats["wood_dark"], mats["wood_old"], mats["iron"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    for sx in (-1, 1):
        x = sx * POST_X
        for name, y, top in (("front", FRONT_Y, 2.36), ("rear", REAR_Y, 2.62)):
            kit.beam(f"{name}_post_{sx}", (x, y, 0.0), (x + j(0.01), y + j(0.01), top), (0.10, 0.10), wd,
                     bevel=0.008, parent=root)
            kit.box(f"{name}_pad_{sx}", (0.22, 0.22, 0.08), (x, y, 0.03), (0, 0, j(8)), mats["stone_wall"],
                    bevel=0.02, parent=root)
        # knee brace from the front post up to the eave beam
        kit.beam(f"brace_{sx}", (x, FRONT_Y, 1.75), (x, FRONT_Y + 0.42, 2.34), (0.06, 0.06), wo, bevel=0.005,
                 parent=root)
    # eave beam and wall plate carry the rafters
    kit.beam("eave_beam", (-POST_X - 0.1, FRONT_Y, 2.34), (POST_X + 0.1, FRONT_Y, 2.34), (0.10, 0.12), wd,
             bevel=0.008, parent=root)
    kit.beam("rear_beam", (-POST_X - 0.1, REAR_Y, 2.58), (POST_X + 0.1, REAR_Y, 2.58), (0.10, 0.12), wd,
             bevel=0.008, parent=root)
    # the rails the weapons lean on, and the foot board on the ground
    kit.beam("rail_upper", (-POST_X, RAIL_Y, RAIL_Z), (POST_X, RAIL_Y, RAIL_Z), (0.09, 0.07), wd, bevel=0.006,
             parent=root)
    kit.beam("rail_lower", (-POST_X, RAIL_Y, 0.52), (POST_X, RAIL_Y, 0.52), (0.07, 0.06), wd, bevel=0.006,
             parent=root)
    kit.box("foot_board", (1.3, 0.22, 0.05), (0.0, SPEAR_FOOT_Y, 0.025), mat=wo, bevel=0.006, parent=root)
    # iron straps where the rails meet the rear posts
    for sx in (-1, 1):
        kit.box(f"rail_strap_{sx}", (0.12, 0.012, 0.05), (sx * POST_X, RAIL_Y - 0.035, RAIL_Z), mat=iron,
                parent=root)


def _roof(kit, mats, rng, root):
    wd, wo = mats["wood_dark"], mats["wood_old"]
    j = lambda a: kit.jitter(rng, a)  # noqa: E731
    (y0, z0), (y1, z1) = ROOF_FRONT, ROOF_REAR
    length = math.hypot(y1 - y0, z1 - z0)
    ang = math.degrees(math.atan2(z1 - z0, y1 - y0))
    ym, zm = (y0 + y1) / 2, (z0 + z1) / 2
    for x in (-0.66, -0.22, 0.22, 0.66):
        kit.box(f"rafter_{x}", (0.06, length, 0.07), (x, ym, zm - 0.05), (ang, 0, 0), wd, bevel=0.005, parent=root)
    planks = 7
    pw = 1.62 / planks
    for k in range(planks):
        x = -0.81 + pw * (k + 0.5)
        kit.box(f"roof_plank_{k}", (pw - 0.012, length + 0.04 + j(0.05), 0.026),
                (x, ym + j(0.01), zm + 0.0 + j(0.004)), (ang + j(0.8), j(0.6), j(0.8)),
                wo if k % 3 else wd, bevel=0.004, parent=root)
    # cross battens on top hold the planks down; a fascia board closes the eave
    for t in (0.25, 0.7):
        kit.box(f"batten_{t}", (1.64, 0.05, 0.022), (0, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t + 0.026),
                (ang, 0, 0), wd, bevel=0.003, parent=root)
    kit.box("fascia", (1.62, 0.022, 0.13), (0, y0 - 0.005, z0 - 0.04), mat=wd, bevel=0.004, parent=root)


def build(kit, mats, rng):
    root = kit.group("weapon_rack")
    _frame(kit, mats, rng, root)
    _roof(kit, mats, rng, root)

    # five spears in the left bay, an uneven row; the bill stands to their right
    for k in range(5):
        _spear(kit, mats, rng, root, f"spear_{k}", -0.50 + 0.12 * k, 2.02 + rng.uniform(-0.06, 0.06))
    _bill(kit, mats, rng, root, "bill", 0.12, 1.80)

    red, blue = _paint("shield_red", (0.13, 0.03, 0.025)), _paint("shield_blue", (0.035, 0.065, 0.09))
    # one shield hung from a peg in the right bay, one leaning on its rim in front of it
    kit.cylinder("peg", 0.014, 0.09, (0.40, RAIL_Y - 0.06, 1.52), rot_deg=(90, 0, 0), mat=mats["iron"],
                 segments=6, parent=root)
    _shield(kit, mats, rng, root, "shield_hung", (0.40, RAIL_Y - 0.10, 1.20), (0, 0, kit.jitter(rng, 4)), 0.27,
            red)
    kit.box("shield_strap", (0.025, 0.012, 0.16), (0.40, RAIL_Y - 0.092, 1.44), mat=mats["burlap"], parent=root)
    lean = 20.0
    r = 0.25
    _shield(kit, mats, rng, root, "shield_leaning", (0.36, -0.12, r * math.cos(math.radians(lean)) + 0.045),
            (-lean, 0, kit.jitter(rng, 10)), r, blue)
    return root
