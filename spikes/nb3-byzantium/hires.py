#!/usr/bin/env python3
"""A 2x plate for zoom: the 1x plate repainted in overlapping crops at twice the size.

    hires.py paint     four tiles of 1360x765 -> 2720x1530, each keeps a strip of its finished neighbours
    hires.py measure   shift, changed pixels and joins against the 1x plate -> evidence/hires/measure.json
"""
import csv, json, pathlib, sys, threading
import numpy as np
from PIL import Image
import nb3, district_measure as dm

HERE = pathlib.Path(__file__).resolve().parent
OUT, PR, EV = HERE / "out", HERE / "prompts", HERE / "evidence" / "hires"
SRC = HERE / "page" / "img" / "plate_flat.jpg"
W, H = 2560, 1440
TW, TH = 1360, 765                    # one tile at 1x; the model returns 2720x1530
XS, YS = [0, W - TW], [0, H - TH]     # 160 px and 90 px of overlap at 1x, 11.8 %
OVX, OVY = 2 * (TW - XS[1]), 2 * (TH - YS[1])
CAP = 3.0


def spent():
    with open(nb3.LEDGER) as f:
        return sum(float(r["usd"]) for r in csv.DictReader(f) if r["name"].startswith("hires_"))


def soft():
    p = OUT / "hires_soft.png"
    if not p.exists():
        Image.open(SRC).convert("RGB").resize((2 * W, 2 * H), Image.LANCZOS).save(p)
    return Image.open(p)


def win(i, j):
    return (2 * XS[i], 2 * YS[j], 2 * XS[i] + 2 * TW, 2 * YS[j] + 2 * TH)


def result(i, j):
    p = OUT / f"hires_{i}{j}_0.jpg"
    if not p.exists():
        return None
    im = Image.open(p).convert("RGB")
    return im if im.size == (2 * TW, 2 * TH) else im.resize((2 * TW, 2 * TH), Image.LANCZOS)


def paint(i, j, canvas):
    got = result(i, j)
    if got is None:
        if spent() > CAP - 0.2:
            raise SystemExit("hires cap reached")
        w = win(i, j)
        inp = soft().crop(w)
        strip = []
        if i:
            inp.paste(canvas.crop((w[0], w[1], w[0] + OVX, w[3])), (0, 0)); strip.append(f"the left {OVX} pixels")
        if j:
            inp.paste(canvas.crop((w[0], w[1], w[2], w[1] + OVY)), (0, 0)); strip.append(f"the top {OVY} pixels")
        ip = OUT / f"hires_{i}{j}_in.png"
        inp.save(ip)
        prompt = (PR / "hires_strip.txt").read_text().replace("STRIP", "A strip (" + " and ".join(strip) + ")") if strip \
            else (PR / "hires_first.txt").read_text()
        nb3.call(f"hires_{i}{j}", prompt, [ip], size=f"{2 * TW}x{2 * TH}", thinking="high", cap=50)
        got = result(i, j)
    return got


def fade_in(canvas, t, i, j):
    """Lay a tile on the canvas with a cross-fade over its kept strips."""
    w = win(i, j)
    m = np.ones((2 * TH, 2 * TW), np.float32)
    if i: m[:, :OVX] *= np.linspace(0, 1, OVX)[None, :]
    if j: m[:OVY, :] *= np.linspace(0, 1, OVY)[:, None]
    base = np.asarray(canvas.crop(w), np.float32)
    canvas.paste(Image.fromarray((base * (1 - m[..., None]) + np.asarray(t, np.float32) * m[..., None]).astype(np.uint8)), w[:2])


def run():
    canvas = Image.new("RGB", (2 * W, 2 * H))
    canvas.paste(paint(0, 0, canvas), (0, 0))
    res = {}
    def one(i, j): res[(i, j)] = paint(i, j, canvas)
    th = [threading.Thread(target=one, args=a) for a in ((1, 0), (0, 1))]
    [t.start() for t in th]; [t.join() for t in th]
    fade_in(canvas, res[(1, 0)], 1, 0); fade_in(canvas, res[(0, 1)], 0, 1)
    fade_in(canvas, paint(1, 1, canvas), 1, 1)
    canvas.save(OUT / "hires_A.png")
    print("done, spend", round(spent(), 2))


def measure(name="hires_A.png"):
    src = Image.open(SRC).convert("RGB")
    up = Image.open(OUT / name).convert("RGB")
    down = up.resize((W, H), Image.LANCZOS)
    d = np.abs(dm.arr(src) - dm.arr(down)).max(2)
    r = {"file": name, "mad_at_1x": round(dm.mad(src, down), 2),
         "share_changed_over_24": round(float((d > 24).mean()), 4), "share_changed_over_48": round(float((d > 48).mean()), 4),
         "mean_rgb_1x": dm.mean_rgb(src), "mean_rgb_2x": dm.mean_rgb(up),
         "detail_2x": round(dm.highpass_energy(up), 2), "detail_lanczos": round(dm.highpass_energy(soft()), 2)}
    # local shift at 2x scale, on a grid of 8 x 6 blocks, against the plain enlargement
    g = dm.offsets_grid(soft(), up, 8, 6)
    r["block_offsets_2x_px"] = [[c[:2] for c in row] for row in g]
    r["largest_block_offset_2x_px"] = max(max(abs(c[0]), abs(c[1])) for row in g for c in row)
    json.dump(r, open(EV / f"measure_{pathlib.Path(name).stem}.json", "w"), indent=1)
    print(json.dumps(r))
    return r


if __name__ == "__main__":
    EV.mkdir(parents=True, exist_ok=True)
    {"paint": run, "measure": lambda: measure(*sys.argv[2:])}[sys.argv[1]]()
