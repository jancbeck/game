# Track DISTRICT: state

One box model of the whole harbour district; overview, screens, depth, layers and walk area are cut from it.

## Files
- `harbour_plan.py`: the plan (land, zones, houses, walls, aqueduct, mole, pier, props). Edit this to change the district.
- `district.py`: builds the model, checks the ground rules, renders. `district_paint.py`: painting, layers, scene folder, checks, pictures.
- `prompts/d2_overview.txt`, `d2_overview_gpt.txt`, `d2_screen.txt`, `d2_split.txt`.
- Working files are in `out/d2_*` (not in git). Scene: `page/scenes/district/`.

## Commands, in order
```
python3 district.py model        # build, ground rules A B C (must be 0 0 0), links
python3 district.py overview     # whole district in one frame, with grid
python3 district.py paint_over nb3 | gpt ; python3 district.py fit
python3 district.py block ; python3 district.py sil
python3 district.py reset        # only to repaint the block from nothing
python3 district.py screen I J [suffix]   # I, J in 0..1; order 00, 10, 01, 11; retries once by rule
python3 district.py split C R    # four windows, one model call each
python3 district.py scene        # writes page/scenes/district
python3 walkmask.py page/scenes/district ; node tourcheck.js district > out/d2_tour.txt
python3 district.py check ; python3 district.py evidence
```
A call whose output file exists is not made again (delete `out/NAME_0.*` to redo it).

## Done
All steps of the brief, 10 December 2026. Scene delivered in `page/scenes/district/` (16 zones, 15 links, 19 layers,
no "water" key, `include_root_anims: false`). walkmask: no closed link. tourcheck: 0 on blocked, 0 errors.
Kept frames: `d2_s00br`, `d2_s10b`, `d2_s01cr`, `d2_s11cr`; splits `d2_split_00|10|01|11`.
Numbers: `out/d2_check.json`; pictures and captions: `evidence/district2/`.

## Not done
- Only one 2 by 2 block is painted. The other 44 frames of the grid are model only.
- No check finds an object or a step the painter adds on flat ground.
- Zone "mill_lane" is left out of the block (not reachable inside it); jetty_e and jetty_w2 lie outside the frame.

## To repaint the block from nothing
`reset`, then `screen 0 0 b`, `screen 1 0 b`, `screen 0 1 c`, `screen 1 1 c` reuse the kept pictures (no calls).
A new suffix makes new calls (about 0.35 USD per frame).
