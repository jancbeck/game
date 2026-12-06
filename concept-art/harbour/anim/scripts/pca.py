"""PCA of a clip's flow stack: how many spatial modes carry the motion. pca.py <clip> [K...]
Prints explained variance and the rms reconstruction error (px at video scale) for each K, and writes
work/<clip>/modes.npz {mean, modes (K,h,w,2), coef (n,K)}."""
import sys
import numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
from PIL import Image

clip = sys.argv[1]
Ks = [int(k) for k in sys.argv[2:]] or [1, 2, 3, 4, 6, 8, 12]
z = np.load(ROOT / "work" / clip / "analysis.npz"); f = z["flow"].astype(np.float32); n, h, w, _ = f.shape
M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize((w, h)), np.float32) / 255
X = (f * M[None, ..., None]).reshape(n, -1)
mu = X.mean(0)
U, S, Vt = np.linalg.svd(X - mu, full_matrices=False)
var = S ** 2 / (S ** 2).sum()
mag = np.hypot(f[..., 0], f[..., 1])
print("clip %s: %d frames, flow %dx%d" % (clip, n, w, h))
print("explained variance (cumulative, after removing the mean flow):", np.round(np.cumsum(var)[:12], 3))
print("mean flow rms: %.2f px; total rms: %.2f px" % (np.sqrt((mu ** 2).mean() * X.shape[1] / (M.sum() * 2)), np.sqrt((X ** 2).mean() * X.shape[1] / (M.sum() * 2) )))
for K in Ks:
    R = (U[:, :K] * S[:K]) @ Vt[:K] + mu
    err = (R - X).reshape(n, h, w, 2)
    e = np.hypot(err[..., 0], err[..., 1])
    print("K=%2d: rms error in mask %.2f px, max %.2f px (flow mean |f| %.2f)" % (K, np.sqrt((e[:, M > .5] ** 2).mean()), e[:, M > .5].max(), mag[:, M > .5].mean()))
K = max(Ks)
np.savez_compressed(ROOT / "work" / clip / "modes.npz", mean=mu.reshape(h, w, 2), modes=Vt[:K].reshape(K, h, w, 2), coef=U[:, :K] * S[:K])
