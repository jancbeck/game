# Track WIDE, state at pause

Done:
- wide.py: `geo` (box model 5120x1440 with quay, water, shed, beacon, crates, bollards, boat; zones quay_south and quay; faces), `paint`, `b2`, `plate`.
- page/scenes/wide/geo/ written (scene.json, depth.png, blockout*.png, ids). Left-half depth equals the root scene (0 px differ).
- prompts/wide_scene.txt, wide_a.txt, wide_b.txt, wide_c.txt.

In flight at pause: `python3 wide.py paint abc` (three calls: wide_a, wide_b1, wide_c). Results land in out/wide_a_0.*, wide_b1_0.*, wide_c_0.*; costs in ledger.csv under wide_*.

Next steps:
1. Look at the three results. `python3 wide.py b2` (one call) to finish method b.
2. Measure the seams (colour step at px 2560, joints), pick a method, `python3 wide.py plate <a|b|c>`.
3. Write wide_layers.py (split of the right screen with a decompose prompt for shed, beacon, crates, bollards, boat, post office; layers.json with the nine old layers plus new ones, field "h").
4. Water loop by the chain method into page/scenes/wide/anim/.
5. evidence/wide/notes.md and show.json.

Update: the three paint calls finished while paused (see ledger.csv, names wide_*, and out/wide_*_0.*). Not yet looked at.
