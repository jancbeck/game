"""Frames of a result mp4 as a close-up sheet: inspect.py <mp4> <x0,y0,x1,y1> <frame,frame,...> [--cmp-width W] [--zoom 2] [--out png]
For a --cmp video (still | animated | diff) pass --cmp-width W (the panel width) to take the middle panel."""
import argparse, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import frames as fr
ap = argparse.ArgumentParser()
ap.add_argument("mp4"); ap.add_argument("box"); ap.add_argument("frames")
ap.add_argument("--cmp-width", type=int, default=0); ap.add_argument("--zoom", type=int, default=2)
ap.add_argument("--out", default="/tmp/sheet.png"); ap.add_argument("--panel", type=int, default=1)
a = ap.parse_args()
p = fr.probe(a.mp4); w, h = p["width"], p["height"]
raw = subprocess.run([fr.FFMPEG, "-v", "error", "-i", a.mp4, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
A = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
x0, y0, x1, y1 = map(int, a.box.split(","))
off = a.cmp_width * a.panel if a.cmp_width else 0
tiles = []
for i in map(int, a.frames.split(",")):
    t = A[i, y0:y1, off + x0: off + x1]
    tiles.append(np.asarray(Image.fromarray(t).resize(((x1 - x0) * a.zoom, (y1 - y0) * a.zoom), Image.NEAREST)))
Image.fromarray(np.concatenate(tiles, 1)).save(a.out)
print(a.out, len(tiles), "tiles", tiles[0].shape)
