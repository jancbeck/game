#!/usr/bin/env python3
"""Second run: measure a chained patch loop (tree, awning), build its paste-and-cross-fade loop.
   flip_patch.py <tag> <crop name> <x> <y> <hand-back name or -> [n_loop k_fade]"""
import sys, json, glob
import numpy as np
from PIL import Image, ImageFilter
import flip_lib as L
from flip_loop import crossfade, seam_stats

def frames(tag, size):
    ps = sorted(glob.glob(str(L.OUT / f"{tag}_[0-9][0-9]_0.*")))
    return [L.load(p, size) for p in ps]

def local_shift(ref, f, boxes, maxs=8):
    """Mean (dx, dy) of patches of f against ref, by brute-force search on luma."""
    a = L.arr(ref).mean(axis=2); b = L.arr(f).mean(axis=2); out = []
    for (x0, y0, x1, y1) in boxes:
        pa = a[y0:y1, x0:x1]; best = (1e9, 0, 0)
        for dy in range(-maxs, maxs + 1):
            for dx in range(-maxs, maxs + 1):
                yy0, xx0 = y0 + dy, x0 + dx
                if yy0 < 0 or xx0 < 0 or yy0 + pa.shape[0] > b.shape[0] or xx0 + pa.shape[1] > b.shape[1]: continue
                e = np.abs(pa - b[yy0:yy0 + pa.shape[0], xx0:xx0 + pa.shape[1]]).mean()
                if e < best[0]: best = (e, dx, dy)
        out.append(best[1:])
    return out

if __name__ == "__main__":
    tag, cropname, X, Y, hand = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    ref = L.load(L.OUT / f"{cropname}.png"); gen = frames(tag, ref.size); allf = [ref] + gen
    d = np.max([np.abs(L.arr(f) - L.arr(ref)).mean(axis=2) for f in gen], axis=0)
    chg = Image.fromarray(((d > 14) * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
    mask = chg.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MedianFilter(9))
    # keep the big connected area only: blur and threshold removes lone specks
    mask = mask.filter(ImageFilter.GaussianBlur(4)).point(lambda v: 255 if v > 100 else 0)
    mask.save(L.OUT / f"{tag}_mask.png")
    moving = np.asarray(mask) > 127
    still = ~(np.asarray(mask.filter(ImageFilter.MaxFilter(13))) > 127)
    n = len(allf)
    res = {"frames_generated": len(gen), "mask_px": int(moving.sum()), "mask_share": round(float(moving.mean()), 3),
           "jpeg90_floor_still": round(L.jpeg_floor(ref, still), 2),
           "still_vs_master": [round(L.mad(f, ref, still), 2) for f in gen],
           "still_pair_mean": round(float(np.mean([L.mad(gen[i], gen[i + 1], still) for i in range(len(gen) - 1)])), 2),
           "shift_vs_master": [L.shift(ref, f) for f in gen],
           "moving_pair": [round(L.mad(allf[i], allf[i + 1], moving), 2) for i in range(n - 1)],
           "moving_vs_frame1": [round(L.mad(f, ref, moving), 2) for f in gen],
           "moving_vs_frame2": [round(L.mad(f, gen[0], moving), 2) for f in gen],
           "seam_last_to_1": round(L.mad(allf[-1], ref, moving), 2),
           "seam_last_to_2": round(L.mad(gen[-1], gen[0], moving), 2)}
    # lag curve without wrap, generated frames only
    res["lag_curve_generated"] = [round(float(np.mean([L.mad(gen[i], gen[i + l], moving) for i in range(len(gen) - l)])), 2)
                                  for l in range(1, min(7, len(gen)))]
    # patch motion: a grid of 40 px patches inside the moving area
    ys, xs = np.nonzero(moving); boxes = []
    for y in range(ys.min(), ys.max() - 40, 40):
        for x in range(xs.min(), xs.max() - 40, 40):
            if moving[y:y + 40, x:x + 40].mean() > 0.8: boxes.append((x, y, x + 40, y + 40))
    res["patches"] = len(boxes)
    if boxes:
        sh = [local_shift(ref, f, boxes) for f in gen]
        res["patch_dx_mean_vs_master"] = [round(float(np.mean([s[0] for s in fr])), 2) for fr in sh]
        res["patch_dy_mean_vs_master"] = [round(float(np.mean([s[1] for s in fr])), 2) for fr in sh]
        res["patch_abs_shift_mean"] = [round(float(np.mean([abs(s[0]) + abs(s[1]) for s in fr])), 2) for fr in sh]
    D = np.array([[L.mad(a, b, moving) for b in allf] for a in allf]); res["pair_matrix_row1"] = [round(float(v), 1) for v in D[0]]
    np.set_printoptions(precision=1, linewidth=220, suppress=True); print(D)
    # loops
    soft = mask.filter(ImageFilter.GaussianBlur(1.5))
    comp = L.composite(gen, ref, soft)
    nl, kf = (int(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (len(gen) - 3, 3)
    loop = crossfade(comp, nl, kf)
    res["loop_hard"] = seam_stats(comp, moving); res[f"loop_xfade_{nl}_{kf}"] = seam_stats(loop, moving)
    (L.OUT / f"{tag}_measure.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
    L.sheet(allf, 6, 1600).save(L.EVID / f"{tag}_frames.jpg", quality=82)
    L.diff_strip(allf, 6, 1600).save(L.EVID / f"{tag}_diff.jpg", quality=82)
    L.anim(allf, L.EVID / f"{tag}_raw_8fps.webp", 8, 1.0)
    L.anim(loop, L.EVID / f"{tag}_loop_8fps.webp", 8, 1.0)
    if hand != "-":
        dd = L.HERE / "page" / "anim" / hand; dd.mkdir(parents=True, exist_ok=True)
        for old in dd.glob("*"): old.unlink()
        for i, f in enumerate(loop): f.save(dd / f"{i:02d}.jpg", quality=93, subsampling=0)
        soft.save(dd / "mask.png")
        aj = L.HERE / "page" / "anim" / "anim.json"; cur = [e for e in json.loads(aj.read_text()) if e.get("name") != hand]
        cur.append({"name": hand, "x": X, "y": Y, "w": ref.width, "h": ref.height, "ext": "jpg", "fps": 8,
                    "mask": "mask.png", "frames_n": len(loop), "plate": "morning"})
        aj.write_text(json.dumps(cur, indent=1)); print("handed back", hand)
