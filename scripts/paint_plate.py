#!/usr/bin/env python3
"""A painted plate for the game: a repainted picture of a location's frame as scene-linear light.

    .venv/bin/python scripts/paint_plate.py <painted.png> <name> [--location courtyard]

The game draws the frame in scene-linear light and applies the post and the view transform
afterwards (game/shaders/view_transform.gdshader). A repainted `reference_post.png` is a display
picture, so this script runs that chain backwards per pixel: the inverse of the baked view LUT
(nearest neighbours in a densely sampled copy of it), then vignette, colour balance and saturation
undone analytically. Bloom is left alone: the painting already holds the glow of the render.

Writes, under the location's game folder:
  assets/plates/<name>.rgbh    half-float RGB, frame size, top row first
  assets/plates/<name>.json    size, source, and the round-trip error in display codes
and next to the painting:
  <painted>_align.png          the painting's edges (red) over the render's edges (cyan)
It prints how far the painting's edges sit from the render's, per cell of a 4 x 3 grid.

Play it with `Godot --path game -- --plate=<name>`.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter, sobel
from scipy.spatial import cKDTree
from scipy.special import erf

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
DENSE = 129            # samples per axis of the LUT copy that is searched
VIGNETTE_AXES = (0.95, 0.9)
VIGNETTE_SIGMA = 100.0


def game_dir(location, start):
    return GAME if location == start else GAME / "locations" / location


def load_lut(layers, luts):
    look = layers.get("look")
    slug = lambda s: "none" if s in (None, "None") else str(s).lower().replace("agx - ", "").replace(" ", "_")
    name = f"{slug(layers.get('view_transform', 'AgX'))}__{slug(look)}"
    meta = json.loads((luts / f"{name}.json").read_text())
    n = meta["size"]
    lut = np.fromfile(luts / f"{name}.f32", np.float32).reshape(n, n, n, 3)   # [b][g][r]
    return lut, meta


def forward_lut(lut, meta, c):
    """Display values of scene-linear RGB (N x 3), as the shader samples the LUT."""
    n = meta["size"]
    s = (np.log2(np.maximum(c, 1e-12) / meta["mid_grey"]) - meta["log_min"]) / (meta["log_max"] - meta["log_min"])
    s = np.clip(s, 0.0, 1.0)
    axis = np.linspace(0.0, 1.0, n)
    f = RegularGridInterpolator((axis, axis, axis), lut)
    return f(s[:, ::-1])


def inverse_lut(lut, meta, display):
    """Scene-linear RGB whose display value is nearest to each row of `display` (N x 3, 0..1)."""
    n = meta["size"]
    axis = np.linspace(0.0, 1.0, n)
    fine = np.linspace(0.0, 1.0, DENSE)
    b, g, r = np.meshgrid(fine, fine, fine, indexing="ij")
    s = np.stack([r.ravel(), g.ravel(), b.ravel()], 1)
    out = RegularGridInterpolator((axis, axis, axis), lut)(s[:, ::-1])
    tree = cKDTree(out)
    dist, idx = tree.query(display, k=4, workers=-1)
    w = 1.0 / np.maximum(dist, 1e-6) ** 2
    w /= w.sum(1, keepdims=True)
    s_hit = (s[idx] * w[:, :, None]).sum(1)
    stops = meta["log_min"] + s_hit * (meta["log_max"] - meta["log_min"])
    return meta["mid_grey"] * np.exp2(stops)


def vignette_mask(w, h):
    y, x = np.mgrid[0:h, 0:w]
    px = (x + 0.5) - w / 2.0
    py = (y + 0.5) - h / 2.0
    a, b = VIGNETTE_AXES[0] * w * 0.5, VIGNETTE_AXES[1] * w * 0.5
    f = (px / a) ** 2 + (py / b) ** 2 - 1.0
    g = np.hypot(2.0 * px / a ** 2, 2.0 * py / b ** 2)
    d = -f / np.maximum(g, 1e-6)
    return 0.5 * (1.0 + erf(d / (VIGNETTE_SIGMA * np.sqrt(2.0))))


def post_params(layers):
    p = layers.get("post", {})
    grade = p.get("grade", {})
    return {
        "gain_e": 2.0 ** float(layers.get("exposure_applied_ev", 0.0)),
        "saturation": float(p.get("saturation", 1.0)),
        "lift": np.array(grade.get("lift", [1, 1, 1]), float),
        "gamma": np.array(grade.get("gamma", [1, 1, 1]), float),
        "gain": np.array(grade.get("gain", [1, 1, 1]), float),
        "vignette": float(p.get("vignette", 0.0)),
    }


def post_forward(c, vig, p):
    """The shader's post without bloom: scene-linear in, scene-linear out (H x W x 3)."""
    u = c / p["gain_e"]
    v = u.max(2, keepdims=True)
    u = v - p["saturation"] * (v - u)
    u = np.maximum(((u - 1.0) * (2.0 - p["lift"]) + 1.0) * p["gain"], 0.0) ** (1.0 / p["gamma"])
    return u * vig[:, :, None] * p["gain_e"]


def post_inverse(c, vig, p):
    u = c / p["gain_e"] / vig[:, :, None]
    u = (u ** p["gamma"] / p["gain"] - 1.0) / (2.0 - p["lift"]) + 1.0
    u = np.maximum(u, 0.0)
    v = u.max(2, keepdims=True)
    u = np.maximum(v - (v - u) / p["saturation"], 0.0)
    return u * p["gain_e"]


def edges(rgb):
    lum = gaussian_filter(rgb.mean(2), 1.5)
    return np.hypot(sobel(lum, 0), sobel(lum, 1))


def shift_of(a, b):
    """Translation of b against a in pixels (dy, dx), by phase correlation."""
    fa, fb = np.fft.rfft2(a - a.mean()), np.fft.rfft2(b - b.mean())
    cross = fa * np.conj(fb)
    corr = np.fft.irfft2(cross / np.maximum(np.abs(cross), 1e-9), a.shape)
    dy, dx = np.unravel_index(np.argmax(corr), corr.shape)
    h, w = a.shape
    return (dy - h if dy > h // 2 else dy), (dx - w if dx > w // 2 else dx)


def alignment(painted, reference, out_png):
    ep, er = edges(painted), edges(reference)
    h, w = ep.shape
    rows = []
    for j in range(3):
        row = []
        for i in range(4):
            sl = (slice(j * h // 3, (j + 1) * h // 3), slice(i * w // 4, (i + 1) * w // 4))
            dy, dx = shift_of(er[sl], ep[sl])
            row.append((int(dx), int(dy)))
        rows.append(row)
    norm = lambda e: np.clip(e / np.percentile(e, 99.5), 0.0, 1.0)
    img = np.zeros((h, w, 3))
    img[:, :, 0] = norm(ep)
    img[:, :, 1] = img[:, :, 2] = norm(er)
    Image.fromarray((img * 255).astype(np.uint8)).save(out_png)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("painted", type=Path)
    ap.add_argument("name")
    ap.add_argument("--location", default=None)
    args = ap.parse_args()

    config = json.loads((GAME / "config.json").read_text())
    location = args.location or config["start"]
    gdir = game_dir(location, config["start"])
    scene = json.loads((gdir / "data" / "scene.json").read_text())
    layers = scene["layers"]
    reference = np.asarray(Image.open(GAME / layers["reference_post"]).convert("RGB"), float) / 255.0
    h, w, _ = reference.shape

    src = Image.open(args.painted).convert("RGB")
    if src.size != (w, h):
        print(f"resizing the painting from {src.size} to {(w, h)}")
        src = src.resize((w, h), Image.LANCZOS)
    painted8 = np.asarray(src)
    painted = painted8 / 255.0

    grid = alignment(painted, reference, args.painted.with_name(args.painted.stem + "_align.png"))
    worst = max(max(abs(dx), abs(dy)) for row in grid for dx, dy in row)
    print("edge offset of the painting against the render, px (dx, dy) per cell:")
    for row in grid:
        print("  " + "  ".join(f"({dx:+4d},{dy:+4d})" for dx, dy in row))

    lut, meta = load_lut(layers, GAME / config.get("luts", "luts"))
    colours, inverse = np.unique(painted8.reshape(-1, 3), axis=0, return_inverse=True)
    print(f"inverting the view transform for {len(colours)} colours")
    linear = inverse_lut(lut, meta, colours / 255.0)[inverse.ravel()].reshape(h, w, 3)
    p = post_params(layers)
    vig = 1.0 - p["vignette"] + p["vignette"] * vignette_mask(w, h)
    plate = post_inverse(linear, vig, p)

    back = forward_lut(lut, meta, post_forward(plate, vig, p).reshape(-1, 3)).reshape(h, w, 3)
    err = np.abs(back - painted) * 255.0
    print(f"round trip: mean {err.mean():.2f}, 99th percentile {np.percentile(err, 99):.1f} display codes")

    out = gdir / "assets" / "plates"
    out.mkdir(parents=True, exist_ok=True)
    plate.astype(np.float16).tofile(out / f"{args.name}.rgbh")
    (out / f"{args.name}.json").write_text(json.dumps({
        "_doc": "A painted plate (scripts/paint_plate.py): the frame repainted, as scene-linear light with every light group at intensity 1.",
        "file": f"{args.name}.rgbh", "format": "half-float RGB, top row first", "width": w, "height": h,
        "source": str(args.painted.resolve().relative_to(ROOT)) if args.painted.resolve().is_relative_to(ROOT) else args.painted.name,
        "round_trip_mean_codes": round(float(err.mean()), 2),
        "edge_offset_px_worst_cell": worst,
    }, indent=1))
    print(f"wrote {out / (args.name + '.rgbh')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
