#!/usr/bin/env python3
"""Painted light on one shadowless plate: lamps, a brazier with a flame loop, a puddle's reflection.

Everything ends up as entries of page/anim/anim.json:
  blend "normal"    part of the picture (lantern body, brazier iron, puddle). Graded like the plate.
  blend "emissive"  drawn after grading at full brightness (flame, lit pane).
  blend "add"       light only, black where there is none; ADDED after grading.

How a light is made (the same for every light, no hand work):
  1. body   masked edit of a daylight crop: paint the unlit object inside a box.
  2. off    the crop with the body, darkened by the fixed DUSK rule.
  3. on     one edit of `off`: "light it, change nothing else".
  4. light  = max(0, on - off), in the picture's own (sRGB) numbers, so that the page's plain
            addition gives back the painted `on` at dusk. Noise is gated by a blurred threshold.
  5. emissive = the pixels of `on` that are flame-bright, inside the object's box.
  A loop: `on` tiled 4 x 2 as input, one call, every cell differenced against `off`.

    light.py body|on|sheet|build|comp|retarget|all
"""
import json, sys, pathlib, threading
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import nb3

HERE = pathlib.Path(__file__).resolve().parent
OUT, PAGE, EV = HERE / "out", HERE / "page", HERE / "evidence" / "light"
ANIM = PAGE / "anim"
PLATE = PAGE / "img" / "plate_flat.jpg"
DUSK = np.array([0.35, 0.42, 0.62])      # the fixed darkening the lights are painted against
NIGHT = np.array([0.10, 0.13, 0.22])     # only for the compositor's night picture
CAP = 7.0
S2 = 2                                   # crops go to the model at 2x, as in the flipbook tests

# One record per light. Boxes are in crop pixels (1x). All of this is data for the same code.
LIGHTS = {
    "lamp": {
        "group": "lamps", "crop": (640, 400, 640, 512),
        "boxes": {"body": (262, 176, 318, 250)},
        "body_prompt": "Inside the white area of the mask, hang a small Byzantine oil lantern on a short wrought-iron wall bracket fixed to the plastered wall just right of the door, under the eave: a dark iron frame with four dull horn panes, about 35 cm tall, unlit. It hangs free of the door and the roof.",
        "on_prompt": "The oil lantern on the iron bracket to the right of the upper door is now lit. A small steady flame glows behind its horn panes, dim amber. Its light reaches only one to two metres: a soft warm pool on the plaster wall around it, on the door planks, on the door frame and faintly on the gallery floor and rail below. Everything further away stays exactly as dark and blue as it is.",
        "loop": None, "flame_min": 150,
    },
    "brazier": {
        "group": "brazier", "crop": (1040, 800, 640, 512),
        "boxes": {"body": (165, 160, 250, 274), "puddle": (140, 292, 275, 348)},
        "solid_box": [-4.9, -3.9, 1.5, 2.4, 1.1],
        "body_prompt": "Inside the upper white area of the mask, stand an iron fire basket (a brazier) on three short legs on the paving, close against the stone wall of the stair: a black wrought-iron basket about one metre tall, filled with grey charcoal and ash, not burning. Inside the lower white area, on the paving stones in front of it, paint a shallow puddle of rain water lying in the hollows between the stones, dull and flat, reflecting the pale sky, with wet dark stone around its rim.",
        "on_prompt": "The iron fire basket against the stair wall is now burning. Bright orange and yellow flames about half a metre tall rise from glowing coals, with a few sparks. The fire throws warm flickering light three to four metres: on the stone wall behind it, on the paving stones around it, on the near rim of the fountain. The puddle on the paving in front of the basket shows the reflection of the flames as broken, bright orange streaks on dark water. Everything further away stays exactly as dark and blue as it is.",
        "loop": {"cols": 4, "rows": 2, "fps": 8,
                 "prompt": "This sheet is a grid of 4 columns and 2 rows. All 8 cells hold the same dusk painting of a burning iron fire basket against a stone wall, with a puddle in front of it. Turn the sheet into the 8 frames of a looping animation of the fire, in reading order. Leave the first cell as it is. In every next cell the flames have a different shape: tongues lean, split, rise and fall, sparks sit in other places, the coals glow a little more or less. The warm light on the wall and on the paving breathes with the fire, a little brighter or dimmer from cell to cell. The orange reflection in the puddle wobbles: its streaks break up and shift sideways by a few pixels. Cell 8 leads back into cell 1. Do not move the cells, do not add borders, gaps, numbers or text. Keep the iron basket, the wall, every stone, the fountain, the puddle's outline, the framing and the brush style exactly where they are, pixel for pixel."},
        "flame_min": 135,
    },
}
KEEP = " Same hand-painted gouache and oil style as the rest of the picture. Keep the camera, the architecture, every stone, post, step and object exactly where it is, to the pixel. Change nothing else. No people."
BODY_HEAD = "Image 1 is the base painting, lit by soft shadowless daylight. Image 2 is the mask: edit only inside its white area, every pixel under black stays as it is.\n\n"
ON_HEAD = "This is a hand-painted picture at dusk, under a dim blue sky. Paint the same picture with one change.\n\n"


def arr(im): return np.asarray(im.convert("RGB"), np.float32)
def lum(a): return a @ np.array([0.299, 0.587, 0.114], np.float32)
def img(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def lite_spent():
    import csv
    return sum(float(r["usd"]) for r in csv.DictReader(open(nb3.LEDGER)) if r["name"].startswith("lite_"))


def call(name, prompt, images, roles=None, size=None, thinking="medium"):
    if lite_spent() >= CAP:
        raise SystemExit("lite_ cap reached")
    (HERE / "prompts" / f"{name}.txt").write_text(prompt + "\n")
    return nb3.call(name, prompt, images, roles=roles, size=size, thinking=thinking)[0]


def crop_of(L):
    x, y, w, h = L["crop"]
    return Image.open(PLATE).convert("RGB").crop((x, y, x + w, y + h))


def box_mask(L, grow=0, soft=0, only=None):
    _, _, w, h = L["crop"]
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m)
    for k, (x0, y0, x1, y1) in L["boxes"].items():
        if only is None or k in only:
            d.rectangle((x0 - grow, y0 - grow, x1 + grow, y1 + grow), fill=255)
    return m.filter(ImageFilter.GaussianBlur(soft)) if soft else m


def up(im): return im.resize((im.width * S2, im.height * S2), Image.LANCZOS)
def down(path, size): return Image.open(path).convert("RGB").resize(size, Image.LANCZOS)


def shift_px(a, b, maxs=4):
    """Whole-picture shift of b against a (luma, brute force, with a parabola for the sub-pixel part)."""
    A, B = lum(arr(a)), lum(arr(b))
    A = A - A.mean(); B = B - B.mean()
    best = {}
    for dy in range(-maxs, maxs + 1):
        for dx in range(-maxs, maxs + 1):
            sa = A[maxs + dy: A.shape[0] - maxs + dy, maxs + dx: A.shape[1] - maxs + dx]
            sb = B[maxs: B.shape[0] - maxs, maxs: B.shape[1] - maxs]
            best[(dx, dy)] = float((sa * sb).mean())
    (dx, dy) = max(best, key=best.get)
    def sub(axis):
        try:
            c0 = best[(dx, dy)]
            m = best[(dx - 1, dy)] if axis == 0 else best[(dx, dy - 1)]
            p = best[(dx + 1, dy)] if axis == 0 else best[(dx, dy + 1)]
            return 0.5 * (m - p) / (m - 2 * c0 + p)
        except (KeyError, ZeroDivisionError):
            return 0.0
    return round(dx + sub(0), 2), round(dy + sub(1), 2)


# ---------------------------------------------------------------- steps that call the model
def step_body(n):
    L = LIGHTS[n]; c = crop_of(L)
    up(c).save(OUT / f"lite_{n}_crop2x.png"); up(box_mask(L)).save(OUT / f"lite_{n}_mask2x.png")
    w, h = c.size
    call(f"lite_{n}_body", BODY_HEAD + L["body_prompt"] + " No cast shadow beyond a faint contact shadow." + KEEP,
         [OUT / f"lite_{n}_crop2x.png", OUT / f"lite_{n}_mask2x.png"], roles=["base_image", "mask"], size=f"{w*S2}x{h*S2}")


def day_crop(n):
    """The daylight crop with the body: the model's paint inside the boxes only, the plate elsewhere."""
    L = LIGHTS[n]; c = crop_of(L)
    b = down(OUT / f"lite_{n}_body_0.jpg" if (OUT / f"lite_{n}_body_0.jpg").exists() else OUT / f"lite_{n}_body_0.png", c.size)
    m = np.asarray(box_mask(L, soft=1.5), np.float32)[..., None] / 255
    return img(arr(c) * (1 - m) + arr(b) * m)


def off_crop(n): return img(arr(day_crop(n)) * DUSK)


def step_on(n):
    L = LIGHTS[n]; o = off_crop(n)
    up(o).save(OUT / f"lite_{n}_off2x.png")
    w, h = o.size
    call(f"lite_{n}_on", ON_HEAD + L["on_prompt"] + KEEP, [OUT / f"lite_{n}_off2x.png"], size=f"{w*S2}x{h*S2}")


def on_crop(n):
    p = OUT / f"lite_{n}_on_0.jpg"
    return down(p if p.exists() else OUT / f"lite_{n}_on_0.png", LIGHTS[n]["crop"][2:])


def step_sheet(n):
    L = LIGHTS[n]; lp = L["loop"]; o = on_crop(n); w, h = o.size
    sh = Image.new("RGB", (w * lp["cols"], h * lp["rows"]))
    for k in range(lp["cols"] * lp["rows"]):
        sh.paste(o, ((k % lp["cols"]) * w, (k // lp["cols"]) * h))
    sh.save(OUT / f"lite_{n}_tiles.png")
    call(f"lite_{n}_sheet", lp["prompt"], [OUT / f"lite_{n}_tiles.png"], size=f"{sh.width}x{sh.height}", thinking="high")


def loop_frames(n):
    L = LIGHTS[n]; lp = L["loop"]; w, h = L["crop"][2:]
    p = OUT / f"lite_{n}_sheet_0.jpg"
    sh = Image.open(p if p.exists() else OUT / f"lite_{n}_sheet_0.png").convert("RGB").resize((w * lp["cols"], h * lp["rows"]), Image.LANCZOS)
    return [sh.crop(((k % lp["cols"]) * w, (k // lp["cols"]) * h, (k % lp["cols"]) * w + w, (k // lp["cols"]) * h + h))
            for k in range(lp["cols"] * lp["rows"])]


# ---------------------------------------------------------------- from paint to patches
def light_of(on, off, gate=(7.0, 20.0), blur=3.0):
    """Light only: what `on` has more than `off`. A blurred threshold removes repaint noise; the
    kept light is not blurred, so the lit stones keep their texture."""
    d = np.maximum(0, arr(on) - arr(off))
    g = np.asarray(img(lum(d)[..., None].repeat(3, 2)).filter(ImageFilter.GaussianBlur(blur)), np.float32)[..., 0]
    wgt = np.clip((g - gate[0]) / (gate[1] - gate[0]), 0, 1)
    wgt = wgt * wgt * (3 - 2 * wgt)
    return d * wgt[..., None]


def flame_alpha(on, L):
    """Emissive pixels: flame-bright and warm, inside the object's body box (grown upward for flames)."""
    a = arr(on); x0, y0, x1, y1 = L["boxes"]["body"]
    box = np.zeros(a.shape[:2], np.float32); box[max(0, y0 - 70):y1, max(0, x0 - 20):x1 + 20] = 1
    hot = np.clip((a[..., 0] - L["flame_min"]) / 50.0, 0, 1) * (a[..., 0] > a[..., 2] + 25)
    al = img((hot * box * 255)[..., None].repeat(3, 2)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    return np.asarray(al, np.float32)[..., 0]


def bbox(mask, pad=8, mult=8, size=None):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    x0, y0, x1, y1 = xs.min() - pad, ys.min() - pad, xs.max() + 1 + pad, ys.max() + 1 + pad
    x0, y0 = max(0, x0 // mult * mult), max(0, y0 // mult * mult)
    x1, y1 = min(size[0], -(-x1 // mult) * mult), min(size[1], -(-y1 // mult) * mult)
    return int(x0), int(y0), int(x1), int(y1)


def write_patch(entries, name, frames, box, origin, blend, group, fps=8, mask=None, ext="jpg", extra=None):
    d = ANIM / name
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*"):
        f.unlink()
    x0, y0, x1, y1 = box
    for k, f in enumerate(frames):
        f.crop(box).save(d / f"{k:02d}.{ext}", quality=92)
    e = {"name": name, "x": origin[0] + x0, "y": origin[1] + y0, "w": x1 - x0, "h": y1 - y0, "ext": ext,
         "fps": fps, "frames_n": len(frames), "blend": blend}
    if mask is not None:
        mask.crop(box).save(d / "mask.png", optimize=True); e["mask"] = "mask.png"
    if group:
        e["group"] = group
    e.update(extra or {})
    entries.append(e)


def build_light(n, entries, report):
    L = LIGHTS[n]; x, y, w, h = L["crop"]; grp = L["group"]
    day, off, on = day_crop(n), off_crop(n), on_crop(n)
    report[n] = {"shift_on_vs_off_px": shift_px(off, on)}
    # normal: the unlit body (and puddle), through a soft box mask
    for k, b in L["boxes"].items():
        m = box_mask(L, soft=1.5, only=[k])
        write_patch(entries, f"{n}_{k}", [day], bbox(np.asarray(m) > 2, size=(w, h)), (x, y), "normal", None, mask=m,
                    extra=({"solid_box": L["solid_box"]} if k == "body" and "solid_box" in L else None))
    frames = loop_frames(n) if L["loop"] and (OUT / f"lite_{n}_sheet_0.jpg").exists() or L["loop"] and (OUT / f"lite_{n}_sheet_0.png").exists() else [on]
    if len(frames) > 1:
        report[n]["shift_cells_vs_on_px"] = [shift_px(on, f) for f in frames]
    fps = L["loop"]["fps"] if L["loop"] else 8
    # emissive: flame or pane
    als = [flame_alpha(f, L) for f in frames]
    amax = np.max(als, axis=0)
    eb = bbox(amax > 8, size=(w, h))
    if eb:
        # one mask per entry in the contract: frames carry their own alpha as PNG
        fr = [Image.merge("RGBA", (*f.split(), img(a[..., None].repeat(3, 2)).split()[0])) for f, a in zip(frames, als)]
        write_patch(entries, f"{n}_flame", fr, eb, (x, y), "emissive", grp, fps=fps, ext="png")
    # add: light only
    ls = [light_of(f, off) for f in frames]
    lb = bbox(np.max([lum(l) for l in ls], axis=0) > 3, size=(w, h))
    write_patch(entries, f"{n}_glow", [img(l) for l in ls], lb, (x, y), "add", grp, fps=fps)
    report[n].update({"light_box": lb, "light_px_share": round(float((lum(ls[0]) > 3).mean()), 3),
                      "light_mean_in_box": round(float(lum(ls[0])[lb[1]:lb[3], lb[0]:lb[2]].mean()), 1),
                      "frames": len(frames),
                      "dark_far_diff": round(float(np.abs(arr(on) - arr(off))[lum(ls[0]) <= 3].mean()), 2)})


# ---------------------------------------------------------------- loops that already exist
def retarget(entries, report):
    """Old loops (cut for the morning plate) on the flat plate. Rule: a loop that belongs to a layer
    has its mask cut by that layer's matte (grown 3 px), so nothing outside the object can flicker.
    Colour: every frame is shifted by the difference between the flat plate and the loop's own mean
    frame, low-passed, inside the mask, so the patch sits in the plate it is drawn on."""
    old = {e["name"]: e for e in json.loads((HERE / "out" / "lite_anim_before.json").read_text())}
    layers = {l["name"]: l for l in json.loads((PAGE / "layers" / "layers.json").read_text())["layers"]}
    plate = Image.open(PLATE).convert("RGB")
    for name, layer in (("fountain", "fountain"), ("tree", "tree")):
        e = dict(old[name]); src = OUT / "lite_keep" / name
        fr = [Image.open(src / f"{k:02d}.{e['ext']}").convert("RGB") for k in range(e["frames_n"])]
        m = np.asarray(Image.open(src / "mask.png").convert("L"), np.float32)
        Lr = layers[layer]
        mat = Image.new("L", plate.size, 0)
        mat.paste(Image.open(PAGE / Lr["file"]).split()[-1], (Lr["x"], Lr["y"]))
        mat = mat.crop((e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"])).filter(ImageFilter.MaxFilter(7))
        m2 = np.minimum(m, np.asarray(mat, np.float32))
        base = arr(plate.crop((e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"])))
        mean = np.mean([arr(f) for f in fr], axis=0)
        low = lambda a: np.asarray(img(a).filter(ImageFilter.GaussianBlur(12)), np.float32)
        corr = low(base) - low(mean)
        d = ANIM / name
        for f in d.glob("*"):
            f.unlink()
        for k, f in enumerate(fr):
            img(arr(f) + corr).save(d / f"{k:02d}.{e['ext']}", quality=92)
        img(m2[..., None].repeat(3, 2)).convert("L").save(d / "mask.png", optimize=True)
        inside = m2 > 127
        report[name] = {"mask_px_before": int((m > 127).sum()), "mask_px_after": int(inside.sum()),
                        "seam_before": round(float(np.abs(mean - base)[inside].mean()), 2),
                        "seam_after": round(float(np.abs(mean + corr - base)[inside].mean()), 2)}
        e.pop("plate", None); e.update({"blend": "normal", "layer": layer})
        entries.append(e)


# ---------------------------------------------------------------- compositor (the contract, in numpy)
def composite(grade, t=0.0, groups=("lamps", "brazier"), dark=1.0, entries=None):
    entries = entries or json.loads((ANIM / "anim.json").read_text())
    P = arr(Image.open(PLATE))
    def frame(e):
        k = int(t * e["fps"]) % e["frames_n"]
        return Image.open(ANIM / e["name"] / f"{k:02d}.{e['ext']}")
    def alpha(e, f):
        if f.mode == "RGBA":
            return np.asarray(f.split()[-1], np.float32)[..., None] / 255
        if e.get("mask"):
            return np.asarray(Image.open(ANIM / e["name"] / e["mask"]).convert("L"), np.float32)[..., None] / 255
        return 1.0
    def put(e, fn):
        f = frame(e); s = np.s_[e["y"]:e["y"] + e["h"], e["x"]:e["x"] + e["w"]]
        P[s] = fn(P[s], arr(f), alpha(e, f))
    for e in entries:
        if e["blend"] == "normal":
            put(e, lambda b, f, a: b * (1 - a) + f * a)
    P *= grade
    for e in entries:
        if e["blend"] == "emissive" and e.get("group") in groups:
            put(e, lambda b, f, a: b * (1 - a) + f * a)
    for e in entries:
        if e["blend"] == "add" and e.get("group") in groups:
            put(e, lambda b, f, a: b + f * dark)
    return img(P)


def step_comp():
    EV.mkdir(parents=True, exist_ok=True)
    show = []
    def add(file, title, caption): show.append({"file": file, "title": title, "caption": caption})
    lx, ly, lw, lh = LIGHTS["lamp"]["crop"]; bx, by, bw, bh = LIGHTS["brazier"]["crop"]
    for tag, grade, dark in (("day", np.ones(3), 0.0), ("dusk", DUSK, 1.0), ("night", NIGHT, 1.0)):
        offp, onp = composite(grade, groups=(), dark=dark), composite(grade, dark=dark if tag != "day" else 0.35)
        onp.save(OUT / f"lite_comp_{tag}_on.jpg", quality=92)
        for n, (x, y, w, h) in (("lamp", (lx, ly, lw, lh)), ("brazier", (bx, by, bw, bh))):
            pair = Image.new("RGB", (w * 2 + 8, h), (20, 20, 20))
            pair.paste(offp.crop((x, y, x + w, y + h)), (0, 0)); pair.paste(onp.crop((x, y, x + w, y + h)), (w + 8, 0))
            pair.save(EV / f"{n}_{tag}_off_on.jpg", quality=92)
            add(f"{n}_{tag}_off_on.jpg", f"{n.capitalize()} at {tag}: off and on, 1:1",
                f"Flat plate times the {tag} grade, patches laid on by the contract (normal, grade, emissive, add). Left: group off. Right: group on.")
    composite(DUSK).resize((1600, 900), Image.LANCZOS).save(EV / "whole_frame_dusk_lights_on.jpg", quality=90)
    add("whole_frame_dusk_lights_on.jpg", "Whole frame at dusk, both lights on", "The inn corner, reduced to 1600 px.")
    # light-only patches
    es = {e["name"]: e for e in json.loads((ANIM / "anim.json").read_text())}
    tiles = [Image.open(ANIM / n / "00.jpg") for n in ("lamp_glow", "brazier_glow") if n in es]
    hh = max(t.height for t in tiles); sheet = Image.new("RGB", (sum(t.width for t in tiles) + 8, hh), (40, 0, 40))
    xx = 0
    for t in tiles:
        sheet.paste(t, (xx, 0)); xx += t.width + 8
    sheet.save(EV / "light_only_patches.jpg", quality=92)
    add("light_only_patches.jpg", "The light-only patches", "What the page adds: on minus off. Black is no light.")
    if "brazier_glow" in es and es["brazier_glow"]["frames_n"] > 1:
        n = es["brazier_glow"]["frames_n"]
        fr = [composite(DUSK, t=k / 8).crop((bx + 60, by + 60, bx + 60 + 440, by + 60 + 330)) for k in range(n)]
        fr[0].save(EV / "brazier_dusk_8fps.webp", save_all=True, append_images=fr[1:], duration=125, loop=0, quality=88)
        add("brazier_dusk_8fps.webp", "Brazier loop at dusk, 8 fps", "Flame (emissive), firelight and puddle reflection (add), composited by the contract.")
        strip = Image.new("RGB", (220 * n, 165))
        for k, f in enumerate(fr):
            strip.paste(f.resize((220, 165), Image.LANCZOS), (220 * k, 0))
        strip.save(EV / "brazier_frames.jpg", quality=90)
        add("brazier_frames.jpg", "Brazier: the 8 frames", "One call on a tiled sheet; each cell differenced against the unlit crop.")
    (EV / "show.json").write_text(json.dumps(show, indent=1))


def step_build():
    keep = OUT / "lite_keep"
    if not (OUT / "lite_anim_before.json").exists():        # the loops as they were, kept once
        (OUT / "lite_anim_before.json").write_text((ANIM / "anim.json").read_text())
        for n in ("fountain", "tree"):
            (keep / n).mkdir(parents=True, exist_ok=True)
            for f in (ANIM / n).glob("*"):
                (keep / n / f.name).write_bytes(f.read_bytes())
    entries, report = [], {}
    retarget(entries, report)
    for n in LIGHTS:
        if (OUT / f"lite_{n}_on_0.jpg").exists() or (OUT / f"lite_{n}_on_0.png").exists():
            build_light(n, entries, report)
    (ANIM / "anim.json").write_text(json.dumps(entries, indent=1))
    (OUT / "lite_report.json").write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps(report, indent=1, default=str))


def par(fn, names):
    ts = [threading.Thread(target=fn, args=(n,)) for n in names]
    [t.start() for t in ts]; [t.join() for t in ts]


if __name__ == "__main__":
    s = sys.argv[1]
    if s in ("body", "all"): par(step_body, list(LIGHTS))
    if s in ("on", "all"): par(step_on, list(LIGHTS))
    if s in ("sheet", "all"): par(step_sheet, [n for n in LIGHTS if LIGHTS[n]["loop"]])
    if s in ("build", "all"): step_build()
    if s in ("comp", "all"): step_comp()
    print(f"lite_ spent: {lite_spent():.2f} USD")
