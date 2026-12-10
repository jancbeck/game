# Byzantium spike: where it stands

Page: https://claude.ai/artifact/UrX5sqfA1wNDMWYxByPeDf (local: `page/index.html`).
Detail from the first rounds is in `findings_detail.md`; each test of this round has
`evidence/<test>/notes.md`.

## What changed this round (round 3)

| You reported | What the page does now |
|---|---|
| Figure shadow cut with a hard line at building shadows; too dark | Figure shadow and building shadow are combined as the darker of the two, so nothing is cut. The shadow fades 35 % towards the head and gets blurrier with distance from the feet. |
| Brazier and lantern give barely any light; light should stop at corners | Pools are about twice as wide (brazier 8 m, lantern 5.5 m). Each light is tested against the upright faces of the box model, with the ray's height, so it stops at walls and climbs steps. |
| Figure shadow should point away from the brazier | Every lit lamp casts its own figure shadow. |
| Hand lamp goes off at 5:18, too early | It fades with the darkness of the grade. |
| Pattern on ground and shingles at 6:42 | Faces turned away from the sun are dark by their normal, no longer by the depth test. |
| Outline around the tree leaves | Shadows are received by the painted outline of a prop, not by its box. |
| Moving shadows are a worry | "day runs: steps": the sun jumps once an hour and the shadows fade over 4 s. |
| Rain with sun, transitions | Weather has cloud and rain as two values that ease: clear, shower (sun and rain), overcast, rain. The ground gets wet over 12 s and dries over 30 s. |
| Puddles and wet lamp reflections | A wet plate (one model call, registered to 0.02 px) fades in; lamp, brazier, fountain and tree patches have wet versions; rings in the puddle only while it rains. |
| Splashes visible in the dark | Splashes are drawn under the grade, so they show only where there is light. |
| Zoom 2 is blurry | A plate at twice the size (GPT image tiles, 4 calls, 0.38 USD). Loops and the wet plate are carried over by script. |
| Harbour water must be a painted loop | 8 painted frames, one call, 0.10 USD. The live ripple code is deleted. |
| Harbour side walls lit wrongly | Fixed by the same normal test. |
| Door under the gallery not reachable | `walk_open` and `gates_open` in `layers.json`: authored exceptions, drawn green in the walk overlay. |
| Figure looks basic | A rigged figure with the painted man's proportions and paint, 4 clips (idle, walk, talk, pick-up). |
| Vignette | Added. |

## How much runs by rule

Per screen, in order:

| Step | How | Check |
|---|---|---|
| Box model of the place | authored (numbers in a Python file) | by eye on the overview |
| Flat plate painted on the box render | 1 model call | outline match against the box render, by script |
| Layers (what can hide the figure) and their depth | rule, from the boxes and the plate | by script |
| Walk area | rule (`walkmask.py`) | scripted tour; exceptions like a door are authored |
| Shadows, night, lamps reach, weather, splashes | rule, live in the page | none needed per screen |
| Wet plate | 1 model call | registration by script, look by eye |
| 2x plate | 4 model calls | moved pixels by script; small redrawn details by eye |
| Loops (tree, fountain, fire, water) | 1 call each | frame change and loop step by script, look by eye |
| Lamp positions | rule, from the loop patch and the box under it | by eye once |

So per screen: authoring the boxes, about 8 to 10 model calls (about 1 to 1.5 USD), and an eye on four pictures.

## The district from one box model

`harbour_plan.py` and `district.py` build the whole district as boxes, with the map changes of 10 December. The overview
picture, the game screens, depth, layers and walk area are all cut from that model. A block of 2 by 2 screens
(5120 x 2880) is painted and runs in the page as "district block". Each screen is one command, no hand edits.
Details and numbers: `evidence/district2/notes.md`.

- Height step where screens meet: 0 m, since there is one model. Brightness step at the joins: 6 and 8.6 grey levels.
- Ground rules (zone height, zones meeting, open drops) on the whole district: 0 faults.
- Walk area: 1718 m2 free, 0 cells opened by hand, 15 of 15 links open. Tour: 0 samples on blocked cells, 0 errors.
- 3 of 4 screens failed an automatic check on the first call and passed on the second.
- The first pass invented steps and a ledge at the water. No measure caught it; an eye did. Fixed in the model
  (dark quay walls) and the prompt (counted flights of steps), then repainted.
- Still wrong: a sack the model does not have, bollards a little off, ink-line outlines, and it may be too clean.
- Per screen: 0.81 USD, about 5.5 minutes. Whole district (48 frames, 38 with land): estimate 25 to 35 USD,
  2 to 3 hours of machine time, about 1 hour of looking. Style drift past 2 by 2 is not tested.
- Open: zones are rectangles, the mole's angled walkway needs polygon zones. The page has not run more than one block.

## Round 4: the look, and page fixes

**District block, repainted** (`district_look.py`, `evidence/look/notes.md`). Nano Banana paints each screen again
from the box model with the finished inn plate as the standard for the finish. The first painter had matched a blurred
overview, which is why it came out coarse. A GPT image detail pass on the old block and a Nano Banana restyle of the
old block both failed (giant tiles; comic lines stay).

| Measure against the inn (1.00) | Before | Now |
|---|---|---|
| Fine detail, roofs | 0.61 | 0.97 |
| Fine detail, walls | 1.00 | 1.12 |
| Fine detail, paving | 0.74 | 0.85 |
| Ink-dark outlines on walls (inn 0.37 %) | 2.57 % | 0.52 % |

- Ship drawn twice: two frames each painted the ship at their shared edge. Rule now: a small object cut by a frame edge
  and seen less than half is left to the later frame. Warehouse wall and roof: two calls with different finish; every
  frame is now measured on roofs, walls and paving.
- Worse than before: join between upper and lower frames (13.4 grey levels, was 8.6; stone size changes), roofs on the
  model 0.685 (was 0.714). The hardest frame took four rounds; three were thrown away by eye (invented kerb, crates,
  a third ship). There is no general check for invented objects.
- No 2x plate: the OpenAI account ran out of credit after 12 of 20 tiles. The upper 64 % exists and matches the inn's
  2x plate (0.98 / 1.06 / 0.94). To finish: add credit, then `python3 district_look.py up`, `scene`, `check`.
- Rule D, walk area hidden more than 80 % behind buildings: 964 of 3740 m2 in the whole district (26 %). Worst:
  west_road 335, east_road 262, alley_w 98, square 82. Picture `evidence/look/18_rule_D_hidden_walk_areas.jpg`.
- Whole district estimate now 45 to 60 USD with 2x (was 25 to 35 without).

**Painted shadows out of the inn plate** (`flat_shadows.py`, `evidence/flat/notes.md`). Post and awning streaks are
gone in the 1x, 2x and wet plates; 0 pixels changed outside the mask; backups in `out/flat_backup/`. Still painted in:
the tree's shadow and the fountain's rim (their loops would have to follow), brace shadows on the wall under the gallery.

**Page.** Crossing between walk areas follows the straight line where ground is free and level (dots are the
fallback). The round contact shadow shows only without sun or lamp shadow and hides with the figure. A lamp throws one
long shadow, not one per leg. Moving sun: ten-minute slices built at full quality over several frames and faded in.
Zoom is smooth and has "whole place". Old harbour water at half speed with faded frames; its loop still ends at the
boat (scene retired).

## Round 5: the block as one scene

Notes and pictures: `evidence/block/`. Gallery section "The district block as one finished scene".

| You reported | What is true now |
|--------------|------------------|
| Shadows painted on objects and buildings | Measured and taken out by rule: 62.6 m2 on the ground before, 1.56 m2 now |
| The man stuck in the cart | The cart's matte had been its own box. Now every matte is cut from the paint, every prop's box follows the paint, and a test puts the figure on every free cell around every prop: 0 wrong cells (31 at the old cart) |
| Joins sometimes noticeable; "uneven method" | All six frames by one method with a 640 to 720 px overlap. One line at the upper join still steps by 13.5 grey levels |
| The inn in the block lacks the outside stair | Stair and gallery are in the plan and walkable |
| Shadows vanish and come back when the time moves | A true dissolve between two full shadow pictures |
| Old-harbour water seam | Softened in the old scene. The block has its own water loop up to the shore |
| No loops in the block | Fountain, tree and all water are painted loops |

Open: no 2x plate for the block (the OpenAI account was empty again at 20:44 UTC), no wet
plate, no lamps. The tree's mesh shadow still falls on its own planter in the inn corner.

## What to look at

1. Walk to the brazier at night with the hand lamp off: shadow away from the fire, light stops at the stair wall.
2. Weather: shower at 16:00, then rain at 21:00, then clear and watch it dry.
3. Day runs: steps, from 15:00.
4. Zoom 2 on the cart and the inn wall.
5. Harbour, two screens: the water.
6. Scene "district block": walk from the stall up the steps and out on the pier; gallery section on the district.
7. The figure walking and standing; gallery section "The painted man as a rigged 3D figure".

## What failed or is open

- The rigged figure is the old commander's body re-dressed: clothes are paint except cloak and skirt, the cloak does not swing, arms swing wide in the walk. `player.glb` and `tam.glb` did not arrive. A true mesh of the painted man needs TRELLIS.2 on the Mac, which needs two gated models accepted on Hugging Face: `facebook/dinov3-vitl16-pretrain-lvd1689m` and `briaai/RMBG-2.0`.
- The 2x plate redraws small things (shutter braces, door ring): 13.5 % of pixels differ by more than 24 of 255. Nothing moved.
- Water frames were painted at 0.65 of plate size, so the water is soft at zoom 2. Some strokes stay in place.
- The wet plate has a reflection of the cart wheel painted in. Wet reflections of the lamps are modest.
- The lantern's light ends in a hard line at the door frame next to it.
- Harbour join: the step and the merged post office are in the painting; not repainted. The district test replaces that scene.
- Frame rate in a real browser not measured by me.
- The artifact host does not serve `.glb`; the figure ships as base64 in `figure/character.glb.json`.

## 3D props from the paintings (test on the Mac)

Model: TripoSR, about 4 s per prop on the Mac. TRELLIS.2 could not run (two helper models are gated and the account was refused).

| Prop | Outline match | Height, mesh / box | Shadow match with the painted shadow, mesh / box |
|---|---|---|---|
| Tree | 0.82 | 6.1 m / 6.4 m | 0.68 / 0.84 |
| Fountain | 0.88 | 3.0 m / 2.3 m | 0.07 / 0.55 |
| Cart | 0.80 | 2.5 to 2.9 m / 1.3 m | 0.14 / 0.37 |

The model does not know the picture is taken from 38 degrees above: the fountain comes out leaning 45 degrees, the cart 2.4 m thick. Boxes beat the meshes for shadows on all three props. A mesh is worth a second look only for trees, where it gives a leafy shadow edge.

The Mac folder `spikes/nb3-mesh/` holds 18 GB (15 GB of it unused TRELLIS.2 weights).

## Money

Nano Banana 3: 41.66 USD of the 50 USD cap (`ledger.csv`); round 5 took 5.74 of it. GPT image: 2.45 USD by the script's estimate (`gpt_ledger.csv`).
