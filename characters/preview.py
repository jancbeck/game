"""Quick CPU views of the character in the scene (Cycles on the CPU, so no GPU queue).

`preview(mesh, rig, out_dir)` renders the rest pose from four sides, a head close-up and the
walk cycle as a strip; scripts/make_character.py --preview runs it after the export.
"""
import math, bpy
from mathutils import Vector


def setup(res=(420, 640), samples=12):
    for n in ("Cube", "Camera", "Light"):
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n])
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w") if not sc.world else sc.world
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.55, 0.6, 0.7, 1)
    bg.inputs[1].default_value = 1.0
    if "devsun" not in bpy.data.objects:
        sun = bpy.data.lights.new("devsun", "SUN")
        sun.energy = 3.0
        o = bpy.data.objects.new("devsun", sun)
        bpy.context.collection.objects.link(o)
        o.rotation_euler = (math.radians(50), 0, math.radians(-30))
    if "devcam" not in bpy.data.objects:
        cam = bpy.data.cameras.new("devcam")
        cam.type = "ORTHO"
        o = bpy.data.objects.new("devcam", cam)
        bpy.context.collection.objects.link(o)
    sc.camera = bpy.data.objects["devcam"]
    return sc


def shot(path, yaw_deg=0, center=(0, 0, 0.9), ortho=2.0, pitch=0.0):
    sc = bpy.context.scene
    cam = bpy.data.objects["devcam"]
    cam.data.ortho_scale = ortho
    # character faces -Y; yaw 0 = camera in front (at -Y), looking +Y
    d = 6.0
    a = math.radians(yaw_deg)
    p = math.radians(pitch)
    pos = Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p))) * d + Vector(center)
    cam.location = pos
    direction = Vector(center) - pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def preview(rig, out_dir, with_walk=True):
    import os
    os.makedirs(out_dir, exist_ok=True)
    setup()
    rig.animation_data_create()
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for name, yaw in (("front", 0), ("side", 90), ("back", 180), ("q", 35)):
        shot(f"{out_dir}/rest_{name}.png", yaw)
    shot(f"{out_dir}/head.png", 25, center=(0, 0, 1.6), ortho=0.7)
    for clip, yaw in (("walk", 90), ("idle", 20), ("talk", 20)):
        if not with_walk or clip not in bpy.data.actions:
            continue
        rig.animation_data.action = bpy.data.actions[clip]
        start, end = bpy.data.actions[clip].frame_range
        for k in range(8):
            bpy.context.scene.frame_set(int(start + (end - start) * k / 8))
            shot(f"{out_dir}/{clip}_{k}.png", yaw)
