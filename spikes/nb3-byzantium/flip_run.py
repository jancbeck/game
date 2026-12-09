#!/usr/bin/env python3
"""Flipbook track: the generation calls. Usage: flip_run.py <step> [args]"""
import sys, pathlib, concurrent.futures as cf
from PIL import Image
import nb3, flip_lib as L

OUT = L.OUT
CROP = OUT / "flip_crop.png"            # 640 x 512, native pixels of the master
CROP2 = OUT / "flip_crop2x.png"         # the same crop, Lanczos 2x (1280 x 1024)
MASK2 = OUT / "flip_water_mask2x.png"

KEEP = ("Keep everything that is not water exactly identical to the input, pixel for pixel: the stone "
        "basin and its rim, the bowl, the pillar, the paving stones, the steps, the wall, the plants, "
        "the framing, the colours, the light and the brush style. Do not move, redraw, sharpen or "
        "relight anything that is not water.")
WATER = ("the thin jets of water falling from the bowl into the basin, the small spout on top of the "
         "pillar, and the ripple rings on the water in the bowl and in the basin")

CHAIN_FIRST = (
    "This painting of a fountain is frame 1 of a 10-frame looping animation that plays at 8 frames per "
    "second. Paint frame 2: the same picture one eighth of a second later. Only the water moves: " + WATER +
    ". The bright streaks in the falling jets slide a little further down, the splash where each jet "
    "lands changes shape a little, and each ripple ring spreads outward by about a tenth of the gap to "
    "the next ring. The motion is calm and small. " + KEEP)
CHAIN_NEXT = (
    "Paint frame {k}: one eighth of a second after frame {p}. The water moves on in the same direction "
    "and at the same calm speed as before: streaks in the jets slide further down, ripple rings spread "
    "a little further outward, new rings start at the centre of each splash. " + KEEP)
CHAIN_LAST = (
    "Paint frame 10, the last frame. One eighth of a second after frame 9, and one eighth of a second "
    "before frame 1: the loop plays 10, then 1 again. The water must be in the state that leads "
    "smoothly back into frame 1 (the first image of this conversation). " + KEEP)

BRANCH = (
    "This painting of a fountain is frame 1 of a 10-frame looping animation (8 frames per second). "
    "Paint frame {k} of 10: the same picture {t:.2f} seconds later. Only the water moves: " + WATER +
    ". One full cycle takes 10 frames: in one cycle every ripple ring spreads outward exactly as far as "
    "the next ring was, and every bright streak in a falling jet slides down by its own length. Frame "
    "{k} is at phase {ph} percent of that cycle: move each ring outward by {ph} percent of the gap to "
    "the next ring, and each streak down by {ph} percent of its length. " + KEEP)

SHEET = (
    "Make an animation sprite sheet from this painting of a fountain. The sheet is a grid of 5 columns "
    "and 2 rows with no gaps, no borders, no numbers and no text. Each of the 10 cells is the complete "
    "input picture, same framing, same scale, same position, so that the cells line up exactly when "
    "they are cut apart and played in place. Reading order left to right, top row then bottom row, the "
    "cells are frames 1 to 10 of a looping animation at 8 frames per second. Frame 1 is the input "
    "picture unchanged. From cell to cell only the water moves: " + WATER + ". In each next frame the "
    "bright streaks in the jets slide a little further down and each ripple ring spreads a little "
    "further outward, calm and even; frame 10 leads back into frame 1. " + KEEP)

MASKED = (
    "Edit only the white area of the mask, which covers the water of the fountain. " + "{body} "
    "Everything in the black area of the mask stays exactly as it is.")


def prep():
    c = Image.open(CROP)
    c.resize((1280, 1024), Image.LANCZOS).save(CROP2)
    Image.open(OUT / "flip_water_mask.png").resize((1280, 1024), Image.LANCZOS).point(
        lambda v: 255 if v > 127 else 0).save(MASK2)


def probe():
    """Which size and thinking level reproduce the still parts best? One branch frame each."""
    p = BRANCH.format(k=4, t=3 / 8, ph=30)
    L.save_prompt("flip_branch", BRANCH)
    jobs = [("flip_probe_1x_min", CROP, "640x512", "minimal"),
            ("flip_probe_2x_min", CROP2, "1280x1024", "minimal"),
            ("flip_probe_2x_med", CROP2, "1280x1024", "medium")]
    with cf.ThreadPoolExecutor(4) as ex:
        fs = [ex.submit(nb3.call, n, p, [img], size=s, thinking=t) for n, img, s, t in jobs]
        for f in fs:
            try: f.result()
            except Exception as e: print("ERR", e)


def masktest():
    body = ("Paint the water one eighth of a second later: the bright streaks in the falling jets slide "
            "a little further down and each ripple ring spreads a little outward.")
    p = MASKED.format(body=body)
    L.save_prompt("flip_masked", MASKED)
    nb3.call("flip_masktest", p, [CROP2, MASK2], size="1280x1024", thinking="minimal",
             roles=["base_image", "mask"])


def chain(tag="flip_chain", img=CROP2, size="1280x1024", thinking="minimal", n=10):
    L.save_prompt("flip_chain", "TURN 1 (with the crop):\n" + CHAIN_FIRST + "\n\nTURNS 2..8:\n" +
                  CHAIN_NEXT + "\n\nLAST TURN:\n" + CHAIN_LAST)
    turns = None
    for k in range(2, n + 1):
        if k == 2: p, imgs = CHAIN_FIRST, [img]
        elif k == n: p, imgs = CHAIN_LAST, []
        else: p, imgs = CHAIN_NEXT.format(k=k, p=k - 1), []
        _, turns = nb3.call(f"{tag}_{k:02d}", p, imgs, size=size, thinking=thinking, history=turns)


def branch(tag="flip_branch", img=CROP2, size="1280x1024", thinking="minimal", n=10):
    with cf.ThreadPoolExecutor(5) as ex:
        fs = [ex.submit(nb3.call, f"{tag}_{k:02d}", BRANCH.format(k=k, t=(k - 1) / 8, ph=(k - 1) * 10),
                        [img], size=size, thinking=thinking) for k in range(2, n + 1)]
        for f in fs:
            try: f.result()
            except Exception as e: print("ERR", e)


def sheet(tag="flip_sheet", size="3200x1024", thinking="high"):
    L.save_prompt("flip_sheet", SHEET)
    nb3.call(tag, SHEET, [CROP], size=size, thinking=thinking)


# ---- round 2 ---------------------------------------------------------------------------------
SLOW_FIRST = (
    "This painting of a fountain is frame 1 of a looping animation of its water. The loop is 8 frames "
    "long: after 8 frames every ripple ring has arrived exactly where the next ring outward was in "
    "frame 1, so frame 9 would look the same as frame 1. Paint frame 2. Only the water moves: " + WATER +
    ". The step is very small: each ripple ring moves outward by one eighth of the gap to the next "
    "ring (only a few pixels), and the bright streaks in the falling jets slide down by one eighth of "
    "their length. The jets stay where they are and keep their shape; the splashes stay where they "
    "are. " + KEEP)
SLOW_NEXT = (
    "Paint frame {k}. Again the same very small step in the same direction: each ripple ring moves "
    "outward by one eighth of the gap to the next ring (a few pixels), a new ring is born at the "
    "centre of a splash when there is room for it, the streaks in the jets slide down by one eighth "
    "of their length. Same speed as the step before, no faster. " + KEEP)

TILED = (
    "This sheet is a grid of 5 columns and 2 rows. All 10 cells hold the same painting of a fountain. "
    "Turn the sheet into the 10 frames of a looping animation of the water, in reading order (top row "
    "left to right is frames 1 to 5, bottom row is frames 6 to 10). Leave the first cell as it is. In "
    "every next cell only the water moves on by a small even step: " + WATER + ". From cell to cell "
    "each ripple ring spreads outward by one tenth of the gap to the next ring and the bright streaks "
    "in the jets slide down by one tenth of their length, so that frame 10 leads smoothly back into "
    "frame 1. Do not move the cells, do not add borders, gaps, numbers or text. " + KEEP)

MASKED_FIRST = (
    "Edit only the white area of the mask, which covers the water of the fountain. This painting is "
    "frame 1 of a looping animation of the water. Paint frame 2, a moment later: each ripple ring "
    "spreads outward by a small step, the bright streaks in the falling jets slide down a little. "
    "Everything in the black area of the mask stays exactly as it is.")
MASKED_NEXT = (
    "Paint frame {k}, a moment after frame {p}, with the same mask: only the water in the white area "
    "moves on by the same small step in the same direction. Everything in the black area of the mask "
    "stays exactly as it is.")


def slow(n=14):
    L.save_prompt("flip_slow", "TURN 1 (with the crop):\n" + SLOW_FIRST + "\n\nLATER TURNS:\n" + SLOW_NEXT)
    turns = None
    for k in range(2, int(n) + 1):
        p, imgs = (SLOW_FIRST, [CROP2]) if k == 2 else (SLOW_NEXT.format(k=k), [])
        _, turns = nb3.call(f"flip_slow_{k:02d}", p, imgs, size="1280x1024", thinking="minimal", history=turns)


def tiled():
    L.save_prompt("flip_tiled", TILED)
    c = Image.open(CROP); t = Image.new("RGB", (3200, 1024))
    for i in range(10): t.paste(c, ((i % 5) * 640, (i // 5) * 512))
    t.save(OUT / "flip_tiled_in.png")
    nb3.call("flip_tiled", TILED, [OUT / "flip_tiled_in.png"], size="3200x1024", thinking="high")


def masked(n=6):
    L.save_prompt("flip_masked", "TURN 1 (crop as base_image, mask as mask):\n" + MASKED_FIRST +
                  "\n\nLATER TURNS (no new images):\n" + MASKED_NEXT)
    turns = None
    for k in range(2, int(n) + 1):
        if k == 2:
            _, turns = nb3.call(f"flip_masked_{k:02d}", MASKED_FIRST, [CROP2, MASK2], size="1280x1024",
                                thinking="minimal", roles=["base_image", "mask"])
        else:
            _, turns = nb3.call(f"flip_masked_{k:02d}", MASKED_NEXT.format(k=k, p=k - 1), [],
                                size="1280x1024", thinking="minimal", history=turns)


if __name__ == "__main__":
    step = sys.argv[1]
    globals()[step](*sys.argv[2:])
