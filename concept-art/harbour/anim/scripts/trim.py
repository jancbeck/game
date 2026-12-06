"""Drop the stabilised frames from analysis.npz files made by an older analyse.py (they are rebuilt from the clip on demand)
and store the flow as float16.
trim.py <clip> [<clip> ...] [--step 2]"""
import sys
import numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import ROOT
args = sys.argv[1:]; step = 2
if "--step" in args:
    i = args.index("--step"); step = int(args[i + 1]); del args[i:i + 2]
for clip in args:
    p = ROOT / "work" / clip / "analysis.npz"
    z = dict(np.load(p))
    if "frames_stab" in z:
        del z["frames_stab"]; z.setdefault("step", np.array(step))
    z["flow"] = z["flow"].astype(np.float16)
    np.savez_compressed(p, **z)
    print(clip, p.stat().st_size // 1024, "KB")
