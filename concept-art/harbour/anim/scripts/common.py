"""Shared paths and the object table for the painted-animation experiment.

Boxes are in picture pixels of the 2560 x 2880 painting; the double-size paintings in v7/up2 are
the same picture at 2x.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # concept-art/harbour/anim
V7 = ROOT.parent / "v7"
PICTURE = (2560, 2880)
TIMES = {"morning": "1_morning", "noon": "2_noon", "evening": "3_evening", "night": "4_night"}

# name -> crop box (x0, y0, x1, y1) fed to the video model; the aspect ratio is the video's.
OBJECTS = {
    "tree":    {"box": (1000, 1280, 1960, 2000), "id": 16, "ids_box": (150, 110, 870, 640)},   # 960 x 720, the plane tree and its planter
    "washing": {"box": (2080, 870, 2560, 1230), "id": None, "ids_box": (90, 15, 460, 340)},   # 480 x 360, washing on two lines, east house
    "banner":  {"box": (185, 740, 455, 1100), "id": None, "ids_box": (90, 60, 190, 300)},      # 270 x 360, the chi-rho banner on the hall
}


def painting(time: str, up2: bool = False):
    from PIL import Image
    name = TIMES.get(time, time)
    if time == "base":
        p = V7 / "base.png"
    else:
        p = (V7 / "up2" if up2 else V7) / f"{name}.png"
    return Image.open(p).convert("RGB")


def crop(time: str, obj: str, up2: bool = False):
    x0, y0, x1, y1 = OBJECTS[obj]["box"]
    k = 2 if up2 else 1
    return painting(time, up2).crop((x0 * k, y0 * k, x1 * k, y1 * k))
