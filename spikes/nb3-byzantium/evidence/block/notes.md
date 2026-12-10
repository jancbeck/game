# Track BLOCK: the district block as one finished scene

State on 2026-12-10, evening. The agent that ran this track stopped on a model limit before it
wrote notes. The main session finished the build, looked at the result and wrote this file
from the agent's scripts, logs and outputs.

## What is true now

- The block (5120 x 2880, 2 by 2 screens) is repainted in six frames of 2880 x 1440 by one
  method (`district_block.py paint`): box render plus the inn plate as the finish standard.
  Frames overlap 640 px side by side and 720 px above each other (before: 256 and 192).
- The inn in the block has its outside stair and gallery, and both are walk zones.
- Painted cast shadows are measured and taken out by rule (`district_block.py shadows`,
  `flat`): on the ground 62.6 m2 before, 1.56 m2 after (0.11 % of the paving). The rule
  changes brightness only (a smooth gain); no pixel moves.
- Every layer's matte is cut from the paint, one call per thing (`block_props.py extract`).
  There is no fallback to the box outline for a prop. A prop without a matte stops the export.
- Every prop's box is moved and sized until its outline covers its matte
  (`block_props.py refit`, `out/d4_refit.json`). Fountain: overlap 0.78 to 0.96, moved 0.5 m.
  Awning: 0.31 to 0.57, moved 1.2 m. Cart, sacks, beacon, bollards, boat: small moves.
- `block_props.py audit` puts the figure on every free cell around every prop and judges
  from the paint alone whether the page would draw him wrongly. Result: 0 cells. On the old
  scene the same test finds 31 cells at the cart.
- A vision model lists the objects in each painted frame and the script compares the list
  with the model (`block_see.py`, used inside `district_block.py frame`). An object the
  model lacks is named in the retry prompt. This is the check for invented objects.
- Loops: fountain and tree (`block_loops.py`, one call each, 8 frames, faded), and all water
  up to the shore in 8 strips of 8 frames (`block_water.py`, 2.5 frames a second, faded).
  The water mask is the model's sea plus painted water, minus every matte. 95 % of the
  model's sea is covered. Never a simulated ripple.
- The scene is exported by `block_scene.py scene` to `page/scenes/district`.

## How the man got into the cart

The painter drew the cart larger than its box and half a metre off it. The layer split had
not asked for the cart, so its matte was the box's own outline, logged as overlap 1.00. Walk
mask, proxy depth and matte all came from the box and agreed with each other. The walk
audit compares the figure with the matte, so it found nothing. Nothing compared the box with
the paint. The three rules above (matte from paint, box follows paint, audit from paint)
close that gap for every prop.

## Numbers

| Measure | Before (look track) | Now |
|---------|--------------------|-----|
| Painted shadow on the ground | 62.6 m2 | 1.56 m2 |
| Join side by side, worst step | 6.5 grey levels | 5.9 |
| Join upper to lower frames, worst step | 13.4 | 13.5 at one line, 10.1 at the other |
| Stone size across the joins (ratio) | not measured | 1.0, 1.0, and 1.39 at the upper join |
| Cells where the figure is drawn wrongly | 31 at the cart | 0 |
| Props whose refit failed | | ships, awning |

Cost: 92 calls, 5.74 USD Nano Banana (frames 4.34, water 0.83, loops 0.22, vision checks
0.35). GPT image: 0 USD.

## What the main session looked at

Pictures 01 to 07 in this folder: the plate at half size and the square at full size, the
inn next to the block at full size, the figure on four sides of the cart, behind the
fountain rim, by the stall, on the gallery, on the quay behind the boat's mast, night with
the hand lamp, rain, and the whole place.

## Not done, and faults seen

- **No 2x plate.** The OpenAI account returned "no credits remaining" at 20:44 UTC. Zoom 2
  is soft in the block. To finish: credit, then `python3 block_scene.py up`, `plate2x`.
- **No wet plate and no lamps in the block.** Rain only darkens the picture.
- The upper join still has one line with a step of 13.5 grey levels and larger stones below
  it (ratio 1.39). Not visible at half size; visible at 1:1 if you look for it.
- Small painted shadows remain beside the cart, the fountain and two houses (1.56 m2).
- The ships and the awning did not pass the refit. The ships float beside the pier and
  nobody stands around them. The awning is a cloth roof one can stand under.
- The link from the square to the stair foot has no crossing; the stair is reached from the
  north road side.
- Walk tour, 900 samples, 11 zones: 8 samples on blocked cells, 0 page errors. Seven are at
  the two ends of the inn's stair, where the figure changes zone (stair foot to stair, stair
  to gallery): the gate lets him through cells the audit closed. One is on the square at
  (8.2, -1.0). Not looked at closely yet. The inn corner shows the same 8 at its stair.
- Nobody has watched the loops play. The numbers say frames differ evenly and still parts
  do not move.

## Commands

```bash
python3 district_block.py paint          # six frames, checks, one retry
python3 district_block.py shadows ; python3 district_block.py flat ; python3 district_block.py joins
python3 block_props.py extract ; python3 block_props.py refit
python3 block_scene.py scene ; python3 walkmask.py page/scenes/district
python3 block_props.py audit
python3 block_loops.py fountain ; python3 block_loops.py tree
python3 block_water.py mask ; python3 block_water.py paint ; python3 block_water.py build
node tourcheck.js district
```
