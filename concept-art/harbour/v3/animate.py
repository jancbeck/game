"""A motion test of the painted harbour, outside the game: the evening painting with moving water,
rocking boats, a waving banner and washing, chimney smoke and flickering lamps.

    .venv/bin/python concept-art/harbour/v3/animate.py

Reads 3_evening.png (the painting), 3_evening_clean.png (boats and smoke painted out),
../blockout/blockout.png and ../blockout/ids.png (which pixels are water, boats, chimney, washing).
Writes motion_evening.mp4, a 10 second loop.
"""

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform, binary_dilation, binary_erosion, gaussian_filter, map_coordinates

HERE = Path(__file__).resolve().parent
W, H, FPS, SECONDS = 1920, 1080, 30, 10
TAU = 2.0 * np.pi


def load(path, resample=Image.LANCZOS):
    return np.asarray(Image.open(path).convert("RGB").resize((W, H), resample), np.float32) / 255.0


def tile_noise(seed, cells):
    """Smooth noise that tiles over the frame, 0..1."""
    rng = np.random.default_rng(seed)
    g = rng.random((cells * H // W + 1, cells + 1)).astype(np.float32)
    g = np.pad(g, 2, mode="wrap")
    ys = np.linspace(2, g.shape[0] - 3, H)[:, None] * np.ones((1, W))
    xs = np.ones((H, 1)) * np.linspace(2, g.shape[1] - 3, W)[None, :]
    return map_coordinates(g, [ys, xs], order=3).astype(np.float32)


def sample(img, x, y):
    return np.stack([map_coordinates(img[:, :, c], [y, x], order=1, mode="nearest") for c in range(3)], 2)


def main():
    painting = load(HERE / "3_evening.png")
    clean = load(HERE / "3_evening_clean.png")
    block = load(HERE.parent / "blockout" / "blockout.png")
    ids = load(HERE.parent / "blockout" / "ids.png", Image.NEAREST) > 0.5
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # water: the teal of the blockout, without the boats; soft at the quay walls
    water = (block[:, :, 2] > block[:, :, 0] * 1.6) & (block[:, :, 1] > block[:, :, 0] * 1.6)
    boat_w = ids[:, :, 0] & ~ids[:, :, 1] & ~ids[:, :, 2]
    boat_e = ids[:, :, 0] & ids[:, :, 1] & ~ids[:, :, 2]
    water |= binary_dilation(boat_w | boat_e, iterations=6) & (yy < H * 0.6)
    water_soft = gaussian_filter(binary_erosion(water, iterations=3).astype(np.float32), 2.5)

    # boats: what the painting has and the clean plate lacks, near the blockout's boats
    diff = gaussian_filter(np.abs(painting - clean).sum(2), 1.5)
    sprites = []
    for mask, phase in ((boat_w, 0.0), (boat_e, 1.9)):
        near = binary_dilation(mask, iterations=45)
        alpha = gaussian_filter(((diff > 0.07) & near).astype(np.float32), 1.2)
        ys, xs = np.nonzero(alpha > 0.05)
        box = (max(ys.min() - 12, 0), min(ys.max() + 12, H), max(xs.min() - 12, 0), min(xs.max() + 12, W))
        hy, hx = np.nonzero(mask)
        sprites.append((box, alpha, (hy.mean(), hx.mean()), phase))

    chimney = ids[:, :, 0] & ~ids[:, :, 1] & ids[:, :, 2]
    cy, cx = np.nonzero(chimney)
    chimney_top = (1792.0, 286.0)   # the painted chimney mouth, which sits a little off the blockout's
    washing = gaussian_filter((ids.all(2)).astype(np.float32), 1.0)
    washing = gaussian_filter(binary_dilation(washing > 0.3, iterations=8).astype(np.float32), 2.0)
    # the banner on the hall: the red cloth at the lower left
    bx0, bx1, by0, by1 = int(0.022 * W), int(0.06 * W), int(0.66 * H), int(0.86 * H)
    red = (clean[:, :, 0] > clean[:, :, 1] * 1.7) & (clean[:, :, 0] > 0.25)
    banner = np.zeros((H, W), bool)
    banner[by0:by1, bx0:bx1] = red[by0:by1, bx0:bx1]
    banner = gaussian_filter(binary_dilation(banner, iterations=5).astype(np.float32), 2.0)

    # lamps: bright warm paint outside the water
    lum = clean.mean(2)
    warm = ((lum > 0.62) & (clean[:, :, 0] - clean[:, :, 2] > 0.3) & ~water).astype(np.float32)
    glow = np.clip(gaussian_filter(warm, 14) * 4.0, 0.0, 1.0)
    n1, n2, n3 = tile_noise(1, 48), tile_noise(2, 30), tile_noise(3, 90)
    highlight = np.clip((lum - gaussian_filter(lum, 6)) * 6.0, 0.0, 1.0)

    rng = np.random.default_rng(5)
    puffs = [(rng.random(), rng.uniform(-1, 1), rng.uniform(0.8, 1.2)) for _ in range(150)]

    out = HERE / "motion_evening.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", str(out)],
                          stdin=subprocess.PIPE)
    frames = FPS * SECONDS
    for f in range(frames):
        t = f / frames                      # 0..1 over the loop
        ph = TAU * t
        # water: the painted strokes drift on two crossing swells
        dx = 3.2 * np.sin(ph * 2 + xx * 0.021 + yy * 0.034) + 1.8 * np.sin(ph * 3 - xx * 0.047 + yy * 0.019) + 5.0 * (n2 - 0.5) * np.sin(ph + n1 * TAU)
        dy = 2.2 * np.sin(ph * 2 + xx * 0.030 - yy * 0.026) + 1.4 * np.cos(ph * 3 + xx * 0.012 + yy * 0.051) + 4.0 * (n1 - 0.5) * np.cos(ph + n2 * TAU)
        moved = sample(clean, xx + dx, yy + dy)
        # glints come and go on the painted highlights
        sparkle = 0.5 + 0.5 * np.sin(ph * 4 + n3 * TAU * 3)
        moved = moved * (1.0 + (0.9 * highlight * (sparkle - 0.45))[:, :, None])
        frame = clean * (1 - water_soft[:, :, None]) + moved * water_soft[:, :, None]

        # banner and washing: the cloth swings more toward its free lower edge
        for mask, top, height, amp, speed in ((banner, by0, by1 - by0, 4.0, 3), (washing, 0.69 * H, 0.08 * H, 3.0, 4)):
            k = np.clip((yy - top) / height, 0.0, 1.0)
            sx = amp * k * np.sin(ph * speed - yy * 0.09 + xx * 0.05)
            cloth = sample(clean, xx + sx, yy + 0.3 * sx)
            frame = frame * (1 - mask[:, :, None]) + cloth * mask[:, :, None]

        # lamps flicker: the warm light they throw rises and falls
        flick = 0.10 * np.sin(ph * 7 + 1.0) + 0.07 * np.sin(ph * 13 + 2.0) + 0.05 * np.sin(ph * 23)
        frame = frame * (1.0 + (glow * flick)[:, :, None])

        # boats rise, fall and roll on the swell
        for (y0, y1, x0, x1), alpha, (my, mx), phase in sprites:
            lift = 3.0 * np.sin(ph * 2 + phase)
            roll = np.radians(1.6) * np.sin(ph * 3 + phase * 1.7)
            c, s = np.cos(roll), np.sin(roll)
            m = np.array([[c, -s], [s, c]])
            centre = np.array([my + 30 - y0, mx - x0])
            offset = centre - m @ centre - np.array([lift, 0.0])
            a = affine_transform(alpha[y0:y1, x0:x1], m, offset=offset, order=1)
            rgb = np.stack([affine_transform(painting[y0:y1, x0:x1, ch], m, offset=offset, order=1) for ch in range(3)], 2)
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - a[:, :, None]) + rgb * a[:, :, None]

        # chimney smoke: puffs rise, drift with the wind, widen and thin out
        smoke = np.zeros((H, W), np.float32)
        for birth, side, size in puffs:
            age = (t - birth) % 1.0
            px = chimney_top[0] + 110 * age + 26 * side * age + 10 * np.sin(ph * 2 + side * 5) * age
            py = chimney_top[1] - 200 * age ** 0.85
            r = (4 + 32 * age) * size
            x0, x1, y0, y1 = int(max(px - 3 * r, 0)), int(min(px + 3 * r, W)), int(max(py - 3 * r, 0)), int(min(py + 3 * r, H))
            if x1 <= x0 or y1 <= y0:
                continue
            g = np.exp(-((xx[y0:y1, x0:x1] - px) ** 2 + (yy[y0:y1, x0:x1] - py) ** 2) / (2 * r * r))
            smoke[y0:y1, x0:x1] += g * 0.16 * min(age * 9.0, 1.0) * (1 - age) ** 1.6
        smoke = np.clip(smoke * (0.75 + 0.5 * n1), 0.0, 0.6)[:, :, None]
        frame = frame * (1 - smoke) + np.array([0.62, 0.50, 0.46], np.float32) * smoke

        ff.stdin.write((np.clip(frame, 0, 1) * 255).round().astype(np.uint8).tobytes())
        if f in (0, 75):
            Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8)).save(HERE / f"_motion_{f:03d}.jpg", quality=90)
    ff.stdin.close()
    ff.wait()
    print(out)


main()
