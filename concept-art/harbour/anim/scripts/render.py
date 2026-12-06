"""Composite an animated object over the real painting, offline, and write an mp4 (crop at 1:1).

    render.py <clip> <object> --time noon [--mode flow|colour|ratio] [--scale 1] [--loops 2] [--fps 24]
              [--gain 1.0] [--smooth 0] [--out out/name.mp4] [--up2]

modes
  flow    the painting of --time is displaced by the clip's flow inside the object mask:
            out(x) = still(x + mask(x) * gain * flow_t(x))
  colour  the clip's own pixels replace the painting inside the mask (a colour flipbook)
  ratio   still * lowpass(clip_t) / lowpass(clip_0) inside the mask (the clip's light and colour change, painting's detail)
--smooth sigma (flow-grid px) applied to the flow before use; --up2 renders at 2x from the up2 painting.
"""
import argparse, subprocess, sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, OBJECTS, crop
FFMPEG = "/opt/homebrew/bin/ffmpeg"


def resize(a, w, h):
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32), mode="F").resize((w, h), Image.BILINEAR)) for c in range(a.shape[-1])], -1)


def warp(img, dy, dx, order=1):
    """Backward warp: out(y,x) = img(y+dy, x+dx), bilinear, edge clamp."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    coords = [yy + dy, xx + dx]
    return np.stack([ndi.map_coordinates(img[..., c], coords, order=order, mode="nearest") for c in range(img.shape[-1])], -1)


def loop_weights(n, close):
    """1 everywhere, ramping to 0 over the last `close` frames: the animation ends on the still."""
    w = np.ones(n, np.float32)
    if close:
        t = np.linspace(0, 1, close + 2)[1:-1]
        w[n - close:] = 0.5 + 0.5 * np.cos(np.pi * t)
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip"); ap.add_argument("obj"); ap.add_argument("--time", default="noon")
    ap.add_argument("--mode", default="flow"); ap.add_argument("--gain", type=float, default=1.0)
    ap.add_argument("--smooth", type=float, default=0.0); ap.add_argument("--loops", type=int, default=2)
    ap.add_argument("--close", type=int, default=0, help="frames over which the animation fades back to the still")
    ap.add_argument("--up2", action="store_true"); ap.add_argument("--out")
    ap.add_argument("--order", type=int, default=1, help="resampling: 1 bilinear (plain GPU), 3 cubic (Catmull-Rom in the shader)")
    ap.add_argument("--mask", help="mask png (default work/<clip>/mask.png)")
    ap.add_argument("--blend", help="second time of day, e.g. night; with --mix the painting shown is the mix")
    ap.add_argument("--mix", type=float, default=0.0)
    ap.add_argument("--cmp", action="store_true", help="side by side: still | animated | difference x6")
    ap.add_argument("--fps", type=float, help="source frame rate override")
    ap.add_argument("--outfps", type=float, default=24, help="output rate; flow and clip frames are interpolated linearly in time, as the game's shader does")
    a = ap.parse_args()

    z = np.load(ROOT / "work" / a.clip / "analysis.npz")
    flow = z["flow"].astype(np.float32); F = None; fps = a.fps or float(z["fps"]); k = float(z["k"])
    n = flow.shape[0]
    x0, y0, x1, y1 = OBJECTS[a.obj]["box"]
    S = 2 if a.up2 else 1
    W, H = (x1 - x0) * S, (y1 - y0) * S
    still = np.asarray(crop(a.time, a.obj, a.up2), np.float32) / 255
    if a.blend:
        still = (1 - a.mix) * still + a.mix * np.asarray(crop(a.blend, a.obj, a.up2), np.float32) / 255
    mp = Path(a.mask) if a.mask else ROOT / "work" / a.clip / "mask.png"
    M = np.asarray(Image.open(mp).resize((W, H), Image.BILINEAR), np.float32) / 255

    # flow in output px: video px -> picture px (k) -> output px (S)
    fw = flow.shape[2]
    sc = k * S
    fl = []
    for i in range(n):
        f = flow[i]
        if a.smooth:
            f = np.stack([ndi.gaussian_filter(f[..., c], a.smooth) for c in range(2)], -1)
        fl.append(resize(f, W, H) * sc * a.gain)
    wts = loop_weights(n, a.close)
    if a.mode in ("colour", "ratio"):
        import frames as fr
        F = fr.stabilised(a.clip)
        Fr = [resize(F[i], W, H) for i in range(n)]
        lp = lambda im: np.stack([ndi.gaussian_filter(im[..., c], 6 * S) for c in range(3)], -1)
        lp0 = lp(Fr[0])

    def at(t):
        """Frame index position t (float) -> interpolated flow, weight, clip frame."""
        i0 = int(np.floor(t)) % n; i1 = (i0 + 1) % n if t < n - 1 else n - 1; fr_ = t - np.floor(t)
        if t >= n - 1:
            i0 = i1 = n - 1; fr_ = 0.0
        return i0, i1, fr_

    seq = []
    total = n / fps
    for j in range(int(round(total * a.outfps))):
        t = j / a.outfps * fps
        i0, i1, w_ = at(t)
        wt = loop_weights(n, a.close)
        wv = wt[i0] * (1 - w_) + wt[i1] * w_
        if a.mode == "flow":
            f = (fl[i0] * (1 - w_) + fl[i1] * w_) * wv
            out = warp(still, f[..., 0] * M, f[..., 1] * M, a.order)
        elif a.mode == "colour":
            c = Fr[i0] * (1 - w_) + Fr[i1] * w_
            c = c * wv + Fr[0] * (1 - wv)
            out = still * (1 - M[..., None]) + c * M[..., None]
        elif a.mode == "ratio":
            c = Fr[i0] * (1 - w_) + Fr[i1] * w_
            r = lp(c) / np.maximum(lp0, 1e-3)
            r = 1 + (r - 1) * wv
            out = still * (1 + (r - 1) * M[..., None])
        seq.append((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8))
    frames = seq * a.loops
    fps = a.outfps

    name = a.out or str(ROOT / "out" / f"{a.obj}_{a.time}_{a.mode}.mp4")
    Path(name).parent.mkdir(exist_ok=True)
    ow = W * (3 if a.cmp else 1)
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{H}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart", name]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    still8 = (still * 255 + .5).astype(np.uint8)
    for f in frames:
        if a.cmp:
            d = np.clip(np.abs(f.astype(np.int16) - still8) * 6, 0, 255).astype(np.uint8)
            f = np.concatenate([still8, f, d], 1)
        p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait()
    # numbers: how much moves, and how far
    mot = np.stack([np.abs(s.astype(np.float32) / 255 - still).max(-1) for s in seq])
    print(f"{name}: {W}x{H} {fps:.0f} fps, {len(frames)} frames; max |out-still| %.3f; mean over object %.4f; changed outside mask>0.02: %.5f" % (
        mot.max(), (mot.mean(0) * M).sum() / M.sum(), (mot.max(0) * (M < 0.02)).max()))


if __name__ == "__main__":
    main()
