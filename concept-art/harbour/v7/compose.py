"""Pictures for extending a painting downward with gpt-image.

    compose.py guide <top.png> <bottom.png> <out.png>     the top picture over the lower half of the bottom picture
    compose.py join  <top.png> <painted.png> <out.png>    the original top put back over a repainted tall picture
    compose.py stack <top_2x.png> <south_2x.png> <out.png> the two upscaled parts as one tall picture at twice the size

The south part given to the upscaler starts SOUTH_FROM rows down the tall picture, so the two upscaled
parts share rows; `stack` crosses from one to the other inside them.

`join` first brings the repainted picture to the colour of the original (gpt-image repaints the top
half too, a little off in tone), then blends the original top in over FEATHER rows above the seam.
"""

import sys

import numpy as np
from PIL import Image

W, H = 2560, 1440     # the top picture; the tall picture is W x 2H
FEATHER = 48
SOUTH_FROM = 1312     # first row of the part upscaled as "south"


def load(path, size):
    im = Image.open(path).convert("RGB")
    return im if im.size == size else im.resize(size, Image.LANCZOS)


def guide(top, bottom, out):
    c = load(bottom, (W, 2 * H))
    c.paste(load(top, (W, H)), (0, 0))
    c.save(out)


def join(top, painted, out):
    t = np.asarray(load(top, (W, H)), np.float32)
    p = np.asarray(load(painted, (W, 2 * H)), np.float32)
    # match mean and contrast per channel on the half both pictures share
    a, b = p[:H].reshape(-1, 3), t.reshape(-1, 3)
    p = (p - a.mean(0)) * (b.std(0) / a.std(0)) + b.mean(0)
    k = np.clip((H - np.arange(2 * H)) / FEATHER, 0.0, 1.0)[:, None, None]      # 1 in the top, 0 below the seam
    p[:H] = t * k[:H] + p[:H] * (1.0 - k[:H])
    Image.fromarray(np.clip(p + 0.5, 0, 255).astype(np.uint8)).save(out)


def stack(top, south, out):
    t = np.asarray(Image.open(top).convert("RGB"), np.float32)
    s = np.asarray(Image.open(south).convert("RGB"), np.float32)
    y0 = SOUTH_FROM * 2
    big = np.zeros((4 * H, 2 * W, 3), np.float32)
    big[:2 * H] = t
    # all south below the rows `join` blended (they differ from the top picture), a ramp above them
    k = np.clip((np.arange(y0, 2 * H) - y0) / (2 * (H - FEATHER - SOUTH_FROM)), 0.0, 1.0)[:, None, None]
    big[y0:2 * H] = t[y0:] * (1.0 - k) + s[:2 * H - y0] * k
    big[2 * H:] = s[2 * H - y0:]
    Image.fromarray(np.clip(big + 0.5, 0, 255).astype(np.uint8)).save(out)


if __name__ == "__main__":
    {"guide": guide, "join": join, "stack": stack}[sys.argv[1]](*sys.argv[2:5])
