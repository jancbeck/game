#!/usr/bin/env python3
"""probe track: take the layered SVG apart and compare its rasters with the master and the decomposition."""
import re, base64, io, sys
import numpy as np
from PIL import Image
import probe_analyse as A
svg = open("out/probe_svg_layers_0.svg").read()
M = np.asarray(Image.open("out/master_a_0.jpg").convert("RGB"), np.float32)
order = ["shop", "awning", "inn", "gallery-front", "official-building", "cart", "fountain", "tree", "amphorae"]
print("groups:", re.findall(r'<g id="([^"]+)"', svg))
print("vector elements:", {t: len(re.findall(f"<{t}[ >]", svg)) for t in ("path", "polygon", "rect", "circle", "text", "image", "use", "filter")})
m = re.search(r'<g id="plate">.*?href="data:image/(\w+);base64,([^"]+)"', svg, re.S)
plate = Image.open(io.BytesIO(base64.b64decode(m.group(2)))); plate.save("out/probe_svg_layers_parts/plate.jpg", quality=92)
P = np.asarray(plate.convert("RGB"), np.float32)
print("plate", plate.size, plate.mode, m.group(1), "differs from master by more than 12/255 on %.1f %% of the frame" % (100 * (np.abs(P - M).mean(2) > 12).mean()))
D0 = np.asarray(Image.open("out/dec_all_0.jpg").convert("RGB"), np.float32)
print("plate vs the plate of the decomposition call: over 12 on %.1f %%" % (100 * (np.abs(P - D0).mean(2) > 12).mean()))
for k, name in enumerate(order, 1):
    m = re.search(r'<g id="cutout-%s".*?href="data:image/(\w+);base64,([^"]+)"' % name, svg, re.S)
    im = Image.open(io.BytesIO(base64.b64decode(m.group(2)))); im.save(f"out/probe_svg_layers_parts/{name}.png")
    L = np.asarray(im.convert("RGBA"), np.float32); al = L[..., 3]
    D = np.asarray(Image.open(f"out/dec_all_{k}.png"), np.float32)[..., 3]
    a, b = al > 127, D > 127
    op = al > 250; d = np.abs(L[..., :3] - M).mean(2)
    ys, xs = np.where(a | b); y0, y1, x0, x1 = max(0, ys.min() - 30), ys.max() + 30, max(0, xs.min() - 30), xs.max() + 30
    e = A.edge_dist(b[y0:y1, x0:x1], a[y0:y1, x0:x1])
    print("%-18s %s %s opaque %.2f %% soft %.2f %%  colour error on opaque px: mean %.1f, over 12: %.1f %%  alpha IoU with dec layer %.4f, outline distance mean %.2f px p95 %.0f"
          % (name, im.size, im.mode, 100 * op.mean(), 100 * ((al > 5) & ~op).mean(), d[op].mean(), 100 * (d[op] > 12).mean(), A.iou(a, b), e.mean(), np.percentile(e, 95)))
pv = np.asarray(Image.open("out/probe_svg_layers_1.png").convert("RGB"), np.float32)
d = np.abs(pv - M).mean(2)
print("second output (PNG preview) vs master: mean abs diff %.2f, over 12: %.2f %%, over 30: %.2f %%" % (d.mean(), 100 * (d > 12).mean(), 100 * (d > 30).mean()))
