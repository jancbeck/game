#!/usr/bin/env python3
"""Measurements for the edit_ track: how far does an edited or relit plate move away from
the master painting, and do the master's layer alphas still fit it?

    edit_tools.py diff RESULT [--mask MASK.png]      per-pixel difference, rings around the mask
    edit_tools.py geo RESULT [RESULT ...]            edge alignment, per-layer outline fit, detail
    edit_tools.py floor                              JPEG re-encode noise floor of the master

All differences are the mean absolute RGB difference per pixel on a 0..255 scale."""
import argparse, io, json, pathlib, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
MASTER = OUT / "master_a_0.jpg"
LAYERS = {"inn": 3, "gallery": 4, "cart": 6, "tree": 8}
W, H = 2560, 1440


def load(path, size=(W, H)):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32)


def lum(a):
    return a @ np.array([0.299, 0.587, 0.114], np.float32)


def alpha(layer):
    return np.asarray(Image.open(OUT / f"dec_all_{layer}.png").convert("RGBA"))[..., 3] > 128


# ---------------------------------------------------------------- per-pixel difference
RINGS = [(0, 4), (4, 16), (16, 64), (64, 256), (256, 4000)]


def diff_stats(res, ref, mask=None):
    """mask: bool, True = the region that was allowed to change."""
    d = np.abs(res - ref).mean(2)
    out = {}
    keep = np.ones(d.shape, bool) if mask is None else ~mask
    o = d[keep]
    out["outside"] = dict(mean=float(o.mean()), over8=float((o > 8).mean() * 100),
                          over20=float((o > 20).mean() * 100), p99=float(np.percentile(o, 99)),
                          max=float(o.max()))
    if mask is not None:
        i = d[mask]
        out["inside"] = dict(mean=float(i.mean()), over8=float((i > 8).mean() * 100),
                             over20=float((i > 20).mean() * 100))
        dist = ndi.distance_transform_edt(~mask)
        rings = []
        for a, b in RINGS:
            sel = (dist > a) & (dist <= b)
            if sel.any():
                rings.append(dict(ring=f"{a}-{b}px", mean=float(d[sel].mean()),
                                  over8=float((d[sel] > 8).mean() * 100),
                                  over20=float((d[sel] > 20).mean() * 100)))
        out["rings"] = rings
        far = dist[(d > 20) & keep]
        out["reach_over20_px"] = dict(p50=float(np.median(far)) if far.size else 0,
                                      p99=float(np.percentile(far, 99)) if far.size else 0,
                                      max=float(far.max()) if far.size else 0)
    return out, d


# ---------------------------------------------------------------- edges and geometry
def gradmag(a, sigma=1.0):
    """Gradient magnitude of log luminance: mostly independent of exposure."""
    l = np.log(ndi.gaussian_filter(lum(a), sigma) + 12.0)
    return np.hypot(ndi.sobel(l, 0), ndi.sobel(l, 1))


def edge_map(a, pct):
    g = gradmag(a)
    return g > np.percentile(g, pct)


def shift(a, dx, dy):
    return np.roll(np.roll(a, dy, 0), dx, 1)


def best_offset(gm, gr, r=8, win=None):
    """Offset (dx, dy) of the result against the master that maximises the correlation of
    the two gradient images, with a parabolic sub-pixel estimate. Positive dx = result
    content sits to the right."""
    if win is not None:
        x0, y0, x1, y1 = win
    else:
        x0, y0, x1, y1 = r, r, gm.shape[1] - r, gm.shape[0] - r
    x0, y0 = max(x0, r), max(y0, r)
    x1, y1 = min(x1, gm.shape[1] - r), min(y1, gm.shape[0] - r)
    a = gm[y0:y1, x0:x1]
    a = (a - a.mean()) / (a.std() + 1e-6)
    sc = np.zeros((2 * r + 1, 2 * r + 1), np.float32)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            b = gr[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
            b = (b - b.mean()) / (b.std() + 1e-6)
            sc[dy + r, dx + r] = (a * b).mean()
    iy, ix = np.unravel_index(sc.argmax(), sc.shape)

    def sub(v, i):
        if 0 < i < len(v) - 1:
            den = v[i - 1] - 2 * v[i] + v[i + 1]
            return float(0.5 * (v[i - 1] - v[i + 1]) / den) if den else 0.0
        return 0.0
    return (ix - r + sub(sc[iy], ix), iy - r + sub(sc[:, ix], iy), float(sc[iy, ix]),
            float(sc[r, r]))


def edge_align(M, R):
    """Share of the master's strong edge pixels that have a result edge within 1 and 2 px."""
    gm, gr = gradmag(M), gradmag(R)
    dx, dy, peak, at0 = best_offset(gm, gr, 8)
    em = gm > np.percentile(gm, 92)
    er = gr > np.percentile(gr, 86)
    out = dict(offset=(round(float(dx), 2), round(float(dy), 2)), ncc_peak=round(peak, 3), ncc_at0=round(at0, 3))
    for k in (0, 1, 2):
        near = ndi.binary_dilation(er, iterations=k) if k else er
        out[f"within{k}"] = float((em & near).sum() / em.sum() * 100)
    # the same after moving the result by its best whole-pixel offset
    er2 = shift(er, -round(dx), -round(dy))
    out["within1_shifted"] = float((em & ndi.binary_dilation(er2, iterations=1)).sum() / em.sum() * 100)
    return out, gm, gr


def tile_offsets(gm, gr, tw=320, th=240, r=8):
    rows = []
    for y in range(0, H, th):
        row = []
        for x in range(0, W, tw):
            dx, dy, peak, _ = best_offset(gm, gr, r, (x, y, x + tw, y + th))
            row.append((round(float(dx), 1), round(float(dy), 1), round(peak, 2)))
        rows.append(row)
    return rows


def outline_fit(gr, al, r=6):
    """Mean result gradient sampled on the alpha outline, for every shift of the outline.
    Returns the shift where the outline sits on the strongest edges, and how much of the
    peak score is left at shift 0 (1.0 = the outline still sits on the object's edge)."""
    line = al ^ ndi.binary_erosion(al, iterations=2)
    ys, xs = np.where(line)
    ok = (ys > r) & (ys < H - r - 1) & (xs > r) & (xs < W - r - 1)
    ys, xs = ys[ok], xs[ok]
    sc = np.zeros((2 * r + 1, 2 * r + 1))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            sc[dy + r, dx + r] = gr[ys + dy, xs + dx].mean()
    iy, ix = np.unravel_index(sc.argmax(), sc.shape)
    return dict(best=(int(ix - r), int(iy - r)), at0_of_peak=round(float(sc[r, r] / sc.max()), 3))


def detail(a):
    """Fine detail against medium detail of luminance: falls when a picture gets soft."""
    l = np.log(lum(a) + 12.0)
    fine = l - ndi.gaussian_filter(l, 1.2)
    mid = ndi.gaussian_filter(l, 1.2) - ndi.gaussian_filter(l, 5)
    return float(fine.std() / (mid.std() + 1e-6)), float(fine.std())


def geo_report(path, M=None, gm=None):
    M = load(MASTER) if M is None else M
    R = load(path)
    ea, gm, gr = edge_align(M, R)
    rep = dict(file=str(path), size=Image.open(path).size, edge=ea, layers={}, detail=detail(R))
    for name, li in LAYERS.items():
        al = alpha(li)
        ys, xs = np.where(al)
        win = (xs.min() - 16, ys.min() - 16, xs.max() + 16, ys.max() + 16)
        dx, dy, peak, at0 = best_offset(gm, gr, 8, win)
        of = outline_fit(gr, al)
        rep["layers"][name] = dict(offset=(round(float(dx), 2), round(float(dy), 2)), ncc=round(peak, 3),
                                   outline_best=of["best"], outline_at0=of["at0_of_peak"])
    rep["tiles"] = tile_offsets(gm, gr)
    return rep


def fmt_geo(rep):
    e = rep["edge"]
    s = (f"{pathlib.Path(rep['file']).name}: size {rep['size']}, global offset {e['offset']}, "
         f"ncc {e['ncc_peak']}, master edges with a result edge: same px {e['within0']:.1f} %, "
         f"within 1 px {e['within1']:.1f} %, within 2 px {e['within2']:.1f} %; "
         f"detail fine/mid {rep['detail'][0]:.3f}\n")
    for n, l in rep["layers"].items():
        s += (f"   {n:8s} offset {l['offset']}, ncc {l['ncc']}, outline best shift {l['outline_best']}, "
              f"outline score at 0 = {l['outline_at0']} of peak\n")
    t = np.array([[c[:2] for c in row] for row in rep["tiles"]])
    mag = np.hypot(t[..., 0], t[..., 1])
    s += f"   tile offsets (320x240): median {np.median(mag):.2f} px, max {mag.max():.1f} px, tiles over 1 px: {(mag > 1).sum()}/{mag.size}\n"
    return s


# ---------------------------------------------------------------- pictures
MAGENTA = np.array([255, 0, 255], np.float32)


def cut(R, al, inverse=False):
    """Result seen through the master's alpha on magenta; inverse: the object punched out."""
    m = ~al if inverse else al
    out = np.where(m[..., None], R, MAGENTA)
    return out.astype(np.uint8)


def crop2x(arr, box, scale=2):
    im = Image.fromarray(arr.astype(np.uint8)).crop(box)
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST)


def strip(images, labels=None, cols=None, pad=6, bg=(24, 24, 24), maxw=1600):
    from PIL import ImageDraw
    cols = cols or len(images)
    rows = -(-len(images) // cols)
    w, h = images[0].size
    lab = 22 if labels else 0
    sheet = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + lab + pad) + pad), bg)
    dr = ImageDraw.Draw(sheet)
    for k, im in enumerate(images):
        x = pad + (k % cols) * (w + pad)
        y = pad + (k // cols) * (h + lab + pad)
        if labels:
            dr.text((x + 2, y + 4), labels[k], fill=(235, 235, 235))
        sheet.paste(im, (x, y + lab))
    if sheet.width > maxw:
        sheet = sheet.resize((maxw, round(sheet.height * maxw / sheet.width)), Image.LANCZOS)
    return sheet


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["diff", "geo", "floor"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--mask")
    ap.add_argument("--json")
    a = ap.parse_args()
    M = load(MASTER)
    if a.cmd == "floor":
        for q in (95, 90, 85, 75):
            buf = io.BytesIO()
            Image.open(MASTER).save(buf, "JPEG", quality=q)
            st, _ = diff_stats(load(io.BytesIO(buf.getvalue())), M)
            print(f"re-encode q{q}: {st['outside']}")
    elif a.cmd == "diff":
        mask = None
        if a.mask:
            mask = np.asarray(Image.open(a.mask).convert("L").resize((W, H), Image.NEAREST)) > 128
        for f in a.files:
            st, _ = diff_stats(load(f), M, mask)
            print(f, json.dumps(st, indent=1))
    else:
        reps = []
        for f in a.files:
            rep = geo_report(f, M)
            reps.append(rep)
            print(fmt_geo(rep))
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps(reps, indent=1))
