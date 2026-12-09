"""probe track helpers: alpha statistics, contact sheets on a checker ground."""
import numpy as np
from PIL import Image

def alpha_stats(path):
    a = np.array(Image.open(path).convert("RGBA"))
    al = a[..., 3]
    h, w = al.shape
    solid = al >= 250; soft = (al > 5) & ~solid
    ys, xs = np.where(al > 128)
    bb = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if len(xs) else None
    ys2, xs2 = np.where(al > 5)
    bb2 = (int(xs2.min()), int(ys2.min()), int(xs2.max()) + 1, int(ys2.max()) + 1) if len(xs2) else None
    return dict(size=(w, h), mode=Image.open(path).mode, solid=round(100 * solid.mean(), 2), soft=round(100 * soft.mean(), 2),
                bbox_solid=bb, bbox_any=bb2, corners=[int(al[0, 0]), int(al[0, -1]), int(al[-1, 0]), int(al[-1, -1])])

def on_checker(im, cell=16, c1=(200, 60, 200), c2=(120, 40, 160)):
    im = im.convert("RGBA"); w, h = im.size
    yy, xx = np.mgrid[0:h, 0:w]
    ck = (((yy // cell) + (xx // cell)) % 2)[..., None]
    bg = np.where(ck == 1, np.array(c1, np.uint8), np.array(c2, np.uint8)).astype(np.uint8)
    out = Image.fromarray(bg, "RGB").convert("RGBA")
    out.alpha_composite(im)
    return out.convert("RGB")

def sheet(tiles, cols, pad=6, bg=(30, 30, 30)):
    w = max(t.size[0] for t in tiles); h = max(t.size[1] for t in tiles)
    rows = -(-len(tiles) // cols)
    s = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), bg)
    for k, t in enumerate(tiles):
        s.paste(t.convert("RGB"), (pad + (k % cols) * (w + pad), pad + (k // cols) * (h + pad)))
    return s
