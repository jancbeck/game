"""Blockout of the harbour quarter: simple solids, flat colours, one orthographic camera.

    Blender --background --python concept-art/harbour/blockout/blockout.py -- --out <png> [--percent 50]

Metres, X east, Y north, Z up. The paving is z = 0, the water z = WATER. The camera looks north-east
and 45 degrees down, so every west face and every south face shows, and lines along X and along Y
rise at the same angle to the right and to the left.
"""

import argparse
import math
import sys

import bpy
from mathutils import Vector

WATER = -1.6
FRAME_W_M = 46.0
RESOLUTION = (2560, 2880)               # the picture: the harbour frame on top, the town square below it
# the ground point in the middle of the picture; the harbour frame's middle is (20.5, 12.5)
CENTRE = Vector((20.5 - 12.9375, 12.5 - 12.9375, 0.0))
ELEVATION = math.radians(45.0)
YAW = math.radians(45.0)               # the camera looks toward +X +Y

COLOURS = {
    "stone": (0.72, 0.66, 0.60), "brick": (0.62, 0.22, 0.17), "paving": (0.45, 0.40, 0.42),
    "roof": (0.60, 0.20, 0.13), "water": (0.05, 0.33, 0.36), "dark": (0.05, 0.04, 0.05),
    "wood": (0.36, 0.22, 0.12), "door": (0.25, 0.14, 0.08), "glass": (0.16, 0.22, 0.26),
    "glow": (1.0, 0.55, 0.15), "cloth": (0.85, 0.75, 0.62), "cloth_red": (0.70, 0.25, 0.25),
    "net": (0.75, 0.68, 0.55), "hull": (0.30, 0.25, 0.30), "iron": (0.10, 0.10, 0.11),
    "green": (0.20, 0.35, 0.15), "banner": (0.60, 0.08, 0.08), "wicker": (0.60, 0.45, 0.25), "mud": (0.24, 0.19, 0.15), "straw": (0.62, 0.52, 0.28),
}
_mats = {}


def mat(key):
    if key not in _mats:
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*COLOURS[key], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35 if key in ("water", "paving") else 0.9
        if key == "glow":
            bsdf.inputs["Emission Color"].default_value = (*COLOURS[key], 1.0)
            bsdf.inputs["Emission Strength"].default_value = 4.0
        _mats[key] = m
    return _mats[key]


def _finish(name, colour):
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat(colour))
    return ob


def box(name, lo, hi, colour):
    lo, hi = Vector(lo), Vector(hi)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lo + hi) / 2)
    bpy.context.active_object.scale = hi - lo
    return _finish(name, colour)


def cyl(name, centre, radius, z0, z1, colour, axis="z", verts=32):
    """A cylinder; for axis x or y, z0..z1 is the extent along that axis and centre the middle of the disc."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=z1 - z0)
    ob = bpy.context.active_object
    if axis == "z":
        ob.location = (centre[0], centre[1], (z0 + z1) / 2)
    elif axis == "y":
        ob.rotation_euler = (math.pi / 2, 0, 0)
        ob.location = (centre[0], (z0 + z1) / 2, centre[2])
    else:
        ob.rotation_euler = (0, math.pi / 2, 0)
        ob.location = ((z0 + z1) / 2, centre[1], centre[2])
    return _finish(name, colour)


def prism(name, lo, hi, ridge_h, colour, along="x"):
    """A gable roof over the rectangle lo..hi (z of lo = eaves), ridge along X or Y."""
    x0, y0, z = lo
    x1, y1 = hi
    if along == "x":
        ym = (y0 + y1) / 2
        v = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, ym, z + ridge_h), (x1, ym, z + ridge_h)]
        f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    else:
        xm = (x0 + x1) / 2
        v = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (xm, y0, z + ridge_h), (xm, y1, z + ridge_h)]
        f = [(0, 4, 5, 3), (1, 2, 5, 4), (0, 1, 4), (2, 3, 5), (0, 3, 2, 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat(colour))
    return ob


def merlons(name, x0, y0, x1, y1, z, step=1.6, size=0.8, h=0.9):
    """Square merlons along the outline of a rectangle (a line when one side has no width)."""
    def run(ax, ay, bx, by):
        length = math.hypot(bx - ax, by - ay)
        n = max(int(length // step), 1)
        for i in range(n + 1):
            t = i / n
            cx, cy = ax + (bx - ax) * t, ay + (by - ay) * t
            box(name, (cx - size / 2, cy - size / 2, z), (cx + size / 2, cy + size / 2, z + h), "stone")
    if abs(y1 - y0) < 1.5:
        run(x0, (y0 + y1) / 2, x1, (y0 + y1) / 2)
    elif abs(x1 - x0) < 1.5:
        run((x0 + x1) / 2, y0, (x0 + x1) / 2, y1)
    else:
        i = size / 2
        run(x0 + i, y0 + i, x1 - i, y0 + i)
        run(x0 + i, y1 - i, x1 - i, y1 - i)
        run(x0 + i, y0 + i, x0 + i, y1 - i)
        run(x1 - i, y0 + i, x1 - i, y1 - i)


def bands(name, lo, hi, zs, t=0.03):
    """Brick courses around a box, as thin red belts."""
    for z in zs:
        box(name, (lo[0] - t, lo[1] - t, z), (hi[0] + t, hi[1] + t, z + 0.22), "brick")


def opening(name, face, at, z0, width, height, colour, proud=0.06, arch=True):
    """A door or window on a south face (y = const, face 's') or a west face (x = const, face 'w')."""
    top = z0 + height - (width / 2 if arch else 0.0)
    if face == "s":
        x, y = at
        box(name, (x - width / 2, y - proud, z0), (x + width / 2, y + 0.05, top), colour)
        if arch:
            cyl(name, (x, 0, top), width / 2, y - proud, y + 0.05, colour, axis="y")
    else:
        x, y = at
        box(name, (x - proud, y - width / 2, z0), (x + 0.05, y + width / 2, top), colour)
        if arch:
            cyl(name, (0, y, top), width / 2, x - proud, x + 0.05, colour, axis="x")


def quad(name, corners, colour):
    me = bpy.data.meshes.new(name)
    me.from_pydata(corners, [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat(colour))
    return ob


def blob(name, centre, radius, colour, squash=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=radius, location=centre)
    bpy.context.active_object.scale = (1.0, 1.0, squash)
    return _finish(name, colour)


def barrel(x, y, z=0.0):
    cyl("barrel", (x, y), 0.38, z, z + 0.95, "wood", verts=16)


def ground():
    # the square is L-shaped around the basin; the water lies north of y = 12 and east of x = 14
    box("paving_west", (-30, -30, -5), (14, 28.5, 0), "paving")
    box("paving_south", (14, -30, -5), (60, 12, 0), "paving")
    box("paving_town", (-90, -90, -5), (60, -30, 0), "paving")
    box("paving_town_west", (-90, -30, -5), (-30, 28.5, 0), "paving")
    box("water", (-40, -40, WATER - 0.2), (90, 90, WATER), "water")
    box("mole", (21, 12, -5), (24.5, 29, 0), "paving")
    for x in (21.0, 24.2):
        box("mole_kerb", (x, 12.6, 0), (x + 0.3, 29, 0.35), "stone")
    box("quay_kerb", (14, 11.7, 0), (21, 12, 0.35), "stone")
    box("quay_kerb", (13.7, 12, 0), (14, 28.5, 0.35), "stone")
    box("quay_kerb", (-30, 28.2, 0), (13.7, 28.5, 0.35), "stone")
    for x, y in [(21.15, 17), (21.15, 23), (24.35, 28.0)]:
        cyl("bollard", (x, y), 0.2, 0.35, 0.85, "iron", verts=12)
    # beacon at the head of the mole
    box("beacon_base", (21.9, 27.2, 0), (23.6, 28.9, 2.4), "stone")
    box("beacon_cap", (21.7, 27.0, 2.4), (23.8, 29.1, 2.7), "stone")
    cyl("beacon_basket", (22.75, 28.05), 0.45, 2.7, 3.6, "iron", verts=12)


def hall():
    lo, hi, h = (-9.0, 17.0), (9.0, 27.0), 9.0
    box("hall", (*lo, 0), (*hi, h), "stone")
    bands("hall_band", lo, hi, [1.2, 2.4, 4.2, 5.0, 7.6, 8.4])
    box("hall_frieze", (lo[0] - 0.03, lo[1] - 0.03, 4.42), (hi[0] + 0.03, hi[1] + 0.03, 5.0), "brick")
    merlons("hall_merlon", lo[0], lo[1], hi[0], hi[1], h)
    prism("hall_roof", (lo[0] + 0.9, lo[1] + 0.9, h + 0.1), (hi[0] - 0.9, hi[1] - 0.9), 1.6, "roof", along="x")
    # arcade on the right of the south face: three bays, the store behind in shadow
    for i in range(3):
        opening("hall_arch", "s", (2.2 + i * 2.4, lo[1]), 0.0, 1.9, 3.6, "dark")
    for x in (1.0, 3.4, 5.8, 8.2):
        cyl("hall_column", (x, lo[1] - 0.35), 0.22, 0.0, 2.6, "cloth", verts=16)
    # upper floor: door at the head of the stair, windows over the arcade
    opening("hall_door_up", "s", (-2.8, lo[1]), 4.5, 1.5, 2.6, "door")
    for x in (2.2, 4.6, 7.0):
        opening("hall_window", "s", (x, lo[1]), 5.6, 1.0, 1.9, "glass")
    for y in (19.5, 22.0, 24.5):
        opening("hall_window_w", "w", (lo[0], y), 5.6, 1.0, 1.9, "glass")
    # outside stair along the south face, rising east to a landing
    steps, rise, run = 15, 0.3, 0.42
    for i in range(steps):
        x = -8.8 + i * run
        box("hall_stair", (x, 14.9, 0), (x + run, 17.0, (i + 1) * rise), "stone")
    box("hall_landing", (-8.8 + steps * run, 14.9, 0), (-1.0, 17.0, 4.5), "stone")
    box("hall_stair_wall", (-8.8, 14.6, 0), (-1.0, 14.9, 4.5 + 0.9), "stone").select_set(False)
    opening("hall_door_low", "s", (-2.2, 14.6), 0.0, 1.4, 2.4, "door")
    box("hall_banner", (0.0, 16.9, 5.1), (1.1, 17.0, 8.2), "banner")
    rod("hall_banner_pole", (-0.2, 16.85, 8.25), (1.3, 16.85, 8.25), 0.05, "wood")
    barrel(2.0, 15.6), barrel(2.9, 15.9), barrel(6.6, 16.0)


def stair_wall_slope():
    """The stair's outer wall follows the flight: cut the block above the slope by replacing it with steps."""
    ob = bpy.data.objects.get("hall_stair_wall")
    bpy.data.objects.remove(ob)
    steps, rise, run = 15, 0.3, 0.42
    for i in range(steps):
        x = -8.8 + i * run
        box("hall_stair_wall", (x, 14.6, 0), (x + run, 14.9, (i + 1) * rise + 0.9), "stone")
    box("hall_stair_wall", (-8.8 + steps * run, 14.6, 0), (-1.0, 14.9, 5.4), "stone")


def sea_wall():
    box("sea_wall", (24.5, 12.0, WATER - 2), (36.0, 13.3, 3.0), "stone")
    merlons("sea_wall_merlon", 24.9, 12.0, 36.0, 13.3, 3.0, step=1.7, size=0.85)
    box("sea_wall_east", (40.5, 12.0, WATER - 2), (70.0, 13.3, 3.0), "stone")
    merlons("sea_wall_merlon", 41.5, 12.0, 70.0, 13.3, 3.0, step=1.7, size=0.85)
    box("shed", (42.5, 6.0, 0), (50.0, 11.9, 3.2), "stone")
    prism("shed_roof", (42.2, 5.7, 3.2), (50.3, 12.0), 1.6, "roof", along="x")
    opening("shed_door", "w", (42.5, 9.0), 0.0, 2.2, 2.8, "door")
    for i in range(4):
        cyl("spar", (0, 4.2 + i * 0.3, 0.15 + (i % 2) * 0.2), 0.12, 42.0, 48.5, "wood", axis="x", verts=10)
    box("mole_gate_pier", (24.5, 12.0, 0), (25.4, 13.3, 3.0), "stone")
    cyl("tower", (38.0, 13.0), 3.6, WATER - 2, 8.5, "stone", verts=40)
    for z in (2.0, 4.6, 5.4, 7.4):
        cyl("tower_band", (38.0, 13.0), 3.63, z, z + 0.22, "brick", verts=40)
    for k in range(10):
        a = k * math.tau / 10
        x, y = 38.0 + 3.2 * math.cos(a), 13.0 + 3.2 * math.sin(a)
        box("tower_merlon", (x - 0.45, y - 0.45, 8.5), (x + 0.45, y + 0.45, 9.4), "stone")
    opening("tower_window", "s", (38.0, 9.4), 5.6, 0.7, 1.5, "glass", proud=0.02)
    opening("tower_window", "w", (34.4, 13.0), 5.6, 0.7, 1.5, "glass", proud=0.02)
    # net racks against the wall, fish baskets
    for x0 in (26.5, 29.4, 32.3):
        for x in (x0, x0 + 2.2):
            box("rack_post", (x - 0.05, 11.0, 0), (x + 0.05, 11.1, 2.1), "wood")
        box("rack_bar", (x0 - 0.2, 11.0, 2.0), (x0 + 2.4, 11.1, 2.1), "wood")
        quad("net", [(x0 + 0.15, 11.05, 2.1), (x0 + 2.05, 11.05, 2.1), (x0 + 2.05, 10.2, 0.05), (x0 + 0.15, 10.2, 0.05)], "cloth_red" if x0 > 32 else "net")
        quad("net", [(x0 + 0.15, 11.05, 2.1), (x0 + 2.05, 11.05, 2.1), (x0 + 1.9, 11.7, 0.6), (x0 + 0.3, 11.7, 0.6)], "cloth_red" if x0 > 32 else "net")
    for x, y in [(25.6, 11.0), (26.0, 10.2)]:
        cyl("basket", (x, y), 0.4, 0, 0.75, "wicker", verts=14)
    box("fish_crate", (27.0, 9.2, 0), (28.3, 10.0, 0.4), "wicker")


def tavern():
    lo, hi, h = (28.0, -6.0), (37.0, 4.0), 5.6
    box("tavern", (*lo, 0), (*hi, h), "stone")
    bands("tavern_band", lo, hi, [1.2, 2.4, 3.6, 4.8])
    prism("tavern_roof", (lo[0] - 0.4, lo[1] - 0.4, h), (hi[0] + 0.4, hi[1] + 0.4), 2.4, "roof", along="y")
    box("tavern_chimney", (33.6, -2.0, h + 0.6), (34.6, -1.0, h + 3.4), "stone")
    opening("tavern_door", "w", (lo[0], -3.4), 0.0, 1.5, 2.6, "dark")
    opening("tavern_window", "w", (lo[0], 2.2), 3.4, 0.9, 1.5, "glass")
    opening("tavern_window", "w", (lo[0], -0.6), 3.4, 0.9, 1.5, "glass")
    for x in (30.0, 32.5, 35.0):
        opening("tavern_window_s", "s", (x, lo[1]), 1.2, 0.9, 1.6, "glass")
    # lean-to awning on the west face over the tables
    me = bpy.data.meshes.new("awning")
    me.from_pydata([(28.0, -1.4, 3.1), (28.0, 3.6, 3.1), (24.6, 3.6, 2.2), (24.6, -1.4, 2.2)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("awning", me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat("cloth_red"))
    for y in (-1.3, 3.5):
        box("awning_post", (24.6, y - 0.06, 0), (24.72, y + 0.06, 2.2), "wood")
    for y in (-0.4, 2.0):
        box("table", (25.4, y, 0.7), (27.2, y + 0.9, 0.78), "wood")
        for x in (25.5, 27.0):
            box("table_leg", (x, y + 0.1, 0), (x + 0.1, y + 0.8, 0.7), "wood")
        for sx in (25.7, 26.6):
            box("stool", (sx, y - 0.6, 0), (sx + 0.4, y - 0.2, 0.45), "wood")
    box("sign_bracket", (27.0, -2.05, 3.6), (28.0, -1.95, 3.68), "iron")
    box("sign", (27.1, -2.03, 2.8), (27.8, -1.97, 3.55), "wood")
    barrel(27.4, -5.0)
    cyl("pot", (27.3, -6.6), 0.4, 0, 0.8, "wicker", verts=14)
    for y, z, r in [(-5.3, 0.9, 0.35), (-5.0, 1.6, 0.4), (-5.4, 2.3, 0.45), (-4.9, 3.0, 0.5), (-5.5, 3.7, 0.55), (-4.6, 4.2, 0.6), (-6.0, 4.4, 0.5)]:
        blob("vine", (27.95, y, z), r, "green", squash=0.9).scale[0] = 0.35


def well():
    cx, cy = 15.5, 1.5
    cyl("well", (cx, cy), 1.1, 0, 0.9, "stone", verts=24)
    cyl("well_hole", (cx, cy), 0.8, 0.85, 0.92, "dark", verts=24)
    for dx in (-1.0, 1.0):
        box("well_post", (cx + dx - 0.08, cy - 0.08, 0.9), (cx + dx + 0.08, cy + 0.08, 2.6), "wood")
    cyl("well_roller", (0, cy, 2.0), 0.14, cx - 1.0, cx + 1.0, "wood", axis="x", verts=12)
    prism("well_roof", (cx - 1.5, cy - 1.0, 2.6), (cx + 1.5, cy + 1.0), 0.8, "roof", along="x")


def stall(name, x, y, cloth):
    """A market stall, open to the south: four posts, a cloth roof falling to the north, a counter with goods."""
    for px in (x, x + 2.8):
        box(name + "_post", (px, y + 1.9, 0), (px + 0.1, y + 2.0, 2.0), "wood")
        box(name + "_post", (px, y, 0), (px + 0.1, y + 0.1, 2.6), "wood")
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - 0.2, y - 0.3, 2.65), (x + 3.1, y - 0.3, 2.65), (x + 3.1, y + 2.2, 1.95), (x - 0.2, y + 2.2, 1.95)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat(cloth))
    box(name + "_counter", (x + 0.2, y + 0.3, 0), (x + 2.7, y + 1.2, 0.85), "wood")
    for i in range(3):
        box(name + "_goods", (x + 0.3 + i * 0.8, y + 0.4, 0.85), (x + 0.95 + i * 0.8, y + 1.1, 1.1), "wicker")


def dressing():
    stall("stall_a", 2.5, 7.5, "cloth")
    stall("stall_b", 6.6, 7.5, "cloth_red")
    # a two-wheeled cart, shafts to the east
    box("cart_bed", (20.0, 3.0, 0.75), (22.6, 4.4, 0.9), "wood")
    for y in (2.95, 4.3):
        box("cart_side", (20.0, y, 0.9), (22.6, y + 0.1, 1.35), "wood")
    for y in (2.75, 4.5):
        cyl("cart_wheel", (21.2, 0, 0.65), 0.65, y, y + 0.12, "wood", axis="y", verts=20)
    for y in (3.1, 4.25):
        box("cart_shaft", (22.6, y, 0.75), (24.4, y + 0.08, 0.83), "wood")
    for i, (x, y) in enumerate([(20.3, 3.3), (21.1, 3.4), (21.9, 3.3)]):
        box("cart_sack", (x, y, 0.9), (x + 0.6, y + 0.8, 1.35), "cloth")
    # goods landed at the root of the pier
    for x, y, z in [(20.4, 9.2, 0), (21.4, 9.2, 0), (20.9, 9.2, 0.8), (20.6, 8.0, 0)]:
        box("crate", (x, y, z), (x + 0.9, y + 0.9, z + 0.8), "wood")
    barrel(15.0, 10.6), barrel(15.8, 10.9), barrel(22.4, 8.6)
    for x, y in [(10.2, 15.4), (10.9, 15.7), (11.5, 15.3), (10.6, 16.3)]:
        cyl("amphora", (x, y), 0.26, 0, 0.9, "brick", verts=12)
    # a hand crane on the quay beside the western boat
    box("crane_base", (18.6, 10.2, 0), (19.8, 11.4, 0.4), "stone")
    box("crane_post", (19.09, 10.7, 0.4), (19.31, 10.92, 5.4), "wood")
    rod("crane_jib", (19.2, 10.8, 5.0), (17.6, 14.2, 6.6), 0.09, "wood")
    box("crane_rope", (17.58, 14.18, 3.0), (17.62, 14.22, 6.6), "iron")
    blob("crane_load", (17.6, 14.2, 2.6), 0.5, "cloth", squash=0.8)
    for x, y, r in [(9.0, 4.0, 1.6), (12.5, 8.5, 1.2), (19.5, 5.5, 1.8), (23.5, 1.0, 1.3), (16.5, -4.0, 1.7), (5.0, 12.0, 1.4),
                    (26.5, 7.5, 1.5), (30.5, 9.5, 1.2), (22.0, -6.0, 1.5), (11.0, 1.0, 1.0), (3.0, 2.0, 1.6), (20.0, 11.0, 0.9)]:
        d = cyl("mud", (x, y), r, 0.0, 0.015, "mud", verts=9)
        d.scale = (1.0 + (x % 1.3) * 0.5, 0.6 + (y % 0.9) * 0.4, 1.0)
        d.rotation_euler = (0, 0, x * 1.7)
    for x, y in [(19.0, 3.6), (18.4, 4.6), (23.0, 5.2), (8.0, 6.2), (14.0, 6.0), (25.0, -2.5)]:
        blob("dung", (x, y, 0.05), 0.22, "mud", squash=0.45)
    for x, y in [(21.5, 5.4), (3.5, 6.6), (27.5, 8.8)]:
        cyl("straw", (x, y), 0.9, 0.0, 0.03, "straw", verts=8).scale = (1.4, 0.7, 1.0)
    # fish sellers under a patched tarp, south of the net racks
    for px, py, h in [(28.0, 6.4, 2.5), (31.6, 6.4, 2.5), (28.0, 8.2, 2.0), (31.6, 8.2, 2.0)]:
        box("tarp_post", (px, py, 0), (px + 0.1, py + 0.1, h), "wood")
    quad("tarp", [(27.7, 6.1, 2.55), (32.0, 6.1, 2.55), (32.0, 8.6, 1.95), (27.7, 8.6, 1.95)], "net")
    for x in (28.3, 30.1):
        box("fish_table", (x, 6.7, 0.75), (x + 1.5, 7.6, 0.85), "wood")
        box("fish_table_leg", (x + 0.1, 6.8, 0), (x + 1.4, 7.5, 0.75), "dark")
        box("fish", (x + 0.15, 6.8, 0.85), (x + 1.35, 7.5, 0.95), "glass")
    for x, y in [(27.2, 6.8), (32.6, 7.0), (32.9, 7.9), (29.6, 5.6)]:
        cyl("basket", (x, y), 0.42, 0, 0.6, "wicker", verts=14)
    # stone trough and hay by a tethering rail, west of the well
    box("trough", (8.5, 10.2, 0), (11.0, 11.1, 0.6), "stone")
    box("trough_water", (8.65, 10.35, 0.55), (10.85, 10.95, 0.61), "water")
    for x in (8.2, 11.3):
        box("rail_post", (x, 11.9, 0), (x + 0.12, 12.02, 1.1), "wood")
    box("rail", (8.2, 11.92, 1.0), (11.42, 12.0, 1.1), "wood")
    blob("hay", (12.2, 10.8, 0.3), 0.9, "straw", squash=0.6)
    # goods under a tarp, sacks by the arcade, a handcart, nets and baskets on the pier
    blob("covered_goods", (24.0, -3.0, 0.4), 1.5, "net", squash=0.6)
    for x, y, z in [(9.8, 13.6, 0), (10.6, 13.5, 0), (10.2, 13.6, 0.45), (11.4, 13.9, 0)]:
        blob("sack", (x, y, z + 0.3), 0.45, "cloth", squash=0.7)
    box("handcart_bed", (13.5, -5.5, 0.5), (15.1, -4.6, 0.62), "wood")
    cyl("handcart_wheel", (14.3, 0, 0.45), 0.45, -5.7, -5.6, "wood", axis="y", verts=16)
    cyl("handcart_wheel", (14.3, 0, 0.45), 0.45, -4.5, -4.4, "wood", axis="y", verts=16)
    blob("handcart_load", (14.3, -5.05, 0.9), 0.5, "wicker", squash=0.6)
    blob("net_heap", (22.6, 19.0, 0.25), 0.9, "net", squash=0.4)
    for x, y in [(23.6, 21.0), (23.7, 21.9), (22.0, 24.5), (22.3, 15.0)]:
        cyl("basket", (x, y), 0.4, 0, 0.6, "wicker", verts=14)
    # washing on a line from the tavern to a post
    box("line_post", (24.0, -7.5, 0), (24.12, -7.38, 2.8), "wood")
    box("line", (24.06, -7.46, 2.7), (28.0, -7.42, 2.73), "iron")
    for i, c in enumerate(["cloth", "cloth_red", "cloth", "net"]):
        box("washing", (24.5 + i * 0.85, -7.45, 1.7 + (i % 2) * 0.25), (25.15 + i * 0.85, -7.43, 2.7), c)
    box("bench", (9.6, 18.5, 0.4), (10.0, 20.5, 0.5), "wood")
    for x, y in [(12.2, 21.0), (12.6, 22.0), (12.1, 23.2)]:
        cyl("coil", (x, y), 0.4, 0, 0.18, "wicker", verts=14)


def rod(name, a, b, radius, colour):
    """A thin round bar from point a to point b: a rope, a spar."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=radius, depth=d.length, location=(a + b) / 2)
    ob = bpy.context.active_object
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return _finish(name, colour)


def boat(name, x, y0, quay_x, length=12.5, beam=3.8):
    """A heavy coastal trader lying along Y, bow north, made fast hard against the quay face at quay_x."""
    y1 = y0 + length
    free = 1.5                                   # freeboard amidships
    v, f = [], []
    sections = [(0.0, 0.55), (0.12, 0.9), (0.5, 1.0), (0.85, 0.85), (1.0, 0.12)]
    for t, w in sections:
        y, half = y0 + t * length, beam / 2 * w
        sheer = 0.9 * (2 * t - 1) ** 2
        v += [(x - half, y, WATER + free + sheer), (x - half * 0.7, y, WATER - 0.2), (x + half * 0.7, y, WATER - 0.2), (x + half, y, WATER + free + sheer)]
    for i in range(len(sections) - 1):
        a, b = i * 4, i * 4 + 4
        f += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1), (a + 2, a + 3, b + 3, b + 2)]
    f += [(0, 3, 2, 1), (16, 17, 18, 19)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat("hull"))
    deck = WATER + free - 0.35
    box(name + "_deck", (x - beam * 0.44, y0 + 0.6, deck - 0.15), (x + beam * 0.44, y1 - 1.2, deck), "wood")
    box(name + "_stern_deck", (x - beam * 0.42, y0 + 0.3, deck), (x + beam * 0.42, y0 + 2.8, deck + 0.9), "wood")
    box(name + "_hatch", (x - 0.9, y0 + 6.3, deck), (x + 0.9, y0 + 8.6, deck + 0.3), "door")
    mast_y = y0 + length * 0.52
    cyl(name + "_mast", (x, mast_y), 0.16, deck, deck + 8.0, "wood", verts=10)
    # the yard is lowered and lashed along the deck with the sail furled on it
    rod(name + "_yard", (x + 0.5, y0 + 2.0, deck + 1.6), (x + 0.5, y1 - 1.5, deck + 1.9), 0.09, "wood")
    rod(name + "_sail", (x + 0.5, y0 + 2.6, deck + 1.38), (x + 0.5, y1 - 2.2, deck + 1.66), 0.26, "cloth")
    for dy in (-2.2, 2.6):
        rod(name + "_stay", (x, mast_y, deck + 7.8), (x - beam * 0.45, mast_y + dy, deck + 0.4), 0.025, "iron")
        rod(name + "_stay", (x, mast_y, deck + 7.8), (x + beam * 0.45, mast_y + dy, deck + 0.4), 0.025, "iron")
    for bx, by in [(-0.9, 3.6), (0.1, 3.9), (-0.5, 4.8), (0.8, 10.2), (-0.7, 9.6)]:
        cyl(name + "_cargo", (x + bx, y0 + by), 0.38, deck, deck + 0.9, "wood", verts=12)
    box(name + "_crate", (x - 1.3, y0 + 9.0, deck), (x - 0.3, y0 + 10.0, deck + 0.7), "wicker")
    # made fast: head and stern lines and two springs to the quay, fenders between hull and wall
    side = -1.0 if quay_x < x else 1.0
    rail = x + side * beam * 0.45
    for by, qy in [(0.6, -1.2), (2.5, 4.5), (length - 3.5, length - 6.0), (length - 0.8, length + 0.8)]:
        rod(name + "_line", (rail, y0 + by, deck + 0.5), (quay_x + side * 0.15, y0 + qy, 0.6), 0.09, "cloth")
        cyl("bollard", (quay_x + side * 0.15, y0 + qy), 0.2, 0.0, 0.85, "iron", verts=12)
    for by in (3.5, 6.5, 9.0):
        blob(name + "_fender", (x + side * beam * 0.5, y0 + by, WATER + 0.9), 0.3, "wicker", squash=1.6)
    # a gangplank from the quay to the deck
    gy = y0 + 5.2
    quad(name + "_plank", [(quay_x + side * 0.6, gy, 0.02), (quay_x + side * 0.6, gy + 0.7, 0.02), (rail - side * 0.3, gy + 0.7, deck + 0.1), (rail - side * 0.3, gy, deck + 0.1)], "wood")


def house(name, lo, hi, h, ridge_h, along, doors=(), windows=()):
    """A plain town house: walls with brick bands, a tiled gable roof, doors and windows on the south and west faces."""
    box(name, (*lo, 0), (*hi, h), "stone")
    bands(name + "_band", lo, hi, [z for z in (1.2, 2.4, 3.6, 4.8, 6.0) if z < h - 0.3])
    prism(name + "_roof", (lo[0] - 0.4, lo[1] - 0.4, h), (hi[0] + 0.4, hi[1] + 0.4), ridge_h, "roof", along=along)
    for face, at, z0, width, height, colour in doors:
        opening(name + "_door", face, at, z0, width, height, colour)
    for face, at, z0 in windows:
        opening(name + "_window", face, at, z0, 0.9, 1.5, "glass")


def town():
    """The square south of the harbour frame: a chapel, a smithy, a fountain under a plane tree, houses and a street out."""
    # chapel: a low hall with a drum and a shallow dome, door to the south
    lo, hi, h = (-15.0, -15.0), (-6.0, -7.0), 5.2
    box("chapel", (*lo, 0), (*hi, h), "stone")
    bands("chapel_band", lo, hi, [1.2, 2.4, 3.6, 4.8])
    prism("chapel_roof", (lo[0] - 0.3, lo[1] - 0.3, h), (hi[0] + 0.3, hi[1] + 0.3), 1.0, "roof", along="x")
    cyl("chapel_drum", (-10.5, -11.0), 2.4, h + 0.3, h + 2.0, "stone", verts=16)
    blob("chapel_dome", (-10.5, -11.0, h + 2.0), 2.5, "roof", squash=0.55)
    opening("chapel_door", "s", (-10.5, lo[1]), 0.0, 1.6, 2.9, "door")
    for x in (-13.3, -7.7):
        opening("chapel_window", "s", (x, lo[1]), 2.2, 0.7, 1.8, "glass")
    for y in (-13.0, -9.0):
        opening("chapel_window_w", "w", (lo[0], y), 2.2, 0.7, 1.8, "glass")
    for i in range(3):
        box("chapel_step", (-11.8 + i * 0.2, lo[1] - 0.9 + i * 0.3, 0), (-9.2 - i * 0.2, lo[1], 0.15 * (i + 1)), "stone")
    box("chapel_bench", (-14.6, -15.8, 0), (-12.4, -15.3, 0.45), "stone")
    # smithy: an open shed, the forge against its back wall
    box("smithy_wall_n", (11.0, -16.3, 0), (17.0, -16.0, 3.0), "stone")
    box("smithy_wall_e", (16.7, -21.0, 0), (17.0, -16.0, 3.0), "stone")
    for x, y in [(11.0, -21.0), (14.0, -21.0), (11.0, -18.5)]:
        box("smithy_post", (x, y, 0), (x + 0.18, y + 0.18, 3.0), "wood")
    prism("smithy_roof", (10.6, -21.4, 3.0), (17.4, -15.6), 1.2, "roof", along="x")
    box("forge", (14.9, -17.9, 0), (16.6, -16.4, 0.95), "stone")
    box("forge_coals", (15.1, -17.7, 0.95), (16.4, -16.6, 1.02), "dark")
    box("forge_hood", (14.9, -17.0, 2.2), (16.6, -16.3, 3.0), "stone")
    box("forge_chimney", (15.4, -16.9, 3.0), (16.1, -16.3, 5.2), "stone")
    cyl("anvil_block", (13.6, -18.6), 0.32, 0, 0.55, "wood", verts=12)
    box("anvil", (13.25, -18.78, 0.55), (13.95, -18.42, 0.85), "iron")
    cyl("smithy_tub", (12.2, -17.2), 0.45, 0, 0.6, "wood", verts=14)
    for i in range(4):
        box("woodpile", (17.3, -20.6 + i * 0.45, 0), (18.5, -20.2 + i * 0.45, 0.9 - 0.15 * (i % 2)), "wood")
    # fountain: an octagonal basin with a short pillar, a plane tree and its bench beside it
    cyl("fountain", (-2.0, -20.0), 1.8, 0, 0.7, "stone", verts=8)
    cyl("fountain_water", (-2.0, -20.0), 1.5, 0.6, 0.72, "water", verts=8)
    cyl("fountain_pillar", (-2.0, -20.0), 0.3, 0.7, 1.9, "stone", verts=8)
    cyl("fountain_bowl", (-2.0, -20.0), 0.7, 1.9, 2.1, "stone", verts=8)
    cyl("tree_trunk", (3.0, -9.0), 0.4, 0, 3.4, "wood", verts=10)
    for dx, dy, dz, r in [(0, 0, 5.0, 2.6), (1.6, 0.6, 4.4, 1.9), (-1.5, -0.4, 4.5, 2.0), (0.3, -1.6, 4.3, 1.8), (-0.4, 1.5, 4.6, 1.8)]:
        blob("tree_crown", (3.0 + dx, -9.0 + dy, dz), r, "green", squash=0.75)
    cyl("tree_bench", (3.0, -9.0), 1.3, 0, 0.45, "stone", verts=12)
    # houses: a shop with an awning on the east side, houses that close the square and leave a street to the south
    house("shop", (0.0, -30.0), (9.0, -21.0), 6.2, 2.2, "y",
          doors=[("w", (0.0, -25.5), 0.0, 1.5, 2.6, "dark")],
          windows=[("w", (0.0, -23.0), 3.6), ("w", (0.0, -28.0), 3.6), ("s", (2.5, -30.0), 3.6), ("s", (6.5, -30.0), 3.6), ("s", (4.5, -30.0), 1.2)])
    quad("shop_awning", [(0.0, -28.6, 2.9), (0.0, -22.4, 2.9), (-2.4, -22.4, 2.1), (-2.4, -28.6, 2.1)], "cloth")
    for y in (-28.5, -22.5):
        box("shop_awning_post", (-2.4, y - 0.06, 0), (-2.28, y + 0.06, 2.1), "wood")
    box("shop_counter", (-1.9, -28.0, 0), (-0.9, -26.4, 0.85), "wood")
    for i in range(3):
        box("shop_goods", (-1.8, -27.9 + i * 0.5, 0.85), (-1.0, -27.5 + i * 0.5, 1.1), "wicker")
    barrel(-0.6, -23.2), barrel(-1.3, -23.6)
    house("house_west", (-30.0, -22.0), (-20.0, -13.0), 6.0, 2.2, "y",
          doors=[("s", (-25.0, -22.0), 0.0, 1.4, 2.5, "door")],
          windows=[("s", (-28.0, -22.0), 3.6), ("s", (-22.0, -22.0), 3.6), ("s", (-22.0, -22.0), 1.2)])
    house("house_south", (-8.0, -44.0), (3.0, -34.0), 5.6, 2.2, "x",
          doors=[("w", (-8.0, -38.0), 0.0, 1.4, 2.5, "door")],
          windows=[("w", (-8.0, -41.0), 3.4), ("w", (-8.0, -35.5), 3.4)])
    house("house_low", (-24.0, -37.0), (-15.0, -28.0), 5.0, 2.0, "y",
          windows=[("s", (-21.0, -37.0), 3.0), ("s", (-18.0, -37.0), 3.0)])
    # things left standing in the square
    box("handcart_bed", (-13.0, -22.4, 0.6), (-11.2, -21.3, 0.72), "wood")
    for y in (-22.55, -21.25):
        cyl("handcart_wheel", (-12.1, 0, 0.5), 0.5, y, y + 0.1, "wood", axis="y", verts=16)
    for x, y, z in [(-18.6, -15.4, 0), (-17.6, -15.5, 0), (-18.1, -15.4, 0.8), (7.4, -19.6, 0)]:
        box("crate", (x, y, z), (x + 0.9, y + 0.9, z + 0.8), "wood")
    barrel(-16.4, -15.6), barrel(9.6, -20.4), barrel(-19.2, -23.2)
    for x, y in [(-3.8, -12.2), (-3.1, -12.6), (-4.2, -12.9)]:
        box("sack", (x, y, 0), (x + 0.7, y + 0.5, 0.45), "cloth")


# Lamps the game lights: id, position of the flame, kind. The lantern body is in the picture, unlit.
LAMPS = [
    ("tavern_door", (27.7, -2.2, 2.5), "lantern"),
    ("tavern_awning", (26.3, 0.6, 1.05), "lantern"),
    ("tavern_awning_2", (26.3, 2.9, 1.05), "lantern"),
    ("hall_arcade", (4.6, 16.6, 3.0), "lantern"),
    ("hall_door", (-1.6, 16.8, 6.4), "lantern"),
    ("beacon", (22.75, 28.05, 3.5), "fire"),
    ("fish_stall", (29.9, 6.3, 2.3), "lantern"),
    ("forge", (15.75, -17.15, 1.25), "fire"),
    ("chapel_door", (-9.3, -15.25, 2.7), "lantern"),
    ("shop", (-0.25, -24.4, 2.6), "lantern"),
    ("house_west", (-24.0, -22.25, 2.6), "lantern"),
]


def lamps():
    for name, (x, y, z), kind in LAMPS:
        if kind == "lantern":
            box("lamp_" + name, (x - 0.1, y - 0.1, z - 0.16), (x + 0.1, y + 0.1, z + 0.16), "iron")


def camera(percent):
    forward = Vector((math.sin(YAW) * math.cos(ELEVATION), math.cos(YAW) * math.cos(ELEVATION), -math.sin(ELEVATION)))
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = FRAME_W_M * max(1.0, RESOLUTION[1] / RESOLUTION[0])     # Blender measures the longer side
    cam.clip_start, cam.clip_end = 1.0, 400.0
    ob = bpy.data.objects.new("camera", cam)
    ob.location = CENTRE - forward * 120.0
    ob.rotation_euler = (math.pi / 2 - ELEVATION, 0.0, -YAW)
    bpy.context.collection.objects.link(ob)
    sc = bpy.context.scene
    sc.camera = ob
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *RESOLUTION, percent


def light():
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle = 2.2, math.radians(50)
    ob = bpy.data.objects.new("sun", sun)
    ob.rotation_euler = (math.radians(50), 0, math.radians(-110))   # from the south-west, high
    bpy.context.collection.objects.link(ob)
    world = bpy.context.scene.world or bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.55, 0.6, 0.7, 1.0)
    bg.inputs[1].default_value = 0.35


IDS = {"water": (0, 0, 1), "trough_water": (0, 1, 1), "boat_west": (1, 0, 0), "boat_east": (1, 1, 0),
       "hall_banner": (0, 1, 0), "tavern_chimney": (1, 0, 1), "washing": (1, 1, 1)}


def ids_materials():
    """Every object becomes a flat light-free colour: its entry in IDS by name prefix, else black."""
    flat = {}
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        key = max((k for k in IDS if ob.name.startswith(k)), key=len, default=None)
        colour = IDS.get(key, (0, 0, 0))
        if colour not in flat:
            m = bpy.data.materials.new("id")
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs[0].default_value = (*colour, 1.0)
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(em.outputs[0], out.inputs[0])
            flat[colour] = m
        ob.data.materials.clear()
        ob.data.materials.append(flat[colour])
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.hide_render = True
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    bpy.context.scene.render.filter_size = 0.01


# Things the player can look at: id, object name prefixes, name, where the figure stands (x, y).
HOTSPOTS = [
    ("well", ["well"], "Well", (15.5, -0.3)),
    ("crane", ["crane"], "Hand crane", (19.2, 9.4)),
    ("trough", ["trough", "rail"], "Trough", (9.75, 9.5)),
    ("ship_west", ["boat_west"], "The near ship", (13.2, 17.9)),
    ("ship_east", ["boat_east"], "The far ship", (23.8, 19.6)),
    ("fish_stall", ["fish", "tarp"], "Fish stall", (29.6, 5.6)),
    ("market", ["stall_"], "Market stalls", (5.6, 6.7)),
    ("tavern", ["tavern_door", "sign", "awning", "table", "stool"], "Tavern", (27.2, -3.4)),
    ("hall", ["hall_arch", "hall_column", "hall_door", "hall_banner"], "Customs hall", (4.6, 15.3)),
    ("beacon", ["beacon"], "Beacon", (22.75, 26.4)),
    ("cart", ["cart_"], "Cart", (21.3, 2.2)),
    ("nets", ["net", "rack"], "Drying nets", (30.0, 9.5)),
    ("chapel", ["chapel"], "Chapel", (-10.5, -16.6)),
    ("smithy", ["smithy", "forge", "anvil"], "Smithy", (12.6, -19.6)),
    ("fountain", ["fountain"], "Fountain", (-2.0, -22.6)),
    ("tree", ["tree"], "Plane tree", (3.0, -11.0)),
    ("shop", ["shop"], "Chandler's shop", (-3.2, -25.5)),
]
NOT_OBSTACLES = ("paving", "water", "mole", "mud", "dung", "straw", "walk", "trough_water", "well_hole", "net_heap", "tree_crown", "shop_awning")
WALK_X, WALK_Y, CELL = (-40.0, 46.0), (-50.0, 29.0), 0.25


def hotspot_index(name):
    best, length = 0, 0
    for k, (_, prefixes, _, _) in enumerate(HOTSPOTS, 1):
        for pre in prefixes:
            if name.startswith(pre) and len(pre) > length:
                best, length = k, len(pre)
    return best


def render_exr(path, samples):
    """Render the scene with Cycles to a float EXR and return it as H x W x 3, top row first."""
    import numpy as np
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception as err:
        print("cycles on CPU:", err)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = samples > 1
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 1.0 if samples > 1 else 0.01
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3]


def data_materials():
    """Every object emits (depth along the view axis / 1000, hotspot index / 255, 1 on water)."""
    cache = {}
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        key = (hotspot_index(ob.name), 1.0 if ob.name in ("water", "trough_water") else 0.0)
        if key not in cache:
            m = bpy.data.materials.new("data")
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            cam = nt.nodes.new("ShaderNodeCameraData")
            div = nt.nodes.new("ShaderNodeMath")
            div.operation = "DIVIDE"
            div.inputs[1].default_value = 1000.0
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            comb.inputs[1].default_value = key[0] / 255.0
            comb.inputs[2].default_value = key[1]
            em = nt.nodes.new("ShaderNodeEmission")
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(cam.outputs["View Z Depth"], div.inputs[0])
            nt.links.new(div.outputs[0], comb.inputs[0])
            nt.links.new(comb.outputs[0], em.inputs[0])
            nt.links.new(em.outputs[0], out.inputs[0])
            cache[key] = m
        ob.data.materials.clear()
        ob.data.materials.append(cache[key])


def light_materials():
    """Plain matte surfaces, so a lamp's render is the light that falls on each pixel."""
    grey = bpy.data.materials.new("matte")
    grey.use_nodes = True
    grey.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    grey.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    wet = bpy.data.materials.new("matte_water")
    wet.use_nodes = True
    wet.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.25, 0.25, 1.0)
    wet.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(wet if ob.name in ("water", "trough_water") else grey)


def bounds(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def walk_mesh():
    """The paving as rows of quads, 0.25 m cells, with everything that stands on it cut out."""
    import numpy as np
    nx, ny = int((WALK_X[1] - WALK_X[0]) / CELL), int((WALK_Y[1] - WALK_Y[0]) / CELL)
    xs = WALK_X[0] + (np.arange(nx) + 0.5) * CELL
    ys = WALK_Y[0] + (np.arange(ny) + 0.5) * CELL
    gx, gy = np.meshgrid(xs, ys)
    free = ((gx < 13.7) & (gy < 28.2)) | ((gx >= 13.7) & (gy < 11.7)) | ((gx > 21.3) & (gx < 24.2) & (gy < 28.9))
    kind = np.zeros((ny, nx), np.uint8)             # 0 cobble, 1 mud, 2 straw
    bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        lo, hi = bounds(ob)
        inside = (gx > lo[0]) & (gx < hi[0]) & (gy > lo[1]) & (gy < hi[1])
        if ob.name.startswith(("mud", "straw")):
            cx, cy, rx, ry = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (hi[0] - lo[0]) / 2, (hi[1] - lo[1]) / 2
            disc = ((gx - cx) / rx) ** 2 + ((gy - cy) / ry) ** 2 < 1.0
            kind[disc] = 1 if ob.name.startswith("mud") else 2
        elif not ob.name.startswith(NOT_OBSTACLES) and hi[2] > 0.2 and lo[2] < 1.8:
            pad = 0.1
            free &= ~((gx > lo[0] - pad) & (gx < hi[0] + pad) & (gy > lo[1] - pad) & (gy < hi[1] + pad))
    names = ["cobble", "mud", "straw"]
    verts, faces, face_mat = [], [], []
    for j in range(ny):
        i = 0
        while i < nx:
            if not free[j, i]:
                i += 1
                continue
            k = i
            while k + 1 < nx and free[j, k + 1] and kind[j, k + 1] == kind[j, i]:
                k += 1
            x0, x1 = WALK_X[0] + i * CELL, WALK_X[0] + (k + 1) * CELL
            y0, y1 = WALK_Y[0] + j * CELL, WALK_Y[0] + (j + 1) * CELL
            n = len(verts)
            verts += [(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)]
            faces.append((n, n + 1, n + 2, n + 3))
            face_mat.append(int(kind[j, i]))
            i = k + 1
    me = bpy.data.meshes.new("walk")
    me.from_pydata(verts, [], faces)
    for nme in names:
        me.materials.append(bpy.data.materials.new(nme))
    me.polygons.foreach_set("material_index", face_mat)
    ob = bpy.data.objects.new("walk", me)
    bpy.context.collection.objects.link(ob)
    area = {nme: float(sum(1 for m in face_mat if m == q)) for q, nme in enumerate(names)}
    return ob, float(free.sum() * CELL * CELL), free, kind


def export_glb(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True)


def export(out_dir, walk_only=False):
    """Game data of the blockout: depth, hotspot ids, water mask, the light of each lamp, walk and proxy meshes."""
    import json
    import os
    import numpy as np
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    cam = sc.camera
    bpy.context.view_layer.update()
    solids = [ob for ob in bpy.data.objects if ob.type == "MESH" and not ob.name.startswith(("water", "mud", "dung", "straw", "trough_water"))]
    export_glb(os.path.join(out_dir, "proxy.glb"), solids)
    walk, area, free, kind = walk_mesh()
    export_glb(os.path.join(out_dir, "walk.glb"), [walk])
    np.save(os.path.join(out_dir, "walk_free.npy"), free)
    np.save(os.path.join(out_dir, "walk_kind.npy"), kind)
    if walk_only:
        return
    walk.hide_render = True
    hot = []
    for k, (hid, prefixes, name, stand) in enumerate(HOTSPOTS, 1):
        obs = [ob for ob in bpy.data.objects if ob.type == "MESH" and hotspot_index(ob.name) == k]
        los, his = zip(*(bounds(ob) for ob in obs))
        lo = [min(v[i] for v in los) for i in range(3)]
        hi = [max(v[i] for v in his) for i in range(3)]
        hot.append({"id": hid, "name": name, "lo": lo, "hi": hi, "stand": stand})
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.hide_render = True
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    data_materials()
    data = render_exr(os.path.join(out_dir, "_data.exr"), 1)
    (data[:, :, 0] * 1000.0).astype(np.float32).tofile(os.path.join(out_dir, "depth.f32"))
    np.save(os.path.join(out_dir, "ids.npy"), np.rint(data[:, :, 1] * 255.0).astype(np.uint8))
    np.save(os.path.join(out_dir, "water.npy"), (data[:, :, 2] > 0.5).astype(np.uint8))
    light_materials()
    for name, pos, kind_ in LAMPS:
        lamp = bpy.data.lights.new("lamp_" + name, "POINT")
        lamp.energy = 4000.0 if kind_ == "fire" else 900.0
        lamp.color = (1.0, 0.45, 0.14) if kind_ == "fire" else (1.0, 0.56, 0.22)
        lamp.shadow_soft_size = 0.25 if kind_ == "fire" else 0.08
        ob = bpy.data.objects.new("lamp_light_" + name, lamp)
        ob.location = pos
        bpy.context.collection.objects.link(ob)
        body = bpy.data.objects.get("lamp_" + name)
        if body:
            body.hide_render = True          # the lantern must not shadow its own flame
        img = render_exr(os.path.join(out_dir, "_light.exr"), 48)
        np.save(os.path.join(out_dir, f"light_{name}.npy"), img.astype(np.float16))
        if body:
            body.hide_render = False
        bpy.data.objects.remove(ob)
    m = cam.matrix_world
    meta = {
        "camera": {"location": list(cam.location), "rotation_euler_xyz": list(cam.rotation_euler), "ortho_scale": cam.data.ortho_scale,
                   "right": list(m.col[0].xyz), "up": list(m.col[1].xyz), "back": list(m.col[2].xyz),
                   "elevation_deg": math.degrees(ELEVATION), "yaw_deg": math.degrees(YAW),
                   "near": cam.data.clip_start, "far": cam.data.clip_end},
        "resolution": [sc.render.resolution_x, sc.render.resolution_y], "water_z": WATER,
        "lamps": [{"id": n, "position": list(p), "kind": k} for n, p, k in LAMPS],
        "hotspots": hot, "walk_area_m2": area,
        "chimney": [34.1, -1.5, 9.0],
    }
    with open(os.path.join(out_dir, "export.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    for tmp in ("_data.exr", "_light.exr"):
        os.remove(os.path.join(out_dir, tmp))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--export", help="write the game data of the blockout into this folder instead of a picture")
    ap.add_argument("--ids", action="store_true", help="render flat colours that name the moving parts, black elsewhere")
    ap.add_argument("--walk-only", action="store_true", help="with --export: write only proxy.glb, walk.glb and the walk maps")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ground(), hall(), stair_wall_slope(), sea_wall(), tavern(), well(), dressing(), town(), lamps()
    boat("boat_west", 16.15, 12.6, 14.0)
    boat("boat_east", 26.65, 14.2, 24.5)
    camera(args.percent)
    light()
    if args.export:
        export(args.export, args.walk_only)
        return
    if args.ids:
        ids_materials()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = args.out
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


main()
