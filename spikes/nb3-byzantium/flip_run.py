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


# ---- second run: tree, awning, character ---------------------------------------------------------
TREE_BOX = (1712, 856, 2224, 1368)      # 512 x 512 on the canvas
AWN_BOX = (0, 760, 448, 1144)           # 448 x 384 on the canvas

TREE_KEEP = ("Keep everything that is not the tree's leaves exactly identical to the input, pixel for "
             "pixel: the trunk, the thick branches, the stone ring, the paving, the shadows on the "
             "ground, the jars, the grass, the framing, the colours, the light and the brush style. The "
             "crown keeps its size, its place and its overall shape; no leaves are added or removed.")
TREE_FIRST = (
    "This painting of a small tree in a paved yard is frame 1 of a 12-frame looping animation of the "
    "tree in a light wind, 8 frames per second. The wind comes from the left. Paint frame 2: a light "
    "gust begins. Only the leaves move: the leaf clusters at the outer edge of the crown lean a few "
    "pixels to the right and the outermost twigs bend a little; the inner crown moves less. " + TREE_KEEP)
TREE_PHASES = {
    3: "the gust builds: the outer leaf clusters lean a little further to the right than in frame 2",
    4: "the gust is at its strongest: the outer leaf clusters lean furthest to the right, a few pixels more than in frame 3",
    5: "the gust holds: the clusters stay leaned to the right as in frame 4, a few single leaves flutter",
    6: "the gust eases: the leaf clusters start to swing back to the left, about one third of the way back to frame 1",
    7: "the clusters swing further back, about two thirds of the way back to where they were in frame 1",
    8: "the clusters are back where they were in frame 1",
    9: "the clusters swing a little past their rest place, a few pixels to the left of frame 1",
    10: "the clusters are at their furthest left, only slightly left of frame 1",
    11: "the clusters come back to the right, half way to where they were in frame 1",
    12: "the last frame: the clusters are almost exactly where they were in frame 1, so the loop continues smoothly with frame 1",
}
TREE_NEXT = "Paint frame {k} of 12, one eighth of a second after frame {p}: {phase}. Only the leaves move. " + TREE_KEEP

AWN_KEEP = ("Keep everything that is not the awning cloth exactly identical to the input, pixel for pixel: "
            "the poles, the ropes, the wall, the goods under the awning, the paving, the framing, the "
            "colours, the light and the brush style. The cloth keeps its stripes, its size and its "
            "fixing points.")
AWN_FIRST = (
    "This painting of a striped awning is frame 1 of an 8-frame looping animation of the cloth in a "
    "light breeze, 8 frames per second. Paint frame 2: a soft wave starts at the left edge of the cloth. "
    "Only the cloth moves: one shallow fold travels slowly across the cloth, and the free front edge "
    "lifts and sinks by a few pixels. The fixed edges stay in place. " + AWN_KEEP)
AWN_PHASES = {
    3: "the shallow fold has travelled a little further to the right, the free front edge is slightly lifted",
    4: "the fold is in the middle of the cloth, the free front edge is at its highest, a few pixels up",
    5: "the fold has travelled further to the right, the front edge starts to sink",
    6: "the fold reaches the right side of the cloth and flattens, the front edge is back at its rest place",
    7: "the cloth is nearly flat again, the front edge sags a pixel or two below its rest place",
    8: "the last frame: the cloth is almost exactly as in frame 1, so the loop continues smoothly with frame 1",
}
AWN_NEXT = "Paint frame {k} of 8, one eighth of a second after frame {p}: {phase}. Only the cloth moves. " + AWN_KEEP


def _crop2x(box, name):
    c = Image.open(OUT / "master_a_0.jpg").crop(box)
    c.save(OUT / f"{name}.png")
    c.resize((c.width * 2, c.height * 2), Image.LANCZOS).save(OUT / f"{name}2x.png")
    return OUT / f"{name}2x.png", f"{c.width * 2}x{c.height * 2}"


def _chain(tag, img, size, first, nxt, phases, thinking="minimal", cap=5.0, base=1.4061, **kw):
    L.save_prompt(tag, "TURN 1 (with the crop):\n" + first + "\n\nLATER TURNS:\n" + nxt +
                  "\n\nPHASES:\n" + "\n".join(f"{k}: {v}" for k, v in phases.items()))
    turns = None
    for k in [2] + list(phases):
        if flip_spent() - base >= cap:
            print("flip cap reached"); break
        p, imgs = (first, [img]) if k == 2 else (nxt.format(k=k, p=k - 1, phase=phases[k]), [])
        _, turns = nb3.call(f"{tag}_{k:02d}", p, imgs, size=size, thinking=thinking, history=turns, **kw)


def flip_spent():
    import csv
    with open(nb3.LEDGER) as f:
        return sum(float(r["usd"]) for r in csv.DictReader(f) if r["name"].startswith("flip_"))


def tree():
    img, size = _crop2x(TREE_BOX, "flip_tree_crop")
    _chain("flip_tree", img, size, TREE_FIRST, TREE_NEXT, TREE_PHASES)


def awning():
    img, size = _crop2x(AWN_BOX, "flip_awn_crop")
    _chain("flip_awn", img, size, AWN_FIRST, AWN_NEXT, AWN_PHASES)


# ---- character walk cycle ----------------------------------------------------------------------
MAN = ("the same man as in the reference: belted knee-length cream tunic with red stripes, short "
       "grey-green cloak, short dark hair and beard, ankle boots, same painting style and colours")
WALK_SAME = ("Same man, same size, same place in the picture, the head at the same spot (it bobs only a "
             "few pixels), the standing foot on the same ground line, same clothes, colours and brush "
             "style. Only the legs, the arms and the hem of the cloak move. Isolated subject, full "
             "figure from head to feet.")
WALK_PHASES = {
    1: "CONTACT: the leg nearer to the viewer is stretched forward (to the left) and its heel just touches the ground; the far leg is stretched back with its heel lifted; the near arm swings back, the far arm forward",
    2: "DOWN: the near leg is now under the body and takes the weight with a bent knee, foot flat on the ground; the far leg trails behind with only its toe on the ground; the body is at its lowest",
    3: "PASSING: the near leg stands straight under the body; the far leg, knee bent and foot off the ground, swings forward and is just passing behind the near leg; the arms hang close to the body",
    4: "UP: the body rises on the ball of the near foot, which is now behind the body; the far leg swings forward (to the left) with a lifted knee, its foot in the air about to land; the body is at its highest",
    5: "CONTACT, mirrored: now the far leg is stretched forward (to the left) and its heel just touches the ground; the near leg is stretched back with its heel lifted; the near arm swings forward, the far arm back",
    6: "DOWN, mirrored: the far leg is under the body and takes the weight with a bent knee; the near leg trails behind with only its toe on the ground; the body is at its lowest",
    7: "PASSING, mirrored: the far leg stands straight under the body; the near leg, knee bent and foot off the ground, swings forward and is just passing in front of the far leg; the arms hang close to the body",
    8: "UP, mirrored: the body rises on the ball of the far foot, which is now behind the body; the near leg swings forward (to the left) with a lifted knee, its foot in the air about to land. The next frame after this one is frame 1 again",
}
WALK_FIRST = (
    "The reference shows a man painted for a game, seen from a high camera that looks down at about 38 "
    "degrees. Paint " + MAN + ", seen from the same high camera, but in side view, walking to the left "
    "of the picture in place, as on a treadmill. Isolated subject, full figure from head to feet, "
    "centred, about 620 pixels tall in the 1024 pixel square, soft even light, no ground, no shadow. "
    "This is frame 1 of an 8-frame walk cycle. Frame 1 is {phase}.")
WALK_NEXT = "Paint frame {k} of 8 of the same walk cycle. Frame {k} is {phase}. " + WALK_SAME

WALK_SHEET = (
    "Image 1 is a layout guide: a grid of 4 columns and 2 rows of square cells. In each cell the lower "
    "line is the ground, the upper line is the top of the head, and the short tick marks the middle of "
    "the body. Image 2 is the character reference: a man painted for a game, seen from a high camera "
    "that looks down at about 38 degrees. Paint an 8-frame walk cycle sprite sheet of " + MAN + ", seen "
    "from the same high camera in side view, walking to the left in place, as on a treadmill. One "
    "frame per cell, reading order left to right, top row then bottom row. In every cell the figure "
    "has exactly the same size: the sole of the standing foot is on the ground line, the top of the "
    "head touches the head line, the body is centred on the tick. Isolated subject, no ground, no "
    "shadow. Do not draw the guide lines, numbers or any text in the result. The frames: " +
    " ".join(f"Frame {k}: {v}." for k, v in WALK_PHASES.items()))


def _ref():
    r = Image.open(L.HERE / "page" / "figure" / "front.png").convert("RGBA")
    r = r.resize((r.width * 3, r.height * 3), Image.LANCZOS); r.save(OUT / "flip_walk_ref.png")
    return OUT / "flip_walk_ref.png"


def walk_chain(tag="flip_walkc", thinking="medium"):
    L.save_prompt(tag, "TURN 1 (with the reference):\n" + WALK_FIRST + "\n\nLATER TURNS:\n" + WALK_NEXT +
                  "\n\nPHASES:\n" + "\n".join(f"{k}: {v}" for k, v in WALK_PHASES.items()))
    turns = None
    for k in range(1, 9):
        p, imgs = (WALK_FIRST.format(phase=WALK_PHASES[1]), [_ref()]) if k == 1 else \
                  (WALK_NEXT.format(k=k, phase=WALK_PHASES[k]), [])
        _, turns = nb3.call(f"{tag}_{k:02d}", p, imgs, size="1024x1024", bg="transparent",
                            thinking=thinking, history=turns)


def walk_grid():
    from PIL import ImageDraw
    g = Image.new("RGB", (2048, 1024), (255, 255, 255)); d = ImageDraw.Draw(g)
    for i in range(8):
        x, y = (i % 4) * 512, (i // 4) * 512
        d.rectangle((x, y, x + 511, y + 511), outline=(0, 0, 0), width=2)
        d.line((x + 40, y + 450, x + 472, y + 450), fill=(0, 0, 0), width=2)      # ground
        d.line((x + 40, y + 60, x + 472, y + 60), fill=(150, 150, 150), width=2)  # head top
        d.line((x + 256, y + 450, x + 256, y + 470), fill=(0, 0, 0), width=2)     # middle tick
    g.save(OUT / "flip_walk_grid.png"); return OUT / "flip_walk_grid.png"


def walk_sheet(tag="flip_walks", thinking="high"):
    L.save_prompt(tag, WALK_SHEET)
    nb3.call(tag, WALK_SHEET, [walk_grid(), _ref()], size="2048x1024", bg="transparent", thinking=thinking)


# ---- walk cycle with drawn pose guides (variant c) -------------------------------------------------
import math
POSES = {  # phase: (near thigh, near knee, far thigh, far knee) in degrees; thigh + = forward (left)
    1: (25, 5, -22, 18), 2: (14, 22, -26, 24), 3: (0, 4, 6, 62), 4: (-14, 6, 30, 42)}
GROUND, FIG_H, CX = 900, 640, 512


def pose_guide(k):
    """Stick figure walking to the left, frame k of 8. Red = near limbs, blue = far limbs."""
    from PIL import ImageDraw
    nt, nk, ft, fk = POSES[(k - 1) % 4 + 1]
    if k > 4: nt, nk, ft, fk = ft, fk, nt, nk
    thigh, shin, torso, head, arm, fore, foot = (0.24 * FIG_H, 0.24 * FIG_H, 0.30 * FIG_H, 0.065 * FIG_H,
                                                0.17 * FIG_H, 0.15 * FIG_H, 0.09 * FIG_H)
    def leg(t, kn):
        a = math.radians(t); b = math.radians(t - kn)          # shin bends back from the thigh
        knee = (-math.sin(a) * thigh, math.cos(a) * thigh)
        ank = (knee[0] - math.sin(b) * shin, knee[1] + math.cos(b) * shin)
        return knee, ank
    (nkn, nan), (fkn, fan) = leg(nt, nk), leg(ft, fk)
    hip_y = GROUND - max(nan[1], fan[1]) - 6
    g = Image.new("RGB", (1024, 1024), (255, 255, 255)); d = ImageDraw.Draw(g)
    d.line((120, GROUND, 904, GROUND), fill=(0, 0, 0), width=3)
    def P(v, oy=hip_y): return (CX + v[0], oy + v[1])
    sh_y = hip_y - torso
    def arm_pts(t):
        a = math.radians(t); el = (-math.sin(a) * arm, math.cos(a) * arm)
        b = math.radians(t + 18); ha = (el[0] - math.sin(b) * fore, el[1] + math.cos(b) * fore)
        return el, ha
    def limb(pts, col, oy):
        d.line([P(v, oy) for v in pts], fill=col, width=18, joint="curve")
    FAR, NEAR = (40, 90, 220), (220, 40, 40)
    fel, fha = arm_pts(-ft * 0.8 + 0); nel, nha = arm_pts(-nt * 0.8)
    limb([(0, 0), fel, fha], FAR, sh_y)                                  # far arm (swings with near leg)
    limb([(0, 0), fkn, fan, (fan[0] - foot, fan[1] + 4)], FAR, hip_y)     # far leg
    d.line([(CX, hip_y), (CX - 6, sh_y)], fill=(0, 0, 0), width=26)       # torso
    d.ellipse((CX - 10 - head, sh_y - 2.4 * head - 8, CX - 10 + head, sh_y - 0.4 * head - 8), fill=(0, 0, 0))
    limb([(0, 0), nkn, nan, (nan[0] - foot, nan[1] + 4)], NEAR, hip_y)    # near leg
    limb([(0, 0), nel, nha], NEAR, sh_y)                                  # near arm
    path = OUT / f"flip_pose_{k:02d}.png"; g.save(path); return path


WALK_POSE = (
    "Image 1 is the character: a man painted for a game, walking to the left. Image 2 is a pose guide "
    "for frame {k} of an 8-frame walk cycle: a stick figure that walks to the left. In the guide the "
    "red leg and red arm are the ones nearer to the viewer, the blue leg and blue arm are the ones "
    "farther from the viewer, the black line is the ground. Paint the man from image 1 in exactly the "
    "pose of the stick figure: every leg and arm at the angle shown, the red limbs in front of the body, "
    "the blue limbs behind it. Same size as the stick figure: the top of his head where its head is, "
    "the sole of his lowest foot on the ground line, his body centred on its spine. This frame is "
    "{phase}. Same man, same clothes, colours and brush style as image 1, same viewing angle. Isolated "
    "subject, full figure from head to feet. Do not draw the stick figure or the ground line.")


def walk_pose(tag="flip_walkp", ref="flip_walkc_03_0.png", thinking="medium"):
    L.save_prompt(tag, WALK_POSE + "\n\nPHASES:\n" + "\n".join(f"{k}: {v}" for k, v in WALK_PHASES.items()))
    with cf.ThreadPoolExecutor(4) as ex:
        fs = [ex.submit(nb3.call, f"{tag}_{k:02d}", WALK_POSE.format(k=k, phase=WALK_PHASES[k]),
                        [OUT / ref, pose_guide(k)], size="1024x1024", bg="transparent", thinking=thinking)
              for k in range(1, 9)]
        for f in fs:
            try: f.result()
            except Exception as e: print("ERR", e)


def poses():
    for k in range(1, 9): pose_guide(k)


# ---- tree, second try: ask for a clearly larger sway, build-up only (the return is a ping-pong in post)
TREE2_KEEP = ("The trunk, the stone ring, the paving, the shadows on the ground, the jars and the grass stay "
              "exactly identical to the input, pixel for pixel. Same colours, light and brush style. It is "
              "the same tree with the same leaf clusters, only bent by the wind.")
TREE2_FIRST = (
    "This painting of a small tree in a paved yard is frame 1 of an animation of the tree in a steady "
    "breeze from the left. Paint frame 2. The whole crown sways to the right, like a real young tree: "
    "every leaf cluster moves, the clusters at the outer edge and at the top by about 6 pixels, the "
    "clusters near the trunk by about 2 pixels; the thin branches bend with them; leaves at the edge "
    "turn and show their lighter undersides. " + TREE2_KEEP)
TREE2_NEXT = (
    "Paint frame {k}. The breeze pushes a little more: the whole crown sways further to the right than "
    "in frame {p}, again by about 6 pixels at the outer edge and the top and about 2 pixels near the "
    "trunk; {phase}. " + TREE2_KEEP)
TREE2_PHASES = {3: "the thin branches bend a little more", 4: "the top of the crown leans over",
                5: "the leaves on the windward left side press against the crown",
                6: "the crown is now clearly leaning, about 30 pixels at the top compared with frame 1"}


def tree2():
    img, size = _crop2x(TREE_BOX, "flip_tree_crop")
    _chain("flip_tree2", img, size, TREE2_FIRST, TREE2_NEXT, TREE2_PHASES)


def walk_sheet_free(tag="flip_walkf", thinking="high"):
    """Control: the same sheet prompt without the grid image."""
    p = ("The reference is a man painted for a game, seen from a high camera that looks down at about 38 "
         "degrees. Paint an 8-frame walk cycle sprite sheet of " + MAN + ", seen from the same high camera "
         "in side view, walking to the left in place, as on a treadmill. A grid of 4 columns and 2 rows of "
         "equal square cells, one frame per cell, reading order left to right, top row then bottom row. In "
         "every cell the figure has exactly the same size and stands at the same place in its cell, the "
         "feet on one ground line. Isolated subject, no ground, no shadow, no lines, numbers or text. The "
         "frames: " + " ".join(f"Frame {k}: {v}." for k, v in WALK_PHASES.items()))
    L.save_prompt(tag, p)
    nb3.call(tag, p, [OUT / "flip_walk_ref.png"], size="2048x1024", bg="transparent", thinking=thinking)


def walk_sheet2():
    nb3.call("flip_walks2", WALK_SHEET, [OUT / "flip_walk_grid.png", OUT / "flip_walk_ref.png"],
             size="2048x1024", bg="transparent", thinking="high")


if __name__ == "__main__":
    step = sys.argv[1]
    globals()[step](*sys.argv[2:])
