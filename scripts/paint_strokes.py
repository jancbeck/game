#!/usr/bin/env python3
"""Redraw a picture of a location's frame with brush strokes that follow the 3D scene.

    .venv/bin/python scripts/paint_strokes.py <colour.png> <out.png> [--location courtyard]

`colour.png` is the frame as it should look in colour: a repainting of reference_post.png, or the
render itself. The strokes come from the export's own data, so they agree with what the game
hides figures behind:

  assets/depth.f32          a jump in depth is an outline; no stroke paints across one
  assets/masks/normal.png   strokes run along the surface (along a wall, along a roof's eaves)
  assets/masks/ids.png      hotspot objects are outlines too, and get the fine brushes

Method (after Hertzmann, "Painterly rendering with curved brush strokes of multiple sizes"):
the picture is cut into parts at the outlines and each part is filled with its mean colour. Then
brushes go over it from the widest to the finest. A brush paints wherever the canvas is still too
far from the colour picture; a stroke takes the colour under it, follows the direction field and
ends at an outline, at a change of colour, or at its full length. How fine a brush may go depends
on the size of the part: a long wall keeps its few wide sweeps, the rope and the door get the
small brush. Each stroke has bristles (streaks across its width, a dry tail) and leaves a little
relief, lit from the upper left.

Feed the result to scripts/paint_plate.py to play it.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"

RADII = [44.0, 22.0, 11.0, 5.5, 2.8, 1.5]              # brush half-widths in frame px, widest first
LENGTHS = [24.0, 22.0, 16.0, 12.0, 10.0, 10.0]         # longest stroke, in brush radii
TOLERANCE = [0.40, 0.34, 0.24, 0.16, 0.11, 0.09]       # colour change along its path that ends a stroke
FINE_FROM = 3                                          # from this brush on, strokes follow the picture's own lines
DEPTH_EDGE_M = 0.10                        # second difference of depth that makes an outline
BRISTLES = 24


def load(location):
    config = json.loads((GAME / "config.json").read_text())
    gdir = GAME if location in (None, config["start"]) else GAME / "locations" / location
    scene = json.loads((gdir / "data" / "scene.json").read_text())
    dm = scene["depth"]
    depth = np.fromfile(GAME / dm["file"], np.float32).reshape(dm["height"], dm["width"])
    normal = np.asarray(Image.open(GAME / scene["masks"]["normal"]).convert("RGB"), np.float32) / 127.5 - 1.0
    ids = np.asarray(Image.open(GAME / scene["masks"]["ids"]))
    cam = scene["camera"]
    # world up in camera axes (x right, y up, z toward the camera)
    up = np.array([cam["basis_x"][1], cam["basis_y"][1], cam["basis_z"][1]], np.float32)
    return depth, normal, ids, up


def parts(depth, ids):
    """Labels of the parts between outlines, each part's inscribed radius, the distance to the outline."""
    d2x = np.abs(depth[:, 2:] + depth[:, :-2] - 2 * depth[:, 1:-1])
    d2y = np.abs(depth[2:, :] + depth[:-2, :] - 2 * depth[1:-1, :])
    edge = np.zeros(depth.shape, bool)
    edge[:, 1:-1] |= d2x > DEPTH_EDGE_M
    edge[1:-1, :] |= d2y > DEPTH_EDGE_M
    edge[:, 1:] |= ids[:, 1:] != ids[:, :-1]
    edge[1:, :] |= ids[1:, :] != ids[:-1, :]
    labels, n = ndi.label(~edge)
    # outline pixels join the nearest part
    _, (iy, ix) = ndi.distance_transform_edt(labels == 0, return_indices=True)
    labels = labels[iy, ix]
    border = np.zeros(depth.shape, bool)
    border[:, 1:] |= labels[:, 1:] != labels[:, :-1]
    border[1:, :] |= labels[1:, :] != labels[:-1, :]
    dist = ndi.distance_transform_edt(~border).astype(np.float32)
    radius = ndi.maximum(dist, labels, np.arange(n + 1)).astype(np.float32)
    return labels.astype(np.int32), radius, dist, n


def boundary(mask):
    return mask & ~ndi.binary_erosion(mask)


def settle(colour, labels, ids, n, reach=36):
    """The colour picture with moved objects put back on their outlines.

    A repainting shifts some objects by tens of pixels. For each hotspot object and each
    middle-sized part, the shift is searched at which the picture's own edges lie on the outline.
    The object then takes its colour from there, and what the picture showed of it outside the
    outline is filled from the surroundings. Returns the picture and the shifts found."""
    h, w, _ = colour.shape
    lum = ndi.gaussian_filter(colour.mean(2), 1.5)
    gy, gx = np.gradient(lum)
    grad = np.hypot(gx, gy)
    masks = [(f"object {k}", ids == k) for k in np.unique(ids) if k]
    area = np.bincount(labels.ravel(), minlength=n + 1)
    boxes = ndi.find_objects(labels)
    for lab in np.nonzero((area > 1500) & (area < 60000))[0]:
        sl = boxes[lab - 1]
        if sl is None or sl[0].start == 0 or sl[1].start == 0 or sl[0].stop == h or sl[1].stop == w:
            continue
        m = np.zeros((h, w), bool)
        m[sl] = labels[sl] == lab
        if (ids[m] > 0).mean() < 0.5:
            masks.append((f"part {lab}", m))
    out = colour.copy()
    ghost = np.zeros((h, w), bool)
    shifts = []
    offs = np.arange(-reach, reach + 1, 2)
    for name, m in masks:
        ys, xs = np.nonzero(boundary(m))
        if len(ys) < 40:
            continue
        best, at = -1.0, (0, 0)
        zero = grad[ys, xs].mean()
        for dy in offs:
            yy = np.clip(ys + dy, 0, h - 1)
            for dx in offs:
                sc = grad[yy, np.clip(xs + dx, 0, w - 1)].mean() - 0.00002 * (dx * dx + dy * dy)
                if sc > best:
                    best, at = sc, (int(dx), int(dy))
        if at == (0, 0) or best < 1.3 * zero:
            continue
        dx, dy = at
        my, mx = np.nonzero(m)
        out[my, mx] = colour[np.clip(my + dy, 0, h - 1), np.clip(mx + dx, 0, w - 1)]
        gy_, gx_ = np.clip(my + dy, 0, h - 1), np.clip(mx + dx, 0, w - 1)
        ghost[gy_, gx_] = True
        shifts.append((name, dx, dy, int(m.sum())))
    moved = np.zeros((h, w), bool)
    for name, m in masks:
        if any(sname == name for sname, *_ in shifts):
            moved |= m
    ghost &= ~moved
    if ghost.any():
        ghost = ndi.binary_dilation(ghost, iterations=3) & ~moved
        _, (iy, ix) = ndi.distance_transform_edt(ghost | moved, return_indices=True)
        out[ghost] = out[iy[ghost], ix[ghost]]
    return out, shifts


def pulled(colour, dist, radius_px):
    """The colour picture with each part's rim taking the colour a little further inside: a
    repainting does not sit exactly on the render, so the rim of a part often shows its neighbour."""
    deep = dist >= np.minimum(4.0, 0.35 * radius_px)
    _, (iy, ix) = ndi.distance_transform_edt(~deep, return_indices=True)
    return colour[iy, ix]


def directions(normal, up, colour, seed):
    """Stroke direction per pixel as a unit vector in the image (x right, y down)."""
    t = np.cross(normal, up[None, None, :])
    dx, dy = t[:, :, 0], -t[:, :, 1]
    steep = np.hypot(dx, dy)                      # 0 on level ground, 1 on a wall
    # level ground: a broad diagonal sweep that wanders, bent toward the lines of equal brightness
    rng = np.random.default_rng(seed)
    h, w = steep.shape
    wander = ndi.zoom(rng.normal(size=(h // 180 + 2, w // 180 + 2)), 180, order=3)[:h, :w]
    ang = math.radians(-24.0) + 0.7 * wander
    lum = ndi.gaussian_filter(colour.mean(2), 6.0)
    gy, gx = np.gradient(lum)
    g = np.hypot(gx, gy)
    k = np.clip(g / 0.004, 0.0, 1.0) * 0.6
    fx = (1 - k) * np.cos(ang) + k * (-gy / np.maximum(g, 1e-6))
    fy = (1 - k) * np.sin(ang) + k * (gx / np.maximum(g, 1e-6))
    wgt = np.clip((steep - 0.15) / 0.25, 0.0, 1.0)
    # average as doubled angles: a direction and its opposite are the same stroke
    a_wall = np.arctan2(dy, dx)
    a_flat = np.arctan2(fy, fx)
    c2 = wgt * np.cos(2 * a_wall) + (1 - wgt) * np.cos(2 * a_flat)
    s2 = wgt * np.sin(2 * a_wall) + (1 - wgt) * np.sin(2 * a_flat)
    c2, s2 = ndi.gaussian_filter(c2, 3.0), ndi.gaussian_filter(s2, 3.0)
    a = 0.5 * np.arctan2(s2, c2)
    # fine brushes: along the picture's own lines (a plank, a rope, a course of slates) where it has any
    lum = ndi.gaussian_filter(colour.mean(2), 1.2)
    gy, gx = np.gradient(lum)
    g = np.hypot(gx, gy)
    k = np.clip(g / 0.02, 0.0, 1.0)
    a_line = np.arctan2(gx, -gy)
    c2 = (1 - k) * np.cos(2 * a) + k * np.cos(2 * a_line)
    s2 = (1 - k) * np.sin(2 * a) + k * np.sin(2 * a_line)
    c2, s2 = ndi.gaussian_filter(c2, 1.0), ndi.gaussian_filter(s2, 1.0)
    f = 0.5 * np.arctan2(s2, c2)
    return (np.cos(a).astype(np.float32), np.sin(a).astype(np.float32)), (np.cos(f).astype(np.float32), np.sin(f).astype(np.float32))


def starts(canvas, target, part_radius, r, layer, coarsest, threshold, calm, rng):
    """Where this brush paints: one point per grid cell whose error is over the part's threshold."""
    h, w, _ = canvas.shape
    g = max(2, int(round(r)))
    err = np.sqrt(((canvas - target) ** 2).sum(2))
    hh, ww = h // g * g, w // g * g
    cells = err[:hh, :ww].reshape(hh // g, g, ww // g, g).transpose(0, 2, 1, 3).reshape(hh // g, ww // g, g * g)
    arg = cells.argmax(2)
    mean = cells.mean(2)
    ys = (np.arange(hh // g)[:, None] * g + arg // g)
    xs = (np.arange(ww // g)[None, :] * g + arg % g)
    pr = part_radius[ys, xs]
    first = coarsest[ys, xs] == layer             # the part's first brush covers it whatever the error
    allowed = coarsest[ys, xs] <= layer
    limit = threshold * np.maximum(1.0, pr / (8.0 * r)) ** calm
    take = allowed & (first | (mean > limit))
    pts = np.stack([xs[take], ys[take]], 1).astype(np.int32)
    rng.shuffle(pts)
    return pts


@njit(cache=True)
def paint(canvas, relief, target, labels, dirx, diry, pts, r, max_len, tolerance, compare, keep, opacity, seed):
    np.random.seed(seed)
    h, w, _ = canvas.shape
    px = np.empty(256, np.float32)
    py = np.empty(256, np.float32)
    acc = np.empty(256, np.float32)
    pc = np.empty((256, 3), np.float32)
    bristle = np.empty(BRISTLES, np.float32)
    step = max(r, 2.0)
    max_pts = min(127, int(max_len))
    for i in range(pts.shape[0]):
        x0, y0 = pts[i, 0], pts[i, 1]
        lab = labels[y0, x0]
        cr, cg, cb = target[y0, x0, 0], target[y0, x0, 1], target[y0, x0, 2]
        # the path: forward from the start, then backward, each half up to max_pts steps
        n_f = 0
        half = np.empty((2, 128, 2), np.float32)
        counts = np.zeros(2, np.int64)
        for side in range(2):
            x, y = float(x0), float(y0)
            sgn = 1.0 if side == 0 else -1.0
            lx, ly = dirx[y0, x0] * sgn, diry[y0, x0] * sgn
            k = 0
            while k < max_pts:
                ix, iy = int(x), int(y)
                vx, vy = dirx[iy, ix], diry[iy, ix]
                if vx * lx + vy * ly < 0.0:
                    vx, vy = -vx, -vy
                vx, vy = 0.6 * vx + 0.4 * lx, 0.6 * vy + 0.4 * ly
                nrm = math.sqrt(vx * vx + vy * vy) + 1e-6
                vx, vy = vx / nrm, vy / nrm
                x, y = x + vx * step, y + vy * step
                if x < 0 or y < 0 or x >= w or y >= h:
                    break
                ix, iy = int(x), int(y)
                if labels[iy, ix] != lab:
                    break
                tr, tg, tb = target[iy, ix, 0], target[iy, ix, 1], target[iy, ix, 2]
                d_stroke = abs(tr - cr) + abs(tg - cg) + abs(tb - cb)
                # the stroke's colour drifts with the picture, so it ends at a break, not on a gradient
                cr, cg, cb = 0.7 * cr + 0.3 * tr, 0.7 * cg + 0.3 * tg, 0.7 * cb + 0.3 * tb
                d_canvas = abs(tr - canvas[iy, ix, 0]) + abs(tg - canvas[iy, ix, 1]) + abs(tb - canvas[iy, ix, 2])
                if k >= 2 and d_stroke > tolerance and (not compare or d_stroke > d_canvas):
                    break
                half[side, k, 0], half[side, k, 1] = x, y
                lx, ly = vx, vy
                k += 1
            counts[side] = k
        n = 0
        for k in range(counts[1] - 1, -1, -1):
            px[n], py[n] = half[1, k, 0], half[1, k, 1]
            n += 1
        px[n], py[n] = x0, y0
        n += 1
        for k in range(counts[0]):
            px[n], py[n] = half[0, k, 0], half[0, k, 1]
            n += 1
        if n < 2:
            px[n], py[n] = x0 + dirx[y0, x0] * step, y0 + diry[y0, x0] * step
            n += 1
        # colour: the mean of the picture along the path, nudged a little so strokes differ
        sr, sg, sb = 0.0, 0.0, 0.0
        cnt = 0
        for k in range(n):
            ix, iy = min(max(int(px[k]), 0), w - 1), min(max(int(py[k]), 0), h - 1)
            if labels[iy, ix] == lab:
                sr += target[iy, ix, 0]
                sg += target[iy, ix, 1]
                sb += target[iy, ix, 2]
                cnt += 1
        if cnt == 0:
            continue
        jit = 1.0 + 0.06 * (np.random.random() - 0.5)
        sr, sg, sb = sr / cnt * jit, sg / cnt * jit, sb / cnt * jit
        # colour along the path: the picture under each point, smoothed, half-way to the mean
        for k in range(n):
            ix, iy = min(max(int(px[k]), 0), w - 1), min(max(int(py[k]), 0), h - 1)
            if labels[iy, ix] == lab:
                pc[k, 0], pc[k, 1], pc[k, 2] = target[iy, ix, 0] * jit, target[iy, ix, 1] * jit, target[iy, ix, 2] * jit
            else:
                pc[k, 0], pc[k, 1], pc[k, 2] = sr, sg, sb
        for _ in range(2):
            a0, a1, a2 = pc[0, 0], pc[0, 1], pc[0, 2]
            for k in range(1, n - 1):
                b0, b1, b2 = pc[k, 0], pc[k, 1], pc[k, 2]
                pc[k, 0] = 0.25 * a0 + 0.5 * b0 + 0.25 * pc[k + 1, 0]
                pc[k, 1] = 0.25 * a1 + 0.5 * b1 + 0.25 * pc[k + 1, 1]
                pc[k, 2] = 0.25 * a2 + 0.5 * b2 + 0.25 * pc[k + 1, 2]
                a0, a1, a2 = b0, b1, b2
        for k in range(n):
            pc[k, 0], pc[k, 1], pc[k, 2] = 0.35 * sr + 0.65 * pc[k, 0], 0.35 * sg + 0.65 * pc[k, 1], 0.35 * sb + 0.65 * pc[k, 2]
        acc[0] = 0.0
        for k in range(1, n):
            acc[k] = acc[k - 1] + math.sqrt((px[k] - px[k - 1]) ** 2 + (py[k] - py[k - 1]) ** 2)
        total = acc[n - 1] + 1e-6
        # bristles: smooth random streaks across the width
        prev = np.random.random()
        for b in range(BRISTLES):
            prev = 0.55 * prev + 0.45 * np.random.random()
            bristle[b] = prev
        dry_from = 0.55 + 0.35 * np.random.random()
        x_lo, x_hi, y_lo, y_hi = w, 0, h, 0
        for k in range(n):
            x_lo, x_hi = min(x_lo, int(px[k] - r - 1)), max(x_hi, int(px[k] + r + 2))
            y_lo, y_hi = min(y_lo, int(py[k] - r - 1)), max(y_hi, int(py[k] + r + 2))
        x_lo, y_lo, x_hi, y_hi = max(x_lo, 0), max(y_lo, 0), min(x_hi, w), min(y_hi, h)
        for yy in range(y_lo, y_hi):
            for xx in range(x_lo, x_hi):
                if labels[yy, xx] != lab:
                    continue
                best, s_at, side_at = 1e9, 0.0, 0.0
                k_at, t_at = 0, 0.0
                for k in range(n - 1):
                    ax, ay = px[k], py[k]
                    bx, by = px[k + 1] - ax, py[k + 1] - ay
                    ll = bx * bx + by * by + 1e-9
                    t = ((xx - ax) * bx + (yy - ay) * by) / ll
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                    qx, qy = xx - (ax + t * bx), yy - (ay + t * by)
                    d = qx * qx + qy * qy
                    if d < best:
                        best = d
                        s_at = (acc[k] + t * math.sqrt(ll)) / total
                        side_at = bx * qy - by * qx
                        k_at, t_at = k, t
                d = math.sqrt(best)
                # width: a quick swell at the start, a slow taper to the end
                wd = r * min(1.0, 0.35 + s_at * 6.0) * (1.0 - 0.45 * s_at * s_at)
                if d >= wd:
                    continue
                v = d / wd
                v = v if side_at >= 0 else -v
                bi = int((v * 0.5 + 0.5) * (BRISTLES - 1) + 0.5)
                bv = bristle[bi]
                a = opacity * min(1.0, (wd - d))
                if s_at > dry_from:
                    # a dry tail: the thin bristles run out of paint first
                    if bv < (s_at - dry_from) / (1.0 - dry_from) * 0.95:
                        continue
                shade = 1.0 + 0.10 * (bv - 0.5)
                for c in range(3):
                    col = pc[k_at, c] + t_at * (pc[k_at + 1, c] - pc[k_at, c])
                    col = (1.0 - keep) * col + keep * target[yy, xx, c]
                    canvas[yy, xx, c] += a * (col * shade - canvas[yy, xx, c])
                thick = (0.35 + bv) * (1.0 - 0.5 * abs(v)) * math.sqrt(r)
                relief[yy, xx] += a * (thick - relief[yy, xx])


def run(colour, depth, normal, ids, up, args):
    t0 = time.time()
    labels, radius, dist, n = parts(depth, ids)
    part_radius = radius[labels]
    part_radius = np.where(ids > 0, np.minimum(part_radius, args.object_radius), part_radius).astype(np.float32)
    print(f"{n} parts between outlines ({time.time() - t0:.0f} s)")
    colour, shifts = settle(colour, labels, ids, n)
    for name, dx, dy, px_n in shifts:
        print(f"  {name} ({px_n} px) takes its colour from {dx:+d}, {dy:+d}")
    target = pulled(colour, dist, part_radius).astype(np.float32)
    broad, fine = directions(normal, up, target, args.seed)

    # underpainting: each part in its mean colour
    idx = np.arange(n + 1)
    canvas = np.stack([ndi.mean(target[:, :, c], labels, idx)[labels] for c in range(3)], 2).astype(np.float32)
    relief = np.zeros(depth.shape, np.float32)
    # the widest brush a part takes: one that fits inside it
    radii = [r * args.scale for r in RADII]
    coarsest = np.full(depth.shape, len(radii) - 1, np.int32)
    for li in range(len(radii) - 1, -1, -1):
        coarsest[part_radius >= 0.9 * radii[li]] = li
    rng = np.random.default_rng(args.seed)
    for li, r in enumerate(radii):
        pts = starts(canvas, target, part_radius, r, li, coarsest, args.threshold, args.calm, rng)
        t1 = time.time()
        if len(pts):
            dirx, diry = fine if li >= FINE_FROM else broad
            paint(canvas, relief, target, labels, dirx, diry, pts, np.float32(r), LENGTHS[li], TOLERANCE[li], li >= FINE_FROM, args.keep if li < FINE_FROM else 0.5 * args.keep, args.opacity, args.seed + li)
        print(f"brush {r:5.1f} px: {len(pts):6d} strokes ({time.time() - t1:.0f} s)")
    # the relief of the paint, lit from the upper left
    hy, hx = np.gradient(ndi.gaussian_filter(relief, 0.7))
    light = 1.0 + args.relief * np.clip(-(hx + hy), -1.5, 1.5)
    return np.clip(canvas * light[:, :, None], 0.0, 1.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("colour", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--location", default=None)
    ap.add_argument("--scale", type=float, default=1.0, help="all brush sizes times this")
    ap.add_argument("--threshold", type=float, default=0.05, help="colour error a finer brush has to see before it paints")
    ap.add_argument("--calm", type=float, default=0.7, help="how strongly large parts refuse fine brushes (0 = not at all)")
    ap.add_argument("--object-radius", type=float, default=14.0, help="hotspot objects count as parts of at most this radius, so they get fine brushes")
    ap.add_argument("--keep", type=float, default=0.55, help="how much of the colour picture's own texture shows inside a stroke, 0..1")
    ap.add_argument("--opacity", type=float, default=0.92)
    ap.add_argument("--relief", type=float, default=0.10, help="strength of the light on the paint's relief")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    depth, normal, ids, up = load(args.location)
    h, w = depth.shape
    colour = np.asarray(Image.open(args.colour).convert("RGB").resize((w, h), Image.LANCZOS), np.float32) / 255.0
    out = run(colour, depth, normal, ids, up, args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((out * 255).round().astype(np.uint8)).save(args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
