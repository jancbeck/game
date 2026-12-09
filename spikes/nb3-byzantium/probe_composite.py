#!/usr/bin/env python3
"""probe track: paste the generated props into the master at ground spots, at 73 px per metre."""
import numpy as np
from PIL import Image
import blockout as B, probe_tools as T

def premult_resize(im, size):
    a = np.asarray(im.convert("RGBA"), np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    chans = [Image.fromarray(a[..., i]).resize(size, Image.LANCZOS) for i in range(4)]
    r = np.stack([np.asarray(c) for c in chans], -1)
    al = np.clip(r[..., 3:4], 1e-6, 1)
    r[..., :3] = np.clip(r[..., :3] / al, 0, 1)
    r[..., 3] = np.clip(r[..., 3], 0, 1)
    return Image.fromarray((r * 255 + 0.5).astype(np.uint8), "RGBA")

def place(canvas, path, world_xy, width_px):
    im = Image.open(path).convert("RGBA")
    al = np.asarray(im)[..., 3]
    ys, xs = np.where(al > 128)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    ya, xa = np.where(al > 5)
    crop = im.crop((xa.min(), ya.min(), xa.max() + 1, ya.max() + 1))
    k = width_px / (x1 - x0)
    small = premult_resize(crop, (max(1, round(crop.size[0] * k)), max(1, round(crop.size[1] * k))))
    px, py, _ = B.project((world_xy[0], world_xy[1], 0))
    # anchor: centre of the solid box in x, 85 % down its height in y (objects stand on the ground with some depth)
    ox = px - ((x0 + x1) / 2 - xa.min()) * k
    oy = py - ((y0 + (y1 - y0) * 0.85) - ya.min()) * k
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(small, (round(ox), round(oy)))
    canvas.alpha_composite(layer)
    return (round(ox), round(oy), round(ox) + small.size[0], round(oy) + small.size[1])

if __name__ == "__main__":
    m = Image.open("out/master_a_0.jpg").convert("RGBA")
    spots = [("out/probe_prop_sacks_a_0.png", (-14.0, 0.2), 1.4 * 73),
             ("out/probe_prop_bodycart_a_0.png", (-5.0, -3.6), 300),
             ("out/probe_prop_bench_px400_0.png", (-3.6, 1.7), 1.8 * 73),
             ("out/probe_prop_dog_a_0.png", (3.9, -4.2), 0.85 * 73)]
    boxes = [place(m, *s) for s in spots]
    print(boxes)
    m.convert("RGB").save("out/probe_composite_props.jpg", quality=92)
