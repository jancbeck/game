#!/usr/bin/env python3
"""Kymographs: one line down the front jet and a ring profile around its splash, over the frames.
Flow shows as slanted streaks; random repainting shows as unrelated rows."""
import sys, glob
import numpy as np
from PIL import Image, ImageDraw
import flip_lib as L

def sample_line(a, p0, p1, n=160, half=3):
    xs = np.linspace(p0[0], p1[0], n); ys = np.linspace(p0[1], p1[1], n)
    out = np.zeros(n)
    for o in range(-half, half + 1):
        out += a[np.clip(ys.round().astype(int), 0, a.shape[0]-1), np.clip((xs + o).round().astype(int), 0, a.shape[1]-1)]
    return out / (2 * half + 1)

def ring_profile(a, c, rmax=90, squash=0.53, a0=20, a1=160):
    """Mean luma on half ellipses in front of the splash centre, per radius."""
    out = []
    for r in range(4, rmax):
        t = np.radians(np.linspace(a0, a1, 60))
        x = (c[0] + r * np.cos(t)).round().astype(int); y = (c[1] + r * squash * np.sin(t)).round().astype(int)
        out.append(a[np.clip(y, 0, a.shape[0]-1), np.clip(x, 0, a.shape[1]-1)].mean())
    return np.array(out)

def kymo(frames2x, reps=2, jet=((712, 400), (716, 548)), centre=(716, 550)):
    rows_j, rows_r = [], []
    for f in frames2x:
        a = np.asarray(f.convert("L"), dtype=np.float32)
        rows_j.append(sample_line(a, *jet)); rows_r.append(ring_profile(a, centre))
    def img(rows):
        m = np.array(rows * reps); m = (m - m.min()) / (np.ptp(m) + 1e-6) * 255
        return Image.fromarray(m.astype(np.uint8)).resize((m.shape[1] * 4, m.shape[0] * 16), Image.NEAREST)
    return img(rows_j), img(rows_r)

def panel(sets, path):
    """sets: list of (label, frames2x). One row per method: jet kymograph | ring kymograph."""
    tiles = []
    for lab, fr in sets:
        j, r = kymo(fr)
        t = Image.new("RGB", (j.width + r.width + 12, j.height + 18), (30, 30, 30))
        t.paste(j, (0, 18)); t.paste(r, (j.width + 12, 18))
        ImageDraw.Draw(t).text((4, 3), f"{lab}: left = down the jet (top to splash), right = ring radius; "
                               "rows = frames in order, loop shown twice", fill=(255, 255, 255))
        tiles.append(t)
    W = max(t.width for t in tiles); H = sum(t.height for t in tiles)
    s = Image.new("RGB", (W, H), (30, 30, 30)); y = 0
    for t in tiles: s.paste(t, (0, y)); y += t.height
    if s.width > 1600: s = s.resize((1600, round(s.height * 1600 / s.width)), Image.LANCZOS)
    s.save(path, quality=88)

def frames2x(tag, ks=range(2, 11)):
    return [Image.open(glob.glob(str(L.OUT / f"{tag}_{k:02d}_0.*"))[0]).convert("RGB").resize((1280, 1024), Image.LANCZOS) for k in ks]

if __name__ == "__main__":
    panel([("chain 2..10", frames2x("flip_chain")), ("branch 2..10", frames2x("flip_branch"))],
          L.EVID / "flip_kymograph.jpg")
