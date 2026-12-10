# District block: the inn's finish, two defects, ground rule D

Date 2026-12-10. Pipeline: `district_look.py` (paint, upscale, split, scene, check), `district_hidden.py` (rule D),
`district_look_evidence.py` (these pictures). Numbers are in `out/d3_check.json` and `out/d3_screens.json`.

## What is true now

- The 2 by 2 block is painted again and is in `page/scenes/district/` (1x plate, 19 layers, depth, walk area).
  It has the inn's finish at 1x. Fine detail against the inn plate (1.00 = inn): roofs 0.97 (before 0.61),
  walls 1.12 (before 1.00), paving 0.85 (before 0.74). Ink-dark outlines on walls 0.52 % (before 2.57 %, inn 0.37 %).
- The 2x plate is NOT delivered. 12 of 20 GPT image tiles are done (upper 64 % of the block,
  `out/d3_canvas_2x_part.png`); then the OpenAI account answered "no credits remaining". The part that exists
  measures 0.98 / 1.06 / 0.94 (roofs / walls / paving) against the inn's 2x plate. The page runs at 1x only (NAT 1).
  To finish: add credit on the OpenAI billing page, then `python3 district_look.py up` (8 calls, about 0.76 USD),
  `scene`, `check`.
- One ship at the pier. The warehouse has one finish on roof and wall.
- Rule D is measured for the whole district: 964 m2 of 3740 m2 walk area are hidden over 80 % (26 %).

## Why the first block looked coarse

The first painter got a blurred overview of the district as style reference and matched it. Shown the inn plate
as "the standard for the finish", the same model paints the inn's finish. The user's reading holds.

## What was tried on one screen (frame 00)

| Method | Result |
|---|---|
| a: GPT image detail pass on the first block | keeps the coarse stripes, turns them into giant tiles. Lost. |
| b: Nano Banana restyle of the first block | geometry kept, comic lines stay, roof detail 0.70 of inn. Lost. |
| b': Nano Banana from the box model, inn plate as standard | inn finish (roofs 0.96 to 1.0), but roofs moved (overlap 0.68 to 0.74) until the prompt said which house stands behind which roof. Then 0.80, no faults. Kept. |
| c: GPT image plain upscale of b' to 2x | inn 2x quality. |

Winner: b' for 1x, then c for 2x.

## The two defects

The reading "the layer split repaints objects" is wrong. Layers are alpha only; the page draws the plate through
them. Measure: 19 layers, 0 with own colour, largest difference 0.0.

- Ship twice: frame 01 saw a sliver of the ship at its edge and painted a whole ship with the mast in the wrong
  place. Frame 11 kept it and painted the model's ship beside it. Rule now: a small object cut by an inner frame
  edge and seen less than half is left for the later frame. Checks: paint on open water (now 576 px, before 2896),
  mast count in the prompt.
- Warehouse: roof and wall came from two calls with different finish, and only paving was compared at the join.
  Now every frame is measured for finish on roofs, walls and paving against the inn.

## By rule, by model call with a check, by eye

- By rule: model, depth, walk area, frame order, kept strips, half-seen objects, cleaned box render, upscale
  registration, layer alphas from box outlines (15), scene export, all measures.
- Model call with a check: the four frames (one retry that names the faults; fewest faults wins), 10 layer alphas
  from the split calls, the 2x tiles (moved back onto the 1x plate; 1.6 % of blocks 2 px or more off).
- By eye: choice of method. In frame 11 I threw away three rounds by eye (kerb across the square, extra crates,
  three ships) and wrote a rule or check for each before the next round. No pixel was edited by hand.

## Checks

- Ground rules A, B, C: 0, 0, 0. Walk area: 16 zones, 15 links, none closed, none opened by hand.
- Tour: 500 samples, 0 on blocked ground, 0 errors.
- Roof overlap with the model, whole block: 0.685 (before 0.714). Water 0.847 (before 0.681).
- Joins: step across the frame line, paving: side by side 6.5 grey (other lines 2.1), above each other 13.4
  (other lines 7.6). Before: 6.0 and 8.6. The joins did not get better.
- Layer overlap with the model: lowest 0.713 (boat), tree 0.833, rest 0.96 or more.

## Cost and time

Nano Banana 5.45 USD of 8 (26 calls). GPT image 1.35 USD of 6 (14 calls).
Per screen as run: 4 frame calls on average (16 for 4 screens, 0.79 USD, 7 min), split 0.32 USD and 2 min,
5 tiles 0.48 USD and 3 min. With today's rules from the start it would be about 2 frame calls (0.40 USD).

Whole district (38 frames with land, 35 splits, about 195 tiles): 45 to 60 USD (before: 25 to 35, without 2x).
Frames in order take 2.5 to 4.5 hours; tiles 35 minutes at four in parallel.

## Rule D

For each 0.25 m walk cell: how much of a 1.8 m figure do buildings hide (36 samples against the model's depth).
Hidden over 80 %: west_road 335 m2, east_road 262, alley_w 98, square 82, bakery_lane 45, alley_e 31, terrace1 20,
chapel_court 20, apron 14, passage_top 10, others under 10. 50 to 80 %: 67 m2. Picture 18. The plan is unchanged.
`python3 district.py model` prints D with A, B, C.

## Still wrong

- No 2x plate (see above). At zoom 2 the page enlarges the 1x plate.
- Roofs follow the model less well than before (0.685 against 0.714). The harbour office group top right is the
  worst (frame 10: 0.677, flagged). Frame 01 is flagged for roof coverage too; I think that one is a false alarm.
- Frame 11 needed four rounds. There is no general check for invented objects, only for water, open ground and
  the kept strip. A whole district will need more of these or a person.
- Frames 00 and 10 were painted with the old painting as a half-size draft, 01 and 11 without (the draft made the
  model return the old painting). The pipeline default should be "no draft"; 00 and 10 were not repainted.
- Paving is finer than before but under the inn (0.85). The join of upper and lower frames shows as a change of
  stone size and tone (picture 12).
- The painter adds soft shadows at walls and under the tree; the shadow track must remove them.
- The inn in the block has the gallery but not the outside stair of the inn scene.
- 2x layers would be 1x alphas enlarged by the page; not tested with a district 2x plate.
