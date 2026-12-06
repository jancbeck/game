#!/usr/bin/env python3
"""Paint one object of a location's frame on its own and paste it into a painting through the
render's mask of that object.

    .venv/bin/python scripts/paint_object.py cut   <hotspot> <work_dir> --painting <painted.png>
    .venv/bin/python scripts/paint_object.py paste <hotspot> <work_dir> --painting <painted.png> --out <result.png>

A repainted frame moves and reshapes objects a little, while the game hides figures behind the
render's depth. Where a figure can walk behind an object, the painted outline has to be the
render's outline. The render's id mask (assets/masks/ids.png, one number per hotspot object) is
that outline.

cut    writes <work_dir>/<hotspot>_cut.png: the object from reference_post.png, enlarged on plain
       grey, and <hotspot>_style.png: the painting around it, as the style reference. Send both to
       the image model and save its answer, with a transparent background, as
       <work_dir>/<hotspot>_painted.png.
paste  fits the painted object's outline to the mask (scale and offset per axis), fills what the
       mask still lacks from the nearest painted pixel, matches its colour to the painting, and
       writes the painting with the object replaced inside the mask. Nothing outside the mask
       changes.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
CANVAS = 1024          # side of the square sent to the image model
MARGIN = 0.14          # free border around the object, as a share of the canvas
GREY = (128, 128, 128)


def load(location):
    config = json.loads((GAME / "config.json").read_text())
    gdir = GAME if location in (None, config["start"]) else GAME / "locations" / location
    scene = json.loads((gdir / "data" / "scene.json").read_text())
    hotspots = json.loads((gdir / "data" / "hotspots.json").read_text())
    ids = np.asarray(Image.open(GAME / scene["masks"]["ids"]))
    reference = Image.open(GAME / scene["layers"]["reference_post"]).convert("RGB")
    return hotspots, ids, reference


def mask_of(hotspots, ids, hotspot):
    number = [h["id"] for h in hotspots].index(hotspot) + 1
    m = ids == number
    if not m.any():
        sys.exit(f"{hotspot} has no pixels in the id mask")
    return m


def bbox(m):
    ys, xs = np.nonzero(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def placement(m):
    """Frame box (x0, y0, x1, y1) of the mask and its scale and offset on the canvas."""
    x0, y0, x1, y1 = bbox(m)
    scale = CANVAS * (1.0 - 2.0 * MARGIN) / max(x1 - x0, y1 - y0)
    ox = (CANVAS - (x1 - x0) * scale) / 2.0
    oy = (CANVAS - (y1 - y0) * scale) / 2.0
    return (x0, y0, x1, y1), scale, ox, oy


def cut(args):
    hotspots, ids, reference = load(args.location)
    m = mask_of(hotspots, ids, args.hotspot)
    (x0, y0, x1, y1), scale, ox, oy = placement(m)
    size = (round((x1 - x0) * scale), round((y1 - y0) * scale))
    obj = reference.crop((x0, y0, x1, y1)).resize(size, Image.LANCZOS)
    alpha = Image.fromarray((m[y0:y1, x0:x1] * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    canvas = Image.new("RGB", (CANVAS, CANVAS), GREY)
    canvas.paste(obj, (round(ox), round(oy)), alpha)
    args.work.mkdir(parents=True, exist_ok=True)
    canvas.save(args.work / f"{args.hotspot}_cut.png")
    # the painting around the object, three times its size, as the style reference
    painting = Image.open(args.painting).convert("RGB").resize(reference.size, Image.LANCZOS)
    cx, cy, half = (x0 + x1) / 2, (y0 + y1) / 2, 1.5 * max(x1 - x0, y1 - y0)
    box = (int(max(cx - half, 0)), int(max(cy - half, 0)), int(min(cx + half, reference.width)), int(min(cy + half, reference.height)))
    painting.crop(box).save(args.work / f"{args.hotspot}_style.png")
    print(f"{args.hotspot}: mask {x1 - x0} x {y1 - y0} px at ({x0}, {y0}), enlarged {scale:.2f}x")


def paste(args):
    hotspots, ids, reference = load(args.location)
    m = mask_of(hotspots, ids, args.hotspot)
    (x0, y0, x1, y1), _, _, _ = placement(m)
    w, h = x1 - x0, y1 - y0
    painted = Image.open(args.work / f"{args.hotspot}_painted.png").convert("RGBA")
    a = np.asarray(painted)[:, :, 3] > 127
    if a.all() or not a.any():
        sys.exit("the painted object has no transparent background")
    px0, py0, px1, py1 = bbox(a)
    # the painted outline's box onto the mask's box
    fitted = np.asarray(painted.crop((px0, py0, px1, py1)).resize((w, h), Image.LANCZOS), float)
    rgb, alpha = fitted[:, :, :3] / 255.0, fitted[:, :, 3] > 127
    local = m[y0:y1, x0:x1]
    covered = (alpha & local).sum() / local.sum()
    spill = (alpha & ~local).sum() / local.sum()
    # what the mask lacks takes the nearest painted pixel
    _, (iy, ix) = distance_transform_edt(~alpha, return_indices=True)
    rgb = rgb[iy, ix]

    plate = np.asarray(Image.open(args.painting).convert("RGB").resize(reference.size, Image.LANCZOS), float) / 255.0
    region = plate[y0:y1, x0:x1]
    # colour: mean and spread of the painting inside the mask, per channel
    src, dst = rgb[local], region[local]
    rgb = np.clip((rgb - src.mean(0)) / (src.std(0) + 1e-6) * dst.std(0) + dst.mean(0), 0.0, 1.0) * args.match + rgb * (1.0 - args.match)

    out = plate.copy()
    out[y0:y1, x0:x1][local] = rgb[local]
    Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8)).save(args.out)
    # how much of the old painted object is left around the mask is not known here; the ring is
    # written out so it can be looked at
    ring = binary_dilation(m, iterations=24) & ~m
    ys, xs = np.nonzero(ring)
    pad = 40
    view = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, reference.width), min(ys.max() + pad, reference.height))
    edge = gaussian_filter(m.astype(float), 1.0)
    edge = (np.abs(edge - 0.5) < 0.25)[:, :, None]
    check = np.where(edge, np.array([1.0, 1.0, 0.0]), out)
    Image.fromarray((check * 255).astype(np.uint8)).crop(view).save(args.out.with_name(args.out.stem + f"_{args.hotspot}_check.png"))
    print(f"{args.hotspot}: painted outline covers {covered:.0%} of the mask after the fit, {spill:.0%} lay outside it")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=("cut", "paste"))
    ap.add_argument("hotspot")
    ap.add_argument("work", type=Path)
    ap.add_argument("--painting", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--location", default=None)
    ap.add_argument("--match", type=float, default=0.6, help="paste: how far the object's colour moves to the painting's, 0..1")
    args = ap.parse_args()
    if args.step == "cut":
        cut(args)
    else:
        if not args.out:
            ap.error("paste needs --out")
        paste(args)


if __name__ == "__main__":
    main()
