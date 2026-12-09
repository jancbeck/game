"""How well do the shadows of a relit plate agree with the box model's shadows?
    suncheck.py <flat plate> <sun name> <relit plate> [...]
Shadow in the painting = where the relit plate is clearly darker than the flat plate."""
import sys
import numpy as np
from PIL import Image, ImageFilter
import blockout as B

flat, sun, plates = sys.argv[1], sys.argv[2], sys.argv[3:]
ids = np.asarray(Image.open(B.GEO / "ids.png")); ids = ids[..., 0] if ids.ndim == 3 else ids
ground = ids == 1
lit = np.asarray(Image.open(B.GEO / f"lit_{sun}.png").convert("L")) > 127


def lum(f, blur=2):
    return np.asarray(Image.open(f).convert("L").resize((B.W, B.H)).filter(ImageFilter.GaussianBlur(blur)), np.float32) + 6


def edges(f):
    g = np.asarray(Image.open(f).convert("L").resize((B.W, B.H)), np.float32)
    return np.hypot(*np.gradient(np.log(g + 8)))


L0, E0 = lum(flat), edges(flat)
strong = E0 > np.quantile(E0, 0.92)
for p in plates:
    r = np.log(lum(p) / L0)
    a, b = np.median(r[ground & lit]), np.median(r[ground & ~lit])
    dark = r < (a + b) / 2
    agree = (dark == ~lit)[ground].mean()
    iou = (dark & ~lit & ground).sum() / ((dark | ~lit) & ground).sum()
    # distance from the box shadow's edge on the ground to the nearest painted shadow edge
    def rim(m):
        e = np.zeros_like(m); e[1:, :] |= m[1:, :] != m[:-1, :]; e[:, 1:] |= m[:, 1:] != m[:, :-1]; return e
    er = Image.fromarray((rim(dark) * 255).astype(np.uint8))
    d = np.full(dark.shape, 99.0)
    cur = np.asarray(er) > 0
    for k in range(0, 41):                     # grow the painted edge px by px
        d[cur & (d > k)] = k
        cur = np.asarray(Image.fromarray((cur * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
    be = rim(~lit) & ground
    be &= np.asarray(Image.fromarray((ground * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))) > 0   # not at object outlines
    dist = d[be]
    E1 = edges(p); s1 = E1 > np.quantile(E1, 0.86)
    near = np.asarray(Image.fromarray((s1 * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
    keep = (near & strong).sum() / strong.sum()
    print(f"{p.split('/')[-1]:32} shadow darkening {np.exp(b - a):.2f}  agreement {100 * agree:.1f} %  IoU {iou:.2f}  "
          f"edge distance median {np.median(dist):.0f} px, 90th pct {np.quantile(dist, 0.9):.0f} px  | flat plate's edges kept within 1 px {100 * keep:.1f} %")
