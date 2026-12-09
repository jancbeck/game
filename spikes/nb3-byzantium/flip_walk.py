#!/usr/bin/env python3
"""Measure a walk cycle: size, foot line, head position, leg spread, copies. Build proofs.
   flip_walk.py <tag> frames|sheet [hand]"""
import sys, glob, json
import numpy as np
from PIL import Image
import flip_lib as L

def stats(f):
    a = np.asarray(f.getchannel("A")); m = a > 128
    ys, xs = np.nonzero(m); y0, y1 = ys.min(), ys.max(); h = y1 - y0
    band = m[int(y1 - 0.12 * h):y1 + 1]; bx = np.nonzero(band.any(axis=0))[0]
    head = m[y0:y0 + int(0.12 * h)]; hx = np.nonzero(head.any(axis=0))[0]
    return {"height": int(h), "foot_y": int(y1), "head_top": int(y0), "head_cx": int((hx.min() + hx.max()) // 2),
            "foot_spread": int(bx.max() - bx.min()), "x0": int(xs.min()), "x1": int(xs.max())}

def normalise(frames, target_h=220):
    """Scale every frame to one figure height (median), put the head centre and the lowest foot on one place."""
    st = [stats(f) for f in frames]; hmed = float(np.median([s["height"] for s in st])); out = []
    W, H = 260, 250
    for f, s in zip(frames, st):
        sc = target_h / hmed                           # one scale for all: keeps the body bob
        g = f.resize((round(f.width * sc), round(f.height * sc)), Image.LANCZOS)
        c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        c.alpha_composite(g, (0, 0), (0, 0)) if False else None
        ox = W // 2 - round(s["head_cx"] * sc); oy = (H - 8) - round(s["foot_y"] * sc)
        c.paste(g, (ox, oy), g); out.append(c)
    return out

def on_grey(f, bg=(96, 96, 96)):
    t = Image.new("RGBA", f.size, bg + (255,)); t.alpha_composite(f); return t.convert("RGB")

if __name__ == "__main__":
    tag, mode = sys.argv[1], sys.argv[2]
    if mode == "sheet":
        sh = Image.open(L.OUT / f"{tag}_0.png").convert("RGBA"); cw, ch = sh.width // 4, sh.height // 2
        frames = [sh.crop(((i % 4) * cw, (i // 4) * ch, (i % 4 + 1) * cw, (i // 4 + 1) * ch)) for i in range(8)]
    else:
        frames = [Image.open(p).convert("RGBA") for p in sorted(glob.glob(str(L.OUT / f"{tag}_0[1-8]_0.png")))]
    st = [stats(f) for f in frames]
    for i, s in enumerate(st): print(i + 1, s)
    A = [np.asarray(f, dtype=np.float32) for f in frames]
    D = np.array([[np.abs(a - b).mean() for b in A] for a in A]); np.set_printoptions(precision=1, linewidth=200, suppress=True); print(D)
    hs = [s["height"] for s in st]
    res = {"per_frame": st, "height_min": min(hs), "height_max": max(hs), "height_spread_pct": round(100 * (max(hs) - min(hs)) / np.median(hs), 1),
           "foot_y_range": max(s["foot_y"] for s in st) - min(s["foot_y"] for s in st),
           "head_cx_range": max(s["head_cx"] for s in st) - min(s["head_cx"] for s in st),
           "foot_spread": [s["foot_spread"] for s in st], "pair_matrix": D.round(1).tolist()}
    (L.OUT / f"{tag}_measure.json").write_text(json.dumps(res, indent=1))
    print({k: v for k, v in res.items() if k not in ("per_frame", "pair_matrix")})
    L.EVID.mkdir(parents=True, exist_ok=True)
    raw = [on_grey(f) for f in frames]
    L.sheet(raw, 8, 1600).save(L.EVID / f"{tag}_raw.jpg", quality=85)
    norm = normalise(frames)
    big = [on_grey(n.resize((n.width * 2, n.height * 2), Image.LANCZOS)) for n in norm]
    L.sheet(big, 8, 1600).save(L.EVID / f"{tag}_norm.jpg", quality=88)
    for fps in (8,):
        L.anim(big, L.EVID / f"{tag}_{fps}fps.webp", fps)
    if len(sys.argv) > 3:
        d = L.HERE / "page" / "figure" / "walk_left"; d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("*"): old.unlink()
        for i, n in enumerate(norm): n.save(d / f"{i:02d}.png")
        (L.HERE / "page" / "figure" / "walk.json").write_text(json.dumps({"frames_n": len(norm), "fps": 8}))
