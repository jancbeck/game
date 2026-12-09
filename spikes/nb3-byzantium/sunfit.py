"""Find the sun direction whose blockout shadows fit a painted plate best.
Usage: sunfit.py out/<relit plate>.jpg [name]   (compares with the master's brightness)"""
import sys, math, json
import numpy as np
from PIL import Image, ImageFilter
import blockout as B

B.build()



def lit_for(az_deg, el_deg, zcam, res=8.0):
    B.SUNS["_fit"] = {"az_from_deg": az_deg, "elev_deg": el_deg}
    old = B.SUN_RES; B.SUN_RES = res
    zb, s = B.sun_map("_fit"); B.SUN_RES = old
    return B.sun_lit(zcam, zb, s, bias=0.25)


def main():
    plate = sys.argv[1]
    master = np.asarray(Image.open(B.HERE / "out" / "master_a_0.jpg").convert("L").filter(ImageFilter.GaussianBlur(6)), np.float32) + 8
    relit = np.asarray(Image.open(plate).convert("L").filter(ImageFilter.GaussianBlur(6)), np.float32) + 8
    ratio = np.log(relit / master)
    ids = np.asarray(Image.open(B.GEO / "ids.png"))
    if ids.ndim == 3: ids = ids[..., 0]
    d = np.asarray(Image.open(B.GEO / "depth.png"), np.float32)
    zcam = -30.0 + (d[..., 0] * 256 + d[..., 1]) / 65535 * 90.0
    k = 4
    zc = zcam[::k, ::k]; ground = (ids[::k, ::k] == B.OBJECTS["ground"]["id"]) if isinstance(B.OBJECTS, dict) else None
    r = ratio[::k, ::k]
    # world_of works on the full frame; build a small one
    H, W = B.H, B.W
    B.H, B.W = zc.shape; ppm = B.PX_PER_M; B.PX_PER_M = ppm / k
    best = []
    for el in (15, 20, 25, 30, 35, 40, 50):
        for az in range(0, 360, 10):
            lit = lit_for(az, el, zc)
            g = ground
            a, b = r[g & lit], r[g & ~lit]
            if len(a) < 500 or len(b) < 500: continue
            sep = (a.mean() - b.mean()) / (r[g].std() + 1e-6)
            c = np.corrcoef(lit[g].astype(np.float32), r[g])[0, 1]
            best.append((c, sep, az, el, float((~lit[g]).mean())))
    best.sort(reverse=True)
    for row in best[:8]: print("corr %.3f  sep %.2f  az_from %3d  elev %2d  ground in shadow %.2f" % row)
    B.H, B.W, B.PX_PER_M = H, W, ppm
    print(json.dumps({"az_from_deg": best[0][2], "elev_deg": best[0][3], "corr": round(float(best[0][0]), 3)}))


main()
