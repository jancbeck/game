# District side test: one map of the whole harbour district, then "upscale"

Question: can we generate the whole harbour district as one picture and then get game screens
out of it by upscaling? Model: `gemini-nano-banana-3`. All calls are in `ledger.csv` with the
prefix `district_`. Outputs are in `out/district_*`. Date: 2026-12-09.

Numbers used: one game screen is 2560 x 1440 px at 73 px per metre (35 m x 19.7 m on the picture
plane). The district is about 165 m wide with margins. A 2K picture of it (2720 x 1530) has
about 15 px per metre. A game screen is then a window of 522 x 294 px in the 2K picture.

## Short answer

- **One map from a plan: works.** The model places all 16 buildings, the roads, the piers, the
  breakwater and the fountain where the plan has them, to about 3 m. Cost: 0.10 to 0.13 USD.
- **The upscale task (2K to 8K) gives no new detail.** It keeps the geometry to the pixel and
  draws clean, sharp lines, but it adds nothing: walls stay flat washes. It also redraws unclear
  small things as something else. It is a clean enlargement, not a game background.
- **8K by generation gives no new detail either.** An 8K edit ("repaint with more detail") and
  an 8K generation from the plan both hold about as much content as a 2K picture.
- **Generative zoom of a screen-sized crop: works well.** A 522 x 294 px crop repainted at
  2560 x 1440 keeps every building where it was (offset 0 to 1 px) and adds real detail. Cost:
  about 0.10 USD per screen.
- **Two zooms do not agree in their overlap.** Shapes and positions agree to the pixel. The
  detail does not: other roof tiles, other cracks, and in one case another awning (red cloth in
  one screen, tan sackcloth in the other). A feathered seam hides this in a mosaic. Two separate
  screens that show the same shop would show two different shops.
- **Giving the neighbour as a reference fixes the overlap but breaks the rest of the screen.**
  The overlap then matches, but the newly painted 70 % comes out coarser, so there is a visible
  quality step inside the screen.

## What I ran

| Call | Prompt file | Input | Size | USD |
|---|---|---|---|---|
| `district_t1_a`, `district_t1_b` | `prompts/district_t1_plan.txt` | `out/district_plan.png` | 2K 16:9 | 0.13, 0.10 |
| `district_t1_c` | `prompts/district_t1_plan_blockout.txt` | plan + `out/district_blockout.png` | 2K 16:9 | 0.12 |
| `district_t2_up4k`, `district_t2_up8k` | (empty, `task='upscale'`) | `district_t1_a_0.jpg` | 4K, 8K | 0.11, 0.34 |
| `district_t3_zoom_inn`, `district_t3_zoom_west` | `prompts/district_t3_zoom.txt` | `out/district_t3_crop_inn.png`, `..._west.png` | 2560x1440 | 0.09, 0.12 |
| `district_t4_zoom_west_ref` | `prompts/district_t4_zoom_ref.txt` | west crop + finished inn screen | 2560x1440 | 0.11 |
| `district_t4_zoom_west_prefill` | `prompts/district_t4_zoom_prefill.txt` | `out/district_t4_prefill_in.png` | 2560x1440 | 0.11 |
| `district_t2_repaint8k` | `prompts/district_t2_repaint8k.txt` | `district_t1_a_0.jpg` | 8K 16:9 | 0.39 |
| `district_t1_native8k` | `prompts/district_t1_plan.txt` | `out/district_plan.png` | 8K 16:9 | 0.40 |

Money: 11 calls, 2.03 USD in total for this side test (cap 7 USD). A 12th call failed with
HTTP 402 (no credit left on the API account) and cost nothing.

All generations used `thinking='high'`. Scripts: `district_plan.py` (plan and box blockout),
`district_overlay.py` (plan footprints over a painting), `district_measure.py` (colour
difference, offsets by phase correlation), `district_evidence.py` (the JPEGs in this folder).

## Test 1: plan obedience

Input: a top-down plan drawn from the tables of `harbor-district-layout.md`
(`01_plan_given_to_model.jpg`). I drew the unlabeled building as "STORE 3" and the east edge as
a wall; both are open questions in the layout doc. Candidates A and B got the plan only.
Candidate C also got a box model of the district in the game camera.

To score, I fitted a parallel camera to each painting (fountain, north gate, west end of the
shops) and drew the plan footprints over it (`02_...`, `03_...`).

| Element | A (plan) | B (plan) | C (plan + boxes) |
|---|---|---|---|
| Piers (4) | yes, right place; stone steps added between them | yes | yes |
| Quay | yes | yes | yes |
| Breakwater | yes, right start and curve; pushed about 9 m north to fit the frame | same | exact |
| Lighthouse | yes | yes | yes |
| Square | yes | yes | yes |
| Fountain | yes, in front of the inn | yes | yes |
| Warehouse 1 | yes | yes | yes |
| Warehouse 2 | yes | yes | yes |
| Unlabeled building (store 3) | yes | yes | yes |
| Narrow lane | a gap is there, about 4 m wide, reads as open ground | same | gap about 3 m |
| West road | yes | yes | yes |
| Trade shops (10) | yes, 10 fronts | yes, 9 to 10 fronts | merged into 3 long houses, about 9 awnings |
| West gate | wall with towers, the road passes; no arch to see (it is edge-on) | arched gate, turned 45 degrees so the arch shows | arch in the wrong wall, north of the road |
| Back alley | visible | visible | hidden behind the shops |
| Tavern | yes, small, right place; half-timbered | yes | yes, half hidden |
| Housing, small | yes | yes | yes |
| Housing, large | yes | yes | yes, runs into the inn |
| Bathhouse | yes, domes, yard with woodpile | yes, about two thirds of the size | yes |
| Inn | yes, on the corner, gallery, faces the square | yes | yes, other look (arcade) |
| North road | yes, edges parallel | yes, narrows uphill (perspective) | yes, narrows a little |
| North gate | yes | yes | yes |
| Post | yes | yes | yes |
| Stables | yes | yes | yes |
| East road | visible | visible | mostly hidden behind the harbour office |
| East gate | tower, the road passes | arched gate, turned | tower, no arch to see |
| Harbour office | yes; door faces the water, not the square | yes | yes; no door |
| Coppersmiths B (2 rows) | yes | yes | yes |
| Coppersmiths A | yes | yes | yes |
| Chapel | yes, dome, top of the north road | yes | yes |
| East edge | wall and slope | wall | zigzag wall, as drawn |

Named buildings present and in the right neighbourhood: 16 of 16 in all three. East-west
positions in A are within about 3 m of the plan (2 % of the width).

Invented by the model (not in the plan):
- A: a group of about six houses with a yard in the empty north-west corner, inside the wall.
- A, B, C: a crenellated wall with towers around the district; beach at the ends; the city
  outside.
- A, B, C: a half-timbered tavern that looks north European.
- A, B: hard cast shadows. The prompt asked for soft even light.
- B: smoke from the workshops.
- B, C: the city outside the wall is drawn in another, rotated view. B also has some perspective
  inside the district. A is the only one that is a clean parallel view.

Not obeyed because not asked: which way doors face. The prompt did not say it.

Two limits that matter:
1. **The model cheats on depth when it gets only a plan.** In A and B every street is visible.
   In a true 38 degree view an 8 m high row of shops hides about 10 m of ground behind it. C,
   which follows the box model, shows this: the back alley and most of the east road are gone.
   A and B draw buildings lower and shallower than they are, so that the streets stay readable.
   That is good for a map. It is not a consistent 3D projection, so depth and occlusion taken
   from a real blockout will not fit A or B.
2. **The style is not the style we asked for.** All results are line-and-wash illustrations with
   dark outlines. They are not gouache with wide strokes. The prompt text did not change that.

A is the best one and is the base for tests 2 to 4.

## Test 2: upscale for real detail

2K to 8K in one step was accepted (32 s, 0.34 USD). Result: 10880 x 6120 px, exactly 4x, which
is 60 px per metre. 2K to 4K also works (0.11 USD).

I cropped the inn corner at 2560 x 1440 from the 8K result and compared it with the same region
of the 2K picture enlarged 4x with Lanczos (`04_...`, `05_...`, both at 1:1).

| Measure | Result |
|---|---|
| Geometry against the 2K picture | offset 0 px in all 24 blocks of the whole picture |
| Mean colour | unchanged (146.7/128.0/106.4 against 146.8/127.7/106.3) |
| Fine detail energy (crop) | 0.61 Lanczos, 2.11 upscale: sharper edges |
| New content | none |

What the eye sees:
- Lines are crisp. Edges of roofs, posts, balusters and kerbs are clean.
- Nothing is added. Plaster is a flat wash. A door is a brown rectangle with three lines. There
  are no tiles on the roofs, only the stripes of the 2K picture, drawn sharper.
- Brush texture of the 2K picture is smoothed away. The result looks like a vector cartoon.
- Small unclear things are redrawn as something else: the handcart under the inn's gallery
  became two barrels on a rack; sacks in a shop became barrels. So "upscale skips generative
  edits" is only true for large shapes.

Verdict: the upscale task is a faithful, clean enlargement. It does not turn a 15 px per metre
map into a 73 px per metre background. At game zoom the screen looks empty.

## Test 2b: 8K by generation instead of by upscale (extra)

Two more ways to get an 8K district, one call each (`06_t2_8k_three_ways_vs_zoom_1to1.jpg`):

| Route | Accepted | Geometry | Detail at 1:1 |
|---|---|---|---|
| 8K edit of A with the text "repaint with much more fine detail" (`district_t2_repaint8k`) | yes, 10880 x 6120, 69 s, 0.39 USD | offset 0 px against A in 23 of 24 blocks | same as the upscale task: sharp lines, flat washes, no tiles. About 11 levels darker than A. |
| 8K generated from the plan (`district_t1_native8k`) | yes, 10880 x 6120, 72 s, 0.40 USD | obeys the plan again (all 16 buildings) | a small painting enlarged: wide soft strokes, a window is two dark blobs. The inn is drawn in a three-quarter view, so the parallel camera is lost. |

So all three 8K routes give 8K pixels with about 2K worth of content. The model does not paint
more things when the canvas gets bigger. It paints more things only when the subject fills the
frame, as in the zoom of test 3 (bottom right in the picture).

## Test 3: generative zoom of one screen

Input: the 522 x 294 px window of the inn corner, cut from the 2K district and enlarged 3x.
Prompt: same place, same camera, add detail, keep clause. Output: 2560 x 1440
(`07_t3_zoom_inn_input_vs_output.jpg`). The same was done for the window to the west, which
overlaps the first by 30 % (157 of 522 px; the last two shops and the corner of the inn).

| Measure | Inn screen | West screen |
|---|---|---|
| Offset against the source, 12 blocks | 0 to 1 px (of 2560) | 0 to 1 px |
| Mean absolute colour difference to the source (at 2K scale) | 11.0 | 12.3 |
| Mean colour shift | darker and warmer by about 4 to 7 levels | same |
| Fine detail energy | 0.33 source, 3.98 zoom | 0.41, 4.07 |

What the eye sees:
- Buildings, roofs, roof directions, posts, windows, doors, awnings and the fountain stay where
  they were. This holds very well.
- The detail is real and at the right scale: single roof tiles, cracked plaster with brick
  under it, turned balusters, planks and a latch on the doors, a two-wheeled cart, joints in
  the paving. The inn door is about 130 px high, which is 1.8 m at 73 px per metre.
- Some invention: the west screen got a wall fountain in the back alley where the source had a
  small round blob. The cart under the gallery now sticks out into the square.
- Pasted back into the 2K district at small size, the zoom sits in place. It is a little more
  saturated and richer than its surroundings, so the rectangle can be found, but no edge is
  broken (`10_...`).

Overlap of the two screens (`08_t3_overlap_same_place_painted_twice.jpg`):
- Offset between the two paintings of the same place: 0 px (one block 2 px).
- Mean absolute colour difference in the overlap: 15.1. For comparison, each zoom differs from
  the soft source by 16 to 17. So the two zooms are as far from each other as each is from the
  blur.
- Same shapes, other detail. The roof tiles have another pattern. The plaster has other cracks.
  The windows of the pink shop have bars in one screen and none in the other. The awning of the
  pink shop is red cloth in one and tan sackcloth in the other.

Seam (`09_...`): a hard cut between the two screens shows only on a close look, because all
edges line up. A 300 px feather hides it. So a mosaic of independent zooms is possible if each
place is shown by one tile only.

## Test 4: can the neighbour be made to agree?

Two ways to paint the west screen so that it agrees with the finished inn screen:
- **Reference:** image 2 is the finished neighbour; "paint the shared part exactly as in image 2".
- **Pre-fill:** the finished pixels of the neighbour are pasted into the right 30 % of the
  input; "keep them pixel for pixel, finish the rest".

| West screen | Colour difference in the overlap | Offset | The other 70 % |
|---|---|---|---|
| independent (test 3) | 15.1 | 0 px | sharp, single tiles |
| with reference | 9.0 | 1 px in x and in y | coarser: striped roofs, thick wobbly lines |
| pre-filled | 2.3 | 0 px | coarser still: stays close to the blurred input |

(`11_...` shows the overlap, `12_...` shows the step in quality at 1:1.)

The overlap can be forced to agree. With pre-fill it is the same picture. But in both variants
the newly painted part of the screen is clearly worse than the independent zoom of test 3. The
model keeps the soft input too closely and does not paint single tiles any more. The screen
then has a visible border between the copied part and the new part. The seam has moved from
between the screens to inside the screen.

One try each. This may be fixable with another prompt, but it is not solved here.

A third try was prepared (`prompts/district_t4_zoom_ref2.txt`: the finished screen as image 1
"sets the finish", the crop as image 2 "is only a layout sketch"). It did not run: the API
answered HTTP 402, "prepayment credits are depleted". Nothing was charged. It is the next thing
to try when the account has credit again.

## What works, what fails

Works:
- A plan with labels as image 1 gives a district with every building in place. Good for a
  design map, a mood overview and an in-game map.
- A screen-sized crop of that map can be repainted at game resolution with real detail and no
  drift in position.
- Independent screens line up to the pixel, so they can be joined with a feathered seam.

Fails:
- The upscale task does not add detail. 2K to 8K is not a route to game backgrounds.
- Detail is not stable. The same shop painted twice is two different shops. Screens that
  overlap can not be used as separate rooms that show the same building.
- Forcing agreement with a reference lowers the quality of the rest of the screen.
- The map from a plan alone is not a true projection. Depth, walk areas and occlusion from a
  3D blockout will not fit it.
- The style stays line-and-wash. It does not become gouache with wide strokes by prompt.

## What I would do in a game pipeline

1. Use the one-map picture as a concept map of the district, not as the background. It is
   cheap (0.13 USD) and it obeys the plan.
2. Build screens from a blockout in the true camera (as the main track of this spike does) if
   figures must walk behind buildings. Use the district map as the colour and mood reference.
3. If the whole district should be one scrolling picture: cut the map into windows that do not
   show the same thing twice, zoom each one alone (about 0.10 USD and one minute per screen;
   about 25 to 30 screens for the district), and join them with feathered seams placed on
   building edges or plain paving. Every place then has one owner.
4. Do not use the upscale task for more than a clean 2x of a finished screen.
5. Fix the facts in the prompt before the zoom (door sides, awning colours, what an unclear
   blob is). The zoom decides everything that the small crop leaves open.
