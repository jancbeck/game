"""Upscale a painting to twice its size with gpt-image, tile by tile.

    .venv/bin/python scripts/upscale_painting.py <in.png> <out.png> [--prompt <file>] [--work <dir>] [--jobs 4]

gpt-image repaints a 1408 x 792 part of a picture faithfully at 2816 x 1584. The painting is cut into
overlapping tiles of that size, each tile is repainted, and the results are joined along lines where neighbours agree.
Then the low frequencies of the result are set back to the original's, so colour and light stay exactly
the painting's and only fine detail is new. Finished tiles are kept in the work folder: a second run
only repaints the missing ones.
"""

import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paint_plate import shift_of  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GPT = Path.home() / ".claude/skills/gpt-image/scripts/gpt_image.py"
TILE = (1408, 792)        # a tile of the source; repainted at twice this size
MIN_OVERLAP = 128         # source pixels two neighbouring tiles share at least
SEAM_MARGIN, SEAM_SOFT = 24, 1.5     # output px: a join keeps this far from the overlap's edges; width of its transition
REG_BLOCK, REG_MAX = 256, 10     # output px: block of the local registration, largest local move
MAX_OFF = 0.1             # share of the result's blocks that may lie 2 px or more from the original
MAX_SHIFT = 12            # output px a whole tile may be moved onto the original
MAX_DOUBLED = 0.01        # share of overlap pixels that may mix two differing tiles
KEEP_SIGMA = 10.0         # output pixels; coarser structure than this comes from the original


def starts(length, tile):
    """Tile offsets that cover `length` with equal overlaps of at least MIN_OVERLAP."""
    if length <= tile:
        return [0]
    n = 2
    while (n * tile - length) / (n - 1) < MIN_OVERLAP:
        n += 1
    return [round(i * (length - tile) / (n - 1)) for i in range(n)]


def offsets(small, big, block=128, reach=4):
    """How far each block of the large picture lies from the same block of the small one, in px of the small
    one: the shift within `reach` that leaves the least difference. Both are compared at the small size.
    Blocks without edges are left out."""
    small = small.convert("RGB")
    grey = lambda im: np.asarray(im, np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    gr, gb = grey(small), grey(big.convert("RGB").resize(small.size, Image.LANCZOS))
    ny, nx = gr.shape[0] // block, gr.shape[1] // block
    cells = lambda a: a[:ny * block, :nx * block].reshape(ny, block, nx, block)
    best = np.full((ny, nx), np.inf, np.float32)
    off = np.zeros((ny, nx), np.float32)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            cost = cells(np.abs(np.roll(gb, (dy, dx), (0, 1)) - gr)).mean((1, 3)) + 1e-3 * (abs(dy) + abs(dx))
            off = np.where(cost < best, max(abs(dy), abs(dx)), off)
            best = np.minimum(best, cost)
    return off[cells(gr).std((1, 3)) >= 6.0]


def seam(cost):
    """The top-to-bottom path of least cost through `cost` (rows x columns): one column per row, moving at most one
    column per row."""
    acc = cost.astype(np.float64).copy()
    for y in range(1, len(acc)):
        prev = acc[y - 1]
        acc[y] += np.minimum(prev, np.minimum(np.roll(prev, 1), np.roll(prev, -1)))
    path = np.empty(len(acc), int)
    path[-1] = int(np.argmin(acc[-1]))
    for y in range(len(acc) - 2, -1, -1):
        lo, hi = max(path[y + 1] - 1, 0), min(path[y + 1] + 2, acc.shape[1])
        path[y] = lo + int(np.argmin(acc[y, lo:hi]))
    return path


def register(a, ref, grey):
    """`a` laid onto `ref` part by part. The repaint drifts by a few pixels across a tile; the drift is measured
    in blocks, smoothed into a field, and the tile is resampled along it. Returns the tile and the largest move."""
    ga, gr = grey(a), grey(ref)
    ys = list(range(0, a.shape[0] - REG_BLOCK + 1, REG_BLOCK // 2))
    xs = list(range(0, a.shape[1] - REG_BLOCK + 1, REG_BLOCK // 2))
    field = np.zeros((len(ys), len(xs), 2), np.float32)
    known = np.zeros((len(ys), len(xs)), np.float32)
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            r, b = gr[y:y + REG_BLOCK, x:x + REG_BLOCK], ga[y:y + REG_BLOCK, x:x + REG_BLOCK]
            if r.std() < 6.0:                             # flat water or sky: no edges to match
                continue
            dy, dx = shift_of(r, b)
            if max(abs(dy), abs(dx)) <= REG_MAX:
                field[i, j], known[i, j] = (dy, dx), 1.0
    if not known.any():
        return a, 0.0
    num = np.stack([gaussian_filter(field[:, :, c] * known, 1.0) for c in range(2)], -1)
    field = num / np.maximum(gaussian_filter(known, 1.0), 1e-3)[:, :, None]
    cy = (np.array(ys) + REG_BLOCK / 2)
    cx = (np.array(xs) + REG_BLOCK / 2)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
    fy = np.clip((yy - cy[0]) / (cy[1] - cy[0]), 0, len(ys) - 1)
    fx = np.clip((xx - cx[0]) / (cx[1] - cx[0]), 0, len(xs) - 1)
    dy = map_coordinates(field[:, :, 0], [fy, fx], order=1)
    dx = map_coordinates(field[:, :, 1], [fy, fx], order=1)
    out = np.stack([map_coordinates(a[:, :, c], [yy - dy, xx - dx], order=3, mode="nearest") for c in range(3)], -1)
    return out, float(np.abs(field).max())


def join(tiles, width, height, ref):
    """The repainted tiles as one picture. Two repaints of the same place differ by a few pixels, so a cross-fade
    over an overlap shows both: a double image. Each tile is first laid onto the original (`ref`), as a whole and
    then part by part, and then joined to the picture so far along a line through the overlap where the two agree best, with a
    4 px transition. Returns the picture and the share of overlap pixels that still mix two differing tiles."""
    grey = lambda a: a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    big = np.zeros((height, width, 3), np.float32)
    filled = np.zeros((height, width), bool)
    tw, th = TILE[0] * 2, TILE[1] * 2
    mixed = overlap = 0
    for x, y, _, up in tiles:
        a = np.asarray(Image.open(up).convert("RGB").resize((tw, th), Image.LANCZOS), np.float32)
        sl = (slice(y * 2, y * 2 + th), slice(x * 2, x * 2 + tw))
        dy, dx = shift_of(grey(ref[sl]), grey(a))
        if (dy, dx) != (0, 0) and max(abs(dy), abs(dx)) <= MAX_SHIFT:
            a = np.roll(a, (dy, dx), (0, 1))
        a, worst = register(a, ref[sl], grey)
        print(f"  tile {x},{y}: moved by ({dx}, {dy}) px onto the original, then locally by up to {worst:.1f} px")
        have = filled[sl]
        use = ~have
        if have.any():
            cost = gaussian_filter(np.abs(a - big[sl]).sum(2), 2.0) + 1.0
            use = np.ones((th, tw), bool)
            cols = np.flatnonzero(have.all(0) | (have.sum(0) > th // 2))
            if x > 0 and len(cols):                       # a neighbour on the left: a line from top to bottom through the overlap
                ow = int(have[th // 2].sum()) if have[th // 2].any() else 0
                ow = max(ow, 2 * SEAM_MARGIN + 2)
                path = SEAM_MARGIN + seam(cost[:, SEAM_MARGIN:ow - SEAM_MARGIN])
                use &= np.arange(tw)[None, :] >= path[:, None]
            if y > 0:                                     # a neighbour above: a line from left to right
                oh = int(have[:, tw // 2].sum())
                oh = max(oh, 2 * SEAM_MARGIN + 2)
                path = SEAM_MARGIN + seam(cost[SEAM_MARGIN:oh - SEAM_MARGIN].T)
                use &= np.arange(th)[:, None] >= path[None, :]
            use |= ~have
            soft = np.where(have, gaussian_filter(use.astype(np.float32), SEAM_SOFT), 1.0)
            differ = np.abs(a - big[sl]).sum(2) > 60
            mixed += int((have & differ & (soft > 0.1) & (soft < 0.9)).sum())
            overlap += int(have.sum())
            big[sl] = a * soft[:, :, None] + big[sl] * (1.0 - soft[:, :, None])
        else:
            big[sl] = a
        filled[sl] = True
    return big, mixed / max(overlap, 1)


def repaint(tile_png, out_png, prompt):
    if out_png.exists():
        return
    cmd = [sys.executable, str(GPT), "edits", "--model", "gpt-image-2.6-sunburst", "--quality", "high", "--format", "png",
           "--size", f"{TILE[0] * 2}x{TILE[1] * 2}", "--prompt", prompt, "--image", str(tile_png), "--output", str(out_png)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"{tile_png.name}: {r.stderr[-400:] or r.stdout[-400:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--prompt", type=Path, default=ROOT / "concept-art/harbour/v7/prompts/upscale.txt")
    ap.add_argument("--work", type=Path)
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    work = args.work or args.out.with_suffix("")
    work.mkdir(parents=True, exist_ok=True)
    prompt = args.prompt.read_text().strip()
    src = Image.open(args.src).convert("RGB")
    w, h = src.size
    tiles = []
    for y in starts(h, TILE[1]):
        for x in starts(w, TILE[0]):
            t = work / f"tile_{x}_{y}.png"
            src.crop((x, y, x + TILE[0], y + TILE[1])).save(t)
            tiles.append((x, y, t, work / f"up_{x}_{y}.png"))
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda t: repaint(t[2], t[3], prompt), tiles))

    big, doubled = join(tiles, w * 2, h * 2, np.asarray(src.resize((w * 2, h * 2), Image.LANCZOS), np.float32))
    ref = np.asarray(src.resize((w * 2, h * 2), Image.LANCZOS), np.float32)
    for c in range(3):
        big[:, :, c] += gaussian_filter(ref[:, :, c] - big[:, :, c], KEEP_SIGMA)
    Image.fromarray(np.clip(big + 0.5, 0, 255).astype(np.uint8)).save(args.out)
    print(f"{args.out}: {w * 2} x {h * 2} from {len(tiles)} tiles; {doubled * 100:.2f} % of the overlaps mix two tiles that differ")
    if doubled > MAX_DOUBLED:
        raise SystemExit("upscale: the joins show two repaints on top of each other")
    off = offsets(src, Image.open(args.out))
    share = float((off > 1).mean())
    print(f"{share * 100:.1f} % of {len(off)} blocks lie 2 px or more off the original")
    if share > MAX_OFF:
        raise SystemExit("upscale: the result does not lie on the original; depth, light and masks would miss it")


if __name__ == "__main__":
    main()
