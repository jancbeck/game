#!/usr/bin/env python3
"""The four GPT image tests. gpt_run.py [names...]"""
import sys, pathlib, concurrent.futures as cf
import gpt_img as G
P = pathlib.Path(__file__).resolve().parent / "prompts"
t = lambda n: (P / n).read_text()
FIG = t("probe_fig_front_a.txt")
JOBS = {
    "flat": (t("flat_edit.txt"), ["out/master_a_0.jpg"], {}),
    "dusk_1": (t("edit_rl_dusk.txt"), ["out/flat_a_0.jpg"], {}),
    "dusk_2": (t("edit_rl_dusk.txt"), ["out/flat_a_0.jpg"], {}),
    "dusk_3": (t("edit_rl_dusk.txt"), ["out/flat_a_0.jpg"], {}),
    "zoom_inn": (t("district_t3_zoom.txt"), ["out/district_t3_crop_inn.png"], {}),
    "fig_front": (FIG, ["out/master_a_0.jpg"], {"size": "1152x1536", "bg": "transparent"}),
    "paint_first": (t("paint_first.txt"), [], {}),
}
def run(n):
    p, im, kw = JOBS[n]
    try:
        return n, str(G.call(n, p, im, **kw))
    except Exception as e:
        return n, "FAILED " + str(e)[:300]
if __name__ == "__main__":
    names = sys.argv[1:] or list(JOBS)
    with cf.ThreadPoolExecutor(7) as ex:
        for n, r in ex.map(run, names):
            print(n, r, flush=True)
    print("spent", round(G.spent(), 2))
