"""Shared fire-effect geometry for torch_sconce and brazier.

- flame(): smooth, tapered, curved flame tongue (material `fire`).
- sparks(): one mesh of tiny glowing flakes drifting up with the wind (material `embers`).
- smoke(): box that carries the `smoke` volume material, which shapes the plume inside it.

Everything here is visual only: no part casts a shadow, otherwise the parts would block the
point light that sits inside the fire.
"""

import math

import bmesh
import bpy
from mathutils import Vector


def _link(ob, parent):
    bpy.context.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.visible_shadow = False
    return ob


def flame(kit, mat, parent, name, base, height, radius, lean=(0.0, 0.0), twist=1.2, phase=0.0,
          flat=0.55, curl=0.18, rings=16, sides=12):
    """Tapered flame tongue, smooth shaded. The object origin is the base of the tongue.

    Elliptical rings (width `radius`, depth `flat` of it) swell near the base and shrink to a
    point. The spine leans quadratically by `lean` (meters per meter of height), curls at
    the tip by `curl` and wobbles with `phase`; the rings twist by `twist` radians.
    """
    bx = by = bz = 0.0       # mesh is built around its own base; the object sits at `base`
    verts, faces = [], []
    for i in range(rings):
        t = i / rings
        swell = 0.5 + 0.5 * math.sin(min(1.0, t / 0.22) * math.pi / 2)
        r = radius * swell * (1 - t ** 1.45) ** 0.85 * (1 - 0.16 * math.sin(7 * t + phase))
        cx = bx + lean[0] * t * t * height + curl * height * t ** 3 * math.cos(phase) \
            + 0.25 * radius * math.sin(5.5 * t + phase)
        cy = by + lean[1] * t * t * height + curl * height * t ** 3 * math.sin(phase) \
            + 0.25 * radius * math.cos(4.5 * t + phase)
        phi = twist * t
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ex, ey = r * math.cos(a), flat * r * math.sin(a)
            verts.append((cx + ex * math.cos(phi) - ey * math.sin(phi),
                          cy + ex * math.sin(phi) + ey * math.cos(phi),
                          bz + t * height))
    verts.append((bx + lean[0] * height + curl * height * math.cos(phase),
                  by + lean[1] * height + curl * height * math.sin(phase), bz + height))
    apex = len(verts) - 1
    for i in range(rings - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
    top = (rings - 1) * sides
    for k in range(sides):
        faces.append((top + k, top + (k + 1) % sides, apex))
    faces.append(tuple(range(sides))[::-1])
    ob = kit.mesh(name, verts, faces, loc=base, mat=mat, parent=parent)
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.visible_shadow = False
    return ob


def sparks(kit, mat, parent, name, rng, count, origin, height, spread, wind, size):
    """`count` tiny elongated diamonds rising from `origin`, drifting along `wind` (x, y).

    They thin out and cool with height: the per-point attribute `spark` (1 hot, 0 cold)
    drives the `embers` material, which reads it. Size is the typical length in meters.
    """
    bm = bmesh.new()
    heat = []
    ox = oy = oz = 0.0       # points are relative to the emitter; the object sits at `origin`
    for _ in range(count):
        t = rng.random() ** 1.5
        ang = rng.uniform(0, 2 * math.pi)
        rad = spread * (0.3 + t) * math.sqrt(rng.random())
        pos = Vector((ox + rad * math.cos(ang) + wind[0] * (t ** 1.4) * height,
                      oy + rad * math.sin(ang) + wind[1] * (t ** 1.4) * height,
                      oz + t * height))
        axis = Vector((wind[0] * 0.8 + rng.uniform(-0.3, 0.3),
                       wind[1] * 0.8 + rng.uniform(-0.3, 0.3), 1.0)).normalized()
        u = axis.cross(Vector((0.3, 1.0, 0.2))).normalized()
        v = axis.cross(u)
        half = size * (1.0 - 0.45 * t) * rng.uniform(0.6, 1.4) / 2
        wide = half * rng.uniform(0.35, 0.55)
        pts = [pos + axis * half, pos - axis * half, pos + u * wide, pos - u * wide,
               pos + v * wide, pos - v * wide]
        bv = [bm.verts.new(p) for p in pts]
        for a, b in ((2, 4), (4, 3), (3, 5), (5, 2)):
            bm.faces.new((bv[0], bv[a], bv[b]))
            bm.faces.new((bv[1], bv[b], bv[a]))
        heat += [(1.0 - t) ** 1.1 * rng.uniform(0.45, 1.0)] * 6
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    attr = me.attributes.new("spark", "FLOAT", "POINT")
    attr.data.foreach_set("value", heat)
    me.materials.append(mat)
    ob = _link(bpy.data.objects.new(name, me), parent)
    ob.location = origin
    return ob


WIND_YAW = 12.0       # world wind: toward +X, slightly +Y (degrees counter-clockwise from +X)


def smoke(kit, mat, parent, name, base, rise, drift, r0, r1, density, ang0=WIND_YAW, seed=0.0):
    """Smoke plume: a volume box whose `smoke` material shapes the plume inside it.

    The object origin is the base of the plume. The wind blows along world yaw `ang0`. The
    plume leaves the base at the angle atan(rise / drift) above the ground and flattens out
    to a height of `rise` meters above the base; `drift` is the distance downwind over which
    that happens (the plume is gone after about 2.7 * drift). The wind always wins: `rise` is
    capped at `drift`, so no plume leaves the base steeper than 45 degrees. `r0` and `r1` are
    the radius at the base and at the far end, `density` is the density per meter at the foot
    (about 1 is a plume that is just visible in the dark). The material spreads
    that density over the growing cross-section, so a plume that widens by 3x is about 5x
    thinner at the far end before it fades out. The mesh is a plain box big enough for the
    whole plume; the material fades to nothing before the walls, so the box never shows.

    EEVEE evaluates volumes in depth slices (`scene.eevee.volumetric_samples`). A plume thinner
    than about a slice drops out, so keep the plumes wide and set 192 samples.
    """
    rise = min(rise, drift)
    reach = 2.7 * drift + 2.4 * r1
    z0, z1 = -2.0 * r1, rise + 2.4 * r1
    verts = [(sx * reach, sy * reach, z) for z in (z0, z1) for sx, sy in
             ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = kit.mesh(name, verts, faces, loc=base, mat=mat, parent=parent)
    for key, value in (("rise", rise), ("drift", drift), ("r0", r0), ("r1", r1),
                       ("density", density), ("ang0", ang0), ("seed", seed)):
        ob[key] = float(value)
    ob.visible_shadow = False
    return ob
