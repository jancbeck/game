#!/usr/bin/env python3
"""char track: measure the painted frames and cut the page sprites.

Every painted frame lies on its mannequin's canvas (864 x 1152, 560 px per metre, ground point
between the feet at 432, 950). All frames of all views are cut with ONE window around that ground
point and ONE scale, so nothing jumps when a frame or a view changes.
The idle is one painted standing frame per view; the breath is a small warp of the upper body."""
import json, math, sys
import numpy as np
from PIL import Image
import probe_mannequin as PM, probe_composite as C, char_mannequin as CM

PXM_OUT = 126.62                      # the scale of the earlier sprites
K = PXM_OUT / PM.PXM
SW, SH, CX, GY = 168, 236, 84, 204    # sprite size and the ground point inside it
IDLE_N, IDLE_FPS, WALK_FPS = 8, 2.5, 8.9
POSES = json.load(open("out/char_poses.json"))

def painted(v, n): return Image.open(f"out/char_{v}_{n}_0.png").convert("RGBA")

def cut(im):
    w, h = round(PM.W * K), round(PM.H * K)
    s = C.premult_resize(im, (w, h))
    out = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    out.paste(s, (CX - round(PM.W / 2 * K), GY - round(PM.FEET_Y * K)))
    return out

def breathe(im, ph):
    """Upper body rises and widens a little with the breath; below the belt nothing moves."""
    a = np.asarray(im).astype(np.float32); al = a[..., 3] > 127
    ys = np.where(al.any(1))[0]; top, bot = ys.min(), ys.max()
    belt = int(top + 0.50 * (bot - top)); s = 0.5 - 0.5 * math.cos(2 * math.pi * ph)
    ky, kx = 1 + 0.022 * s, 1 + 0.02 * s
    xs = np.where(al[top:belt].any(0))[0]; cx = (xs.min() + xs.max()) / 2
    up = im.crop((0, 0, im.width, belt))
    prem = np.asarray(up).astype(np.float32); prem[..., :3] *= prem[..., 3:] / 255
    up = Image.fromarray(prem.astype(np.uint8), "RGBA")
    # inverse map: output (x, y) <- input; fade the widening to zero at the belt so there is no step
    H = belt
    yy, xx = np.mgrid[0:H, 0:im.width].astype(np.float32)
    src_y = H - (H - yy) / ky
    fade = np.clip((H - yy) / (0.35 * H), 0, 1)
    src_x = cx + (xx - cx) / (1 + (kx - 1) * fade)
    arr = np.asarray(up).astype(np.float32)
    x0 = np.clip(np.floor(src_x).astype(int), 0, im.width - 2); y0 = np.clip(np.floor(src_y).astype(int), 0, H - 2)
    fx = np.clip(src_x - x0, 0, 1)[..., None]; fy = np.clip(src_y - y0, 0, 1)[..., None]
    o = (arr[y0, x0] * (1 - fx) * (1 - fy) + arr[y0, x0 + 1] * fx * (1 - fy) + arr[y0 + 1, x0] * (1 - fx) * fy + arr[y0 + 1, x0 + 1] * fx * fy)
    o[..., :3] = np.where(o[..., 3:] > 0, o[..., :3] * 255 / np.maximum(o[..., 3:], 1), 0)
    res = a.copy(); res[:H] = o
    return Image.fromarray(np.clip(res, 0, 255).astype(np.uint8), "RGBA")

def measure(v, n):
    """Is there a painted boot where each mannequin foot is? (A swapped leg order puts the feet elsewhere.)"""
    al = np.asarray(painted(v, n))[..., 3] > 127
    mk = np.asarray(Image.open(f"out/char_mann_{v}_{n}_mask.png")) > 127
    yy, xx = np.mgrid[0:PM.H, 0:PM.W]
    r = {}
    for s, f in POSES["frames"][f"char_mann_{v}_{n}"]["feet"].items():
        x, y = CM.screen(v, f["x"], f["y"], f["z"] + 0.045)
        d = (xx - x) ** 2 + (yy - y) ** 2 < 22 ** 2
        r[s] = round(float(al[d].mean()), 2)
    ys, xs = np.where(al); ym, xm = np.where(mk)
    r["height"] = int(ys.max() + 1 - ys.min()); r["mann_height"] = int(ym.max() + 1 - ym.min())
    r["low"] = int(ys.max()) - int(ym.max()); r["iou"] = round(float((al & mk).sum() / (al | mk).sum()), 2)
    p = np.asarray(painted(v, n)).astype(int); ck = al & (p[..., 1] > p[..., 0] + 6) & (p[..., 2] > p[..., 0])
    r["cloak_x"] = round(float((xx[ck].mean() - xs.mean()) / (xs.max() - xs.min())), 2) if ck.sum() > 500 else None
    f = POSES["frames"][f"char_mann_{v}_{n}"]["feet"]
    r["forward"] = "right" if f["right"]["y"] > f["left"]["y"] else "left"
    return r

def main():
    meta = {"note": "one scale and one window for every frame; the ground point between the feet is at (cx, ground_y) in every file",
            "px_per_m": PXM_OUT, "size": [SW, SH], "walk_fps": WALK_FPS, "idle_fps": IDLE_FPS, "stride_m": POSES["stride_m"], "views": {}}
    rows = {}
    import os
    for v in CM.VIEWS:
        os.makedirs(f"page/figure/walk_{v}", exist_ok=True); os.makedirs(f"page/figure/idle_{v}", exist_ok=True)
        walk, idle = [], []
        for k in range(CM.N):
            cut(painted(v, f"w{k}")).save(f"page/figure/walk_{v}/{k:02d}.png", optimize=True); walk.append(f"walk_{v}/{k:02d}.png")
            rows[f"{v}_w{k}"] = measure(v, f"w{k}")
        st = painted(v, "stand"); rows[f"{v}_stand"] = measure(v, "stand")
        for k in range(IDLE_N):
            cut(breathe(st, k / IDLE_N)).save(f"page/figure/idle_{v}/{k:02d}.png", optimize=True); idle.append(f"idle_{v}/{k:02d}.png")
        meta["views"][v] = {"ground_y": GY, "cx": CX, "walk": walk, "idle": idle}
    json.dump(meta, open("page/figure/sprites.json", "w"), indent=1)
    json.dump(rows, open("out/char_measure.json", "w"), indent=1)
    for n, r in rows.items(): print(n, r)

if __name__ == "__main__":
    main()
