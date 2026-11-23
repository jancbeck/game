"""The game frame: the 2560 x 1440 game camera and the static scene the game layers are rendered from.

Used by export_game.py, game_layers.py and game_flipbooks.py.

Camera. The game camera is the main orthographic camera of trace.json (elevation 38 deg, yaw 11 deg)
with the same image centre and the same vertical coverage as the 1536 x 1024 still at 52 px/m
(19.69 m), and a wider view: 35.0 m across 2560 px, so 73.14 px/m.

Static scene. `build()` builds the scene as build_scene.py does with the Cycles layout, without
rain, and with everything that moves taken out of the camera's view:

- rain streaks and splashes are not built;
- smoke plumes, flying embers, drip strands, the ground mist and every crow are hidden;
- the flame tongues of open fires are hidden from camera rays only: they still light the scene and
  still show in glossy and transmission rays, so their reflections in puddles and wet stone stay in
  the picture and land in the fire's light group. The flipbooks draw the flames themselves.

Light groups. `assign_light_groups()` gives every flickering source of anim.py (each open fire,
each lit window and door, the lanterns, the banked forge) its own Cycles light group: its point
lights, flame tongues, coals and room glow. Everything else (sky, moon) is the `base` group.
"""

import json
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scene"))

import anim  # noqa: E402
import build_scene as bs  # noqa: E402

RES = (2560, 1440)
WIDTH_M = 35.0
# the still whose image centre and vertical coverage the game frame keeps
STILL_RES = (1536, 1024)

# props hidden from the static frame entirely (they move or are drawn by the runtime)
HIDDEN_PROPS = ("drips", "ground_mist", "crow", "crow_flying")
# readable light-group ids for anim.py's sources, by "<plan key>/<cluster index>"
NAMES = {"shed/0": "cookhouse_hearth", "shed/1": "cookhouse_oven", "gate_door/0": "passage_torch",
         "brazier/0": "fire_basket", "forge/0": "forge", "lit_door/0": "guardroom_door",
         "lit_window#2/0": "guardroom_window", "lit_door#2/0": "nw_tower_door", "lit_window/0": "nw_tower_window",
         "lit_door#3/0": "ne_tower_door"}
# anim.py source kinds whose flames are drawn by flipbooks; interior and lamp flames stay in the frame
FLIPBOOK_KINDS = ("fire",)


def camera_game(spec, res=RES, width_m=WIDTH_M):
    """Orthographic game camera: trace.json's camera with the still's image centre, `width_m` wide."""
    th, ps = math.radians(spec["elevation_deg"]), math.radians(spec["yaw_deg"])
    s = spec["px_per_m"]
    view = Vector((math.cos(th) * math.sin(ps), math.cos(th) * math.cos(ps), -math.sin(th)))
    right = Vector((math.cos(ps), -math.sin(ps), 0))
    up = Vector((math.sin(th) * math.sin(ps), math.sin(th) * math.cos(ps), math.cos(th)))
    cu, cv = spec["center_px"]
    # the same world point at the image centre as the still (build_scene.camera_ref)
    offset = right * ((STILL_RES[0] / 2 - cu) / s) + up * ((cv - STILL_RES[1] / 2) / s)
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    data.ortho_scale = width_m
    data.sensor_fit = "HORIZONTAL"
    data.clip_end = 500
    cam = bpy.data.objects.new("cam", data)
    cam.rotation_euler = (math.pi / 2 - th, 0, -ps)
    cam.location = offset - view * 45
    return cam


def camera_info(spec, res=RES, width_m=WIDTH_M):
    """Pixel scale of the game frame, and the pixel where the world origin lands."""
    s_old, s_new = spec["px_per_m"], res[0] / width_m
    cu, cv = spec["center_px"]
    return {"px_per_m": s_new,
            "center_px": [res[0] / 2 + (cu - STILL_RES[0] / 2) * s_new / s_old,
                          res[1] / 2 + (cv - STILL_RES[1] / 2) * s_new / s_old],
            "height_m": res[1] / s_new}


def build(layout_path=ROOT / "scene" / "layout.json", plan_path=ROOT / "scene" / "plan.json",
          trace_path=ROOT / "scene" / "trace.json", res=RES):
    """Build the scene with the game camera; returns (plan, trace, layout, cam)."""
    plan = json.loads(Path(plan_path).read_text())
    bs.terrain.use_plan(plan)
    trace = json.loads(Path(trace_path).read_text())
    layout = json.loads(Path(layout_path).read_text())
    bs.LIGHT_SCALE = layout.get("prop_light_scale", 1.0)
    bs.PERCHES.clear()
    bs.FOOTPRINTS.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = bs.Materials()
    bs.build_environment(layout["environment"])
    for name, b in bs.entries(plan["blocks"]):
        bs.build_block(name, b, mats, plan["heights"], plan["merlon"])
    holes = bs.build_props(plan, mats, False)
    bs.build_ground(mats, plan, holes)
    cam = camera_game(trace["camera"], res)
    bs.install_camera(cam, res)
    bs.setup_atmosphere(layout["environment"])
    bpy.context.view_layer.update()
    return plan, trace, layout, cam


# ---------- moving parts ----------

def prop_key(ob):
    """Plan key of the prop an object belongs to (`brazier`, `lit_door#2`), or None."""
    o = ob
    while o is not None:
        if o.name.startswith("prop_") and o.parent is None:
            return o.name[len("prop_"):]
        o = o.parent
    m = re.match(r"light_(.+)_\d+$", ob.name)
    return m.group(1) if m else None


def _mats(ob):
    return {anim._base(s.material.name) for s in ob.material_slots if s.material} if ob.type == "MESH" else set()


def sources():
    """anim.py's flickering sources, each with its plan key, an id and its objects.

    Returns a list of dicts: id, key, kind, seed, flames, coals, lights, smoke, rooms (objects).
    """
    summary = anim.setup(perches=bs.PERCHES)
    by_key = {}
    out = []
    for src in anim._STATE["sources"]:
        obs = [f.ob for f in src.flames] + src.coals + [li for li, _, _ in src.lights]
        key = next((prop_key(o) for o in obs if prop_key(o)), None)
        by_key.setdefault(key, []).append(src)
        out.append(dict(src=src, key=key, kind=src.kind, seed=src.seed,
                        flames=[f.ob for f in src.flames], coals=list(src.coals),
                        lights=[li for li, _, _ in src.lights], smoke=[o for o, _ in src.smoke], rooms=[]))
    for d in out:
        n = len(by_key[d["key"]])
        base = re.sub(r"[^a-z0-9]+", "_", d["key"].lower()).strip("_")
        i = by_key[d["key"]].index(d["src"])
        d["id"] = NAMES.get(f"{d['key']}/{i}", base if n == 1 else f"{base}_{i}")
    # lit rooms: the meshes with the window_room material, given to the first source of their prop
    for ob in bpy.data.objects:
        if "window_room" in _mats(ob):
            key = prop_key(ob)
            d = next((d for d in out if d["key"] == key), None)
            if d:
                d["rooms"].append(ob)
    return out, summary


def hide_moving(srcs):
    """Take everything that moves out of the static frame (see the module doc)."""
    hidden = []
    for ob in bpy.data.objects:
        key = prop_key(ob)
        if key and key.split("#")[0] in HIDDEN_PROPS:
            ob.hide_render = True
            hidden.append(ob.name)
        elif ob.type == "MESH" and ({"smoke"} & _mats(ob) or ("embers" in _mats(ob) and "spark" in ob.data.attributes)):
            ob.hide_render = True
            hidden.append(ob.name)
    for d in srcs:
        if d["kind"] in FLIPBOOK_KINDS:
            for ob in d["flames"]:
                ob.visible_camera = False
    # anim_crows adds animated fliers that are not under a prop root
    for root in bpy.data.objects:
        if root.name.startswith("anim_crow") and root.parent is None:
            for ob in [root, *root.children_recursive]:
                ob.hide_render = True
                hidden.append(ob.name)
    return hidden


def assign_light_groups(srcs, view_layer=None):
    """One Cycles light group per source, `base` for the sky and every other light."""
    vl = view_layer or bpy.context.scene.view_layers[0]
    for lg in list(vl.lightgroups):
        vl.lightgroups.remove(lg)
    vl.lightgroups.add(name="base")
    bpy.context.scene.world.lightgroup = "base"
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.lightgroup = "base"
    for d in srcs:
        vl.lightgroups.add(name=d["id"])
        for ob in d["flames"] + d["coals"] + d["lights"] + d["rooms"]:
            ob.lightgroup = d["id"]
    return ["base"] + [d["id"] for d in srcs]


def anchor(d):
    """World position of a source: the mean of its lights, else of its flames and coals."""
    obs = d["lights"] or d["flames"] or d["coals"] or d["rooms"]
    return sum((o.matrix_world.translation for o in obs), Vector()) / len(obs)
