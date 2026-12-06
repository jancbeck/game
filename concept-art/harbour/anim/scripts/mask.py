"""Soft object mask from the clip's motion energy and the hotspot id map.

    mask.py <clip> <object> --id 16 [--thr 0.012] [--grow 6] [--blur 4] [--max-y 1900]

Reads work/<clip>/analysis.npz, writes work/<clip>/mask.png (8-bit, crop size at 1:1 with the painting,
the 2x crop is made by resizing) and prints its area.
"""
import argparse, sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, OBJECTS

IDS = ROOT.parents[2] / "game/locations/harbour/assets/masks/ids.png"


def build(clip, obj, ident, thr, grow, blur, close=9, region_grow=14):
    z = np.load(ROOT / "work" / clip / "analysis.npz")
    E = z["energy"]
    k = float(z["k"])
    x0, y0, x1, y1 = OBJECTS[obj]["box"]
    cw, ch = x1 - x0, y1 - y0
    E1 = np.asarray(Image.fromarray(E).resize((cw, ch), Image.BILINEAR))          # energy at 1x crop size
    ids = np.array(Image.open(IDS))[y0:y1, x0:x1]
    region = ndi.binary_dilation(ids == ident, iterations=region_grow) if ident is not None else np.ones_like(E1, bool)
    m = (ndi.gaussian_filter(E1, 1.5) > thr) & region
    m = ndi.binary_closing(m, iterations=close)
    m = ndi.binary_fill_holes(m)
    # drop specks
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        m = np.isin(lab, 1 + np.nonzero(sizes > 0.02 * sizes.max())[0])
    m = ndi.binary_dilation(m, iterations=grow)
    soft = ndi.gaussian_filter(m.astype(np.float32), blur)
    return soft, E1, ids == ident if ident is not None else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("clip"); ap.add_argument("obj"); ap.add_argument("--id", type=int)
    ap.add_argument("--thr", type=float, default=0.012); ap.add_argument("--grow", type=int, default=6)
    ap.add_argument("--blur", type=float, default=4)
    ap.add_argument("--close", type=int, default=9); ap.add_argument("--region-grow", type=int, default=14)
    a = ap.parse_args()
    soft, E1, idm = build(a.clip, a.obj, a.id, a.thr, a.grow, a.blur, a.close, a.region_grow)
    out = ROOT / "work" / a.clip
    Image.fromarray((soft * 255 + .5).astype(np.uint8)).save(out / "mask.png")
    print("mask area px:", int((soft > 0.5).sum()), "of", soft.size)
    # overlay for a look
    base = np.array(Image.open(ROOT / "in" / f"{a.obj}_noon_1x.png")).astype(np.float32)
    ov = base * (0.35 + 0.65 * soft[..., None]) + np.array([0, 0, 60], np.float32) * (1 - soft[..., None])
    Image.fromarray(np.clip(ov, 0, 255).astype(np.uint8)).save(out / "mask_overlay.jpg")
    e = np.clip(E1 / (np.percentile(E1, 99.5) + 1e-6), 0, 1)
    Image.fromarray((e * 255).astype(np.uint8)).save(out / "energy.png")
