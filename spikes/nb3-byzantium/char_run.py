#!/usr/bin/env python3
"""char track: paint every mannequin frame.   char_run.py left front ...   (views; all four when none given)
Each frame has its own mannequin (image 1). The character reference is always another view (a
reference in the asked view gets copied, mannequin ignored). Garment sides are named as picture sides."""
import json, sys, pathlib, concurrent.futures as cf
import nb3, char_mannequin as CM
HERE = pathlib.Path(__file__).resolve().parent
POSES = json.load(open(HERE / "out/char_poses.json"))["frames"]
HEAD = (HERE / "prompts/char_head.txt").read_text().strip()
REFS = {"left": ["out/probe_figm_front_b_0.png"], "right": ["out/probe_figm_front_b_0.png"],
        "back": ["out/probe_figm_front_b_0.png"], "front": ["out/probe_figm_right_0.png", "out/probe_fig_face_crop.jpg"]}
VIEW = {
 "left": "View: a side view from above. He {verb} toward the left edge of the picture, head in profile looking left. The side of his body that we see is his left side: the cloak covers this near shoulder and upper arm; the brooch is on the far shoulder and hidden. {legs}",
 "right": "View: a side view from above. He {verb} toward the right edge of the picture, head in profile looking right. The side of his body that we see is his right side: the bronze brooch sits on this near shoulder, the near arm in its off-white sleeve is free of the cloak, and the cloak hangs behind him over his back. {legs}",
 "front": "View: he {verb} straight toward the camera, seen from the front and from above. The bronze brooch is on the left side of the picture (his right shoulder); the cloak covers the right side of the picture (his left shoulder). We look down on his hair and brow. {legs}",
 "back": "View: he {verb} straight away from the camera, seen from behind and above. We see the back of his head, the cloak on his back, the back of the belt, his calves and heels. His face is not visible. Seen from behind, the cloak covers the left half of his back in the picture (his left shoulder); no brooch is visible from behind. {legs}",
}
def legs(view, name):
    f = POSES[name]["feet"]; r, l = f["right"], f["left"]
    if name.endswith("stand"):
        return "He stands still and relaxed, both feet flat on the ground side by side, arms hanging at his sides."
    side = {"left": {"left": "near", "right": "far"}, "right": {"right": "near", "left": "far"}}.get(view)
    nm = lambda s: f"{side[s]} ({s})" if side else {"front": {"right": "picture-left", "left": "picture-right"}, "back": {"right": "picture-right", "left": "picture-left"}}[view][s] + f" ({s})"
    fw, bk = ("right", "left") if r["y"] > l["y"] else ("left", "right")
    lifted = [s for s in ("right", "left") if f[s]["z"] > 0.04]
    t = f"This is one frame of a walk cycle, so the leg positions matter: his {nm(fw)} leg is the forward one and his {nm(bk)} leg is behind"
    t += f"; the {nm(lifted[0])} foot is lifted off the ground, knee bent, exactly as the mannequin shows" if lifted else "; both feet touch the ground"
    return t + ". Copy the mannequin's legs and arms exactly, do not swap them."
def job(view, name):
    verb = "stands facing" if name.endswith("stand") and view in ("front", "back") else ("stands, turned" if name.endswith("stand") else "walks")
    n_ref = len(REFS[view])
    head = HEAD.replace("REFS", "Image 2 is" if n_ref == 1 else "Images 2 and 3 show").replace("SCENE", f"Image {n_ref + 2}")
    prompt = head + "\n\n" + VIEW[view].format(verb=verb, legs=legs(view, name)) + "\n\nOne isolated subject, the full body from head to feet. No cast shadow. Nothing else, no text."
    out = "char_" + name[len("char_mann_"):]
    if (HERE / f"out/{out}_0.png").exists(): return out, "kept"
    try:
        nb3.call(out, prompt, [f"out/{name}.png"] + REFS[view] + ["out/master_a_0.jpg"], size="864x1152", bg="transparent", thinking="medium",
                 cap=float("21.6"))   # 14.56 spent before this track + 7
        return out, "ok"
    except BaseException as e:
        return out, f"ERROR {e!r}"
views = sys.argv[1:] or CM.VIEWS
jobs = [(v, n) for v in views for n in POSES if n.startswith(f"char_mann_{v}_")]
with cf.ThreadPoolExecutor(8) as ex:
    for o, r in ex.map(lambda j: job(*j), jobs): print(o, r, flush=True)
