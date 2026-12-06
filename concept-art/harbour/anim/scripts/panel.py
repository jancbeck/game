"""One frame of an object at several settings, side by side, cropped to a region, to judge the look.

    panel.py <clip> <object> --frame 20 --box x0,y0,x1,y1 [--zoom 2] --variants "flow:g=1:s=0" "flow:g=0.7:s=3" colour ratio still
variant = still | colour | ratio | flow[:g=<gain>][:s=<smooth>][:t=<time of day>] ; frame is a flow-frame index of the analysis.
"""
import argparse, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT, OBJECTS, crop
from render import warp, resize

ap = argparse.ArgumentParser()
ap.add_argument("clip"); ap.add_argument("obj"); ap.add_argument("--frame", type=int, default=20)
ap.add_argument("--box", required=True); ap.add_argument("--zoom", type=int, default=2)
ap.add_argument("--time", default="noon"); ap.add_argument("--up2", action="store_true")
ap.add_argument("--out"); ap.add_argument("variants", nargs="+")
a = ap.parse_args()
z = np.load(ROOT / "work" / a.clip / "analysis.npz")
import frames as fr
flow, F, k = z["flow"].astype(np.float32), fr.stabilised(a.clip), float(z["k"])
x0, y0, x1, y1 = OBJECTS[a.obj]["box"]; S = 2 if a.up2 else 1
W, H = (x1 - x0) * S, (y1 - y0) * S
M = np.asarray(Image.open(ROOT / "work" / a.clip / "mask.png").resize((W, H), Image.BILINEAR), np.float32) / 255
bx0, by0, bx1, by1 = [int(v) * S for v in a.box.split(",")]
tiles = []
for v in a.variants:
    parts = v.split(":"); kind = parts[0]; opt = dict(p.split("=") for p in parts[1:])
    still = np.asarray(crop(opt.get("t", a.time), a.obj, a.up2), np.float32) / 255
    if kind == "still":
        out = still
    elif kind == "flow":
        f = flow[a.frame]
        s = float(opt.get("s", 0))
        if s:
            f = np.stack([ndi.gaussian_filter(f[..., c], s / (F.shape[2] / f.shape[1])) for c in range(2)], -1)
        f = resize(f, W, H) * k * S * float(opt.get("g", 1))
        out = warp(still, f[..., 0] * M, f[..., 1] * M)
    else:
        fr_ = resize(F[a.frame * (F.shape[0] // flow.shape[0] if F.shape[0] != flow.shape[0] else 1)], W, H)
        if kind == "colour":
            out = still * (1 - M[..., None]) + fr_ * M[..., None]
        else:
            lp = lambda im: np.stack([ndi.gaussian_filter(im[..., c], 6 * S) for c in range(3)], -1)
            r = lp(fr_) / np.maximum(lp(resize(F[0], W, H)), 1e-3)
            out = still * (1 + (r - 1) * M[..., None])
    tiles.append(np.asarray(Image.fromarray((np.clip(out, 0, 1)[by0:by1, bx0:bx1] * 255 + .5).astype(np.uint8)).resize(
        ((bx1 - bx0) * a.zoom // S, (by1 - by0) * a.zoom // S), Image.NEAREST)))
o = a.out or str(ROOT / "work" / a.clip / "panel.png")
Image.fromarray(np.concatenate(tiles, 1)).save(o); print(o, tiles[0].shape, len(tiles))
