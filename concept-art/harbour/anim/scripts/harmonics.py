"""Can one shared wind drive every object? Fit each clip's flow with cos/sin at the clip's own harmonics (1/T, 2/T, 3/T)
instead of its own PCA time curves. harmonics.py <clip> [<clip> ...]  prints the share of flow variance and the rms error (video px)."""
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
for clip in sys.argv[1:]:
    z = np.load(ROOT / "work" / clip / "analysis.npz"); f = z["flow"].astype(np.float32); n = f.shape[0]; fps = float(z["fps"]); T = n / fps
    M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize(f.shape[2:0:-1]), np.float32) / 255 > .5
    X = f[:, M].reshape(n, -1)                           # (n, pixels*2)
    t = np.arange(n) / fps
    tot = ((X - X.mean(0)) ** 2).sum()
    line = [f"{clip:16s} T={T:.2f}s"]
    for H in (1, 2, 3, 4):
        cols = [np.ones(n)] + [fn(2 * np.pi * h * t / T) for h in range(1, H + 1) for fn in (np.cos, np.sin)]
        A = np.stack(cols, 1)
        coef, *_ = np.linalg.lstsq(A, X, rcond=None)
        r = X - A @ coef
        line.append(f"{H} harmonics: {1 - (r ** 2).sum() / tot:.3f} (rms {np.sqrt((r ** 2).mean()):.2f}px)")
    print("  ".join(line))
