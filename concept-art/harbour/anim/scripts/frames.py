"""Clip -> numpy stack. frames.py <raw/name.mp4> prints size, fps, frame count and writes work/<name>/f%04d.png.
As a module: load(name) -> float32 array (n, h, w, 3) in 0..1 (sRGB-encoded)."""
import subprocess, sys, json
import numpy as np
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"


def probe(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_frames,duration,pix_fmt,codec_name", "-of", "json", str(path)],
                       capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    n, d = map(int, s["r_frame_rate"].split("/"))
    s["fps"] = n / d
    return s


def load(name, scale_to=None):
    """All frames of raw/<name>.mp4 as float32 (n, h, w, 3)."""
    p = ROOT / "raw" / f"{name}.mp4"
    s = probe(p)
    w, h = s["width"], s["height"]
    cmd = [FFMPEG, "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32) / 255
    return a, s


def stabilised(clip):
    """The frames analyse.py used: every `step`-th frame of raw/<clip>.mp4 with the measured global shifts removed."""
    from scipy import ndimage as ndi
    z = np.load(ROOT / "work" / clip / "analysis.npz")
    F, _ = load(clip)
    F = F[:: int(z["step"])]
    sh = z["shifts"]
    if np.abs(sh).max() > 0:
        F = np.stack([F[0]] + [np.stack([ndi.shift(F[i][..., c], tuple(sh[i]), order=1, mode="nearest") for c in range(3)], -1) for i in range(1, len(F))])
    return F


if __name__ == "__main__":
    name = sys.argv[1]
    a, s = load(name)
    print(name, s["width"], s["height"], s["fps"], "fps", a.shape[0], "frames", s["codec_name"], s["pix_fmt"])
    out = ROOT / "work" / name
    out.mkdir(parents=True, exist_ok=True)
    for i in range(0, a.shape[0], max(1, a.shape[0] // 12)):
        Image.fromarray((a[i] * 255 + .5).astype(np.uint8)).save(out / f"f{i:04d}.png")
