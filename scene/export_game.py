"""Export the courtyard for the real-time game in game/.

    /Applications/Blender.app/Contents/MacOS/Blender --background --python scene/export_game.py -- \
        [--background renders/iter_017.png] [--passes renders/iter_017.passes.exr]

Builds the scene the way build_scene.py does, without rendering the beauty pass, and writes:

  game/assets/background.png   the still at the main camera
  game/assets/depth.f32        linear depth along the camera axis, float32, row 0 = top
  game/assets/depth_preview.png the same depth as a grey image, for people
  game/assets/proxy.glb        invisible proxy geometry: walls, prop obstacles, walkable floor
  game/data/scene.json         camera, depth range, lights, coordinate conversion
  game/data/hotspots.json      interactable objects: name, look text, click volume, stand point

The background and the passes EXR must come from the same camera and resolution. Without
--passes the script renders a depth-only EEVEE pass itself (one sample, no rain, haze or smoke),
so the depth always matches the scene as it is built now.

Coordinates. plan.json and Blender are Z-up: X east, Y north, Z up. Godot is Y-up with -Z
forward. Every point and direction goes through the same rotation as the glTF exporter uses:

    godot (x, y, z) = blender (x, z, -y)

so north is Godot -Z, and the proxy glTF, the camera, the lights and the hotspots share one frame.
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

import build_scene as bs  # noqa: E402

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

def build(plan_path, trace_path, layout_path):
    plan = json.loads(Path(plan_path).read_text())
    bs.terrain.use_plan(plan)
    trace = json.loads(Path(trace_path).read_text())
    layout = json.loads(Path(layout_path).read_text())
    bs.LIGHT_SCALE = layout.get("prop_light_scale", 1.0)
    res = layout["render"]["resolution"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = bs.Materials()
    bs.build_environment(layout["environment"])
    for name, b in bs.entries(plan["blocks"]):
        bs.build_block(name, b, mats, plan["heights"], plan["merlon"])
    holes = bs.build_props(plan, mats, False)
    bs.build_ground(mats, plan, holes)
    cam = bs.camera_ref(trace["camera"], res)
    bs.install_camera(cam, res)
    bpy.context.view_layer.update()
    return plan, trace, layout, cam, res


def prop_parts(key):
    root = bpy.data.objects.get(f"prop_{key}")
    if root is None:
        return None, []
    return root, [o for o in root.children_recursive if o.type == "MESH" and not is_effect(o)]


# ---------- camera ----------

def export_camera(cam, res, trace):
    mw = cam.matrix_world
    rot = mw.to_3x3().normalized()
    spec = trace["camera"]
    return {
        "_doc": "Orthographic main camera. basis columns are the camera's local +X (right), +Y (up), "
                "+Z (back; it looks along -Z), already in Godot axes. size is the frame width in meters "
                "(Godot keep_aspect = KEEP_WIDTH). The image-centre shift is baked into origin.",
        "origin": g(mw.translation),
        "basis_x": g(rot.col[0]), "basis_y": g(rot.col[1]), "basis_z": g(rot.col[2]),
        "ortho_width_m": cam.data.ortho_scale,
        "resolution": list(res),
        "near": 1.0, "far": 200.0,
        "blender": {"location": list(mw.translation), "rotation_euler_xyz": list(cam.rotation_euler),
                    "ortho_scale": cam.data.ortho_scale, "elevation_deg": spec["elevation_deg"],
                    "yaw_deg": spec["yaw_deg"], "px_per_m": spec["px_per_m"], "center_px": spec["center_px"]},
    }


# ---------- depth ----------

def render_depth(res, out_dir):
    """Depth-only EEVEE render at the main camera: one sample, effects hidden."""
    hidden = []
    for ob in bpy.data.objects:
        if ob.type == "MESH" and is_effect(ob):
            ob.hide_render = True
            hidden.append(ob.name)
    print("EXPORT depth render hides", len(hidden), "effect meshes:", sorted(set(h.split(".")[0] for h in hidden)))
    for key in ("ground_mist", "drips"):
        root = bpy.data.objects.get(f"prop_{key}")
        if root:
            for o in [root, *root.children_recursive]:
                o.hide_render = True
    out = out_dir / "depth_render.png"
    bs.render(out, {"engine": "BLENDER_EEVEE", "samples": 1, "resolution": res}, passes=True)
    return out.with_suffix(".passes.exr")


def read_depth(exr):
    import OpenImageIO as oiio
    inp = oiio.ImageInput.open(str(exr))
    if inp is None:
        raise SystemExit(f"cannot open {exr}: {oiio.geterror()}")
    # Blender writes a multi-part EXR: one part per pass (Combined, Depth, Mist, Normal)
    k, seen = 0, []
    while inp.seek_subimage(k, 0):
        names = list(inp.spec().channelnames)
        seen += names
        zi = next((i for i, n in enumerate(names) if n.split(".")[-2:-1] == ["Depth"] or n == "Z"), None)
        if zi is not None:
            break
        k += 1
    else:
        raise SystemExit(f"no depth channel in {exr}: {seen}")
    w, h = inp.spec().width, inp.spec().height
    px = inp.read_image(k, 0, zi, zi + 1, "float")
    inp.close()
    return np.asarray(px, dtype=np.float32).reshape(h, w), w, h


def export_depth(depth, w, h, cam_spec):
    far = cam_spec["far"] * 0.98
    sky = depth > 1e3
    d = np.where(sky, far, np.clip(depth, cam_spec["near"], far)).astype("<f4")
    (GAME / "assets" / "depth.f32").write_bytes(d.tobytes())
    ground = d[~sky]
    lo, hi = float(ground.min()), float(ground.max())
    prev = np.clip((d - lo) / (hi - lo), 0, 1)
    prev = np.ascontiguousarray(((1 - prev) * 255).astype(np.uint8)[:, :, None])
    import OpenImageIO as oiio
    oiio.ImageBuf(prev).write(str(GAME / "assets" / "depth_preview.png"))
    return {"_doc": "depth.f32: float32 little-endian, width*height, row 0 = top. Meters along the camera "
                    "axis from the camera origin (orthographic). Sky pixels hold sky_m.",
            "file": "assets/depth.f32", "width": w, "height": h, "min_m": lo, "max_m": hi, "sky_m": far,
            "sky_fraction": float(sky.mean())}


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


def export_proxies(plan):
    coll = bpy.data.collections.new("proxies")
    bpy.context.scene.collection.children.link(coll)
    objs = []
    for name, c, hs, rot, z0, z1 in block_boxes(plan):
        objs.append(prism(f"wall_{name}", box_poly(c, hs, rot), z0, z1, coll))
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
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(GAME / "assets" / "proxy.glb"), export_format="GLB",
                              use_selection=True, export_yup=True, export_apply=False,
                              export_materials="NONE", export_animations=False)
    return {"walls": len(block_boxes(plan)), "prop_obstacles": len(hulls)}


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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(ROOT / "scene" / "plan.json"))
    ap.add_argument("--trace", default=str(ROOT / "scene" / "trace.json"))
    ap.add_argument("--layout", default=str(ROOT / "scene" / "layout_preview.json"))
    ap.add_argument("--background", default=str(ROOT / "renders" / "iter_017.png"))
    ap.add_argument("--passes", default=None, help="passes EXR matching --background; rendered if missing")
    args = ap.parse_args(argv)

    t0 = time.time()
    for d in ("assets", "data", "build"):
        (GAME / d).mkdir(parents=True, exist_ok=True)
    plan, trace, layout, cam, res = build(args.plan, args.trace, args.layout)
    print(f"EXPORT built scene in {time.time() - t0:.0f}s")

    cam_spec = export_camera(cam, res, trace)
    hotspots = export_hotspots(plan)
    lights = export_lights(plan)
    # render before the proxies exist, so they do not end up in the depth
    exr = Path(args.passes) if args.passes else render_depth(res, GAME / "build")
    counts = export_proxies(plan)

    depth, w, h = read_depth(exr)
    if [w, h] != list(res):
        raise SystemExit(f"passes are {w}x{h}, camera is {res}")
    depth_meta = export_depth(depth, w, h, cam_spec)
    shutil.copyfile(args.background, GAME / "assets" / "background.png")
    # runtime-loaded raw files: keep the Godot editor from importing them
    for d in ("assets", "build"):
        (GAME / d / ".gdignore").write_text("")
    audio = GAME / "assets" / "audio"
    audio.mkdir(exist_ok=True)
    for name in ("rain_bed_t1_loop", "brazier_t1_loop"):
        src = ROOT / "audio" / "sfx" / "stable-audio-3" / "norm" / f"{name}.wav"
        if src.exists():
            shutil.copyfile(src, audio / f"{name}.wav")
    moon = layout["environment"]["moon"]
    moon_dir = Euler([math.radians(a) for a in moon["direction_euler"]]).to_matrix() @ Vector((0, 0, -1))

    scene = {
        "_doc": "Written by scene/export_game.py. Godot axes: godot (x, y, z) = blender (x, z, -y).",
        "conversion": {"godot_from_blender": [list(r) for r in TO_GODOT], "meters": 1.0},
        "camera": cam_spec, "depth": depth_meta, "background": "assets/background.png",
        "proxy": "assets/proxy.glb", "proxy_counts": counts,
        "ambient": {"_doc": "blue-hour sky fill for real-time objects",
                    "color": layout["environment"]["sky_color"], "moon": moon,
                    "moon_direction": g(moon_dir)},
        "lights": lights,
        "sources": {"background": str(args.background), "passes": str(exr), "plan": args.plan},
    }
    (GAME / "data" / "scene.json").write_text(json.dumps(scene, indent=1))
    (GAME / "data" / "hotspots.json").write_text(json.dumps(hotspots, indent=1, ensure_ascii=False))
    print(f"EXPORT done in {time.time() - t0:.0f}s: {counts}, {len(lights)} lights, {len(hotspots)} hotspots, "
          f"depth {depth_meta['min_m']:.1f}-{depth_meta['max_m']:.1f} m")


if __name__ == "__main__":
    main()
