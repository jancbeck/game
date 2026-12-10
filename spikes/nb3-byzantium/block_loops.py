#!/usr/bin/env python3
"""Track BLOCK: painted loops of the fountain and the tree of the district block. One call each: the crop tiled 4 x 2,
the model paints the eight frames in place. Only painted frames; the page fades from frame to frame.

    block_loops.py fountain | tree       -> page/scenes/district/anim/<name>/ and its entry in anim.json

The mask comes from the thing's matte (cut from the paint), grown 3 px, and inside it only from what may move:
the water of the fountain (its blue-grey pixels and 8 px around them, for the jets), the leaves of the tree (its
green pixels). Each frame gets the plate's low tones back, so the patch has no seam.
"""
import json, pathlib, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import district_block as DB, flip_lib as L

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"; SCENE = HERE / "page" / "scenes" / "district"
COLS, ROWS = 4, 2
PROMPTS = {
    "fountain": ("This sheet is a grid of 4 columns and 2 rows. All 8 cells hold the same painting of a round stone fountain seen from above. Turn the sheet into the 8 frames "
                 "of a looping animation of its water, in reading order (top row left to right is frames 1 to 4, bottom row is frames 5 to 8). In every cell only the water "
                 "differs: the thin jets falling from the upper bowl into the basin, the splash where each jet lands, and the ripple rings on the water in the bowl and in "
                 "the basin. From cell to cell each ripple ring spreads outward by one eighth of the gap to the next ring, a new ring starts at each splash, and the bright "
                 "streaks in the jets slide down by one eighth of their length, so that frame 8 leads smoothly back into frame 1. Paint the water of each cell with fresh "
                 "strokes; no two cells have the same water. Do not move the cells, do not add borders, gaps, numbers or text. Everything that is not water stays exactly "
                 "identical in every cell, pixel for pixel: the stone basin and its rim, the bowl, the pillar, the paving, the colours, the flat even light, the brush style."),
    "tree": ("This sheet is a grid of 4 columns and 2 rows. All 8 cells hold the same painting of a small tree in a round stone planter on a paved square, seen from above. "
             "Turn the sheet into the 8 frames of a looping animation of its leaves in a light breeze, in reading order (top row left to right is frames 1 to 4, bottom row "
             "is frames 5 to 8). In every cell only the leaves differ: the leaf clusters stir, single leaves turn and show their lighter undersides, the flecks of light "
             "and dark inside the crown shift a little from cell to cell like a slow wave passing through the crown from left to right; frame 8 leads back into frame 1. "
             "The crown keeps its place and its outline: it does not lean, grow or shrink. Do not move the cells, do not add borders, gaps, numbers or text. Everything "
             "that is not leaves stays exactly identical in every cell, pixel for pixel: the trunk and branches, the stone planter, the paving, the colours, the flat even "
             "light without any shadow on the ground, the brush style."),
}
FPS = {"fountain": 6.0, "tree": 3.0}


def run(name):
    import nb3
    cfg = json.loads((SCENE / "layers" / "layers.json").read_text())
    Ly = next(l for l in cfg["layers"] if l["name"] == name)
    plate = Image.open(SCENE / "img" / "plate_flat.jpg").convert("RGB")
    cw, ch = 640, 512
    cx, cy = Ly["x"] + Ly["w"] // 2, Ly["y"] + Ly["h"] // 2
    x0 = max(0, min(plate.width - cw, cx - cw // 2)) // 8 * 8; y0 = max(0, min(plate.height - ch, cy - ch // 2)) // 8 * 8
    crop = plate.crop((x0, y0, x0 + cw, y0 + ch)); pa = np.asarray(crop, np.float32)
    matte = np.zeros((plate.height, plate.width), bool)
    al = np.asarray(Image.open(SCENE / Ly["file"]).convert("RGBA"))[..., 3] > 128
    matte[Ly["y"]:Ly["y"] + al.shape[0], Ly["x"]:Ly["x"] + al.shape[1]] = al
    matte = ndi.binary_dilation(matte[y0:y0 + ch, x0:x0 + cw], iterations=3)
    if name == "fountain":
        moving = (pa[..., 2] > pa[..., 0] * 1.03) & (pa[..., 1] > pa[..., 0] * 0.98)          # blue-grey: the water, not the stone
        moving = ndi.binary_dilation(ndi.binary_opening(moving, iterations=1), iterations=8)
    else:
        moving = (pa[..., 1] > pa[..., 0] * 1.04) & (pa[..., 1] > pa[..., 2] * 1.15)           # green: the leaves
        moving = ndi.binary_dilation(ndi.binary_opening(moving, iterations=1), iterations=4)
    mask = matte & moving
    mi = Image.fromarray((mask * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1.5))
    tag = f"d4l_{name}"
    got = list(OUT.glob(f"{tag}_0.*"))
    if not got:
        if DB.own_spend() > DB.NB_CAP - 0.3:
            raise SystemExit("Nano Banana limit of this track reached")
        sheet = Image.new("RGB", (cw * COLS, ch * ROWS))
        for i in range(COLS * ROWS):
            sheet.paste(crop, ((i % COLS) * cw, (i // COLS) * ch))
        sheet.save(OUT / f"{tag}_in.png")
        nb3.call(tag, PROMPTS[name], [OUT / f"{tag}_in.png"], size=f"{sheet.width}x{sheet.height}", thinking="high", cap=1e9)
        got = list(OUT.glob(f"{tag}_0.*"))
    im = Image.open(got[0]).convert("RGB"); sw, sh = im.width / COLS, im.height / ROWS
    raw = [np.asarray(im.crop((round((i % COLS) * sw), round((i // COLS) * sh), round((i % COLS + 1) * sw), round((i // COLS + 1) * sh))).resize((cw, ch), Image.LANCZOS), np.float32)
           for i in range(COLS * ROWS)]
    low = lambda a: ndi.gaussian_filter(a, (24, 24, 0))
    shift = low(pa) - low(np.mean(raw, 0))
    w = np.asarray(mi, np.float32)[..., None] / 255
    fr = [Image.fromarray(np.clip(pa * (1 - w) + (c + shift) * w, 0, 255).astype(np.uint8)) for c in raw]
    still = ~ndi.binary_dilation(mask, iterations=6)
    rawim = [Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)) for c in raw]
    meas = {"moving_px": int(mask.sum()),
            "still_part_of_the_raw_cells_vs_plate_grey": [round(L.mad(c, crop, still), 2) for c in rawim],
            "shift_of_raw_cells_px": [list(map(int, L.shift(crop, c))) for c in rawim],
            "change_frame_to_next_in_mask_grey": [round(L.mad(fr[i], fr[(i + 1) % len(fr)], mask), 2) for i in range(len(fr))],
            "change_by_distance_in_frames": L.lag_curve(fr, mask)}
    d = SCENE / "anim" / name; d.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(fr):
        f.save(d / f"{i:02d}.jpg", quality=90)
    mi.save(d / "mask.png", optimize=True)
    aj = SCENE / "anim" / "anim.json"; A = [a for a in json.loads(aj.read_text()) if a["name"] != name]
    A.append({"name": name, "x": x0, "y": y0, "w": cw, "h": ch, "ext": "jpg", "fps": FPS[name], "mask": "mask.png", "frames_n": len(fr), "blend": "normal", "layer": name, "fade": True})
    aj.write_text(json.dumps(A, indent=1))
    (OUT / f"{tag}_measure.json").write_text(json.dumps(meas, indent=1))
    L.sheet(fr, 4, 2560).save(OUT / f"{tag}_frames.jpg", quality=88)
    L.diff_strip(fr, 4, 2560, gain=6).save(OUT / f"{tag}_diff.jpg", quality=88)
    L.anim(fr, OUT / f"{tag}.webp", fps=FPS[name])
    print(name, json.dumps(meas))


if __name__ == "__main__":
    run(sys.argv[1])
