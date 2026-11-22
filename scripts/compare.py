"""Compare a render against the reference screenshot.

Writes, next to the render:
  compare_<name>.png  reference | render | abs-difference
  blend_<name>.png    50/50 overlay, the quickest way to judge alignment

Prints two scores:
  edges  correlation of blurred edge maps (geometry: 1 = same outlines)
  MAE    mean absolute color error (look: 0 = identical), with per-third luma

Usage: .venv/bin/python scripts/compare.py renders/iter_002.png
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "ref" / "courtyard.webp"


def edge_map(img):
    g = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(2)), dtype=np.float32)
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    gy = np.abs(np.diff(g, axis=0))[:, :-1]
    mag = np.hypot(gx, gy)
    e = Image.fromarray(np.clip(mag * (255 / max(mag.max(), 1e-6)), 0, 255).astype(np.uint8))
    # widen edges so a few pixels of misalignment still overlap
    e = np.asarray(e.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32)
    return (e - e.mean()) / (e.std() + 1e-6)


def main() -> None:
    render_path = Path(sys.argv[1])
    ref = Image.open(REF).convert("RGB")
    ren = Image.open(render_path).convert("RGB").resize(ref.size)

    edges = float((edge_map(ref) * edge_map(ren)).mean())
    a = np.asarray(ref, dtype=np.float32) / 255
    b = np.asarray(ren, dtype=np.float32) / 255
    diff = np.abs(a - b)
    print(f"edges: {edges:.3f}  (geometry, 1 = same outlines)")
    print(f"MAE:   {diff.mean():.4f}  (look, 0 = identical)")
    h = a.shape[0]
    for name, sl in [("top", slice(0, h // 3)), ("middle", slice(h // 3, 2 * h // 3)), ("bottom", slice(2 * h // 3, h))]:
        print(f"{name:>7}: ref luma {a[sl].mean():.3f}  render luma {b[sl].mean():.3f}  mae {diff[sl].mean():.3f}")

    out_dir = render_path.resolve().parent
    strip = Image.new("RGB", (ref.width * 3, ref.height))
    strip.paste(ref, (0, 0))
    strip.paste(ren, (ref.width, 0))
    strip.paste(Image.fromarray((diff * 255).astype(np.uint8)), (ref.width * 2, 0))
    strip.save(out_dir / f"compare_{render_path.stem}.png")
    Image.blend(ref, ren, 0.5).save(out_dir / f"blend_{render_path.stem}.png")
    print(f"composite -> {out_dir / f'compare_{render_path.stem}.png'}")
    print(f"overlay   -> {out_dir / f'blend_{render_path.stem}.png'}")


if __name__ == "__main__":
    main()
