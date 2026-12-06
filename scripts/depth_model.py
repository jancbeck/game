# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["torch", "transformers", "pillow", "numpy"]
# ///
"""Relative depth of a painting from a monocular depth model, in overlapping tiles.

    uv run scripts/depth_model.py <painting.png> <out_dir> [--model depth-anything/Depth-Anything-V2-Small-hf]

Writes <out_dir>/<x>_<y>.npy (float16, TILE x TILE, larger = nearer, no scale) for every tile and
tiles.json with their positions. scripts/painted_depth.py gives the tiles a scale and joins them.
The small model is Apache-2.0; the base and large ones are for non-commercial use only.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import pipeline

TILE, STRIDE = 1280, 640     # every pixel lies in four tiles
WORK = 1036            # px the model works at per tile (a multiple of 14); 518 leaves edges 2 px soft


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("painting")
    ap.add_argument("out")
    ap.add_argument("--model", default="depth-anything/Depth-Anything-V2-Small-hf")
    a = ap.parse_args()
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(a.painting).convert("RGB")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    model = pipeline("depth-estimation", model=a.model, device=dev)
    model.image_processor.size = {"height": WORK, "width": WORK}
    w, h = im.size
    xs = sorted(set(list(range(0, max(w - TILE, 1), STRIDE)) + [max(w - TILE, 0)]))
    ys = sorted(set(list(range(0, max(h - TILE, 1), STRIDE)) + [max(h - TILE, 0)]))
    for y in ys:
        for x in xs:
            d = model(im.crop((x, y, x + TILE, y + TILE)))["predicted_depth"]
            d = torch.nn.functional.interpolate(d.reshape(1, 1, *d.shape[-2:]), size=(TILE, TILE), mode="bicubic")[0, 0]
            np.save(out / f"{x}_{y}.npy", d.cpu().numpy().astype(np.float16))
    (out / "tiles.json").write_text(json.dumps({"model": a.model, "tile": TILE, "size": [w, h], "at": [[x, y] for y in ys for x in xs]}))
    print(f"depth model: {len(xs) * len(ys)} tiles of {w} x {h} px with {a.model} on {dev}")


if __name__ == "__main__":
    main()
