"""Does the model keep the camera still? Global shift of every frame against frame 0, measured on pixels outside the object mask.
drift.py <clip> [<clip> ...]"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.registration import phase_cross_correlation
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
import frames as fr
for clip in sys.argv[1:]:
    F, st = fr.load(clip); F = F[::3]
    G = F @ np.array([.299, .587, .114], np.float32)
    h, w = G.shape[1:]
    M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize((w, h)), np.float32) / 255
    static = ~ndi.binary_dilation(M > .02, iterations=30)
    sh = np.array([phase_cross_correlation(G[0], G[i], upsample_factor=20, reference_mask=static, moving_mask=static)[0] for i in range(1, len(G))])
    d = np.abs(G[1:] - G[0])[:, static].mean()
    print(f"{clip:18s} static {static.mean() * 100:.0f}% of frame; global shift max |dy| {np.abs(sh[:, 0]).max():.2f} |dx| {np.abs(sh[:, 1]).max():.2f} video px; mean |diff| to frame 0 on static px {d * 255:.1f}/255")
