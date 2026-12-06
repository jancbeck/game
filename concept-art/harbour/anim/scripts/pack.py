"""Pack a clip's flow into what the game would load: K spatial modes as RGBA8 textures + time coefficients.

    pack.py <clip> <object> [--k 4] [--res 4]

Writes work/<clip>/wind/<object>_modes.png (the object's bounding box; RGBA8 = dx,dy of two modes per slot, slots side
by side; byte 128 = 0), <object>_wind.json (rect, scale px per unit, time coefficients, fps), and a pseudo clip
work/<clip>_packed/ whose flow is rebuilt from the packed bytes, so render.py shows exactly what the game would draw.
Mode 0 is the mean flow (coefficient 1). Prints byte sizes and the error against the full flow."""
import argparse, json, sys
import numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT, OBJECTS

ap = argparse.ArgumentParser()
ap.add_argument("clip"); ap.add_argument("obj"); ap.add_argument("--k", type=int, default=4)
ap.add_argument("--res", type=int, default=4, help="texel = this many picture px")
a = ap.parse_args()
z = np.load(ROOT / "work" / a.clip / "analysis.npz"); flow = z["flow"].astype(np.float32); k = float(z["k"]); fps = float(z["fps"])
n, h, w, _ = flow.shape
x0, y0, x1, y1 = OBJECTS[a.obj]["box"]; cw, ch = x1 - x0, y1 - y0
Mfull = np.asarray(Image.open(ROOT / "work" / a.clip / "mask.png").resize((cw, ch), Image.BILINEAR), np.float32) / 255
Mfull[Mfull < 0.02] = 0
ys, xs = np.nonzero(Mfull)
R = a.res
bx0, by0 = max(0, (xs.min() - 6) // R * R), max(0, (ys.min() - 6) // R * R)
bx1, by1 = min(cw, -(-(xs.max() + 7) // R) * R), min(ch, -(-(ys.max() + 7) // R) * R)
bw, bh = bx1 - bx0, by1 - by0
tw, th = bw // R, bh // R

def to_box(arr2d):                      # flow-grid array -> bounding box at 1x picture px
    im = Image.fromarray(arr2d.astype(np.float32), mode="F").resize((cw, ch), Image.BILINEAR)
    return np.asarray(im)[by0:by1, bx0:bx1]

Mb = Mfull[by0:by1, bx0:bx1]
F = np.zeros((n, bh, bw, 2), np.float32)               # the flow in picture px at 1x, mask baked in
for i in range(n):
    for c in range(2):
        F[i, ..., c] = to_box(flow[i, ..., c]) * k * Mb
X = F.reshape(n, -1); mu = X.mean(0)
U, S, Vt = np.linalg.svd(X - mu, full_matrices=False)
K = a.k
modes = np.concatenate([mu[None], Vt[:K]], 0).reshape(K + 1, bh, bw, 2)
coef = np.concatenate([np.ones((n, 1)), U[:, :K] * S[:K]], 1)
sc = np.abs(modes).reshape(K + 1, -1).max(1)
small = np.stack([np.stack([np.asarray(Image.fromarray(modes[j, ..., c] / sc[j], mode="F").resize((tw, th), Image.BOX)) for c in range(2)], -1) for j in range(K + 1)])
byte = (np.clip(np.round(small * 127), -127, 127) + 128).astype(np.uint8)       # (K+1, th, tw, 2) = (dy, dx)
slots = []
for j in range(0, K + 1, 2):
    p_ = byte[j]; q_ = byte[j + 1] if j + 1 < K + 1 else np.full_like(p_, 128)
    slots.append(np.concatenate([p_[..., ::-1], q_[..., ::-1]], -1))             # R=dx G=dy of the first mode, B=dx A=dy of the second
tex = np.concatenate(slots, 1)
out = ROOT / "work" / a.clip / "wind"; out.mkdir(exist_ok=True)
Image.fromarray(tex, "RGBA").save(out / f"{a.obj}_modes.png", optimize=True)
meta = {"object": a.obj, "rect_px": [int(x0 + bx0), int(y0 + by0), int(bw), int(bh)], "texel_px": int(R), "tex": [int(tw), int(th)], "slots": len(slots),
        "modes": K + 1, "scale_px": [round(float(s_), 3) for s_ in sc], "fps": fps, "frames": n, "coef": np.round(coef, 4).tolist()}
(out / f"{a.obj}_wind.json").write_text(json.dumps(meta))
png = (out / f"{a.obj}_modes.png").stat().st_size
print(f"{a.clip}/{a.obj}: box {bw}x{bh} px at ({x0 + bx0},{y0 + by0}); modes texture {tex.shape[1]}x{tex.shape[0]} RGBA8 ({len(slots)} slots) = {tex.size} bytes raw, {png} bytes png; coefficients {n} x {K + 1}")
# what the game would draw: decode the bytes, bilinear-upsample, combine
dec = (byte.astype(np.float32) - 128) / 127 * sc[:, None, None, None]
up = np.stack([np.stack([np.asarray(Image.fromarray(dec[j, ..., c], mode="F").resize((bw, bh), Image.BILINEAR)) for c in range(2)], -1) for j in range(K + 1)])
rec = np.einsum("tk,khwc->thwc", coef, up)
e = np.hypot(*np.moveaxis(rec - F, -1, 0)); mag = np.hypot(*np.moveaxis(F, -1, 0)); ins = Mb > .5
print(f"  vs full flow, picture px inside mask: rms {np.sqrt((e[:, ins] ** 2).mean()):.2f}  p99 {np.percentile(e[:, ins], 99):.2f}  max {e[:, ins].max():.2f}  (mean |flow| {mag[:, ins].mean():.2f})")
# pseudo clip for render.py: the whole crop, flow in picture px (k = 1), mask white inside the box
full = np.zeros((n, ch, cw, 2), np.float16)
full[:, by0:by1, bx0:bx1] = rec
pc = ROOT / "work" / f"{a.clip}_packed"; pc.mkdir(exist_ok=True)
np.savez_compressed(pc / "analysis.npz", step=1, flow=full[:, ::2, ::2].astype(np.float32), energy=z["energy"], shifts=z["shifts"][:1], fps=fps, k=1.0)
Image.fromarray(np.full((ch, cw), 255, np.uint8)).save(pc / "mask.png")
