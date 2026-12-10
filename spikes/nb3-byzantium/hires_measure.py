#!/usr/bin/env python3
"""Compare the 2x plates: A NB3 tiles with kept strips, A+ the same with the 1x plate's coarse colour put back,
B the project's gpt-image upscaler, C Lanczos. Writes evidence/hires/measure.json and the 1:1 crops."""
import json, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
import district_measure as dm
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "scripts"))
import upscale_painting as up
OUT, EV = HERE / "out", HERE / "evidence" / "hires"
src = Image.open(HERE / "page/img/plate_flat.jpg").convert("RGB")
W, H = src.size
soft = Image.open(OUT / "hires_soft.png").convert("RGB")

# A+: detail from the repaint, everything coarser than 10 px (at 2x) from the original
a = np.asarray(Image.open(OUT / "hires_A.png").convert("RGB"), np.float32); ref = np.asarray(soft, np.float32)
for c in range(3):
    a[:, :, c] += gaussian_filter(ref[:, :, c] - a[:, :, c], up.KEEP_SIGMA)
Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)).save(OUT / "hires_Aplus.png")

V = {"A": "hires_A.png", "A+": "hires_Aplus.png", "B": "hires_B.png", "C": "hires_soft.png"}
res = {}
for k, f in V.items():
    im = Image.open(OUT / f).convert("RGB")
    down = im.resize((W, H), Image.LANCZOS)
    d = np.abs(dm.arr(src) - dm.arr(down)).max(2)
    off = up.offsets(src, im, block=128, reach=4)          # px at 1x per block of 128
    g = dm.offsets_grid(soft, im, 8, 6)
    lowdiff = np.abs(gaussian_filter(dm.arr(soft) - dm.arr(im), (10, 10, 0))).mean()
    res[k] = {"mad_at_1x": round(dm.mad(src, down), 2), "share_px_changed_over_24_at_1x": round(float((d > 24).mean()), 4),
              "share_px_changed_over_48_at_1x": round(float((d > 48).mean()), 4),
              "blocks_1px_or_more_off": round(float((off >= 1).mean()), 3), "blocks_2px_or_more_off": round(float((off > 1).mean()), 3),
              "largest_block_shift_2x_px": max(max(abs(c[0]), abs(c[1])) for r in g for c in r),
              "detail_fine_2px": round(dm.highpass_energy(im, 2), 2), "detail_1px": round(dm.highpass_energy(im, 1), 2),
              "coarse_colour_drift": round(float(lowdiff), 2), "mean_rgb": dm.mean_rgb(im)}
# joins of A: the kept strips start at x = 2400 and y = 1350 (2x px), the cross-fade is 320 / 180 px wide
ga = dm.grey(Image.open(OUT / "hires_A.png"))
def jump(g, pos, axis):
    return round(float(np.abs(np.take(g, pos, axis) - np.take(g, pos - 1, axis)).mean()), 2)
res["A"]["join_jump_vertical_at_2400_2560_2720"] = [jump(ga, p, 1) for p in (2400, 2560, 2720)]
res["A"]["join_jump_horizontal_at_1350_1440_1530"] = [jump(ga, p, 0) for p in (1350, 1440, 1530)]
res["A"]["jump_inside_vertical_horizontal"] = [jump(ga, 1200, 1), jump(ga, 700, 0)]
json.dump(res, open(EV / "measure.json", "w"), indent=1)
for k, v in res.items(): print(k, v)

# 1:1 crops at 2x: C, B, A+ side by side
SPOTS = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
font = ImageFont.load_default(28)
show = []
for n, (name, (x, y)) in enumerate(SPOTS.items(), 1):
    cw, ch = 840, 620
    sheet = Image.new("RGB", (3 * cw + 20, ch + 44), (20, 18, 16)); dr = ImageDraw.Draw(sheet)
    for i, (lab, f) in enumerate((("C  plain enlargement (Lanczos)", "hires_soft.png"), ("B  GPT image tiles, laid onto the 1x plate", "hires_B.png"), ("A+  Nano Banana tiles, coarse colour from the 1x plate", "hires_Aplus.png"))):
        im = Image.open(OUT / f).convert("RGB").crop((2 * x, 2 * y, 2 * x + cw, 2 * y + ch))
        sheet.paste(im, (i * (cw + 10), 44)); dr.text((i * (cw + 10) + 6, 6), lab, fill=(240, 230, 210), font=font)
    f = f"{n:02d}_{name}_1to1.jpg"; sheet.save(EV / f, quality=90)
    show.append({"file": f, "title": f"2x plate, {name.replace('_', ' ')}, shown 1:1", "caption": "Left: the 1x plate enlarged. Middle: GPT image tiles. Right: Nano Banana tiles. Same spot, at the size it has at zoom 2."})
json.dump(show, open(EV / "show.json", "w"), indent=1)
