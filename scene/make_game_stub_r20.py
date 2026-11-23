"""Stand-in data for the round-20 game runtime, in the shape of the round-20 export contract.

    /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 scene/make_game_stub_r20.py

STAND-IN DATA. It starts from the real round-19 export in game/data and game/assets and adds the
round-20 keys before the Blender export, the fire pass and the audio pass deliver them. Output
goes to game/assets_stub/r20/; game/config.json picks between it and the real data.

- views.wide: the main frame at half density in the middle of a 2560 x 1440 image; the border
  is the frame mirrored at its edges and darkened (no real geometry out there). Groups are
  zero in the border.
- views.tiles: five hotspots (gallows, well, cart, trough, fire basket). Each tile is the main
  frame's 1280 x 720 crop around the hotspot, upscaled 2x (bilinear). No new detail, only the
  file layout and the loading path.
- masks.ids: hotspot k where the frame's surface point lies inside hotspot k's click box
  (smallest box wins), above the floor.
- walk.glb: the round-19 walk mesh with surface materials guessed by position (gallows wood,
  stair stone, straw by the stable, mud in a band by the muck heap), plus wall-walk strips on
  the west curtain, the east chamfer and the east curtain at 6 m.
- walk.portals: the NW tower door at the stair landing to the NE tower door on the chamfer
  wall-walk (through the towers and the gatehouse).
- fire_basket_flame@2: the round-19 atlas upscaled 2x.
- sounds.json: footsteps cut from audio/sfx/stable-audio-3/norm/footsteps_t1.wav and filtered
  per surface, synthetic clicks and a synthetic bell, object sounds cut from the norm files.
"""

import json
import math
import struct
import wave
import zlib
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
OUT_REL = "assets_stub/r20"
OUT = GAME / OUT_REL
SFX = Path("/Users/jan/workspace/projects/game/audio/sfx/stable-audio-3/norm")
TILE_HOTSPOTS = ["gallows", "well", "cart", "trough", "fire_basket"]


# ---------- image io ----------

def read(path):
    buf = oiio.ImageBuf(str(GAME / path))
    return buf.get_pixels(oiio.FLOAT)


def write_exr(rel, a):
    p = GAME / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    a = np.ascontiguousarray(a[..., :3].astype(np.float32))
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, oiio.HALF)
    spec.attribute("compression", "zip")
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(), a)
    buf.write(str(p))


def write_png_grey(rel, a):
    """8-bit greyscale PNG from uint8 (h, w)."""
    p = GAME / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    a = np.ascontiguousarray(a.astype(np.uint8))
    h, w = a.shape
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    p.write_bytes(png)


def write_png_rgba(rel, a):
    p = GAME / rel
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(), np.ascontiguousarray(a.astype(np.uint8)))
    buf.write(str(p))


def upscale2(a):
    """Bilinear 2x upscale with pixel centres kept (h, w, c) or (h, w)."""
    def axis(x, ax):
        n = x.shape[ax]
        src = (np.arange(2 * n) + 0.5) / 2.0 - 0.5
        i0 = np.clip(np.floor(src).astype(int), 0, n - 1)
        i1 = np.clip(i0 + 1, 0, n - 1)
        f = np.clip(src - np.floor(src), 0, 1)
        shape = [1] * x.ndim
        shape[ax] = -1
        f = f.reshape(shape)
        return np.take(x, i0, axis=ax) * (1 - f) + np.take(x, i1, axis=ax) * f
    return axis(axis(a, 0), 1)


def nearest2(a):
    return np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)


def half(a):
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, *a.shape[2:]).mean(axis=(1, 3))


def pad_wide(small, mode, darken=1.0):
    """small is (H/2, W/2, ...): put it in the middle of an (H, W) image."""
    h, w = small.shape[:2]
    pw = [(h // 2, h - h // 2), (w // 2, w - w // 2)] + [(0, 0)] * (small.ndim - 2)
    if mode == "zero":
        return np.pad(small, pw)
    out = np.pad(small, pw, mode="symmetric")
    if darken != 1.0:
        mask = np.ones(out.shape[:2], np.float32) * darken
        mask[h // 2:h // 2 + h, w // 2:w // 2 + w] = 1.0
        out = out * (mask[..., None] if out.ndim == 3 else mask)
    return out


# ---------- camera ----------

def world_points(cam, depth):
    h, w = depth.shape
    ppm = cam["px_per_m"]
    o = np.array(cam["origin"])
    bx, by, bz = (np.array(cam[k]) for k in ("basis_x", "basis_y", "basis_z"))
    u = (np.arange(w) + 0.5 - w / 2) / ppm
    v = (h / 2 - (np.arange(h) + 0.5)) / ppm
    U, V = np.meshgrid(u, v)
    return o + U[..., None] * bx + V[..., None] * by - depth[..., None] * bz


def ids_from_volumes(pts, hotspots):
    ids = np.zeros(pts.shape[:2], np.uint8)
    best = np.full(pts.shape[:2], np.inf)
    for k, h in enumerate(hotspots, start=1):
        v = h["volume"]
        a = -float(v["yaw_rad"])
        d = pts - np.array(v["center"])
        x = d[..., 0] * math.cos(a) + d[..., 2] * math.sin(a)
        z = -d[..., 0] * math.sin(a) + d[..., 2] * math.cos(a)
        hs = np.array(v["size"]) * 0.5 + 0.1
        inside = (np.abs(x) <= hs[0]) & (np.abs(d[..., 1]) <= hs[1]) & (np.abs(z) <= hs[2]) & (pts[..., 1] >= 0.06)
        vol = v["size"][0] * v["size"][1] * v["size"][2]
        take = inside & (vol < best)
        ids[take] = k
        best[take] = vol
    return ids


# ---------- walk.glb ----------

def read_glb(path):
    f = path.read_bytes()
    jl = struct.unpack("<I", f[12:16])[0]
    j = json.loads(f[20:20 + jl])
    bin_start = 20 + jl + 8
    data = f[bin_start:]
    out = []

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        n = {"VEC3": 3, "SCALAR": 1}[a["type"]]
        return np.frombuffer(data, dt, a["count"] * n, off).reshape(-1, n) if n > 1 else np.frombuffer(data, dt, a["count"], off)

    for node in j["nodes"]:
        m = j["meshes"][node["mesh"]]
        for prim in m["primitives"]:
            pos = acc(prim["attributes"]["POSITION"]).astype(np.float64)
            idx = acc(prim["indices"]).astype(np.int64)
            out.append((node["name"], pos[idx].reshape(-1, 3, 3)))
    return out


def write_glb(path, surfaces):
    """surfaces: {material name: (n, 3, 3) triangles}. One mesh, one primitive per material."""
    bin_parts, views, accs, prims, mats = [], [], [], [], []
    off = 0
    for mi, (name, tris) in enumerate(surfaces.items()):
        pos = tris.reshape(-1, 3).astype(np.float32)
        e1 = tris[:, 1] - tris[:, 0]
        e2 = tris[:, 2] - tris[:, 0]
        n = np.cross(e1, e2)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        nrm = np.repeat(n, 3, axis=0).astype(np.float32)
        idx = np.arange(len(pos), dtype=np.uint32)
        for arr, target, typ, ctype in ((pos, 34962, "VEC3", 5126), (nrm, 34962, "VEC3", 5126), (idx, 34963, "SCALAR", 5125)):
            b = arr.tobytes()
            views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b), "target": target})
            a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": typ}
            if arr is pos:
                a["min"] = pos.min(axis=0).tolist()
                a["max"] = pos.max(axis=0).tolist()
            accs.append(a)
            bin_parts.append(b)
            off += len(b)
        prims.append({"attributes": {"POSITION": len(accs) - 3, "NORMAL": len(accs) - 2}, "indices": len(accs) - 1, "material": mi})
        mats.append({"name": name})
    j = {"asset": {"version": "2.0", "generator": "make_game_stub_r20.py (STAND-IN)"}, "scene": 0,
         "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "walk"}],
         "meshes": [{"name": "walk", "primitives": prims}], "materials": mats,
         "buffers": [{"byteLength": off}], "bufferViews": views, "accessors": accs}
    jb = json.dumps(j).encode()
    jb += b" " * (-len(jb) % 4)
    bb = b"".join(bin_parts)
    bb += b"\x00" * (-len(bb) % 4)
    glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(bb))
    glb += struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(bb), 0x004E4942) + bb
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(glb)


def strip(corners_xz, y, step=1.0):
    """Quad (4 xz corners, in order) at height y, split into a grid of about step metres."""
    a, b, c, d = (np.array([p[0], y, p[1]]) for p in corners_xz)
    nu = max(1, int(np.linalg.norm(b - a) / step))
    nv = max(1, int(np.linalg.norm(d - a) / step))
    tris = []
    for i in range(nu):
        for k in range(nv):
            def p(u, v):
                return a + (b - a) * u + (d - a) * v
            p00, p10 = p(i / nu, k / nv), p((i + 1) / nu, k / nv)
            p01, p11 = p(i / nu, (k + 1) / nv), p((i + 1) / nu, (k + 1) / nv)
            tris += [[p00, p01, p10], [p10, p01, p11]]
    t = np.array(tris)
    # face up (+Y): flip winding where the normal points down
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    down = n[:, 1] < 0
    t[down] = t[down][:, [0, 2, 1]]
    return t


def blender_box_strip(center, size, rot_deg, u_range, v_range, y):
    """A strip in a plan.json block's local axes, returned in Godot xz corners."""
    r = math.radians(rot_deg)
    cs, sn = math.cos(r), math.sin(r)
    pts = []
    for u, v in ((u_range[0], v_range[0]), (u_range[1], v_range[0]), (u_range[1], v_range[1]), (u_range[0], v_range[1])):
        bx = center[0] + u * cs - v * sn
        by = center[1] + u * sn + v * cs
        pts.append((bx, -by))
    return pts


def surface_of(c):
    x, y, z = c
    if y > 5.7:
        return "stone_walk"
    if 1.7 < x < 7.6 and -0.8 < z < 3.3 and y > 0.1:
        return "wood"
    if y > 0.1:
        return "stone_stair"
    if x > 5.6 and z > 3.8:
        return "straw"
    if 4.5 < x < 6.0 and 5.5 < z < 10.5:
        return "mud"
    return "cobble"


def make_walk(plan):
    surfaces = {}
    for _name, tris in read_glb(GAME / "assets/walk.glb"):
        for t in tris:
            s = surface_of(t.mean(axis=0))
            surfaces.setdefault(s, []).append(t)
    blocks = plan["blocks"]
    walks = []
    # west curtain: merlons on -x; inner part of the top as the walk
    wc = blocks["west_curtain"]
    walks.append(strip(blender_box_strip(wc["center"], wc["size"], 0, (-0.5, 1.15), (-7.9, 7.9), 6.0), 6.0))
    ec = blocks["east_chamfer"]
    walks.append(strip(blender_box_strip(ec["center"], ec["size"], ec["rot_z"], (-5.2, 5.3), (-0.95, 0.45), 6.0), 6.0))
    eu = blocks["east_curtain"]
    walks.append(strip(blender_box_strip(eu["center"], eu["size"], 0, (-0.95, 0.45), (-3.9, 3.9), 6.0), 6.0))
    for w in walks:
        surfaces.setdefault("stone_walk", []).extend(list(w))
    out = {k: np.array(v) for k, v in surfaces.items()}
    write_glb(OUT / "assets/walk.glb", out)
    print("walk.glb:", {k: len(v) for k, v in out.items()})
    # the chamfer walk point nearest the NE tower door
    door = np.array([5.70417, -1.9285])
    chamfer = np.array(walks[1]).reshape(-1, 3)
    d = np.linalg.norm(chamfer[:, [0, 2]] - door, axis=1)
    return chamfer[np.argmin(d)]


# ---------- audio ----------

SR = 44100


def read_wav(path):
    with wave.open(str(path)) as w:
        n = w.getnframes()
        a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0
        ch = w.getnchannels()
        assert w.getframerate() == SR
    return a.reshape(-1, ch)


def write_wav(rel, a):
    p = GAME / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if a.ndim == 1:
        a = a[:, None]
    a = np.clip(a, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(a.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    return rel


def fade(a, fin=0.004, fout=0.05):
    a = a.copy()
    ni, no = int(fin * SR), int(fout * SR)
    a[:ni] *= np.linspace(0, 1, ni)[:, None]
    a[-no:] *= np.linspace(1, 0, no)[:, None]
    return a


def onepole(a, cutoff, high=False):
    k = math.exp(-2 * math.pi * cutoff / SR)
    y = np.zeros_like(a)
    acc = np.zeros(a.shape[1])
    for i in range(len(a)):
        acc = (1 - k) * a[i] + k * acc
        y[i] = acc
    return a - y if high else y


def resample(a, ratio):
    n = int(len(a) / ratio)
    src = np.arange(n) * ratio
    return np.stack([np.interp(src, np.arange(len(a)), a[:, c]) for c in range(a.shape[1])], axis=1)


def normalize(a, peak_db=-3.0):
    return a / max(1e-6, np.abs(a).max()) * 10 ** (peak_db / 20)


def make_sounds(rng):
    snd = {"_doc": "STAND-IN from scene/make_game_stub_r20.py until the audio pass writes game/data/sounds.json"}
    steps_src = read_wav(SFX / "footsteps_t1.wav")
    mono = steps_src.mean(axis=1)
    env = np.convolve(np.abs(mono), np.ones(256) / 256, mode="same")
    onsets = []
    i = 0
    thr = env.max() * 0.25
    while i < len(env) and len(onsets) < 14:
        if env[i] > thr:
            onsets.append(i)
            i += int(0.33 * SR)
        else:
            i += 64
    cuts = [fade(steps_src[max(0, o - int(0.015 * SR)): o + int(0.32 * SR)]) for o in onsets]
    cuts = [c for c in cuts if len(c) > int(0.3 * SR)]
    print("footstep cuts:", len(cuts))
    recipes = {
        "cobble": lambda c: c,
        "stone_stair": lambda c: resample(c, 1.06),
        "stone_walk": lambda c: onepole(resample(c, 1.1), 900, high=True) * 1.4 + resample(c, 1.1) * 0.3,
        "wood": lambda c: onepole(resample(c, 0.8), 1800) * 1.6,
        "mud": lambda c: onepole(resample(c, 0.85), 700) * 1.8,
        "straw": lambda c: onepole(c, 2500, high=True) * 1.2 + rng.normal(0, 0.03, c.shape) * np.linspace(1, 0, len(c))[:, None] ** 3,
        "puddle": lambda c: c * 0.6 + onepole(rng.normal(0, 0.25, c.shape), 1500, high=True) * np.exp(-np.arange(len(c)) / (0.06 * SR))[:, None],
    }
    snd["footsteps"] = {}
    for surf, fn in recipes.items():
        files = []
        for k in range(6):
            c = cuts[(k * 2 + len(surf)) % len(cuts)]
            files.append(write_wav(f"{OUT_REL}/audio/steps/{surf}_{k + 1:02d}.wav", normalize(fn(c), -4.0)))
        snd["footsteps"][surf] = files
    snd["step_interval_s"] = 0.45

    t = np.arange(int(0.07 * SR)) / SR
    tick = np.sin(2 * math.pi * 1900 * t) * np.exp(-t / 0.012)
    t2 = np.arange(int(0.25 * SR)) / SR
    chime = (np.sin(2 * math.pi * 660 * t2) + 0.6 * np.sin(2 * math.pi * 990 * t2)) * np.exp(-t2 / 0.06)
    snd["click"] = {"walk": write_wav(f"{OUT_REL}/audio/ui/walk_click.wav", normalize(tick[:, None], -10)),
                    "interact": write_wav(f"{OUT_REL}/audio/ui/interact.wav", normalize(chime[:, None], -8))}

    def cut(name, start, dur, gain_db=-6.0):
        a = read_wav(SFX / f"{name}.wav")
        s = int(start * SR)
        return normalize(fade(a[s:s + int(dur * SR)], 0.02, 0.6), gain_db)

    tb = np.arange(int(4.0 * SR)) / SR
    partials = [(1.0, 1.0, 3.0), (2.0, 0.6, 2.0), (2.4, 0.5, 1.6), (3.0, 0.35, 1.2), (4.2, 0.25, 0.8), (5.4, 0.2, 0.6)]
    bell = sum(a * np.sin(2 * math.pi * 392 * f * tb) * np.exp(-tb / d) for f, a, d in partials)
    objects = {
        "gate": cut("gate_t1", 0.5, 3.0), "fire_basket": cut("brazier_t1", 1.0, 3.0),
        "bell": normalize(bell[:, None] * np.ones((1, 2)), -6), "well": cut("spout_t1", 0.5, 3.0),
        "cart": cut("gallows_t2", 2.0, 2.5), "cookhouse": cut("torch_t1", 1.0, 3.0),
        "forge": cut("forge_t1", 0.5, 3.0), "gallows": cut("gallows_t1", 1.0, 3.0),
        "stable": cut("stable_t1", 0.5, 3.0), "tool_rack": cut("gate_t2", 4.0, 1.5),
        "trough": cut("spout_t2", 0.5, 3.0), "guardroom": cut("gate_t2", 0.5, 2.0),
    }
    snd["hotspots"] = {k: [write_wav(f"{OUT_REL}/audio/objects/{k}_01.wav", v)] for k, v in objects.items()}
    snd["portals"] = {"door_heavy": {
        "open": write_wav(f"{OUT_REL}/audio/doors/door_heavy_open.wav", cut("gate_t1", 0.0, 1.6, -4)),
        "close": write_wav(f"{OUT_REL}/audio/doors/door_heavy_close.wav", cut("gate_t2", 0.0, 1.4, -4))}}
    snd["levels_db"] = {"rain_bed": -20, "fire": -6, "footsteps": -12, "click": -10, "hotspots": -8, "doors": -6}
    return snd


# ---------- main ----------

def main():
    rng = np.random.default_rng(20)
    scene = json.loads((GAME / "data/scene.json").read_text())
    hotspots = json.loads((GAME / "data/hotspots.json").read_text())
    plan = json.loads((ROOT / "scene/plan.json").read_text())
    cam = scene["camera"]
    W, H = cam["resolution"]
    depth = np.fromfile(GAME / scene["depth"]["file"], np.float32).reshape(H, W)
    pts = world_points(cam, depth)
    ids = ids_from_volumes(pts, hotspots)
    write_png_grey(f"{OUT_REL}/masks/ids.png", ids)
    print("ids: share per hotspot", {h["id"]: round(float((ids == k).mean()) * 100, 2) for k, h in enumerate(hotspots, 1)})

    layers = scene["layers"]
    base = read(layers["base"])
    groups = {g["id"]: read(g["image"]) for g in layers["groups"]}

    # wide view
    wide = {"_doc": "STAND-IN: main frame at half density, mirrored and darkened in the border",
            "camera": dict(cam, ortho_width_m=cam["ortho_width_m"] * 2, ortho_height_m=cam["ortho_height_m"] * 2,
                           px_per_m=cam["px_per_m"] / 2),
            "base": f"{OUT_REL}/wide/base.exr", "groups": [], "depth": f"{OUT_REL}/wide/depth.f32",
            "ids": f"{OUT_REL}/wide/ids.png"}
    write_exr(wide["base"], pad_wide(half(base), "symmetric", 0.55))
    for gid, img in groups.items():
        rel = f"{OUT_REL}/wide/lg_{gid}.exr"
        write_exr(rel, pad_wide(half(img), "zero"))
        wide["groups"].append({"id": gid, "image": rel})
    pad_wide(half(depth), "symmetric").astype(np.float32).tofile(GAME / wide["depth"])
    write_png_grey(wide["ids"], pad_wide(ids[::2, ::2], "zero"))

    masks = {k: oiio.ImageBuf(str(GAME / v)).get_pixels(oiio.UINT8)[..., 0]
             for k, v in scene["masks"].items() if k in ("puddle", "wet")}

    tiles = []
    by_id = {h["id"]: h for h in hotspots}
    for hid in TILE_HOTSPOTS:
        h = by_id[hid]
        # centred on the click box's centre as the frame shows it
        rel = np.array(h["volume"]["center"]) - np.array(cam["origin"])
        cx = rel @ np.array(cam["basis_x"]) * cam["px_per_m"] + W / 2
        cy = H / 2 - rel @ np.array(cam["basis_y"]) * cam["px_per_m"]
        x0 = int(np.clip(round(cx - 640), 0, W - 1280))
        y0 = int(np.clip(round(cy - 360), 0, H - 720))
        sl = (slice(y0, y0 + 720), slice(x0, x0 + 1280))
        d = f"{OUT_REL}/tiles/{hid}"
        t = {"id": hid, "hotspot": hid, "rect": [x0, y0, 1280, 720], "scale": 2,
             "_doc": "STAND-IN: main-frame crop upscaled 2x",
             "base": f"{d}/base.exr", "groups": [], "depth": f"{d}/depth.f32", "ids": f"{d}/ids.png",
             "masks": {"puddle": f"{d}/puddle.png", "wet": f"{d}/wet.png"}}
        write_exr(t["base"], upscale2(base[sl]))
        for gid, img in groups.items():
            crop = img[sl]
            if crop.mean() < 0.003 * base[sl].mean():
                continue
            rel = f"{d}/lg_{gid}.exr"
            write_exr(rel, upscale2(crop))
            t["groups"].append({"id": gid, "image": rel})
        nearest2(depth[sl]).astype(np.float32).tofile(GAME / t["depth"])
        write_png_grey(t["ids"], nearest2(ids[sl]))
        for k, m in masks.items():
            write_png_grey(t["masks"][k], np.clip(upscale2(m[sl].astype(np.float32)), 0, 255))
        tiles.append(t)
        print("tile", hid, t["rect"], "groups", [g["id"] for g in t["groups"]])

    # @2 flipbook
    fbs = list(scene["flipbooks"])
    for fb in scene["flipbooks"]:
        if fb["id"] == "fire_basket_flame":
            a = oiio.ImageBuf(str(GAME / fb["atlas"])).get_pixels(oiio.FLOAT)
            rel = f"{OUT_REL}/flipbooks/fire_basket_flame@2.png"
            (GAME / rel).parent.mkdir(parents=True, exist_ok=True)
            write_png_rgba(rel, np.clip(upscale2(a) * 255 + 0.5, 0, 255))
            fbs.append(dict(fb, id="fire_basket_flame@2", atlas=rel, cell=[fb["cell"][0] * 2, fb["cell"][1] * 2],
                            _doc="STAND-IN: the 1x atlas upscaled 2x"))

    b = make_walk(plan)
    print("NE tower door, nearest chamfer walk point:", b.round(2).tolist())
    walk = dict(scene["walk"], mesh=f"{OUT_REL}/assets/walk.glb")
    walk["portals"] = [{"id": "nw_tower", "a": [-11.1, 6.0, -2.75], "b": [round(float(b[0]), 2), 6.0, round(float(b[2]), 2)],
                        "label": "North-west tower", "seconds": 4.0, "sound": "door_heavy",
                        "_doc": "STAND-IN: through the NW tower and the gatehouse to the NE tower door"}]
    walk["exits"] = [e for e in walk["exits"] if e["id"] != "nw_tower_door"]

    out = dict(scene)
    out["_doc"] = "STAND-IN round-20 data (scene/make_game_stub_r20.py): round-19 export plus views, ids, surfaces, portals. " + scene["_doc"]
    out["views"] = {"wide": wide, "tiles": tiles}
    out["masks"] = dict(scene["masks"], ids=f"{OUT_REL}/masks/ids.png")
    out["flipbooks"] = fbs
    out["walk"] = walk
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "data/scene.json").write_text(json.dumps(out, indent=1))
    (OUT / "data/hotspots.json").write_text(json.dumps(hotspots, indent=1))
    (OUT / "data/sounds.json").write_text(json.dumps(make_sounds(rng), indent=1))
    (OUT / ".gdignore").write_text("")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
