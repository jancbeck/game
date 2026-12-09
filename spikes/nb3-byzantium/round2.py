"""Second batch of calls: repeatability, shadowless masters, sun-guided masters, paint first.
    round2.py a   -> the calls that need nothing but the box pictures and the first master
    round2.py b   -> the sun relights of the shadowless plate (needs out/flat_a_0.*)"""
import sys, pathlib, threading
import numpy as np
from PIL import Image
import nb3
HERE = pathlib.Path(__file__).resolve().parent
P, OUT, GEO = HERE / "prompts", HERE / "out", HERE / "page" / "geo"
SZ = "2560x1440"
SUNTEXT = {"afternoon": "a clear afternoon sun standing in the south-west, 45 degrees high, so that shadows fall away to the upper right",
           "early": "a clear low morning sun standing in the south-east, 32 degrees high, so that long shadows fall away to the upper left"}


def run(name, prompt, images, **kw):
    try:
        nb3.call(name, prompt, images, size=SZ, thinking="high", **kw)
    except Exception as e:
        print(name, "FAILED", str(e)[:300])


def first(stem):
    return next(p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".jpg", ".png"))


def batch_a():
    master = (P / "master.txt").read_text()
    jobs = [("master_b", master, [GEO / "blockout.png"]),
            ("flat_a", (P / "flat_edit.txt").read_text(), [OUT / "master_a_0.jpg"]),
            ("master_flat", (P / "master_flat.txt").read_text(), [GEO / "blockout_flat.png"]),
            ("master_sun", (P / "master_sun.txt").read_text(), [GEO / "blockout_afternoon.png"]),
            ("paint_first", (P / "paint_first.txt").read_text(), [])]
    ts = [threading.Thread(target=run, args=j) for j in jobs]
    [t.start() for t in ts]; [t.join() for t in ts]
    if list(OUT.glob("master_b_0.*")):
        run("dec_b", (P / "decompose_all.txt").read_text(), [first("master_b")], text=True)


def batch_b(base="flat_a"):
    flat = np.asarray(Image.open(first(base)).convert("RGB").resize((2560, 1440)), np.float32)
    jobs = []
    for sun in ("afternoon", "early"):
        lit = np.asarray(Image.open(GEO / f"lit_{sun}.png").convert("L"), np.float32)[..., None] / 255
        film = flat * (lit + (1 - lit) * np.array([0.50, 0.52, 0.62]))       # the shadows laid on by multiplication
        f = OUT / f"film_{base}_{sun}.png"
        Image.fromarray(np.clip(film, 0, 255).astype(np.uint8)).save(f)
        jobs.append((f"sun_guide_{sun}", (P / "sun_guide.txt").read_text().replace("SUNTEXT", SUNTEXT[sun]), [first(base), GEO / f"blockout_{sun}.png"]))
        jobs.append((f"sun_polish_{sun}", (P / "sun_polish.txt").read_text().replace("SUNTEXT", "as if lit by " + SUNTEXT[sun]), [f]))
    ts = [threading.Thread(target=run, args=j) for j in jobs]
    [t.start() for t in ts]; [t.join() for t in ts]


if __name__ == "__main__":
    {"a": batch_a, "b": batch_b}[sys.argv[1]](*sys.argv[2:])
