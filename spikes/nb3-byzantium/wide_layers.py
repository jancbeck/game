"""Layer split of the wide world's right part, layers.json, the seam measure and the evidence pictures."""
import json, os, pathlib, shutil
import numpy as np
from PIL import Image, ImageDraw
import wide
from wide import B, OUT, P, ROOT, GEO, HERE, W, H, HALF
import build_page

SPLIT_X0 = 2200      # the frame of the split: it holds the post office whole
# new layers: name, index in the split, proxy layer in the box model, height on walkable ground (m) or None
NEW = [("post_office", 1, "post_office", None), ("shed", 2, "shed", None), ("crates", 3, "crates", 0.6),
       ("beacon", 4, "beacon", 1.0), ("bollards", 5, "bollards", 0.5), ("boat", 6, "boat", None)]
OLD_H = {"cart": 0.8, "jars": 0.8, "fountain": 0.5, "tree": 0.4}       # as in build_page.SOLID, plus the tree's planter
REPLACED = {"post_office"}                                              # cut by the old frame edge, painted anew


def split():
    f = OUT / "wide_in_split.png"
    Image.open(ROOT / "img" / "plate_flat.jpg").crop((SPLIT_X0, 0, SPLIT_X0 + HALF, H)).save(f)
    wide.run("wide_dec", (P / "wide_decompose.txt").read_text(), [f], size="2560x1440", text=True)


def layers():
    wide.build()
    L = ROOT / "layers"; L.mkdir(parents=True, exist_ok=True)
    old = json.loads((HERE / "page" / "layers" / "layers.json").read_text())
    meta = []
    for l in old["layers"]:
        if l["name"] in REPLACED:
            continue
        for k in ("file", "depth"):
            shutil.copy(HERE / "page" / l[k], ROOT / l[k])
        meta.append({**l, "h": OLD_H.get(l["name"])})
    ids = np.asarray(Image.open(GEO / "ids.png"))
    for name, k, proxy, h in NEW:
        src = OUT / f"wide_dec_{k}.png"
        a0 = np.asarray(Image.open(src).convert("RGBA").resize((HALF, H)))[..., 3]
        a = np.zeros((H, W), np.uint8); a[:, SPLIT_X0:SPLIT_X0 + HALF] = a0
        ys, xs = np.where(a > 8)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        crop = a[y0:y1, x0:x1]
        Image.fromarray(np.dstack([np.full_like(crop, 255)] * 3 + [crop]), "RGBA").save(L / f"{name}.png", optimize=True)
        t = build_page.spread(B.layer_depth(proxy))[y0:y1, x0:x1]
        wide.depth_png(t, L / f"{name}_depth.png")
        box = np.isin(ids, [o["id"] for o in B.OBJECTS.values() if o["layer"] == proxy])
        m = a > 128
        iou = (m & box).sum() / max(1, (m | box).sum())
        meta.append({"name": name, "file": f"layers/{name}.png", "x": int(x0), "y": int(y0), "w": int(x1 - x0), "h_px": int(y1 - y0),
                     "prisms": [n for n, o in B.OBJECTS.items() if o["layer"] == proxy], "source": src.name,
                     "depth": f"layers/{name}_depth.png", "h": h})
        print(f"{name:12} {x1-x0}x{y1-y0} at {x0},{y0}  IoU with the boxes {iou:.2f}  soft px {int(((crop>8)&(crop<247)).sum())}")
    for m in meta:                       # one format for old and new: w, h_px are the crop's size; "h" is metres
        if "h_px" not in m:
            m["h_px"] = m.pop("h_px", None)
    out = []
    for m in meta:
        d = dict(m)
        if d.get("h_px") is None:        # an old entry: its "h" was replaced above by metres, the pixel height is in the file
            d["h_px"] = Image.open(ROOT / d["file"]).size[1]
        out.append(d)
    # the page reads L.h as the crop's pixel height; keep that name for it and give the metres as "height_m"
    final = [{**{k: v for k, v in d.items() if k not in ("h", "h_px")}, "h": d["h_px"], "height_m": d["h"]} for d in out]
    (L / "layers.json").write_text(json.dumps({"plates": ["flat"], "plate_sun": {}, "layers": final, "zone_rules": old["zone_rules"]}, indent=1))


def seam():
    """Colour step across the join for each method: |mean of 8 columns left - mean of 8 columns right|, on the
    ground only, against the same measure at every other column of the picture (its natural level)."""
    wide.build() if not B.OBJECTS else None
    ids = np.asarray(Image.open(GEO / "ids.png")); ground = ids == 1
    left = np.asarray(Image.open(wide.LEFT).convert("RGB"), np.float32)
    pics = {"a": np.concatenate([left, np.asarray(Image.open(wide.first("wide_a")).convert("RGB"), np.float32)], 1)}
    b1 = np.asarray(Image.open(wide.first("wide_b1")).convert("RGB"), np.float32)
    b = np.zeros((H, W, 3), np.float32); b[:, :HALF] = left; b[:, 1920:4480] = b1
    b[:, 1920:HALF] = wide.fade(left[:, 1920:], b1[:, :640], 640 - 96, 640)
    pics["b"] = b
    pics["t"] = np.asarray(Image.open(OUT / "wide_canvas.png").convert("RGB"), np.float32)
    res = {}
    for n, im in pics.items():
        g = im.mean(2); steps = []
        for x in range(1960, 4400, 8):
            rows = ground[:, x - 8:x + 8].all(1)
            if rows.sum() < 60:
                steps.append(np.nan); continue
            steps.append(abs(g[rows, x - 8:x].mean() - g[rows, x:x + 8].mean()))
        steps = np.array(steps); xs = np.arange(1960, 4400, 8)
        at = steps[(xs >= 2552) & (xs <= 2568)]
        # row by row: how many ground rows have a step of more than 12 grey levels exactly at the join
        rows = ground[:, HALF - 8:HALF + 8].all(1)
        d = np.abs(g[:, HALF - 4:HALF].mean(1) - g[:, HALF:HALF + 4].mean(1))[rows]
        k = np.abs(g[:, HALF + 300 - 4:HALF + 300].mean(1) - g[:, HALF + 300:HALF + 304].mean(1))[ground[:, HALF + 292:HALF + 308].all(1)]
        res[n] = {"step_at_join": round(float(np.nanmax(at)), 2), "typical_step": round(float(np.nanmedian(steps)), 2),
                  "p95_step": round(float(np.nanpercentile(steps, 95)), 2),
                  "rows_over_12_at_join_pct": round(float((d > 12).mean() * 100), 1), "rows_over_12_elsewhere_pct": round(float((k > 12).mean() * 100), 1),
                  "mean_colour_left_of_join": [round(float(v), 1) for v in im[:, HALF - 200:HALF][ground[:, HALF - 200:HALF]].mean(0)],
                  "mean_colour_right_of_join": [round(float(v), 1) for v in im[:, HALF:HALF + 200][ground[:, HALF:HALF + 200]].mean(0)]}
        print(n, res[n])
    (OUT / "wide_seam.json").write_text(json.dumps(res, indent=1))
    return pics


def evidence():
    E = HERE / "evidence" / "wide"; E.mkdir(parents=True, exist_ok=True)
    pics = seam()
    def lab(im, text):
        d = ImageDraw.Draw(im); d.rectangle([0, 0, 14 + 9 * len(text), 30], fill=(20, 16, 12)); d.text((8, 8), text, fill=(240, 220, 170)); return im
    Image.open(ROOT / "img" / "plate_flat.jpg").resize((2560, 720), Image.LANCZOS).save(E / "01_whole_world_5120_at_half_size.jpg", quality=90)
    names = {"a": "a: right screen alone, hard join at the marked column", "b": "b: frame shifted 640 px, kept strip, cross-fade", "t": "t: as b, but cut objects painted anew (delivered)"}
    for k, (n, im) in enumerate(pics.items()):
        c = Image.fromarray(np.clip(im[400:1440, 2040:3080], 0, 255).astype(np.uint8))
        ImageDraw.Draw(c).line([(520, 0), (520, 14)], fill=(255, 60, 60), width=3)
        lab(c, names[n]).save(E / f"0{k+2}_seam_{n}_1to1.jpg", quality=92)
    Image.open(OUT / "wide_canvas.png").crop((4080, 200, 5120, 1440)).save(E / "05_far_right_second_step_1to1.jpg", quality=92)
    Image.open(GEO / "blockout.png").resize((2560, 720), Image.LANCZOS).save(E / "06_box_model_5120_at_half_size.jpg", quality=90)
    # the split: every new layer on a checker
    cells = []
    chk = np.indices((H, HALF)).sum(0) // 32 % 2
    bgc = np.where(chk[..., None] == 1, 190, 150).astype(np.float32) * np.ones(3)
    for name, k, _, _ in NEW:
        r = np.asarray(Image.open(OUT / f"wide_dec_{k}.png").convert("RGBA").resize((HALF, H)), np.float32)
        a = r[..., 3:] / 255
        cells.append(lab(Image.fromarray((r[..., :3] * a + bgc * (1 - a)).astype(np.uint8)).resize((853, 480), Image.LANCZOS), name))
    sheet = Image.new("RGB", (853 * 3, 480 * 2))
    for i, c in enumerate(cells):
        sheet.paste(c, (853 * (i % 3), 480 * (i // 3)))
    sheet.save(E / "07_layer_split_right_part.jpg", quality=90)


# ------------------------------------------------------------------------------- the water loop
WX0, WW, WY0, WH, WS = 4352, 640, 800, 512, 2   # the patch (x, width, y, height) and the scale it is sent at


def water_mask():
    """Water as the box model sees it (ground id, surface at the water's height), minus the boat's matte."""
    wide.build() if not B.OBJECTS else None
    ids = np.asarray(Image.open(GEO / "ids.png"))
    d = np.asarray(Image.open(GEO / "depth.png")).astype(np.float32)
    t = B.DEPTH_NEAR + (d[..., 0] * 256 + d[..., 1]) / 65535 * (B.DEPTH_FAR - B.DEPTH_NEAR)
    py, px = np.mgrid[0:H, 0:W].astype(np.float32)
    z = ((H - py) / B.PX_PER_M + B.SU0) * B.CE - t * B.SE
    m = (ids == 1) & (np.abs(z - wide.WATER_Z) < 0.05)
    boat = np.zeros((H, W), bool)
    L = next(l for l in json.loads((ROOT / "layers" / "layers.json").read_text())["layers"] if l["name"] == "boat")
    boat[L["y"]:L["y"] + L["h"], L["x"]:L["x"] + L["w"]] = np.asarray(Image.open(ROOT / L["file"]))[..., 3] > 20
    m &= ~wide.grow(boat, 3)
    from PIL import ImageFilter
    soft = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2.5))
    return soft.crop((WX0, WY0, WX0 + WW, WY0 + WH))


def water(n=9):
    import nb3
    n = int(n)
    f = OUT / "wide_water_crop.png"
    Image.open(OUT / "wide_canvas.png").convert("RGB").crop((WX0, WY0, WX0 + WW, WY0 + WH)).resize((WW * WS, WH * WS), Image.LANCZOS).save(f)
    txt = (P / "wide_water.txt").read_text()
    first = txt.split("TURN 1:\n")[1].split("\n\nNEXT TURNS:")[0].strip()
    nxt = txt.split("NEXT TURNS:\n")[1].strip()
    turns = None
    for k in range(2, n + 2):
        p, imgs = (first, [f]) if k == 2 else (nxt.format(k=k, p=k - 1), [])
        _, turns = nb3.call(f"wide_water_{k:02d}", p, imgs, size=f"{WW * WS}x{WH * WS}", thinking=os.environ.get("WATER_THINK", "medium"), history=turns)


def water_loop(nl=6, kf=3):
    import flip_lib as FL
    from flip_loop import crossfade
    nl, kf = int(nl), int(kf)
    ref = Image.open(OUT / "wide_canvas.png").convert("RGB").crop((WX0, WY0, WX0 + WW, WY0 + WH))
    gen = [Image.open(p).convert("RGB").resize((WW, WH), Image.LANCZOS) for p in sorted(OUT.glob("wide_water_[0-9][0-9]_0.*"))]
    mask = water_mask(); m = np.asarray(mask, np.float32) / 255
    wat, still = m > 0.9, np.asarray(Image.fromarray(((m > 0) * 255).astype(np.uint8)).resize((WW, WH))) == 0
    A = [np.asarray(g, np.float32) for g in gen]; R = np.asarray(ref, np.float32)
    mad = lambda a, b, k: float(np.abs(a - b).mean(2)[k].mean())
    res = {"frames_generated": len(gen),
           "still_vs_input": [round(mad(a, R, still), 2) for a in A],
           "water_pair": [round(mad(A[i], A[i + 1], wat), 2) for i in range(len(A) - 1)],
           "water_lag_curve": [round(float(np.mean([mad(A[i], A[i + l], wat) for i in range(len(A) - l)])), 2) for l in range(1, 6)],
           "water_vs_input": [round(mad(a, R, wat), 2) for a in A]}
    loop = crossfade(gen, nl, kf)
    res["loop_pairs"] = [round(mad(np.asarray(loop[i], np.float32), np.asarray(loop[(i + 1) % nl], np.float32), wat), 2) for i in range(nl)]
    d = ROOT / "anim" / "water"; d.mkdir(parents=True, exist_ok=True)
    for i, fr in enumerate(loop):
        fr.save(d / f"{i:02d}.jpg", quality=90)
    mask.save(d / "mask.png")
    (ROOT / "anim" / "anim.json").write_text(json.dumps([{"name": "water", "x": WX0, "y": WY0, "w": WW, "h": WH, "ext": "jpg", "fps": 8,
                                                         "frames_n": nl, "mask": "mask.png", "blend": "normal"}], indent=1))
    (OUT / "wide_water.json").write_text(json.dumps(res, indent=1)); print(res)
    E = HERE / "evidence" / "wide"
    comp = [Image.composite(fr, ref, mask) for fr in loop]
    comp[0].save(E / "08_water_loop.webp", save_all=True, append_images=comp[1:], duration=125, loop=0, quality=85)
    FL.sheet(comp, cols=3, width=1920).save(E / "09_water_loop_frames_1to1_crop.jpg", quality=90)
