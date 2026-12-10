#!/usr/bin/env python3
"""Track BLOCK: what is in a painted frame that the box model does not have, and what the model has that the
painting lacks. A vision model lists and locates the things; a rule compares the list with the model.

    block_see.py frame FILE X0 Y0 [NAME]     one painted frame (block pixels X0, Y0 of its top left corner)
    block_see.py rate                         hit and false-alarm rate on the frames in out/ with known faults

The vision model only answers "what stands where". Which of it is a fault is decided here, against the model's
object list (harbour_plan.PROPS, boats, ships, trees) projected into the frame.
"""
import base64, csv, json, os, pathlib, re, sys, time, urllib.request, urllib.error
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
MODEL = "gemini-3.8-flash"
USD_IN, USD_OUT = 0.5e-6, 3.0e-6          # an estimate: no price list for this model was at hand
SEND_W = 2048

PROMPT = """This is a hand-painted game background: a harbour quarter of late antiquity seen from above at an angle. Buildings, paving, steps, quay walls and water are the set.

List every separate THING that stands or lies on the open ground, on the steps, on a pier or jetty, or floats on the water, and that is not part of a building, the paving or a quay wall. Examples: cart, wagon, crate, box, barrel, sack, basket, jar, amphora, pot, market stall, table, bench, awning on posts, fountain, well, tree, bush, planter, bollard, post, lamp post, beacon, brazier, statue, trough, ladder, pile of wood or stones, rope coil, anchor, net, boat, ship, raft, buoy, person, animal. Also list each of these if you see it: a low wall, kerb, parapet or raised ledge that crosses open ground; a flight of steps; a stair built against a wall; a balcony or gallery on posts.

Do not list: windows, doors, shutters, roofs, chimneys, stains, weeds, grass, straw, puddles, single paving stones.

A group of the same things that touch (a row of jars, a stack of crates, a pile of sacks) is ONE entry. Things that stand apart are separate entries, also when they are of the same kind.

Answer with JSON only: a list of {"label": short name, "box_2d": [ymin, xmin, ymax, xmax]} with coordinates from 0 to 1000 of the picture's height and width."""


PROMPT2 = """Image 1 is a plain 3D blockout (flat colours) of a harbour quarter. Image 2 is a painting made over exactly this blockout, same camera. The painter must keep the layout: every building, roof, wall, step, quay edge and object stays where the blockout has it, and nothing may be added.

Compare them place by place and list every place where the painting has something that stands up or has a shape of its own and that the blockout does NOT have there. Look for: a wall, house front, lean-to, porch or roof painted where the blockout shows open ground, water or sky; a roof or house that is clearly smaller, lower or shifted so that ground shows where the blockout has building; steps, a kerb, a ledge, a terrace or a change of level where the blockout has flat ground; an extra object (boat, ship, jetty, cart, crate, sack, barrel, stall, post) or clearly more of them than the blockout has blocks at that place (a pile of eight crates where the blockout has three blocks).

Do not list: detail on a shape the blockout has (windows, doors, shutters, tiles, bricks, stains, weeds, ropes, rigging, mooring posts), small changes of an outline under about a twentieth of the picture's width, or differences of colour.

Answer with JSON only: a list of {"label": what the painting has there, short, "box_2d": [ymin, xmin, ymax, xmax]} with coordinates from 0 to 1000 of image 2. An empty list if the painting keeps to the blockout."""


def see2(name, blk, paint, model="gemini-3.1-pro-preview"):
    """The same question asked the other way: blockout and painting side by side, what did the painter add?"""
    f = OUT / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text())["items"]
    parts = []
    for im in (blk, paint):
        im = im.convert("RGB")
        if im.width > SEND_W:
            im = im.resize((SEND_W, round(im.height * SEND_W / im.width)), Image.LANCZOS)
        tmp = OUT / f"{name}_in.jpg"; im.save(tmp, quality=90)
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(tmp.read_bytes()).decode()}}); tmp.unlink()
    body = json.dumps({"contents": [{"role": "user", "parts": parts + [{"text": PROMPT2}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}).encode()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
                                 {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    t0 = time.time()
    for attempt in range(4):
        try:
            resp = json.loads(urllib.request.urlopen(req, timeout=400).read()); break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:600]
            if e.code in (429, 500, 503) and attempt < 3:
                time.sleep(6 * (attempt + 1)); continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
    txt = "".join(p.get("text", "") for p in (resp.get("candidates") or [{}])[0].get("content", {}).get("parts", []) if not p.get("thought"))
    try:
        items = json.loads(re.sub(r"^```(json)?|```$", "", txt.strip(), flags=re.M))
    except Exception:
        items = []
    u = resp.get("usageMetadata", {}); pro = "pro" in model
    usd = u.get("promptTokenCount", 0) * (2.5e-6 if pro else USD_IN) + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * (15e-6 if pro else USD_OUT)
    f.write_text(json.dumps({"name": name, "model": model, "items": items, "usage": u, "usd": round(usd, 4), "seconds": round(time.time() - t0, 1)}, indent=1))
    with open(HERE / "ledger.csv", "a", newline="") as fh:
        csv.writer(fh).writerow([name, "2 pictures", "see", model, 2, 0, round(time.time() - t0, 1), round(usd, 4), "STOP"])
    return items


def see(name, prompt, image, model=MODEL):
    """One vision call, text out. Returns the parsed JSON list (or []) and writes out/NAME.json and a ledger row."""
    f = OUT / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text())["items"]
    im = Image.open(image).convert("RGB")
    if im.width > SEND_W:
        im = im.resize((SEND_W, round(im.height * SEND_W / im.width)), Image.LANCZOS)
    tmp = OUT / f"{name}_in.jpg"; im.save(tmp, quality=90)
    body = json.dumps({"contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(tmp.read_bytes()).decode()}}, {"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}).encode()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
                                 {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    t0 = time.time()
    for attempt in range(4):
        try:
            resp = json.loads(urllib.request.urlopen(req, timeout=300).read()); break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:600]
            if e.code in (429, 500, 503) and attempt < 3:
                time.sleep(6 * (attempt + 1)); continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
    txt = "".join(p.get("text", "") for p in (resp.get("candidates") or [{}])[0].get("content", {}).get("parts", []) if not p.get("thought"))
    try:
        items = json.loads(re.sub(r"^```(json)?|```$", "", txt.strip(), flags=re.M))
    except Exception:
        items = []
    u = resp.get("usageMetadata", {})
    usd = u.get("promptTokenCount", 0) * USD_IN + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * USD_OUT
    f.write_text(json.dumps({"name": name, "model": model, "items": items, "usage": u, "usd": round(usd, 4), "seconds": round(time.time() - t0, 1)}, indent=1))
    tmp.unlink()
    with open(HERE / "ledger.csv", "a", newline="") as fh:
        csv.writer(fh).writerow([name, f"{im.width}x{im.height}", "see", model, 1, 0, round(time.time() - t0, 1), round(usd, 4), "STOP"])
    return items


# ------------------------------------------------------------------------------ the model's list for a frame
KIND = {  # words a vision model may use for a thing -> the model object it may be
    "fountain": ("fountain", "well", "basin"), "tree": ("tree", "bush", "planter", "shrub"), "cart": ("cart", "wagon", "wheelbarrow", "handcart"),
    "awning": ("awning", "canopy", "stall", "tent"), "jars": ("jar", "amphora", "pot", "urn", "vase", "vessel", "pottery"), "crates": ("crate", "box", "chest", "cargo", "barrel"),
    "sacks": ("sack", "bag", "bale", "pile"), "stall": ("stall", "table", "awning", "canopy", "tent", "stand", "booth"), "beacon": ("beacon", "brazier", "basket", "lamp", "post", "pillar", "bollard", "well", "chimney", "fire"),
    "bollards": ("bollard", "post", "stone", "pillar", "stump", "mooring"), "boat": ("boat", "ship", "raft", "vessel", "skiff", "dinghy"), "ships": ("ship", "boat", "vessel", "sail", "mast"),
    "inn_screen": ("stair", "steps", "balcony", "gallery", "porch", "railing", "parapet", "balustrade"), "steps": ("steps", "stair", "flight"), "jetty": ("jetty", "pier", "dock", "platform", "walkway")}
SET_WORDS = ("jetty", "pier", "dock", "quay", "paving", "roof", "building", "house", "wall of", "window", "door", "water", "wharf")


def model_things(x0, y0, w, h, min_px=250):
    """Every thing of the model that a list of the frame should hold: name -> box in frame pixels. Props, boats,
    ships (each hull apart), trees, the inn's stair and gallery, and the flights of steps."""
    import district as D, district_paint as DP
    from scipy.ndimage import label, binary_closing
    if not D.B.OBJECTS:
        D.build()
    ids = np.asarray(Image.open(OUT / "d2_block_ids.png"))[y0:y0 + h, x0:x0 + w]
    out = {}
    for n, o in D.B.OBJECTS.items():
        if not (n in D.PL.PROPS or n in ("ships", "boat", "tree", "trees", "inn_screen")):
            continue
        m = ids == o["id"]
        if m.sum() < min_px:
            continue
        if n in ("bollards", "ships", "trees"):            # things of one object that stand apart
            lab, k = label(binary_closing(m, iterations=6))
            for i in range(1, k + 1):
                ys, xs = np.nonzero(lab == i)
                if len(ys) >= 80:
                    out[f"{n}#{i}"] = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        else:
            ys, xs = np.nonzero(m); out[n] = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    fr = dict(sx0=D.BLOCK["sx0"] + x0 / D.PPM, su0=D.BLOCK["su0"] + (DP.BH - y0 - h) / D.PPM, w=w, h=h, ppm=D.PPM)
    gid = ids == D.B.OBJECTS["ground"]["id"]
    for zn, (r, hg) in D.PL.ZONES.items():
        if isinstance(hg, list):
            c = [D.proj(x, y, D.zone_z(zn, x, y), fr) for x in (r[0], r[1]) for y in (r[2], r[3])]
            b = [max(0, min(p[0] for p in c)), max(0, min(p[1] for p in c)), min(w, max(p[0] for p in c)), min(h, max(p[1] for p in c))]
            if b[2] - b[0] > 40 and b[3] - b[1] > 20:
                out[f"steps#{zn}"] = [int(v) for v in b]
    for k, r in enumerate(list(D.PL.JETTIES) + [D.PL.PIER]):
        c = [D.proj(x, y, 0, fr) for x in (r[0], r[1]) for y in (r[2], r[3])]
        b = [max(0, min(p[0] for p in c)), max(0, min(p[1] for p in c)), min(w, max(p[0] for p in c)), min(h, max(p[1] for p in c))]
        if b[2] - b[0] > 40 and b[3] - b[1] > 20:
            out[f"jetty#{k}"] = [int(v) for v in b]
    return out


def compare(items, things, w, h, x0=0, y0=0):
    """Rule: a listed thing is explained when its box meets the box of a model thing of a fitting kind (grown by
    0.6 m). What is left over is an invented object. A model thing no listed box meets is missing.
    Things in the set's own vocabulary (jetty, pier) are explained by the plan and dropped."""
    g = 44
    def meets(a, b):
        return a[0] < b[2] + g and b[0] - g < a[2] and a[1] < b[3] + g and b[1] - g < a[3]
    def inter(a, b):
        return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    seen, invented, used, small_extra = [], [], set(), []
    for it in items:
        try:
            y1, x1, y2, x2 = [float(v) for v in it["box_2d"]]
        except Exception:
            continue
        b = [x1 / 1000 * w, y1 / 1000 * h, x2 / 1000 * w, y2 / 1000 * h]; lab = str(it.get("label", "")).lower()
        seen.append((lab, b))
        best = None
        small = (b[2] - b[0]) < 80 and (b[3] - b[1]) < 110 and any(k in lab for k in ("bollard", "post", "stump", "mooring"))
        if any(k in lab for k in ("step", "stair", "jetty", "pier", "dock")):       # parts of the set: explained where the plan has one that meets the box
            hit = [n for n, mb in things.items() if n.split("#")[0] in ("steps", "jetty", "inn_screen") and meets(b, mb) and any(k in lab for k in KIND[n.split("#")[0]])]
            if hit:
                used.update(hit); continue
        if small:                                                                     # a bollard within 2 m of a model bollard is that bollard, moved (the refit's business)
            hit = [n for n, mb in things.items() if n.split("#")[0] in ("bollards", "beacon") and abs((b[0] + b[2]) / 2 - (mb[0] + mb[2]) / 2) < 146 and abs((b[1] + b[3]) / 2 - (mb[1] + mb[3]) / 2) < 146]
            if hit:
                used.add(hit[0]); continue
            small_extra.append({"label": lab, "box": [round(b[0] + x0), round(b[1] + y0), round(b[2] + x0), round(b[3] + y0)]}); continue
        for n, mb in things.items():
            kind = n.split("#")[0]
            if meets(b, mb) and any(k in lab for k in KIND.get(kind, (kind,))):
                sc = inter(b, [mb[0] - g, mb[1] - g, mb[2] + g, mb[3] + g]) / max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
                if inter(b, mb) >= 0.6 * (mb[2] - mb[0]) * (mb[3] - mb[1]) and (b[2] - b[0]) * (b[3] - b[1]) < 2.5 * (mb[2] - mb[0]) * (mb[3] - mb[1]):
                    sc = max(sc, 0.5)                              # the model's thing lies inside the listed box, painted somewhat larger: the refit's business
                if best is None or sc > best[0]:
                    best = (sc, n)
        # a listed box that is mostly somewhere else than its model thing is a second thing of that kind
        if best and best[0] >= 0.45:
            used.add(best[1]); mb = things[best[1]]
            # a group that takes far more room than the model's blocks is more of the thing than the model has
            if best[1].split("#")[0] in ("crates", "sacks", "jars") and (b[2] - b[0]) * (b[3] - b[1]) > 2.2 * (mb[2] - mb[0]) * (mb[3] - mb[1]):
                invented.append({"label": "more " + lab + " than the model has", "box": [round(b[0] + x0), round(b[1] + y0), round(b[2] + x0), round(b[3] + y0)]})
        elif (b[2] - b[0]) * (b[3] - b[1]) > 30 * 30:
            invented.append({"label": lab, "box": [round(b[0] + x0), round(b[1] + y0), round(b[2] + x0), round(b[3] + y0)]})
    # a thing the edge of the frame cuts to a sliver may be left out of a list
    missing = [n for n, mb in things.items() if n not in used and n.split("#")[0] not in ("jetty", "steps", "bollards", "trees")
               and (mb[2] - mb[0]) * (mb[3] - mb[1]) > 60 * 60 and not (mb[0] <= 1 or mb[1] <= 1 or mb[2] >= w - 1 or mb[3] >= h - 1)]
    return {"listed": len(seen), "invented": invented, "small_extra": small_extra, "missing": missing}


def frame(file, x0, y0, name=None):
    x0, y0 = int(x0), int(y0)
    im = Image.open(file); w, h = im.size
    items = see(name or ("d4see_" + pathlib.Path(file).stem), PROMPT, file)
    res = compare(items, model_things(x0, y0, w, h), w, h, x0, y0)
    return res, items


if __name__ == "__main__":
    if sys.argv[1] == "frame":
        r, items = frame(*sys.argv[2:]); print(json.dumps(r, indent=1)); print(json.dumps(items))
