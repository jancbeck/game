#!/usr/bin/env python3
"""Draw the plan's footprints, projected with a fitted parallel camera, over a district painting.

    district_overlay.py painting out.jpg ox oy ax ay
ox, oy: pixel of the fountain (plan origin, ground). ax: px per metre east. ay: px per metre north
on the ground (includes the 38 degree squash and the slope of the ground).
Yellow = building footprint on the ground, cyan = roads/square/shore, red = gates.
"""
import sys
from PIL import Image, ImageDraw
import district_plan as dp


def overlay(painting, ox, oy, ax, ay, width=3):
    im = Image.open(painting).convert("RGB")
    d = ImageDraw.Draw(im)
    P = lambda x, y: (ox + ax * x, oy - ay * y)
    f = dp.font(max(14, int(1.6 * ax)))
    for a, b, c, e in list(dp.ROADS.values()) + [dp.SQUARE_BOX]:
        d.rectangle([P(a, e), P(b, c)], outline=(0, 230, 255), width=1)
    d.line([P(*p) for p in dp.SHORE[2:]], fill=(0, 230, 255), width=width)
    d.line([P(*p) for p in dp.breakwater()], fill=(0, 230, 255), width=width)
    for a, b in dp.PIERS:
        d.line([P(*a), P(*b)], fill=(255, 140, 0), width=width)
    for name, (label, a, b, c, e, h, kind) in dp.BUILDINGS.items():
        d.rectangle([P(a, e), P(b, c)], outline=(255, 240, 0), width=width)
        d.text(P((a + b) / 2, (c + e) / 2), label or "COPPER B", fill=(255, 255, 255), font=f, anchor="mm",
               stroke_width=3, stroke_fill=(0, 0, 0))
    for label, a, b in dp.GATES.values():
        d.line([P(*a), P(*b)], fill=(255, 0, 0), width=width * 3)
    for x, y, r in [(0, 0, 2.5), (*dp.LIGHTHOUSE, 2.5)]:
        cx, cy = P(x, y)
        d.ellipse([cx - r * ax, cy - r * ay, cx + r * ax, cy + r * ay], outline=(255, 0, 255), width=width)
    return im


if __name__ == "__main__":
    im = overlay(sys.argv[1], *map(float, sys.argv[3:7]))
    im.thumbnail((1600, 1600))
    im.save(sys.argv[2], quality=85)
