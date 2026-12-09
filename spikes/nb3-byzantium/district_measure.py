#!/usr/bin/env python3
"""Measures for the district side test: colour difference, offset by phase correlation, edge energy."""
import numpy as np
from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = None


def arr(im):
    return np.asarray(im.convert("RGB"), dtype=np.float32)


def mad(a, b):
    """Mean absolute difference per channel value (0..255) between two same-size images."""
    return float(np.abs(arr(a) - arr(b)).mean())


def mean_rgb(im):
    return [round(float(v), 1) for v in arr(im).reshape(-1, 3).mean(0)]


def grey(im):
    return np.asarray(im.convert("L"), dtype=np.float32)


def offset(a, b):
    """Shift (dx, dy) in pixels that moves b onto a, by phase correlation of the grey images."""
    ga, gb = grey(a), grey(b)
    ga -= ga.mean(); gb -= gb.mean()
    win = np.outer(np.hanning(ga.shape[0]), np.hanning(ga.shape[1]))
    fa, fb = np.fft.fft2(ga * win), np.fft.fft2(gb * win)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-6
    c = np.fft.ifft2(r).real
    dy, dx = np.unravel_index(np.argmax(c), c.shape)
    if dy > c.shape[0] // 2: dy -= c.shape[0]
    if dx > c.shape[1] // 2: dx -= c.shape[1]
    return int(dx), int(dy), float(c.max())


def offsets_grid(a, b, nx=4, ny=3):
    """Local offsets on a grid of blocks: shows warps (a building that moved) rather than a global shift."""
    w, h = a.size
    out = []
    for j in range(ny):
        row = []
        for i in range(nx):
            box = (i * w // nx, j * h // ny, (i + 1) * w // nx, (j + 1) * h // ny)
            dx, dy, pk = offset(a.crop(box), b.crop(box))
            row.append((dx, dy, round(pk, 2)))
        out.append(row)
    return out


def edge_energy(im):
    """Mean gradient magnitude of the grey image: a rough measure of how much fine structure there is."""
    g = grey(im)
    gx, gy = np.diff(g, axis=1)[:-1], np.diff(g, axis=0)[:, :-1]
    return float(np.hypot(gx, gy).mean())


def highpass_energy(im, radius=2):
    """Mean absolute difference to a blurred copy: energy in detail finer than about `radius` px."""
    g = im.convert("L")
    return float(np.abs(grey(g) - grey(g.filter(ImageFilter.GaussianBlur(radius)))).mean())
