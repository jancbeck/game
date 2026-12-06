"""One painting's detail in another painting's light.

    .venv/bin/python scripts/relight_plates.py <base.png> <light.png> <out.png> [--fine <base_2x.png> <out_2x.png>]

gpt-image's paintings of the same place at different times of day agree on the big shapes but not
on every brush mark, and a blend of two of them shows both sets of marks. This script keeps the
marks of one painting (the base) and takes only the light of the other: the ratio light / base,
smoothed so that it follows the base's edges (walls, roofs, objects) and the light's own large
edges (cast shadows), but not the fine texture of either picture. Every time of day made this way
has the base's detail on the base's pixels. The ratio is smooth, so it also serves the base at
twice the size.
"""

import argparse

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, uniform_filter

EPS = 0.02
OBJECT_R, OBJECT_EPS = 8, 0.0015      # px and variance: the ratio may jump where the base has an edge
SHADOW_R, SHADOW_EPS = 4, 0.0015       # ... and where the light picture has a large edge of its own
SHADOW_BLUR = 1.5                     # px: what counts as large in the light picture


def load(path, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def lum(rgb):
    return rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def guided(guide, src, r, eps):
    """He's guided filter: `src` smoothed, keeping steps where `guide` has an edge."""
    box = lambda a: uniform_filter(a, 2 * r + 1)
    mg, ms = box(guide), box(src)
    a = (box(guide * src) - mg * ms) / (box(guide * guide) - mg * mg + eps)
    b = ms - a * mg
    return box(a) * guide + box(b)


def ratio(base, light):
    """log(light / base) per channel without either picture's fine texture."""
    gb = np.log(lum(base) + EPS)
    gl = np.log(gaussian_filter(lum(light), SHADOW_BLUR) + EPS)
    out = np.empty_like(base)
    for c in range(3):
        r = np.log(light[:, :, c] + EPS) - np.log(base[:, :, c] + EPS)
        r1 = guided(gb, r, OBJECT_R, OBJECT_EPS)
        out[:, :, c] = r1 + guided(gl, r - r1, SHADOW_R, SHADOW_EPS)
    return out


def apply(base, log_ratio):
    return np.clip((base + EPS) * np.exp(log_ratio) - EPS, 0.0, 1.0)


def save(path, rgb):
    Image.fromarray(np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("light")
    ap.add_argument("out")
    ap.add_argument("--fine", nargs=2, metavar=("BASE_2X", "OUT_2X"))
    args = ap.parse_args()
    base = load(args.base)
    r = ratio(base, load(args.light, (base.shape[1], base.shape[0])))
    save(args.out, apply(base, r))
    if args.fine:
        fine = load(args.fine[0])
        big = np.stack([np.asarray(Image.fromarray(r[:, :, c]).resize((fine.shape[1], fine.shape[0]), Image.BICUBIC)) for c in range(3)], 2)
        save(args.fine[1], apply(fine, big))


if __name__ == "__main__":
    main()
