"""Wind from the flow modes: keep K spatial modes of a clip, replace the looping time coefficients by a
non-repeating signal with the same spectrum and size, write work/<clip>_synth<K>/ (a pseudo clip for render.py).

    synth.py <clip> [--k 4] [--seconds 40] [--fps 12] [--seed 1]

Each coefficient c_k(t) of the clip is fitted by its strongest FFT line (amplitude, frequency, phase). The synthetic
coefficient uses that line with a slowly wandering phase and a gust envelope (amplitude 0.55..1.25 of the fitted one).
The mean flow is kept constant."""
import argparse, shutil, sys
import numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT

ap = argparse.ArgumentParser()
ap.add_argument("clip"); ap.add_argument("--k", type=int, default=4); ap.add_argument("--seconds", type=float, default=40)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
m = np.load(ROOT / "work" / a.clip / "modes.npz"); z = np.load(ROOT / "work" / a.clip / "analysis.npz")
fps = float(z["fps"]); coef = m["coef"][:, : a.k]; n = coef.shape[0]
rng = np.random.default_rng(a.seed)
T = int(a.seconds * fps); t = np.arange(T) / fps
# a gust envelope shared by all modes, and a slow phase wander
env = 0.9 + 0.35 * np.sin(2 * np.pi * 0.071 * t + 1.3) * np.sin(2 * np.pi * 0.113 * t + 0.4)
wander = 0.35 * np.sin(2 * np.pi * 0.047 * t + 0.7) + 0.2 * np.sin(2 * np.pi * 0.093 * t + 2.1)
C = np.zeros((T, a.k), np.float32)
tt = np.arange(n) / fps
for k in range(a.k):
    c = coef[:, k] - coef[:, k].mean()
    F = np.fft.rfft(c * np.hanning(n)); fr = np.fft.rfftfreq(n, 1 / fps)
    j = 1 + np.argmax(np.abs(F[1:]))
    # least-squares amplitude and phase at the peak frequency (parabolic refinement of f)
    f0 = fr[j]
    A = np.stack([np.cos(2 * np.pi * f0 * tt), np.sin(2 * np.pi * f0 * tt)], 1)
    ab, *_ = np.linalg.lstsq(A, c, rcond=None)
    amp, ph = np.hypot(*ab), np.arctan2(-ab[1], ab[0])
    C[:, k] = coef[:, k].mean() + env * amp * np.cos(2 * np.pi * f0 * t + ph + wander * (1 + 0.3 * k) + rng.uniform(0, 0.4))
    print(f"mode {k}: line {f0:.2f} Hz amplitude {amp:.2f} (measured rms {c.std() * 1.414:.2f})")
flow = (m["mean"][None] + np.einsum("tk,khwc->thwc", C, m["modes"][: a.k])).astype(np.float32)
out = ROOT / "work" / f"{a.clip}_synth{a.k}"
out.mkdir(exist_ok=True)
np.savez_compressed(out / "analysis.npz", step=1, flow=flow, energy=z["energy"], shifts=z["shifts"][:1], fps=fps, k=float(z["k"]))
shutil.copy(ROOT / "work" / a.clip / "mask.png", out / "mask.png")
print("wrote", out, flow.shape, "max |f| %.2f px" % np.abs(flow).max())
