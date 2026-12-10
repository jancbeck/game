#!/usr/bin/env python3
"""Ground rule D: a walk area is never hidden behind a building.

    district_hidden.py        -> out/d3_hidden.json, evidence/look/rule_D_hidden_walk_areas.jpg

For every walkable cell (0.25 m) of every zone of the whole district a figure of 1.8 m is stood there and
looked at with the game camera: which share of it lies behind a building, a wall, the aqueduct or rock.
Props, trees, boats and ships do not count (a figure may pass behind a tree). A cell counts as hidden when more
than 80 % of the figure is covered. Nothing is changed in the plan; this only measures and shows."""
import json, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import district as D
from district import B, PL, OUT, HERE

CELL, FIG_H, FIG_R = 0.25, 1.8, 0.2
HIDDEN, PARTLY = 0.8, 0.5
PPM = 28.0


def occluders():
    return {n: o for n, o in B.OBJECTS.items() if n != "ground" and n not in PL.PROPS and o["layer"] not in ("ships", "boat", "trees") and not n.startswith("tree")}


def main(quiet=False):
    if not B.FACES:
        D.build()
    o = D.overview_frame(); k = PPM / o["ppm"]
    fr = dict(sx0=o["sx0"], su0=o["su0"], w=int(o["w"] * k), h=int(o["h"] * k), ppm=PPM)
    D.frame(fr["sx0"], fr["su0"], fr["w"], fr["h"], PPM, 1)
    occ = occluders()
    zb = B.render(only={v["id"] for v in occ.values()})[2]
    rgb = B.render(amb=0.86, dif=0.10)[0]
    res, marks = {}, []
    for zn, (r, hgt) in PL.ZONES.items():
        xs, ys = np.arange(r[0] + CELL / 2, r[1], CELL), np.arange(r[2] + CELL / 2, r[3], CELL)
        gx, gy = np.meshgrid(xs, ys)
        if isinstance(hgt, list):
            ax, a0, z0, a1, z1 = hgt
            gz = z0 + np.clip(((gx if ax == "x" else gy) - a0) / (a1 - a0), 0, 1) * (z1 - z0)
        else:
            gz = np.full(gx.shape, float(hgt))
        # cells something stands on are not walkable: footprints of everything at least 0.9 m high, grown by the figure's radius
        s = 8
        plan = Image.new("L", (len(xs) * s // 1, len(ys) * s // 1), 0); dr = ImageDraw.Draw(plan)
        zmid = float(np.median(gz))
        for n, ob in B.OBJECTS.items():
            if n in ("ground", "trees", "city", "mole", "ships", "boat") or ob["z1"] < zmid + 0.9 or ob["z0"] > zmid + 0.5:
                continue
            dr.polygon([((p[0] - r[0]) / CELL * s, (p[1] - r[2]) / CELL * s) for p in ob["footprint"]], fill=255)
        plan = plan.filter(ImageFilter.MaxFilter(2 * int(0.3 / CELL * s) + 1)).resize((len(xs), len(ys)), Image.BOX)
        free = np.asarray(plan) < 128
        cover = np.zeros(gx.shape, np.float32); n_s = 0
        for h in np.linspace(0.08, FIG_H, 12):
            for off in (-FIG_R, 0.0, FIG_R):
                sx, dh = gx * D.CY + gy * D.SY + off, -gx * D.SY + gy * D.CY
                z = gz + h
                px, py = (sx - fr["sx0"]) * PPM, fr["h"] - (dh * D.SE + z * D.CE - fr["su0"]) * PPM
                t = dh * D.CE - z * D.SE
                ix, iy = np.clip(px.astype(int), 0, fr["w"] - 1), np.clip(py.astype(int), 0, fr["h"] - 1)
                cover += zb[iy, ix] < t - 0.15; n_s += 1
        cover /= n_s
        hid, part = free & (cover > HIDDEN), free & (cover > PARTLY) & (cover <= HIDDEN)
        res[zn] = {"free_m2": round(float(free.sum() * CELL ** 2), 1), "hidden_over_80pct_m2": round(float(hid.sum() * CELL ** 2), 1),
                   "hidden_50_to_80pct_m2": round(float(part.sum() * CELL ** 2), 1), "hidden_share_of_zone_pct": round(float(hid.sum() / max(1, free.sum()) * 100), 1)}
        for m, col in ((part, (255, 190, 40)), (hid, (255, 30, 60))):
            yy, xx = np.nonzero(m)
            for a, b in zip(yy, xx):
                sx, dh = gx[a, b] * D.CY + gy[a, b] * D.SY, -gx[a, b] * D.SY + gy[a, b] * D.CY
                marks.append(((sx - fr["sx0"]) * PPM, fr["h"] - (dh * D.SE + (gz[a, b] + 0.9) * D.CE - fr["su0"]) * PPM, col))
    tot = {k: round(sum(v[k] for v in res.values()), 1) for k in ("free_m2", "hidden_over_80pct_m2", "hidden_50_to_80pct_m2")}
    out = {"rule": "D: share of a 1.8 m figure behind buildings, per walkable cell; hidden = over 80 %", "total": tot,
           "zones_with_hidden_area": {k: v for k, v in sorted(res.items(), key=lambda kv: -kv[1]["hidden_over_80pct_m2"]) if v["hidden_over_80pct_m2"] > 0}, "zones": res}
    (OUT / "d3_hidden.json").write_text(json.dumps(out, indent=1))
    # the picture: the model, dimmed, with the hidden places where the figure's middle would be drawn
    v = Image.fromarray((np.asarray(rgb, np.float32) * 0.62 + 30).astype(np.uint8)); dr = ImageDraw.Draw(v, "RGBA")
    for zn, (r, hgt) in PL.ZONES.items():
        pts = [D.proj(x, y, D.zone_z(zn, x, y), fr) for x, y in ((r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3]))]
        dr.polygon(pts, outline=(120, 255, 170, 255))
    q = CELL * PPM / 2 + 0.6
    for x, y, col in marks:
        dr.rectangle([x - q, y - q, x + q, y + q], fill=col + (235,))
    for zn, vv in out["zones_with_hidden_area"].items():
        if vv["hidden_over_80pct_m2"] >= 3:
            r, hgt = PL.ZONES[zn]; x, y = D.proj((r[0] + r[1]) / 2, (r[2] + r[3]) / 2, D.zone_z(zn, (r[0] + r[1]) / 2, (r[2] + r[3]) / 2) + 0.9, fr)
            txt = f"{zn}: {vv['hidden_over_80pct_m2']:.0f} m2"
            dr.rectangle([x - 4, y - 26, x + 9 * len(txt) + 4, y - 4], fill=(0, 0, 0, 190)); dr.text((x, y - 24), txt, fill=(255, 255, 255, 255), font_size=16)
    ev = HERE / "evidence" / "look"; ev.mkdir(parents=True, exist_ok=True)
    v.save(ev / "rule_D_hidden_walk_areas.jpg", quality=88)
    if not quiet:
        print(json.dumps({"total": tot, "zones_with_hidden_area": out["zones_with_hidden_area"]}, indent=1))
    return out


if __name__ == "__main__":
    main()
