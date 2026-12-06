"""Where would the picture hide the figure wrongly? A check without the game.

    .venv/bin/python scripts/occlusion_audit.py [--step 0.75] [--sheet renders/harbour/occlusion.jpg]

The game hides a figure's pixel when the picture's depth there is nearer than the figure. This script
does the same test for a figure standing on every walkable point of a grid, and counts the pixels that
cannot be right:

  inside   the figure is hidden by a surface less than painted_masks.INSIDE_M in front of it: it stands in the thing
           (the walk map lets it into a stair, a crate, a wall's foot)
  speck    a patch of fewer than painted_masks.SPECK_PX pixels inside the figure that is hidden while all around it
           shows, or shows while all around it is hidden: stray pixels over or through the figure

A thing is every pixel whose depth stands more than the ground's tolerance above the ground. Whether the
depth's outlines follow the painting is the assemble step's own check (painted_depth.edge_check).
It prints the totals and the worst places, and draws a sheet: the picture with every stand point
coloured by its count, and close-ups of the worst places with the figure drawn in as the game would.
The exit code is 1 when more than MAX_BAD_POINTS stand points have more than POINT_PX wrong pixels.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion

sys.path.insert(0, str(Path(__file__).resolve().parent))
import painted_masks  # noqa: E402
import harbour_assemble as build  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BODY_H, BODY_W = 1.75, 0.5        # metres at figure scale 1
BIAS = 0.05                       # metres the picture must be nearer to hide
POINT_PX, MAX_BAD_POINTS = 60, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=float, default=0.75)
    ap.add_argument("--sheet", default=str(ROOT / "renders/harbour/occlusion.jpg"))
    ap.add_argument("--worst", type=int, default=8)
    args = ap.parse_args()
    ex = json.loads((build.SRC / "export.json").read_text())
    scene = json.loads((build.OUT / "data/scene.json").read_text())
    w, h = ex["resolution"]
    frame = painted_masks.Frame(ex["camera"], w, h, ex["water_z"])
    dm = scene["depth"]
    depth = np.fromfile(build.GAME / dm["file"], "<f4").reshape(dm["height"], dm["width"])[::dm["height"] // h, ::dm["width"] // w]
    things = frame.height(depth) > 0.25
    scale = float(scene.get("figure_scale", 1.0))
    body_h, body_w = BODY_H * scale, BODY_W * scale
    up_px = frame.up[2] * frame.ppm          # screen rows per metre of height
    hw = int(round(body_w * frame.ppm / 2))
    rows = int(round(body_h * up_px))
    free = binary_erosion(_walk_cells(scene))      # the game keeps the figure 0.3 m from the walk map's edge; one cell is 0.25 m
    origin, cell = build.WALK_ORIGIN, build.WALK_CELL
    stride = max(1, round(args.step / cell))
    results = []
    for j in range(0, free.shape[0], stride):
        for i in range(0, free.shape[1], stride):
            if not free[j, i]:
                continue
            x, y = origin[0] + (i + 0.5) * cell, origin[1] + (j + 0.5) * cell
            px, py = frame.pixel_of_ground(np.array(x), np.array(y))
            n = painted_masks.wrong_px(frame, depth, things, int(px), int(py), scale, BIAS)
            if n is None:
                continue
            px, py = int(px), int(py)
            results.append((sum(n), n, (px, py), (x, y)))
    results.sort(reverse=True)
    tot = np.array([r[1] for r in results]).sum(0)
    area = len(results) * (rows + 1) * (2 * hw + 1)
    bad = [r for r in results if r[0] > POINT_PX]
    print(f"{len(results)} stand points, figure {2 * hw + 1} x {rows + 1} px; wrong pixels: inside {tot[0]}, speck {tot[1]} "
          f"({tot.sum() / area * 100:.3f} % of all figure pixels); {len(bad)} points with more than {POINT_PX} wrong pixels")
    for s, n, (px, py), (x, y) in results[:args.worst]:
        if s:
            print(f"  px ({px}, {py})  ground point ({x:.1f}, {y:.1f}): inside {n[0]}, speck {n[1]}")
    _sheet(args, results, depth, frame, rows, hw, up_px)
    return 1 if len(bad) > MAX_BAD_POINTS else 0


def _walk_cells(scene):
    """The assembled walk mesh back as cells (the quads of walk.glb)."""
    import struct
    data = (build.GAME / scene["walk"]["mesh"]).read_bytes()
    jlen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jlen])
    blob = data[20 + jlen + 8:]
    origin, cell = build.WALK_ORIGIN, build.WALK_CELL
    free = np.zeros((4000, 4000), bool)
    for prim in doc["meshes"][0]["primitives"]:
        acc = doc["accessors"][prim["attributes"]["POSITION"]]
        view = doc["bufferViews"][acc["bufferView"]]
        v = np.frombuffer(blob, "<f4", acc["count"] * 3, view["byteOffset"]).reshape(-1, 4, 3)
        for q in v:
            i0, i1 = round((q[:, 0].min() - origin[0]) / cell), round((q[:, 0].max() - origin[0]) / cell)
            j = round((-q[:, 2].max() - origin[1]) / cell)
            free[j, i0:i1] = True
    return free


def _sheet(args, results, depth, frame, rows, hw, up_px):
    pic = np.asarray(Image.open(build.BASE).convert("RGB"), np.float32)
    over = pic * 0.6
    for s, n, (px, py), _ in results:
        c = (0, 255, 0) if s == 0 else (255, 220, 0) if s <= POINT_PX else (255, 0, 0)
        over[py - 5:py + 5, px - 5:px + 5] = c
    tiles = []
    for s, n, (px, py), _ in results[:args.worst]:
        x0, y0 = max(0, min(px - 160, pic.shape[1] - 320)), max(0, min(py - 250, pic.shape[0] - 320))
        crop = pic[y0:y0 + 320, x0:x0 + 320].copy()
        for yy in range(py - rows, py + 1):
            z = (py - yy) / up_px
            d = frame.ground[py, px] - z * frame.back[2]
            xs = np.arange(px - hw, px + hw + 1)
            show = ~(depth[yy, xs] < d - BIAS)
            crop[yy - y0, xs[show] - x0] = (40, 200, 255)
        tiles.append(crop)
    grid = np.vstack([np.hstack(tiles[k:k + 4]) for k in range(0, len(tiles) - len(tiles) % 4, 4)]) if len(tiles) >= 4 else None
    small = np.asarray(Image.fromarray(over.astype(np.uint8)).resize((1280, 1440)))
    out = Image.new("RGB", (1280 + (1280 if grid is not None else 0), 1440))
    out.paste(Image.fromarray(small), (0, 0))
    if grid is not None:
        out.paste(Image.fromarray(grid.astype(np.uint8)), (1280, 0))
    Path(args.sheet).parent.mkdir(parents=True, exist_ok=True)
    out.save(args.sheet, quality=88)


if __name__ == "__main__":
    sys.exit(main())
