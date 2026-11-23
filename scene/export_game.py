"""Export the courtyard for the real-time game in game/: camera, layers, flipbooks, walkable space.

Three steps, each its own Blender run (the two renders take long and use the GPU):

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B --background --python scene/game_layers.py       # Cycles frame, light groups, depth, masks
    $B --background --python scene/game_flipbooks.py    # flames, smoke, embers, ground mist
    $B --background --python scene/game_views.py -- --view ids|wide|tiles   # zoom views, hotspot ids
    $B --background --python scene/export_game.py       # data; merges the steps above

The first steps write their file lists to game/build/layers.json, flipbooks.json and
view_<view>.json; the fire flipbooks of game/build/fire_flipbooks.json replace entries by id.
This script builds the scene with the game camera (scene/game_frame.py) and writes:

  game/assets/proxy.glb        invisible proxy geometry: walls (the gate passage open), prop obstacles,
                               the floor
  game/assets/walk.glb         walkable surfaces only, one material per surface type (scene/game_walk.py)
  game/assets/crow.glb         one crow with body, head, tail, wing_l and wing_r nodes
  game/data/scene.json         camera, depth, layers, masks, views, flipbooks, crows, walk, lights
  game/data/hotspots.json      interactable objects: name, look text, click volume, stand point

Coordinates. plan.json and Blender are Z-up: X east, Y north, Z up. Godot is Y-up with -Z
forward. Every point and direction goes through the same rotation as the glTF exporter uses:

    godot (x, y, z) = blender (x, z, -y)

so north is Godot -Z, and the glTF files, the camera, the lights and the hotspots share one frame.
"""

import argparse
import json
import math
import shutil
import struct
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import tessellate_polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scene"))

import anim_crows  # noqa: E402
import build_scene as bs  # noqa: E402
import game_frame as gf  # noqa: E402
import game_walk  # noqa: E402

GAME = ROOT / "game"

# Blender Z-up -> Godot Y-up, the same rotation the glTF exporter applies (+Y up, -Z forward)
TO_GODOT = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def g(v):
    """Blender point or direction -> Godot [x, y, z]."""
    return [round(c, 5) for c in TO_GODOT @ Vector(v)]


# body band for obstacles: anything with geometry between these heights blocks walking
BAND = (0.25, 1.8)
# props that do not block walking (flat, scene-wide or covered by the wall boxes)
NOT_OBSTACLES = {"grate", "drips", "ground_mist", "ground_dressing", "age_dressing", "road", "debris",
                 "straw_pile", "base_dressing", "gate_door", "palas", "west_ditch", "treeline", "tree",
                 "dead_bush", "grass_tuft", "drip_bucket_well", "ladder"}
# materials of effects: no collision, no depth, no click volume
EFFECT_MATS = ("smoke", "fire", "flame", "ember", "spark", "mist", "haze", "steam", "drip", "plume", "rain_")
EFFECT_EXACT = {"rain", "glow"}


def volume_only(mat):
    """A material that is a volume (smoke, fog) with no surface: invisible as a solid."""
    if not mat.use_nodes or not mat.node_tree:
        return False
    outs = [n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]
    return bool(outs) and all(not o.inputs["Surface"].is_linked and o.inputs["Volume"].is_linked for o in outs)


def is_effect(ob):
    mats = [m for m in ob.data.materials if m] if ob.type == "MESH" else []
    if not mats:
        return False
    return all(volume_only(m) or m.name.lower() in EFFECT_EXACT
               or any(e in m.name.lower() for e in EFFECT_MATS) and m.name.lower() != "rainwater" for m in mats)


def world_verts(ob):
    me = ob.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    m = np.array(ob.matrix_world)
    return co @ m[:3, :3].T + m[:3, 3]


def hull2d(pts):
    """Convex hull (counter-clockwise) of 2D points, monotone chain."""
    pts = sorted(set((round(float(x), 4), round(float(y), 4)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def inside(x, y, poly):
    return bs._inside(x, y, [Vector((px, py, 0)) for px, py in poly])


# ---------- build ----------

def prop_parts(key):
    root = bpy.data.objects.get(f"prop_{key}")
    if root is None:
        return None, []
    return root, [o for o in root.children_recursive if o.type == "MESH" and not is_effect(o)]


# ---------- camera ----------

def export_camera(cam, trace, res=gf.RES, width_m=gf.WIDTH_M):
    mw = cam.matrix_world
    rot = mw.to_3x3().normalized()
    spec = trace["camera"]
    info = gf.camera_info(spec, res, width_m)
    return {
        "_doc": "Orthographic game camera. basis columns are the camera's local +X (right), +Y (up), "
                "+Z (back; it looks along -Z), already in Godot axes. size is the frame width in meters "
                "(Godot keep_aspect = KEEP_WIDTH). The image-centre shift is baked into origin.",
        "origin": g(mw.translation),
        "basis_x": g(rot.col[0]), "basis_y": g(rot.col[1]), "basis_z": g(rot.col[2]),
        "ortho_width_m": width_m, "ortho_height_m": round(info["height_m"], 5),
        "px_per_m": round(info["px_per_m"], 5),
        "resolution": list(res),
        "near": 1.0, "far": 200.0,
        "blender": {"location": list(mw.translation), "rotation_euler_xyz": list(cam.rotation_euler),
                    "ortho_scale": width_m, "elevation_deg": spec["elevation_deg"],
                    "yaw_deg": spec["yaw_deg"], "px_per_m": info["px_per_m"],
                    "world_origin_px": [round(c, 2) for c in info["center_px"]]},
    }


def to_px(cam, p):
    """Blender world point -> [x, y] pixel of the game frame (row 0 at the top)."""
    from bpy_extras.object_utils import world_to_camera_view
    v = world_to_camera_view(bpy.context.scene, cam, Vector(p))
    return [round(v.x * gf.RES[0], 1), round((1 - v.y) * gf.RES[1], 1)]


# ---------- proxy geometry ----------

def block_boxes(plan):
    """Every masonry block as (name, center xy, half size, rot rad, z0, z1), as build_block lays it out."""
    out = []
    heights = plan["heights"]
    base = heights["lower_ward"]
    for name, b in bs.entries(plan["blocks"]):
        h = bs.height(b["h"], heights) + b.get("h_offset", 0.0)
        if "from" in b:
            a, c = Vector((*b["from"], 0)), Vector((*b["to"], 0))
            b = dict(b, center=list((a + c) / 2)[:2], size=[(c - a).length + b["t"] * 0.5, b["t"]],
                     rot_z=math.degrees(math.atan2(c.y - a.y, c.x - a.x)))
        out.append((name, b["center"], (b["size"][0] / 2, b["size"][1] / 2), math.radians(b.get("rot_z", 0)),
                    base, h))
    return out


def prism(name, poly, z0, z1, coll):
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


def box_poly(c, hs, rot):
    cr, sr = math.cos(rot), math.sin(rot)
    return [(c[0] + x * cr - y * sr, c[1] + x * sr + y * cr)
            for x, y in ((-hs[0], -hs[1]), (hs[0], -hs[1]), (hs[0], hs[1]), (-hs[0], hs[1]))]


def obstacle_hulls(plan):
    """Footprint hulls of props in the body band. Parts whose footprints touch are merged, so a post
    stays its own collider and a cart stays one."""
    platform = plan["platform"]["polygon"]
    out = []
    for key, p in bs.entries(plan["props"]):
        if key.split("#")[0] in NOT_OBSTACLES or not inside(*p["pos"], platform):
            continue
        _, parts = prop_parts(key)
        items = []
        for ob in parts:
            v = world_verts(ob)
            if not len(v) or v[:, 2].max() < BAND[0] or v[:, 2].min() > BAND[1]:
                continue
            items.append((v[:, :2], float(v[:, 2].max()), v[:, :2].min(0) - 0.08, v[:, :2].max(0) + 0.08))
        # union-find on overlapping, slightly grown footprint boxes
        parent = list(range(len(items)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if (a[2] <= b[3]).all() and (b[2] <= a[3]).all():
                    parent[find(i)] = find(j)
        groups = {}
        for i, it in enumerate(items):
            groups.setdefault(find(i), []).append(it)
        for k, grp in enumerate(groups.values()):
            pts = np.concatenate([it[0] for it in grp])
            hull = hull2d(pts)
            if len(hull) < 3:
                continue
            top = min(max(it[1] for it in grp), 4.0)
            out.append((f"prop_{key.replace('#', '_')}_{k}", hull, top))
    return out


def wall_pieces(plan):
    """Wall and tower boxes as (name, footprint, z0, z1), with the gate passage left open: the gatehouse
    and the north curtain behind it are split either side of the passage and bridged above the vault."""
    gx0, gx1 = game_walk.GATE_X
    out = []
    for name, c, hs, rot, z0, z1 in block_boxes(plan):
        poly = box_poly(c, hs, rot)
        if name in ("gatehouse", "north_curtain") and abs(rot) < 1e-6:
            x0, x1, y0, y1 = c[0] - hs[0], c[0] + hs[0], c[1] - hs[1], c[1] + hs[1]
            rect = lambda a, b: [(a, y0), (b, y0), (b, y1), (a, y1)]  # noqa: E731
            out += [(f"{name}_w", rect(x0, gx0), z0, z1), (f"{name}_e", rect(gx1, x1), z0, z1),
                    (f"{name}_vault", rect(gx0, gx1), 0.0 + bs_vault_top(), z1)]
            if name == "gatehouse":
                out.append(("gatehouse_below", rect(gx0, gx1), z0, 0.0))
        else:
            out.append((name, poly, z0, z1))
    return out


def bs_vault_top():
    from assets import gate_door as GD
    return GD.SPRING + GD.HALF


def export_proxies(plan):
    coll = bpy.data.collections.new("proxies")
    bpy.context.scene.collection.children.link(coll)
    objs = []
    walls = wall_pieces(plan)
    for name, poly, z0, z1 in walls:
        objs.append(prism(f"wall_{name}", poly, z0, z1, coll))
    # the barred gate leaves close the passage
    from assets import gate_door as GD
    gx0, gx1 = game_walk.GATE_X
    gy = 3.0 + GD.DOOR_Y
    objs.append(prism("gate_leaves", [(gx0, gy), (gx1, gy), (gx1, gy + 0.15), (gx0, gy + 0.15)], 0.0,
                      GD.SPRING + GD.DOOR_R - 0.2, coll))
    hulls = obstacle_hulls(plan)
    for name, hull, top in hulls:
        objs.append(prism(name, hull, 0.0, top, coll))
    # walkable floor: the courtyard platform at z = 0
    poly = plan["platform"]["polygon"]
    tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in poly]])
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(x, y, 0.0) for x, y in poly], [], [tuple(reversed(t)) for t in tris])
    me.update()
    floor = bpy.data.objects.new("floor", me)
    coll.objects.link(floor)
    for f in me.polygons:  # faces up
        if f.normal.z < 0:
            f.flip()
    objs.append(floor)
    export_glb(objs, GAME / "assets" / "proxy.glb")
    return {"walls": len(walls), "prop_obstacles": len(hulls)}, hulls


def export_glb(objs, path, materials="NONE"):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_materials=materials, export_animations=False)


# ---------- walkable space ----------

def walk_obstacles(plan, z):
    """Footprints of prop parts that stand in the body band above a walk at height z."""
    out = []
    items = bs.entries(plan["props"]) + bs.entries(plan["mounted"])
    for key, _ in items:
        if key.split("#")[0] in NOT_OBSTACLES or key.startswith("lit_door"):
            continue
        _, parts = prop_parts(key)
        for ob in parts:
            v = world_verts(ob)
            sel = v[(v[:, 2] > z + BAND[0]) & (v[:, 2] < z + BAND[1])] if len(v) else v
            if len(sel) >= 3:
                hull = hull2d(sel[:, :2])
                if len(hull) >= 3:
                    out.append((f"{key}_{ob.name}".replace("#", "_"), hull))
    return out


def export_walk(plan, hulls):
    coll = bpy.data.collections.new("walk")
    bpy.context.scene.collection.children.link(coll)
    boxes = block_boxes(plan)
    walls = [(name, box_poly(c, hs, rot)) for name, c, hs, rot, z0, z1 in boxes]
    floor, gate_y1 = game_walk.floor(plan, walls, hulls, coll)
    surfaces = game_walk.floor_surfaces(floor, plan)
    stairs, links, spots = game_walk.stairs(plan, coll)
    walks, walk_info = game_walk.wall_walks(plan, boxes, coll, walk_obstacles(plan, game_walk.WALK_TOP))
    obs = [floor, stairs] + ([walks] if walks else [])
    renamed = game_walk.surface_materials(obs)
    export_glb(obs, GAME / "assets" / "walk.glb", materials="EXPORT")
    for ob in obs:
        for f in ob.data.polygons:
            name = game_walk.SURFACES[f.material_index]
            if ob is not floor:
                surfaces[name] = surfaces.get(name, 0.0) + f.area
    game_walk.restore_names(renamed)
    area = sum(f.area for ob in obs for f in ob.data.polygons)
    return {
        "_doc": "walk.glb: walkable surfaces only, obstacle footprints cut out, no agent radius. Stairs are "
                "treads (risers up to 0.25 m): bake with agent_max_climb >= 0.26. links join stair foot and top. "
                "Each face's material names the surface underfoot: " + ", ".join(game_walk.SURFACES) + ". "
                "Puddles are not a face type: use the puddle mask under the figure. portals: walking into a "
                "hides the figure for `seconds`, then it steps out at b (and the reverse); label names a, "
                "label_b names b.",
        "mesh": "assets/walk.glb", "area_m2": round(area, 1),
        "surfaces": list(game_walk.SURFACES),
        "surface_area_m2": {k: round(v, 1) for k, v in surfaces.items()},
        "wall_walks": walk_info,
        "links": [{"from": g(l["from"]), "to": g(l["to"]), "kind": l["kind"]} for l in links],
        "exits": [{"id": e["id"], "pos": g(e["pos"]), "label": e["label"], "target": e["target"]}
                  for e in game_walk.exits(plan, gate_y1)],
        "portals": [{"id": p["id"], "a": g(p["a"]), "b": g(p["b"]), "label": p["label"], "label_b": p["label_b"],
                     "seconds": p["seconds"], "sound": p["sound"], "via": p["via"]}
                    for p in game_walk.portals(plan)],
    }


# ---------- crows ----------

PERCH_NAMES = {0: "south_parapet_merlon", 1: "gallows_beam", 2: "cart", 3: "well_roof", 4: "trough",
               5: "forge_roof", 6: "gatehouse_merlon_w", 7: "ground_brazier", 8: "gatehouse_merlon_e",
               9: "ground_cart", 10: "gallows_beam_e", 11: "west_curtain_merlon_s", 12: "west_curtain_merlon_n",
               13: "east_chamfer_merlon", 14: "south_parapet_w", 15: "nw_tower_merlon", 16: "cookhouse_roof"}


def export_crows(plan):
    """crow.glb (one perched crow, folded wings, pivots at the joints) and the perch list."""
    import random
    from assets import crow as crow_asset
    mats = bs.Materials()
    root = None
    for seed in range(200):
        root = crow_asset.build(bs.kit, mats, random.Random(seed))
        if root["pose"] == "alert":
            break
        for ob in [root, *root.children_recursive]:
            bpy.data.objects.remove(ob)
    root.name = "crow_export"
    for ob in bpy.data.objects:      # free the node names for this crow
        if ob.name in ("crow", "body", "head", "tail", "wing_l", "wing_r") and ob not in root.children_recursive:
            ob.name = ob.name + "_scene"
    perched = anim_crows.Perched(root, 0)
    names = {perched.head: "head", perched.tail: "tail"}
    for piv, sx in perched.wings:
        names[piv] = "wing_r" if sx > 0 else "wing_l"
        # anim_crows pivots a wing where it comes closest to the body's midline, which for folded
        # wings is the tips over the tail; a wingbeat turns about the shoulder, the wing's front end
        kids = list(piv.children)
        v = np.concatenate([anim_crows._local_verts(o) for o in kids]) + np.array(piv.location)
        shoulder = Vector(v[np.argsort(v[:, 1])[:24]].mean(0))
        bpy.context.view_layer.update()
        mw = {o: o.matrix_world.copy() for o in kids}
        piv.location = shoulder
        bpy.context.view_layer.update()
        for o in kids:
            o.matrix_world = mw[o]
    for ob, n in names.items():
        ob.name = n
    body = perched.body
    body.name = "body"
    root.name = "crow"
    mat = bpy.data.materials.new("crow_feather")
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1)
    p.inputs["Roughness"].default_value = 0.32
    objs = [root, *root.children_recursive]
    for ob in objs:
        if ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(mat)
    export_glb(objs, GAME / "assets" / "crow.glb", materials="EXPORT")
    head_h = names and perched.head.matrix_world.translation.z

    perches = []
    for i, (x, y, z, rot) in enumerate(plan["crows"]["points"]):
        perches.append({"id": PERCH_NAMES.get(i, f"plan_{i}"), "pos": g((x, y, z)), "yaw": float(rot),
                        "kind": "ground" if z < 0.1 else "prop"})
    taken = [Vector(p[:3]) for p in plan["crows"]["points"]]
    k = 0
    for x, y, z, rot in bs.PERCHES:
        if bs._buried(x, y, z) or any((Vector((x, y, z)) - t).length < 0.5 for t in taken):
            continue
        perches.append({"id": f"merlon_{k}", "pos": g((x, y, z)), "yaw": float(rot), "kind": "merlon"})
        k += 1
    return {
        "_doc": "crow.glb faces Godot +Z (Blender -Y) at yaw 0, feet at the origin. Perch yaw is degrees about "
                "Godot +Y (the same angle as Blender rot_z). Nodes body, head, tail, wing_l, wing_r; the "
                "pivots sit at the neck, the tail base and the shoulders.",
        "model": "assets/crow.glb", "head_height_m": round(float(head_h), 3),
        "perches": perches,
        "start": [PERCH_NAMES[i] for i in range(len(plan["crows"]["points"])) if i in PERCH_NAMES],
    }


# ---------- lights ----------

def inside_wall(p, plan):
    for _, c, hs, rot, z0, z1 in block_boxes(plan):
        dx, dy = p.x - c[0], p.y - c[1]
        lx = dx * math.cos(rot) + dy * math.sin(rot)
        ly = -dx * math.sin(rot) + dy * math.cos(rot)
        if abs(lx) < hs[0] and abs(ly) < hs[1] and z0 < p.z < z1:
            return True
    return False


def export_lights(plan):
    out = []
    for ob in bpy.data.objects:
        if ob.type != "LIGHT" or ob.data.type != "POINT":
            continue
        w = ob.data.energy
        reach = ob.data.cutoff_distance if ob.data.use_custom_distance else None
        out.append({"name": ob.name, "position": g(ob.matrix_world.translation),
                    "color": [round(c, 4) for c in ob.data.color], "watts": round(w, 2),
                    # reach: the light's own cutoff, else where its irradiance falls to ~0.1 W/m^2
                    "reach_m": round(reach or min(12.0, max(2.0, math.sqrt(w / (4 * math.pi * 0.1)))), 2),
                    "radius_m": round(ob.data.shadow_soft_size, 3),
                    # inside a wall proxy box (a door or window light): it must not cast proxy shadows
                    "inside_wall": inside_wall(ob.matrix_world.translation, plan)})
    return out


# ---------- hotspots ----------

HOTSPOTS = [
    dict(id="gate", name="Gate", anchor="gate_door", stand=(-1.15, 1.7),
         # from the arch ring back to the barred leaves, which hang 1.3-1.8 m into the passage
         volume=dict(center=(-1.15, 3.85, 2.25), size=(3.4, 2.4, 4.5), rot=0),
         text="Oak leaves, barred from inside since the bell for vespers. The portcullis has not come "
              "down in eleven winters; the windlass pawl is rusted open and nobody has put in for a new "
              "one. The porter's torch keeps the passage honest. Whatever comes up the road at night "
              "knocks, and waits."),
    dict(id="fire_basket", name="Fire basket", anchor="brazier", stand=(0.05, -0.2), min_h=1.5,
         text="Iron basket on splayed legs, three logs of wet larch hissing in it. It is the only fire "
              "the gate watch is allowed, and it is there so the man on watch can see a face before he "
              "lifts the bar, not to warm him. The smoke goes where the wind says. Tonight that is into "
              "the shelter."),
    dict(id="bell", name="Gate bell", anchor="obj:bell", stand=(1.6, 1.05),
         volume=dict(center=(1.85, 2.45, 2.45), size=(0.7, 0.7, 2.4), rot=0),
         text="A bronze bell no bigger than a helmet, on a bracket above the watch shelter. The rope comes "
              "down through the roof boards to a knot at shoulder height. Three strokes for riders, "
              "continuous for fire. The knot is black and smooth: somebody pulls it every hour to prove "
              "he is awake."),
    dict(id="well", name="Well", anchor="well", stand=(-4.6, -8.15),
         text="Rubble drum, windlass, a shingle roof missing a few shingles. Water stands half a metre "
              "under the rim tonight; in August it is ten. The bucket rope was spliced twice this year. "
              "Everything in this yard drinks from here, horses first, men after, the cook before both."),
    dict(id="cart", name="Handcart", anchor="cart", stand=(-1.3, -3.0),
         text="Two-wheeled handcart, tipped on its shafts, sacks and a rope coil left in the bed. The left "
              "tyre is worn through to the felloe and the axle wants grease. It brought up the flour from "
              "the village on Tuesday. Nobody has unloaded the last two sacks, and they are getting wet."),
    dict(id="cookhouse", name="Cookhouse", anchor="shed", stand=(-6.3, -1.75),
         text="A lean-to against the north-west tower: oven in front, hearth at the back under a stone "
              "hood. Bread, pease pottage, salt pork on feast days. The cook keeps the store door key on a "
              "string round his neck and counts the onions. The roof leaks over the table, so the table "
              "has moved."),
    dict(id="forge", name="Forge", anchor="forge", stand=(2.9, -9.0),
         text="The hearth is banked for the night: grey ash, a few coals breathing under it. Anvil on an "
              "oak stump, quench tub, horseshoes on the shelf. The smith shoes the garrison's four horses "
              "and mends hinges, pot hooks and spear heads. He has not made a new blade here in years. "
              "Iron costs money."),
    dict(id="gallows", name="Gallows", anchor="gallows", stand=(4.3, -3.15),
         text="Boarded scaffold, two posts, a beam, a rope left hanging. It stands where the whole yard has "
              "to walk past it. It has been used twice in living memory, both times for deserters. The "
              "trapdoor bolt is oiled more often than the gate hinges."),
    dict(id="stable", name="Stable door", anchor="stable", stand=(7.8, -6.3),
         # the open front and hitching rail only: the box around the whole stable reaches the
         # east curtain, whose inner face shows above the south-east curtain
         volume=dict(center=(8.4, -6.3, 1.4), size=(1.6, 3.8, 2.8), rot=0),
         text="Two stalls under a lean-to against the east wall, hay in the loft over the mangers, oat bin "
              "with a stone on the lid against rats. One horse in, head down. The other went out with the "
              "dispatch rider at noon and is not back."),
    dict(id="tool_rack", name="Tool rack", anchor="tool_rack", stand=(-4.0, 1.45),
         text="Spade, shovel, hay fork, mattock, rake and a besom, under their own small roof. Every iron "
              "edge is rusted and every handle is worn dark where hands go. The besom is the newest thing "
              "in the rack. Somebody sweeps the gate passage every morning, whether or not anyone comes."),
    dict(id="trough", name="Trough", anchor="trough", stand=(-7.2, -8.6),
         text="Plank trough on two stones, full to a hand below the rim with rain. Leaves, a scrap of board, "
              "green scum at the waterline. The horses drink from it and the men wash in it, in that "
              "order, which is why the men wash quickly."),
    dict(id="guardroom", name="Guardroom door", anchor="lit_door", stand=(3.55, 1.0),
         text="Lit from inside: the guardroom hearth. Off-watch men sleep in there in their boots. The door "
              "sticks in wet weather and has to be shouldered, so it is left a hand open, and the yard "
              "can hear the dice."),
]


def obb_of(parts, rot):
    """Box around the parts in a frame turned by rot about Z: (center xyz, size xyz)."""
    v = np.concatenate([world_verts(o) for o in parts])
    c, s = math.cos(-rot), math.sin(-rot)
    lx = v[:, 0] * c - v[:, 1] * s
    ly = v[:, 0] * s + v[:, 1] * c
    lo = np.array([lx.min(), ly.min(), v[:, 2].min()])
    hi = np.array([lx.max(), ly.max(), v[:, 2].max()])
    mid = (lo + hi) / 2
    cx = mid[0] * math.cos(rot) - mid[1] * math.sin(rot)
    cy = mid[0] * math.sin(rot) + mid[1] * math.cos(rot)
    return (cx, cy, mid[2]), tuple(hi - lo)


def export_hotspots(plan):
    out = []
    for h in HOTSPOTS:
        anchor = h["anchor"]
        if "volume" in h:
            v = h["volume"]
            center, size, rot = v["center"], v["size"], math.radians(v["rot"])
        else:
            root, parts = prop_parts(anchor)
            rot = root.rotation_euler.z
            parts = [o for o in parts if not o.name.startswith(("cut_", "hole_"))]
            center, size = obb_of(parts, rot)
            # cap tall props: smoke stacks and roofs need not be clickable sky
            if size[2] > 4.5:
                center = (center[0], center[1], 2.25)
                size = (size[0], size[1], 4.5)
            # low props with flames above them: the flames are clickable too
            if size[2] < h.get("min_h", 0):
                z0 = center[2] - size[2] / 2
                center = (center[0], center[1], z0 + h["min_h"] / 2)
                size = (size[0], size[1], h["min_h"])
        if anchor.startswith("obj:"):
            pos = bpy.data.objects[anchor[4:]].matrix_world.translation
        else:
            pos = bpy.data.objects[f"prop_{anchor}"].matrix_world.translation
        sx, sy = h["stand"]
        out.append({
            "id": h["id"], "name": h["name"], "text": h["text"],
            "position": g(pos),
            # the box is turned about the vertical axis; Godot's yaw is the same angle (Z-up -> Y-up)
            "volume": {"center": g(center), "size": [size[0], size[2], size[1]], "yaw_rad": rot},
            "stand": g((sx, sy, 0.0)),
            "plan": {"stand_xy": [sx, sy]},
        })
    return out


def export_views(build):
    """The zoom views written by game_views.py: wide intro view and the 2x tiles."""
    views, checks = {"_doc": "Zoom views. wide: zoom 0.5, its own camera block (same direction and image centre, "
                             "twice the coverage). tiles: zoom 2 around each hotspot; rect is in main-frame px "
                             "[x0, y0, w, h], the tile images are rect * scale px. A tile lists only the light "
                             "groups that reach it; the others are zero there (their faint rest is in its base). "
                             "Images, depth, ids and masks follow the main frame's formats."}, {}
    wide = build / "view_wide.json"
    if wide.exists():
        w = json.loads(wide.read_text())
        views["wide"] = {"camera": w["camera"], "base": w["base"], "groups": w["groups"],
                         "depth": w["depth"]["file"], "depth_meta": w["depth"], "ids": w["ids"],
                         "masks": w["masks"], "reference": w["reference"]}
        checks["wide"] = {"checks": w["checks"], "render": w["render"], "mask_stats": w["mask_stats"]}
    tiles = build / "view_tiles.json"
    if tiles.exists():
        t = json.loads(tiles.read_text())
        keys = ("id", "hotspot", "rect", "scale", "base", "groups", "depth", "ids", "masks", "reference")
        views["tiles"] = [{k: x[k] for k in keys} for x in t["tiles"]]
        checks["tiles"] = {"render": t["render"],
                           "per_tile": {x["id"]: {"checks": x["checks"], "folded_into_base": x["folded_into_base"],
                                                  "ids_pixels": x["ids_pixels"]} for x in t["tiles"]}}
    return views, checks


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", default=str(ROOT / "scene" / "layout.json"))
    args = ap.parse_args(argv)

    t0 = time.time()
    for d in ("assets", "data", "build"):
        (GAME / d).mkdir(parents=True, exist_ok=True)
    plan, trace, layout, cam = gf.build(args.layout)
    print(f"EXPORT built scene in {time.time() - t0:.0f}s")

    cam_spec = export_camera(cam, trace)
    hotspots = export_hotspots(plan)
    for h in hotspots:
        h["screen_px"] = to_px(cam, (h["plan"]["stand_xy"][0], h["plan"]["stand_xy"][1], 0.0))
    counts, hulls = export_proxies(plan)
    walk = export_walk(plan, hulls)
    crows = export_crows(plan)
    srcs, _ = gf.sources()
    lights = export_lights(plan)
    owner = {li.name: d["id"] for d in srcs for li in d["lights"]}
    for li in lights:
        li["group"] = owner.get(li["name"], "base")

    build = GAME / "build"
    layers = json.loads((build / "layers.json").read_text())
    flip = json.loads((build / "flipbooks.json").read_text()) if (build / "flipbooks.json").exists() else {}
    # the fire agent's flipbooks (fire flames, embers, smoke and their "@2" zoom versions) replace by id
    fire = build / "fire_flipbooks.json"
    if fire.exists():
        extra = json.loads(fire.read_text())
        extra = extra.get("flipbooks", extra) if isinstance(extra, dict) else extra
        for f in (extra.values() if isinstance(extra, dict) else extra):
            flip[f["id"]] = f
    for grp in layers["groups"]:
        grp["anchor"] = g(grp.pop("anchor_blender"))
    order = {"mist": 0, "flame": 1, "smoke": 2, "embers": 3}
    flipbooks = sorted(flip.values(), key=lambda f: (order.get(f["kind"], 9), f["id"]))
    for f in flipbooks:
        f.pop("samples", None)
        f.pop("seconds", None)
    # runtime-loaded raw files: keep the Godot editor from importing them
    for d in ("assets", "build"):
        (GAME / d / ".gdignore").write_text("")
    old = GAME / "assets" / "background.png"
    if old.exists():
        old.unlink()
    audio = GAME / "assets" / "audio"
    audio.mkdir(exist_ok=True)
    for name in ("rain_bed_t1_loop", "brazier_t1_loop"):
        src = ROOT / "audio" / "sfx" / "stable-audio-3" / "norm" / f"{name}.wav"
        if src.exists():
            shutil.copyfile(src, audio / f"{name}.wav")
    views, view_checks = export_views(build)
    masks = {"puddle": "assets/masks/puddle.png", "wet": "assets/masks/wet.png",
             "normal": "assets/masks/normal.png",
             "_doc": "normal: camera-space unit normal as rgb = n * 0.5 + 0.5 (x right, y up, z toward the camera). "
                     "ids: 8-bit, 0 = nothing, k = hotspot k (1-based, hotspots.json order)"}
    if (build / "view_ids.json").exists():
        masks["ids"] = json.loads((build / "view_ids.json").read_text())["ids"]
    moon = layout["environment"]["moon"]
    moon_dir = Euler([math.radians(a) for a in moon["direction_euler"]]).to_matrix() @ Vector((0, 0, -1))

    scene = {
        "_doc": "Written by scene/export_game.py. Godot axes: godot (x, y, z) = blender (x, z, -y). Pixels: "
                "the 2560 x 1440 game frame, row 0 at the top.",
        "conversion": {"godot_from_blender": [list(r) for r in TO_GODOT], "meters": 1.0},
        "camera": cam_spec,
        "depth": layers["depth"],
        "background": layers["reference"],
        "layers": {k: layers[k] for k in ("color_space", "view_transform", "look", "exposure_applied_ev", "post",
                                          "base", "groups", "reference", "reference_post")},
        "masks": masks,
        "views": views,
        "flipbooks": flipbooks,
        "crows": crows,
        "walk": walk,
        "proxy": "assets/proxy.glb", "proxy_counts": counts,
        "ambient": {"_doc": "blue-hour sky fill for real-time objects",
                    "color": layout["environment"]["sky_color"], "moon": moon,
                    "moon_direction": g(moon_dir)},
        "lights": lights,
        "checks": {"layers": layers["checks"], "mask_stats": layers["mask_stats"], "render": layers["render"],
                   "views": view_checks},
    }
    (GAME / "data" / "scene.json").write_text(json.dumps(scene, indent=1))
    (GAME / "data" / "hotspots.json").write_text(json.dumps(hotspots, indent=1, ensure_ascii=False))
    print(f"EXPORT done in {time.time() - t0:.0f}s: {counts}, {len(lights)} lights, {len(hotspots)} hotspots, "
          f"walk {walk['area_m2']} m2, {len(crows['perches'])} perches, {len(flipbooks)} flipbooks")


if __name__ == "__main__":
    main()
