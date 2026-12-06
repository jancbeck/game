"""Frames of a moving painted object for the game, cut from a video model's clip.

    .venv/bin/python scripts/painted_motion.py <id> <clip.mp4> --box x0 y0 x1 y1 [--mask water.png] [--at x y ...] [--cover x0 y0 x1 y1] [--scale 0.5]

The clip animates the crop `--box` (picture px) of the plate, with a locked camera and the first frame equal
to the last. The game shows the clip's own frames in place of the painting; nothing in the painting is moved.

  - Each frame becomes scene-linear light, like the plates.
  - The model drifts in colour over a clip. The drift is measured where the clip stands still (16 px cells),
    spread over the moving parts, and taken out, so a frame's still parts have the plate's light.
  - The object is every painted object (build/harbour/segments.npy) of which a good part moves, or the objects
    at the picture points `--at`, or the rect `--cover`. The frames replace the whole object and everything that moves around it, so
    no part of the painted object shows under the clip's. `--mask <png>` gives the region instead (water).
  - `sil.png` is every pixel the object covers in any frame. The assemble step gives it the object's depth,
    so a figure behind the object is hidden by the moving outline, not by the painted one.
  - `ref.png` is the plate's light at 1/4 size: the game multiplies a frame by the current hour's light
    over it, so one clip serves every time of day and the hours mix without two motions showing at once.
  - `--scale` stores the frames smaller than the picture (large soft regions such as water).

Writes build/harbour/motion/<id>/f_NNN.png (RGBA: sqrt(light / MAX), mask), ref.png, sil.png, meta.json, and
check.jpg: the plate, a frame as the game shows it, the mask and the silhouette.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, binary_dilation, binary_fill_holes, binary_opening, gaussian_filter, label

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harbour_assemble as build  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = "/opt/homebrew/bin/ffmpeg"
MAX = 4.0          # light is stored as sqrt(light / MAX) in 8 bits
GRID = 16          # px: rects are aligned to it, and the clip's colour drift is measured in cells of it
REF = 4            # px of the light average in ref.png; the game reads the plates at the matching mip level
MOVES = 0.035      # a pixel moves when its brightness (0..1, display) varies by more than this over the clip


def box_mean(a, y0, x0):
    """Means over GRID x GRID px cells of `a`, whose corner is at picture px (x0, y0), on the picture's own grid."""
    h, w = a.shape[:2]
    assert x0 % GRID == 0 and y0 % GRID == 0 and h % GRID == 0 and w % GRID == 0
    return a.reshape(h // GRID, GRID, w // GRID, GRID, -1).mean((1, 3))


def up(small, size):
    """`small` (cells) back to pixels, bilinear between cell centres, as the game's texture filter does."""
    return np.stack([np.asarray(Image.fromarray(small[:, :, c].astype(np.float32), "F").resize(size, Image.BILINEAR))
                     for c in range(small.shape[2])], -1)


def spread(values, known, sigma=3.0):
    """`values` (cells) where `known`, carried into the other cells from their neighbours."""
    k = known.astype(np.float32)
    num = np.stack([gaussian_filter(values[:, :, c] * k, sigma) for c in range(values.shape[2])], -1)
    den = gaussian_filter(k, sigma)[:, :, None]
    far = np.array([values[:, :, c][known].mean() if known.any() else 1.0 for c in range(values.shape[2])], np.float32)
    return np.where(known[:, :, None], values, np.where(den > 1e-3, num / np.maximum(den, 1e-3), far))


def object_labels(seg, moves, at, origin):
    """Labels of the painted objects that move: those at the points `at`, else those of which a quarter moves."""
    if at:
        return {int(seg[y - origin[1], x - origin[0]]) for x, y in at} - {0}
    labels, inside = np.unique(seg[moves], return_counts=True)
    return {int(l) for l, n in zip(labels, inside) if l and n > 0.25 * (seg == l).sum()}


def silhouette(frames_d, plate_d, obj, moves):
    """Every pixel the object covers in some frame: the painted object, and moving pixels next to it that have
    the object's colours rather than the surroundings' in a tenth of the frames (a linear classifier on colour)."""
    if not obj.any():
        return obj
    x = plate_d.reshape(-1, 3).astype(np.float32) / 255.0
    inside = obj.ravel()
    outside = ~binary_dilation(obj, iterations=6).ravel()
    m1, m0 = x[inside].mean(0), x[outside].mean(0)
    cov = np.cov(x[inside].T) + np.cov(x[outside].T) + np.eye(3) * 1e-4
    wv = np.linalg.solve(cov, m1 - m0)
    cut = wv @ (m1 + m0) / 2
    votes = np.zeros(obj.shape, np.float32)
    for f in frames_d:
        votes += (f.astype(np.float32) / 255.0) @ wv > cut
    cand = obj | (moves & (votes > 0.1 * len(frames_d)))
    cand = binary_opening(cand, iterations=1) | obj
    lab, _ = label(cand)
    keep = np.unique(lab[obj])
    return np.isin(lab, keep[keep > 0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("clip")
    ap.add_argument("--box", type=int, nargs=4, required=True)
    ap.add_argument("--plate", default=str(build.ART / "2_noon.png"))
    ap.add_argument("--fps", type=float, default=12.0)
    ap.add_argument("--mask", help="a picture-sized image: the frames replace the painting where it is above zero")
    ap.add_argument("--at", type=int, nargs="*", default=[], help="picture points on the objects that move")
    ap.add_argument("--cover", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"), help="a picture rect the frames replace fully: an object the object map does not have on its own")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    # work on the box grown to the picture's 16 px grid, so the light averages line up with the game's
    x0, y0, x1, y1 = a.box
    gx0, gy0, gx1, gy1 = x0 // GRID * GRID, y0 // GRID * GRID, -(-x1 // GRID) * GRID, -(-y1 // GRID) * GRID
    w, h = x1 - x0, y1 - y0
    raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", a.clip, "-vf", f"fps={a.fps},scale={w}:{h}:flags=lanczos",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    clip = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    if np.abs(clip[0].astype(int) - clip[-1]).mean() < 6:
        clip = clip[:-1]                                  # the last frame repeats the first
    n = len(clip)
    plate_d = np.asarray(Image.open(a.plate).convert("RGB").crop((gx0, gy0, gx1, gy1)))
    gw, gh = gx1 - gx0, gy1 - gy0
    # a clip made from another version of the painting may lie a few px off this plate: slide it into place
    want = plate_d[y0 - gy0:y1 - gy0, x0 - gx0:x1 - gx0].astype(np.float32).mean(2)
    best = min(((np.abs(np.roll(clip[0].astype(np.float32).mean(2), (dy, dx), (0, 1)) - want)[8:-8, 8:-8].mean(), dy, dx)
                for dy in range(-6, 7) for dx in range(-6, 7)))
    if best[1] or best[2]:
        clip = np.roll(clip, (best[1], best[2]), (1, 2))
    print(f"{a.id}: the clip lies ({best[2]}, {best[1]}) px off the plate; first frame differs from the plate by {best[0]:.1f} of 255")
    frames_d = np.repeat(plate_d[None], n, 0)             # outside the clip's box the plate itself
    frames_d[:, y0 - gy0:y1 - gy0, x0 - gx0:x1 - gx0] = clip
    inbox = np.zeros((gh, gw), bool)
    inbox[y0 - gy0 + 4:y1 - gy0 - 4, x0 - gx0 + 4:x1 - gx0 - 4] = True
    inbox[:, :4] |= (gx0 == 0) & (x0 == 0)                # the picture's own border is no seam
    inbox[:4] |= (gy0 == 0) & (y0 == 0)

    layers = {"view_transform": "AgX", "look": "AgX - Punchy", "exposure_applied_ev": 0.0}
    lut, meta = build.load_lut(layers, build.GAME / "luts")

    def linear(img):
        colours, inverse = np.unique(img.reshape(-1, 3), axis=0, return_inverse=True)
        return build.inverse_lut(lut, meta, colours / 255.0)[inverse.ravel()].reshape(img.shape).astype(np.float32)

    grey = frames_d.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32) / 255.0
    moves = (grey.std(0) > MOVES) & inbox
    moves = binary_fill_holes(binary_opening(binary_closing(moves, iterations=8), iterations=3))
    seg = np.load(build.SRC / "segments.npy")[gy0:gy1, gx0:gx1]
    if a.mask:
        region = np.asarray(Image.open(a.mask).convert("L").crop((gx0, gy0, gx1, gy1))) > 0
        obj = np.zeros_like(moves)
        replace = binary_dilation(region, iterations=3)
    else:
        obj = np.isin(seg, list(object_labels(seg, moves, list(zip(a.at[::2], a.at[1::2])), (gx0, gy0))))
        if a.cover:
            obj = np.zeros_like(moves)
            obj[a.cover[1] - gy0:a.cover[3] - gy0, a.cover[0] - gx0:a.cover[2] - gx0] = True
        replace = binary_dilation(moves | obj, iterations=10)
    mask = gaussian_filter(replace.astype(np.float32), 1.5 if a.mask else 4.0)
    mask[mask < 0.02] = 0.0
    mask *= gaussian_filter(inbox.astype(np.float32), 3.0) if not a.mask else inbox
    sil = silhouette(frames_d, plate_d, obj, moves)

    plate = linear(plate_d)
    ref = box_mean(plate, gy0, gx0)
    still = box_mean((~binary_dilation(moves | obj, iterations=4))[:, :, None].astype(np.float32), gy0, gx0)[:, :, 0] > 0.8
    frames = np.empty((n, gh, gw, 3), np.float32)
    for i in range(n):
        f = linear(frames_d[i])
        gain = np.clip(ref / np.maximum(box_mean(f, gy0, gx0), 1e-4), 0.5, 2.0)
        frames[i] = f * up(spread(gain, still), (gw, gh))
    ys, xs = np.nonzero((mask > 0) | sil)
    if len(ys) == 0:
        raise SystemExit("nothing moves in this clip")
    by0, bx0 = ys.min() // GRID * GRID, xs.min() // GRID * GRID
    by1, bx1 = -(-(ys.max() + 1) // GRID) * GRID, -(-(xs.max() + 1) // GRID) * GRID
    out = build.SRC / "motion" / a.id
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("f_*.png"):
        old.unlink()
    size = (max(GRID, round((bx1 - bx0) * a.scale / GRID) * GRID), max(GRID, round((by1 - by0) * a.scale / GRID) * GRID))
    alpha = (mask[by0:by1, bx0:bx1] * 255).astype(np.uint8)

    def code(lin):
        return (np.sqrt(np.clip(lin / MAX, 0.0, 1.0)) * 255.0 + 0.5).astype(np.uint8)

    for i in range(n):
        im = Image.fromarray(np.dstack([code(frames[i, by0:by1, bx0:bx1]), alpha]), "RGBA")
        (im if a.scale == 1.0 else im.resize(size, Image.LANCZOS)).save(out / f"f_{i:03d}.png")
    fine = plate[by0:by1, bx0:bx1]
    fine = fine.reshape(fine.shape[0] // REF, REF, fine.shape[1] // REF, REF, 3).mean((1, 3))
    Image.fromarray(code(fine)).resize((size[0] // REF, size[1] // REF), Image.BILINEAR).save(out / "ref.png")
    Image.fromarray((sil[by0:by1, bx0:bx1] * 255).astype(np.uint8)).save(out / "sil.png")
    rect = [int(gx0 + bx0), int(gy0 + by0), int(bx1 - bx0), int(by1 - by0)]
    under = obj & (mask < 0.98)                           # painted object left showing
    seam = np.abs(np.median(frames[::6], 0) - plate)[(mask > 0.02) & (mask < 0.3)].mean() / max(plate.mean(), 1e-6) if ((mask > 0.02) & (mask < 0.3)).any() else 0.0
    motion = float(np.abs(np.diff(grey[:, mask > 0.5], axis=0)).mean()) * 255
    (out / "meta.json").write_text(json.dumps({"id": a.id, "rect": rect, "size": list(size), "frames": n, "fps": a.fps, "max": MAX, "clip": str(a.clip),
                                               "painted_object_uncovered_px": int(under.sum()), "seam": round(float(seam), 4), "motion": round(motion, 3)}))

    # how the game shows a frame at the plate's own hour, next to the plate
    k = n // 2
    shown = plate + (frames[k] - plate) * mask[:, :, None]
    grey3 = lambda m: np.repeat((m * 255).astype(np.uint8)[:, :, None], 3, 2)
    Image.fromarray(np.hstack([plate_d, _display(shown, lut, meta), grey3(mask), grey3(sil.astype(np.float32))])).save(out / "check.jpg", quality=90)
    print(f"{a.id}: {n} frames, rect {rect} stored at {size[0]} x {size[1]}, {int(obj.sum())} px of painted object, {int(under.sum())} of them left uncovered, "
          f"silhouette {int(sil.sum())} px, mean change between frames {motion:.2f} of 255, "
          f"the clip's still parts differ from the plate at the mask's edge by {seam * 100:.1f} % of the mean light")


def _display(lin, lut, meta):
    """Scene-linear light through the view transform, as the game shows it."""
    from paint_plate import forward_lut
    return (np.clip(forward_lut(lut, meta, lin.reshape(-1, 3).astype(np.float64)), 0, 1).reshape(lin.shape) * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    main()
