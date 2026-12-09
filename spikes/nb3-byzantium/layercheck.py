#!/usr/bin/env python3
"""Judge a layer stack against the painting it was decomposed from.

    layercheck.py master.jpg plate layer1.png layer2.png ... --sheet sheet.jpg

Prints per layer: alpha coverage, share of soft alpha, and how far the layer's pixels are
from the master's where it is opaque. Then recomposes the stack and reports the difference
to the master. Writes a contact sheet (layers on magenta) and a difference picture."""
import argparse, numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("master"); ap.add_argument("plate"); ap.add_argument("layers", nargs="*")
ap.add_argument("--sheet"); ap.add_argument("--diff")
a = ap.parse_args()
M = np.asarray(Image.open(a.master).convert("RGB"), np.float32)
h, w = M.shape[:2]
comp = np.asarray(Image.open(a.plate).convert("RGB").resize((w, h)), np.float32).copy()
plate_d = np.abs(comp - M).mean(2)
print(f"plate: differs from master by more than 12/255 on {100*(plate_d>12).mean():.1f} % of the frame")
tiles = [Image.open(a.plate).convert("RGB").resize((w // 4, h // 4))]
cover = np.zeros((h, w), np.float32)
for f in a.layers:
    L = np.asarray(Image.open(f).convert("RGBA").resize((w, h)), np.float32)
    al = L[..., 3] / 255
    op = al > 0.98
    soft = (al > 0.02) & ~op
    d = np.abs(L[..., :3] - M).mean(2)
    print(f"{f.split('/')[-1]:>16}: opaque {100*op.mean():5.1f} %  soft {100*soft.mean():5.2f} %  "
          f"colour error on opaque px: mean {d[op].mean() if op.any() else 0:4.1f}, "
          f"over 12: {100*(d[op]>12).mean() if op.any() else 0:4.1f} %")
    comp = comp * (1 - al[..., None]) + L[..., :3] * al[..., None]
    cover = np.maximum(cover, al)
    bg = np.zeros((h, w, 3), np.float32); bg[:] = (255, 0, 255)
    tiles.append(Image.fromarray((bg * (1 - al[..., None]) + L[..., :3] * al[..., None]).astype(np.uint8)).resize((w // 4, h // 4)))
d = np.abs(comp - M).mean(2)
print(f"recomposed stack vs master: mean abs diff {d.mean():.2f}/255, over 12: {100*(d>12).mean():.2f} %, over 30: {100*(d>30).mean():.2f} %")
if a.diff:
    Image.fromarray(np.clip(d * 6, 0, 255).astype(np.uint8)).save(a.diff)
if a.sheet:
    cols = 3; rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (cols * w // 4, rows * h // 4), (30, 30, 30))
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * w // 4, (k // cols) * h // 4))
    sheet.save(a.sheet, quality=88)
