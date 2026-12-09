#!/usr/bin/env python3
"""probe track: measure the four mannequin-guided figure views and cut the page sprites.

All four views sit on the mannequin's canvas (864 x 1152, 560 px per metre, ground point between
the feet at x 432, y 950). The sprites keep one scale for all four: the tallest view fills 220 px,
the others get transparent rows on top. The lowest foot is on the bottom row, the ground point's
x is the centre column."""
import json, math
import numpy as np
from PIL import Image
import probe_mannequin as PM, probe_composite as C
SRC = {"front": "probe_figm_front_b", "back": "probe_figm_back_b", "left": "probe_figm_left", "right": "probe_figm_right"}
OUT_H = 220

def load(v):
    return Image.open(f"out/{SRC[v]}_0.png").convert("RGBA")

def lowest(mask, x, w):
    ys = np.where(mask[:, max(0, int(x - w)):int(x + w)].any(1))[0]
    return int(ys.max()) + 1

def measure():
    rows = {}
    for v in SRC:
        a = np.asarray(load(v))[..., 3] > 127
        mk = np.asarray(Image.open(f"out/probe_mann_{v}_mask.png")) > 127
        L = PM.landmarks(v); w = 45 if v in ("front", "back") else 70
        ys, xs = np.where(a); ym, xm = np.where(mk)
        r = dict(box=(int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1), height=int(ys.max() + 1 - ys.min()),
                 mann_height=int(ym.max() + 1 - ym.min()), head_top=int(ys.min()), mann_head_top=int(ym.min()),
                 r_foot=lowest(a, L["r_foot"][0], w), mann_r_foot=lowest(mk, L["r_foot"][0], w),
                 l_foot=lowest(a, L["l_foot"][0], w), mann_l_foot=lowest(mk, L["l_foot"][0], w),
                 covered=round(100 * (a & mk).sum() / mk.sum(), 1))
        r["drop"], r["mann_drop"] = r["r_foot"] - r["l_foot"], r["mann_r_foot"] - r["mann_l_foot"]
        span = 0.54 if v in ("front", "back") else 0.18        # metres between the two feet along the depth axis
        r["elev_from_feet"] = round(math.degrees(math.asin(min(1, abs(r["drop"]) / (span * PM.PXM)))), 1)
        rows[v] = r
        print(f"{v:6s} height {r['height']} (mannequin {r['mann_height']}) head top {r['head_top']} ({r['mann_head_top']}) right foot {r['r_foot']} ({r['mann_r_foot']}) "
              f"left foot {r['l_foot']} ({r['mann_l_foot']}) drop {r['drop']} ({r['mann_drop']}) -> elevation from the feet {r['elev_from_feet']} deg; mannequin covered {r['covered']} %")
    return rows

def colours():
    print("mean colour (R G B) of cloak, tunic and bare skin pixels, and how much of the figure they are:")
    for v in SRC:
        p = np.asarray(load(v), np.float32); a = p[..., 3] > 200; r, g, b = p[..., 0], p[..., 1], p[..., 2]
        mx, mn = p[..., :3].max(-1), p[..., :3].min(-1)
        cloak = a & (g > r + 6) & (b > r)
        tunic = a & (mx > 165) & (mx - mn < 60) & (r >= b)
        skin = a & (r > g + 25) & (g > b + 15) & (mx > 120) & (mx < 230) & ~tunic
        f = lambda m: "(%3.0f %3.0f %3.0f) %4.1f %%" % (*p[m][:, :3].mean(0), 100 * m.sum() / a.sum())
        xs = np.where(a.any(0))[0]; cx = (xs.min() + xs.max()) / 2; X = np.arange(p.shape[1])[None, :]
        lum = 0.3 * r + 0.59 * g + 0.11 * b
        print(f"  {v:6s} cloak {f(cloak)}  tunic {f(tunic)}  skin {f(skin)}  tunic brightness left half {lum[tunic & (X < cx)].mean():.0f}, right half {lum[tunic & (X >= cx)].mean():.0f}")

def sprites(rows):
    k = OUT_H / max(r["height"] for r in rows.values())
    meta = {"note": "one scale for all four views; lowest foot on the bottom row; ground point between the feet at centre column, ground_y rows from the top",
            "px_per_m_in_sprite": round(PM.PXM * k, 2), "height": OUT_H, "views": {}}
    for v in SRC:
        im = load(v); al = np.asarray(im)[..., 3]
        ys, xs = np.where(al > 5); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        crop = im.crop((x0, y0, x1, y1))
        sp = C.premult_resize(crop, (max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))))
        ox = (PM.W / 2 - x0) * k                         # ground point's x inside the scaled crop
        half = int(math.ceil(max(ox, sp.size[0] - ox)))
        cv = Image.new("RGBA", (2 * half, OUT_H), (0, 0, 0, 0))
        cv.paste(sp, (round(half - ox), OUT_H - sp.size[1]))
        cv.save(f"page/figure/{v}.png")
        gy = OUT_H - (y1 - PM.FEET_Y) * k                # row of the ground point (between the feet)
        meta["views"][v] = {"file": f"{v}.png", "size": list(cv.size), "figure_height_px": sp.size[1], "ground_y": round(gy, 1), "source": SRC[v]}
        print(v, cv.size, "figure", sp.size, "ground point row", round(gy, 1))
    json.dump(meta, open("page/figure/probe_sprites.json", "w"), indent=1)

if __name__ == "__main__":
    rows = measure(); colours(); sprites(rows)
