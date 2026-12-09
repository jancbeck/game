#!/usr/bin/env python3
"""probe track: a mannequin (capsules, sphere head, box feet, 1.8 m) seen by the game's camera.

Orthographic, elevation 38 degrees as in blockout.py; the figure faces the camera exactly (yaw 0)
or is turned by 90/180/270 degrees. Sphere tracing of a signed distance field, numpy only.
    probe_mannequin.py            writes out/probe_mann_{front,back,left,right}.png and _mask.png
"""
import math, sys
import numpy as np
from PIL import Image

ELEV = math.radians(38)
W, H, PXM = 864, 1152, 560.0           # canvas and px per metre
FEET_Y = 950                          # screen row of the world origin (between the feet)
CE, SE = math.cos(ELEV), math.sin(ELEV)
FACING = {"front": 0, "left": 270, "back": 180, "right": 90}   # turn about z, degrees

def capsule(p, a, b, r):
    a, b = np.array(a, float), np.array(b, float)
    pa, ba = p - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - r

def sphere(p, c, r):
    return np.linalg.norm(p - np.array(c, float), axis=-1) - r

def rbox(p, c, half, rnd=0.0):
    q = np.abs(p - np.array(c, float)) - (np.array(half, float) - rnd)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - rnd

def parts(p):
    """Local frame: x = his right, y = forward, z = up. Right leg and left arm forward. Returns (distance, part id)."""
    R, L = 1, -1
    d = [
        (sphere(p, (0, 0.02, 1.67), 0.115), 1),                       # head
        (sphere(p, (0, 0.125, 1.655), 0.03), 1),                      # nose: marks the facing
        (capsule(p, (0, 0, 1.48), (0, 0.01, 1.58), 0.05), 1),         # neck
        (capsule(p, (-0.16, 0, 1.42), (0.16, 0, 1.42), 0.075), 2),    # shoulders
        (rbox(p, (0, 0, 1.19), (0.17, 0.105, 0.24), 0.06), 2),        # chest
        (capsule(p, (-0.09, 0, 0.95), (0.09, 0, 0.95), 0.10), 2),     # hips
        (capsule(p, (L * 0.235, 0, 1.42), (L * 0.25, 0.08, 1.14), 0.047), 3),      # left arm, forward
        (capsule(p, (L * 0.25, 0.08, 1.14), (L * 0.24, 0.20, 0.90), 0.042), 3),
        (sphere(p, (L * 0.24, 0.215, 0.86), 0.05), 1),
        (capsule(p, (R * 0.235, 0, 1.42), (R * 0.25, -0.07, 1.14), 0.047), 3),     # right arm, back
        (capsule(p, (R * 0.25, -0.07, 1.14), (R * 0.25, -0.15, 0.90), 0.042), 3),
        (sphere(p, (R * 0.25, -0.16, 0.86), 0.05), 1),
        (capsule(p, (R * 0.09, 0, 0.92), (R * 0.09, 0.17, 0.52), 0.072), 4),       # right leg, forward
        (capsule(p, (R * 0.09, 0.17, 0.52), (R * 0.09, 0.27, 0.10), 0.052), 4),
        (rbox(p, (R * 0.09, 0.33, 0.045), (0.05, 0.13, 0.045), 0.015), 5),
        (capsule(p, (L * 0.09, 0, 0.92), (L * 0.09, -0.07, 0.50), 0.072), 4),      # left leg, back
        (capsule(p, (L * 0.09, -0.07, 0.50), (L * 0.09, -0.27, 0.12), 0.052), 4),
        (rbox(p, (L * 0.09, -0.21, 0.045), (0.05, 0.13, 0.045), 0.015), 5),
    ]
    dist = np.stack([x[0] for x in d], -1)
    k = dist.argmin(-1)
    return dist.min(-1), np.array([x[1] for x in d])[k]

COL = {1: (0.78, 0.66, 0.56), 2: (0.80, 0.80, 0.78), 3: (0.70, 0.70, 0.69), 4: (0.62, 0.62, 0.62), 5: (0.36, 0.30, 0.26)}

def render(facing, elev=ELEV):
    ce, se = math.cos(elev), math.sin(elev)
    a = math.radians(FACING[facing]); ca, sa = math.cos(a), math.sin(a)
    px, py = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    sx, su = (px - W / 2) / PXM, (FEET_Y - py) / PXM
    right, up, view = np.array([1.0, 0, 0]), np.array([0, se, ce]), np.array([0, ce, -se])
    o = sx[..., None] * right + su[..., None] * up - 4.0 * view
    def local(q):          # world -> figure frame. Facing 0: his forward is world -y, his right is world -x.
        x, y, z = q[..., 0], q[..., 1], q[..., 2]
        xr, yr = x * ca + y * sa, -x * sa + y * ca
        return np.stack([-xr, -yr, z], -1)
    t = np.zeros((H, W)); hit = np.zeros((H, W), bool)
    box = (np.abs(sx) < 0.62) & (su > -0.45) & (su < 1.65)          # nothing of the figure lies outside
    idx = np.flatnonzero(box); of = o.reshape(-1, 3); tf = t.reshape(-1); hf = hit.reshape(-1)
    tf[~box.reshape(-1)] = 9
    for _ in range(120):
        if len(idx) == 0: break
        d, _ = parts(local(of[idx] + tf[idx, None] * view))
        done = d < 0.0015
        hf[idx[done]] = True
        tf[idx] += np.where(done, 0, np.maximum(d, 0.001))
        idx = idx[~done & (tf[idx] < 8)]
    hit &= t < 8
    p = o + t[..., None] * view
    d0, pid = parts(local(p)); e = 0.002
    n = np.stack([parts(local(p + np.array(v) * e))[0] - d0 for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    light = np.array([-0.45, -0.55, 0.70]); light /= np.linalg.norm(light)
    sh = 0.50 + 0.50 * np.clip(n @ light, 0, 1)
    col = np.array([COL[i] for i in range(1, 6)])[np.clip(pid, 1, 5) - 1] * sh[..., None]
    img = np.where(hit[..., None], col, 0.55)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8), hit, t

def landmarks(facing, elev=ELEV):
    """Screen positions (px) of some body points, for measuring."""
    ce, se = math.cos(elev), math.sin(elev)
    a = math.radians(FACING[facing]); ca, sa = math.cos(a), math.sin(a)
    pts = {"head_top": (0, 0.02, 1.785), "head_centre": (0, 0.02, 1.67), "r_toe": (0.09, 0.46, 0), "l_heel": (-0.09, -0.34, 0),
           "r_foot": (0.09, 0.33, 0), "l_foot": (-0.09, -0.21, 0), "r_shoulder": (0.235, 0, 1.42), "l_shoulder": (-0.235, 0, 1.42)}
    out = {}
    for k, (r, f, z) in pts.items():
        xr, yr = -r, -f                       # facing 0 in world
        x, y = xr * ca - yr * sa, xr * sa + yr * ca
        out[k] = (W / 2 + x * PXM, FEET_Y - (y * se + z * ce) * PXM)
    return out

if __name__ == "__main__":
    for f in FACING:
        img, hit, _ = render(f)
        Image.fromarray(img).save(f"out/probe_mann_{f}.png")
        Image.fromarray((hit * 255).astype(np.uint8)).save(f"out/probe_mann_{f}_mask.png")
        ys, xs = np.where(hit)
        print(f, "box", xs.min(), ys.min(), xs.max() + 1, ys.max() + 1, "height", ys.max() + 1 - ys.min(), {k: tuple(round(v) for v in p) for k, p in landmarks(f).items()})
