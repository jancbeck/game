"""How well the paintings of one place sit on each other, and a fix for where they do not.

    .venv/bin/python scripts/plate_register.py measure <ref.png> <other.png> [...] [--sheet <out.jpg>]
    .venv/bin/python scripts/plate_register.py align   <ref.png> <other.png> <out.png>

gpt-image repaints a picture at another time of day with every object "on the same pixel", but
some objects land a few pixels off and a few come out different. `measure` compares the edges of
each picture with the reference block by block: the shift that lines them up best, and how alike
the edges are after that shift. `align` moves the other picture's pixels onto the reference
(a smooth field of the measured shifts), and where the edges still disagree it rebuilds the
picture there from the reference's detail and the other picture's light.
"""

import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, sobel, zoom

BLOCK, STEP, REACH = 96, 48, 12      # px: block size, spacing, largest shift searched
ALIKE_OK = 0.55                      # edge correlation under this means different content
LIGHT_SIGMA = 14.0                   # px: light is what remains of a picture blurred this much


def grey(path, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def edges(rgb):
    """Edge strength without the light: gradients of the log of luminance."""
    lum = np.log(rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32) + 0.02)
    lum = gaussian_filter(lum, 1.0)
    return np.hypot(sobel(lum, 0), sobel(lum, 1))


def measure(ref, other):
    """Per block: (dy, dx) that puts `other` on `ref`, and the edge correlation after that shift."""
    a, b = edges(ref), edges(other)
    h, w = a.shape
    ys, xs = range(REACH, h - BLOCK - REACH, STEP), range(REACH, w - BLOCK - REACH, STEP)
    shift = np.zeros((len(ys), len(xs), 2), np.float32)
    alike = np.zeros((len(ys), len(xs)), np.float32)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            pa = a[y:y + BLOCK, x:x + BLOCK]
            pa = pa - pa.mean()
            na = np.sqrt((pa * pa).sum())
            if na < 2.0:                         # nothing to hold on to: flat ground or water
                alike[j, i] = np.nan
                continue
            win = b[y - REACH:y + BLOCK + REACH, x - REACH:x + BLOCK + REACH]
            best = (-2.0, 0, 0)
            for dy in range(-REACH, REACH + 1, 1):
                rows = win[REACH + dy:REACH + dy + BLOCK]
                for dx in range(-REACH, REACH + 1, 1):
                    pb = rows[:, REACH + dx:REACH + dx + BLOCK]
                    pb = pb - pb.mean()
                    c = float((pa * pb).sum() / (na * np.sqrt((pb * pb).sum()) + 1e-6))
                    if c > best[0]:
                        best = (c, dy, dx)
            alike[j, i] = best[0]
            shift[j, i] = best[1:]
    return shift, alike


def field(shift, alike, shape):
    """The block shifts as a smooth per-pixel field; blocks without a clear answer take their neighbours'."""
    wgt = np.where(np.isnan(alike), 0.0, np.clip(alike - 0.3, 0.0, 1.0)).astype(np.float32)
    out = []
    for c in range(2):
        num = gaussian_filter(shift[:, :, c] * wgt, 1.0)
        den = gaussian_filter(wgt, 1.0) + 1e-4
        f = zoom(num / den, (shape[0] / shift.shape[0], shape[1] / shift.shape[1]), order=1)
        out.append(gaussian_filter(f, STEP / 2))
    return out


def align(ref, other):
    shift, alike = measure(ref, other)
    dy, dx = field(shift, alike, ref.shape[:2])
    yy, xx = np.mgrid[0:ref.shape[0], 0:ref.shape[1]].astype(np.float32)
    moved = np.stack([map_coordinates(other[:, :, c], [yy + dy, xx + dx], order=1, mode="nearest") for c in range(3)], 2)
    # where the edges still disagree: the reference's detail in the other picture's light
    _, after = measure(ref, moved)
    bad = np.where(np.isnan(after), 0.0, (after < ALIKE_OK).astype(np.float32))
    k = np.clip(gaussian_filter(zoom(bad, (ref.shape[0] / bad.shape[0], ref.shape[1] / bad.shape[1]), order=1), STEP / 2) * 1.6, 0.0, 1.0)[:, :, None]
    blur = lambda im: np.stack([gaussian_filter(im[:, :, c], LIGHT_SIGMA) for c in range(3)], 2)
    relit = np.clip(ref * (blur(moved) + 0.01) / (blur(ref) + 0.01), 0.0, 1.0)
    return moved * (1.0 - k) + relit * k, shift, alike, after


def report(name, shift, alike):
    ok = ~np.isnan(alike)
    mag = np.hypot(shift[:, :, 0], shift[:, :, 1])[ok]
    print(f"{name}: blocks {ok.sum()}, shift median {np.median(mag):.1f} px, over 2 px {np.mean(mag > 2) * 100:.1f} %, "
          f"worst {mag.max():.0f} px; different content (alike < {ALIKE_OK}) {np.mean(alike[ok] < ALIKE_OK) * 100:.1f} %")


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "measure":
        sheet = args[args.index("--sheet") + 1] if "--sheet" in args else None
        files = [a for a in args if a != sheet and a != "--sheet"]
        ref = grey(files[0])
        maps = []
        for f in files[1:]:
            shift, alike = measure(ref, grey(f, (ref.shape[1], ref.shape[0])))
            report(f, shift, alike)
            mag = np.hypot(shift[:, :, 0], shift[:, :, 1])
            heat = np.zeros(alike.shape + (3,), np.float32)
            heat[:, :, 0] = np.clip(mag / 6.0, 0, 1)                            # red: shifted
            heat[:, :, 2] = np.clip((ALIKE_OK - np.nan_to_num(alike, nan=1.0)) / ALIKE_OK * 2, 0, 1)   # blue: different
            maps.append(heat)
        if sheet:
            small = np.asarray(Image.fromarray((ref * 255).astype(np.uint8)).resize((640, 640 * ref.shape[0] // ref.shape[1])), np.float32) / 255.0
            tiles = []
            for heat in maps:
                hm = np.asarray(Image.fromarray((heat * 255).astype(np.uint8)).resize((small.shape[1], small.shape[0]), Image.NEAREST), np.float32) / 255.0
                tiles.append(np.clip(small * 0.45 + hm, 0, 1))
            Image.fromarray((np.hstack(tiles) * 255).astype(np.uint8)).save(sheet, quality=88)
    elif cmd == "align":
        ref = grey(args[0])
        out, shift, alike, after = align(ref, grey(args[1], (ref.shape[1], ref.shape[0])))
        report("before", shift, alike)
        _, final = measure(ref, out)
        
        s2, a2 = measure(ref, out)
        report("after ", s2, a2)
        Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)).save(args[2])


if __name__ == "__main__":
    main()
