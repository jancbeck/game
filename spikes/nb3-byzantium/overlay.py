#!/usr/bin/env python3
"""Draw the blockout's object outlines over a painting, to see where the painter left them.
    overlay.py painting out.png [x0 y0 x1 y1]"""
import sys, numpy as np
from PIL import Image
paint = np.array(Image.open(sys.argv[1]).convert("RGB").resize((2560, 1440), Image.LANCZOS))
ids = np.array(Image.open("page/geo/ids.png"))
edge = np.zeros(ids.shape, bool)
edge[:, 1:] |= ids[:, 1:] != ids[:, :-1]
edge[1:, :] |= ids[1:, :] != ids[:-1, :]
out = paint.copy()
out[edge] = (0, 255, 255)
im = Image.fromarray(out)
if len(sys.argv) > 3:
    im = im.crop(tuple(int(v) for v in sys.argv[3:7]))
im.save(sys.argv[2])
