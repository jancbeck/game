"""The depth of a painted location, read from the painting itself.

A monocular depth model (scripts/depth_model.py) sees the painting's shapes with the painting's own
outlines, but without a scale. The blockout has the scale, but not the painting's outlines. This
module gives the model's depth the blockout's scale, tile by tile:

  1. a falling curve from the model's value to the blockout's depth, from the pixels where both are
     smooth (away from edges of either),
  2. the smooth rest of the difference to the blockout, taken only where painting and blockout show the
     same thing, so that an object the painter added keeps the model's shape,
  3. the tiles joined with soft weights (they agree, because each has the blockout's scale).

Then the ground is made exact: what lies within GROUND_M of the ground takes the ground plane, so
no bump in the estimate hides a foot. (Snapping larger level patches was tried: it makes edges the
painting does not have.) What lies as
low as the water takes the water's plane.

edge_offsets() is the check: how far the depth's jumps lie from the painting's colour edges.
"""

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, label, map_coordinates, maximum, maximum_filter, minimum_filter, zoom

ROOT = Path(__file__).resolve().parent.parent
GROUND_M = 0.25           # lower than this is the ground
EDGE_BAND = 25            # px around an edge of the blockout or the model that the fit does not use
SAME_M = 1.5              # the painting shows what the blockout has where they differ by less
SMOOTH_PX = 40
FIT_ROUNDS = ((6.0, 160), (3.0, 80), (1.5, 40), (1.5, 40))     # (metres counted as the same thing, smoothing in px)
LOW_M = 0.6               # a patch of the painting that stays under this height is ground
OUTLINE_PX = 12
CONTINUE_PX, CONTINUE_STEP, CONTINUE_M = 80, 8, 0.5     # how far a surface is continued past the blockout's outline, in steps of how many px, and how alike the depth is across a step
RAMP_PX = 4               # half the width of the model's ramp at an outline, in px of the plate
JUMP_M, REACH = 0.6, 8    # edge check: a jump in depth, and how far to look for the painting's edge


def run_model(painting, work):
    """The model's tiles for `painting`, made again only when the painting changed."""
    painting, work = Path(painting), Path(work)
    stamp = f"{painting} {painting.stat().st_size} {painting.stat().st_mtime_ns}"
    mark = work / "source.txt"
    if not (mark.exists() and mark.read_text() == stamp and (work / "tiles.json").exists()):
        subprocess.run(["python3", str(ROOT / "scripts/gpu.py"), "run", "--name", "depth_model", "--",
                        "uv", "run", str(ROOT / "scripts/depth_model.py"), str(painting), str(work)], check=True)
        mark.write_text(stamp)
    return json.loads((work / "tiles.json").read_text())


def _curve(rel, target, ok, bins=96):
    q = np.quantile(rel[ok], np.linspace(0, 1, bins + 1))
    mid, val = [], []
    for a, b in zip(q[:-1], q[1:]):
        m = ok & (rel >= a) & (rel <= b)
        if m.sum() > 50:
            mid.append((a + b) / 2)
            val.append(np.median(target[m]))
    return np.interp(rel, mid, np.minimum.accumulate(np.array(val)))


def _smooth(a, px):
    """gaussian_filter, on a quarter of the pixels when the blur is wide."""
    if px < 80:
        return gaussian_filter(a, px)
    k = 4
    small = a[:a.shape[0] // k * k, :a.shape[1] // k * k].reshape(a.shape[0] // k, k, a.shape[1] // k, k).mean((1, 3))
    big = zoom(gaussian_filter(small, px / k), k, order=1)
    return np.pad(big, ((0, a.shape[0] - big.shape[0]), (0, a.shape[1] - big.shape[1])), mode="edge")

def fit(rel, geo):
    """One tile: the model's `rel` in the metres of the blockout's depth `geo`. Returns (depth, rms where they agree, the tile's weight per pixel)."""
    spread = lambda a: maximum_filter(a, EDGE_BAND) - minimum_filter(a, EDGE_BAND)
    ok = (spread(geo) < 1.2) & (spread(rel) < 0.06 * (rel.max() - rel.min()))
    if ok.sum() < 5000:
        ok = spread(geo) < 1.2
    d = _curve(rel, geo, ok)
    # the model's depth is not one curve away from metres: it bends across a tile, by metres between two houses.
    # The difference to the blockout is taken off from coarse to fine; a thing only the painter made is small
    # against the coarse rounds and too far off for the fine ones, so it keeps its own depth
    for same, px in FIT_ROUNDS:
        res = geo - d
        use = ok & (np.abs(res) < same)
        w = _smooth(use.astype(np.float32), px)
        d = d + _smooth(np.where(use, res, 0).astype(np.float32), px) / np.maximum(w, 1e-3) * (w > 0.02)
    use = ok & (np.abs(geo - d) < SAME_M)
    # how far the tile can be trusted around each pixel: its agreement with the blockout on surfaces, never at
    # outlines, where the painting's and the blockout's differ and the painting's must win
    flat = spread(geo) < 1.2
    trust = _smooth(np.where(flat, np.exp(-((geo - d) / SAME_M) ** 2), 0).astype(np.float32), SMOOTH_PX) / np.maximum(_smooth(flat.astype(np.float32), SMOOTH_PX), 1e-3)
    return d.astype(np.float32), float(np.sqrt(((geo - d)[use] ** 2).mean())), trust + 0.01


def build(painting, geo, frame, work):
    """Depth at the painting's size. geo: the blockout's depth (any size with the same aspect), frame: a
    painted_masks.Frame at the painting's size."""
    tiles = run_model(painting, work)
    w, h = tiles["size"]
    t = tiles["tile"]
    geo = zoom(geo, (h / geo.shape[0], w / geo.shape[1]), order=1) if geo.shape != (h, w) else geo
    acc, wsum = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    ramp = np.minimum(np.arange(t) + 1, t - np.arange(t)).astype(np.float32)
    wt = np.minimum.outer(ramp, ramp) ** 2
    worst = 0.0
    for x, y in tiles["at"]:
        d, rms, trust = fit(np.load(Path(work) / f"{x}_{y}.npy").astype(np.float32), geo[y:y + t, x:x + t])
        worst = max(worst, rms)
        # a tile now and then reads a roof corner metres off, and its neighbour reads it right: where one
        # reading agrees with the blockout and another does not, the one that agrees counts
        wk = wt[:d.shape[0], :d.shape[1]] * trust
        acc[y:y + t, x:x + t] += d * wk
        wsum[y:y + t, x:x + t] += wk
    d = acc / wsum
    del acc, wsum
    d = in_front(d, geo, frame)
    hgt = frame.height(d)
    ground = np.abs(hgt) < GROUND_M
    # a rut, leaf litter or a coil of rope: a patch that nowhere rises over LOW_M is the ground's own relief
    lab, n = label(~ground)
    if n:
        top = maximum(np.abs(hgt), lab, np.arange(1, n + 1))
        ground |= np.concatenate([[False], top < LOW_M])[lab]
    water = (frame.water - d) * frame.back[2] < GROUND_M          # as low as the water's plane; a quay wall's face is neither
    d[ground] = frame.ground[ground]
    d[water] = frame.water[water]
    print(f"depth: {len(tiles['at'])} tiles from the painting ({tiles['model']}), at most {worst:.2f} m (rms) from the blockout where both show the same; "
          f"{ground.mean() * 100:.0f} % ground, {water.mean() * 100:.0f} % water")
    return d


def edge_check(painting, depth, scale=2.0, window=1280, every=3):
    """edge_offsets on every third window of the picture: enough to judge it, in a tenth of the time."""
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(painting).convert("RGB")
    out, k = [], 0
    for y in range(0, depth.shape[0] - window + 1, window):
        for x in range(0, depth.shape[1] - window + 1, window):
            k += 1
            if k % every == 0:
                out.append(edge_offsets(np.asarray(im.crop((x, y, x + window, y + window)), np.float32) / 255.0, depth[y:y + window, x:x + window], scale))
    return np.concatenate(out)


def edge_offsets(img, depth, scale=1.0):
    """For every jump in the depth, the distance in px / scale to where the painting's colour changes most
    along the jump's direction. img: float RGB 0..1, depth in metres, same size."""
    lum = gaussian_filter(img, (0.7 * scale, 0.7 * scale, 0))
    gy, gx = np.gradient(depth)
    mag = np.hypot(gx, gy)
    ys, xs = np.nonzero(mag > JUMP_M / 2)
    ny, nx = gy[ys, xs] / mag[ys, xs], gx[ys, xs] / mag[ys, xs]
    keep = (mag[ys, xs] >= map_coordinates(mag, [ys + ny, xs + nx], order=1)) & (mag[ys, xs] >= map_coordinates(mag, [ys - ny, xs - nx], order=1))
    ys, xs, ny, nx = ys[keep], xs[keep], ny[keep], nx[keep]
    best, top = np.zeros(len(ys)), np.full(len(ys), -1.0)
    for s in np.arange(-REACH * scale, REACH * scale + 0.5, 0.5):
        p, q = [ys + ny * (s + 1), xs + nx * (s + 1)], [ys + ny * (s - 1), xs + nx * (s - 1)]
        diff = sum(np.abs(map_coordinates(lum[..., c], p, order=1) - map_coordinates(lum[..., c], q, order=1)) for c in range(3)) - 0.002 * abs(s)
        better = diff > top
        best[better], top[better] = s, diff[better]
    return np.abs(best[top > 0.12]) / scale


def in_front(d, geo, frame):
    """The painted depth, nowhere behind the blockout's solid at the same pixel.

    The model reads the far slope of a roof as falling away steeply and puts it metres too low; a figure behind the
    house would then show over the roof's edge. Where the painting and the blockout both show a thing, the painting's
    cannot be the farther one: the blockout's solid would hide it. Near the blockout's outlines the painting's own
    outline decides: the shift of the nearest pixel inside goes on along the painted surface, also onto paint outside
    the blockout's outline (a roof painted wider than it was built)."""
    from scipy.ndimage import distance_transform_edt
    up = frame.height(d) > GROUND_M
    from scipy.ndimage import maximum_filter, minimum_filter
    inner = maximum_filter(geo, 2 * OUTLINE_PX + 1) - minimum_filter(geo, 2 * OUTLINE_PX + 1) < JUMP_M
    both = up & (frame.height(geo) > GROUND_M) & inner       # the blockout's outlines are not the painting's: leave them out
    out = np.where(both, np.minimum(d, geo), d)
    # at the painted outline the model ramps down to the ground behind; a ramp from a roof it read too low is all
    # "like the roof". So the side of the outline a pixel is on is read from the depth with the outline as one
    # step, and only the surface's side is shifted. The shift travels along the painted surface in short steps,
    # as far as the model's own depth runs on without a break: to the tip of a roof the blockout does not have
    step = crisp(d, 2 * RAMP_PX)
    may = (frame.height(step) > GROUND_M) & ~((frame.height(geo) > GROUND_M) & (step <= geo))   # not what is already in front of the blockout's solid
    shift, done = out - d, both.copy()
    for _ in range(CONTINUE_PX // CONTINUE_STEP):
        dist, (iy, ix) = distance_transform_edt(~done, return_indices=True)
        on = ~done & may & (dist <= CONTINUE_STEP) & (np.abs(d - d[iy, ix]) < CONTINUE_M)
        if not on.any():
            break
        shift[on] = shift[iy, ix][on]
        done |= on
    out = d + shift
    return out.astype(np.float32)


def crisp(depth, reach=RAMP_PX, jump=JUMP_M):
    """The depth with every outline as one step. A model's depth ramps from one surface to the other over a few
    pixels, and a pixel on the ramp floats in the air between them: it would block the ground under it and hide a
    figure that stands behind the nearer surface's edge. Each pixel near a jump takes the nearer or the farther
    depth around it, whichever its own is closer to."""
    from scipy.ndimage import maximum_filter, minimum_filter
    lo, hi = minimum_filter(depth, 2 * reach + 1), maximum_filter(depth, 2 * reach + 1)
    ramp = hi - lo > jump
    return np.where(ramp, np.where(depth - lo < hi - depth, lo, hi), depth)


def steady(depth, reach=2, jump=JUMP_M):
    """Pixels that lie on one surface: the depth does not jump within `reach` pixels around them."""
    return maximum_filter(depth, 2 * reach + 1) - minimum_filter(depth, 2 * reach + 1) < jump
