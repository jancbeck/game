"""Stand-in data for the round-19 game runtime, in the shape of the Blender export contract.

    Blender --background --factory-startup --python scene/make_game_stub.py

STAND-IN DATA. Nothing here comes from a render of the round-19 frame. It lets the runtime run
against the contract (2560 x 1440 layers, light groups, masks, flipbooks, crow model, walk
mesh) before the real export exists. Everything goes to game/assets_stub/; game/config.json
picks between it and the real game/data/scene.json.

- base: the round-18 still, scaled into the wider 2560 x 1440 frame (edges padded), then taken
  back through Blender's AgX to linear, minus the fake light groups. It still shows the rain
  that the round-18 still had baked in.
- groups: a warm glow around a few light anchors, with an inverse-square falloff over the world
  positions rebuilt from depth and a Lambert term from depth normals.
- reference.png: Blender's AgX render (save_render) of base + all groups at intensity 1.
- masks: puddles are noise blobs on the floor; wet is high on upward faces.
- flipbooks: a procedural flame (add) and a smoke plume (alpha) at the fire basket.
- crow.glb: a crude crow from primitives with body, head, tail, wing_l and wing_r nodes,
  pivots at the joints; it faces +Z in glTF (Blender -Y).
- walk.glb: the proxy floor minus the wall footprints, the gate passage, the wall stair to the
  NW tower door with its landing, and the gallows stair and deck, as ramps.
"""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import bake_view_lut as lut  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
OUT = GAME / "assets_stub"
W, H = 2560, 1440
OLD_W, OLD_H = 1536, 1024
SCALE = H / OLD_H                     # same vertical coverage
INNER_W = round(OLD_W * SCALE)        # 2160
PAD = (W - INNER_W) // 2              # 200


def v3(a):
    return np.array(a, np.float64)


# ---------- camera ----------

def camera(scene18):
    c = dict(scene18["camera"])
    height_m = OLD_H / c["blender"]["px_per_m"]
    c["ortho_width_m"] = height_m * W / H
    c["resolution"] = [W, H]
    c["blender"] = dict(c["blender"], ortho_scale=c["ortho_width_m"], px_per_m=W / c["ortho_width_m"])
    c["_doc"] = ("STAND-IN: the round-18 camera widened to 2560 x 1440 at the same vertical coverage. "
                 + scene18["camera"]["_doc"])
    return c


class Proj:
    def __init__(self, cam):
        self.o = v3(cam["origin"])
        self.bx, self.by, self.bz = (v3(cam[k]) for k in ("basis_x", "basis_y", "basis_z"))
        self.mpp = cam["ortho_width_m"] / W

    def pixel(self, p):
        d = v3(p) - self.o
        return (W / 2 + d @ self.bx / self.mpp, H / 2 - d @ self.by / self.mpp)

    def depth(self, p):
        return float(-(v3(p) - self.o) @ self.bz)

    def world(self, depth):
        """World position of every pixel centre (H, W, 3) from a depth image."""
        xs = (np.arange(W) + 0.5 - W / 2) * self.mpp
        ys = (H / 2 - np.arange(H) - 0.5) * self.mpp
        return (self.o[None, None] + xs[None, :, None] * self.bx + ys[:, None, None] * self.by
                - depth[..., None] * self.bz)


# ---------- image io ----------

def read_png(path):
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1].copy()


def _bpy_image(name, rgb):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :rgb.shape[2]] = rgb
    img.pixels.foreach_set(rgba[::-1].ravel())
    return img


def save(rgb, path, fmt, depth="8", mode="RGB", view=None, linear_data=False):
    """fmt PNG or OPEN_EXR. view: apply the scene's view transform (PNG of linear data)."""
    if linear_data:
        # data, not colour: written as given, 8 bits per channel, no view transform
        h, w = rgb.shape[:2]
        img = bpy.data.images.new(Path(path).stem, w, h, alpha=True, float_buffer=False)
        img.colorspace_settings.name = "Non-Color"
        rgba = np.ones((h, w, 4), np.float32)
        rgba[..., :rgb.shape[2]] = np.clip(rgb, 0, 1)
        img.pixels.foreach_set(rgba[::-1].ravel())
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        return
    scene = bpy.context.scene
    s = scene.render.image_settings
    s.file_format = fmt
    s.color_mode = mode
    s.color_depth = depth
    if fmt == "OPEN_EXR":
        s.exr_codec = "ZIP"
    scene.view_settings.view_transform = view or "Standard"
    scene.view_settings.look = "None"
    scene.display_settings.display_device = "sRGB"
    img = _bpy_image(Path(path).stem, rgb)
    if linear_data:
        img.colorspace_settings.name = "Non-Color"
    img.save_render(str(path), scene=scene)
    bpy.data.images.remove(img)


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def resize(img, w, h, nearest=False):
    """Bilinear (or nearest) resize of an (h, w, c) array."""
    ih, iw = img.shape[:2]
    ys = (np.arange(h) + 0.5) * ih / h - 0.5
    xs = (np.arange(w) + 0.5) * iw / w - 0.5
    if nearest:
        return img[np.clip(np.round(ys).astype(int), 0, ih - 1)][:, np.clip(np.round(xs).astype(int), 0, iw - 1)]
    y0 = np.clip(np.floor(ys).astype(int), 0, ih - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, iw - 1)
    y1, x1 = np.minimum(y0 + 1, ih - 1), np.minimum(x0 + 1, iw - 1)
    fy = np.clip(ys - y0, 0, 1)[:, None, None]
    fx = np.clip(xs - x0, 0, 1)[None, :, None]
    a, b = img[y0][:, x0], img[y0][:, x1]
    c, d = img[y1][:, x0], img[y1][:, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def into_frame(img, nearest=False):
    inner = resize(img, INNER_W, H, nearest)
    return np.pad(inner, ((0, 0), (PAD, W - INNER_W - PAD), (0, 0)), mode="edge")


def blur(a, r):
    """Box blur, radius r, applied twice (cheap Gaussian)."""
    for _ in range(2):
        for axis in (0, 1):
            c = np.cumsum(np.pad(a, [(r + 1, r) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge"),
                          axis=axis)
            n = a.shape[axis]
            a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
                 - np.take(c, np.arange(0, n), axis=axis)) / (2 * r + 1)
    return a


# ---------- AgX inverse ----------

def agx_inverse(target, cpu, iters=10):
    """Linear values whose AgX display encoding is `target` (H, W, 3), by per-channel Newton steps."""
    t = np.clip(target, 0.002, 0.998).astype(np.float32)
    L = np.full_like(t, math.log2(0.18))
    h = 0.05
    for _ in range(iters):
        x = 2.0 ** L
        y = lut.apply(cpu, x)
        dy = (lut.apply(cpu, x * 2.0 ** h) - y) / h
        L = np.clip(L + np.clip((t - y) / np.maximum(dy, 1e-3), -1.5, 1.5), -14.0, 6.0)
    x = 2.0 ** L
    err = np.abs(lut.apply(cpu, x) - t)
    print(f"AgX inverse: mean error {err.mean() * 255:.2f}, p99 {np.percentile(err, 99) * 255:.2f} code values")
    return np.where(target < 0.002, 0.0, x)


# ---------- value noise ----------

def vnoise2(x, y, seed):
    def hsh(i, j):
        h = (i * 374761393 + j * 668265263 + seed * 2246822519) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        return (h ^ (h >> 16)) / 4294967295.0
    i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - i, y - j
    ux, uy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = hsh(i, j), hsh(i + 1, j), hsh(i, j + 1), hsh(i + 1, j + 1)
    return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy


# ---------- layers ----------

GROUPS = [
    # id, curve, anchor (Godot), colour, strength, falloff radius m
    ("fire_basket", "fire", "brazier/0", [1.0, 1.1, -0.55], [1.0, 0.42, 0.10], 2.6, 1.4),
    ("guardroom_door", "interior", "lit_door/0", [3.9, 1.0, -2.2], [1.0, 0.55, 0.22], 1.4, 1.1),
    ("cookhouse", "lamp", "shed/0", [-7.0, 1.0, -1.7], [1.0, 0.6, 0.3], 0.9, 1.3),
    ("forge", "banked", "forge/0", [2.9, 1.1, 7.0], [1.0, 0.3, 0.06], 1.0, 1.0),
]


def seed_of(text):
    h = 2166136261
    for c in text.encode():
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h & 0xFFFFFF


def normals(P):
    dx = np.gradient(P, axis=1)
    dy = np.gradient(P, axis=0)
    n = np.cross(dy, dx)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    return n


def make_layers(scene18, cam, proj):
    still = read_png(GAME / "assets/background.png")[..., :3]
    depth18 = np.fromfile(GAME / "assets/depth.f32", "<f4").reshape(OLD_H, OLD_W, 1)
    depth = into_frame(depth18, nearest=True)[..., 0].astype(np.float32)
    display = into_frame(still)
    # darken the padded borders a little so the stand-in edges read as stand-in
    edge = np.ones(W, np.float32)
    edge[:PAD] = np.linspace(0.55, 1.0, PAD)
    edge[W - PAD:] = np.linspace(1.0, 0.55, PAD)
    display = display * edge[None, :, None]

    cpu = lut.processor("AgX", None)
    lin = agx_inverse(display, cpu)
    P = proj.world(depth)
    N = normals(P)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722])

    (OUT / "layers").mkdir(parents=True, exist_ok=True)
    groups, total = [], np.zeros_like(lin)
    for gid, curve, seedname, anchor, col, strength, r0 in GROUPS:
        a = v3(anchor)
        d = a[None, None] - P
        r = np.linalg.norm(d, axis=-1)
        lam = np.clip((N * d).sum(-1) / np.maximum(r, 1e-6), 0.0, 1.0) * 0.8 + 0.2
        fake = strength / (1.0 + (r / r0) ** 2) * lam
        fake = fake[..., None] * np.array(col)[None, None]
        # never take more from the still than it has: base + groups = the still at rest
        cap = np.minimum(1.0, 0.85 * lum / np.maximum(fake @ np.array([0.2126, 0.7152, 0.0722]), 1e-6))
        g = (fake * cap[..., None]).astype(np.float32)
        g = np.minimum(g, 0.85 * lin - total)
        g = np.maximum(g, 0.0)
        total += g
        save(g, OUT / f"layers/lg_{gid}.exr", "OPEN_EXR", depth="16")
        groups.append(dict(id=gid, image=f"assets_stub/layers/lg_{gid}.exr", curve=curve,
                           seed=seed_of(seedname), anchor=anchor))
        print(f"group {gid}: max {g.max():.3f}, mean {g.mean():.5f}")
    base = np.maximum(lin - total, 0.0).astype(np.float32)
    save(base, OUT / "layers/base.exr", "OPEN_EXR", depth="16")
    # Blender's own display render of everything at intensity 1
    save((base + total).astype(np.float32), OUT / "layers/reference.png", "PNG", view="AgX")
    depth.astype("<f4").tofile(OUT / "depth.f32")

    # masks
    (OUT / "masks").mkdir(parents=True, exist_ok=True)
    up = np.clip((N[..., 1] - 0.75) / 0.2, 0, 1)
    floor = up * (np.abs(P[..., 1]) < 0.08)
    blobs = (0.6 * vnoise2(P[..., 0] / 1.3, P[..., 2] / 1.3, 11) + 0.4 * vnoise2(P[..., 0] / 0.45, P[..., 2] / 0.45, 12))
    puddle = floor * np.clip((blobs - 0.58) / 0.06, 0, 1)
    puddle = np.clip(blur(puddle.astype(np.float32), 1), 0, 1)
    wet = np.clip(0.35 + 0.65 * up, 0, 1)
    save(np.repeat(puddle[..., None], 3, -1), OUT / "masks/puddle.png", "PNG", mode="BW", linear_data=True)
    save(np.repeat(wet[..., None], 3, -1), OUT / "masks/wet.png", "PNG", mode="BW", linear_data=True)
    cam_n = np.stack([N @ proj.bx, N @ proj.by, N @ proj.bz], -1) * 0.5 + 0.5
    save(cam_n.astype(np.float32), OUT / "masks/normal.png", "PNG", linear_data=True)
    print(f"puddle cover {puddle.mean() * 100:.1f}% of the frame")
    return groups, depth


# ---------- flipbooks ----------

def flame_frames(fw, fh, frames, seed=3):
    u = (np.arange(fw) + 0.5) / fw * 2 - 1
    v = 1 - (np.arange(fh) + 0.5) / fh            # 0 at the bottom
    U, V = np.meshgrid(u, v)
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        sway = 0.18 * V ** 1.3 * (np.sin(5.0 * V - 2 * ph + 0.7) + 0.5 * np.sin(9.0 * V - 4 * ph + 2.1))
        width = 0.62 * np.clip(1 - V, 0, 1) ** 0.75 * (0.9 + 0.1 * np.sin(3 * ph + 13 * V))
        height = 0.82 + 0.1 * np.sin(ph + 1.3) + 0.06 * np.sin(3 * ph)
        lick = 0.5 + 0.5 * np.sin(14 * V - 6 * ph + 4 * U) * np.sin(3 * U + 2 * ph)
        x = np.abs(U - sway) / np.maximum(width, 1e-3)
        body = np.clip(1 - x, 0, 1) ** 0.8 * np.clip(1 - V / height, 0, 1) ** 0.7
        body *= 0.75 + 0.25 * lick
        heat = body ** 1.5
        col = np.stack([np.clip(heat * 3.2, 0, 3.0), np.clip(heat * 1.6, 0, 1.5) * heat ** 0.3,
                        np.clip(heat * 0.5, 0, 0.4) * heat], -1)
        out.append(col)
    return out


def smoke_frames(fw, fh, frames, seed=5):
    rng = np.random.default_rng(seed)
    u = (np.arange(fw) + 0.5) / fw
    v = 1 - (np.arange(fh) + 0.5) / fh
    U, V = np.meshgrid(u, v)
    K = 9
    offs = rng.uniform(0, 1, K)
    xs = rng.uniform(-0.08, 0.08, K)
    out = []
    for f in range(frames):
        a = np.zeros_like(U)
        for k in range(K):
            s = (offs[k] + f / frames) % 1.0          # loops: every puff moves one full height per loop
            cy = 0.05 + 0.95 * s
            cx = 0.35 + xs[k] + 0.35 * s ** 1.5         # leans downwind (+x)
            rad = 0.06 + 0.16 * s
            fade = np.sin(math.pi * s) ** 1.2
            a += fade * np.exp(-((U - cx) ** 2 / (rad * 0.7) ** 2 + (V - cy) ** 2 / rad ** 2))
        a = np.clip(a * 0.45, 0, 0.7)
        rgba = np.concatenate([np.full(U.shape + (3,), 0.09, np.float32), a[..., None]], -1)
        out.append(rgba)
    return out


def atlas(frames, cols, rows):
    fh, fw = frames[0].shape[:2]
    ch = frames[0].shape[2]
    a = np.zeros((fh * rows, fw * cols, ch), np.float32)
    for i, fr in enumerate(frames):
        r, c = divmod(i, cols)
        a[r * fh:(r + 1) * fh, c * fw:(c + 1) * fw] = fr
    return a


def make_flipbooks(proj):
    (OUT / "flipbooks").mkdir(parents=True, exist_ok=True)
    books = []
    base = [1.0, 0.82, -0.55]                     # top of the fire basket, Godot axes
    bx, by = proj.pixel(base)
    d = proj.depth(base) - 0.1
    fw, fh = 56, 84
    fr = flame_frames(fw, fh, 48)
    # PNG holds sRGB-encoded linear emission divided by `scale`
    gain = 3.0
    a = atlas(fr, 8, 6) / gain
    save(lin_to_srgb(a).astype(np.float32), OUT / "flipbooks/fire_basket_flame.png", "PNG", linear_data=True)
    books.append(dict(id="fire_basket_flame", atlas="assets_stub/flipbooks/fire_basket_flame.png",
                      cols=8, rows=6, frames=48, fps=24, loop=True,
                      rect=[round(bx - fw / 2), round(by - fh + 6), fw, fh], blend="add",
                      depth=None, depth_m=round(d, 3), group="fire_basket",
                      cell=[fw, fh], encoding="srgb", scale=gain))
    sw, sh = 96, 160
    sm = smoke_frames(sw, sh, 48)
    a = atlas(sm, 8, 6)
    a[..., :3] = lin_to_srgb(a[..., :3] * a[..., 3:])      # premultiplied, as the export writes it
    save(a.astype(np.float32), OUT / "flipbooks/fire_basket_smoke.png", "PNG", mode="RGBA", linear_data=True)
    books.append(dict(id="fire_basket_smoke", atlas="assets_stub/flipbooks/fire_basket_smoke.png",
                      cols=8, rows=6, frames=48, fps=12, loop=True,
                      rect=[round(bx - sw * 0.3), round(by - fh - sh + 30), sw, sh], blend="premul",
                      depth=None, depth_m=round(d, 3), group=None, cell=[sw, sh], encoding="srgb", scale=1.0))
    return books


# ---------- crow model ----------

def make_crow():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("feather")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.018, 0.018, 0.022, 1)
    bsdf.inputs["Roughness"].default_value = 0.45
    beak_m = bpy.data.materials.new("beak")
    beak_m.use_nodes = True
    beak_m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.03, 1)

    def part(name, parent, loc):
        e = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(e)
        e.parent = parent
        e.location = loc
        return e

    def mesh(op, name, parent, loc, scale, m=mat, rot=(0, 0, 0), **kw):
        op(location=(0, 0, 0), **kw)
        ob = bpy.context.active_object
        ob.name = name + "_mesh"
        ob.scale = scale
        ob.rotation_euler = rot
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        ob.location = loc
        ob.parent = parent
        ob.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        return ob

    root = bpy.data.objects.new("crow", None)
    bpy.context.collection.objects.link(root)
    # bird faces -Y (Blender), feet at z = 0, about 0.45 m long
    body = part("body", root, (0, 0, 0.17))
    mesh(bpy.ops.mesh.primitive_uv_sphere_add, "body", body, (0, 0.02, 0), (0.075, 0.15, 0.08),
         segments=16, ring_count=10)
    for sx in (1, -1):
        mesh(bpy.ops.mesh.primitive_cylinder_add, f"leg_{'r' if sx > 0 else 'l'}", root, (0.03 * sx, 0.01, 0.06),
             (0.008, 0.008, 0.06), vertices=6)
    head = part("head", body, (0, -0.12, 0.06))
    mesh(bpy.ops.mesh.primitive_uv_sphere_add, "head", head, (0, -0.03, 0.02), (0.05, 0.06, 0.05),
         segments=12, ring_count=8)
    mesh(bpy.ops.mesh.primitive_cone_add, "beak", head, (0, -0.11, 0.01), (0.018, 0.05, 0.016),
         m=beak_m, rot=(math.radians(90), 0, 0), vertices=8)
    tail = part("tail", body, (0, 0.14, 0.0))
    mesh(bpy.ops.mesh.primitive_cube_add, "tail", tail, (0, 0.09, -0.01), (0.04, 0.1, 0.006),
         rot=(math.radians(-8), 0, 0))
    for side, sx in (("r", 1), ("l", -1)):
        w = part(f"wing_{side}", body, (0.06 * sx, -0.03, 0.03))
        # folded wing, long along the body; the runtime opens it about the pivot
        mesh(bpy.ops.mesh.primitive_cube_add, f"wing_{side}", w, (0.012 * sx, 0.07, -0.012),
             (0.012, 0.13, 0.05), rot=(math.radians(-12), 0, 0))
    path = OUT / "crow.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_apply=True, use_selection=False)
    print("crow:", path)


# ---------- walk mesh ----------

def make_walk():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GAME / "assets/proxy.glb"))
    objs = list(bpy.context.scene.objects)
    floor = next(o for o in objs if o.name.startswith("floor"))
    walls = [o for o in objs if o.name.startswith("wall_")]
    for o in objs:
        if o is not floor and o not in walls:
            bpy.data.objects.remove(o)
    # the floor as a thin slab, minus every wall footprint except the gate passage
    bpy.context.view_layer.objects.active = floor
    floor.select_set(True)
    sol = floor.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.1
    sol.offset = -1
    for w in walls:
        m = floor.modifiers.new(f"cut_{w.name}", "BOOLEAN")
        m.object = w
        m.operation = "DIFFERENCE"
        m.solver = "EXACT"
        w.hide_set(True)
    bpy.ops.object.convert(target="MESH")
    for w in walls:
        bpy.data.objects.remove(w)
    # keep only the upward faces at the top of the slab
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(floor.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.9 or f.calc_center_median().z < -0.01],
                     context="FACES")
    bm.to_mesh(floor.data)
    bm.free()
    floor.name = "courtyard_floor"

    def quad(name, pts):
        me = bpy.data.meshes.new(name)
        me.from_pydata(pts, [], [list(range(len(pts)))])
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        return ob

    def box_top(name, cx, cy, hx, hy, z, rot_deg=0.0, z_far=None, along=None):
        """Rectangle (optionally a ramp: z at -hx, z_far at +hx along local x) in plan coordinates."""
        c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
        pts = []
        for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
            zz = z if z_far is None else (z if lx < 0 else z_far)
            pts.append((cx + lx * c - ly * s, cy + lx * s + ly * c, zz))
        return quad(name, pts)

    # gate passage through the gatehouse and a stretch of road outside it
    box_top("gate_passage", -1.15, 5.0, 1.2, 2.05, 0.0, 90)
    box_top("road_outside", -1.15, 7.8, 1.5, 1.0, 0.0)
    # wall stair: climbs north along x = -9.8 from y = -4.2 to a landing at z = 6.0 by the NW tower
    box_top("wall_stair", -9.8, -0.97, 3.23, 0.6, 0.0, 90, z_far=6.0)
    box_top("wall_stair_landing", -9.8, 2.635, 0.365, 0.6, 6.0, 90)
    # gallows: deck 3.4 x 2.4 at z = 1.6 around (5.3, -1.25), rot -18; stair west of it to the ground
    gx, gy, gr = 5.3, -1.25, -18.0
    box_top("gallows_deck", gx, gy, 1.7, 1.2, 1.6, gr)
    c, s = math.cos(math.radians(gr)), math.sin(math.radians(gr))
    lx, ly = -1.7 - 0.875, -0.5
    box_top("gallows_stair", gx + lx * c - ly * s, gy + lx * s + ly * c, 0.875, 0.42, 0.0, gr, z_far=1.6)
    for o in bpy.context.scene.objects:
        o.select_set(True)
    path = OUT / "walk.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True)
    print("walk:", path)


def plan_to_godot(x, y, z):
    return [round(x, 3), round(z, 3), round(-y, 3)]


def main():
    scene18 = json.loads((GAME / "data/scene.json").read_text())
    hotspots = json.loads((GAME / "data/hotspots.json").read_text())
    plan = json.loads((ROOT / "scene/plan.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    cam = camera(scene18)
    proj = Proj(cam)
    groups, depth = make_layers(scene18, cam, proj)
    books = make_flipbooks(proj)
    make_crow()
    make_walk()

    perches = []
    for i, (x, y, z, rz) in enumerate(plan["crows"]["points"]):
        perches.append(dict(id=f"p{i:02d}", pos=plan_to_godot(x, y, z), yaw=rz))
    # merlon-ish spots on the west and north curtains (stand-in)
    for i, (x, y, z, rz) in enumerate([(-11.4, -8.0, 6.0, 90), (-11.4, -4.5, 6.0, 90), (-8.5, 4.6, 6.0, 180),
                                        (-4.0, 4.6, 6.0, 180), (1.5, 4.6, 6.0, 180), (12.3, -6.0, 6.0, -90)]):
        perches.append(dict(id=f"wall{i}", pos=plan_to_godot(x, y, z), yaw=rz))
    start = ["p01", "p10", "p06", "p04", "p07", "p14"]

    d = {k: scene18[k] for k in ("conversion", "ambient", "lights", "proxy_counts")}
    d.update({
        "_doc": "STAND-IN DATA written by scene/make_game_stub.py, in the shape of the round-19 contract. "
                "Not a render of the round-19 frame.",
        "camera": cam,
        "depth": dict(scene18["depth"], file="assets_stub/depth.f32", width=W, height=H,
                      min_m=float(depth.min()), max_m=float(depth.max())),
        "background": "assets_stub/layers/reference.png",
        "proxy": "assets/proxy.glb",
        "layers": {"color_space": "linear Rec.709, scene-referred, exposure already applied",
                   "view_transform": "AgX", "look": None,
                   "base": "assets_stub/layers/base.exr", "groups": groups,
                   "reference": "assets_stub/layers/reference.png"},
        "masks": {"puddle": "assets_stub/masks/puddle.png", "wet": "assets_stub/masks/wet.png",
                  "normal": "assets_stub/masks/normal.png"},
        "flipbooks": books,
        "crows": {"model": "assets_stub/crow.glb", "perches": perches, "start": start},
        "walk": {
            "mesh": "assets_stub/walk.glb",
            "links": [],
            "exits": [
                {"id": "gate_out", "pos": plan_to_godot(-1.15, 4.6, 0.0), "label": "Out to the road", "target": "road"},
                {"id": "cookhouse_door", "pos": plan_to_godot(-6.4, -2.2, 0.0), "label": "Cookhouse", "target": "cookhouse"},
                {"id": "guardroom_door", "pos": plan_to_godot(3.9, 2.45, 0.0), "label": "Guardroom", "target": "guardroom"},
                {"id": "nw_tower_door", "pos": plan_to_godot(-9.8, 2.85, 6.0), "label": "North-west tower", "target": "nw_tower"},
            ],
        },
    })
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "data/scene.json").write_text(json.dumps(d, indent=1))
    (OUT / "data/hotspots.json").write_text(json.dumps(hotspots, indent=1))
    (OUT / ".gdignore").write_text("")
    print("stub written to", OUT)


if __name__ == "__main__":
    main()
