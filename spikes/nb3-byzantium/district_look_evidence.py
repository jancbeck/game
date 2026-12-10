#!/usr/bin/env python3
"""Pictures and show.json for evidence/look, from out/d3_* and the exported scene. Run after district_look.py check."""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
HERE = pathlib.Path(__file__).resolve().parent
OUT, EV, S = HERE / "out", HERE / "evidence" / "look", HERE / "page" / "scenes" / "district"
BG = (20, 16, 12)
show = []


def op(f):
    return Image.open(f).convert("RGB")


def first(stem):
    return next(p for p in sorted(OUT.glob(stem + "_0.*")) if p.suffix in (".jpg", ".png"))


def sheet(panels, name, title, cap, cols=None, q=90):
    """panels: [(label, image)], all the same size."""
    cols = cols or len(panels); w, h = panels[0][1].size; rows = -(-len(panels) // cols)
    sh = Image.new("RGB", (cols * w + (cols - 1) * 10, rows * (h + 40)), BG); d = ImageDraw.Draw(sh)
    for k, (lab, im) in enumerate(panels):
        x, y = (k % cols) * (w + 10), (k // cols) * (h + 40)
        d.text((x + 6, y + 6), lab, fill=(240, 230, 210), font_size=24); sh.paste(im, (x, y + 40))
    sh.save(EV / name, quality=q); show.append({"file": name, "title": title, "caption": cap})


def main():
    EV.mkdir(parents=True, exist_ok=True)
    for f in EV.glob("[0-9][0-9]_*"):
        f.unlink()
    chk = json.loads((OUT / "d3_check.json").read_text())
    inn1, inn2 = op(HERE / "page/img/plate_flat.jpg"), op(HERE / "page/img/plate_flat@2x.jpg")
    old, new = op(OUT / "d2_canvas.png"), op(OUT / "d3_canvas.png")
    full2 = (OUT / "d3_canvas_2x.png").exists()
    p2 = OUT / ("d3_canvas_2x.png" if full2 else "d3_canvas_2x_part.png")
    new2 = op(p2) if p2.exists() else None
    F = chk["fine_detail_vs_inn_1x"]; fin = chk["finish_1x"]
    cw, ch = 860, 640
    c = lambda im, x, y, w=cw, h=ch: im.crop((x, y, x + w, y + h))
    sheet([("inn corner (the standard)", c(inn1, 560, 330)), ("district block before", c(old, 900, 760)), ("district block now", c(new, 900, 760))],
          "01_inn_next_to_district_1to1.jpg", "Inn corner next to the district, before and now, 1:1",
          f"Same scale, 73 px per metre. Fine detail on roofs against the inn plate: before {F['first_block']['roof']:.2f}, now {F['new']['roof']:.2f} (1.00 = the inn). "
          f"Ink-dark thin lines off the roofs: inn 0.37 %, before {fin['first_block']['wall']['ink_pct']} % on walls, now {fin['new']['wall']['ink_pct']} %.")
    sheet([("inn corner", c(inn1, 1700, 700)), ("district block before", c(old, 2750, 800)), ("district block now", c(new, 2750, 800))],
          "02_inn_next_to_district_wall_and_paving_1to1.jpg", "The same for a wall and paving, 1:1",
          f"Fine detail against the inn plate, walls: before {F['first_block']['wall']:.2f}, now {F['new']['wall']:.2f}; paving: before {F['first_block']['ground']:.2f}, now {F['new']['ground']:.2f}.")
    if new2:
        up = lambda im, x, y: im.crop((x, y, x + cw // 2, y + ch // 2)).resize((cw, ch), Image.LANCZOS)
        F2 = chk["fine_detail_vs_inn_2x"]
        sheet([("inn corner, 2x plate", c(inn2, 1500, 760)), ("district before (1x, enlarged)", up(old, 1100, 900)), ("district now, 2x plate", c(new2, 2200, 1800))],
              "03_at_zoom_2_1to1.jpg", "At zoom 2: the inn's 2x plate next to the district's, 1:1",
              (f"The district's 2x plate is 10240 x 5760 px, 20 GPT image tiles laid onto the 1x plate by script." if full2 else f"The district's 2x plate is NOT finished: 12 of 20 GPT image tiles, the upper {new2.size[1]} of 5760 rows (the account ran out of credit). It is not in the scene.") + f" Fine detail against the inn's 2x plate: roofs {F2['roof']:.2f}, walls {F2['wall']:.2f}, paving {F2['ground']:.2f}.")
        sheet([("district now, 2x plate: quay, boat, beacon", c(new2, 3000, 4500)) if full2 else ("district now, 2x plate: warehouse roof and square", c(new2, 900, 2700)), ("district now, 2x plate: post office wall and jars", c(new2, 5900, 1500))],
              "04_2x_plate_more_spots_1to1.jpg", "Two more places of the 2x plate, 1:1", "Single tiles, chipped stones, single bricks.")
    # methods on the one screen
    f00 = lambda n: op(first(n)).resize((2688, 1536), Image.LANCZOS)
    x, y, w, h = 1040, 640, 640, 520
    sheet([("first block", c(old, x, y, w, h)), ("a: GPT image detail pass on it (2x, shown at half)", op(OUT / "gpt_d3_tA.png").resize((1408, 792), Image.LANCZOS).crop((x - 300, y - 500, x - 300 + w, y - 500 + h))),
           ("b: Nano Banana restyle of it, inn cut-outs as standard", c(f00("d3_tB3"), x, y, w, h)), ("b': Nano Banana from the box model, inn plate as standard", c(f00("d3_s00"), x, y, w, h))],
          "05_methods_on_one_screen_1to1.jpg", "The methods on one screen, same place, 1:1",
          "a keeps the coarse stripes and makes giant tiles of them. b keeps the comic lines. Painting again from the box model with the inn plate as the standard for the finish (b') gives the inn's finish. "
          "So the user's diagnosis holds: the first painter was shown a blurred overview and matched it.", cols=2)
    sheet([("a: GPT detail pass on the first block, 2x", op(OUT / "gpt_d3_tA.png").crop((700, 300, 700 + cw, 300 + ch))), ("c: GPT upscale of the new painting, 2x", op(OUT / "gpt_d3_tC.png").crop((700, 300, 700 + cw, 300 + ch)))],
          "06_methods_at_2x_1to1.jpg", "GPT image at 2x: on the first block and on the new painting, 1:1",
          "Same tile. GPT image is the better finisher but it follows what it is given: on the first block the roof becomes huge tiles. On the Nano Banana repaint it gives the inn's 2x quality. Winner: both in sequence.")
    # geometry: a try that moved a roof and the kept frame
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[:1536, :2688]
    blk = np.asarray(op(OUT / "d3_block_blk_clean.png")).astype(int)[:1536, :2688]
    e = (np.abs(blk - np.roll(blk, 1, 0)).sum(2) > 30) | (np.abs(blk - np.roll(blk, 1, 1)).sum(2) > 30)
    e = np.asarray(Image.fromarray((e * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    def ov(n):
        a = np.asarray(f00(n)).copy(); a[e] = (0, 255, 255); return Image.fromarray(a).resize((1344, 768), Image.LANCZOS)
    sheet([("inn plate as standard, no words on what hides what: warehouse roof lowered", ov("d3_tB2")), ("with the model's words on what hides what: kept", ov("d3_s00"))],
          "07_roof_moved_and_fixed_half_size.jpg", "A painter that moves a roof to show a house front (left), and the cure (right)",
          "Cyan: edges of the box model. Shown the inn plate, the painter lowered the warehouse roof to show the street and the inn's gallery posts. Measure: share of model roof not painted as roof 0.12 against 0.01. "
          "Cure by rule: the prompt now says which house stands behind which roof, taken from the model. The measure triggers a retry.")
    sheet([("now", new.resize((2560, 1440), Image.LANCZOS))], "08_block_now_half_size.jpg", "The 2 by 2 block now (half size)", "5120 x 2880 px. Four frames, each one command; 13 calls in all for the kept block, 6 of them retries after a failed check.")
    sheet([("before", old.resize((2560, 1440), Image.LANCZOS))], "09_block_before_half_size.jpg", "The block before (half size)", "The first track's painting, same model.")
    J = chk["joins"]; jv, jh = J["vertical join (frames side by side)"], J["horizontal join (frames above each other)"]
    def crop(cx, cy, w=1400, h=900):
        x0, y0 = int(min(max(0, cx - w // 2), 5120 - w)), int(min(max(0, cy - h // 2), 2880 - h)); return new.crop((x0, y0, x0 + w, y0 + h))
    sheet([("", crop(jv["worst_line_at"], 1000))], "10_join_side_by_side_1to1.jpg", "Join of two frames side by side, 1:1",
          f"The join runs top to bottom through the middle. Brightness step on open ground: {jv['median_step_grey']} grey levels at the worst line, {jv['other_lines_median_step']} at a typical line away from it. Paving detail after / before the join: {jv['ground_detail_ratio']}.", q=92)
    sheet([("", crop(3300, jh["worst_line_at"]))], "11_join_above_each_other_1to1.jpg", "Join of two frames above each other, 1:1",
          f"The join runs left to right through the middle. Step: {jh['median_step_grey']} at the worst line, {jh['other_lines_median_step']} typical. Paving detail ratio {jh['ground_detail_ratio']}.", q=92)
    sheet([("", crop(jv["worst_line_at"], jh["worst_line_at"]))], "12_join_four_frames_1to1.jpg", "Where all four frames meet, 1:1", "The fourth frame had finished paint on two sides.", q=92)
    # the two defects
    b1 = (2150, 2250, 3350, 2880)
    sheet([("before: two ships on top of each other", old.crop(b1)), ("now", new.crop(b1))], "13_defect_ship_before_now_1to1.jpg", "Defect 1, the double ship: before and now, 1:1",
          "Cause: not the layers (they hold no colour). The frame on the left saw only a sliver of the ship at its edge, guessed the rest, and the next frame painted the model's ship beside it. "
          "Rule now: a small thing of which a frame sees less than half is left for the frame that sees more; the prompt counts the masts in the frame; paint on open water is measured.", cols=1)
    b2 = (0, 950, 1700, 2250)
    sheet([("before: detailed wall, coarse roof", old.crop(b2).resize((850, 650), Image.LANCZOS)), ("now", new.crop(b2).resize((850, 650), Image.LANCZOS))], "14_defect_warehouse_before_now_half_size.jpg",
          "Defect 2, the warehouse with a detailed wall and a coarse roof: before and now (half size)",
          "Cause: roof and wall lie in two frames, and each frame was only compared with its neighbour's paving. Rule now: every frame is measured against the inn plate on roofs, walls and paving.")
    tr = [("copied the old painting it was shown as a sketch", "d3_s11"), ("a kerb across the square and a wall behind the stall", "d3_s11n"), ("three ships", "d3_s11p"), ("kept: no check fails", "d3_s11qr")]
    sheet([(t, op(first(n)).resize((1344, 768), Image.LANCZOS)) for t, n in tr], "15_tries_of_the_hardest_frame_half_size.jpg", "The hardest frame (bottom right): three rejected rounds and the kept one",
          "Each round is two calls. Each fault got a rule, not a hand edit: no old painting as a sketch; hair lines removed from the box render and no holes of box render inside finished paint; masts counted from the model; "
          "wall heights in metres from the plan. Paint on open water, on open ground and inside the finished part is measured.", cols=2, q=86)
    # layers and walk area
    cfg = json.loads((S / "layers" / "layers.json").read_text())
    ovl = np.asarray(new.resize((2560, 1440), Image.LANCZOS), np.float32) * 0.45
    rng = np.random.default_rng(3)
    for L in cfg["layers"]:
        a = np.zeros((2880, 5120), np.uint8); al = np.asarray(Image.open(S / L["file"]))[..., 3]
        a[L["y"]:L["y"] + al.shape[0], L["x"]:L["x"] + al.shape[1]] = al
        a = np.asarray(Image.fromarray(a).resize((2560, 1440), Image.BILINEAR), np.float32)[..., None] / 255
        col = np.array(__import__("colorsys").hsv_to_rgb(rng.random(), 0.75, 1.0)) * 255
        ovl = ovl * (1 - 0.6 * a) + col * 0.6 * a
    src, lc = chk["layer_sources"], chk["layers_colour_vs_plate"]
    sheet([("", Image.fromarray(ovl.astype(np.uint8)))], "16_layers_on_the_new_plate.jpg", f"The {len(cfg['layers'])} layers, cut again for the new plate",
          f"Outlines from 4 model calls ({src['model call']} parts) or the box outline ({src['box outline']} parts); lowest overlap with the model {chk['layer_iou_min']:.2f}. "
          f"Layer files with colour of their own: {lc['with_own_colour']} of {lc['layers']}. A layer is alpha only; its colour is the plate's, so it cannot differ.")
    wv = S / "layers" / "walk_view.png"
    if wv.exists():
        v = Image.alpha_composite(new.convert("RGBA"), Image.open(wv).convert("RGBA")).convert("RGB").resize((2560, 1440), Image.LANCZOS); w = chk.get("walk", {})
        sheet([("", v)], "17_walk_area.jpg", "Where the figure cannot stand, on the new plate", f"walkmask.py, no hand edits. Free ground {w.get('free_m2')} m2 in {w.get('zones')} zones; links closed: {len(w.get('links_closed', []))}. Tour: {chk.get('tour', 'not run')}.")
    h = chk.get("rule_D_hidden_walk_area")
    if h and (EV / "rule_D_hidden_walk_areas.jpg").exists():
        (EV / "rule_D_hidden_walk_areas.jpg").rename(EV / "18_rule_D_hidden_walk_areas.jpg")
    if h and (EV / "18_rule_D_hidden_walk_areas.jpg").exists():
        show.append({"file": "18_rule_D_hidden_walk_areas.jpg", "title": "Ground rule D: walk area hidden behind buildings, whole district",
                     "caption": f"Red: a figure standing there is more than 80 % behind a building, seen from the game camera. Orange: 50 to 80 %. Drawn where the figure would be. "
                                f"{h['hidden_over_80pct_m2']:.0f} m2 of {h['free_m2']:.0f} m2 walkable ground are hidden; the roads behind the waterfront rows are the largest part. Measured only, the plan is unchanged."})
    for k, (f, t, cp) in enumerate((("d3_game_1.jpg", "In the game page, zoom 1: the square", "The page loads the 2x plate and shows it shrunk at zoom 1. Shadows are the page's."),
                                    ("d3_game_2.jpg", "In the game page, zoom 2: at the fountain", "The 2x plate at its own pixels."),
                                    ("d3_game_3.jpg", "In the game page: on the apron by the pier", "One ship. The figure stands in front of the beacon."),
                                    ("d3_game_4.jpg", "In the game page: behind the warehouse corner", "The figure is cut by the warehouse layer; the layer's colour is the plate's."))):
        if (OUT / f).exists():
            op(OUT / f).save(EV / f"{19 + k}_game_{k + 1}.jpg", quality=90); show.append({"file": f"{19 + k}_game_{k + 1}.jpg", "title": t, "caption": cp})
    (EV / "show.json").write_text(json.dumps(show, indent=1)); print(len(show), "pictures")


if __name__ == "__main__":
    main()
