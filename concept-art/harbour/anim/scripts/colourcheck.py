"""How faithful is the clip to the painting it was made from? colourcheck.py <clip> <object> <time>
Compares clip frame 0, middle and last, resized to the painting crop, with the painting inside the mask:
mean signed colour shift per channel, rms difference of low-passed images (colour), and of the whole image (colour + detail)."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT, OBJECTS, crop
from render import resize
clip, obj, t = sys.argv[1:4]
z = np.load(ROOT / "work" / clip / "analysis.npz"); import frames as fr
F = fr.stabilised(clip); n = F.shape[0]
x0, y0, x1, y1 = OBJECTS[obj]["box"]; W, H = x1 - x0, y1 - y0
P = np.asarray(crop(t, obj), np.float32) / 255
M = np.asarray(Image.open(ROOT / "work" / clip / "mask.png").resize((W, H)), np.float32) / 255 > .5
lp = lambda a: np.stack([ndi.gaussian_filter(a[..., c], 5) for c in range(3)], -1)
for i in (0, n // 4, n // 2, 3 * n // 4, n - 1):
    f = resize(F[i], W, H)
    sh = (f - P)[M].mean(0) * 255
    print(f"frame {i:3d}: shift RGB {np.round(sh, 1)}  rms(lowpass) {np.sqrt(((lp(f) - lp(P)) ** 2)[M].mean()) * 255:5.1f}  rms(full) {np.sqrt(((f - P) ** 2)[M].mean()) * 255:5.1f}  (0..255)")
