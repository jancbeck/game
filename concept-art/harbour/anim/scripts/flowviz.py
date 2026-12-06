"""Flow field as colour (hue = direction, brightness = size, 8 px = full): flowviz.py <clip> <frame,frame,..> -> work/<clip>/flowviz.png"""
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
from skimage.color import hsv2rgb
z = np.load(ROOT / "work" / sys.argv[1] / "analysis.npz"); f = z["flow"].astype(np.float32)
M = np.asarray(Image.open(ROOT / "work" / sys.argv[1] / "mask.png").resize((f.shape[2], f.shape[1])), np.float32) / 255
tiles = []
for i in map(int, sys.argv[2].split(",")):
    dy, dx = f[i, ..., 0], f[i, ..., 1]
    ang = (np.arctan2(dy, dx) + np.pi) / (2 * np.pi); mag = np.clip(np.hypot(dx, dy) / 8, 0, 1)
    tiles.append(hsv2rgb(np.stack([ang, np.ones_like(ang), mag], -1)) * M[..., None])
t = np.concatenate(tiles, 1)
Image.fromarray((t * 255).astype(np.uint8)).save(ROOT / "work" / sys.argv[1] / "flowviz.png"); print(t.shape)
