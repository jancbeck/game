#!/usr/bin/env python3
"""Helpers for the flipbook track: crops, masks, measures, contact sheets, animations."""
import io, json, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
EVID = HERE / "evidence" / "flip"
PROMPTS = HERE / "prompts"
FOUNTAIN_BOX = (1212, 928, 1852, 1440)   # 640 x 512 crop of the master around the fountain


def arr(im):
    return np.asarray(im.convert("RGB"), dtype=np.float32)


def load(path, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return im


def mad(a, b, mask=None):
    """Mean absolute difference over RGB (0..255), optionally inside a boolean mask."""
    d = np.abs(arr(a) - arr(b)).mean(axis=2)
    return float(d[mask].mean() if mask is not None else d.mean())


def jpeg_floor(im, mask=None, q=90):
    buf = io.BytesIO(); im.convert("RGB").save(buf, "JPEG", quality=q)
    return mad(im, Image.open(io.BytesIO(buf.getvalue())), mask)


def shift(a, b, mask=None):
    """Integer translation (dx, dy) that best maps b onto a (phase correlation on luma)."""
    ga = arr(a).mean(axis=2); gb = arr(b).mean(axis=2)
    ga -= ga.mean(); gb -= gb.mean()   # the mask is ignored: its outline would dominate the peak
    f = np.fft.fft2(ga) * np.conj(np.fft.fft2(gb))
    r = np.fft.ifft2(f / (np.abs(f) + 1e-6)).real
    y, x = np.unravel_index(np.argmax(r), r.shape)
    h, w = r.shape
    return (int(x if x <= w // 2 else x - w), int(y if y <= h // 2 else y - h))


def lag_curve(frames, mask):
    """Mean difference inside mask between frame i and frame i+lag (cyclic), per lag."""
    n = len(frames)
    return [round(float(np.mean([mad(frames[i], frames[(i + l) % n], mask) for i in range(n)])), 2)
            for l in range(1, n // 2 + 1)]


def measure(frames, ref, still, water):
    """frames: list of PIL images at ref size. Returns a dict of the track's measures."""
    n = len(frames)
    pair_still = [mad(frames[i], frames[i + 1], still) for i in range(n - 1)]
    pair_water = [mad(frames[i], frames[i + 1], water) for i in range(n - 1)]
    m = {
        "n": n,
        "still_vs_ref": [round(mad(f, ref, still), 2) for f in frames],
        "still_pair_mean": round(float(np.mean(pair_still)), 2),
        "still_pair_max": round(float(np.max(pair_still)), 2),
        "water_pair": [round(x, 2) for x in pair_water],
        "water_pair_mean": round(float(np.mean(pair_water)), 2),
        "seam_water": round(mad(frames[-1], frames[0], water), 2),
        "seam_still": round(mad(frames[-1], frames[0], still), 2),
        "water_lag_curve": lag_curve(frames, water),
        "shift_vs_ref": [shift(ref, f, still) for f in frames],
        "jpeg90_floor_still": round(jpeg_floor(ref, still), 2),
    }
    m["seam_ratio"] = round(m["seam_water"] / max(m["water_pair_mean"], 1e-6), 2)
    return m


def label(im, text):
    im = im.copy(); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 8 + 7 * len(text), 16), fill=(0, 0, 0)); d.text((4, 2), text, fill=(255, 255, 255))
    return im


def sheet(frames, cols=5, width=1600, labels=None, bg=(40, 40, 40)):
    n = len(frames); rows = -(-n // cols)
    cw = width // cols; ch = round(cw * frames[0].height / frames[0].width)
    s = Image.new("RGB", (cw * cols, ch * rows), bg)
    for i, f in enumerate(frames):
        f = f.convert("RGBA")
        t = Image.new("RGBA", f.size, bg + (255,)); t.alpha_composite(f)
        t = t.convert("RGB").resize((cw, ch), Image.LANCZOS)
        s.paste(label(t, labels[i] if labels else f"{i + 1:02d}"), ((i % cols) * cw, (i // cols) * ch))
    return s


def diff_strip(frames, cols=5, width=1600, gain=4.0, loop=True):
    """Absolute difference of each frame to the next (last to first if loop), times gain."""
    n = len(frames); out = []; labels = []
    for i in range(n if loop else n - 1):
        j = (i + 1) % n
        d = np.clip(np.abs(arr(frames[i]) - arr(frames[j])) * gain, 0, 255).astype(np.uint8)
        out.append(Image.fromarray(d)); labels.append(f"{i + 1}->{j + 1} x{gain:g}")
    return sheet(out, cols, width, labels)


def anim(frames, path, fps=8, scale=1.0):
    fr = [f if scale == 1 else f.resize((round(f.width * scale), round(f.height * scale)), Image.LANCZOS)
          for f in frames]
    path = pathlib.Path(path)
    kw = dict(save_all=True, append_images=fr[1:], duration=round(1000 / fps), loop=0)
    if path.suffix == ".webp":
        fr[0].save(path, quality=88, method=4, **kw)
    else:
        fr[0].save(path, disposal=2, **kw)
    return path


def composite(frames, ref, mask_l):
    """Paste only the masked (white) region of each frame over the untouched reference."""
    return [Image.composite(f.convert("RGB"), ref, mask_l) for f in frames]


def save_prompt(name, text):
    PROMPTS.mkdir(exist_ok=True); (PROMPTS / f"{name}.txt").write_text(text.strip() + "\n")


def dump(name, obj):
    EVID.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1))
