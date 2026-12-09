#!/usr/bin/env python3
"""probe track: compare the model's vector polygons (probe_svg_game_b) with scene.json."""
import json, math, re
import numpy as np
from PIL import Image, ImageDraw
import probe_analyse as A
W, H = 2560, 1440
sc = json.load(open("page/geo/scene.json")); cam = sc["camera"]
E, Y = math.radians(cam["elev_deg"]), math.radians(cam["yaw_deg"])
def project(x, y, z=0.0):
    sx = x * math.cos(Y) + y * math.sin(Y); dh = -x * math.sin(Y) + y * math.cos(Y)
    su = dh * math.sin(E) + z * math.cos(E)
    return ((sx - cam["sx0"]) * cam["px_per_m"], H - (su - cam["su0"]) * cam["px_per_m"])
svg = open("out/probe_svg_game_b_0.svg").read()
polys = {m.group(1): [tuple(float(v) for v in p.split(",")) for p in m.group(2).split()] for m in re.finditer(r'<polygon id="([^"]+)"[^>]*points="([^"]+)"', svg)}
rects = {m.group(1): tuple(float(m.group(k)) for k in (2, 3, 4, 5)) for m in re.finditer(r'<rect id="([^"]+)" x="([-\d.]+)" y="([-\d.]+)" width="([-\d.]+)" height="([-\d.]+)"', svg)}
def mask(pts):
    im = Image.new("1", (W, H)); ImageDraw.Draw(im).polygon(pts, fill=1); return np.array(im, bool)
def union(names): 
    m = np.zeros((H, W), bool)
    for n in names: m |= mask(polys[n])
    return m
# ---- truth: walk zones
def zone_poly(z):
    x0, x1, y0, y1 = z["rect"]
    def zz(x, y):
        if "ramp" in z:
            ax, a0, h0, a1, h1 = z["ramp"]; v = x if ax == "x" else y
            return h0 + (h1 - h0) * (v - a0) / (a1 - a0)
        return z["z"]
    return [project(x, y, zz(x, y)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
truth_walk = np.zeros((H, W), bool); ground_walk = np.zeros((H, W), bool)
for name, z in sc["zones"].items():
    m = mask(zone_poly(z))
    for b in z.get("blocks", []):
        if "circle" in b:
            cx, cy, r = b["circle"]; m &= ~mask([project(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)])
        else:
            x0, x1, y0, y1 = b["rect"]; m &= ~mask([project(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    truth_walk |= m
    if name not in ("gallery", "stair"): ground_walk |= m
model_walk = union([k for k in polys if k.startswith("walk_")])
ids = np.asarray(Image.open("page/geo/ids.png")); idn = {v["id"]: k for k, v in sc["objects"].items()}
print("walk polygons:", [k for k in polys if k.startswith("walk_")])
print("walkable: model %.1f %% of frame, truth zones %.1f %% (ground-level zones %.1f %%)" % (100 * model_walk.mean(), 100 * truth_walk.mean(), 100 * ground_walk.mean()))
print("IoU model vs all zones %.3f, vs ground-level zones %.3f" % (A.iou(model_walk, truth_walk), A.iou(model_walk, ground_walk)))
print("share of the truth zones the model covers: %.1f %%; share of the model's area inside the truth zones: %.1f %%" % (100 * (model_walk & ground_walk).sum() / ground_walk.sum(), 100 * (model_walk & ground_walk).sum() / model_walk.sum()))
print("model walkable by blockout object under it: " + ", ".join("%s %.1f %%" % (idn[i], 100 * ((ids == i) & model_walk).sum() / model_walk.sum()) for i in sorted(idn) if ((ids == i) & model_walk).sum() > 500))
T = np.asarray(Image.open("out/probe_truth_labels.png"))
print("model walkable lying on a painted object (layer alphas): %.1f %% of its area: " % (100 * ((T > 0) & model_walk).sum() / model_walk.sum()) + ", ".join("%s %d px" % (A.NAMES[i], ((T == i) & model_walk).sum()) for i in range(1, 10) if ((T == i) & model_walk).sum() > 200))
# ---- footprints: corner distance to the true corners (best match over labels: the model may have swapped names)
truth_fp = {k: [project(x, y, sc["objects"][k]["z0"]) for x, y in sc["objects"][k]["footprint"]] for k in ("shop", "inn", "post_office", "tenement")}
def corner_err(a, b):
    a, b = np.array(a), np.array(b); d = np.linalg.norm(a[:, None] - b[None], axis=-1)
    return d.min(1)
for k in [p for p in polys if p.startswith("footprint_")]:
    best = min(truth_fp, key=lambda t: corner_err(polys[k], truth_fp[t]).mean())
    e = corner_err(polys[k], truth_fp[best]); ma, mb = mask(polys[k]), mask(truth_fp[best])
    print("%-20s nearest true footprint: %-11s corner error px: %s mean %.0f, IoU inside the frame %.3f" % (k, best, np.round(e).astype(int).tolist(), e.mean(), A.iou(ma, mb)))
    print("    model corners", [tuple(round(v) for v in p) for p in polys[k]], "| true", [tuple(round(v) for v in p) for p in truth_fp[best]])
# the depth direction the model used
for k in ("footprint_shop", "footprint_inn"):
    p = polys[k]; v = (p[2][0] - p[1][0], p[2][1] - p[1][1]); print(k, "side edge vector", v, "px; true 1 m north =", tuple(round(b - a, 1) for a, b in zip(project(0, 0), project(0, 1))))
# ---- obstacles against the painted objects (layer alphas) and against the blockout ground contact
lay = {"obstacle_fountain": 7, "obstacle_tree": 8, "obstacle_cart": 6, "obstacle_amphorae": 9}
for k, i in lay.items():
    m = mask(polys[k]); al = np.asarray(Image.open(f"out/dec_all_{i}.png"))[..., 3] > 127
    print("%-18s IoU with the painted object's alpha %.3f; covers %.0f %% of it; %.0f %% of the polygon is on the object" % (k, A.iou(m, al), 100 * (m & al).sum() / al.sum(), 100 * (m & al).sum() / m.sum()))
# ---- doors against the blockout doors (painted doors differ a little)
true_doors = {"door_inn_ground": [project(-9.6, 3.99, 2.2), project(-8.4, 3.99, 0)], "door_inn_upper": [project(-10.6, 3.99, 5.6), project(-9.5, 3.99, 3.5)], "door_shop_front": [project(-21.5, 0.99, 2.5), project(-17.2, 0.99, 0)]}
for k, (x, y, w, h) in rects.items():
    t = true_doors.get(k)
    print("%-16s model rect x %d..%d y %d..%d" % (k, x, x + w, y, y + h) + ("" if not t else " | blockout door x %d..%d y %d..%d" % (min(t[0][0], t[1][0]), max(t[0][0], t[1][0]), min(t[0][1], t[1][1]), max(t[0][1], t[1][1]))))
# ---- overlay
M = Image.open("out/master_a_0.jpg").convert("RGBA")
ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
for k, p in polys.items():
    c = (0, 255, 0, 90) if k.startswith("walk_") else (255, 0, 0, 80) if k.startswith("footprint_") else (0, 128, 255, 110)
    d.polygon(p, fill=c, outline=c[:3] + (255,))
for k, (x, y, w, h) in rects.items():
    d.rectangle((x, y, x + w, y + h), outline=(255, 255, 0, 255), width=3); d.text((x, y - 14), k, fill=(255, 255, 0, 255))
for k, p in polys.items():
    cx, cy = np.mean([q[0] for q in p]), np.mean([q[1] for q in p])
    if 0 < cx < W and 0 < cy < H: d.text((cx - 40, cy), k, fill=(255, 255, 255, 255))
M.alpha_composite(ov); M = M.convert("RGB")
M.save("out/probe_svg_game_overlay.jpg", quality=90)
M2 = Image.open("out/probe_svg_game_overlay.jpg").convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
for name, z in sc["zones"].items():
    p = zone_poly(z); d.line(p + [p[0]], fill=(255, 255, 255, 255), width=3)
for k, p in truth_fp.items():
    d.line(p + [p[0]], fill=(0, 0, 0, 255), width=4); d.line(p + [p[0]], fill=(255, 0, 255, 255), width=2)
for k, t in true_doors.items():
    d.rectangle((min(t[0][0], t[1][0]), min(t[0][1], t[1][1]), max(t[0][0], t[1][0]), max(t[0][1], t[1][1])), outline=(255, 255, 255, 255), width=2)
M2.alpha_composite(ov); M2.convert("RGB").save("out/probe_svg_game_overlay_truth.jpg", quality=90)
