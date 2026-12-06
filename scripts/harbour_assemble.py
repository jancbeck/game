#!/usr/bin/env python3
"""Assembles the painted harbour as a game location.

    .venv/bin/python scripts/harbour_assemble.py

Reads the blockout's export (build/harbour, written by concept-art/harbour/blockout/blockout.py
--export), the plates in concept-art/harbour/v8 (one unlit picture per time of day, all with the
detail of the base painting v7/base.png; scripts/relight_plates.py; twice the size in v8/up2) and
the maps gpt-image drew of the painting (PARTS; see scripts/painted_masks.py). The skill
.claude/skills/painted-location has the whole chain.
Writes game/locations/harbour:

  assets/plates/<time>.hdrh   a painting as scene-linear light (the view transform run backwards)
  assets/layers/<lamp>.hdrh   a lamp's light: the light rendered on the blockout times the paint's colour
  assets/depth.f32, assets/masks/ids.png, assets/masks/water.png (distance to the shore), assets/motion (frames of what moves), assets/{walk,proxy}.glb
  data/scene.json, data/hotspots.json

A .hdrh file is two little-endian uint32 (width, height) followed by half-float RGB, top row first.
"""

import json
import subprocess
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, binary_dilation, binary_erosion, distance_transform_edt, gaussian_filter, label

sys.path.insert(0, str(Path(__file__).resolve().parent))
import painted_masks  # noqa: E402
from paint_plate import inverse_lut, load_lut  # noqa: E402
import painted_depth  # noqa: E402
import relight_plates  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
SRC = ROOT / "build" / "harbour"
ART = ROOT / "concept-art" / "harbour" / "v8"      # one painting per time of day, 2560 x 2880 (scripts/relight_plates.py)
BASE = ROOT / "concept-art" / "harbour" / "v7" / "base.png"     # the overcast painting they all take their detail from
FINE = ART / "up2"                                 # the same paintings at twice the size, where they exist
# mask, object map and id map drawn by gpt-image from the painting, one set per 1440-row part, top first; each id map
# has its own colours, in the blockout's hotspot order (see the prompts beside the maps)
PARTS = [
    {"mask": "v6/mask.png", "seg": "v8/seg/north.png", "ids": "v6/ids.png",
     "colours": [(255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 255, 255), (255, 0, 255), (255, 128, 0), (128, 0, 255), (0, 0, 255),
                 (255, 255, 255), (0, 128, 0), (128, 128, 128), (255, 128, 192)]},
    {"mask": "v7/mask_south.png", "seg": "v8/seg/south.png", "ids": "v7/ids_south.png",
     "colours": [(255, 0, 0), (0, 255, 0), (0, 255, 255), (255, 255, 0), (255, 0, 255)]},
]
PART_H = 1440
# painted things that move: frames of a video model's clip, cut by scripts/painted_motion.py into build/harbour/motion/<id>
MOTION = ["tree", "washing", "banner", "fountain", "water"]   # build/harbour/motion/<id> (scripts/painted_motion.py)
# what hangs over the ground on a rope the blockout does not have (picture px, see painted_masks.paint_depth)
HANGING = [{"rope": [[1036, 2622], [1296, 2706]], "height_m": 4.8, "drop_px": 110}]
DEPTH_EDGE_PX = 1.5      # median px the depth's edges may lie from the painting's (the boards of the object map: 3.0)
MOTION_PAD = 16
PUDDLE_WIND = 0.7            # how strongly wind ripples the painted puddles (0 = still)
MOTION_CALM = 3.0             # mean change between frames (of 255) a calm object may have: the tree that shook measured 4.2, the accepted washing 2.5
MOTION_LIVELY = {"water", "fountain"}
MOTION_UNCOVERED_PX = 200     # px of a painted object a clip may leave showing
SCREEN = (2560, 1440)                              # what the screen shows of the picture at zoom 1
OUT = GAME / "locations" / "harbour"
REL = "locations/harbour/"

# hour of the day each painting shows, and the live light that goes with it: `ambient` and `sun`
# light the figures (`sun_from` is where the painted shadows come from, in the game's axes; `shadow` how
# dark the painting's cast shadows are, 0..1, for the figures' own), `glint` is the colour of a spark on the water, `smoke` tints the smoke
TIMES = [
    {"id": "morning", "file": "1_morning.png", "hour": 7.0,
     "ambient": [0.62, 0.60, 0.62], "ambient_energy": 3.6, "sun": [1.0, 0.80, 0.62], "sun_energy": 1.6, "sun_from": [-0.3, 0.6, -1.0], "shadow": 0.3,
     "glint": [0.9, 0.75, 0.6], "smoke": [0.75, 0.68, 0.64]},
    {"id": "noon", "file": "2_noon.png", "hour": 12.5,
     "ambient": [0.60, 0.64, 0.72], "ambient_energy": 5.0, "sun": [1.0, 0.96, 0.88], "sun_energy": 2.6, "sun_from": [-0.48, 1.73, -0.88], "shadow": 1.0,
     "glint": [1.2, 1.15, 1.05], "smoke": [0.9, 0.9, 0.9]},
    {"id": "evening", "file": "3_evening.png", "hour": 18.5,
     "ambient": [0.60, 0.50, 0.52], "ambient_energy": 3.0, "sun": [1.0, 0.62, 0.36], "sun_energy": 1.8, "sun_from": [-0.707, 0.55, -0.707], "shadow": 1.0,
     "glint": [1.2, 0.65, 0.3], "smoke": [0.7, 0.52, 0.45]},
    {"id": "night", "file": "4_night.png", "hour": 21.5,
     "ambient": [0.30, 0.38, 0.60], "ambient_energy": 3.4, "sun": [0.62, 0.74, 1.0], "sun_energy": 0.35, "sun_from": [-0.6, 0.9, -0.5], "shadow": 0.35,
     "glint": [0.05, 0.07, 0.10], "smoke": [0.38, 0.40, 0.48]},
]
LAMPS_ON_H, LAMPS_OFF_H = 19.3, 5.6
# hours after LAMPS_ON_H at which each lamp is lit: the beacon first, then the lamplighter's round
LIT_AFTER_H = {"beacon": 0.0, "tavern_door": 0.25, "tavern_awning": 0.33, "tavern_awning_2": 0.4, "forge": 0.5, "fish_stall": 0.6,
               "shop": 0.72, "hall_arcade": 0.85, "hall_door": 0.95, "chapel_door": 1.1, "house_west": 1.22}
FIGURE_SCALE = 1.8
LAMPS_LIT = ROOT / "concept-art" / "harbour" / "v9" / "lamps_raw.png"   # the night painted with every lamp lit (v9/prompts/lamps.txt)
LAMP_GAIN = 1.0
LAMP_REACH_BLUR_PX, LAMP_REACH_MIN = 50.0, 0.0015   # a lamp's light ends where the blockout's render of it falls under this share of its peak
LIGHT_GAIN = 0.7          # the blockout's lamp light on a 0.8 grey surface -> scene-linear light on paint
LIGHT_BLUR_PX = 1.5
GLOW = {"lantern": (9.0, 5.0), "fire": (14.0, 9.0)}     # a lamp's own glow: peak (scene-linear), radius px
LAMP_COLOUR = {"lantern": [1.0, 0.56, 0.22], "fire": [1.0, 0.45, 0.14]}
LAMP_WATTS = {"lantern": 70.0, "fire": 320.0}
SMOKE_PX_PER_M = 73.14     # the density the shared smoke and flame atlases were rendered at
WALK_ORIGIN, WALK_CELL = (-40.0, -50.0), 0.25    # the blockout's walk map: its corner (m) and cell size
SHORE_PX = 40.0
CHIMNEY_PX = (2367, 380)   # the painted chimney mouth and the top of the beacon's fire basket
BEACON_PX = (757, 64)
KIND_GAIN = {"lantern": 1.0, "fire": 10.0}
FORGE_COALS, FORGE_CHIMNEY = (15.75, -17.15, 1.05), (15.75, -16.6, 5.2)     # blockout points (m)

TEXTS = {
    "well": "The quarter's well. The rope has worn a groove in the stone lip, and the water tastes of the harbour in summer.",
    "crane": "A hand crane, one man on the windlass and one to curse him. The jib creaks even when nothing hangs from it.",
    "trough": "A stone trough for the carters' mules. Something green lives at the bottom and nobody has asked it to leave.",
    "ship_west": "A coaster out of the Propontis, low in the water with amphorae. Her master sleeps aboard; the cargo is worth more than his word.",
    "ship_east": "A round-bellied trader, yard lowered and lashed. She has been tied up long enough for weed to find her waterline.",
    "fish_stall": "The morning's catch on wet boards: mackerel, bonito, a tub of something with too many arms. By evening the price is whatever you say.",
    "market": "Two stalls under patched cloth. Onions, chickpeas, a crock of olives, and a scale that favours the house.",
    "tavern": "The harbour's tavern. Wine cut with resin, a pot that has not been empty since the last emperor, and benches under an awning that has seen better reigns.",
    "hall": "The harbour hall. Customs men upstairs, their strongroom behind the arcade, and a stair that every captain climbs with his purse in his hand.",
    "beacon": "The mole's beacon: an iron basket on a stone pier. Lit at dusk for the boats still out, and paid for by a toll on the ones that come in.",
    "cart": "A two-wheeled cart, loaded and left. The mule has been led off to the trough; the carter, by the look of it, to the tavern.",
    "nets": "Nets hung to dry on their racks, tarred and mended more often than the roofs here.",
    "chapel": "A chapel no bigger than a baker's oven, older than the square around it. The harbour's dead are named here before the sea is asked to give them back.",
    "smithy": "The smith's shed. Hooks, hinges, mule shoes and, for the right captain, an anchor fluke welded at night with no questions.",
    "fountain": "The quarter's fountain, fed by a pipe from the old cistern. The water comes when it pleases and the women queue for it either way.",
    "tree": "A plane tree with a bench around its foot. The old men who sit here have settled every question of the empire and none of their own debts.",
    "shop": "The chandler's shop: rope, pitch, lamp oil, sailcloth by the cubit. He gives credit to ships and none to sailors.",
}


def gd(p):
    """A Blender point or direction in Godot axes."""
    return [round(float(p[0]), 4), round(float(p[2]), 4), round(float(-p[1]), 4)]


def write_hdrh(path, rgb):
    h, w, _ = rgb.shape
    with open(path, "wb") as f:
        f.write(np.array([w, h], "<u4").tobytes())
        f.write(np.clip(rgb, -60000.0, 60000.0).astype("<f2").tobytes())


def linear_of(png, lut, meta, size):
    im = Image.open(png).convert("RGB")
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    a = np.asarray(im)
    colours, inverse = np.unique(a.reshape(-1, 3), axis=0, return_inverse=True)
    return inverse_lut(lut, meta, colours / 255.0)[inverse.ravel()].reshape(a.shape)


def painted_lamps(lamps, lut, meta, size):
    """Scene-linear light of each lamp on the painting, from gpt-image's painting of the night with the lamps lit.

    The lit painting's light is put on the night plate's own detail (relight_plates), and the night plate is taken
    off: what remains is the lamps' light, on the painted shapes. The blockout's render of each lamp only says
    which lamp a pixel's light belongs to and how far a lamp reaches; its own shapes never reach the picture."""
    night = relight_plates.load(ART / "4_night.png", size)
    lit = relight_plates.apply(night, relight_plates.ratio(night, relight_plates.load(LAMPS_LIT, size)))

    def linear(rgb):
        a = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
        colours, inverse = np.unique(a.reshape(-1, 3), axis=0, return_inverse=True)
        return inverse_lut(lut, meta, colours / 255.0)[inverse.ravel()].reshape(a.shape).astype(np.float32)

    light = linear(lit) - linear(night)       # warm light on a blue night also takes blue away, so a channel may be negative
    reach = {}
    for lamp in lamps:
        b = gaussian_filter(np.load(SRC / f"light_{lamp['id']}.npy").astype(np.float32).sum(2), LAMP_REACH_BLUR_PX)
        reach[lamp["id"]] = b / max(float(b.max()), 1e-6)
    total = sum(reach.values())
    gate = np.clip((np.max(list(reach.values()), axis=0) - LAMP_REACH_MIN) / LAMP_REACH_MIN, 0.0, 1.0)
    return {i: light * (r / np.maximum(total, 1e-6) * gate)[:, :, None] * LAMP_GAIN for i, r in reach.items()}


def motion_metas():
    src = SRC / "motion"
    return [json.loads((src / oid / "meta.json").read_text()) for oid in MOTION if (src / oid / "meta.json").exists()]


def silhouette_depth(depth, frame):
    """A moving object's depth on every pixel it covers in any frame (sil.png), taken from its nearest pixel that
    stands up. depth and frame are at twice the picture's size."""
    for m in motion_metas():
        if m["id"] == "water":
            continue
        x, y, ww, hh = (2 * v for v in m["rect"])
        sil = np.asarray(Image.open(SRC / "motion" / m["id"] / "sil.png").resize((ww, hh), Image.NEAREST)) > 0
        sub = depth[y:y + hh, x:x + ww]
        up = (frame.ground[y:y + hh, x:x + ww] - sub) * frame.back[2] > painted_depth.GROUND_M
        have, need = sil & up, sil & ~up
        if have.any() and need.any():
            iy, ix = distance_transform_edt(~have, return_distances=False, return_indices=True)
            sub[need] = sub[iy[need], ix[need]]
            print(f"depth: {m['id']} covers {int(need.sum())} px beyond its painted outline while it moves")


def write_motion():
    """The motion layer: every moving object's frames packed into one atlas per frame, and the atlas of
    their reference light at 1/4 size. Returns layers.motion for scene.json, or None."""
    src = SRC / "motion"
    metas = motion_metas()
    if not metas:
        return None
    n, fps = metas[0]["frames"], metas[0]["fps"]
    if any(m["frames"] != n or m["fps"] != fps for m in metas):
        raise SystemExit("motion: all objects need the same frame count and rate")
    bad = [m["id"] for m in metas if m.get("painted_object_uncovered_px", 0) > MOTION_UNCOVERED_PX]
    if bad:
        raise SystemExit(f"motion: the painted object still shows under the clip's: {bad}")
    wild = [f"{m['id']} ({m['motion']})" for m in metas if m["id"] not in MOTION_LIVELY and m.get("motion", 0) > MOTION_CALM]
    if wild:
        raise SystemExit(f"motion: too much movement for a calm day, ask the video model for less: {wild}")
    # shelves: the widest object sets the atlas width, the others fill rows under it
    order = sorted(metas, key=lambda m: -m["size"][1])
    aw = max(m["size"][0] for m in metas)
    x = y = shelf = 0
    at = {}
    for m in order:
        fw, fh = m["size"]
        if x and x + fw > aw:
            x, y, shelf = 0, y + shelf + MOTION_PAD, 0
        at[m["id"]] = [x, y, fw, fh]
        x, shelf = x + fw + MOTION_PAD, max(shelf, fh)
    ah = y + shelf
    aw, ah = -(-aw // 4) * 4, -(-ah // 4) * 4
    objects = [{"id": m["id"], "rect": m["rect"], "atlas": at[m["id"]]} for m in metas]
    out = OUT / "assets" / "motion"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for i in range(n):
        sheet = Image.new("RGBA", (aw, ah))
        for o in objects:
            sheet.paste(Image.open(src / o["id"] / f"f_{i:03d}.png"), tuple(o["atlas"][:2]))
        sheet.save(out / f"f_{i:03d}.png")
    ref = Image.new("RGB", (aw // 4, ah // 4))
    for o in objects:
        ref.paste(Image.open(src / o["id"] / "ref.png"), (o["atlas"][0] // 4, o["atlas"][1] // 4))
    ref.save(out / "ref.png")
    print(f"motion: {', '.join(o['id'] for o in objects)}: {n} frames of {aw} x {ah} px")
    return {"_doc": "Painted things that move, as frames of a generated clip. frames: one RGBA atlas per frame, colour = sqrt(light / max), "
                    "alpha = where the frame replaces the painting. ref: the light of the frames' own painting at 1/4 size, same coding; the game "
                    "multiplies a frame by the hour's light over ref. Per object: rect in picture px, atlas rect in atlas px.",
            "frames": f"{REL}assets/motion/f_%03d.png", "count": n, "fps": fps, "max": metas[0]["max"], "size": [aw, ah],
            "ref": f"{REL}assets/motion/ref.png", "objects": objects}


PLATE_OFF_SHARE = 0.1      # share of the large plate's blocks that may lie 2 px or more from the small plate's


def lies_on(small, big):
    """Stop when the large painting does not lie on the small one. Depth, masks, lamps and the moving objects
    are all made at the small size; where the large plate is off, the game shows their edges beside the paint's."""
    from upscale_painting import offsets
    off = offsets(Image.open(small), Image.open(big))
    share = float((off > 1).mean())
    print(f"plate {Path(big).stem}: {share * 100:.1f} % of {len(off)} blocks lie 2 px or more off the small plate")
    if share > PLATE_OFF_SHARE:
        raise SystemExit(f"plates: {big} does not lie on {small}; rebuild it (scripts/upscale_painting.py, scripts/relight_plates.py --fine)")


def main():
    ex = json.loads((SRC / "export.json").read_text())
    w, h = ex["resolution"]
    cam = ex["camera"]
    loc, right, up, back = (np.array(cam[k]) for k in ("location", "right", "up", "back"))
    width_m = cam["ortho_scale"] * w / max(w, h)      # Blender's ortho_scale spans the longer side
    px_per_m = w / width_m
    for sub in ("assets/plates", "assets/layers", "assets/masks", "data"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    (OUT / "assets" / ".gdignore").write_text("")

    def project(p):
        d = np.array(p, float) - loc
        return (d @ right * px_per_m + w / 2, h / 2 - d @ up * px_per_m, -(d @ back))

    layers = {"view_transform": "AgX", "look": "AgX - Punchy", "exposure_applied_ev": 0.0,
              "color_space": "linear Rec.709, scene-referred",
              "post": {"focus": {"strength": 0.75, "radius": 0.32, "soft": 0.3}, "bloom": 0.5, "bloom_threshold": 4.0, "bloom_size": 0.6, "saturation": 1.0, "vignette": 0.0,
                       "grade": {"lift": [1, 1, 1], "gamma": [1, 1, 1], "gain": [1, 1, 1]}}}
    lut, meta = load_lut(layers, GAME / "luts")

    plates = []
    for t in TIMES:
        fine = FINE / t["file"]
        if fine.exists():
            lies_on(ART / t["file"], fine)
        lin = linear_of(fine, lut, meta, (w * 2, h * 2)) if fine.exists() else linear_of(ART / t["file"], lut, meta, (w, h))
        write_hdrh(OUT / "assets" / "plates" / f"{t['id']}.hdrh", lin)
        sun_from = np.array(t["sun_from"], float)
        plates.append({"id": t["id"], "hour": t["hour"], "image": f"{REL}assets/plates/{t['id']}.hdrh",
                       "ambient": t["ambient"], "ambient_energy": t["ambient_energy"], "sun": t["sun"], "sun_energy": t["sun_energy"],
                       "sun_from": [round(float(v), 4) for v in sun_from / np.linalg.norm(sun_from)],
                       "shadow": t["shadow"], "glint": t["glint"], "smoke": t["smoke"]})
        print(f"plate {t['id']}: mean {lin.mean():.3f}, 99th percentile {np.percentile(lin, 99):.2f}")

    # the colour of the paint, from the picture without sun: its light is even, so it stands in for albedo
    base = linear_of(BASE, lut, meta, (w, h))
    albedo = np.clip(base / (np.percentile(base.max(2), 97) / 0.75), 0.015, 0.9)
    depth = np.fromfile(SRC / "depth.f32", "<f4").reshape(h, w)
    yy, xx = np.mgrid[0:h, 0:w]
    groups, lights = [], []
    painted = painted_lamps(ex["lamps"], lut, meta, (w, h))
    for lamp in ex["lamps"]:
        img = painted[lamp["id"]]
        x, y, d = project(lamp["position"])
        if lamp["id"] == "beacon":
            x, y = BEACON_PX
        seen = 0 <= x < w and 0 <= y < h and d <= depth[int(y), int(x)] + 0.5
        write_hdrh(OUT / "assets" / "layers" / f"{lamp['id']}.hdrh", img)
        groups.append({"id": lamp["id"], "image": f"{REL}assets/layers/{lamp['id']}.hdrh",
                       "curve": "fire" if lamp["kind"] == "fire" else "lamp", "anchor": gd(lamp["position"]),
                       "lit_after_h": LIT_AFTER_H[lamp["id"]]})
        lights.append({"name": f"light_{lamp['id']}", "position": gd(lamp["position"]), "color": LAMP_COLOUR[lamp["kind"]],
                       "watts": LAMP_WATTS[lamp["kind"]], "reach_m": 14.0 if lamp["kind"] == "fire" else 9.0, "radius_m": 0.2,
                       "inside_wall": False, "group": lamp["id"]})
        print(f"lamp {lamp['id']}: at px ({x:.0f}, {y:.0f}) {'seen' if seen else 'hidden'}, light 99.9th percentile {np.percentile(img, 99.9):.2f}")

    # click areas, occlusion, water and obstacles follow the paint (scripts/painted_masks.py)
    frame = painted_masks.Frame(cam, w, h, ex["water_z"])
    art = ART.parent
    halves = [painted_masks.read_mask(art / p["mask"], (w, PART_H)) for p in PARTS]
    white, blue = (np.vstack([hv[i] for hv in halves]) for i in (0, 1))
    depth_geo = depth
    white[PART_H:] = painted_masks.drop_streaks(white, frame.height(depth_geo) > painted_masks.GEO_OBJECT_M)[PART_H:]
    seg = painted_masks.read_segments([art / p["seg"] for p in PARTS], (w, PART_H))
    depth, lean, structures, hung = painted_masks.paint_depth(frame, depth_geo, seg, blue, HANGING)
    np.save(SRC / "segments.npy", seg)
    (SRC / "hanging.json").write_text(json.dumps(hung))
    if len(hung) < len(HANGING):
        raise SystemExit("assemble: a rope in HANGING has no painted object under it")
    # the depth itself is read from the painting (scripts/painted_depth.py); the boards above serve only what hangs on a rope
    twice = lambda m: np.repeat(np.repeat(m, 2, 0), 2, 1)
    frame2 = painted_masks.Frame(cam, w * 2, h * 2, ex["water_z"])
    fine = painted_depth.build(FINE / "2_noon.png", depth_geo, frame2, SRC / "depth_model")
    off = painted_depth.edge_check(FINE / "2_noon.png", fine)
    print(f"depth: its edges lie a median {np.median(off):.1f} px from the painting's, {(off > 1.5).mean() * 100:.0f} % more than 1.5 px")
    if np.median(off) > DEPTH_EDGE_PX:
        raise SystemExit("depth: its edges do not follow the painting")
    stands = painted_depth.crisp(fine[::2, ::2])                      # for the walk map: without the moving outlines and the ropes' boards
    on_rope = twice(np.isin(seg, hung))
    fine[on_rope] = twice(depth)[on_rope]
    silhouette_depth(fine, frame2)
    fine.astype("<f4").tofile(OUT / "assets" / "depth.f32")
    depth = fine[::2, ::2].copy()
    things = (np.abs(frame.height(stands)) > painted_depth.GROUND_M) & ~blue     # all that is not the ground's plane: also a quay wall's face
    shutil.copy(SRC / "proxy.glb", OUT / "assets" / "proxy.glb")
    ids, first = [], 0
    for i, p in enumerate(PARTS):
        part = painted_masks.paint_ids(art / p["ids"], (w, PART_H), white[i * PART_H:(i + 1) * PART_H], p["colours"])
        ids.append(np.where(part > 0, part + first, 0).astype(np.uint8))
        first += len(p["colours"])
    ids = np.vstack(ids)
    Image.fromarray(ids).save(OUT / "assets" / "masks" / "ids.png")
    # water moves only where blockout and paint both have water; ropes and rigging over it are warm or light
    # against it in the paint, and they stay still even where the mask missed them
    solid = np.zeros_like(blue)
    for name in (BASE, ART / "2_noon.png"):
        a = np.asarray(Image.open(name).convert("RGB").resize((w, h), Image.LANCZOS), np.float32) / 255.0
        solid |= gaussian_filter(a[:, :, 0] - np.maximum(a[:, :, 1], a[:, :, 2]), 0.6) > -0.01
        lum = a.mean(2)
        solid |= lum - gaussian_filter(lum, 6.0) > 0.10
    solid = binary_closing(binary_dilation(solid, iterations=3), iterations=4)
    shore = painted_masks.shore_distance(blue & (np.load(SRC / "water.npy") > 0) & ~solid, SHORE_PX)
    Image.fromarray((gaussian_filter(shore, 2.0) * 255).astype(np.uint8)).save(OUT / "assets" / "masks" / "water.png")
    # puddles: blue in the object maps, outside the harbour's water and the moving objects (the fountain's basin)
    rgb = np.vstack([np.asarray(Image.open(art / p["seg"]).convert("RGB").resize((w, PART_H), Image.LANCZOS), np.int16) for p in PARTS])
    puddle = (rgb[:, :, 2] > rgb[:, :, 0] + 40) & (rgb[:, :, 2] > rgb[:, :, 1] + 40) & (rgb[:, :, 0] < 150) & (rgb[:, :, 1] < 150)
    puddle &= ~binary_dilation(blue & (np.load(SRC / "water.npy") > 0), iterations=6) & (seg == 0)
    for m in motion_metas():
        x, y, ww, hh = m["rect"]
        puddle[y:y + hh, x:x + ww] &= np.asarray(Image.open(SRC / "motion" / m["id"] / "f_000.png").resize((ww, hh)))[:, :, 3] == 0
    Image.fromarray((gaussian_filter(puddle.astype(np.float32), 1.5) * 255).astype(np.uint8)).save(OUT / "assets" / "masks" / "puddle.png")
    print(f"puddles: {puddle.mean() * 100:.1f} % of the picture")
    free_geo = np.load(SRC / "walk_free.npy")
    kind = np.load(SRC / "walk_kind.npy")
    free = painted_masks.paint_walk(frame, stands, things, blue, free_geo, kind, WALK_ORIGIN, WALK_CELL,
                                   steady=painted_depth.steady(stands))
    free, taken = painted_masks.keep_showable(frame, depth, frame.height(depth) > painted_depth.GROUND_M, free, WALK_ORIGIN, WALK_CELL, FIGURE_SCALE)
    print(f"walk: {taken} cells taken out, the picture cannot show a figure there")
    painted_masks.write_walk_glb(OUT / "assets" / "walk.glb", free, kind, WALK_ORIGIN, WALK_CELL)
    print(f"depth: {np.mean(np.abs(depth - depth_geo) > 0.3) * 100:.1f} % of the frame moved from the blockout's; "
          f"hotspot pixels: {(ids > 0).mean() * 100:.1f} %; walk cells: {free_geo.sum()} in the blockout, {free.sum()} from the paint")

    k = px_per_m / SMOKE_PX_PER_M

    def book(id_, atlas, cols, rows, frames, fps, cell, emit, at, scale, group, day, opacity=1.0, size=1.0, depth_m=None):
        """A shared atlas placed so that the point `emit` of its cell (px) lies on frame pixel `at`.

        It is drawn in front of what the picture shows at `at`, or at `depth_m` (then things in front of it hide it).
        """
        rect = [round(at[0] - emit[0] * k * size), round(at[1] - emit[1] * k * size), round(cell[0] * k * size), round(cell[1] * k * size)]
        d = depth_m if depth_m is not None else float(depth[min(max(at[1], 0), h - 1), min(max(at[0], 0), w - 1)]) - 1.5
        fb = {"id": id_, "atlas": f"assets/flipbooks/{atlas}.png", "cols": cols, "rows": rows, "frames": frames, "fps": fps,
              "loop": True, "rect": rect, "cell": list(cell), "blend": "premul", "encoding": "srgb", "scale": scale,
              "depth": None, "depth_m": round(d, 3), "group": group}
        if day:
            fb["daylight"] = True
        if opacity != 1.0:
            fb["opacity"] = opacity
        return fb

    def px_of(p):
        x, y, _ = project(p)
        return (round(x), round(y))

    flipbooks = [
        book("tavern_chimney_smoke", "cookhouse_oven_chimney_smoke", 6, 6, 32, 8.0, (588, 539), (45, 405), CHIMNEY_PX, 1.0, None, True, 1.7),
        book("beacon_flame", "fire_basket_flame", 9, 8, 72, 24.0, (91, 126), (40, 78), BEACON_PX, 6.25, "beacon", False, size=1.7),
        book("forge_flame", "fire_basket_flame", 9, 8, 72, 24.0, (91, 126), (40, 78), px_of(FORGE_COALS), 6.25, "forge", False, size=0.9, depth_m=project(FORGE_COALS)[2] - 0.3),
        book("forge_smoke", "cookhouse_oven_chimney_smoke", 6, 6, 32, 8.0, (588, 539), (45, 405), px_of(FORGE_CHIMNEY), 1.0, None, True, 1.2, 0.7),
    ]

    # stand points: the nearest cell of the walk map that keeps the figure's radius clear and joins the square
    lab, _ = label(binary_erosion(free, iterations=2))
    main_area = lab == np.bincount(lab.ravel())[1:].argmax() + 1
    # and where the player sees the figure's feet: bare painted ground, not ground behind a stall
    gx, gy = np.meshgrid(WALK_ORIGIN[0] + (np.arange(free.shape[1]) + 0.5) * WALK_CELL, WALK_ORIGIN[1] + (np.arange(free.shape[0]) + 0.5) * WALK_CELL)
    px, py = frame.pixel_of_ground(gx, gy)
    seen = (px >= 0) & (px < w) & (py >= 0) & (py < h)
    seen &= ~binary_dilation(things, iterations=6)[np.clip(py.astype(int), 0, h - 1), np.clip(px.astype(int), 0, w - 1)]
    main_area &= seen
    cy, cx = np.nonzero(main_area)

    def on_walk(xy):
        gx, gy = (xy[0] - WALK_ORIGIN[0]) / WALK_CELL - 0.5, (xy[1] - WALK_ORIGIN[1]) / WALK_CELL - 0.5
        i = np.argmin((cx - gx) ** 2 + (cy - gy) ** 2)
        if (cx[i] - gx) ** 2 + (cy[i] - gy) ** 2 < 1.0:
            return xy
        return [float(WALK_ORIGIN[0] + (cx[i] + 0.5) * WALK_CELL), float(WALK_ORIGIN[1] + (cy[i] + 0.5) * WALK_CELL)]

    hotspots = []
    for hs in ex["hotspots"]:
        lo, hi = np.array(hs["lo"]), np.array(hs["hi"])
        c = (lo + hi) / 2
        stand = on_walk(hs["stand"]) + [0.0]
        x, y, _ = project(c)
        hotspots.append({"id": hs["id"], "name": hs["name"], "text": TEXTS[hs["id"]], "position": gd([c[0], c[1], 0.0]),
                         "volume": {"center": gd(c), "size": [round(float(v), 3) for v in (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])], "yaw_rad": 0.0},
                         "stand": gd(stand), "screen_px": [round(x, 1), round(y, 1)]})
    (OUT / "data" / "hotspots.json").write_text(json.dumps(hotspots, indent=1))

    layers.update({"base": "", "groups": groups, "figure_style": "painted",
                   "daylight": {"_doc": "The picture is one painting per time of day, mixed by the hour; lamps burn from lamps_on_h to lamps_off_h. day_s: seconds of play per day.",
                                "plates": plates, "day_s": 600.0, "start_hour": 17.0,
                                "lamps_on_h": LAMPS_ON_H, "lamps_off_h": LAMPS_OFF_H}})
    motion = write_motion()
    if motion:
        layers["motion"] = motion
    layers["puddle_wind"] = PUDDLE_WIND
    scene = {
        "_doc": "Written by scripts/harbour_assemble.py. Godot axes: godot (x, y, z) = blender (x, z, -y). Pixels: the picture (camera.resolution), row 0 at the top; the screen shows camera.screen of it and follows the figure.",
        "camera": {"origin": gd(loc), "basis_x": gd(right), "basis_y": gd(up), "basis_z": gd(back), "ortho_width_m": width_m,
                   "ortho_height_m": width_m * h / w, "px_per_m": round(px_per_m, 5), "resolution": [w, h], "screen": list(SCREEN), "near": cam["near"], "far": cam["far"]},
        "depth": {"file": f"{REL}assets/depth.f32", "width": w * 2, "height": h * 2, "min_m": float(depth.min()), "max_m": float(depth.max())},
        "layers": layers,
        # the water mask makes the game's own water effect; a clip of the water replaces it
        "masks": {"ids": f"{REL}assets/masks/ids.png", "puddle": f"{REL}assets/masks/puddle.png"} | ({} if motion and any(o["id"] == "water" for o in motion["objects"]) else {"water": f"{REL}assets/masks/water.png"}),
        "flipbooks": flipbooks,
        "walk": {"mesh": f"{REL}assets/walk.glb", "area_m2": ex.get("walk_area_m2"), "start": gd([17.0, -3.0, 0.0]), "exits": [], "links": [], "portals": []},
        "proxy": f"{REL}assets/proxy.glb",
        "ambient": {"moon": {"color": [0.62, 0.74, 1.0]}, "moon_direction": [0.3, -0.75, -0.55]},
        "lights": lights,
        "rain": False,
        "figure_scale": FIGURE_SCALE,
    }
    (OUT / "data" / "scene.json").write_text(json.dumps(scene, indent=1))
    print(f"wrote {OUT}")
    if "--no-qa" in sys.argv:
        return 0
    # the QA pass of this build: truth checks, frames from the game, an outside reviewer (scripts/painted_qa.py)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "painted_qa.py"), "--location", OUT.name]).returncode


if __name__ == "__main__":
    sys.exit(main())
