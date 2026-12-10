#!/usr/bin/env python3
"""Track LOOK: the district block in the finish of the inn corner, and its 2x plate.

    district_look.py ref                 detail numbers of the inn plate (the standard)        -> out/d3_ref.json
    district_look.py try I J NAME [draft]  one frame painted from the blockout, nothing kept     -> out/NAME_0.*
    district_look.py screen I J [sfx]    paint frame I, J with checks, one retry; keep it      -> out/d3_canvas.png
    district_look.py gpttile X Y NAME MODE [SRC]   one GPT tile (MODE detail|up) for the method test
    district_look.py up                  2x plate of the canvas by GPT image tiles             -> out/d3_canvas_2x.png
    district_look.py scene               page/scenes/district from the new canvas (layers: alpha only, colour is the plate's)
    district_look.py check               all measures                                           -> out/d3_check.json

What differs from district_paint.screen:
- The painter sees the inn plate as the standard for the finish, not a blurred crop of the overview.
- A frame is measured against the inn plate (fine detail on roofs and elsewhere, share of ink-dark thin lines), so
  a low-detail frame is rejected whatever its neighbours look like.
- A small object that a frame's edge cuts is not kept from that frame: the next frame, which sees more of it, paints it.
"""
import csv, json, pathlib, shutil, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, grey_closing, binary_erosion, label

Image.MAX_IMAGE_PIXELS = None
HERE = pathlib.Path(__file__).resolve().parent
OUT, PR = HERE / "out", HERE / "prompts"
INN1, INN2 = HERE / "page/img/plate_flat.jpg", HERE / "page/img/plate_flat@2x.jpg"
CANVAS3, KNOWN3, LOG3 = OUT / "d3_canvas.png", OUT / "d3_known.png", OUT / "d3_screens.json"
NB_CAP, GPT_CAP = 8.0, 6.0          # this track's limits; other tracks write to the same ledgers, so only rows named d3* count


def own_spend(ledger):
    f = HERE / ledger
    return sum(float(r["usd"]) for r in csv.DictReader(f.open()) if r["name"].startswith("d3")) if f.exists() else 0.0


def lum(a):
    return np.asarray(a, np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)


# ------------------------------------------------------------------------------ the finish, by measure
def roof_mask(rgb):
    a = np.asarray(rgb, np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(2), a.min(2); sat = (mx - mn) / (mx + 1e-6)
    m = (r > g * 1.22) & (g > b * 1.05) & (sat > 0.36) & (mx > 0.3)
    m = gaussian_filter(m.astype(np.float32), 6) > 0.6            # the body of roofs, not single bricks
    return binary_erosion(m, iterations=6)


def water_mask(rgb):
    a = np.asarray(rgb, np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    sat = (a.max(2) - a.min(2)) / (a.max(2) + 1e-6)
    return gaussian_filter(((g > r * 1.15) & (b > r * 1.08) & (sat > 0.15)).astype(np.float32), 4) > 0.5


def finish(rgb, scale=1, masks=None):
    """Numbers for the finish of a picture, per kind of surface. `scale` 2 for a 2x plate (measured at its own pixels).
    fine: mean difference to a copy blurred by 1.5 px (detail of 1 to 3 px). mid: detail of 3 to 12 px (single tiles,
    stones). ink: share of pixels that belong to a thin, very dark line (darker by 50 than everything 4 px around it
    and under 35 of 255; the inn plate has 0.2 to 0.4 %, the first district block 3.9 % off the roofs) - the drawn outline."""
    a = np.asarray(rgb.convert("RGB"), np.float32); g = lum(a)
    fine = np.abs(g - gaussian_filter(g, 1.5))
    mid = np.abs(gaussian_filter(g, 1.5) - gaussian_filter(g, 6))
    k = 9 * scale
    ink = ((grey_closing(g, size=(k, k)) - g) > 50) & (g < 35)
    if masks is None:
        r = roof_mask(a); w = water_mask(a); masks = {"roof": r, "rest": ~r & ~w}
    out = {}
    for n, m in masks.items():
        if m.sum() > 5000:
            out[n] = {"fine": round(float(fine[m].mean()), 2), "mid": round(float(mid[m].mean()), 2), "ink_pct": round(float(ink[m].mean() * 100), 2)}
    return out


def ref():
    r = {"inn_1x": finish(Image.open(INN1)), "inn_2x": finish(Image.open(INN2), 2)}
    (OUT / "d3_ref.json").write_text(json.dumps(r, indent=1)); print(json.dumps(r)); return r


def inn_ref():
    f = OUT / "d3_ref.json"
    return json.loads(f.read_text()) if f.exists() else ref()


# ------------------------------------------------------------------------------ painting a frame
def _dp():
    import district_paint as DP
    return DP


def clean_blockout():
    """The block's box render for the painter, without the hair lines where two pieces of flat ground meet in the
    model: the painter read such a line as a kerb. A median over 9 px on ground pixels; steps and edges are wider and stay."""
    f = OUT / "d3_block_blk_clean.png"
    if not f.exists():
        DP = _dp()
        im = Image.open(OUT / "d2_block_blk.png").convert("RGB")
        ground = np.asarray(Image.open(OUT / "d2_block_ids.png")) == DP.B.OBJECTS["ground"]["id"]
        a = np.asarray(im).copy(); a[ground] = np.asarray(im.filter(ImageFilter.MedianFilter(9)))[ground]
        Image.fromarray(a).save(f)
    return np.asarray(Image.open(f).convert("RGB"))


def frame_inputs(i, j, c=None, known=None):
    DP = _dp()
    x0, y0 = i * (DP.BW - DP.FW), j * (DP.BH - DP.FH)
    sl = (slice(y0, y0 + DP.FH), slice(x0, x0 + DP.FW))
    blk = clean_blockout()
    kf = known[sl] if known is not None else np.zeros((DP.FH, DP.FW), bool)
    f_in = OUT / f"d3_in_{i}{j}.png"
    Image.fromarray(np.where(kf[..., None], c[sl], blk[sl]) if known is not None else blk[sl]).save(f_in)
    return x0, y0, sl, blk, kf, f_in


def height_words(x0, y0, w, h):
    """How high each house's walls are, from the plan. A tall plain wall in the blockout was painted as a low wing
    with a roof of its own; told the height in metres and storeys, the painter has a reason for the wall."""
    DP = _dp()
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    out = []
    for hs in DP.PL.HOUSES:
        n, hw = hs[0], hs[6]
        if n in DP.B.OBJECTS and n in DP.D.DESC and (ids == DP.B.OBJECTS[n]["id"]).sum() > 20000 and hw >= 6:
            a = DP.D.DESC[n].split(":")[0].split(",")[0]
            out.append(f"- {a[0].upper() + a[1:]}: its walls stand {hw:.0f} m high from the ground to the eaves, {max(2, round(hw / 3.2))} storeys of windows one above the other. "
                       "All of the plain wall colour in the blockout is this one upright wall; its roof begins only where the blockout turns to roof colour. No lower wing, lean-to or second roof in front of it.")
    return "\n".join(out)


def scene_words(x0, y0, w, h):
    """district_paint.scene_words, with the ships counted in this frame. The plan's words say "two cargo ships"; a
    frame that shows one mast got two or three ships painted. Counted from the model: the masts (parts of the ships'
    outline that are tall and narrow) inside the frame."""
    DP = _dp()
    t = DP.scene_words(x0, y0, w, h)
    if "ships" in DP.B.OBJECTS and DP.D.DESC.get("ships", "~") in t:
        m = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w] == DP.B.OBJECTS["ships"]["id"]
        thin = binary_erosion(m, structure=np.ones((60, 1))) & ~binary_erosion(m, structure=np.ones((1, 40)))     # upright and narrow: a mast
        n = max(1, label(binary_erosion(np.pad(gaussian_filter(thin.any(0).astype(np.float32), 12) > 0.05, 1), iterations=1))[1])      # masts side by side
        t = t.replace(DP.D.DESC["ships"], f"exactly {n} moored wooden cargo ship{'s' if n > 1 else ''} with one mast and a furled sail{' each' if n > 1 else ''}: hull, mast and yard exactly where the blockout "
                      f"has them. There {'are' if n > 1 else 'is'} {n} mast{'s' if n > 1 else ''} in this frame and no other boat or ship beside {'them' if n > 1 else 'it'}")
    return t


def prompt_for(i, j, kf, draft):
    DP = _dp()
    x0, y0 = i * (DP.BW - DP.FW), j * (DP.BH - DP.FH)
    known_txt = ("Part of image 1 is already painted and finished. The rest of image 1 is still a plain 3D blockout with flat colours and no detail. Keep the painted part exactly as it is, "
                 "pixel for pixel, and paint every blockout part in exactly the same style, palette, brush work and level of detail, continuing every wall, roof, tile row, paving joint and edge across "
                 "the border so that no seam can be seen. The new part is as crisp and as detailed as the finished part.") if kf.any() else "Image 1 is a plain 3D blockout with flat colours and no detail. Paint over it."
    d = (" Image 3 is a small, rough colour sketch of this frame: use it only to see what each building is, which colour it has and where its doors and windows are. Its dark drawn outlines, "
         "its striped roofs, its coarseness and its cleanness are faults: do not copy them. Where its shapes differ from image 1, image 1 is right.") if draft else ""
    return ((PR / "d3_screen.txt").read_text().replace("KNOWN", known_txt).replace("DRAFT", d)
            .replace("SCENE", scene_words(x0, y0, DP.FW, DP.FH)).replace("GROUND", DP.ground_words(x0, y0, DP.FW, DP.FH)).replace("HIDDEN", "\n".join(t for t in (hidden_words(x0, y0, DP.FW, DP.FH), height_words(x0, y0, DP.FW, DP.FH)) if t)))


def nb(name, prompt, images, size):
    import nb3
    if DPfirst(name):
        return DPfirst(name)
    if own_spend("ledger.csv") > NB_CAP - 0.5:
        raise SystemExit("Nano Banana limit of this track reached")
    try:
        nb3.call(name, prompt, images, thinking="high", cap=1e9, size=size)
    except Exception as e:
        print(name, "FAILED", str(e)[:400])
    return DPfirst(name)


def DPfirst(stem):
    c = [p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".jpg", ".png", ".webp")]
    return c[0] if c else None


def draft_of(i, j):
    """The first track's painting of this frame, at half size: tells the painter what each thing is."""
    DP = _dp()
    x0, y0 = i * (DP.BW - DP.FW), j * (DP.BH - DP.FH)
    f = OUT / f"d3_draft_{i}{j}.jpg"
    Image.open(OUT / "d2_canvas.png").convert("RGB").crop((x0, y0, x0 + DP.FW, y0 + DP.FH)).resize((DP.FW // 2, DP.FH // 2), Image.LANCZOS).save(f, quality=90)
    return f


def style_sheet():
    """Four cut-outs of the inn plate at 1:1 on one sheet: the finish without a layout that could be copied."""
    f = OUT / "d3_style_sheet.jpg"
    if not f.exists():
        inn = Image.open(INN1).convert("RGB"); sh = Image.new("RGB", (2576, 1456), (24, 20, 16))
        # roofs; steps and paving; paving with cart; fountain, tree, jars and a banded wall. The inn's own front with
        # its gallery on posts is left out: shown, the painter builds that gallery into every frame.
        for k, (x, y, w) in enumerate(((0, 0, 1280), (1640, 130, 920), (0, 1010, 1280), (1280, 880, 1280))):
            c = inn.crop((x, y, x + w, y + (430 if k == 2 else 560 if k == 0 else 720)))
            sh.paste(c, ((k % 2) * 1296, (k // 2) * 736))
        sh.save(f, quality=93)
    return f


def hidden_words(x0, y0, w, h):
    """Which buildings stand partly behind another one in this frame, from the model: said in words, so that the
    painter does not move a roof aside to show a house front it finds more interesting."""
    DP = _dp()
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    fr = dict(sx0=DP.BLOCK["sx0"] + x0 / DP.PPM, su0=DP.BLOCK["su0"] + (DP.BH - y0 - h) / DP.PPM, w=w, h=h, ppm=DP.PPM)
    by_id = {o["id"]: n for n, o in DP.B.OBJECTS.items()}
    out = []
    for n, o in DP.B.OBJECTS.items():
        if n not in DP.D.DESC or n in DP.PL.PROPS or (ids == o["id"]).sum() < 20000:
            continue
        pts = sorted((DP.D.proj(px, py, o["z0"], fr) for px, py in o["footprint"]), key=lambda q: -q[1])[:2]     # the edge nearest the viewer
        sm = [(pts[0][0] + (pts[1][0] - pts[0][0]) * t, pts[0][1] + (pts[1][1] - pts[0][1]) * t - 6) for t in (0.1, 0.3, 0.5, 0.7, 0.9)]
        sm = [q for q in sm if 0 <= q[0] < w and 0 <= q[1] < h]
        occ = [by_id.get(int(ids[int(q[1]), int(q[0])])) for q in sm]
        occ = [k for k in occ if k and k != n and k != "ground" and DP.B.OBJECTS[k]["layer"] != o["layer"]]
        if len(sm) >= 3 and len(occ) >= 0.6 * len(sm):
            front = max(set(occ), key=occ.count)
            a, b = DP.D.DESC[n].split(":")[0].split(",")[0], DP.D.DESC.get(front, front).split(":")[0].split(",")[0]
            out.append(f"- {a[0].upper() + a[1:]} stands behind {b}: the roof of {b} covers the lower part of its front wall, as in the blockout. "
                       f"Its foot, its ground-floor door and the ground in front of it are hidden and are not painted. Do not move, shrink or lower the roof in front to show them.")
    return "\n".join(out)


def try_frame(i, j, name, mode=""):
    """mode: '' blockout + whole inn plate; draft: + the old painting small; sheet: blockout + sheet of inn cut-outs + old
    painting small; restyle: the old painting itself + sheet."""
    DP = _dp(); DP.D.build()
    i, j = int(i), int(j)
    x0, y0, sl, blk, kf, f_in = frame_inputs(i, j)
    if mode == "restyle":
        f_old = OUT / f"d3_old_{i}{j}.png"; Image.open(OUT / "d2_canvas.png").convert("RGB").crop((x0, y0, x0 + DP.FW, y0 + DP.FH)).save(f_old)
        prompt = (PR / "d3_restyle.txt").read_text().replace("SCENE", DP.scene_words(x0, y0, DP.FW, DP.FH)).replace("GROUND", DP.ground_words(x0, y0, DP.FW, DP.FH))
        p = nb(name, prompt, [f_old, style_sheet()], f"{DP.FW}x{DP.FH}")
    elif mode == "sheet":
        prompt = prompt_for(i, j, kf, True).replace("Image 2 is a finished frame of the same painting: another corner of the same town, same camera, same scale.",
                                                    "Image 2 is a sheet of four cut-outs from finished frames of the same painting, same camera, same scale.").replace(
                                                    "do not copy its buildings, its gallery, its stair, its fountain or its layout", "nothing of image 2 is copied into this frame")
        p = nb(name, prompt, [f_in, style_sheet(), draft_of(i, j)], f"{DP.FW}x{DP.FH}")
    else:
        p = nb(name, prompt_for(i, j, kf, bool(mode)), [f_in, INN1] + ([draft_of(i, j)] if mode else []), f"{DP.FW}x{DP.FH}")
    if p:
        print(name, json.dumps(measure_frame(i, j, Image.open(p).convert("RGB"), None, kf)))


def measure_frame(i, j, got, c, kf):
    """All checks of one painted frame. Faults are sentences the retry prompt can use."""
    DP = _dp()
    x0, y0 = i * (DP.BW - DP.FW), j * (DP.BH - DP.FH)
    sl = (slice(y0, y0 + DP.FH), slice(x0, x0 + DP.FW))
    blk = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB"))[sl]
    got = got.resize((DP.FW, DP.FH), Image.LANCZOS); r = np.asarray(got, np.float32)
    res = {"frame": [x0, y0, DP.FW, DP.FH], **DP.follow_new(Image.fromarray(blk), got, kf)}
    res["ground_near_things_vs_open"] = DP.shade(got, x0, y0)
    res["kept_part_repainted_by"] = round(float(np.abs(r - c[sl])[kf].mean()), 2) if kf.any() else None
    res["kept_part_worst_place"] = None
    if kf.any():                      # one thing painted into the finished part (a second pile of crates): worst block of 48 px
        d, k, w = np.abs(r - c[sl]).mean(2), binary_erosion(kf, iterations=56), []
        for y in range(0, DP.FH - 48, 24):
            for x in range(0, DP.FW - 48, 24):
                if k[y:y + 48, x:x + 48].all():
                    w.append(d[y:y + 48, x:x + 48].mean())
        res["kept_part_worst_place"] = round(float(max(w)), 1) if w else None
    # the finish against the inn plate, on the new part only, with the model's own surfaces
    mroof, mwater = DP.masks(Image.fromarray(blk))
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[sl]
    ground = (ids == DP.B.OBJECTS["ground"]["id"]) & ~mwater
    er = lambda m: binary_erosion(m & ~kf, iterations=5)
    fin = finish(got, masks={"roof": er(mroof), "ground": er(ground & ~mroof), "wall": er(~ground & ~mroof & ~mwater)})
    res["finish"] = fin
    R = inn_ref()["inn_1x"]
    res["finish_vs_inn"] = {k: round(v["fine"] / R["roof" if k == "roof" else "rest"]["fine"], 2) for k, v in fin.items()}
    res["stray_paint_on_water_px"] = stray_on_water(r, x0, y0)
    # share of the model's roof area (new part) that is not painted as roof: a roof moved aside or shrunk shows here.
    # 0.05 on the first block, 0.11 to 0.12 on frames where a warehouse roof was lowered to show the house behind it.
    a = r / 255; pr = gaussian_filter(((a[..., 0] > a[..., 1] * 1.15) & (a[..., 1] > a[..., 2]) & ((a.max(2) - a.min(2)) / (a.max(2) + 1e-6) > 0.3) & (a.max(2) > 0.25)).astype(np.float32), 8) > 0.5
    mn = mroof & ~kf
    res["model_roof_not_painted_as_roof"] = round(float((mn & ~pr).sum() / max(1, mn.sum())), 3) if mn.sum() > 50000 else None
    f = []
    if res["model_roof_not_painted_as_roof"] is not None and res["model_roof_not_painted_as_roof"] > 0.08:
        f.append("Roofs were moved, shrunk or lowered, so that ground or wall shows where the blockout has roof: every roof must cover exactly its blockout shape, also where it hides the house behind it.")
    if "roof" in fin and res["finish_vs_inn"]["roof"] < 0.75:
        f.append("The roofs were painted too coarse and soft: every single clay tile must be formed as crisply as in image 2.")
    if any(res["finish_vs_inn"].get(k, 1) < 0.75 for k in ("ground", "wall")):
        f.append("Walls and paving were painted softer and with less detail than image 2: single stones, bricks, chips and joints must be as crisp as there.")
    if any(v["ink_pct"] > 1.2 for v in fin.values()):
        f.append("Dark drawn outlines were painted around roofs, walls, objects or stones: there must be no ink lines at all, edges are only the meeting of two colours.")
    if res["roof_share_of_model"] > 0.08 and res["roof_iou"] < 0.6:
        f.append("Buildings were moved or reshaped: every roof must lie exactly on its blockout shape.")
    if res["ground_near_things_vs_open"] is not None and res["ground_near_things_vs_open"] < 0.88:
        f.append("Cast shadows were painted on the ground next to buildings, trees and objects: the paving must be equally bright everywhere, right up to every wall.")
    if res["water_edge_px_median_p90"][0] is not None and res["water_edge_px_median_p90"][0] > 30:
        f.append("The edge of the quay to the water was moved: it must lie exactly where the blockout has it.")
    if res["kept_part_repainted_by"] is not None and res["kept_part_repainted_by"] > 8:
        f.append("The finished part of image 1 was repainted: it must stay as it is.")
    res["stray_paint_on_ground_px"] = stray_on_ground(r, x0, y0)
    if res["stray_paint_on_ground_px"] > 4000:
        f.append("Something was built on open ground where the blockout has only flat paving (a wall stub, a tiled pier, a cart, a crate): the open ground carries nothing but what the blockout shows.")
    if res["kept_part_worst_place"] is not None and res["kept_part_worst_place"] > 30:
        f.append("Something was painted into the finished part of image 1 (an added object or a changed one): the finished part stays exactly as it is and nothing is added to it.")
    if res["stray_paint_on_water_px"] > 6000:
        f.append("Something was painted on open water where the blockout has only water (a second boat, a mast, a hull): boats and ships are only where the blockout has them.")
    res["faults"] = f
    return res


def stray_on_water(r, x0, y0, canvas_wide=False):
    """Paint that is not water where the model has open water, away from every object of the model (2 m) and from the
    quay line (1 m): the largest connected patch in px. A second ship painted beside the model's ship shows here."""
    DP = _dp()
    h, w = r.shape[:2]
    blk = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB"))[y0:y0 + h, x0:x0 + w]
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    mw = DP.masks(Image.fromarray(blk))[1] & (ids == DP.B.OBJECTS["ground"]["id"])
    k = 4
    small = lambda m: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((w // k, h // k), Image.BOX)) > 127
    obj = small(ids != DP.B.OBJECTS["ground"]["id"]); land = small(~mw)
    gr = lambda m, px: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * (px // k) + 1))) > 0
    open_w = small(mw) & ~gr(obj, 146) & ~gr(land, 73)
    a = np.asarray(Image.fromarray(r.astype(np.uint8)).resize((w // k, h // k), Image.BOX), np.float32) / 255
    rr, g, b = a[..., 0], a[..., 1], a[..., 2]
    not_water = ~((b > rr * 1.03) & (g > rr * 0.98)) & (np.abs(rr - b) > 0.06)          # brown, cream: wood, sail, stone
    lab, n = label(not_water & open_w)
    return int(np.bincount(lab.ravel())[1:].max() * k * k) if n else 0


def stray_on_ground(r, x0, y0):
    """Roof-coloured or wood-coloured paint on open ground, at least 1 m from every object of the model: the largest
    connected patch in px. A wall stub with a tiled cap or a second cart on the square shows here; mud and straw do not."""
    DP = _dp()
    h, w = r.shape[:2]; k = 4
    blk = np.asarray(Image.open(OUT / "d2_block_blk.png").convert("RGB"))[y0:y0 + h, x0:x0 + w]
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    mroof, mwater = DP.masks(Image.fromarray(blk))
    small = lambda m: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((w // k, h // k), Image.BOX)) > 127
    obj = small((ids != DP.B.OBJECTS["ground"]["id"]) | mwater | mroof)
    near = np.asarray(Image.fromarray((obj * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * (73 // k) + 1))) > 0
    a = np.asarray(Image.fromarray(r.astype(np.uint8)).resize((w // k, h // k), Image.BOX), np.float32) / 255
    rr, g, b = a[..., 0], a[..., 1], a[..., 2]; mx = a.max(2); sat = (mx - a.min(2)) / (mx + 1e-6)
    warm = (rr > g * 1.2) & (g > b * 1.05) & (sat > 0.36) & (mx > 0.25)
    lab, n = label(gaussian_filter((warm & ~near).astype(np.float32), 1.5) > 0.5)
    return int(np.bincount(lab.ravel())[1:].max() * k * k) if n else 0


SMALL = None


def cut_small_objects(i, j):
    """Mask (frame size) of places a later frame must paint again: around every small object (prop, boat, ship, tree)
    that this frame's edge cuts on a side another frame covers. Seeing only a sliver, the painter guesses the rest."""
    DP = _dp()
    x0, y0 = i * (DP.BW - DP.FW), j * (DP.BH - DP.FH)
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + DP.FH, x0:x0 + DP.FW]
    m = np.zeros(ids.shape, bool); names = []
    for n, o in DP.B.OBJECTS.items():
        small = n in DP.PL.PROPS or o["layer"] in ("ships", "boat") or n.startswith("tree")
        if not small:
            continue
        s = ids == o["id"]
        if s.sum() < 200:
            continue
        ys, xs = np.nonzero(s)
        cut = (xs.max() >= DP.FW - 2 and x0 + DP.FW < DP.BW) or (ys.max() >= DP.FH - 2 and y0 + DP.FH < DP.BH) or (xs.min() <= 1 and x0 > 0) or (ys.min() <= 1 and y0 > 0)
        whole = int((np.asarray(Image.open(OUT / "d2_block_ids.png")) == o["id"]).sum())
        # the frame that sees most of a thing paints it: only a sliver (under half) is left for a later frame. Leaving
        # out a thing that is nearly whole makes a hole of blockout inside finished paint, and the painter built a wall into it.
        if cut and s.sum() < 0.5 * whole:
            g = 146                                            # 2 m
            m[max(0, ys.min() - g):ys.max() + g, max(0, xs.min() - g):xs.max() + g] = True; names.append(n)
    return m, names


def screen(i, j, sfx=""):
    DP = _dp(); DP.D.build()
    i, j = int(i), int(j)
    BW, BH, FW, FH, EDGE = DP.BW, DP.BH, DP.FW, DP.FH, DP.EDGE
    if not CANVAS3.exists():
        Image.open(OUT / "d2_block_blk.png").convert("RGB").save(CANVAS3); Image.fromarray(np.zeros((BH, BW), np.uint8)).save(KNOWN3)
    c = np.asarray(Image.open(CANVAS3).convert("RGB")).copy(); known = np.asarray(Image.open(KNOWN3)) > 0
    x0, y0, sl, blk, kf, f_in = frame_inputs(i, j, c, known)
    images = [f_in, style_sheet() if SHEET else INN1] + ([draft_of(i, j)] if DRAFT else [])
    prompt = prompt_for(i, j, kf, DRAFT)
    if SHEET:
        prompt = prompt.replace("Image 2 is a finished frame of the same painting: another corner of the same town, same camera, same scale.",
                                "Image 2 is a sheet of four cut-outs from finished frames of the same painting, same camera, same scale.").replace(
                                "do not copy its buildings, its gallery, its stair, its fountain or its layout", "nothing of image 2 is copied into this frame")
    tries = []
    for t, extra in (("", ""), ("r", None)):
        name = f"d3_s{i}{j}{sfx}{t}"
        if extra is None:
            bad = tries[0][1]["faults"] if tries else ["No picture came back."]
            if not bad:
                break
            extra = "\n\nAn earlier try at this frame was rejected for these faults. Avoid them: " + " ".join(bad)
        p = nb(name, prompt + extra, images, f"{FW}x{FH}")
        if not p:
            continue
        got = Image.open(p).convert("RGB")
        res = measure_frame(i, j, got, c, kf)
        tries.append((name, res, np.asarray(got.resize((FW, FH), Image.LANCZOS), np.float32)))
    if not tries:
        return
    # fewest faults; among equals, the try with less paint where the model has open water or open ground (an added thing)
    name, res, r = min(tries, key=lambda t: (len(t[1]["faults"]), t[1]["stray_paint_on_water_px"] + t[1]["stray_paint_on_ground_px"]))
    res["tries"] = [t[0] for t in tries]
    un = Image.fromarray((~kf * 255).astype(np.uint8))
    w = np.clip(np.asarray(un.filter(ImageFilter.GaussianBlur(24)), np.float32) / 255 * 2, 0, 1)
    w = np.where(kf, w, 1.0)[..., None]
    c[sl] = np.clip(c[sl] * (1 - w) + r * w, 0, 255).astype(np.uint8)
    k2 = np.ones((FH, FW), bool)
    if x0 + FW < BW: k2[:, -EDGE:] = False
    if y0 + FH < BH: k2[-EDGE:, :] = False
    if x0 > 0: k2[:, :EDGE] = False
    if y0 > 0: k2[:EDGE, :] = False
    cut, names = cut_small_objects(i, j)
    k2 &= ~cut | kf                                           # what an earlier frame finished stays finished
    res["left_for_a_later_frame"] = names
    known[sl] |= k2
    Image.fromarray(c).save(CANVAS3); Image.fromarray((known * 255).astype(np.uint8)).save(KNOWN3)
    log = json.loads(LOG3.read_text()) if LOG3.exists() else {}
    log = {k: v for k, v in log.items() if v["frame"] != res["frame"] or k == name}
    log[name] = res; LOG3.write_text(json.dumps(log, indent=1)); print(name, json.dumps(res))


DRAFT, SHEET = True, False


# ------------------------------------------------------------------------------ GPT image: detail at twice the size
def gpt(name, prompt, images, size):
    import gpt_img
    if own_spend("gpt_ledger.csv") > GPT_CAP - 0.15:
        raise SystemExit("GPT image limit of this track reached")
    return gpt_img.call(name, prompt, images, size=size, quality="high", fmt="png")


def inn_style_tile():
    """A part of the inn's 2x plate with roof, wall, wood and paving, at the size of one output tile."""
    f = OUT / "d3_inn2x_tile.jpg"
    if not f.exists():
        Image.open(INN2).convert("RGB").crop((1100, 500, 1100 + 2816, 500 + 1584)).save(f, quality=92)
    return f


def gpttile(x, y, name, mode, src=None):
    x, y = int(x), int(y)
    im = Image.open(src or OUT / "d2_canvas.png").convert("RGB").crop((x, y, x + 1408, y + 792))
    f = OUT / f"d3_tile_{name}.png"; im.save(f)
    if mode == "detail":
        print(gpt(name, (PR / "d3_gpt_detail.txt").read_text().strip(), [f, inn_style_tile()], "2816x1584"))
    else:
        print(gpt(name, (PR / "d3_gpt_up.txt").read_text().strip(), [f], "2816x1584"))


def up(jobs=4):
    """2x plate: the project's tile upscaler (scripts/upscale_painting.py) with this track's prompt and ledger."""
    sys.path.insert(0, str(HERE.parent.parent / "scripts"))
    import upscale_painting as U

    def repaint(tile_png, out_png, prompt):
        if out_png.exists():
            return
        p = gpt(f"d3up_{tile_png.stem}", prompt, [tile_png], f"{U.TILE[0] * 2}x{U.TILE[1] * 2}")
        shutil.copy(p, out_png)
    U.repaint = repaint
    U.MAX_OFF = 1.0                # measured and reported by `check`, not a stop here
    src = OUT / "d3_canvas_1x.png"; Image.open(CANVAS3).convert("RGB").save(src)
    sys.argv = ["upscale_painting.py", str(src), str(OUT / "d3_canvas_2x.png"), "--work", str(OUT / "d3_up_work"), "--prompt", str(PR / "d3_gpt_up.txt"), "--jobs", str(jobs)]
    U.main()



# ------------------------------------------------------------------------------ scene folder, checks
def split_all():
    """Layer outlines for the new painting: one model call per window, as before. Only the alpha of what comes back
    is used; a layer's colour is always the plate's (the page draws the plate through the layer's alpha)."""
    from concurrent.futures import ThreadPoolExecutor
    DP = _dp(); DP.D.build(); DP.CANVAS = CANVAS3; DP.SPLIT = "d3_split"
    import nb3
    orig = DP.nb3_call
    DP.nb3_call = lambda name, prompt, images, **kw: (nb3.call(name, prompt, images, thinking="high", cap=1e9, **kw)[0] if own_spend("ledger.csv") < NB_CAP - 0.5 else [])
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda cr: DP.split(*cr), [(0, 0), (1, 0), (0, 1), (1, 1)]))
    DP.nb3_call = orig


def scene():
    DP = _dp(); DP.CANVAS = CANVAS3; DP.SPLIT = "d3_split"
    DP.scene()
    S = DP.SCENE_DIR
    f2 = OUT / "d3_canvas_2x.png"
    if f2.exists():
        im = Image.open(f2).convert("RGB")
        for q in (88, 85, 82, 78):
            im.save(S / "img" / "plate_flat@2x.jpg", quality=q, optimize=True, progressive=True)
            mb = (S / "img" / "plate_flat@2x.jpg").stat().st_size / 1e6
            if mb < 20:
                break
        print("2x plate", im.size, f"JPEG quality {q}, {mb:.1f} MB")
    shutil.copy(OUT / "d2_mattes.json", OUT / "d3_mattes.json")       # DP.mattes writes under its old name


def layer_colour_check():
    """Layer pixels against plate pixels under the layer's alpha. A layer file with colour of its own is compared with
    the plate; a layer that is alpha only has no colour to differ (the page takes the plate's)."""
    DP = _dp(); S = DP.SCENE_DIR
    plate = np.asarray(Image.open(S / "img" / "plate_flat.jpg").convert("RGB"), np.float32)
    cfg = json.loads((S / "layers" / "layers.json").read_text()); out = {}
    for L in cfg["layers"]:
        a = np.asarray(Image.open(S / L["file"]).convert("RGBA"), np.float32)
        m = a[..., 3] > 128
        own = float(a[..., :3][m].std()) > 0.5 if m.any() else False
        d = float(np.abs(a[..., :3] - plate[L["y"]:L["y"] + L["h"], L["x"]:L["x"] + L["w"]])[m].mean()) if own else 0.0
        out[L["name"]] = {"own_colour": own, "mean_diff_to_plate": round(d, 2)}
    return out


def plate_finish(im, scale=1):
    """finish() with the model's own surfaces, for a whole block plate (1x or 2x)."""
    DP = _dp()
    blk = Image.open(OUT / "d2_block_blk.png").convert("RGB"); ids = Image.open(OUT / "d2_block_ids.png")
    if im.size[1] * blk.size[0] != blk.size[1] * im.size[0]:          # a plate that only has its upper part
        hp = round(im.size[1] * blk.size[0] / im.size[0]); blk, ids = blk.crop((0, 0, blk.size[0], hp)), ids.crop((0, 0, blk.size[0], hp))
    if scale != 1:
        blk, ids = blk.resize(im.size, Image.NEAREST), ids.resize(im.size, Image.NEAREST)
    mroof, mwater = DP.masks(blk); ids = np.asarray(ids)
    ground = (ids == DP.B.OBJECTS["ground"]["id"]) & ~mwater
    er = lambda m: binary_erosion(m, iterations=5 * scale)
    return finish(im, scale, {"roof": er(mroof), "ground": er(ground & ~mroof), "wall": er(~ground & ~mroof & ~mwater)})


def check():
    DP = _dp(); DP.D.build(); DP.CANVAS = CANVAS3
    R = inn_ref(); out = {"inn": R}
    new, old = Image.open(CANVAS3).convert("RGB"), Image.open(OUT / "d2_canvas.png").convert("RGB")
    out["finish_1x"] = {"new": plate_finish(new), "first_block": plate_finish(old)}
    rel = lambda f, ref: {k: round(v["fine"] / ref["roof" if k == "roof" else "rest"]["fine"], 2) for k, v in f.items()}
    out["fine_detail_vs_inn_1x"] = {k: rel(v, R["inn_1x"]) for k, v in out["finish_1x"].items()}
    out["frames"] = json.loads(LOG3.read_text())
    out["joins"] = DP.join_steps()
    DP.CANVAS = OUT / "d2_canvas.png"; out["joins_first_block"] = DP.join_steps(); DP.CANVAS = CANVAS3
    blk = Image.open(OUT / "d2_block_blk.png").convert("RGB")
    out["follows_model"] = {"new": DP.follow(blk, new, cells=(8, 6)), "first_block": DP.follow(blk, old, cells=(8, 6))}
    out["stray_paint_on_water_px"] = {"new": stray_on_water(np.asarray(new, np.float32), 0, 0), "first_block": stray_on_water(np.asarray(old, np.float32), 0, 0)}
    f2 = OUT / "d3_canvas_2x.png"
    if not f2.exists():
        f2 = OUT / "d3_canvas_2x_part.png"
    if f2.exists():
        sys.path.insert(0, str(HERE.parent.parent / "scripts"))
        import upscale_painting as U
        hi = Image.open(f2).convert("RGB")
        out["plate_2x_file"] = {"file": f2.name, "size": list(hi.size), "share_of_block": round(hi.size[1] / (2 * new.size[1]), 3)}
        new = new.crop((0, 0, new.size[0], hi.size[1] // 2))
        out["finish_2x"] = plate_finish(hi, 2)
        out["fine_detail_vs_inn_2x"] = {k: round(v["fine"] / R["inn_2x"]["roof" if k == "roof" else "rest"]["fine"], 2) for k, v in out["finish_2x"].items()}
        off = U.offsets(new, hi, block=128, reach=4)
        d = np.abs(np.asarray(new, np.float32) - np.asarray(hi.resize(new.size, Image.LANCZOS), np.float32)).max(2)
        out["plate_2x_on_1x"] = {"blocks_1px_or_more_off": round(float((off >= 1).mean()), 3), "blocks_2px_or_more_off": round(float((off > 1).mean()), 3),
                                 "share_px_changed_over_24_at_1x": round(float((d > 24).mean()), 4),
                                 "coarse_colour_drift": round(float(np.abs(gaussian_filter(np.asarray(new, np.float32) - np.asarray(hi.resize(new.size, Image.LANCZOS), np.float32), (10, 10, 0))).mean()), 2)}
    S = DP.SCENE_DIR
    if (S / "layers" / "layers.json").exists():
        lc = layer_colour_check()
        out["layers_colour_vs_plate"] = {"layers": len(lc), "with_own_colour": sum(v["own_colour"] for v in lc.values()), "largest_mean_diff": max(v["mean_diff_to_plate"] for v in lc.values())}
        m = json.loads((OUT / "d3_mattes.json").read_text())
        out["layers"] = {k: v for k, v in m.items() if " " not in k}
        out["layer_sources"] = {"model call": sum(v.get("from") == "model call" for v in m.values()), "box outline": sum(v.get("from") == "box outline" for v in m.values())}
        out["layer_iou_min"] = min(v["iou_with_model"] for v in out["layers"].values())
    w = S / "layers" / "walk.json"
    if w.exists():
        w = json.loads(w.read_text())
        out["walk"] = {"zones": len(w["zones"]), "free_m2": round(sum(s["free"] for s in w["stats"].values()) * w["cell"] ** 2, 1),
                       "opened_by_hand": sum(s["opened_by_hand"] for s in w["stats"].values()), "links": len(w["gates"]), "links_closed": [k for k, v in w["gates"].items() if not v]}
    t = OUT / "d3_tour.txt"
    if t.exists():
        out["tour"] = t.read_text().strip().splitlines()[-1]
    h = OUT / "d3_hidden.json"
    if h.exists():
        out["rule_D_hidden_walk_area"] = json.loads(h.read_text())["total"]
    (OUT / "d3_check.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k not in ("layers", "frames")}, indent=1))


def up_part():
    """The part of the 2x plate whose tiles exist (the OpenAI account ran out of credit after 12 of 20 tiles): joined
    and colour-matched exactly as `up` does, for looking at and measuring. -> out/d3_canvas_2x_part.png"""
    sys.path.insert(0, str(HERE.parent.parent / "scripts"))
    import upscale_painting as U
    src = Image.open(CANVAS3).convert("RGB"); w, h = src.size; work = OUT / "d3_up_work"
    tiles = [(x, y, work / f"tile_{x}_{y}.png", work / f"up_{x}_{y}.png") for y in U.starts(h, U.TILE[1]) for x in U.starts(w, U.TILE[0])]
    rows = sorted({t[1] for t in tiles if all(u[3].exists() for u in tiles if u[1] <= t[1])})
    tiles = [t for t in tiles if t[1] in rows]; hp = rows[-1] + U.TILE[1]
    part = src.crop((0, 0, w, hp)); ref = np.asarray(part.resize((w * 2, hp * 2), Image.LANCZOS), np.float32)
    big, doubled = U.join(tiles, w * 2, hp * 2, ref)
    for c in range(3):
        big[:, :, c] += gaussian_filter(ref[:, :, c] - big[:, :, c], U.KEEP_SIGMA)
    Image.fromarray(np.clip(big + 0.5, 0, 255).astype(np.uint8)).save(OUT / "d3_canvas_2x_part.png")
    print(f"{len(tiles)} tiles, rows of the 1x plate 0 to {hp} of {h}; {doubled * 100:.2f} % of the overlaps mix two tiles that differ")


if __name__ == "__main__":
    a = sys.argv[1:]
    while a[0] in ("nodraft", "sheet"):
        DRAFT, SHEET = DRAFT and a[0] != "nodraft", SHEET or a[0] == "sheet"; a = a[1:]
    {"ref": ref, "try": try_frame, "screen": screen, "gpttile": gpttile, "up": up, "up_part": up_part, "split": split_all, "scene": scene, "check": check}[a[0]](*a[1:])
