"""Stabilise a generated clip, find the moving pixels, and extract the displacement of every frame from the still.

    analyse.py <clip> <object> [--ds 2] [--static-margin 60] [--id N]

Reads raw/<clip>.mp4 and in/<object>_noon_1x.png geometry (the crop box). Writes work/<clip>/analysis.npz:
  step         every n-th frame of the clip was used; frames.stabilised(clip) rebuilds them
  flow         (n,h/ds,w/ds,2) float32  displacement in VIDEO pixels (dy, dx): frame_i(x) ~ frame_0(x + flow_i(x)),
               i.e. the backward-warp offset: out(x) = still(x + flow(x))
  energy       (h,w) float32  rms difference to frame 0 over time (luma)
  shifts       (n,2) global shift removed per frame
Prints the numbers that decide whether the clip is usable.
"""
import argparse, sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
from skimage.registration import optical_flow_tvl1, phase_cross_correlation
sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, OBJECTS
import frames as fr


def luma(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def shift_img(a, dy, dx):
    return np.stack([ndi.shift(a[..., c], (dy, dx), order=1, mode="nearest") for c in range(a.shape[-1])], -1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip"); ap.add_argument("obj")
    ap.add_argument("--ds", type=int, default=2, help="flow is computed at 1/ds of the video size")
    ap.add_argument("--margin", type=int, default=50, help="px from the object's box that count as static")
    ap.add_argument("--step", type=int, default=1, help="use every n-th frame")
    ap.add_argument("--attach", type=float, default=15.0)
    ap.add_argument("--tight", type=float, default=0.3)
    ap.add_argument("--no-stab", action="store_true")
    a = ap.parse_args()

    F, st = fr.load(a.clip)
    F = F[:: a.step]
    n, h, w, _ = F.shape
    print(f"{a.clip}: {w}x{h} {st['fps']:.1f} fps, {n} frames (step {a.step})")
    G = luma(F)

    # --- static region: everything outside the object's neighbourhood (the object lies in the middle of the crop)
    from common import OBJECTS
    ids_box = OBJECTS[a.obj].get("ids_box")  # (x0,y0,x1,y1) in crop 1x px of what moves; falls back to the centre half
    bw = OBJECTS[a.obj]["box"][2] - OBJECTS[a.obj]["box"][0]
    k = bw / w
    if ids_box is None:
        ids_box = (w * k * 0.2, h * k * 0.15, w * k * 0.8, h * k * 0.8)
    x0, y0, x1, y1 = [int(v / k) for v in ids_box]
    static = np.ones((h, w), bool)
    static[max(0, y0 - a.margin): y1 + a.margin, max(0, x0 - a.margin): x1 + a.margin] = False
    print("static px:", static.mean())

    # --- global shift of each frame against frame 0 on the static region
    shifts = np.zeros((n, 2), np.float32)
    if not a.no_stab:
        for i in range(1, n):
            s, _, _ = phase_cross_correlation(G[0], G[i], upsample_factor=20, reference_mask=static, moving_mask=static)
            shifts[i] = s
        F = np.stack([F[0]] + [shift_img(F[i], *shifts[i]) for i in range(1, n)])
        G = luma(F)
    print("global shift (px): max |dy| %.2f max |dx| %.2f, rms %.2f" % (np.abs(shifts[:, 0]).max(), np.abs(shifts[:, 1]).max(), np.sqrt((shifts ** 2).mean())))

    # --- how much does the static part still change?
    d = np.abs(G - G[0])
    print("static region mean |diff| to frame 0: %.4f (max over time %.4f)" % (d[:, static].mean(), d[:, static].mean((1,)).max()))
    energy = np.sqrt(((G - G[0]) ** 2).mean(0))
    print("moving-part energy: p50 %.4f p99 %.4f max %.4f" % tuple(np.percentile(energy, [50, 99, 100])))

    # --- optical flow from every frame to the still (TV-L1 on luma at 1/ds size)
    ds = a.ds
    g_small = [ndi.zoom(ndi.gaussian_filter(g, 0.7), 1 / ds, order=1) for g in G]
    flows = np.zeros((n, g_small[0].shape[0], g_small[0].shape[1], 2), np.float32)
    for i in range(1, n):
        v, u = optical_flow_tvl1(g_small[i], g_small[0], attachment=a.attach, tightness=a.tight, num_warp=5, num_iter=30, tol=1e-4, prefilter=False)
        flows[i, ..., 0] = v * ds
        flows[i, ..., 1] = u * ds
        if i % 10 == 0:
            print(" flow", i, "max |f| %.2f px" % np.abs(flows[i]).max(), flush=True)

    out = ROOT / "work" / a.clip
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "analysis.npz", step=a.step, flow=flows.astype(np.float16), energy=energy.astype(np.float32),
                        shifts=shifts, fps=st["fps"] / a.step, k=k)
    print("saved", out / "analysis.npz")


if __name__ == "__main__":
    main()
