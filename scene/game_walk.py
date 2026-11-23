"""Walkable surfaces, exits and navmesh links of the game, from the real asset geometry.

walk.glb holds only surfaces a person can stand on, with the obstacle footprints already cut out
(no agent radius applied):

- the courtyard floor (plan platform at z = 0) minus the wall and tower boxes and the footprint
  hulls of the props in the body band (export_game.obstacle_hulls);
- the gate passage from the arch to the barred leaves (gate_door.DOOR_Y);
- the wall stair's 24 treads and its landing at 6.0 m (assets/wall_stair.py), and the strip of
  the west curtain's wall-walk between the landing and the NW tower door;
- the gallows stair's 6 treads and its deck at 1.6 m, without the two posts (assets/gallows.py).

Stairs are treads, so a navmesh needs a step height of at least the riser (0.25 m wall stair,
0.23 m gallows). `links` join the foot and the top of each stair for runtimes that would rather
link than climb.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from assets import gallows as G
from assets import gate_door as GD
from assets import wall_stair as WS

# door openings in the floor that are cut out of the walls (x0, x1, y0, y1) in world metres
GATE_X = (-1.15 - GD.HALF + 0.05, -1.15 + GD.HALF - 0.05)


def _prop(plan, key):
    p = plan["props"][key]
    return Matrix.Translation((*p["pos"], 0.0)) @ Matrix.Rotation(math.radians(p.get("rot_z", 0)), 4, "Z")


def _quad(bm, m, x0, x1, y0, y1, z):
    vs = [bm.verts.new(m @ Vector((x, y, z))) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    f = bm.faces.new(vs)
    if f.normal.z < 0:
        f.normal_flip()
    return f


def _slab(name, poly, z0, z1, coll):
    """Closed prism over a polygon, for booleans."""
    n = len(poly)
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _boolean(target, cutters, op):
    for i, c in enumerate(cutters):
        mod = target.modifiers.new(f"b{i}", "BOOLEAN")
        mod.operation = op
        mod.solver = "EXACT"
        mod.object = c
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=mod.name)


def floor(plan, walls, hulls, coll):
    """Courtyard floor: the platform slab minus walls and prop footprints, plus the gate passage."""
    poly = plan["platform"]["polygon"]
    slab = _slab("walk_floor", poly, -0.2, 0.0, coll)
    gate_y1 = 3.0 + GD.DOOR_Y - 0.05
    cut = [_slab(f"cut_{n}", p, -1, 2, coll) for n, p in walls]
    cut += [_slab(f"cut_{n}", h, -1, 2, coll) for n, h, _ in hulls]
    # the guardroom door case: two jambs standing 0.62 m out from the NE tower's face
    for x0, x1 in ((3.15, 3.6), (4.6, 5.05)):
        cut.append(_slab("cut_door_jamb", [(x0, 1.98), (x1, 1.98), (x1, 2.6), (x0, 2.6)], -1, 2, coll))
    _boolean(slab, cut, "DIFFERENCE")
    passage = _slab("walk_passage", [(GATE_X[0], 2.9), (GATE_X[1], 2.9), (GATE_X[1], gate_y1),
                                     (GATE_X[0], gate_y1)], -0.2, 0.0, coll)
    _boolean(slab, [passage], "UNION")
    for c in cut + [passage]:
        bpy.data.objects.remove(c)
    # keep the top faces only
    bm = bmesh.new()
    bm.from_mesh(slab.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.9 or f.calc_center_median().z < -0.01],
                     context="FACES")
    # keep the courtyard: the platform's strips outside the walls (west ledge, bridge abutment, the
    # ground south of the parapet) are not connected to it
    bm.faces.ensure_lookup_table()
    comp, seen = [], set()
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, part = [f], []
        seen.add(f.index)
        while stack:
            c = stack.pop()
            part.append(c)
            for e in c.edges:
                for o in e.link_faces:
                    if o.index not in seen:
                        seen.add(o.index)
                        stack.append(o)
        comp.append(part)
    keep = max(comp, key=lambda p: sum(f.calc_area() for f in p))
    keep_ids = {f.index for f in keep}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep_ids], context="FACES")
    bm.to_mesh(slab.data)
    bm.free()
    return slab, gate_y1


def stairs(plan, coll):
    """Wall stair, landing and wall-walk strip; gallows treads and deck. One mesh."""
    bm = bmesh.new()
    links = []
    # wall stair: tread k (1..24) has its top at k * RISE; the 24th tread is the landing
    m = _prop(plan, "wall_stair")
    for k in range(1, WS.RISERS + 1):
        x_a = WS.RISER_X[k - 1] - WS.NOSE
        x_b = WS.RISER_X[k] if k < WS.RISERS else WS.X1
        _quad(bm, m, x_a, x_b, WS.Y_OPEN, WS.Y_WALL, WS.RISE * k)
    top = WS.RISE * WS.RISERS
    links.append(dict(**{"from": m @ Vector((WS.RISER_X[0] - 0.3, 0.0, 0.0)),
                         "to": m @ Vector(((WS.RISER_X[-1] + WS.X1) / 2, 0.0, top))}, kind="stair"))
    # wall-walk of the west curtain from the landing to the NW tower door: inside the parapet
    # (merlon depth) and up to the door case, whose opening reaches the tower face
    land = [m @ Vector((x, y, top)) for x in (WS.RISER_X[-1], WS.X1) for y in (WS.Y_OPEN, WS.Y_WALL)]
    wx1 = min(v.x for v in land)                    # the curtain's inner face
    wx0 = wx1 - 2.0 + plan["merlon"]["depth"]
    y_top = max(v.y for v in land)                  # the tower face
    case_y = y_top - 0.62
    _quad(bm, Matrix(), wx0, wx1, y_top - 1.6, case_y, top)
    door_x = plan["mounted"]["lit_door#2"]["pos"][0]
    _quad(bm, Matrix(), door_x - 0.48, door_x + 0.48, case_y, y_top - 0.05, top)

    # gallows: treads 1..6 west of the deck, then the deck without the two posts
    m = _prop(plan, "gallows")
    for i in range(1, G.STAIR_STEPS):
        xc = -G.HX - (6.5 - i) * G.STAIR_RUN
        _quad(bm, m, xc - G.STAIR_RUN / 2, xc + G.STAIR_RUN / 2, G.STAIR_Y - G.STAIR_W / 2,
              G.STAIR_Y + G.STAIR_W / 2, i * G.STAIR_RISE)
    deck = bmesh.new()
    xs = [-G.HX, -G.POST_X - G.POST_W / 2, -G.POST_X + G.POST_W / 2, G.POST_X - G.POST_W / 2,
          G.POST_X + G.POST_W / 2, G.HX]
    ys = [-G.HY, G.POST_Y - G.POST_W / 2, G.POST_Y + G.POST_W / 2, G.HY]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            post = i in (1, 3) and j == 1
            if not post:
                _quad(bm, m, xs[i], xs[i + 1], ys[j], ys[j + 1], G.DECK_TOP)
    deck.free()
    foot = -G.HX - 6 * G.STAIR_RUN
    links.append(dict(**{"from": m @ Vector((foot - 0.3, G.STAIR_Y, 0.0)),
                         "to": m @ Vector((-G.HX + 0.4, G.STAIR_Y, G.DECK_TOP))}, kind="stair"))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    me = bpy.data.meshes.new("walk_stairs")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("walk_stairs", me)
    coll.objects.link(ob)
    return ob, links, dict(nw_door=(door_x, y_top - 0.25, top))


def exits(plan, gate_y1, nw_door):
    shed = plan["props"]["shed"]["pos"]
    stable = plan["props"]["stable"]["pos"]
    guard = plan["mounted"]["lit_door"]["pos"]
    return [
        dict(id="gate_out", pos=(-1.15, gate_y1 - 0.25, 0.0), label="Out to the road", target="road"),
        dict(id="guardroom_door", pos=(guard[0], guard[1] - 0.75, 0.0), label="Guardroom", target="guardroom"),
        dict(id="cookhouse", pos=(shed[0] + 0.6, shed[1] - 2.15 - 0.35, 0.0), label="Cookhouse", target="cookhouse"),
        dict(id="nw_tower_door", pos=nw_door, label="North-west tower", target="nw_tower"),
        dict(id="stable", pos=(stable[0] - 2.0, stable[1], 0.0), label="Stable", target="stable"),
    ]
