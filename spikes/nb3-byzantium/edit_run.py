#!/usr/bin/env python3
"""Runs the edit_ track's calls. edit_run.py NAME [NAME ...] runs single calls in parallel;
edit_run.py chain runs the multi-turn relight session (resumable)."""
import pathlib, pickle, sys, threading
import nb3

HERE = pathlib.Path(__file__).resolve().parent
M_JPG, M_PNG = "out/master_a_0.jpg", "out/edit_master.png"
S = "2560x1440"
# name: (prompt file stem, images, roles, size, aspect, thinking)
JOBS = {
    "edit_mask_cart": ("edit_mask_cart", [M_PNG, "out/edit_mask_cart.png"], ["base_image", "mask"], S, None, "high"),
    "edit_mask_door": ("edit_mask_door", [M_PNG, "out/edit_mask_door.png"], ["base_image", "mask"], S, None, "high"),
    "edit_masknr_cart": ("edit_mask_cart", [M_PNG, "out/edit_mask_cart.png"], None, S, None, "high"),
    "edit_prompt_cart": ("edit_prompt_cart", [M_JPG], None, S, None, "high"),
    "edit_prompt_door": ("edit_prompt_door", [M_JPG], None, S, None, "high"),
    "edit_circle_cart": ("edit_circle_cart", [M_JPG, "out/edit_marked_cart.png"], None, S, None, "high"),
    "edit_circle_door": ("edit_circle_door", [M_JPG, "out/edit_marked_door.png"], None, S, None, "high"),
    "edit_circle1_cart": ("edit_circle1_cart", ["out/edit_marked_cart.png"], None, S, None, "high"),
    "edit_identity": ("edit_identity", [M_JPG], None, S, None, "minimal"),
    "edit_rl_afternoon": ("edit_rl_afternoon", [M_JPG], None, S, None, "high"),
    "edit_rl_dusk": ("edit_rl_dusk", [M_JPG], None, S, None, "high"),
    "edit_rl_night": ("edit_rl_night", [M_JPG], None, S, None, "high"),
    "edit_rl_dusk_min": ("edit_rl_dusk", [M_JPG], None, S, None, "minimal"),
    "edit_rl_dusk_b": ("edit_rl_dusk", [M_JPG], None, S, None, "high"),
    "edit_rl_dusk_2k": ("edit_rl_dusk", [M_JPG], None, "2K", "16:9", "high"),
    "edit_act3_branch": ("edit_act3_branch", [M_JPG], None, S, None, "high"),
}


def run(name):
    stem, images, roles, size, aspect, thinking = JOBS[name]
    prompt = (HERE / "prompts" / f"{stem}.txt").read_text()
    try:
        nb3.call(name, prompt, images, size=size, aspect=aspect, thinking=thinking, roles=roles, cap=200)
    except Exception as e:
        print(f"{name}: FAILED {e}")


def chain(state_file, upto=8, thinking="high", prefix="edit_chain"):
    sf = pathlib.Path(state_file)
    done, turns = pickle.loads(sf.read_bytes()) if sf.exists() else (0, None)
    for t in range(done + 1, upto + 1):
        prompt = (HERE / "prompts" / f"edit_chain_t{t}.txt").read_text()
        images = [M_JPG] if t == 1 else []
        paths, turns = nb3.call(f"{prefix}_t{t}", prompt, images, size=S, thinking=thinking,
                                history=turns, cap=200)
        if not paths:
            print("no image returned, stopping"); break
        sf.write_bytes(pickle.dumps((t, turns)))


if __name__ == "__main__":
    if sys.argv[1] == "chain":
        chain(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8)
    else:
        th = [threading.Thread(target=run, args=(n,)) for n in sys.argv[1:]]
        [t.start() for t in th]; [t.join() for t in th]
