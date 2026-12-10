#!/usr/bin/env python3
"""Method B: the project's own scripts/upscale_painting.py (gpt-image tiles, laid onto the original part by part,
joined along seams, coarse colour set back to the original) on the inn corner plate. Calls go through gpt_img.py
so they land in gpt_ledger.csv."""
import pathlib, shutil, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "scripts"))
import upscale_painting as up, gpt_img


def repaint(tile_png, out_png, prompt):
    if out_png.exists():
        return
    p = gpt_img.call(f"hires_{tile_png.stem}", prompt, [tile_png], size=f"{up.TILE[0] * 2}x{up.TILE[1] * 2}", quality="high", fmt="png")
    shutil.copy(p, out_png)


up.repaint = repaint
sys.argv = ["upscale_painting.py", str(HERE / "page/img/plate_flat.jpg"), str(HERE / "out/hires_B.png"), "--work", str(HERE / "out/hires_B_work")]
up.main()
