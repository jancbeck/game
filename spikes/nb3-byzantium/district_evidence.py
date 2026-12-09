#!/usr/bin/env python3
"""Build the evidence JPEGs of the district side test from the files in out/.
    district_evidence.py          -> evidence/district/*.jpg (quality 85, at most 1600 px wide)"""
import pathlib
import numpy as np
from PIL import Image, ImageDraw
import district_plan as dp
from district_overlay import overlay

Image.MAX_IMAGE_PIXELS = None
HERE = pathlib.Path(__file__).resolve().parent
OUT, EV = HERE / "out", HERE / "evidence" / "district"
INN_BOX, WEST_BOX = (1040, 630, 1562, 924), (675, 630, 1197, 924)   # game-screen windows in the 2K district
OW = 770                                                            # overlap of the two screens, px of 2560
FITS = {"a": (1374, 884, 14.9, 10.1), "b": (1374, 884, 14.9, 9.7), "c": (1402, 867, 14.9, 9.4)}


def save(im, name, width=1600):
    EV.mkdir(parents=True, exist_ok=True)
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.convert("RGB").save(EV / name, quality=85)
    print(name, im.size)


def label(im, text, xy=(8, 6)):
    d = ImageDraw.Draw(im)
    d.text(xy, text, fill=(255, 255, 255), font=dp.font(26), stroke_width=4, stroke_fill=(0, 0, 0))
    return im


def row(ims, gap=8):
    h = max(i.height for i in ims)
    c = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), "white")
    x = 0
    for i in ims:
        c.paste(i, (x, 0)); x += i.width + gap
    return c


def col(ims, gap=8):
    w = max(i.width for i in ims)
    c = Image.new("RGB", (w, sum(i.height for i in ims) + gap * (len(ims) - 1)), "white")
    y = 0
    for i in ims:
        c.paste(i, (0, y)); y += i.height + gap
    return c


def fit(im, w):
    return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)


def t1():
    save(Image.open(OUT / "district_plan.png"), "01_plan_given_to_model.jpg", 1400)
    a = overlay(OUT / "district_t1_a_0.jpg", *FITS["a"])
    save(label(a, "T1 candidate A (plan only) + plan footprints (yellow)", (20, 20)), "02_t1_candidate_a_plan_overlay.jpg")
    b = fit(overlay(OUT / "district_t1_b_0.jpg", *FITS["b"]), 1600)
    c = fit(overlay(OUT / "district_t1_c_0.jpg", *FITS["c"]), 1600)
    save(col([label(b, "T1 candidate B (plan only)"), label(c, "T1 candidate C (plan + box blockout in game camera)")]),
         "03_t1_candidates_b_c_plan_overlay.jpg")


def t2():
    l = Image.open(OUT / "district_t2_inn_lanczos_crop.png")
    u = Image.open(OUT / "district_t2_inn_8k_crop.png")
    def sbs(x, y, w=796, h=860):
        return row([label(l.crop((x, y, x + w, y + h)), "2K, Lanczos x4"),
                    label(u.crop((x, y, x + w, y + h)), "8K upscale task")])
    save(sbs(700, 560), "04_t2_upscale_inn_1to1_lanczos_vs_8k.jpg")
    save(sbs(0, 600, 796, 840), "05_t2_upscale_shops_1to1_lanczos_vs_8k.jpg")


def t2b():
    """Four ways to get 60 to 73 px per metre, all at 1:1."""
    u = Image.open(OUT / "district_t2_inn_8k_crop.png").crop((700, 560, 1496, 1260))
    r = Image.open(OUT / "district_t2_inn_repaint8k_crop.png").crop((700, 560, 1496, 1260))
    n = Image.open(OUT / "district_t1_native8k_inn_crop.png").crop((700, 450, 1496, 1150))
    z = Image.open(OUT / "district_t3_zoom_inn_0.jpg").crop((1000, 700, 1796, 1400))
    save(col([row([label(u, "8K upscale task of A"), label(r, "8K edit of A: 'repaint with more detail'")]),
              row([label(n, "8K generated from the plan (other sample)"), label(z, "T3 zoom of one screen (2560 x 1440)")])]),
         "06_t2_8k_three_ways_vs_zoom_1to1.jpg")


def t3():
    src = Image.open(OUT / "district_t1_a_0.jpg")
    inn, west = Image.open(OUT / "district_t3_zoom_inn_0.jpg"), Image.open(OUT / "district_t3_zoom_west_0.jpg")
    soft = src.crop(INN_BOX).resize((1600, 900), Image.LANCZOS)
    save(col([label(soft, "T3 input: 522 x 294 px crop of the 2K district (enlarged)"),
              label(fit(inn, 1600), "T3 output: generative zoom to 2560 x 1440")]), "07_t3_zoom_inn_input_vs_output.jpg")
    sa = src.crop((INN_BOX[0], INN_BOX[1], WEST_BOX[2], INN_BOX[3])).resize((OW, 1440), Image.LANCZOS)
    a, b = inn.crop((0, 0, OW, 1440)), west.crop((2560 - OW, 0, 2560, 1440))
    save(row([label(sa, "district 2K"), label(a, "zoom of screen 1"), label(b, "zoom of screen 2")]).crop((0, 150, 3 * OW + 16, 1440)),
         "08_t3_overlap_same_place_painted_twice.jpg")
    def mosaic(feather):
        m = Image.new("RGB", (5120 - OW, 1440)); m.paste(west, (0, 0))
        x0 = OW // 2 - feather // 2
        ramp = np.clip((np.arange(2560) - x0) / max(feather, 1), 0, 1)
        m.paste(inn, (2560 - OW, 0), Image.fromarray((np.tile(ramp, (1440, 1)) * 255).astype("uint8")))
        return m
    box = (1575, 380, 2775, 1280)   # 1:1 window, seam centre at x = 2175 -> 600 in the window
    save(row([label(mosaic(0).crop(box), "hard seam (centre of this crop)"),
              label(mosaic(300).crop(box), "feathered over 300 px")]), "09_t3_seam_two_screens_hard_vs_feather.jpg", 1600)
    p = src.copy(); p.paste(inn.resize((522, 294), Image.LANCZOS), INN_BOX[:2])
    d = ImageDraw.Draw(p)
    v = p.crop((840, 500, 1760, 1050)).resize((1600, 957), Image.LANCZOS)
    save(label(v, "T3: zoom scaled down and pasted back into the 2K district (window x 1040-1562, y 630-924)"),
         "10_t3_zoom_pasted_back_into_district.jpg")


def t4():
    inn = Image.open(OUT / "district_t3_zoom_inn_0.jpg")
    names = [("independent", "district_t3_zoom_west_0.jpg"), ("with neighbour as image 2", "district_t4_zoom_west_ref_0.jpg"),
             ("neighbour pixels pre-filled", "district_t4_zoom_west_prefill_0.jpg")]
    strips = [label(inn.crop((0, 250, OW, 1300)), "screen 1 (target)")]
    for n, f in names:
        strips.append(label(Image.open(OUT / f).crop((2560 - OW, 250, 2560, 1300)), "screen 2: " + n))
    save(row(strips), "11_t4_overlap_agreement_three_ways.jpg")
    crops = [label(Image.open(OUT / f).crop((1000, 380, 2560, 1100)), "screen 2, " + n + " (1:1; overlap starts at x = 790)")
             for n, f in names]
    save(col(crops), "12_t4_quality_step_inside_screen_1to1.jpg", 1560)


if __name__ == "__main__":
    import sys
    for f in (sys.argv[1:] or ["t1", "t2", "t2b", "t3", "t4"]):
        globals()[f]()
