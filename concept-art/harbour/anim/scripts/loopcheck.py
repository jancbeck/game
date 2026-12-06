"""Loop seam of a rendered result (made with --loops 2): mean |frame_t - frame_t-1| over the clip, and at the seam.
A seam ratio near 1 means the wrap is as smooth as any other step. loopcheck.py <mp4> [<mp4> ...]"""
import subprocess, sys
import numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import frames as fr
for path in sys.argv[1:]:
    p = fr.probe(path); w, h = p["width"], p["height"]
    raw = subprocess.run([fr.FFMPEG, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    A = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    n = A.shape[0] // 2
    step = np.abs(A[1:] - A[:-1]).mean((1, 2))
    seam = step[n - 1]
    inner = np.delete(step, [n - 1])
    print(f"{path.split('/')[-1]:42s} {n} frames/loop  step mean {inner.mean():.3f} max {inner.max():.3f}  seam {seam:.3f}  ratio {seam / inner.mean():.2f}   |last-first| {np.abs(A[n-1]-A[0]).mean():.3f}")
