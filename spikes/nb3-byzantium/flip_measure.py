#!/usr/bin/env python3
"""Measure one fountain loop and write its proofs.
   flip_measure.py <tag> <label> [--sheet out/file.jpg] [--no-ref-first]"""
import sys, json, glob
import numpy as np
from PIL import Image, ImageFilter
import flip_lib as L

def masks():
    m = Image.open(L.OUT / "flip_water_mask.png")
    water = np.asarray(m) > 127
    still = ~(np.asarray(m.filter(ImageFilter.MaxFilter(13))) > 127)
    return m, water, still

def frames_of(tag, n=10, first_is_ref=True):
    ref = L.load(L.OUT / "flip_crop.png")
    fr = [ref] if first_is_ref else []
    for k in range(2 if first_is_ref else 1, n + 1):
        p = glob.glob(str(L.OUT / f"{tag}_{k:02d}_0.*"))
        if not p: print("missing", k); continue
        fr.append(L.load(p[0], ref.size))
    return fr

def cells_of(path, cols=5, rows=2):
    sh = Image.open(path).convert("RGB"); cw, ch = sh.width // cols, sh.height // rows
    return [sh.crop(((i % cols) * cw, (i // cols) * ch, (i % cols + 1) * cw, (i // cols + 1) * ch)
                    ).resize((640, 512), Image.LANCZOS) for i in range(cols * rows)]

def report(tag, fr, evid=True):
    ref = L.load(L.OUT / "flip_crop.png"); m, water, still = masks()
    mm = L.measure(fr, ref, still, water)
    soft = Image.open(L.OUT / "flip_water_mask_soft.png")
    comp = L.composite(fr, ref, soft)
    mm["comp_water_lag_curve"] = L.lag_curve(comp, water)
    (L.OUT / f"{tag}_measure.json").write_text(json.dumps(mm, indent=1))
    if evid:
        L.EVID.mkdir(parents=True, exist_ok=True)
        box = (150, 90, 520, 340)   # the water, for a readable sheet
        L.sheet([f.crop(box) for f in fr], 5, 1600).save(L.EVID / f"{tag}_frames.jpg", quality=85)
        L.diff_strip([f.crop(box) for f in fr], 5, 1600).save(L.EVID / f"{tag}_diff.jpg", quality=85)
    return mm, comp

if __name__ == "__main__":
    tag = sys.argv[1]
    if "--sheet" in sys.argv:
        fr = cells_of(sys.argv[sys.argv.index("--sheet") + 1])
    else:
        fr = frames_of(tag)
    mm, comp = report(tag, fr, evid="--no-evid" not in sys.argv)
    for k, v in mm.items(): print(f"{k}: {v}")


def proofs(tag, fr, comp, fps=(8, 12)):
    """Animated WebP of the raw frames and of the water-only composite, 2x so it can be judged."""
    box = (120, 60, 540, 380)
    for f in fps:
        L.anim([x.crop(box) for x in fr], L.EVID / f"{tag}_raw_{f}fps.webp", f, 1.5)
        L.anim([x.crop(box) for x in comp], L.EVID / f"{tag}_comp_{f}fps.webp", f, 1.5)
