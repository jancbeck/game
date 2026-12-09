#!/usr/bin/env python3
"""Evidence sheets for the edit_ track: relit plates cut through the master's layer alphas.
    edit_sheets.py alpha OUT.jpg LABEL=FILE [LABEL=FILE ...]   200 % crops, object on magenta and object punched out
"""
import sys, numpy as np
from PIL import Image
import edit_tools as T

# name: (layer, crop box at full size)
SPOTS = {
    "gallery balusters": (4, (780, 770, 970, 950)),
    "gallery post foot": (4, (610, 880, 800, 1060)),
    "cart wheel": (6, (580, 1090, 770, 1270)),
    "tree crown": (8, (1800, 900, 1990, 1080)),
    "inn eave corner": (3, (1500, 560, 1690, 740)),
}


def alpha_sheet(out, items, spots=SPOTS, gain=True):
    ims, labs = [], []
    for sname, (layer, box) in spots.items():
        al = T.alpha(layer)
        for inverse in (False, True):
            for label, f in items:
                R = T.load(f)
                if gain:  # lift dark plates so that slivers can be seen
                    c = R[box[1]:box[3], box[0]:box[2]]
                    R = np.clip(R * min(4.0, 150 / max(np.percentile(c, 90), 1)), 0, 255) if np.percentile(c, 90) < 150 else R
                ims.append(T.crop2x(T.cut(R, al, inverse), box))
                labs.append(f"{label}: {sname}, {'punched out' if inverse else 'through alpha'}")
    T.strip(ims, labs, cols=len(items), maxw=1600).save(out, quality=85)


if __name__ == "__main__":
    if sys.argv[1] == "alpha":
        alpha_sheet(sys.argv[2], [a.split("=") for a in sys.argv[3:]])
