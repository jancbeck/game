#!/usr/bin/env python3
"""char track: the mannequin of probe_mannequin.py, posed through a walk cycle and a stand.

    char_mannequin.py        writes out/char_mann_<view>_w<k>.png (k = 0..7), out/char_mann_<view>_stand.png,
                             their _mask.png and out/char_poses.json (where the feet are, which is forward)

Local frame: x = his right, y = forward, z = up. Phase 0: right heel strikes in front. Phase 0.5:
the left heel does. A leg on the ground moves back at walking speed, so the figure does not slide
when the page moves it STRIDE metres per cycle."""
import json, math
import numpy as np
from PIL import Image
import probe_mannequin as PM

VIEWS = ("front", "back", "left", "right")
N = 8
HIP_SWING = 0.44            # rad, forward and back
THIGH, SHIN, ANKLE = 0.42, 0.42, 0.09
STRIDE = 4 * THIGH * 2 * math.sin(HIP_SWING) * 0.5 * 1.0   # set below from the real foot travel


def leg(side, ph):
    """Joint positions of one leg with the hip at height 0. ph: this leg's phase, 0 = heel strike in front."""
    if ph < 0.5:                                   # stance: forward to back, knee nearly straight
        u = ph / 0.5
        a = HIP_SWING * math.cos(math.pi * u)
        k = 0.10 + 0.16 * math.sin(math.pi * u) * (1 - u)
    else:                                          # swing: back to forward, knee folds and opens
        u = (ph - 0.5) / 0.5
        a = -HIP_SWING * math.cos(math.pi * u)
        k = 0.10 + 1.05 * math.sin(math.pi * u) ** 1.3 * (1 - 0.35 * u)
    hip = np.array([side * 0.09, 0.0, 0.0])
    knee = hip + THIGH * np.array([0, math.sin(a), -math.cos(a)])
    ank = knee + SHIN * np.array([0, math.sin(a - k), -math.cos(a - k)])
    return hip, knee, ank


def pose(kind, k=0):
    """All capsules of the figure for one frame: list of (shape, args, part id) and foot data."""
    R, L = 1, -1
    if kind == "walk":
        ph = k / N
        legs = {R: leg(R, ph), L: leg(L, (ph + 0.5) % 1)}
        low = min(legs[R][2][2], legs[L][2][2])
        hz = ANKLE - low                                     # the lower ankle stands on the ground
        sw = 0.42 * math.cos(2 * math.pi * ph)               # arms against the legs: right arm back when right leg is forward
        arm = {R: -sw, L: sw}
        lean = 0.03
    else:
        legs = {}
        for s in (R, L):
            hip = np.array([s * 0.10, 0.0, 0.0])
            legs[s] = (hip, hip + np.array([s * 0.01, 0.02, -THIGH]), hip + np.array([s * 0.02, 0.0, -THIGH - SHIN + 0.003]))
        hz = ANKLE - legs[R][2][2]
        arm = {R: 0.04, L: 0.04}
        lean = 0.0
    up = hz - 0.92                                           # the old mannequin has its hips at 0.92
    sh = []
    T = lambda y, z: (0, y + lean * (z - 0.92) / 0.5, z + up)
    sh.append(("sphere", (T(0.02, 1.67), 0.115), 1))
    sh.append(("sphere", (T(0.125, 1.655), 0.03), 1))
    sh.append(("capsule", (T(0, 1.48), T(0.01, 1.58), 0.05), 1))
    a, b = T(0, 1.42), T(0, 1.42)
    sh.append(("capsule", ((-0.16, a[1], a[2]), (0.16, b[1], b[2]), 0.075), 2))
    sh.append(("rbox", (T(0, 1.19), (0.17, 0.105, 0.24), 0.06), 2))
    sh.append(("capsule", ((-0.09, 0, 0.95 + up), (0.09, 0, 0.95 + up), 0.10), 2))
    for s in (R, L):
        q = arm[s]
        sho = np.array([s * 0.235, T(0, 1.42)[1], 1.42 + up])
        elb = sho + 0.29 * np.array([s * 0.05, math.sin(q), -math.cos(q)])
        bend = 0.25 + 0.35 * max(0.0, math.sin(q))
        hand = elb + 0.27 * np.array([0, math.sin(q + bend), -math.cos(q + bend)])
        sh.append(("capsule", (tuple(sho), tuple(elb), 0.047), 3))
        sh.append(("capsule", (tuple(elb), tuple(hand), 0.042), 3))
        sh.append(("sphere", (tuple(hand + np.array([0, 0.01, -0.03])), 0.05), 1))
    feet = {}
    for s in (R, L):
        hip, knee, ank = (p + np.array([0, 0, hz]) for p in legs[s])
        sh.append(("capsule", (tuple(hip), tuple(knee), 0.072), 4))
        sh.append(("capsule", (tuple(knee), tuple(ank), 0.052), 4))
        fc = ank + np.array([0, 0.07, -0.045])
        sh.append(("rbox", (tuple(fc), (0.05, 0.13, 0.045), 0.015), 5))
        feet["right" if s == R else "left"] = {"y": round(float(fc[1]), 3), "z": round(float(fc[2] - 0.045), 3), "x": s * 0.09}
    return sh, feet, hz


def make_parts(shapes):
    fn = {"sphere": PM.sphere, "capsule": PM.capsule, "rbox": PM.rbox}
    ids = np.array([s[2] for s in shapes])
    def parts(p):
        dist = np.stack([fn[s[0]](p, *s[1]) for s in shapes], -1)
        return dist.min(-1), ids[dist.argmin(-1)]
    return parts


def render(view, kind, k=0):
    shapes, feet, hz = pose(kind, k)
    old = PM.parts
    PM.parts = make_parts(shapes)
    try:
        img, hit, _ = PM.render(view)
    finally:
        PM.parts = old
    return img, hit, feet


def screen(view, x, y, z):
    """Local point (his right, forward, up) -> canvas px, as PM.landmarks does."""
    a = math.radians(PM.FACING[view]); ca, sa = math.cos(a), math.sin(a)
    xr, yr = -x, -y
    wx, wy = xr * ca - yr * sa, xr * sa + yr * ca
    return PM.W / 2 + wx * PM.PXM, PM.FEET_Y - (wy * PM.SE + z * PM.CE) * PM.PXM


def stride():
    """Metres per cycle: how far a planted foot travels back during its half cycle, times two."""
    ys = [pose("walk", k)[1]["right"]["y"] for k in range(N // 2 + 1)]
    return round(2 * (ys[0] - ys[-1]), 3)


if __name__ == "__main__":
    meta = {"stride_m": stride(), "frames": {}}
    for v in VIEWS:
        for kind, ks in (("walk", range(N)), ("stand", [0])):
            for k in ks:
                name = f"char_mann_{v}_w{k}" if kind == "walk" else f"char_mann_{v}_stand"
                img, hit, feet = render(v, kind, k)
                Image.fromarray(img).save(f"out/{name}.png")
                Image.fromarray((hit * 255).astype(np.uint8)).save(f"out/{name}_mask.png")
                for f in feet.values():
                    f["px"] = [round(c, 1) for c in screen(v, f["x"], f["y"], f["z"])]
                ys, xs = np.where(hit)
                meta["frames"][name] = {"feet": feet, "box": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}
        print(v, "done")
    json.dump(meta, open("out/char_poses.json", "w"), indent=1)
    print("stride", meta["stride_m"])
