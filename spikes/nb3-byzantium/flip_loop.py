#!/usr/bin/env python3
"""Build the final fountain loop from the chain frames: data-driven mask, water-only paste,
cross-fade seam. Writes proofs to evidence/flip and the hand-back to page/anim."""
import json, sys
import numpy as np
from PIL import Image, ImageFilter
import flip_lib as L, flip_measure as M, flip_kymo as K

def final_mask(frames, ref, base):
    """The hand-drawn water mask plus every place where the model really changed the picture."""
    d = np.max([np.abs(L.arr(f) - L.arr(ref)).mean(axis=2) for f in frames], axis=0)
    chg = Image.fromarray(((d > 14) * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
    near = base.filter(ImageFilter.MaxFilter(25))          # only close to the water (no stray specks)
    m = np.maximum(np.asarray(base), np.minimum(np.asarray(chg), np.asarray(near)))
    m = Image.fromarray(m).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MedianFilter(5))
    return m

def crossfade(fr, n, k):
    """Loop of n frames from n+k frames: the last k frames fade into the k frames before the loop."""
    assert len(fr) >= n + k
    out = []
    for i in range(n):
        a = L.arr(fr[k + i])
        j = i - (n - k)
        if j >= 0:
            w = (j + 1) / (k + 1)
            a = (1 - w) * a + w * L.arr(fr[j])
        out.append(Image.fromarray(a.round().astype(np.uint8)))
    return out

def seam_stats(fr, water):
    n = len(fr); p = [L.mad(fr[i], fr[(i + 1) % n], water) for i in range(n)]
    return {"pairs": [round(x, 2) for x in p], "seam": round(p[-1], 2), "mean_inner": round(float(np.mean(p[:-1])), 2),
            "seam_ratio": round(p[-1] / np.mean(p[:-1]), 2)}

if __name__ == "__main__":
    ref = L.load(L.OUT / "flip_crop.png")
    base = Image.open(L.OUT / "flip_water_mask.png")
    gen = M.frames_of("flip_chain")[1:]                      # frames 2..10, all generated
    mask = final_mask(gen, ref, base); mask.save(L.OUT / "flip_final_mask.png")
    soft = mask.filter(ImageFilter.GaussianBlur(1.2))
    water = np.asarray(mask) > 127
    still = ~(np.asarray(mask.filter(ImageFilter.MaxFilter(9))) > 127)
    comp = L.composite(gen, ref, soft)
    res = {"mask_px": int(water.sum())}
    variants = {"hard9": comp, "xfade6": crossfade(comp, 6, 3), "xfade7": crossfade(comp, 7, 2)}
    for name, fr in variants.items():
        res[name] = seam_stats(fr, water)
        res[name]["still_pair"] = round(float(np.mean([L.mad(fr[i], fr[(i + 1) % len(fr)], still) for i in range(len(fr))])), 3)
        res[name]["still_vs_master"] = round(float(np.mean([L.mad(f, ref, still) for f in fr])), 3)
    print(json.dumps(res, indent=1))
    (L.OUT / "flip_final_measure.json").write_text(json.dumps(res, indent=1))
    box = (120, 60, 540, 380)
    for name, fr in variants.items():
        for fps in (8, 12):
            L.anim([f.crop(box) for f in fr], L.EVID / f"flip_fountain_{name}_{fps}fps.webp", fps, 1.5)
    L.sheet([f.crop((150, 90, 520, 340)) for f in variants["xfade6"]], 6, 1600).save(L.EVID / "flip_fountain_xfade6_frames.jpg", quality=85)
    up = lambda fr: [f.resize((1280, 1024), Image.LANCZOS) for f in fr]
    K.panel([("chain raw 2..10", K.frames2x("flip_chain")), ("final cross-fade loop (6 frames)", up(variants["xfade6"])),
             ("branch 2..10", K.frames2x("flip_branch"))], L.EVID / "flip_kymograph.jpg")
    # hand-back
    pick = sys.argv[1] if len(sys.argv) > 1 else "xfade6"
    fr = variants[pick]
    d = L.HERE / "page" / "anim" / "fountain"; d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*"): old.unlink()
    for i, f in enumerate(fr): f.save(d / f"{i:02d}.jpg", quality=93, subsampling=0)
    mask.filter(ImageFilter.GaussianBlur(1.2)).save(d / "mask.png")
    x, y = L.FOUNTAIN_BOX[:2]
    entry = {"name": "fountain", "x": x, "y": y, "w": 640, "h": 512, "frames": len(fr), "ext": "jpg", "fps": 8, "mask": "mask.png"}
    aj = L.HERE / "page" / "anim" / "anim.json"
    cur = [e for e in (json.loads(aj.read_text()) if aj.exists() else []) if e.get("name") != "fountain"]
    aj.write_text(json.dumps([entry] + cur, indent=1))
    print("hand-back:", entry)
