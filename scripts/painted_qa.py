"""The QA pass of a painted location: what a player would notice, found without a player.

    .venv/bin/python scripts/painted_qa.py [--location harbour] [plan shots review]      # default: all three
    .venv/bin/python scripts/painted_qa.py --location harbour accept "<reason>"          # the user accepts the open findings

The assemble step runs it after every build. `game.py check` fails for a painted location whose build has no
finished QA pass, or has open findings nobody accepted.

The build's own checks compare the depth with itself. This pass compares the game with two things the depth
does not come from: the object map (which pixels are a painted thing) and what a reviewer sees in screenshots.

  plan     Truth checks against the object map, and the list of places to photograph (probes):
             on_thing   walkable cells whose ground pixel is a painted thing that the depth calls ground:
                        the figure walks over a cart, a pile, a bench
             blocked    bare ground the blockout meant to be walkable that is not: an empty patch the
                        figure cannot enter
             outline    the figure half behind each large thing: does the cut follow the painted outline
             shadow     the figure in front of a wall late in the day: does the shadow end at the wall
             lamp       the figure near each lamp at night: is the lit paint as sharp as the unlit
             overhead   the figure under each hanging thing: can it pass under it
  shots    The game puts the figure on every probe at zoom 2 and saves a frame (--qa-shots, through the
           GPU queue), and the frames become sheets of four in renders/<location>/qa/.
  review   A reviewer that has not seen the build judges every probe on the sheets against a fixed
           checklist: a headless `claude -p` run. Its verdicts go to game/locations/<location>/data/qa.json.

Every probe a reviewer calls a defect is an open finding. Probes of the kinds on_thing and blocked are open
findings until a reviewer has looked at them. data/qa_accepted.json ({"reason": ..., "build": ...}) accepts
the open findings of one build; a new build needs a new look.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, label

sys.path.insert(0, str(Path(__file__).resolve().parent))
import painted_masks  # noqa: E402
import occlusion_audit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
GODOT = "/Applications/Godot.app/Contents/MacOS/Godot"
GROUND_M = 0.25
ON_THING_CELLS = 4            # walkable cells on one painted thing that make a probe (0.25 m2)
BLOCKED_CELLS = 8             # bare blocked cells in one piece that make a probe (0.5 m2)
OUTLINE_PX, OUTLINE_M = 3000, 1.0     # a thing this large and tall can hide a figure
MAX = {"on_thing": 24, "blocked": 12, "outline": 16, "shadow": 8, "lamp": 6, "overhead": 4}
HOUR = {"on_thing": 12.5, "blocked": 12.5, "outline": 12.5, "overhead": 12.5, "shadow": 17.0, "lamp": 23.0}
REVIEW_MODEL = "opus"
TILE = 720

CHECKLIST = {
    "on_thing": "The figure must stand on open ground. DEFECT when its feet are on or inside a solid painted thing "
                "(a cart, a bench, a crate, a pile, a barrel, a boat, steps), so it looks like it walks over or through it. "
                "OK when it stands on paving, earth, a rug-flat stain, a shadow or a puddle.",
    "blocked": "The figure was put on ground the game does not let it walk on. DEFECT when the ground around its feet is "
               "open and empty, so a player would expect to walk there, or when the figure or its shadow is cut off by "
               "nothing visible. OK when a painted thing clearly occupies the place.",
    "outline": "The figure stands partly behind a painted thing. DEFECT when the edge where the figure disappears does not "
               "follow the painted outline: a strip of the figure missing beside the thing, parts of the figure showing "
               "over the thing, a ragged or stair-stepped cut, stray specks. OK when the cut is clean on the outline.",
    "shadow": "Late afternoon; the figure stands in front of a wall or a large thing. DEFECT when the figure's shadow "
              "goes on beyond the wall it falls on (on the roof, on the ground behind the building), passes through "
              "a solid thing, floats, or is missing. OK when it lies on the ground and bends up the wall and ends there.",
    "lamp": "Night; the figure stands near a lit lamp. DEFECT when the lit area is visibly blurrier or lower in "
            "resolution than the unlit paint next to it, looks like a soft glow smeared over the picture, has blocky "
            "pixels, or lights things the lamp cannot reach. OK when lit paint is as sharp as unlit paint.",
    "overhead": "The figure stands under a thing that hangs overhead (a washing line, an awning). DEFECT when the figure "
                "is cut by it wrongly, stands in front of it although it is under it, or is not where a person could "
                "simply walk through. OK when it stands plausibly below or behind it.",
}


def assemble_of(loc):
    """The assemble script of a location: its paths and constants."""
    return __import__(f"{loc}_assemble")


def stamp(loc):
    """A build's identity: sizes and times of the files the game reads its space from."""
    data = GAME / "locations" / loc
    h = hashlib.sha1()
    for p in (data / "assets/depth.f32", data / "assets/walk.glb", data / "data/scene.json"):
        s = p.stat()
        h.update(f"{p.name}:{s.st_size}:{s.st_mtime_ns};".encode())
    return h.hexdigest()[:16]


def _load(loc):
    b = assemble_of(loc)
    ex = json.loads((b.SRC / "export.json").read_text())
    scene = json.loads((b.OUT / "data/scene.json").read_text())
    w, h = ex["resolution"]
    frame = painted_masks.Frame(ex["camera"], w, h, ex["water_z"])
    dm = scene["depth"]
    depth = np.fromfile(GAME / dm["file"], "<f4").reshape(dm["height"], dm["width"])[::dm["height"] // h, ::dm["width"] // w]
    intended = np.load(b.SRC / "walk_free.npy")
    free = occlusion_audit._walk_cells(scene)[:intended.shape[0], :intended.shape[1]]
    return dict(b=b, frame=frame, depth=depth, height=frame.height(depth), seg=np.load(b.SRC / "segments.npy"),
                water=np.load(b.SRC / "water.npy") > 0, intended=intended, free=free, scene=scene,
                scale=float(scene.get("figure_scale", 1.0)), w=w, h=h)


def _cells(c):
    """Every cell's ground point (Blender x, y) and its pixel; `inside` marks pixels in the picture."""
    b = c["b"]
    jj, ii = np.mgrid[0:c["free"].shape[0], 0:c["free"].shape[1]]
    x, y = b.WALK_ORIGIN[0] + (ii + 0.5) * b.WALK_CELL, b.WALK_ORIGIN[1] + (jj + 0.5) * b.WALK_CELL
    px, py = c["frame"].pixel_of_ground(x, y)
    px, py = np.round(px).astype(int), np.round(py).astype(int)
    inside = (px >= 0) & (px < c["w"]) & (py >= 0) & (py < c["h"])
    return x, y, np.clip(px, 0, c["w"] - 1), np.clip(py, 0, c["h"] - 1), inside


def _figure(c, px, py):
    """(pixels the picture hides of a figure with its feet at px, py; its slices), or None outside the picture."""
    r = painted_masks.inside_px(c["frame"], c["depth"], px, py, c["scale"])
    return None if r is None else (r[1], r[2])


def _spread(points, n):
    """n of the points, far from each other (farthest-point sampling); returns indices."""
    if len(points) <= n:
        return list(range(len(points)))
    pts = np.array(points, float)
    pick = [0]
    d = np.linalg.norm(pts - pts[0], axis=1)
    while len(pick) < n:
        k = int(d.argmax())
        pick.append(k)
        d = np.minimum(d, np.linalg.norm(pts - pts[k], axis=1))
    return pick


def plan(loc):
    c = _load(loc)
    x, y, px, py, inside = _cells(c)
    free, seg, height = c["free"] & inside, c["seg"], c["height"]
    seg_at, h_at = seg[py, px], height[py, px]
    probes = []

    def add(kind, j, i, note, **more):
        probes.append(dict(id=f"{kind}_{len([p for p in probes if p['kind'] == kind]) + 1:02d}", kind=kind, hour=HOUR[kind],
                           pos=[round(float(x[j, i]), 2), 0.0, round(float(-y[j, i]), 2)], px=[int(px[j, i]), int(py[j, i])], note=note, **more))

    # on_thing: walkable, the object map says a thing, the depth says ground
    on = free & (seg_at != 0) & (h_at < GROUND_M)
    ids, counts = np.unique(seg_at[on], return_counts=True)
    order = np.argsort(-counts)
    on_things = [(int(ids[k]), int(counts[k])) for k in order if counts[k] >= ON_THING_CELLS]
    for sid, n in on_things[:MAX["on_thing"]]:
        jj, ii = np.nonzero(on & (seg_at == sid))
        k = int(np.argmin((jj - jj.mean()) ** 2 + (ii - ii.mean()) ** 2))
        add("on_thing", jj[k], ii[k], f"{n} walkable cells lie on painted object {sid}", cells=n)

    # blocked: meant to be walkable, bare in the object map, away from every thing, not walkable
    thing_cell = inside & (seg_at != 0)
    bare = inside & (seg_at == 0) & ~c["water"][py, px] & ~binary_dilation(thing_cell, iterations=2)
    lab, n_lab = label(c["intended"] & bare & ~c["free"])
    sizes = np.bincount(lab.ravel())
    blocked = [(int(k), int(sizes[k])) for k in np.argsort(-sizes) if k != 0 and sizes[k] >= BLOCKED_CELLS]
    for k, n in blocked[:MAX["blocked"]]:
        jj, ii = np.nonzero(lab == k)
        m = int(np.argmin((jj - jj.mean()) ** 2 + (ii - ii.mean()) ** 2))
        add("blocked", jj[m], ii[m], f"{n} cells ({n * c['b'].WALK_CELL ** 2:.1f} m2) of bare ground are not walkable", cells=n)

    # outline: the figure about 40 % hidden by one large thing
    area = np.bincount(seg.ravel())
    big = [int(s) for s in np.argsort(-area) if s != 0 and area[s] >= OUTLINE_PX]
    big = [s for s in big[:60] if np.median(height[seg == s]) >= OUTLINE_M][:MAX["outline"]]
    fj, fi = np.nonzero(free)
    for sid in big:
        ys, xs = np.nonzero(seg == sid)
        near = (px[fj, fi] > xs.min() - 40) & (px[fj, fi] < xs.max() + 40) & (py[fj, fi] > ys.min()) & (py[fj, fi] < ys.max() + 160)
        best = None
        for j, i in list(zip(fj[near], fi[near]))[::3]:
            r = _figure(c, int(px[j, i]), int(py[j, i]))
            if r is None:
                continue
            frac = float((r[0] & (seg[r[1]] == sid)).mean())
            if 0.2 <= frac <= 0.7 and (best is None or abs(frac - 0.4) < abs(best[0] - 0.4)):
                best = (frac, j, i)
        if best:
            add("outline", best[1], best[2], f"{best[0] * 100:.0f} % of the figure is behind painted object {sid}")

    # shadow: fully shown, with a tall surface right behind the figure
    cand = []
    for j, i in list(zip(fj, fi))[::7]:
        r = _figure(c, int(px[j, i]), int(py[j, i]))
        if r is not None and r[0].mean() < 0.02 and ((height[r[1]] > 1.2) & ~r[0]).mean() > 0.25:
            cand.append((j, i))
    for k in _spread([(x[j, i], y[j, i]) for j, i in cand], MAX["shadow"]) if cand else []:
        add("shadow", cand[k][0], cand[k][1], "a wall stands right behind the figure")

    # lamp: the nearest walkable cell 1.5 m or more from each lamp
    for lamp in c["scene"].get("lights", [])[:MAX["lamp"]]:
        lx, ly = lamp["position"][0], -lamp["position"][2]
        d = np.hypot(x - lx, y - ly)
        d[~free | (d < 1.5)] = np.inf
        if np.isfinite(d.min()) and d.min() < 5.0:
            j, i = np.unravel_index(int(d.argmin()), d.shape)
            add("lamp", j, i, f"{d[j, i]:.1f} m from the lamp {lamp.get('group', lamp['name'])}")

    # overhead: under the middle of every rope the assemble script lists
    up_px = c["frame"].up[2] * c["frame"].ppm
    for rope in getattr(c["b"], "HANGING", [])[:MAX["overhead"]]:
        (x0, y0), (x1, y1) = rope["rope"]
        gx, gy = (x0 + x1) / 2, (y0 + y1) / 2 + rope["height_m"] * up_px
        d = np.hypot(px - gx, py - gy).astype(float)
        d[~inside] = np.inf
        j, i = np.unravel_index(int(d.argmin()), d.shape)
        add("overhead", j, i, f"under the rope at px {rope['rope']}; walkable: {bool(free[j, i])}", walkable=bool(free[j, i]))

    doc = dict(build=stamp(loc), location=loc,
               truth=dict(on_thing_objects=len(on_things), on_thing_cells=int(sum(n for _, n in on_things)),
                          blocked_patches=len(blocked), blocked_cells=int(sum(n for _, n in blocked))),
               probes=probes, shots=False, review=None)
    _write(loc, doc)
    kinds = {k: sum(p["kind"] == k for p in probes) for k in MAX}
    print(f"qa {loc}: {len(on_things)} painted things under walkable cells ({doc['truth']['on_thing_cells']} cells), "
          f"{len(blocked)} bare patches not walkable ({doc['truth']['blocked_cells']} cells); probes: {kinds}")
    return doc


def _qa_path(loc):
    return GAME / "locations" / loc / "data" / "qa.json"


def _write(loc, doc):
    doc["open"] = open_findings(doc)
    _qa_path(loc).write_text(json.dumps(doc, indent=1))


def _read(loc):
    doc = json.loads(_qa_path(loc).read_text())
    if doc["build"] != stamp(loc):
        raise SystemExit(f"qa {loc}: qa.json belongs to another build; run the plan step first")
    return doc


def open_findings(doc):
    """Probe ids that count against the build: reviewed defects, and unreviewed truth-check probes."""
    verdicts = (doc.get("review") or {}).get("verdicts", {})
    out = []
    for p in doc["probes"]:
        v = verdicts.get(p["id"], {}).get("verdict")
        if v == "defect" or (v is None and p["kind"] in ("on_thing", "blocked")):
            out.append(p["id"])
    return out


def shots(loc):
    doc = _read(loc)
    out = ROOT / "renders" / loc / "qa"
    raw = GAME / "shots" / "qa"
    for d in (out, raw):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    job = out / "probes.json"
    job.write_text(json.dumps(sorted(doc["probes"], key=lambda p: p["hour"])))
    cmd = [sys.executable, str(ROOT / "scripts/gpu.py"), "run", "--name", f"{loc}/qa-shots", "--",
           GODOT, "--path", str(GAME), "--audio-driver", "Dummy", "--", f"--start={loc}", "--no-intro", "--raw", f"--qa-shots={job}"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1800)
    missing = [p["id"] for p in doc["probes"] if not (raw / f"{p['id']}.jpg").exists()]
    if missing:
        print((r.stdout + r.stderr)[-1500:])
        raise SystemExit(f"qa {loc}: {len(missing)} of {len(doc['probes'])} frames are missing (the game needs a window: run outside the sandbox)")
    at = json.loads((raw / "at.json").read_text())       # where the figure is in each frame, as shares of its size
    sheets = []
    for kind in MAX:
        ps = [p for p in doc["probes"] if p["kind"] == kind]
        for n in range(0, len(ps), 4):
            sheet = Image.new("RGB", (TILE * 2, TILE * 2), (20, 20, 20))
            for k, p in enumerate(ps[n:n + 4]):
                im = Image.open(raw / f"{p['id']}.jpg").convert("RGB")
                cx = min(max(int(at[p["id"]][0] * im.width), TILE // 2), im.width - TILE // 2)      # the view stops at the picture's edges
                cy = min(max(int(at[p["id"]][1] * im.height), TILE // 2), im.height - TILE // 2)
                tile = im.crop((cx - TILE // 2, cy - TILE // 2, cx + TILE // 2, cy + TILE // 2))
                d = ImageDraw.Draw(tile)
                d.rectangle((0, 0, 190, 30), fill=(0, 0, 0))
                d.text((8, 8), p["id"], fill=(255, 255, 255))
                sheet.paste(tile, ((k % 2) * TILE, (k // 2) * TILE))
            name = f"{kind}_{n // 4 + 1:02d}.jpg"
            sheet.save(out / name, quality=90)
            sheets.append(dict(file=name, kind=kind, probes=[p["id"] for p in ps[n:n + 4]]))
    shutil.rmtree(raw)
    doc["shots"] = True
    doc["sheets"] = sheets
    _write(loc, doc)
    print(f"qa {loc}: {len(doc['probes'])} frames on {len(sheets)} sheets in {out}")
    return doc


def review(loc):
    doc = _read(loc)
    if not doc.get("shots"):
        raise SystemExit(f"qa {loc}: no sheets; run the shots step first")
    out = ROOT / "renders" / loc / "qa"
    lines = [
        "You are the QA reviewer of a point-and-click game with a painted background and a live 3D figure "
        "(the player character) drawn into it. You did not build the scene. Judge only what you see.",
        "Each sheet in this folder is a 2 x 2 grid of screenshots. Every tile has a label in its top-left corner "
        "and shows the figure near the centre of the tile (it may be partly or fully hidden behind a thing). Read every sheet listed below with the Read tool, at full size.",
        "For every tile decide: ok, defect or unsure, by the rule of its kind. Be strict: a player notices a figure "
        "that walks over a cart at once. Say unsure only when the tile does not show enough.",
        "", "Rules by kind:"]
    lines += [f"- {k}: {CHECKLIST[k]}" for k in MAX if any(s["kind"] == k for s in doc["sheets"])]
    lines += ["", "Sheets:"] + [f"- {s['file']} ({s['kind']}): tiles {', '.join(s['probes'])}" for s in doc["sheets"]]
    lines += ["", 'Answer with one JSON object and nothing else: {"<tile label>": {"verdict": "ok|defect|unsure", '
              '"note": "<what you see, under 20 words>"}, ...} with an entry for every tile.']
    if shutil.which("claude") is None:
        raise SystemExit(f"qa {loc}: no `claude` command for the review. Give the sheets in {out} and the checklist in "
                         "scripts/painted_qa.py to a fresh reviewer agent and record its verdicts in qa.json.")
    r = subprocess.run(["claude", "-p", "\n".join(lines), "--model", REVIEW_MODEL, "--allowedTools", "Read"],
                       cwd=out, capture_output=True, text=True, timeout=1800)
    m = re.search(r"\{.*\}", r.stdout, re.S)
    if r.returncode != 0 or not m:
        print((r.stdout + r.stderr)[-1500:])
        raise SystemExit(f"qa {loc}: the reviewer gave no verdicts")
    verdicts = json.loads(m.group(0))
    missing = [p["id"] for p in doc["probes"] if p["id"] not in verdicts]
    if missing:
        raise SystemExit(f"qa {loc}: the reviewer left out {len(missing)} probes: {missing[:8]}")
    doc["review"] = dict(reviewer=f"claude -p --model {REVIEW_MODEL}", verdicts=verdicts)
    _write(loc, doc)
    report(loc)
    return doc


def report(loc):
    doc = _read(loc)
    verdicts = (doc.get("review") or {}).get("verdicts", {})
    for kind in MAX:
        ps = [p for p in doc["probes"] if p["kind"] == kind]
        if ps:
            n = {v: sum(verdicts.get(p["id"], {}).get("verdict") == v for p in ps) for v in ("ok", "defect", "unsure")}
            print(f"  {kind:9s} {len(ps):2d} probes: {n['ok']} ok, {n['defect']} defect, {n['unsure']} unsure")
    for p in doc["probes"]:
        v = verdicts.get(p["id"])
        if v and v["verdict"] != "ok":
            print(f"  {v['verdict'].upper():6s} {p['id']} at ({p['pos'][0]}, {p['pos'][2]}), px {p['px']}: {v['note']}")
    print(f"qa {loc}: {len(doc['open'])} open findings")


def accept(loc, reason):
    doc = _read(loc)
    (_qa_path(loc).parent / "qa_accepted.json").write_text(json.dumps(dict(build=doc["build"], reason=reason, findings=doc["open"]), indent=1))
    print(f"qa {loc}: {len(doc['open'])} open findings accepted for build {doc['build']}: {reason}")


def run(loc, steps=("plan", "shots", "review")):
    for s in steps:
        {"plan": plan, "shots": shots, "review": review}[s](loc)
    return len(_read(loc)["open"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--location", default="harbour")
    ap.add_argument("steps", nargs="*", default=["plan", "shots", "review"])
    a = ap.parse_args()
    if a.steps[0] == "accept":
        if len(a.steps) != 2:
            raise SystemExit('accept needs a reason: accept "<reason>"')
        return accept(a.location, a.steps[1])
    if a.steps == ["report"]:
        return report(a.location)
    return 1 if run(a.location, a.steps) else 0


if __name__ == "__main__":
    sys.exit(main())
