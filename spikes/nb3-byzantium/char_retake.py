#!/usr/bin/env python3
"""char track: one more take for frames that break a rule, keep the better take.
Rules: a painted boot at each mannequin foot (hit >= 0.5); the figure's lowest point within 20 px of
the mannequin's; the cloak on the same side as in the other frames of its view (within 0.15)."""
import json, os, shutil, subprocess, statistics as st
import char_sprites as S, char_mannequin as CM
def bad(rows):
    out = {}
    for v in CM.VIEWS:
        med = st.median(r["cloak_x"] for n, r in rows.items() if n.startswith(v) and r["cloak_x"] is not None)
        for n, r in rows.items():
            if not n.startswith(v + "_"): continue
            score = (min(r["right"], r["left"]) < 0.5) * 100 + max(0, abs(r["low"]) - 20) + (abs((r["cloak_x"] or med) - med) > 0.15) * 50
            if score: out[n] = score
    return out
rows = {f"{v}_{n}": S.measure(v, n) for v in CM.VIEWS for n in [f"w{k}" for k in range(CM.N)] + ["stand"]}
b = bad(rows); print("retake", b)
for n in b: shutil.move(f"out/char_{n}_0.png", f"out/char_{n}_t1.png")
subprocess.run(["python3", "char_run.py"], check=True, stdout=subprocess.DEVNULL)
rows2 = {n: S.measure(*n.split("_", 1)) for n in b if os.path.exists(f"out/char_{n}_0.png")}
all2 = dict(rows); all2.update(rows2); b2 = bad(all2)
for n, old in b.items():
    new = b2.get(n, 0) if n in rows2 else 1e9
    print(n, "old", old, "new", new, "keep", "new" if new < old else "old")
    if new >= old: shutil.copy(f"out/char_{n}_t1.png", f"out/char_{n}_0.png")
