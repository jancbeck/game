#!/usr/bin/env python3
"""char track: pictures for evidence/char/ from the page sprites and the 3D test page shots."""
import json, sys
from PIL import Image
M = json.load(open("page/figure/sprites.json")); W, H = M["size"]; V = ["front", "back", "left", "right"]; BG = (132, 126, 116)
fr = lambda v, kind, k: Image.open(f"page/figure/{M['views'][v][kind][k]}").convert("RGBA")
def sheet(kind, n, name):
    s = Image.new("RGB", (W * n, H * 4), BG)
    for j, v in enumerate(V):
        for k in range(n): im = fr(v, kind, k); s.paste(im, (W * k, H * j), im)
    s.resize((s.width * 3 // 2, s.height * 3 // 2), Image.LANCZOS).save(f"evidence/char/{name}.jpg", quality=90)
sheet("walk", 8, "01_walk_frames_four_views"); sheet("idle", 8, "02_idle_frames_breath_by_warp")
def anim(kind, fps, name):
    n = len(M["views"]["front"][kind]); frames = []
    for k in range(n):
        s = Image.new("RGB", (W * 4, H), BG)
        for j, v in enumerate(V): im = fr(v, kind, k); s.paste(im, (W * j, 0), im)
        frames.append(s.resize((W * 8, H * 2), Image.LANCZOS))
    frames[0].save(f"evidence/char/{name}.webp", save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0, quality=85)
anim("walk", M["walk_fps"], "03_walk_played_four_views"); anim("idle", M["idle_fps"], "04_idle_played_four_views")
