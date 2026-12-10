#!/usr/bin/env python3
"""Painted flipbook loop for open water in a scene.   python3 water.py <step> [scene dir]

Steps: prep (strip, mask), sheet / repaint / chain2 (tries), build <tag> (frames -> page anim)."""
import json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageFilter
import nb3, flip_lib as L

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"; EV = HERE / "evidence" / "water"
SCENE = HERE / "page" / "scenes" / "wide"
X0, X1 = 4416, 5120          # the strip of the plate that holds the water, with some quay for registration
SOFT = True
SC = 0.75                    # the strip is painted at this scale in a frame sheet


def cam_world(scene):
    """World position of the box model's surface under every frame pixel."""
    c = scene["camera"]; W, H = scene["size"]
    d = np.asarray(Image.open(SCENE / "geo" / "depth.png").convert("RGB"), dtype=np.float64)
    t = c["depth_near"] + (d[..., 0] * 256 + d[..., 1]) / 65535 * (c["depth_far"] - c["depth_near"])
    e, y = math.radians(c["elev_deg"]), math.radians(c["yaw_deg"]); SE, CE, SY, CY = math.sin(e), math.cos(e), math.sin(y), math.cos(y)
    px, py = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    sx = px / c["px_per_m"] + c["sx0"]; su = (H - py) / c["px_per_m"] + c["su0"]
    dh = su * SE + t * CE
    return sx * CY - dh * SY, sx * SY + dh * CY, su * CE - t * SE


def prep():
    scene = json.load(open(SCENE / "geo" / "scene.json")); W, H = scene["size"]
    x, y, z = cam_world(scene); w = scene["water"]
    m = (np.abs(z - w["z"]) < 0.15) & (x > w["x0"] - 0.05)
    lay = json.load(open(SCENE / "layers" / "layers.json"))["layers"]
    solid = np.zeros((H, W), bool)
    for l in lay:                      # nothing painted in front of the water may move
        if l["name"] in ("boat", "bollards", "beacon", "crates", "shed", "post_office"):
            a = np.asarray(Image.open(SCENE / l["file"]).convert("RGBA"))[..., 3] > 40
            solid[l["y"]:l["y"] + a.shape[0], l["x"]:l["x"] + a.shape[1]] |= a
    solid = np.asarray(Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    m &= ~solid
    mi = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(3))
    mi.crop((X0, 0, X1, H)).save(OUT / "water_mask.png")
    plate = Image.open(SCENE / "img" / "plate_flat.jpg").convert("RGB")
    plate.crop((X0, 0, X1, H)).save(OUT / "water_strip.png")
    print("water px", int(m.sum()), "strip", X1 - X0, H)


def strip(): return Image.open(OUT / "water_strip.png").convert("RGB")
def masks():
    m = np.asarray(Image.open(OUT / "water_mask.png").convert("L"))
    return m > 200, m < 5


SHEET = (
    "This sheet is a grid of {c} columns and {r} rows. All {n} cells hold the same painting: a stone quay with a "
    "moored boat on the left and open harbour water on the right, seen from above. Turn the sheet into the {n} frames "
    "of a looping animation of the water, in reading order (top row left to right, then the bottom row). Leave the "
    "first cell as it is. In every next cell the whole water surface has moved on: a gentle swell runs toward the "
    "lower left. From cell to cell every ripple crest, every pale streak and every dark patch on the water travels "
    "about one {n}th of the distance to the next crest toward the lower left, so no ripple is where it was in the "
    "cell before, and the last cell leads smoothly back into the first. The small glints change shape as the crests "
    "pass. The thin bright water line along the quay wall and around the boat's hull laps a little up and down. "
    "Repaint the water in each cell with fresh brush strokes; do not copy the water of the first cell. The colour, "
    "darkness and calm character of the water stay the same in all cells. Do not move the cells, do not add "
    "borders, gaps, numbers or text. Everything that is not water stays exactly identical in every cell, pixel for "
    "pixel: the quay and its stones, the bollards, the ropes, the boat with mast and sail, the building and its "
    "roof. The boat does not move.")


def sheet(tag="water_sheet", cols=3, rows=2, thinking="high"):
    s = strip(); cw, ch = round(s.width * SC), round(s.height * SC)
    cell = s.resize((cw, ch), Image.LANCZOS); g = Image.new("RGB", (cw * cols, ch * rows))
    for i in range(cols * rows): g.paste(cell, ((i % cols) * cw, (i // cols) * ch))
    g.save(OUT / f"{tag}_in.png")
    p = SHEET.format(c=cols, r=rows, n=cols * rows); L.save_prompt(tag, p)
    nb3.call(tag, p, [OUT / f"{tag}_in.png"], size=f"{g.width}x{g.height}", thinking=thinking)


def cut_sheet(tag, cols=3, rows=2):
    im = Image.open(next(OUT.glob(f"{tag}_0.*"))).convert("RGB"); s = strip()
    cw, ch = im.width / cols, im.height / rows; fr = []
    for i in range(cols * rows):
        c = im.crop((round((i % cols) * cw), round((i // cols) * ch), round((i % cols + 1) * cw), round((i // cols + 1) * ch)))
        fr.append(c.resize(s.size, Image.LANCZOS))
    return fr


REPAINT = (
    "This painting shows a stone quay with a moored boat and open harbour water, seen from above. It is one frame of "
    "an animation. Paint the frame that comes {dt} later. Paint the water completely anew with fresh brush strokes: "
    "a gentle swell runs toward the lower left, and by now every ripple crest, pale streak and dark patch has "
    "travelled about {px} pixels toward the lower left, so the pattern of light and dark on the water is clearly "
    "different from the input everywhere, although it is the same calm water with the same colour and darkness. "
    "The glints sit in other places. The thin bright water line along the quay wall and around the hull has lapped "
    "to a slightly different height. Do not return the input unchanged: if the water looks the same, the frame is "
    "wrong. Everything that is not water stays exactly identical to the input, pixel for pixel: the quay and its "
    "stones, the bollards, the ropes, the boat with mast and sail, the building and its roof. The boat does not move.")


def repaint(tag="water_repaint", px=40, dt="half a second", thinking="medium", src=None):
    p = REPAINT.format(px=px, dt=dt); L.save_prompt(tag, p); s = strip()
    nb3.call(tag, p, [src or OUT / "water_strip.png"], size=f"{s.width}x{s.height}", thinking=thinking)


# ---- the guide: where the crests are in each frame. The model paints the water; the guide only says
# where its ripples sit, as the stick figure does for the walk frames. Each wave train moves on by one
# of its own wavelengths over the loop, so frame N is frame 0 again.
TRAINS = [(132, 222, 1.0, 0.3), (205, 200, 0.8, 2.1), (88, 240, 0.5, 4.0), (290, 255, 0.6, 5.2)]   # wavelength px, heading deg (screen), weight, phase


def guide(k, n, size, seed=5):
    w, h = size; x, y = np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64))
    rng = np.random.default_rng(seed)
    wx = sum(9 * np.sin(2 * np.pi * (x * rng.uniform(-1, 1) + y * rng.uniform(-1, 1)) / rng.uniform(260, 520) + rng.uniform(0, 6)) for _ in range(3))
    f = np.zeros((h, w))
    for lam, deg, wt, ph in TRAINS:
        a = math.radians(deg); dx, dy = math.cos(a), -math.sin(a) / 0.62      # a wave on the water plane, seen by a camera tilted 38 degrees
        s = ((x + wx) * dx + (y + wx * 0.5) * dy) / lam
        f += wt * np.sin(2 * np.pi * (s - k / n) + ph)
    env = sum(np.sin(2 * np.pi * (x * rng.uniform(-1, 1) + y * rng.uniform(-1, 1)) / rng.uniform(180, 400) + rng.uniform(0, 6)) for _ in range(4)) / 4
    f = f / sum(t[2] for t in TRAINS) * 1.6 * np.clip(0.25 + 1.6 * env, 0.05, 1)     # calm patches between the ripple fields
    return f                                              # about -1 .. 1; high is a crest


def guided_cell(k, n, amp=1.0):
    s = strip(); wat = np.asarray(Image.open(OUT / "water_mask.png").convert("L"), dtype=np.float64)[..., None] / 255
    wm = Image.open(OUT / "water_mask.png").convert("L").point(lambda v: 255 if v > 200 else 0)     # blur the water only, so no quay or boat colour runs into it
    num = np.asarray(Image.composite(s, Image.new("RGB", s.size), wm).filter(ImageFilter.GaussianBlur(22)), dtype=np.float64)
    den = np.asarray(wm.filter(ImageFilter.GaussianBlur(22)), dtype=np.float64)[..., None] / 255
    base = num / np.maximum(den, 0.02)
    f = guide(k, n, s.size)[..., None]
    if SOFT:      # v2: faint, smooth marks, so the model paints calm water and not a stamp per mark
        crest = np.clip(f / 0.55, 0, 1) ** 1.6; trough = np.clip(-f / 0.6, 0, 1) ** 1.3
        sk = base + amp * (crest * np.array([24, 25, 22]) - trough * np.array([13, 12, 10]))
    else:
        crest = np.clip((f - 0.18) / 0.35, 0, 1); trough = np.clip((-f - 0.22) / 0.4, 0, 1)
        sk = base + amp * (crest * np.array([34, 34, 30]) - trough * np.array([15, 14, 12]))
    out = np.asarray(s, dtype=np.float64) * (1 - wat) + sk * wat
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


GUIDED2 = (
    "The first image is a sheet, a grid of {c} columns and {r} rows: the {n} frames of a looping animation of calm "
    "harbour water, in reading order. Every cell shows the same stone quay with a moored boat, seen from above. In "
    "every cell the water is only a blurred underpainting: faint paler bands where the low ripple crests are in that "
    "frame and faint darker bands where the hollows are. The bands drift a little from cell to cell. The second "
    "image is a small sample of how finished water looks in this painting (only the look counts; its ripples sit in "
    "other places and must not be copied): quiet, deep blue-green harbour water with long, thin, soft "
    "ripple lines, a few fine pale glints and soft dark reflections, hand-painted. Paint the water of every cell of "
    "the sheet in exactly that finished look. Put the ripple lines and glints of each cell on its paler bands and "
    "the dark reflections on its darker bands and nowhere else: where a cell has a paler band the finished water must have a ripple, and where the band has moved on in the next cell the ripple has moved with it, so that the ripples drift smoothly from cell to cell and the last "
    "cell leads back into the first. The ripples are thin lines and fine strokes, not blobs: break each band into "
    "several long thin strokes of uneven length. Keep the water as calm, as dark and as low in contrast as in the "
    "second image. Use the same brushwork in every cell, so that only the position of the ripples differs. A thin "
    "pale water line laps along the quay wall and around the hull. Do not move the cells, do not add borders, gaps, "
    "numbers or text. Everything that is not water stays exactly identical in every cell, pixel for pixel: the "
    "quay and its stones, the bollards, the ropes, the boat with mast and sail, the building and its roof.")

GUIDED = (
    "This sheet is a grid of {c} columns and {r} rows: the {n} frames of a looping animation of harbour water, in "
    "reading order. Every cell shows the same stone quay with a moored boat, seen from above. In every cell the "
    "water is only a rough sketch: a smooth blue-green ground with crude pale marks where the ripple crests are in "
    "that frame and darker marks where the troughs are. The marks move a little from cell to cell. Paint the water "
    "of every cell as finished painted water: calm harbour water with soft ripples, thin pale glints on the crests "
    "and gentle darker hollows, in the same hand-painted style as the rest of the picture. Keep every crest exactly "
    "where its pale mark is in that cell and every hollow where its dark mark is, so that the ripples travel "
    "smoothly from cell to cell. Make the marks into natural water: uneven, broken, soft-edged ripples of different "
    "lengths, no hard outlines, no stripes of even width. Keep the overall colour and darkness of the water as it "
    "is in each cell, darker near the quay wall and under the boat. Use the same brushwork in every cell so that "
    "only the position of the ripples differs between cells. A thin pale water line laps along the quay wall and "
    "around the hull. Do not move the cells, do not add borders, gaps, numbers or text. Everything that is not "
    "water stays exactly identical in every cell, pixel for pixel: the quay and its stones, the bollards, the "
    "ropes, the boat with mast and sail, the building and its roof.")


def look_sample():
    """A patch of the plate's own water, mirrored: it shows the look and cannot be pasted in as the layout."""
    f = OUT / "water_look.png"
    strip().crop((300, 60, 700, 660)).transpose(Image.FLIP_LEFT_RIGHT).transpose(Image.FLIP_TOP_BOTTOM).save(f)
    return f


def guided(tag="water_guided", cols=4, rows=2, sc=0.65, thinking="high", amp=1.0):
    n = cols * rows; s = strip(); cw, ch = round(s.width * sc), round(s.height * sc)
    g = Image.new("RGB", (cw * cols, ch * rows)); cells = []
    for i in range(n):
        c = guided_cell(i, n, amp); cells.append(c); g.paste(c.resize((cw, ch), Image.LANCZOS), ((i % cols) * cw, (i // cols) * ch))
    g.save(OUT / f"{tag}_in.png"); L.anim(cells, OUT / f"{tag}_guide.webp", fps=5, scale=0.5)
    p = (GUIDED2 if SOFT else GUIDED).format(c=cols, r=rows, n=n); L.save_prompt(tag, p)
    if "--dry" in sys.argv: return
    nb3.call(tag, p, [OUT / f"{tag}_in.png"] + ([look_sample()] if SOFT else []), size=f"{g.width}x{g.height}", thinking=thinking)
    fr, m = report(tag, cut_sheet(tag, cols, rows))
    wat = Image.open(OUT / "water_mask.png").convert("L")
    comp = L.composite(fr, s, wat); L.anim(comp, OUT / f"{tag}.webp", fps=5); L.sheet(comp, cols, 1600).save(OUT / f"{tag}_sheet.jpg", quality=88)
    return comp


def report(tag, fr):
    s = strip(); wat, still = masks()
    fr = [f if f.size == s.size else f.resize(s.size, Image.LANCZOS) for f in fr]
    m = L.measure(fr, s, still, wat); m["water_vs_ref"] = [round(L.mad(f, s, wat), 2) for f in fr]
    (OUT / f"{tag}_measure.json").write_text(json.dumps(m, indent=1, default=str))
    print(tag, {k: m[k] for k in ("water_pair", "seam_water", "seam_ratio", "still_pair_mean", "still_vs_ref", "water_vs_ref", "shift_vs_ref", "water_lag_curve")})
    return fr, m


def build(tag, cols=8, rows=1, fps=5, name="water"):
    """Cut the painted sheet into frames at plate size and write the page's animation entry."""
    s = strip(); fr, m = report(tag, cut_sheet(tag, cols, rows)); wat = Image.open(OUT / "water_mask.png").convert("L")
    d = SCENE / "anim" / name; d.mkdir(parents=True, exist_ok=True)
    comp = L.composite(fr, s, wat)
    for i, f in enumerate(comp): f.save(d / f"{i:02d}.jpg", quality=88)
    wat.save(d / "mask.png", optimize=True)
    aj = SCENE / "anim" / "anim.json"; A = [a for a in json.load(open(aj)) if a["name"] != name]
    A.append({"name": name, "x": X0, "y": 0, "w": s.width, "h": s.height, "ext": "jpg", "fps": fps, "mask": "mask.png", "frames_n": len(comp), "blend": "normal"})
    aj.write_text(json.dumps(A, indent=1))
    EV.mkdir(parents=True, exist_ok=True)
    L.anim(comp, EV / "01_water_loop_played.webp", fps=fps)
    L.sheet(comp, 8, 2400).save(EV / "02_water_frames.jpg", quality=88)
    L.diff_strip(comp, 8, 2400, gain=6).save(EV / "03_change_frame_to_frame_x6.jpg", quality=88)
    L.sheet([guided_cell(i, len(comp)) for i in range(len(comp))], 8, 2400).save(EV / "04_guides_fed_to_the_model.jpg", quality=88)
    (EV / "measure.json").write_text(json.dumps(m, indent=1, default=str))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "prep": prep()
    elif a[0] == "sheet": sheet(*a[1:2]); report(a[1] if len(a) > 1 else "water_sheet", cut_sheet(a[1] if len(a) > 1 else "water_sheet"))
    elif a[0] == "guided": guided(a[1], *[int(v) for v in a[2:4]])
    elif a[0] == "build": build(a[1], *[int(v) for v in a[2:4]])
    elif a[0] == "repaint": repaint(*a[1:2]); t = a[1] if len(a) > 1 else "water_repaint"; report(t, [strip(), Image.open(next(OUT.glob(t + "_0.*"))).convert("RGB")])
