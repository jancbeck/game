---
name: painted-scene-pipeline
description: Step by step from a box model to a playable painted scene - the plan file, ground rules A to D, box renders, painting each screen with Nano Banana against a finished plate, the automatic checks and retry, the layer split, removing painted shadows, the 2x plate with GPT image, the walk area, scene export, tour check, costs and what goes wrong. Use it whenever you build, repaint, extend or check a screen or a district block, change harbour_plan.py, refit a prop box, see a figure hidden or blocked wrongly, or need the command, prompt or threshold for one of these steps.
---

# From box model to playable scene

All scripts are in `spikes/nb3-byzantium/`. Run them from that folder. They need Python with
numpy, scipy and Pillow, `GEMINI_API_KEY` for Nano Banana and `OPENAI_API_KEY` for GPT image.
Read `painted-location` first for the method and its rules, and `image-model-calls` before
any model call.

Working files go to `out/` (about 2 GB). `out/` and the evidence pictures are not in git
(`.gitignore`). A new cloud session has the scene folders in `page/` and no `out/`. The kept
canvases cannot be rebuilt without new model calls, so do not delete `out/`, and say so when a
session ends with unsaved work there.

## The two pipelines in the folder

| | Inn corner (one screen) | District (many screens) |
|--|------------------------|-------------------------|
| Model | `blockout.py` (boxes as code) | `harbour_plan.py` (data) + `district.py` |
| Paint | `prompts/master.txt`, then one shadow-removal edit (`prompts/flat_edit.txt`), in `round2.py` | `district_look.py screen` |
| Layers | `prompts/decompose_all.txt`, `build_page.py` | `district_look.py split`, `scene` |
| State | Finished. Use it as the finish standard, do not repaint it. | Current. Use this one for new work. |

Three generations of district scripts are in the folder. Use the newest:

| Script | State |
|--------|-------|
| `district_paint.py` | First painter (matched a blurred overview). Helpers still used. |
| `district_look.py` | Second: inn plate as finish standard, four frames, 2x tiles. Its block had painted shadows and a cart off its box. |
| `district_block.py`, `block_props.py`, `block_scene.py`, `block_loops.py`, `block_water.py`, `block_see.py` | **Current.** Six frames with wide overlap, shadows out by rule, mattes cut from the paint, boxes refitted, audit, loops, water. This is what `page/scenes/district` is built from. |

## The current block pipeline, in order

```bash
python3 district.py model                     # ground rules A B C = 0 0 0
python3 district_block.py paint               # six frames 2880 x 1440, checks, one retry  -> out/d4_canvas.png
python3 district_block.py shadows             # measure painted cast shadows               -> out/d4_shadow.json
python3 district_block.py flat                # take them out by a smooth gain             -> out/d4_flat.png
python3 district_block.py joins               # brightness step and stone size at joins    -> out/d4_joins.json
python3 block_props.py extract                # one call per thing: its matte from the paint
python3 block_props.py refit                  # each prop's box follows its matte          -> out/d4_refit.json
python3 block_scene.py scene                  # page/scenes/district
python3 walkmask.py page/scenes/district
python3 block_props.py audit                  # figure on every free cell around every prop, must be 0
python3 block_loops.py fountain ; python3 block_loops.py tree
python3 block_water.py mask ; python3 block_water.py paint ; python3 block_water.py build
python3 block_scene.py up ; python3 block_scene.py plate2x     # 2x plate, needs OpenAI credit
node tourcheck.js district                    # prints where it stepped on blocked ground
```

What this generation added, and the defect behind each rule:

- **One method for every frame, with wide overlap** (640 px side by side, 720 px above each
  other). A frame sees a third to a half of itself as finished paint, so tone and stone size
  are given. Before, two frames were repaired and two repainted, and joins showed.
- **Painted shadows measured on ground and walls, then removed by gain.** 62.6 m2 to 1.56 m2.
- **A matte is always cut from the paint.** No fallback to the box outline for a prop. The
  cart's "matte" had been its own box, logged as overlap 1.00.
- **The box follows the paint** (`refit`), then walk mask and proxy depth are rebuilt.
- **The audit judges from the paint alone** whether the page would draw the figure wrongly,
  on every free cell around every prop. It finds the old cart (31 cells) and must print 0.
- **A vision model lists the objects of each frame** (`block_see.py`) and the script compares
  them with the model. Extra objects are named in the retry prompt. This is the first check
  for invented objects.
- **The plan holds the inn's stair and gallery** (`harbour_plan.UPPER`), with the inn
  corner's zone rules.

The sections below describe the second generation in detail. Prompts, thresholds and the
reasons still hold; the commands above replace `district_look.py screen/split/scene`.

## Steps and commands

```bash
# 1. The plan. Edit numbers here: LAND, ZONES, STAIRS, HOUSES, PROPS.
$EDITOR harbour_plan.py

# 2. Build the model and check the ground rules. A, B, C must print 0 0 0. Read D.
python3 district.py model
python3 district_hidden.py            # rule D: out/d3_hidden.json and a picture in evidence/look/

# 3. Box render, ids and depth of the block of screens.
python3 district.py overview          # whole district with the screen grid
python3 district.py block ; python3 district.py sil

# 4. Paint the frames in reading order: 0 0, 1 0, 0 1, 1 1. One retry by rule.
python3 district_look.py ref          # detail numbers of the inn plate, the standard
python3 district_look.py nodraft screen 0 0 a
python3 district_look.py nodraft screen 1 0 a
python3 district_look.py nodraft screen 0 1 a
python3 district_look.py nodraft screen 1 1 a

# 5. Look at out/d3_canvas.png at 1:1. Read out/d3_screens.json (faults per frame).

# 6. Layer mattes, 2x plate, scene folder, checks.
python3 district_look.py split        # one call per 2560 x 1440 window
python3 district_look.py up           # GPT image tiles -> out/d3_canvas_2x.png
python3 district_look.py scene        # writes page/scenes/district
python3 walkmask.py page/scenes/district
python3 district_look.py check        # -> out/d3_check.json

# 7. Play it (server on 8765 in page/, see scene-page-engine).
node tourcheck.js district > out/d3_tour.txt
node lookshots.js
```

A call whose output file exists is not made again. Delete `out/NAME_0.*` or use a new suffix
(`a`, `b`, ...) to repaint. `nodraft` matters: without it the painter also gets the older
painting at half size and returns the older painting.

## 1. The plan and the box model

- World: metres, origin at the fountain, x east, y north (uphill), z up. 73 px per metre.
- `harbour_plan.py` holds land rectangles with heights, walk zones (rectangle and height, or a
  ramp), flights of steps, houses (extent, base, wall height, roof, turn, colour, words for
  the painter) and props.
- Zones are axis-aligned rectangles. A walkway at an angle (the mole) cannot be a zone yet.
- Quay walls are dark in the model on purpose: with light walls the painter turned the water's
  edge into steps and a ledge.

Ground rules, checked by `district.py model` on the whole district:

| Rule | Meaning | Must be |
|------|---------|---------|
| A | The ground under a walk zone has the zone's height | 0 |
| B | Where two zones meet their heights agree, or something stands between them | 0 |
| C | No open drop of more than 0.5 m onto land at a zone's edge | 0 |
| D | Walkable cells where a building hides more than 80 % of a 1.8 m figure | Report it. 964 of 3740 m2 (26 %) in the plan of 10 December. Worst: west_road 335, east_road 262, alley_w 98, square 82. |

Rule D is a design question for the user. Show the picture and the numbers. Do not move
houses to make the number smaller without asking.

## 2. Painting a frame

`district_look.py screen I J` sends Nano Banana:

1. **Image 1:** the frame's box render, 2688 x 1536, with the finished pixels of earlier
   frames pasted in where they overlap ("keep this part").
2. **Image 2:** the finished inn plate (`page/img/plate_flat.jpg`) as "the standard for the
   finish". Only the finish is to be taken, not its content.
3. **The prompt** `prompts/d3_screen.txt`, filled by script with: what each blockout shape is
   (from the plan's words), how high each house's walls are, which house stands behind which
   roof, how many flights of steps and how many ships are in this frame.

What the prompt has to say, learned from rejected frames:

| Sentence in the prompt | The fault it stops |
|------------------------|--------------------|
| "Image 2 is the standard for the finish. Take only the finish, not its content." | Coarse comic paint; a copied gallery or fountain |
| Single clay tiles, single bricks, single slabs, each described | Roofs as flat stripes |
| "There are NO drawn outlines. An edge is only the meeting of two colours." | Ink lines around roofs and walls |
| "Geometry is fixed and comes only from image 1", "to the pixel" | Moved or shrunk roofs |
| Which house stands behind which roof, in words | Roofs lowered to show the house behind (overlap went from 0.68 to 0.80) |
| The counted flights of steps; pier and quay named | Invented steps and a ledge at the water |
| The counted ships and masts | A second ship |
| "Add no object on the open ground, on the steps or on the water." | Crates, kerbs, sacks, wall stubs |
| "No sun and no direction of light at all", "any painted shadow is a fault" | Cast shadows (some soft ones still come) |
| "No people, no animals, no smoke, no text." | Things that should be live |

Rules built into the script:

- Frames are painted in reading order, since each needs its west and north neighbours.
- The outer 16 px of a returned frame are not trusted (the model leaves a light line there).
- A small object (prop, boat, ship, tree) that an inner frame edge cuts and that is seen less
  than half is left for the later frame. Two frames once each painted the same ship.
- The API refuses a custom size above about 4.1 megapixels. One call per 16:9 frame is the
  unit. Thinking level `high` for frames.

## 3. Checks on a painted frame

`measure_frame` in `district_look.py`. A failed check adds one sentence to the retry prompt.
Of two tries the one with fewer faults is kept; among equals, the one with less stray paint.

| Check | Fails when |
|-------|-----------|
| Model roof area not painted as roof | above 0.08 |
| Fine detail on roofs against the inn | below 0.75 |
| Fine detail on walls or paving against the inn | below 0.75 |
| Share of ink-dark thin lines | above 1.2 % (the inn has 0.37 %) |
| Roof overlap with the model (IoU) | below 0.6 |
| Ground next to things against open ground (brightness) | below 0.88: painted shadows |
| Water edge against the model, median | above 30 px |
| Finished part repainted, mean of 255 | above 8 |
| Worst 48 px block in the finished part | above 30: something painted into it |
| Stray paint on open ground | above 4000 px |
| Stray paint on open water | above 6000 px |

These catch what was seen before. They did not catch invented steps, and there is no general
check for an invented object. Three rounds of one frame were thrown away by eye. So after
every frame: open the canvas at 1:1 next to the box render and compare thing by thing. When
you find a new kind of fault, write a prompt sentence or a check for it before repainting.

Numbers reached on the block of 10 December, as a reference: fine detail against the inn
0.97 roofs, 1.12 walls, 0.85 paving; outlines 0.52 %; roof overlap 0.685; joins 6.5 grey
levels side by side and 13.4 between upper and lower frames (stone size changes there; open).

## 4. Layers

- `split` sends each 2560 x 1440 window with a colour key of the objects that get a layer
  (`prompts/d2_split.txt`). Each layer comes back on the full canvas at 0 px offset.
- Only the alpha is kept. The layer files hold no colour; the page draws the plate through
  them. So a layer cannot show a seam, and the same mattes serve the wet and 2x plates.
- Each returned layer is matched to an object by overlap with the model. Under 0.4 the box
  outline is used. The object's core, 14 px inside the box outline, always belongs to it.
- Never use the split's background plate: it is a repaint (55 to 58 % of the frame differs).
- Write the layer list from the picture it is used on. A layer named for a thing the picture
  lacks gets invented.
- Each layer gets a proxy depth from its boxes (`<name>_depth.png`).

**Props off their box.** The painter keeps buildings on the model to a few pixels. Soft
things drift: a tree crown 0.5 m wider, a cart turned, bollards moved. The matte then says
"cart here" and the proxy depth says "cart there", and the figure is hidden in front of the
cart or blocked beside it. Fix: move and resize the prop's box in the plan until its outline
covers the painted prop, rebuild `scene`, `walkmask.py`, and check the figure on every side
of the prop in the page. Do not edit the matte or the painting. The script is `block_props.py refit`, with `audit` as its test.

## 5. Painted shadows out of the plate

`flat_shadows.py` (written on the inn corner; commands in order):

```bash
python3 flat_shadows.py measure   # finds bands by rule
python3 flat_shadows.py paint     # model calls on crops around what was found
python3 flat_shadows.py fuse
python3 flat_shadows.py paint2x
python3 flat_shadows.py carry     # writes 1x, wet and 2x plates
python3 flat_shadows.py check
```

- A painted cast shadow is a band on open ground at least 10 % darker than the paving 0.6 m
  around it, not greener, straight for at least 0.9 m, and not a strip along a wall foot.
- The model's repaint is never used directly. The old plate is multiplied by a smooth gain
  (low-passed new over low-passed old), so stones and joints stay on their pixel.
- Send crops enlarged 3 times. At plate size the model removed half and turned the rest into
  darker stones. A mask call on the whole plate returned the plate unchanged.
- `jpegpatch.py` writes the JPEG so that only changed blocks differ. A plain re-save moves
  4 % of all pixels.
- Trust the post measure (posts whose foot has a dark streak). Read the band picture by eye.
- Shadows that overlap a loop (tree, fountain) are left in, because the loop frames would
  have to follow. Backups: `out/flat_backup/`.
- The district block uses `district_block.py shadows` and `flat` instead: the same idea, run on
  the whole canvas, with wall faces and eaves measured too.

## 6. The 2x plate

- GPT image tiles through `scripts/upscale_painting.py` with `prompts/d3_gpt_up.txt`
  (`district_look.py up`; `hires_gpt.py` for the inn). Tiles of 1408 x 792 to 2816 x 1584,
  laid onto the 1x plate part by part, joined along seams, coarse colour set back to 1x.
- Raw GPT tiles come back up to 5 px off and bent; the script moves them back. After that
  1.6 % of blocks are 2 px or more off on the district, 0 % on the inn.
- Upscale only a painting that already has the right finish. On a coarse painting GPT image
  makes giant tiles.
- The 2x plate redraws small things (door ring, shutter braces). So the page shows the 2x
  plate at every zoom and never fades between 1x and 2x.
- The wet plate and the loops are carried to 2x by the page at load. Do not upscale them.
- Removing painted shadows must be done on the 2x plate itself too (`paint2x`); the 1x gain
  alone leaves a ghost at zoom 2.
- District block: no 2x plate yet. The old 12 tiles belong to the older painting and are of
  no use. The OpenAI account was empty on 2026-12-10 at 20:44 UTC. To finish: credit, then
  `block_scene.py up` and `plate2x`.

## 7. Walk area

`python3 walkmask.py <scene dir>` writes `layers/walk.json` and `walk_view.png`. Grid 0.125 m.
Five rules in order: authored blocks; box faces lower than a head above the floor; layer paint
dropped to the ground by its proxy depth; an audit that closes cells where the page could
draw the figure wrongly (more than 3 % of its pixels within 0.3 m of a matte's depth); a
minimum width of 1.4 m. Props are grown by the figure's radius plus 0.30 m, walls by 0.08 m.

- Never draw the walk area. If a place the game needs is closed, add `walk_open` (zone,
  rect, `why`) or `gates_open` to `layers.json` and run again. The overlay shows them green.
- A link without a gate at least 1.4 m wide is closed.
- Read `stats` in `walk.json`: `opened_by_hand` should stay small (inn 11 cells, district 0).

## 8. Checks on the finished scene

| Check | Command | Pass |
|-------|---------|------|
| Ground rules | `python3 district.py model` | A B C = 0 0 0 |
| All measures | `python3 district_look.py check` | Read `out/d3_check.json`; layer overlap with the model, lowest was 0.713 (boat) |
| Layers hold no colour | part of `check` | 0 layers with own colour |
| Tour | `node tourcheck.js district` | `on blocked 0`, `errors 0`. It stops at 900 samples and prints where it stepped on blocked ground |
| Eye | screenshots through `sim` | The figure on every side of every prop and behind every building edge; zoom 1 and 2; 9:00, 15:00, 18:00, night |

## Costs (measured)

| Step | USD | Time |
|------|-----|------|
| One frame call, Nano Banana | 0.20 to 0.35 | about 105 s |
| One screen, all frame rounds as run | 0.79 (4 calls on average; about 2 with today's rules) | 7 min |
| Split per screen | 0.32 | 2 min |
| 2x per screen, 5 tiles | 0.48 | 3 min at four in parallel |
| Shadow removal per screen | about 0.5 | 5 min |
| Whole district, 38 frames with land, with 2x | 45 to 60 (estimate) | 2.5 to 4.5 h painting, 35 min tiles, 1 h looking |

Log slow steps in `/home/user/game/timings.csv` (`step,name,estimate_s,actual_s,finished`).

## Paths that failed: do not try again without a new idea

- The whole district in one call, or one map cut into tiles: a false projection, no depth.
- Upscale task 2K to 8K: adds no content.
- A GPT image detail pass or a Nano Banana restyle on a coarse painting.
- Depth map, segment map, SVG walk polygon or mesh from an image model in place of the box
  model.
- Painted sun plates per hour and relight chains: replaced by live shadows on a flat plate.
- One call wider than a 16:9 frame: the API refuses it.

Numbers and pictures for each: `evidence/<track>/notes.md` and `findings_detail.md`.
