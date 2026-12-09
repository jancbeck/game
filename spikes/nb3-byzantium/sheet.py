#!/usr/bin/env python3
"""Contact sheets of shots.js output: one row per probe, columns hybrid | layers | depth.
    sheet.py <shots dir> <out prefix> [rows per sheet]"""
import sys, json, pathlib
from PIL import Image, ImageDraw
d, prefix = pathlib.Path(sys.argv[1]), sys.argv[2]
per = int(sys.argv[3]) if len(sys.argv) > 3 else 5
rep = json.loads((d / "report.json").read_text())
for s in range(0, len(rep), per):
    rows = rep[s:s + per]
    sheet = Image.new("RGB", (3 * 440, len(rows) * 384), (20, 17, 14))
    dr = ImageDraw.Draw(sheet)
    for r, p in enumerate(rows):
        for c, mode in enumerate(("hybrid", "layers", "depth")):
            sheet.paste(Image.open(d / f"{p['name']}_{mode}.png"), (c * 440, r * 384 + 24))
            dr.text((c * 440 + 6, r * 384 + 6), f"{p['name']}  [{mode}]" + (f"  front: {','.join(p['front']) or '-'}" if c == 1 else ""), fill=(240, 195, 106))
    sheet.save(f"{prefix}_{s // per}.jpg", quality=90)
    print(f"{prefix}_{s // per}.jpg")
