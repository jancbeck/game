"""Build the courtyard from scene/plan.json and render one frame.

    /Applications/Blender.app/Contents/MacOS/Blender --background --python scene/build_scene.py -- \
        --out renders/iter_003.png [--view ref|plan|eye] [--check-scale] [--save-blend scene/courtyard.blend]

plan.json is the castle in meters, designed for realism. trace.json holds the
orthographic camera matched to the reference, used by the default `ref` view.

Views:
  ref   the reference camera; compare against ref/courtyard.webp
  plan  straight down, to judge the layout as a floor plan
  eye   a person standing in the courtyard looking at the gate

--check-scale adds 1.8 m cyan figures next to the props.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scene"))

import assets  # noqa: E402
import kit  # noqa: E402
from materials import Materials  # noqa: E402

LIGHT_SCALE = 1.0


# ---------- cameras ----------

def camera_ref(spec, res):
    """Orthographic camera aimed so that pixel `center_px` sees the world origin."""
    th, ps = math.radians(spec["elevation_deg"]), math.radians(spec["yaw_deg"])
    s = spec["px_per_m"]
    view = Vector((math.cos(th) * math.sin(ps), math.cos(th) * math.cos(ps), -math.sin(th)))
    right = Vector((math.cos(ps), -math.sin(ps), 0))
    up = Vector((math.sin(th) * math.sin(ps), math.sin(th) * math.cos(ps), math.cos(th)))
    cu, cv = spec["center_px"]
    # shift the camera so the image center is `center_px`, not the frame center
    offset = right * ((res[0] / 2 - cu) / s) + up * ((cv - res[1] / 2) / s)
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    data.ortho_scale = res[0] / s
    data.clip_end = 500
    cam = bpy.data.objects.new("cam", data)
    cam.rotation_euler = (math.pi / 2 - th, 0, -ps)
    # 45 m clears the castle; any farther and world haze stacks up between camera and scene
    cam.location = offset - view * 45
    return cam


def camera_plan(res):
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    data.ortho_scale = 34
    data.clip_end = 500
    cam = bpy.data.objects.new("cam", data)
    cam.location = (0.5, -3.0, 100)
    return cam


def camera_eye(res):
    data = bpy.data.cameras.new("cam")
    data.lens = 24
    data.clip_end = 500
    cam = bpy.data.objects.new("cam", data)
    cam.location = (-2.0, -9.0, 1.65)
    target = Vector((-0.5, 3.0, 2.6))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def install_camera(cam, res):
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y = res


# ---------- architecture ----------

def height(value, heights):
    return heights[value] if isinstance(value, str) else value


def build_block(name, b, mats, heights, merlon):
    stone = mats["stone_wall"]
    base = heights["lower_ward"]
    h = height(b["h"], heights)
    if "from" in b:
        # wall given by its center line from -> to and a thickness
        a, c = Vector((*b["from"], 0)), Vector((*b["to"], 0))
        b = dict(b, center=list((a + c) / 2)[:2], size=[(c - a).length + b["t"] * 0.5, b["t"]],
                 rot_z=math.degrees(math.atan2(c.y - a.y, c.x - a.x)))
    w, d = b["size"]
    rot = math.radians(b.get("rot_z", 0))
    cx, cy = b["center"]
    ob = kit.box(f"block_{name}", (w, d, h - base), (cx, cy, (h + base) / 2),
                 (0, 0, b.get("rot_z", 0)), stone, bevel=0.03)

    # battlements on the chosen top edges, in the block's local frame
    ux, uy = Vector((math.cos(rot), math.sin(rot), 0)), Vector((-math.sin(rot), math.cos(rot), 0))
    md, step = merlon["depth"], merlon["w"] + merlon["gap"]
    edges = b.get("merlons", [])
    if "all" in edges:
        edges = ["+x", "-x", "+y", "-y"]
    for edge in edges:
        if edge in ("+y", "-y", "center"):
            length, along = w, ux
            off = uy * {"+y": d / 2 - md / 2, "-y": -(d / 2 - md / 2), "center": 0}[edge]
        else:
            length, along = d, uy
            off = ux * (w / 2 - md / 2) * (1 if edge == "+x" else -1)
        n = max(1, int((length + merlon["gap"]) // step))
        start = -(n - 1) * step / 2
        for i in range(n):
            p = Vector((cx, cy, 0)) + off + along * (start + i * step)
            size = (merlon["w"], md, merlon["h"]) if along == ux else (md, merlon["w"], merlon["h"])
            kit.box(f"merlon_{name}_{edge}_{i}", size, (p.x, p.y, h + merlon["h"] / 2),
                    (0, 0, b.get("rot_z", 0)), stone, bevel=0.04)

    if "cut_gate" in b:
        g = b["cut_gate"]
        face_y = cy - d / 2
        r = g["width"] / 2
        cutters = [
            kit.box(f"cut_{name}_rect", (g["width"], 2.4, g["spring"] + 0.2), (g["x"], face_y, g["spring"] / 2 - 0.1)),
            kit.cylinder(f"cut_{name}_arch", r, 2.4, (g["x"], face_y, g["spring"]), (90, 0, 0), segments=32),
        ]
        for c in cutters:
            mod = ob.modifiers.new(c.name, "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = c
            c.hide_render = True
            c.display_type = "WIRE"
    return ob


def build_ground(mats, plan, holes):
    lw = plan["heights"]["lower_ward"]
    kit.box("lower_ward", (200, 200, 0.2), (0, 0, lw - 0.1), mat=mats["cobble_wet"])
    poly = plan["platform"]["polygon"]
    n = len(poly)
    verts = [(x, y, 0.0) for x, y in poly] + [(x, y, lw) for x, y in poly]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    floor = kit.mesh("courtyard_floor", verts, faces, mat=mats["cobble_wet"])
    for i, (center, rot_z, hx, hy) in enumerate(holes):
        cutter = kit.box(f"hole_{i}", (hx * 2, hy * 2, 1.0), (center.x, center.y, 0),
                         (0, 0, math.degrees(rot_z)))
        mod = floor.modifiers.new(f"hole_{i}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        cutter.hide_render = True
        cutter.display_type = "WIRE"


# ---------- props ----------

def place_asset(key, mats, loc, rot_z_deg, scale=1.0, seed=0):
    name = key.split("#")[0]
    if name in assets.available():
        mod = assets.load(name)
        root = mod.build(kit, mats, random.Random(seed))
        lights = getattr(mod, "LIGHTS", [])
    else:
        root = kit.group(f"missing_{key}")
        ph = bpy.data.materials.get("placeholder") or bpy.data.materials.new("placeholder")
        ph.diffuse_color = (0.5, 0.1, 0.5, 1)
        kit.box(f"ph_{key}", (1, 1, 1), (0, 0, 0.5), mat=ph, parent=root)
        lights = []
    root.name = f"prop_{key}"
    # flames sit around their own point light; if they cast shadows the light never escapes
    for ob in root.children_recursive:
        if ob.type == "MESH" and any(m and m.name in ("fire", "embers") for m in ob.data.materials):
            ob.visible_shadow = False
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(rot_z_deg))
    root.scale = scale if isinstance(scale, (list, tuple)) else (scale,) * 3
    bpy.context.view_layer.update()
    for i, (pos, color, watts) in enumerate(lights):
        li = bpy.data.objects.new(f"light_{key}_{i}", bpy.data.lights.new(f"light_{key}_{i}", "POINT"))
        li.data.color = color
        li.data.energy = watts * LIGHT_SCALE
        li.data.shadow_soft_size = 0.25
        li.location = root.matrix_world @ Vector(pos)
        bpy.context.collection.objects.link(li)
    return root


def entries(section):
    return [(k, v) for k, v in section.items() if not k.startswith("_")]


def build_props(plan, mats, check_scale):
    holes = []
    heights = plan["heights"]
    for i, (key, p) in enumerate(entries(plan["props"])):
        z = height(p.get("z", 0.0), heights)
        loc = Vector((p["pos"][0], p["pos"][1], z))
        scale = p.get("scale", 1.0)
        place_asset(key, mats, loc, p.get("rot_z", 0), scale, seed=i)
        if key.split("#")[0] == "grate":
            s = scale if not isinstance(scale, (list, tuple)) else scale[0]
            holes.append((loc, math.radians(p.get("rot_z", 0)), 0.62 * s, 0.62 * s))

    for i, (key, m) in enumerate(entries(plan["mounted"])):
        place_asset(key, mats, Vector(m["pos"]), m.get("rot_z", 0), m.get("scale", 1.0), seed=100 + i)

    for i, (x, y, z, rot) in enumerate(plan["crows"]["points"]):
        place_asset(f"crow#{i}", mats, Vector((x, y, z)), rot, 1.0, seed=200 + i)

    if check_scale:
        for i, (x, y, rot) in enumerate(plan["humans"]["points"]):
            place_asset(f"human#{i}", mats, Vector((x, y, 0)), rot, 1.0, seed=300 + i)
    return holes


# ---------- world and render ----------

def build_environment(env):
    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*env["sky_color"], 1.0)
    bg.inputs[1].default_value = env.get("ambient_strength", 1.0)
    m = env["moon"]
    li = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN"))
    li.data.color = m["color"]
    li.data.energy = m["strength"]
    li.data.angle = math.radians(3)
    li.rotation_euler = [math.radians(a) for a in m["direction_euler"]]
    bpy.context.collection.objects.link(li)


def _set(sock, value):
    try:
        sock.default_value = value
    except (TypeError, ValueError) as e:
        print(f"POST could not set {sock.name}={value!r}: {e}")


def _color_input(node, name):
    return next(s for s in node.inputs if s.name == name and s.type == "RGBA")


def setup_post(post):
    """Compositor: painterly Kuwahara -> bloom -> lift/gamma/gain grade -> vignette."""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("post", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    nodes, links = ng.nodes, ng.links
    img = nodes.new("CompositorNodeRLayers").outputs["Image"]

    if post.get("kuwahara"):
        k = nodes.new("CompositorNodeKuwahara")
        _set(k.inputs["Type"], "Anisotropic")
        _set(k.inputs["Size"], post["kuwahara"])
        _set(k.inputs["Sharpness"], post.get("kuwahara_sharpness", 0.5))
        links.new(img, k.inputs["Image"])
        img = k.outputs["Image"]

    if post.get("bloom"):
        g = nodes.new("CompositorNodeGlare")
        _set(g.inputs["Type"], "Bloom")
        _set(g.inputs["Threshold"], post.get("bloom_threshold", 1.0))
        _set(g.inputs["Strength"], post["bloom"])
        _set(g.inputs["Size"], post.get("bloom_size", 0.5))
        links.new(img, g.inputs["Image"])
        img = g.outputs["Image"]

    if "grade" in post:
        cb = nodes.new("CompositorNodeColorBalance")
        for name in ("Lift", "Gamma", "Gain"):
            _set(_color_input(cb, name), (*post["grade"][name.lower()], 1.0))
        links.new(img, cb.inputs["Image"])
        img = cb.outputs["Image"]

    if post.get("vignette"):
        m = nodes.new("CompositorNodeEllipseMask")
        _set(m.inputs["Size"], (0.95, 0.9))
        blur = nodes.new("CompositorNodeBlur")
        _set(blur.inputs["Size"], (300, 300))
        links.new(m.outputs["Mask"], blur.inputs["Image"])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = post["vignette"]
        links.new(img, mix.inputs[6])
        links.new(blur.outputs["Image"], mix.inputs[7])
        img = mix.outputs[2]

    out = nodes.new("NodeGroupOutput")
    links.new(img, out.inputs[0])


def setup_atmosphere(env):
    """Thin world haze so torch and brazier light reads as glow in the air."""
    density = env.get("haze", 0.0)
    if not density:
        return
    sc = bpy.context.scene
    sc.eevee.use_volume_custom_range = True
    sc.eevee.volumetric_start = 1.0
    sc.eevee.volumetric_end = 90.0
    world = sc.world
    vol = world.node_tree.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    vol.inputs["Color"].default_value = (0.6, 0.65, 0.75, 1)
    world.node_tree.links.new(vol.outputs[0], world.node_tree.nodes["World Output"].inputs["Volume"])


def render(out_path, spec):
    sc = bpy.context.scene
    sc.render.engine = spec.get("engine", "BLENDER_EEVEE")
    sc.eevee.taa_render_samples = spec.get("samples", 64)
    if spec.get("raytracing") and hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = spec.get("exposure", 0.0)
    sc.render.filepath = str(out_path)
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def main():
    global LIGHT_SCALE
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(ROOT / "scene" / "plan.json"))
    ap.add_argument("--trace", default=str(ROOT / "scene" / "trace.json"))
    ap.add_argument("--layout", default=str(ROOT / "scene" / "layout.json"))
    ap.add_argument("--out", default=str(ROOT / "renders" / "render.png"))
    ap.add_argument("--view", choices=["ref", "plan", "eye"], default="ref")
    ap.add_argument("--check-scale", action="store_true")
    ap.add_argument("--save-blend", default=None)
    args = ap.parse_args(argv)

    plan = json.loads(Path(args.plan).read_text())
    trace = json.loads(Path(args.trace).read_text())
    layout = json.loads(Path(args.layout).read_text())
    LIGHT_SCALE = layout.get("prop_light_scale", 1.0)
    res = layout["render"]["resolution"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = Materials()
    build_environment(layout["environment"])
    for name, b in entries(plan["blocks"]):
        build_block(name, b, mats, plan["heights"], plan["merlon"])
    holes = build_props(plan, mats, args.check_scale)
    build_ground(mats, plan, holes)

    cam = {"ref": lambda: camera_ref(trace["camera"], res),
           "plan": lambda: camera_plan(res),
           "eye": lambda: camera_eye(res)}[args.view]()
    install_camera(cam, res)
    setup_atmosphere(layout["environment"])
    if "post" in layout:
        setup_post(layout["post"])

    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save_blend).resolve()))
    render(Path(args.out).resolve(), layout["render"])
    print(f"rendered -> {args.out}")


main()
