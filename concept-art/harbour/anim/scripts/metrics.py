"""Numbers for a clip + flow: sharpness over time (gradient energy in the object mask), flow accuracy
(warp frame 0 by the flow, compare with frame i), flow roughness. metrics.py <clip>"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
from render import warp, resize

clip = sys.argv[1]
z = np.load(ROOT / "work" / clip / "analysis.npz")
import frames as fr
F = fr.stabilised(clip); flow = z["flow"].astype(np.float32); n = flow.shape[0]
h, w = F.shape[1:3]
M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize((w, h), Image.BILINEAR), np.float32) / 255
L = lambda a: a @ np.array([.299, .587, .114], np.float32)
G = np.stack([L(f) for f in F])
grad = lambda g: np.hypot(*np.gradient(ndi.gaussian_filter(g, 0.6)))
sh = np.array([(grad(G[i]) * (M > .5)).sum() / (M > .5).sum() for i in range(n)])
print("gradient energy in mask per frame, relative to frame 0 (1.0 = as sharp as the still):")
print(" ".join(f"{v / sh[0]:.2f}" for v in sh[::max(1, n // 24)]))
res_raw, res_warp = [], []
for i in range(1, n):
    f = resize(flow[i], w, h)
    wf = warp(F[0], f[..., 0], f[..., 1])
    res_warp.append(np.abs(L(wf) - G[i])[M > .5].mean()); res_raw.append(np.abs(G[0] - G[i])[M > .5].mean())
print("mean |frame_i - frame_0| in mask: %.4f ; after warping frame_0 by the flow: %.4f" % (np.mean(res_raw), np.mean(res_warp)))
mag = np.hypot(flow[..., 0], flow[..., 1])
mm = np.asarray(Image.fromarray(M).resize(flow.shape[2:0:-1]), np.float32) > .5
print("flow in mask (video px): mean %.2f p90 %.2f p99 %.2f" % (mag[:, mm].mean(), np.percentile(mag[:, mm], 90), np.percentile(mag[:, mm], 99)))
# roughness: mean magnitude of the second derivative of the flow, relative to the flow's own size
d2 = np.abs(ndi.laplace(flow[n // 2, ..., 0])) + np.abs(ndi.laplace(flow[n // 2, ..., 1]))
print("flow roughness (laplacian/|f|) in mask: %.2f" % (d2[mm].mean() / mag[n // 2][mm].mean()))
