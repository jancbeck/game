#!/usr/bin/env python3
"""Where the figure may stand, derived from the scene and never drawn by hand.

    python3 walkmask.py [scene dir, default page]      -> <scene>/layers/walk.json (+ walk_view.png)

A zone of scene.json is a rectangle in plan with a height. This script lays a grid of 0.125 m over
every zone and closes cells by five rules, in this order:

  1. authored   the blocks written in the zone (kept for compatibility)
  2. boxes      every face of the box model that is lower than a head above the zone's floor:
                a level face fills its outline, a standing face draws its foot line
  3. paint      every pixel of every layer matte whose proxy depth puts it lower than a head above
                the floor, dropped straight down. This is what makes a painted cart shaft, a wider
                fountain ring or a moved prop solid: the paint says where, the proxy how far.
     Rules 2 and 3 are then grown by the figure's radius plus a margin (larger for props).
  4. audit      a figure is stood on every cell that is still free and compared with every layer
                the way the page's occlusion does. If a share of its pixels overlaps a matte at a
                distance that is neither clearly in front nor clearly behind, the page could draw
                it wrongly there, so the cell is closed. (Zones with a fixed order, e.g. a stair
                behind its parapet, are exempt: zone_rules in layers.json.)
  5. width      what is left is opened with a disc: gaps narrower than MIN_WIDTH close.
"""
import base64, json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw

CELL = 0.125
FIG_R, FIG_H = 0.22, 1.8
GROW_ARCH, GROW_PROP = FIG_R + 0.08, FIG_R + 0.30
AMBIG_M, AMBIG_SHARE = 0.30, 0.03       # metres of depth that count as "not clearly in front or behind"; share of the figure
MIN_WIDTH = 1.4
PROPS_DEFAULT = {"fountain", "cart", "jars", "tree", "awning", "screen"}   # for layers.json files without "h"


def disc(r_cells):
    n = int(math.ceil(r_cells))
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
    return (xx * xx + yy * yy) <= r_cells * r_cells + 1e-6


def dilate(m, k):
    out = np.zeros_like(m)
    n = k.shape[0] // 2
    p = np.pad(m, n)
    for dy in range(k.shape[0]):
        for dx in range(k.shape[1]):
            if k[dy, dx]:
                out |= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def main(scene_dir):
    S = pathlib.Path(scene_dir)
    scene = json.loads((S / "geo" / "scene.json").read_text())
    cfg = json.loads((S / "layers" / "layers.json").read_text())
    W, H = scene["size"]
    cam = scene["camera"]
    e, yw = math.radians(cam["elev_deg"]), math.radians(cam["yaw_deg"])
    CE, SE, CY, SY, ppm = math.cos(e), math.sin(e), math.cos(yw), math.sin(yw), cam["px_per_m"]
    near, far = cam["depth_near"], cam["depth_far"]

    def project(x, y, z):
        sx, dh = x * CY + y * SY, -x * SY + y * CY
        return (sx - cam["sx0"]) * ppm, H - (dh * SE + z * CE - cam["su0"]) * ppm, dh * CE - z * SE

    # layers at full frame size: matte and proxy depth
    layers = []
    for L in cfg["layers"]:
        a = np.zeros((H, W), np.uint8); t = np.full((H, W), np.inf, np.float32)
        al = np.asarray(Image.open(S / L["file"]).convert("RGBA"))[..., 3]
        d = np.asarray(Image.open(S / L["depth"]).convert("RGB")).astype(np.float32)
        a[L["y"]:L["y"] + L["h_px"] if "h_px" in L else L["y"] + al.shape[0], L["x"]:L["x"] + al.shape[1]] = al
        t[L["y"]:L["y"] + al.shape[0], L["x"]:L["x"] + al.shape[1]] = near + (d[..., 0] * 256 + d[..., 1]) / 65535 * (far - near)
        prop = (L.get("height") is not None) if "height" in L else (L["name"] in PROPS_DEFAULT)
        layers.append({"name": L["name"], "a": a, "t": t, "prop": prop})
    prop_of = {L["name"]: L["prop"] for L in layers}

    # rule 3 input: every matte pixel as a world point
    votes = []
    for L in layers:
        ys, xs = np.nonzero(L["a"] > 128)
        t = L["t"][ys, xs]
        sx, su = xs / ppm + cam["sx0"], (H - ys) / ppm + cam["su0"]
        dh, z = su * SE + t * CE, su * CE - t * SE
        votes.append((L["prop"], sx * CY - dh * SY, sx * SY + dh * CY, z))

    rules = cfg.get("zone_rules", {})
    out, stats = {}, {}
    view = Image.new("RGBA", (W, H), (0, 0, 0, 0)); vd = ImageDraw.Draw(view)
    for zn, Z in scene["zones"].items():
        x0, x1, y0, y1 = Z["rect"]
        nx, ny = int(round((x1 - x0) / CELL)) + 1, int(round((y1 - y0) / CELL)) + 1
        gx, gy = np.meshgrid(x0 + np.arange(nx) * CELL, y0 + np.arange(ny) * CELL)

        def floor(x, y):
            if "ramp" not in Z:
                return np.full(np.shape(x), Z["z"], np.float32)
            ax, a0, z0, a1, z1 = Z["ramp"]
            a = x if ax == "x" else y
            return z0 + np.clip((a - a0) / (a1 - a0), 0, 1) * (z1 - z0)
        zf = floor(gx, gy)
        cell = lambda x, y: (np.round((x - x0) / CELL).astype(int), np.round((y - y0) / CELL).astype(int))

        authored = np.zeros((ny, nx), bool)
        for b in Z.get("blocks", []):
            if "circle" in b:
                authored |= np.hypot(gx - b["circle"][0], gy - b["circle"][1]) < b["circle"][2] - FIG_R
            else:
                r = b["rect"]; authored |= (gx > r[0]) & (gx < r[1]) & (gy > r[2]) & (gy < r[3])

        arch = np.zeros((ny, nx), bool); prop = np.zeros((ny, nx), bool)
        # rule 2: the box model's faces
        for lay, pts in scene.get("faces", []):
            if lay == "plate":
                continue
            P = np.array(pts)
            c = P.mean(0); zfl = float(floor(np.array(c[0]), np.array(c[1])))
            if P[:, 2].min() - zfl >= FIG_H + 0.1 or P[:, 2].max() - zfl <= 0.12:
                continue
            if P[:, 0].max() < x0 - 1 or P[:, 0].min() > x1 + 1 or P[:, 1].max() < y0 - 1 or P[:, 1].min() > y1 + 1:
                continue
            im = Image.new("1", (nx, ny)); d = ImageDraw.Draw(im)
            poly = [((p[0] - x0) / CELL, (p[1] - y0) / CELL) for p in pts]
            if np.ptp(P[:, 2]) < 1e-6:
                d.polygon(poly, fill=1, outline=1)
            else:
                d.line(poly + poly[:1], fill=1)
            (prop if prop_of.get(lay, lay in PROPS_DEFAULT) else arch).__ior__(np.array(im, bool))
        # rule 3: the paint
        for is_prop, vx, vy, vz in votes:
            m = (vx > x0 - 1) & (vx < x1 + 1) & (vy > y0 - 1) & (vy < y1 + 1)
            if not m.any():
                continue
            vx, vy, vz = vx[m], vy[m], vz[m]
            rel = vz - floor(vx, vy)
            k = (rel > 0.12) & (rel < FIG_H + 0.1)
            ci, cj = cell(vx[k], vy[k])
            ok = (ci >= 0) & (ci < nx) & (cj >= 0) & (cj < ny)
            cnt = np.zeros((ny, nx), np.int32); np.add.at(cnt, (cj[ok], ci[ok]), 1)
            (prop if is_prop else arch).__ior__(cnt >= 6)        # six matte pixels in a cell of about 80: not a stray edge
        solid = authored | dilate(arch, disc(GROW_ARCH / CELL)) | dilate(prop, disc(GROW_PROP / CELL))

        # rule 4: the audit. A capsule figure on every free cell, tested like the page tests it.
        audit = np.zeros((ny, nx), bool)
        if zn not in rules:
            fx, fy, ft = project(gx, gy, zf)
            amb = np.zeros((ny, nx), np.float32); tot = 0
            for h in np.arange(0.05, FIG_H, 0.1):
                half = 0.20 if h < 1.5 else 0.12
                for w in np.arange(-half, half + 1e-6, 0.08):
                    px = np.clip(np.round(fx + w * ppm).astype(int), 0, W - 1)
                    py = np.clip(np.round(fy - h * CE * ppm).astype(int), 0, H - 1)
                    tf = ft - h * SE - 0.12
                    hit = np.zeros((ny, nx), bool)
                    for L in layers:
                        hit |= (L["a"][py, px] > 128) & (np.abs(L["t"][py, px] - tf) < AMBIG_M)
                    amb += hit; tot += 1
            audit = (amb / tot > AMBIG_SHARE) & ~solid
        blocked = solid | audit
        # rule 5: minimum width. The zone's own border does not count as a wall.
        n = int(math.ceil(MIN_WIDTH / 2 / CELL)) + 1
        free = np.pad(~blocked, n, constant_values=True)
        k = disc(MIN_WIDTH / 2 / CELL)
        opened = dilate(~dilate(~free, k), k)[n:-n, n:-n]
        narrow = ~blocked & ~opened
        blocked |= narrow
        out[zn] = {"x0": x0, "y0": y0, "cell": CELL, "nx": nx, "ny": ny,
                   "bits": base64.b64encode(np.packbits(blocked.ravel()).tobytes()).decode()}
        stats[zn] = {"cells": int(nx * ny), "authored": int(authored.sum()), "boxes_paint": int((solid & ~authored).sum()),
                     "audit": int(audit.sum()), "narrow": int(narrow.sum()), "free": int((~blocked).sum())}
        for cls, col in ((solid, (255, 70, 70, 150)), (audit, (255, 170, 0, 190)), (narrow, (190, 80, 255, 170))):
            for j, i in zip(*np.nonzero(cls)):
                p = project(gx[j, i], gy[j, i], float(zf[j, i]))
                vd.rectangle([p[0] - 3, p[1] - 2, p[0] + 3, p[1] + 2], fill=col)
    (S / "layers" / "walk.json").write_text(json.dumps({"cell": CELL, "zones": out, "stats": stats,
        "params": {"grow_arch": GROW_ARCH, "grow_prop": GROW_PROP, "ambig_m": AMBIG_M, "ambig_share": AMBIG_SHARE, "min_width": MIN_WIDTH}}))
    view.save(S / "layers" / "walk_view.png", optimize=True)
    for zn, s in stats.items():
        print(f"{zn:14} cells {s['cells']:6} authored {s['authored']:5} boxes+paint {s['boxes_paint']:5} audit {s['audit']:5} narrow {s['narrow']:5} free {s['free']:6}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent / "page")
