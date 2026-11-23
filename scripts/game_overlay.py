"""Check images for the game export, drawn over game/assets/layers/reference.png.

    Blender --background --python scripts/game_overlay.py      # writes game/build/overlay.json
    .venv/bin/python scripts/game_overlay.py draw              # walk mesh, exits, perches: game/build/overlay_walk.png
    .venv/bin/python scripts/game_overlay.py flip              # each flipbook's frame 0 composited at its rect:
                                                               # game/build/flip_<id>.png (reference | composite)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"

if "flip" in sys.argv:
    import numpy as np
    from PIL import Image
    s = json.loads((GAME / "data" / "scene.json").read_text())
    ref = np.asarray(Image.open(GAME / "assets" / "layers" / "reference.png").convert("RGB")) / 255.0
    lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)  # noqa: E731
    enc = lambda c: np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)  # noqa: E731
    for f in s["flipbooks"]:
        at = np.asarray(Image.open(GAME / f["atlas"]).convert("RGBA")) / 255.0
        cw, ch = f["cell"]
        x, y, w, h = f["rect"]
        cell = Image.fromarray((at[:ch, :cw] * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
        cell = np.asarray(cell) / 255.0
        rgb, a = lin(cell[:, :, :3]) * f["scale"], cell[:, :, 3:4]
        m = 40
        X0, Y0, X1, Y1 = max(0, x - m), max(0, y - m), min(ref.shape[1], x + w + m), min(ref.shape[0], y + h + m)
        under = ref[Y0:Y1, X0:X1].copy()
        comp = under.copy()
        sub = lin(comp[y - Y0:y - Y0 + h, x - X0:x - X0 + w])
        # display-referred approximation: the reference is AgX, the flipbook linear; enough to judge registration
        comp[y - Y0:y - Y0 + h, x - X0:x - X0 + w] = np.clip(enc(rgb * 0.6 + (1 - a) * sub), 0, 1)
        side = np.concatenate([under, comp], axis=1)
        img = Image.fromarray((side * 255).astype(np.uint8))
        if img.width < 600:
            img = img.resize((img.width * 2, img.height * 2), Image.NEAREST)
        img.save(GAME / "build" / f"flip_{f['id']}.png")
    sys.exit(0)

if "draw" in sys.argv:
    from PIL import Image, ImageDraw
    d = json.loads((GAME / "build" / "overlay.json").read_text())
    base = Image.open(GAME / "assets" / "layers" / "reference.png").convert("RGB")
    sx = base.width / 2560
    over = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(over)
    for tri, z in d["tris"]:
        col = (0, 255, 80, 70) if z < 0.1 else (255, 200, 0, 110)
        dr.polygon([(x * sx, y * sx) for x, y in tri], fill=col, outline=(0, 255, 80, 160) if z < 0.1 else (255, 200, 0, 220))
    for name, (x, y) in d["exits"]:
        dr.ellipse([x * sx - 7, y * sx - 7, x * sx + 7, y * sx + 7], fill=(255, 40, 40, 255))
        dr.text((x * sx + 9, y * sx - 6), name, fill=(255, 255, 255, 255))
    for x, y in d["perches"]:
        dr.ellipse([x * sx - 3, y * sx - 3, x * sx + 3, y * sx + 3], fill=(80, 160, 255, 255))
    Image.alpha_composite(base.convert("RGBA"), over).convert("RGB").save(GAME / "build" / "overlay_walk.png")
    sys.exit(0)

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

sys.path.insert(0, str(ROOT / "scene"))
import game_frame as gf  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
trace = json.loads((ROOT / "scene" / "trace.json").read_text())
cam = gf.camera_game(trace["camera"])
bpy.context.scene.collection.objects.link(cam)
bpy.context.scene.camera = cam
r = bpy.context.scene.render
r.resolution_x, r.resolution_y = gf.RES
bpy.ops.import_scene.gltf(filepath=str(GAME / "assets" / "walk.glb"))
bpy.context.view_layer.update()
sc = bpy.context.scene


def px(p):
    v = world_to_camera_view(sc, cam, Vector(p))
    return [v.x * gf.RES[0], (1 - v.y) * gf.RES[1]]


tris = []
for ob in sc.objects:
    if ob.type != "MESH":
        continue
    me = ob.data
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        ps = [ob.matrix_world @ me.vertices[i].co for i in t.vertices]
        tris.append([[px(p) for p in ps], max(p.z for p in ps)])
s = json.loads((GAME / "data" / "scene.json").read_text())
g2b = lambda p: (p[0], -p[2], p[1])  # noqa: E731
exits = [[e["id"], px(g2b(e["pos"]))] for e in s["walk"]["exits"]]
perches = [px(g2b(p["pos"])) for p in s["crows"]["perches"]]
(GAME / "build" / "overlay.json").write_text(json.dumps({"tris": tris, "exits": exits, "perches": perches}))
