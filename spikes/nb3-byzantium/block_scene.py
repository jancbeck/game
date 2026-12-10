#!/usr/bin/env python3
"""Track BLOCK: the scene folder of the district block, from the painting and the refitted model.

    block_scene.py scene       page/scenes/district: plate, model (refitted props), layers (mattes cut from the paint), zones
    block_scene.py plate2x     img/plate_flat@2x.jpg from out/d4_canvas_2x.png (JPEG under 20 MB)

Differences from district_paint.scene():
- the plate is the shadow-free painting (out/d4_flat.png);
- every layer's matte is cut from the paint (block_props.py extract); a prop without one stops the export;
- props stand where the paint has them (out/d4_refit.json): faces, footprints, proxy depth and so the walk area;
- the inn's stair and gallery are walk zones (harbour_plan.UPPER) with the inn corner's zone rules;
- the anim folder is kept (loops are made after the plate).
"""
import json, pathlib, shutil, sys
import numpy as np
from PIL import Image
import district_block as DB, block_props as BP

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"; R = OUT / "d4r"
PLATE = OUT / "d4_flat.png"


def scene(plate=None):
    BP.use_refit()
    D, DP, DL = DB.mods(); B, PL = D.B, D.PL
    S = DP.SCENE_DIR; BW, BH, PPM = DP.BW, DP.BH, D.PPM
    info = json.loads((OUT / "d4_mattes.json").read_text()); refit = json.loads((OUT / "d4_refit.json").read_text())
    T = BP.things()
    stop = [n for n, (k, _) in T.items() if k == "prop" and not info.get(n, {}).get("ok")]
    if stop:
        raise SystemExit(f"no matte from the paint for {stop}: no scene")
    # the refitted model's own renders (the painting's checks keep the plan's renders in out/d2_*)
    R.mkdir(exist_ok=True); plain = DP.OUT
    DP.OUT = R
    try:
        DP.block(); DP.sil()
    finally:
        DP.OUT = plain
    for d in ("geo", "layers"):
        shutil.rmtree(S / d, ignore_errors=True); (S / d).mkdir(parents=True)
    (S / "img").mkdir(exist_ok=True); (S / "anim").mkdir(exist_ok=True)
    Image.open(plate or PLATE).convert("RGB").save(S / "img" / "plate_flat.jpg", quality=90)
    z = np.load(R / "d2_block_z.npy"); D.depth_png(z, S / "geo" / "depth.png")
    fr = DP.FR
    PL.ZONES.update(PL.UPPER)
    zones = {}
    for zn, (r, h) in PL.ZONES.items():
        q = DP.inner_rect(zn, fr)
        small = 1.0 if zn in PL.UPPER or zn in ("under_gallery", "stair_foot") else 1.4
        if not q or q[1] - q[0] < small or q[3] - q[2] < small:
            continue
        zones[zn] = {"rect": q, **({"ramp": h} if isinstance(h, list) else {"z": h}), "blocks": []}
    model = json.loads((OUT / "d2_model.json").read_text())
    want = [tuple(l) for l in model["link_list"]] + [("square", "under_gallery"), ("square", "stair_foot")] + list(PL.UPPER_LINKS)
    links = []
    for a, b in dict.fromkeys(want):
        if a in zones and b in zones:
            A, Bz = zones[a]["rect"], zones[b]["rect"]
            ox, oy = min(A[1], Bz[1]) - max(A[0], Bz[0]), min(A[3], Bz[3]) - max(A[2], Bz[2])
            if ox > -0.3 and oy > -0.3 and max(ox, oy) >= 1.0:
                links.append([a, b])
    reach, todo = {"square"}, ["square"]
    while todo:
        a = todo.pop()
        for l in links:
            if a in l:
                o = l[0] if l[1] == a else l[1]
                if o not in reach:
                    reach.add(o); todo.append(o)
    dropped = sorted(set(zones) - reach)
    zones = {k: v for k, v in zones.items() if k in reach}; links = [l for l in links if l[0] in reach and l[1] in reach]
    sx1, su1 = fr["sx0"] + BW / PPM, fr["su0"] + BH / PPM

    def near(pts):
        for x, y, zc in pts:
            sx, dh = x * D.CY + y * D.SY, -x * D.SY + y * D.CY; su = dh * D.SE + zc * D.CE
            if fr["sx0"] - 3 < sx < sx1 + 3 and fr["su0"] - 3 < su < su1 + 3:
                return True
        return False
    faces = [f for f in B.faces_json() if near(f[1])]
    lay_in = {f[0] for f in faces}
    objects = {n: {"id": o["id"], "layer": o["layer"], "footprint": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in o["footprint"]],
                   "z0": o["z0"], "z1": o["z1"]} for n, o in B.OBJECTS.items() if o["layer"] in lay_in}
    sc = {"size": [BW, BH], "camera": {"elev_deg": 38, "yaw_deg": 11, "px_per_m": float(PPM), "sx0": fr["sx0"], "su0": fr["su0"], "depth_near": D.NEAR, "depth_far": D.FAR},
          "objects": objects, "zones": zones, "links": links, "suns": {}, "faces": faces}
    (S / "geo" / "scene.json").write_text(json.dumps(sc))
    meta = json.loads((R / "d2_sil.json").read_text())
    import build_page
    out = []
    for n in sorted((n for n in T if n in meta), key=lambda n: -meta[n][4]):
        f = OUT / f"d4_matte_{n}.png"
        if not f.exists():
            continue
        a = np.asarray(Image.open(f)); ys, xs = np.nonzero(a > 8)
        if not len(ys):
            continue
        ln = "screen" if n == "inn_screen" else n          # the inn corner's name for it: the page and walkmask.py know a layer of this name as a prop
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        crop = a[y0:y1, x0:x1]
        Image.fromarray(np.dstack([np.full_like(crop, 255)] * 3 + [crop]), "RGBA").save(S / "layers" / f"{ln}.png", optimize=True)
        t = np.full((y1 - y0, x1 - x0), np.inf, np.float32)
        bx0, by0, bx1, by1, _ = meta[n]; zc = np.load(R / f"d2_sil_{n}.npy")
        ix0, iy0, ix1, iy1 = max(x0, bx0), max(y0, by0), min(x1, bx1), min(y1, by1)
        if ix1 > ix0 and iy1 > iy0:
            t[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0] = zc[iy0 - by0:iy1 - by0, ix0 - bx0:ix1 - bx0]
        D.depth_png(build_page.spread(t, 40), S / "layers" / f"{ln}_depth.png")
        hm = PL.PROPS[n][0] if n in PL.PROPS else None
        out.append({"name": ln, "file": f"layers/{ln}.png", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
                    "prisms": [k for k, o in B.OBJECTS.items() if o["layer"] == n], "source": "block_props.py extract", "depth": f"layers/{ln}_depth.png",
                    "height_m": hm, "matte": info[n].get("matte"), "refit": bool(n in refit and refit[n].get("ok"))})
    rule = {"behind": ["inn"], "front": ["screen"]}
    cfg = {"plates": ["flat"], "plate_sun": {}, "layers": out,
           "zone_rules": {z: rule for z in ("stair", "gallery", "under_gallery") if z in zones}, "include_root_anims": False,
           "walk_open": [o for o in PL.WALK_OPEN if o["zone"] in zones], "gates_open": [g for g in PL.GATES_OPEN if g[0] in zones and g[1] in zones]}
    (S / "layers" / "layers.json").write_text(json.dumps(cfg, indent=1))
    if not (S / "anim" / "anim.json").exists():
        (S / "anim" / "anim.json").write_text("[]")
    print("zones", len(zones), sorted(zones), "| left out, not reachable in this block:", dropped, "| links", len(links), "| faces", len(faces), "| layers", len(out))


GPT_CAP = 5.0


def gpt_spend():
    import csv
    f = HERE / "gpt_ledger.csv"
    return sum(float(r["usd"]) for r in csv.DictReader(f.open()) if r["name"].startswith("d4")) if f.exists() else 0.0


def up(jobs=4):
    """2x plate: the project's tile upscaler (scripts/upscale_painting.py) on the shadow-free painting, GPT image, this track's ledger names (d4up_*)."""
    sys.path.insert(0, str(HERE.parent.parent / "scripts"))
    import upscale_painting as U, gpt_img

    def repaint(tile_png, out_png, prompt):
        if out_png.exists():
            return
        if gpt_spend() > GPT_CAP - 0.15:
            raise SystemExit("GPT image limit of this track reached")
        p = gpt_img.call(f"d4up_{tile_png.stem}", prompt, [tile_png], size=f"{U.TILE[0] * 2}x{U.TILE[1] * 2}", quality="high", fmt="png")
        shutil.copy(p, out_png)
    U.repaint = repaint
    U.MAX_OFF = 1.0
    src = OUT / "d4_canvas_1x.png"; Image.open(PLATE).convert("RGB").save(src)
    sys.argv = ["upscale_painting.py", str(src), str(OUT / "d4_canvas_2x.png"), "--work", str(OUT / "d4_up_work"), "--prompt", str(HERE / "prompts" / "d3_gpt_up.txt"), "--jobs", str(jobs)]
    U.main()


def plate2x(src=None):
    D, DP, DL = DB.mods(); S = DP.SCENE_DIR
    im = Image.open(src or OUT / "d4_canvas_2x.png").convert("RGB")
    for q in (88, 85, 82, 78, 74):
        im.save(S / "img" / "plate_flat@2x.jpg", quality=q, optimize=True, progressive=True)
        mb = (S / "img" / "plate_flat@2x.jpg").stat().st_size / 1e6
        if mb < 20:
            break
    print("2x plate", im.size, f"JPEG quality {q}, {mb:.1f} MB")


if __name__ == "__main__":
    a = sys.argv[1:]
    {"scene": scene, "plate2x": plate2x, "up": up}[a[0]](*a[1:])
