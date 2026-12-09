#!/usr/bin/env python3
"""Turn the model's layers into what the test page loads.

The page draws the master painting as the plate, then the figure, then every layer that
stands in front of the figure. A layer is only an alpha matte: its colour is always taken
from the plate under it, so a layer can never show a seam, and one set of mattes serves
every relit plate. Writes page/layers/<name>.png (white, alpha = matte, cropped) and
page/layers/layers.json."""
import json, pathlib
import numpy as np
import blockout
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
OUT, PAGE = HERE / "out", HERE / "page"
W, H = 2560, 1440

# name, source layer, prisms that decide front/behind (object names in scene.json)
# name, source layer, prisms for the sort-only mode (object names in scene.json), blockout layer
LAYERS = [
    ("shop", "dec_all_1.png", ["shop"], "shop"),
    ("inn", "dec_all_3.png", ["inn"], "inn"),
    ("post_office", "dec_all_5.png", ["post_office"], "post_office"),
    ("awning", "dec_all_2.png", ["awning"], "awning"),
    ("screen", "screen_b_0.png", ["inn_screen"], "inn_screen"),
    ("cart", "dec_all_6.png", ["cart"], "cart"),
    ("jars", "dec_all_9.png", ["jars"], "jars"),
    ("fountain", "dec_all_7.png", ["fountain"], "fountain"),
    ("tree", "dec_all_8.png", ["tree", "tree_crown"], "tree"),
]


def spread(t, steps=90):
    """Carry the proxy's depth outward into pixels the proxy does not cover, so paint that
    reaches past the blockout's outline (a wider crown, an extra step) still has a depth."""
    t = t.copy()
    for _ in range(steps):
        hole = ~np.isfinite(t)
        if not hole.any():
            break
        best = np.full(t.shape, np.inf, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            best = np.minimum(best, np.roll(t, (dy, dx), (0, 1)))
        t[hole] = best[hole]
    return t
SOLID = {"fountain": 0.5, "cart": 0.8, "jars": 0.8}   # props that block walking, and roughly how high they stand (m)
FIG_R = 0.22                                          # the figure's radius (m)
PLATES = [("morning", "master_a_0.jpg")]
EXTRA = HERE / "plates.json"   # optional: [[name, file in out/, sun name from blockout.SUNS or null], ...]


def main():
    plates = [(*p, None, None)[:3] for p in PLATES + (json.loads(EXTRA.read_text()) if EXTRA.exists() else [])]
    for name, f, _ in plates:
        im = Image.open(OUT / f).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
        im.save(PAGE / "img" / f"plate_{name}.jpg", quality=92)
    meta = []
    for name, f, prisms, proxy in LAYERS:
        src = OUT / f
        if not src.exists():
            print("missing", f); continue
        a = np.asarray(Image.open(src).convert("RGBA").resize((W, H)))[..., 3]
        ys, xs = np.where(a > 8)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        crop = a[y0:y1, x0:x1]
        rgba = np.dstack([np.full_like(crop, 255)] * 3 + [crop])
        Image.fromarray(rgba, "RGBA").save(PAGE / "layers" / f"{name}.png", optimize=True)
        t = spread(blockout.layer_depth(proxy))[y0:y1, x0:x1]
        t = np.where(np.isfinite(t), t, blockout.DEPTH_FAR)
        v = (np.clip((t - blockout.DEPTH_NEAR) / (blockout.DEPTH_FAR - blockout.DEPTH_NEAR), 0, 1) * 65535).astype(np.uint16)
        Image.fromarray(np.dstack([v >> 8, v & 255, np.zeros_like(v)]).astype(np.uint8)).save(PAGE / "layers" / f"{name}_depth.png", optimize=True)
        meta.append({"name": name, "file": f"layers/{name}.png", "x": int(x0), "y": int(y0),
                     "w": int(x1 - x0), "h": int(y1 - y0), "prisms": prisms, "source": f,
                     "depth": f"layers/{name}_depth.png"})
        print(f"{name:12} {x1-x0}x{y1-y0} at {x0},{y0}  soft px {int(((crop>8)&(crop<247)).sum())}")
    # Where the painted props stand on the ground, taken from their masks and not from the boxes, so
    # that what the painter added or moved is solid. A thing of height h shows as its footprint swept
    # upwards by h on screen; the footprint is the part of the mask that is still mask h higher up.
    solid = np.zeros((H, W), bool)
    for name, h in SOLID.items():
        f = next((f for n, f, _, _ in LAYERS if n == name), None)
        if not f or not (OUT / f).exists():
            continue
        m = np.asarray(Image.open(OUT / f).convert("RGBA").resize((W, H)))[..., 3] > 128
        k = int(round(h * blockout.CE * blockout.PX_PER_M))
        up = np.zeros_like(m); up[k:] = m[:-k]          # up[y] = m[y - k]: is the mask still there k px higher?
        solid |= m & up
    rx, ry = int(FIG_R * blockout.PX_PER_M), int(FIG_R * blockout.PX_PER_M * blockout.SE)
    im = Image.fromarray((solid * 255).astype(np.uint8))
    grown = np.zeros((H, W), bool); s0 = np.asarray(im) > 0
    for dy in range(-ry, ry + 1):                      # grow by the figure's radius (an ellipse on screen)
        dx = int(rx * (1 - (dy / max(1, ry)) ** 2) ** 0.5)
        row = np.zeros_like(s0)
        for d in range(-dx, dx + 1):
            row |= np.roll(s0, d, axis=1)
        grown |= np.roll(row, dy, axis=0)
    Image.fromarray((grown * 255).astype(np.uint8)).save(PAGE / "layers" / "solid.png", optimize=True)
    print("solid px", int(s0.sum()), "grown", int(grown.sum()))
    rules = {  # where the prism test is not enough: floors a figure stands on
        "stair": {"behind": ["inn"], "front": ["screen"]},
        "gallery": {"behind": ["inn"], "front": ["screen"]},
        "under_gallery": {"behind": ["inn"], "front": ["screen"]},
    }
    (PAGE / "layers" / "layers.json").write_text(json.dumps(
        {"plates": [p[0] for p in plates], "plate_sun": {p[0]: p[2] for p in plates if p[2]}, "layers": meta, "zone_rules": rules,
         "solid": {"file": "layers/solid.png", "of": list(SOLID)}}, indent=1))


if __name__ == "__main__":
    main()
