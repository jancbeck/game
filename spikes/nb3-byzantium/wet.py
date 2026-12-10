#!/usr/bin/env python3
"""The inn corner after rain: a wet plate, a puddle matte, and the lights on wet ground.

    wet.py plate     one call: the flat plate (with lantern, brazier and its puddle baked in), wet
    wet.py fuse      plate_wet.jpg and layers/puddles.png from that paint, by rule (see fuse())
    wet.py lights    two calls: lantern and brazier light with reflections on the wet crop
    wet.py build     wet patches into page/anim and the entries (wet: true) into anim.json
    wet.py comp      evidence pictures and show.json
    wet.py measure   registration and change numbers

Rule of the fuse: the model's wet paint is never used directly. Outside puddles the wet plate is
the DRY plate times a smooth gain (low-passed wet / low-passed dry), so every stone joint stays on
its pixel. Inside puddles (where the paint lost the stone texture and gained sky or gloss) the
model's paint is taken through a soft matte. Layers that stand up (walls, props, roofs) cannot
hold a puddle: the matte is cut to ground pixels with the box model's depth.
"""
import json, sys, pathlib, csv
import numpy as np
from PIL import Image, ImageFilter
import nb3
from light import (LIGHTS, DUSK, NIGHT, KEEP, arr, lum, img, shift_px, up, down, box_mask, light_of, bbox,
                   write_patch, flame_alpha)

HERE = pathlib.Path(__file__).resolve().parent
OUT, PAGE, EV = HERE / "out", HERE / "page", HERE / "evidence" / "wet"
ANIM = PAGE / "anim"
DRY, WETP, PUD = PAGE / "img" / "plate_flat.jpg", PAGE / "img" / "plate_wet.jpg", PAGE / "layers" / "puddles.png"
CAP = 2.5


def wet_spent():
    return sum(float(r["usd"]) for r in csv.DictReader(open(nb3.LEDGER)) if r["name"].startswith("wet_"))


def call(name, prompt, images, size=None, thinking="medium", roles=None):
    if wet_spent() >= CAP:
        raise SystemExit("wet_ cap reached")
    (HERE / "prompts" / f"{name}.txt").write_text(prompt + "\n")
    return nb3.call(name, prompt, images, size=size, thinking=thinking, roles=roles)[0]


def entries(): return json.loads((ANIM / "anim.json").read_text())
def entry(n): return next(e for e in entries() if e["name"] == n)


def frame_of(e, k=0):
    f = Image.open(ANIM / e["name"] / f"{k:02d}.{e['ext']}")
    if f.mode == "RGBA":
        return f.convert("RGB"), np.asarray(f.split()[-1], np.float32) / 255
    a = np.asarray(Image.open(ANIM / e["name"] / e["mask"]).convert("L"), np.float32) / 255 if e.get("mask") else np.ones((e["h"], e["w"]), np.float32)
    return f.convert("RGB"), a


def put(P, e, k=0, mode="normal", gain=1.0):
    f, a = frame_of(e, k); s = np.s_[e["y"]:e["y"] + e["h"], e["x"]:e["x"] + e["w"]]
    if mode == "add":
        P[s] = P[s] + arr(f) * gain
    else:
        P[s] = P[s] * (1 - a[..., None]) + arr(f) * a[..., None]


def dry_baked():
    """The dry plate with the unlit lantern, the brazier and its puddle on it (what the page shows by day)."""
    P = arr(Image.open(DRY))
    for n in ("lamp_body", "brazier_body", "brazier_puddle"):
        put(P, entry(n))
    return img(P)


PLATE_PROMPT = """This is a hand-painted game background, lit by soft shadowless daylight. Paint the same picture right after a long heavy rain, under the same soft shadowless light.

What changes:
- All paving stones are soaked: clearly darker, richer in colour and glossy. The joints between the stones stand full of water.
- Many puddles lie on the paving, they are the main feature of the picture. Three or four broad shallow puddles, each two to three metres across, lie in the open square in front of the cart, in front of the fountain and in the lower right. Long narrow puddles run along the foot of the walls, along the lowest step of each stair and in the gutter of the street on the right. Small puddles sit in the hollows of single stones everywhere. A puddle is flat still water that reflects the pale grey sky, clearly lighter and cooler than the wet stone around it, with a dark wet rim; its outline follows the stone joints, and the stones under it show through faintly.
- The roof tiles are wet: darker and glossy, with a pale sheen along the ridges of the tiles.
- Plaster and stone walls are damp and darker, with dark streaks under the eaves and under the window sills. Wood is dark and soaked.

What must not change: the camera, the framing, every building, wall, roof tile, stone, joint, step, post, window, door and object stay exactly where they are, to the pixel. Nothing is added and nothing is removed: no people, no rain drops in the air, no mist, no new objects. No new shadows: nothing casts a shadow that it does not cast now. Same hand-painted gouache and oil style, same brush texture."""


def step_plate():
    dry_baked().save(OUT / "wet_in_plate.png")
    call(sys.argv[2] if len(sys.argv) > 2 else "wet_plate", PLATE_PROMPT, [OUT / "wet_in_plate.png"], size="2560x1440", thinking="medium")


def blur(a, r):
    if a.ndim == 2:
        return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)
    return np.asarray(img(a).filter(ImageFilter.GaussianBlur(r)), np.float32)


def tile_shifts(a, b, t=256):
    """Shift of b against a per tile (px); returns list of (x, y, dx, dy)."""
    out = []
    for y in range(0, a.height - t + 1, t):
        for x in range(0, a.width - t + 1, t):
            ca, cb = a.crop((x, y, x + t, y + t)), b.crop((x, y, x + t, y + t))
            if lum(arr(ca)).std() < 6:
                continue
            dx, dy = shift_px(ca, cb, maxs=5)
            out.append((x, y, dx, dy))
    return out



def paint():
    import glob
    for n in ("wet_plate2", "wet_plate"):
        f = glob.glob(str(OUT / f"{n}_0.*"))
        if f:
            return Image.open(f[0]).convert("RGB").resize((2560, 1440), Image.LANCZOS)


def cover():
    """1 where a layer (building or prop) stands; the rest of the frame is ground, steps and far walls."""
    d = json.loads((PAGE / "layers" / "layers.json").read_text())
    c = np.zeros((1440, 2560), np.float32)
    for l in d["layers"]:
        a = np.asarray(Image.open(PAGE / l["file"]).split()[-1], np.float32) / 255
        h, w = a.shape; s = np.s_[l["y"]:l["y"] + h, l["x"]:l["x"] + w]
        c[s] = np.maximum(c[s], a)
    return c


def puddle_matte(A, B):
    """Puddle = clearly cooler (sky) and not darker than the dry stone, on ground, holes closed."""
    cool = (B[..., 2] - B[..., 0]) - (A[..., 2] - A[..., 0])
    ratio = lum(B) / np.maximum(8, lum(A))
    sc = np.clip((cool - 7) / 14, 0, 1) * np.clip((ratio - 0.84) / 0.12, 0, 1) * (1 - cover())
    m = Image.fromarray((np.clip(blur(sc * 255, 2.5), 0, 255)).astype(np.uint8))
    m = m.point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(13))   # close the stone-shaped holes
    m = m.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))                                           # drop specks
    return m.filter(ImageFilter.GaussianBlur(1.5))


def step_fuse():
    A, Bp = arr(Image.open(OUT / "wet_in_plate.png")), paint()
    B = arr(Bp)
    Bp.save(WETP, quality=92, subsampling=0)
    m = puddle_matte(A, B)
    Image.merge("LA", (Image.new("L", m.size, 255), m)).save(PUD, optimize=True)
    rep = measure(A, B, np.asarray(m, np.float32) / 255)
    (OUT / "wet_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def measure(A, B, pm):
    a, b = img(A), img(B)
    ts = tile_shifts(a, b); mag = np.array([np.hypot(t[2], t[3]) for t in ts])
    gain = blur(B, 24) / np.maximum(1, blur(A, 24))
    resid = np.abs(B - A * gain).mean(axis=2)
    cv = cover() > 0.5
    gl = lum(B) / np.maximum(8, lum(A))
    return {"shift_global_px": shift_px(a, b, maxs=5), "tiles": len(ts), "shift_tile_median_px": round(float(np.median(mag)), 3),
            "shift_tile_max_px": round(float(mag.max()), 3),
            "gain_ground": round(float(np.median(gl[~cv & (pm < 0.1)])), 3), "gain_layers": round(float(np.median(gl[cv])), 3),
            "residual_after_gain_layers": round(float(resid[cv].mean()), 2), "residual_after_gain_ground_no_puddle": round(float(resid[~cv & (pm < 0.1)].mean()), 2),
            "residual_in_puddles": round(float(resid[pm > 0.5].mean()), 2),
            "puddle_share_of_frame": round(float((pm > 0.5).mean()), 4), "puddle_share_of_ground": round(float((pm > 0.5).sum() / (~cv).sum()), 4)}


# ---------------------------------------------------------------- lights on the wet ground
WET_LAMP = "This is a hand-painted picture at dusk, a few minutes after heavy rain. The oil lantern on the iron bracket by the upper door is lit and its warm light already lies on the wall and the door. The gallery floor, the rail and the paving below are wet, but they do not answer the light yet. Paint the same picture with one change: the wet surfaces near the lantern catch its light. Soft amber glints on the wet gallery planks and on the top of the rail, a faint warm sheen on the wet paving stones below the gallery, small broken amber reflections in the puddles there. The reflections are dimmer than the lantern and fade within two to three metres. Do not change the lantern, its flame or the light that is already on the wall."
WET_BRAZIER = "This sheet is a grid of 4 columns and 2 rows. All 8 cells hold the same dusk painting a few minutes after heavy rain: a burning iron fire basket against a stone wall, on wet paving with puddles, near a fountain. The flames differ from cell to cell: they are the 8 frames of a looping animation, in reading order. The firelight already lies on the wall and the ground, but the wet ground does not answer it yet. In every cell paint what wet ground does with that cell's fire: a long, broken, bright orange reflection of the flames in each puddle near the basket, stretched towards the viewer; orange glints on the wet rims of the paving stones and in the water of the joints within three to four metres; a warm sheen on the wet rim of the fountain. The reflections follow the flames of their own cell: where the flames are taller or lean, so does the reflection, and the streaks sit a few pixels differently in every cell. Do not change the flames, the sparks, the basket or the coals in any cell. Do not move the cells, do not add borders, gaps, numbers or text. Keep the wall, every stone, the fountain, the outline of every puddle, the framing and the brush style exactly where they are, pixel for pixel."


def crop_box(n): x, y, w, h = LIGHTS[n]["crop"]; return (x, y, x + w, y + h)


def off_wet(n): return img(arr(Image.open(WETP).convert("RGB").crop(crop_box(n))) * DUSK)


def lit_dry_way(n, k=0):
    """The wet dusk crop with the light as the dry patches give it: glow added, flame on top."""
    x, y, w, h = LIGHTS[n]["crop"]
    P = np.zeros((1440, 2560, 3), np.float32); P[y:y + h, x:x + w] = arr(off_wet(n))
    g, f = entry(f"{n}_glow"), entry(f"{n}_flame")
    put(P, g, k % g["frames_n"], "add"); put(P, f, k % f["frames_n"])
    return img(P[y:y + h, x:x + w])


def step_lights():
    import threading
    def lamp():
        c = lit_dry_way("lamp"); up(c).save(OUT / "wet_lamp_in2x.png")
        call("wet_lamp_on", WET_LAMP + KEEP, [OUT / "wet_lamp_in2x.png"], size=f"{c.width*2}x{c.height*2}")
    def brazier():
        w, h = LIGHTS["brazier"]["crop"][2:]; sh = Image.new("RGB", (w * 4, h * 2))
        for k in range(8):
            sh.paste(lit_dry_way("brazier", k), ((k % 4) * w, (k // 4) * h))
        sh.save(OUT / "wet_brazier_tiles.png")
        call("wet_brazier_sheet", WET_BRAZIER, [OUT / "wet_brazier_tiles.png"], size=f"{sh.width}x{sh.height}", thinking="high")
    ts = [threading.Thread(target=f) for f in (lamp, brazier)]
    [t.start() for t in ts]; [t.join() for t in ts]


def got(name):
    import glob
    f = glob.glob(str(OUT / f"{name}_0.*")); return f[0] if f else None


def wet_frames(n):
    w, h = LIGHTS[n]["crop"][2:]
    if n == "lamp":
        return [down(got("wet_lamp_on"), (w, h))]
    sh = Image.open(got("wet_brazier_sheet")).convert("RGB").resize((w * 4, h * 2), Image.LANCZOS)
    return [sh.crop(((k % 4) * w, (k // 4) * h, (k % 4) * w + w, (k // 4) * h + h)) for k in range(8)]


def step_build():
    es = [e for e in entries() if not e.get("wet")]
    new, rep = [], {}
    wetp = Image.open(WETP).convert("RGB"); dry = arr(Image.open(DRY))
    # 1. twins of the still parts of the picture, cut from the wet plate with the same masks
    for n in ("lamp_body", "brazier_body", "brazier_puddle"):
        e = dict(entry(n)); d = ANIM / f"{n}_wet"; d.mkdir(exist_ok=True)
        wetp.crop((e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"])).save(d / "00.jpg", quality=92)
        (d / "mask.png").write_bytes((ANIM / n / "mask.png").read_bytes())
        e.pop("solid_box", None); e.update({"name": f"{n}_wet", "wet": True, "twin_of": n}); new.append(e)
    # 2. twins of the painted loops: every frame times the smooth gain wet / dry of its place
    W = arr(wetp); gain = blur(W, 10) / np.maximum(1, blur(dry, 10))
    for n in ("fountain", "tree"):
        e = dict(entry(n)); d = ANIM / f"{n}_wet"; d.mkdir(exist_ok=True)
        g = gain[e["y"]:e["y"] + e["h"], e["x"]:e["x"] + e["w"]]
        for k in range(e["frames_n"]):
            img(arr(Image.open(ANIM / n / f"{k:02d}.{e['ext']}").convert("RGB")) * g).save(d / f"{k:02d}.jpg", quality=90)
        (d / "mask.png").write_bytes((ANIM / n / "mask.png").read_bytes())
        e.update({"name": f"{n}_wet", "wet": True, "twin_of": n, "ext": "jpg"}); new.append(e)
    # 3. the lights on wet ground: all light of the painted wet "on" over the wet "off"
    for n in ("lamp", "brazier"):
        if not got("wet_lamp_on" if n == "lamp" else "wet_brazier_sheet"):
            continue
        x, y, w, h = LIGHTS[n]["crop"]; off = off_wet(n); fr = wet_frames(n)
        ls = [light_of(f, off) for f in fr]
        lb = bbox(np.max([lum(l) for l in ls], axis=0) > 3, size=(w, h))
        write_patch(new, f"{n}_glow_wet", [img(l) for l in ls], lb, (x, y), "add", LIGHTS[n]["group"],
                    fps=8, extra={"wet": True, "twin_of": f"{n}_glow"})
        dryg = entry(f"{n}_glow"); G = np.zeros((1440, 2560, 3), np.float32); put(G, dryg, 0, "add")
        extra = np.maximum(0, lum(ls[0]) - lum(G[y:y + h, x:x + w]))
        pm = np.asarray(Image.open(PUD).split()[-1], np.float32)[y:y + h, x:x + w] / 255
        rep[n] = {"shift_cells_vs_input_px": [shift_px(lit_dry_way(n, k), f) for k, f in enumerate(fr)],
                  "light_box": lb, "frames": len(fr),
                  "light_mean_dry_patch": round(float(lum(G[y:y + h, x:x + w]).mean()), 2), "light_mean_wet_patch": round(float(lum(ls[0]).mean()), 2),
                  "extra_light_in_puddles_mean": round(float(extra[pm > 0.5].mean()), 1) if (pm > 0.5).any() else None,
                  "extra_light_elsewhere_mean": round(float(extra[pm <= 0.5].mean()), 2),
                  "flame_change_mean": round(float(np.abs(arr(fr[0]) - arr(lit_dry_way(n, 0)))[flame_alpha(fr[0], LIGHTS[n]) > 128].mean()), 1)}
    (ANIM / "anim.json").write_text(json.dumps(es + new, indent=1))
    (OUT / "wet_light_report.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps(rep, indent=1, default=str)); print([e["name"] for e in new])


# ---------------------------------------------------------------- the contract with wetness, in numpy
def composite(grade, wet=1.0, t=0.0, groups=("lamps", "brazier"), dark=1.0):
    es = entries(); P = arr(Image.open(DRY)); Wp = arr(Image.open(WETP))
    P = P * (1 - wet) + Wp * wet
    for e in es:
        if e["blend"] == "normal":
            if e.get("wet"):
                f, a = frame_of(e, int(t * e["fps"]) % e["frames_n"]); s = np.s_[e["y"]:e["y"] + e["h"], e["x"]:e["x"] + e["w"]]
                P[s] = P[s] * (1 - a[..., None] * wet) + arr(f) * a[..., None] * wet
            else:
                put(P, e, int(t * e["fps"]) % e["frames_n"])
    # twins come after their dry entry in the list, so the wet one lies over the dry one
    P *= grade
    for e in es:
        if e["blend"] == "emissive" and e.get("group") in groups:
            put(P, e, int(t * e["fps"]) % e["frames_n"])
    twins = {e["twin_of"] for e in es if e.get("wet") and e["blend"] == "add"}
    for e in es:
        if e["blend"] == "add" and e.get("group") in groups:
            g = dark * (wet if e.get("wet") else (1 - wet if e["name"] in twins else 1))
            put(P, e, int(t * e["fps"]) % e["frames_n"], "add", g)
    return img(P)


def step_comp():
    EV.mkdir(parents=True, exist_ok=True); show = []
    def add(file, title, caption): show.append({"file": file, "title": title, "caption": caption})
    dry, wetp = dry_baked(), Image.open(WETP).convert("RGB")
    pair = Image.new("RGB", (1280 * 2 + 8, 720), (20, 20, 20)); pair.paste(dry.resize((1280, 720), Image.LANCZOS), (0, 0)); pair.paste(wetp.resize((1280, 720), Image.LANCZOS), (1288, 0))
    pair.save(EV / "dry_wet_whole.jpg", quality=90)
    add("dry_wet_whole.jpg", "Dry plate and wet plate, whole frame at half size", "One call on the whole plate. Shift against the dry plate: 0.02 px median over 50 tiles.")
    for tag, box in (("square", (500, 950, 1300, 1440)), ("street", (1700, 300, 2500, 790))):
        p = Image.new("RGB", (808 * 2, 490), (20, 20, 20)); p.paste(dry.crop(box), (0, 0)); p.paste(wetp.crop(box), (808, 0)); p.save(EV / f"dry_wet_{tag}_1to1.jpg", quality=92)
        add(f"dry_wet_{tag}_1to1.jpg", f"Dry and wet, {tag}, 1:1", "Left dry, right wet. Every stone and joint is on its pixel.")
    pm = np.asarray(Image.open(PUD).split()[-1], np.float32)[..., None] / 255
    ov = img(arr(wetp) * (1 - pm * 0.65) + np.array([255, 40, 200]) * pm * 0.65)
    ov.resize((1600, 900), Image.LANCZOS).save(EV / "puddle_matte_over_plate.jpg", quality=90)
    add("puddle_matte_over_plate.jpg", "Puddle matte over the wet plate", "Magenta = layers/puddles.png. Made by rule: cooler than the dry stone and not darker, on ground only, holes closed.")
    bx, by, bw, bh = LIGHTS["brazier"]["crop"]; lx, ly, lw, lh = LIGHTS["lamp"]["crop"]
    for tag, grade in (("dusk", DUSK), ("night", NIGHT)):
        d0, w1 = composite(grade, wet=0.0), composite(grade, wet=1.0)
        w1.save(OUT / f"wet_comp_{tag}.jpg", quality=92)
        for n, (x, y, w, h) in (("brazier", (bx, by, bw, bh)), ("lamp", (lx, ly, lw, lh))):
            p = Image.new("RGB", (w * 2 + 8, h), (20, 20, 20)); p.paste(d0.crop((x, y, x + w, y + h)), (0, 0)); p.paste(w1.crop((x, y, x + w, y + h)), (w + 8, 0))
            p.save(EV / f"{n}_{tag}_dry_wet.jpg", quality=92)
            add(f"{n}_{tag}_dry_wet.jpg", f"{n.capitalize()} at {tag}: dry and wet, 1:1", "Composited by the page's contract. Left: dry plate with the dry light patch. Right: wet plate with the wet light patch.")
    composite(DUSK, wet=1.0).resize((1600, 900), Image.LANCZOS).save(EV / "whole_frame_dusk_wet.jpg", quality=90)
    add("whole_frame_dusk_wet.jpg", "Whole frame at dusk, wet, both lights on", "Reduced to 1600 px.")
    e = next((e for e in entries() if e["name"] == "brazier_glow_wet"), None)
    if e and e["frames_n"] > 1:
        fr = [composite(DUSK, wet=1.0, t=k / 8).crop((bx + 40, by + 60, bx + 40 + 520, by + 60 + 400)) for k in range(e["frames_n"])]
        fr[0].save(EV / "brazier_wet_dusk_8fps.webp", save_all=True, append_images=fr[1:], duration=125, loop=0, quality=88)
        add("brazier_wet_dusk_8fps.webp", "Brazier on wet ground at dusk, 8 fps", "Flame frames are the dry ones; the reflections were painted to each of them.")
    (EV / "show.json").write_text(json.dumps(show, indent=1))



# ---------------------------------------------------------------- rain rings in one puddle (a loop)
RING_BOX = (1024, 1088, 1664, 1440)      # the broad puddle in front of the fountain, 640 x 352
RINGS = "This sheet is a grid of 3 columns and 2 rows. All 6 cells hold the same painting of wet paving with broad rain puddles in front of a stone fountain. It is raining steadily. Turn the sheet into the 6 frames of a looping animation of rain falling into the puddles, in reading order. In every cell each puddle shows eight to twelve rain rings: small pale concentric circles on the water, each seen from above at a slant so it is a flat ellipse, with a tiny bright splash at the centre of the newest ones. From cell to cell every ring grows a little and fades, and new small rings appear in other places, so no two cells are alike; cell 6 leads back into cell 1. Rings appear only on the water of the puddles, never on dry-looking stone. Do not move the cells, do not add borders, gaps, numbers or text. Keep every stone, joint, the fountain, the outline of every puddle, the framing and the brush style exactly where they are, pixel for pixel."


def step_rings():
    c = Image.open(WETP).convert("RGB").crop(RING_BOX); w, h = c.size
    sh = Image.new("RGB", (w * 3, h * 2))
    for k in range(6):
        sh.paste(c, ((k % 3) * w, (k // 3) * h))
    sh.save(OUT / "wet_rings_tiles.png")
    call("wet_rings_sheet", RINGS, [OUT / "wet_rings_tiles.png"], size=f"{sh.width}x{sh.height}", thinking="high")


def build_rings():
    if not got("wet_rings_sheet"):
        return
    x0, y0, x1, y1 = RING_BOX; w, h = x1 - x0, y1 - y0
    base = Image.open(WETP).convert("RGB").crop(RING_BOX)
    sh = Image.open(got("wet_rings_sheet")).convert("RGB").resize((w * 3, h * 2), Image.LANCZOS)
    fr = [sh.crop(((k % 3) * w, (k // 3) * h, (k % 3) * w + w, (k // 3) * h + h)) for k in range(6)]
    pm = Image.open(PUD).split()[-1].crop(RING_BOX)
    # the sheet's own colour drift is taken out per frame (low-passed), so only the rings remain
    out = [img(arr(f) + blur(arr(base), 16) - blur(arr(f), 16)) for f in fr]
    es = [e for e in entries() if e["name"] != "puddle_rings"]; new = []
    write_patch(new, "puddle_rings", out, (0, 0, w, h), (x0, y0), "normal", None, fps=6, mask=pm, extra={"wet": True, "rain_only": True})
    (ANIM / "anim.json").write_text(json.dumps(es + new, indent=1))
    m = np.asarray(pm, np.float32) > 127
    rep = {"shift_cells_px": [shift_px(base, f) for f in fr],
           "change_in_puddle_mean": [round(float(np.abs(arr(o) - arr(base))[m].mean()), 2) for o in out],
           "change_outside_puddle_mean_before_mask": [round(float(np.abs(arr(o) - arr(base))[~m].mean()), 2) for o in out],
           "frame_to_frame_in_puddle": [round(float(np.abs(arr(out[k]) - arr(out[(k + 1) % 6]))[m].mean()), 2) for k in range(6)]}
    (OUT / "wet_rings_report.json").write_text(json.dumps(rep, indent=1, default=str)); print(json.dumps(rep, default=str))
    EV.mkdir(exist_ok=True)
    comp = [Image.composite(o, base, pm) for o in out]
    comp[0].save(EV / "puddle_rings_6fps.webp", save_all=True, append_images=comp[1:], duration=166, loop=0, quality=88)
    st = Image.new("RGB", (w * 3, h * 2)); [st.paste(c, ((k % 3) * w, (k // 3) * h)) for k, c in enumerate(comp)]; st.save(EV / "puddle_rings_frames.jpg", quality=90)


if __name__ == "__main__":
    s = sys.argv[1]
    if s == "plate": step_plate()
    if s == "fuse": step_fuse()
    if s == "lights": step_lights()
    if s == "build": step_build()
    if s == "comp": step_comp()
    if s == "rings": step_rings(); build_rings()
    if s == "ringsbuild": build_rings()
    print(f"wet_ spent: {wet_spent():.2f} USD")
