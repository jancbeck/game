#!/usr/bin/env python3
"""probe track: compare the model's maps with the decomposed layers and the blockout."""
import json, math, sys
import numpy as np
from PIL import Image, ImageFilter
W, H = 2560, 1440
NAMES = {1: "shop", 2: "awning", 3: "inn", 4: "gallery_front", 5: "official", 6: "cart", 7: "fountain", 8: "tree", 9: "amphorae"}
PAL = {0: (0, 0, 0), 1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 0, 255), 4: (0, 255, 255), 5: (255, 0, 255),
       6: (255, 128, 0), 7: (0, 255, 0), 8: (128, 0, 255), 9: (255, 255, 255)}

def truth_labels():
    lab = np.zeros((H, W), np.uint8)
    for i in range(1, 10):                       # back to front: the later layer wins
        al = np.asarray(Image.open(f"out/dec_all_{i}.png"))[..., 3]
        lab[al > 127] = i
    return lab

def dilate(m, n=1):
    im = Image.fromarray((m * 255).astype(np.uint8))
    for _ in range(n):
        im = im.filter(ImageFilter.MaxFilter(3))
    return np.asarray(im) > 127

def edge(m):
    e = np.zeros_like(m)
    e[:, 1:] |= m[:, 1:] != m[:, :-1]; e[1:, :] |= m[1:, :] != m[:-1, :]
    return e

def edge_dist(a, b, cap=24):
    """Chessboard distance from every edge pixel of a to the nearest edge pixel of b (capped)."""
    ea, eb = edge(a), edge(b)
    d = np.full(a.shape, cap, np.int16); cur = eb.copy(); d[cur] = 0
    for k in range(1, cap):
        nxt = dilate(cur); d[nxt & ~cur] = k; cur = nxt
    return d[ea]

def iou(a, b):
    return (a & b).sum() / max(1, (a | b).sum())

def best_shift(a, b, r=4):
    best = (0, 0, iou(a, b))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            s = np.roll(np.roll(b, dy, 0), dx, 1); v = iou(a, s)
            if v > best[2] + 1e-6: best = (dx, dy, v)
    return best

def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(np.float64); rb = np.argsort(np.argsort(b)).astype(np.float64)
    return float(np.corrcoef(ra, rb)[0, 1])

def seg():
    T = truth_labels()
    S = np.asarray(Image.open("out/probe_map_seg_0.jpg").convert("RGB"), np.int32)
    pal = np.array([PAL[i] for i in range(10)], np.int32)
    d = ((S[:, :, None, :] - pal[None, None]) ** 2).sum(-1)
    P = d.argmin(-1).astype(np.uint8)
    impure = (np.sqrt(d.min(-1)) > 60).mean() * 100
    print(f"seg map: {impure:.2f} % of pixels farther than 60/255 from every listed colour")
    rows = []
    for i in range(1, 10):
        a, b = T == i, P == i
        ys, xs = np.where(a | b); y0, y1, x0, x1 = max(0, ys.min() - 30), ys.max() + 30, max(0, xs.min() - 30), xs.max() + 30
        aa, bb = a[y0:y1, x0:x1], b[y0:y1, x0:x1]
        dx, dy, v = best_shift(aa, bb)
        d1, d2 = edge_dist(aa, bb), edge_dist(bb, aa)
        rows.append((NAMES[i], iou(aa, bb), v, dx, dy, d1.mean(), np.percentile(d1, 50), np.percentile(d1, 95), (d1 <= 1).mean() * 100, d2.mean(), np.percentile(d2, 95)))
        print("%-14s IoU %.3f  best shift (%+d,%+d) IoU %.3f  truth edge -> map edge: mean %.1f px, median %.0f, p95 %.0f, within 1 px %.0f %%  | map edge -> truth: mean %.1f, p95 %.0f"
              % (NAMES[i], rows[-1][1], dx, dy, v, *rows[-1][5:]))
    Image.fromarray(P).save("out/probe_map_seg_labels.png")
    Image.fromarray(T).save("out/probe_truth_labels.png")
    return T, P

def depth_truth():
    d = np.asarray(Image.open("page/geo/depth.png").convert("RGB"), np.float64)
    t01 = (d[..., 0] * 256 + d[..., 1]) / 65535
    t = t01 * 90 - 30
    py = np.arange(H)[:, None] + 0.5
    CE, SE = math.cos(math.radians(38)), math.sin(math.radians(38))
    su = (H - py) / 73.0 + SE * -5.5
    z = su * CE - t * SE
    return t, z

def depth():
    t, z = depth_truth()
    ids = np.asarray(Image.open("page/geo/ids.png"))
    sc = json.load(open("page/geo/scene.json")); idn = {v["id"]: k for k, v in sc["objects"].items()}
    out = {}
    for name, truth, sign in (("depth", t, -1), ("height", z, 1)):
        m = np.asarray(Image.open(f"out/probe_map_{name}_0.jpg").convert("L"), np.float64)
        ys, xs = np.mgrid[4:H:7, 4:W:7]
        a, b = m[ys, xs].ravel(), sign * truth[ys, xs].ravel()
        print(f"{name} map vs blockout: Spearman rank correlation over the frame {spearman(a, b):.3f}, Pearson {np.corrcoef(a, b)[0, 1]:.3f}")
        for i in sorted(idn):
            sel = ids[ys, xs].ravel() == i
            if sel.sum() > 200:
                print(f"   {idn[i]:<12} n={sel.sum():6d}  Spearman {spearman(a[sel], b[sel]):+.3f}")
        # fit grey = f(truth) monotone by rank mapping, error picture in truth units
        order = np.argsort(a); grid = np.linspace(0, len(a) - 1, 256).astype(int)
        gx, gy = a[order][grid], np.sort(b)[grid]          # grey value -> truth value by rank
        gx = gx + np.arange(256) * 1e-9
        pred = np.interp(m, gx, gy)
        err = pred - sign * truth
        print(f"   after rank mapping: median abs error {np.median(np.abs(err)):.2f} m, p90 {np.percentile(np.abs(err), 90):.2f} m, share over 1 m {100 * (np.abs(err) > 1).mean():.1f} %")
        out[name] = (m, sign * truth, err)
    return out, ids

if __name__ == "__main__":
    seg(); depth()
