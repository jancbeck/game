#!/usr/bin/env python3
"""Tree: ping-pong loop from the generated build-up frames (sway out and back), pasted through the
measured mask. flip_pingpong.py <tag> <crop name> <x> <y> <hand-back name or ->"""
import sys, json
import numpy as np
from PIL import Image, ImageFilter
import flip_lib as L
from flip_patch import frames, local_shift
from flip_loop import seam_stats

tag, cropname, X, Y, hand = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
ref = L.load(L.OUT / f"{cropname}.png"); gen = frames(tag, ref.size)
mask = Image.open(L.OUT / f"{tag}_mask.png"); soft = mask.filter(ImageFilter.GaussianBlur(1.5))
moving = np.asarray(mask) > 127; still = ~(np.asarray(mask.filter(ImageFilter.MaxFilter(13))) > 127)
comp = L.composite(gen, ref, soft)
loop = comp + comp[-2:0:-1]                       # 2 3 4 5 6 5 4 3
res = seam_stats(loop, moving)
res["still_pair"] = round(float(np.mean([L.mad(loop[i], loop[(i + 1) % len(loop)], still) for i in range(len(loop))])), 3)
ys, xs = np.nonzero(moving); boxes = [(x, y, x + 40, y + 40) for y in range(ys.min(), ys.max() - 40, 40)
                                      for x in range(xs.min(), xs.max() - 40, 40) if moving[y:y + 40, x:x + 40].mean() > 0.8]
sh = [local_shift(comp[0], f, boxes) for f in comp]
res["patch_dx_vs_first_loop_frame"] = [round(float(np.mean([s[0] for s in fr])), 2) for fr in sh]
res["patch_dy_vs_first_loop_frame"] = [round(float(np.mean([s[1] for s in fr])), 2) for fr in sh]
res["patch_max_abs_shift"] = [int(max(max(abs(s[0]), abs(s[1])) for s in fr)) for fr in sh]
print(json.dumps(res, indent=1)); (L.OUT / f"{tag}_loop_measure.json").write_text(json.dumps(res, indent=1))
for fps in (8, 12):
    L.anim(loop, L.EVID / f"{tag}_pingpong_{fps}fps.webp", fps, 1.0)
if hand != "-":
    dd = L.HERE / "page" / "anim" / hand; dd.mkdir(parents=True, exist_ok=True)
    for old in dd.glob("*"): old.unlink()
    for i, f in enumerate(loop): f.save(dd / f"{i:02d}.jpg", quality=93, subsampling=0)
    soft.save(dd / "mask.png")
    aj = L.HERE / "page" / "anim" / "anim.json"; cur = [e for e in json.loads(aj.read_text()) if e.get("name") != hand]
    cur.append({"name": hand, "x": X, "y": Y, "w": ref.width, "h": ref.height, "ext": "jpg", "fps": 8,
                "mask": "mask.png", "frames_n": len(loop), "plate": "morning"})
    aj.write_text(json.dumps(cur, indent=1)); print("handed back", hand)
