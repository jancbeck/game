"""Sharpness lost by displacing the painting: gradient energy inside the mask of the warped image / of the still,
bilinear (what a GPU gives) and cubic (4x4 taps), at 1x and 2x painting size. sharp.py <clip> <object> [time]"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT, OBJECTS, crop
from render import resize

clip, obj = sys.argv[1:3]; t = sys.argv[3] if len(sys.argv) > 3 else "noon"
z = np.load(ROOT / "work" / clip / "analysis.npz"); flow = z["flow"].astype(np.float32); k = float(z["k"])
grad = lambda a: np.hypot(*np.gradient(a.mean(-1)))
for up2 in (False, True):
    S = 2 if up2 else 1
    x0, y0, x1, y1 = OBJECTS[obj]["box"]; W, H = (x1 - x0) * S, (y1 - y0) * S
    P = np.asarray(crop(t, obj, up2), np.float32) / 255
    M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize((W, H), Image.BILINEAR), np.float32) / 255
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g0 = (grad(P) * (M > .5)).sum()
    for order, name in ((1, "bilinear"), (3, "cubic")):
        r = []
        for i in range(4, flow.shape[0] - 4, 6):
            f = resize(flow[i], W, H) * k * S
            out = np.stack([ndi.map_coordinates(P[..., c], [yy + f[..., 0] * M, xx + f[..., 1] * M], order=order, mode="nearest") for c in range(3)], -1)
            r.append((grad(out) * (M > .5)).sum() / g0)
        print(f"{'2x' if up2 else '1x'} painting, {name:8s}: gradient energy kept {np.mean(r):.3f} (min {np.min(r):.3f})")
