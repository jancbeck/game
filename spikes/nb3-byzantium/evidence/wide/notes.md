# Track WIDE: a second screen next to the inn corner

22 calls, 2.33 USD (names `wide_*` in `ledger.csv`). Script: `wide.py` (+ `wide_layers.py`).
Result: `page/scenes/wide/`, a world of 5120 x 1440 px, same camera as the inn corner.

## What was built

- Box model: the inn corner plus a quay to the east. New: the whole post office, a storehouse,
  crates, a stone beacon, three bollards, a moored boat, a quay wall and water 1.2 m below the
  quay. 18 objects, 1232 faces. The left half's depth equals the old scene on every pixel.
- Walk zones `quay_south` and `quay`, linked to `square`. A figure can walk from the fountain
  to the water's edge.
- Plate, shadowless, 5120 x 1440. The left screen is `out/flat_a_0.jpg`, unchanged except for
  the post office (see below).
- 14 layers: 8 old ones copied, 6 new from one split call (0.45 USD, 133 s).

## The seam test

The join is at px 2560. Measure: the grey step between the 8 columns left and right of the
join, on ground pixels, and the share of ground rows with a step over 12 of 255.

| Method | Step at the join | Rows over 12 at the join | Elsewhere in the same picture | Calls, cost |
|---|---|---|---|---|
| a: right screen alone, left plate as style reference, hard join | 26.0 | 77 % | step 1.3 typical, 26 % of rows | 1, 0.16 USD |
| b: frame shifted 640 px left, kept strip, cross-fade | 35.7 | 79 % | 1.4, 7 % | 1 of 2, 0.21 USD |
| c: one call for the whole 5120 x 1440 | failed | | | 0 USD |
| t: as b, but objects cut by the border are painted anew | 4.5 | 20 % | 1.6, 15 % | 2, 0.32 USD |

- **a fails at the join.** Style and palette match well, but nothing lines up: the post office
  gets other windows, another wall and a second group of amphorae.
- **b fails for one reason.** The model keeps the strip (it changes kept pixels by 1.4 of 255
  on average) and continues the ground well. But the old painting had drawn the post office
  corner about 170 px lower than the box model, because the old frame cut the building and
  nobody saw its whole shape. The new part follows the box model, so the wall has a step.
- **c is not possible.** The API refuses 5120x1440 and 4096x1152 ("resolution is outside the
  supported size range"). One call per 16:9 frame is the unit.
- **t works.** Rule: an object that the border of the painted area cuts is shown as blockout
  again in the next frame and painted whole. Trusted pixels are never changed. The outer
  16 px of a generated frame are not trusted either, because the model left a light vertical
  line at the frame edge in the water (seen in the first try of step 2).
- Left over in t: the model joined the new wall to the old small pier with a piece of wall
  and a paving edge that the box model does not have (px 2300..2700, y 1180..1350). It reads
  as a plinth. The ground right of the join is lighter than left of it (mean 148 against 124):
  a slow change of tone, the old corner is dirtier.
- The right screen is not fully flat: the east walls are darker and there is a faint shadow
  left of the storehouse.

## Layer split of the right part

Frame of the split: px 2200..4760, so the post office is whole. IoU of each matte with the
boxes: post office 0.92, storehouse 0.94, crates 0.97, beacon 0.83, bollards 0.83, boat 0.77
(the boat is painted rounder than its box and has ropes). All six came out clean
(`07_layer_split_right_part.jpg`).

## Harbour water loop: failed

Three tries with the chain method, 16 calls, 0.99 USD:

| Try | Patch | Water change frame to frame | Still parts |
|---|---|---|---|
| 1: fountain wording, thinking minimal | 1024 x 1440 | 0.9 of 255 | 2.1 |
| 2: "every ripple travels 8 px", thinking medium | 1024 x 1440 | 0.9 | 2.1 to 2.9 |
| 3: same wording, small patch at double size | 640 x 512 | 0.75 | 2.2 |

The model returns the input. The water changes less than the JPEG noise of the stones. The
fountain had jets and rings to move; open calm water has no feature the model picks up.
No loop is delivered (`anim/anim.json` is an empty list). Open water needs another tool:
a moving ripple layer in the page, or a video model.

## What the page loads

`scenes/wide/geo/scene.json` (size, camera, objects, zones, links, faces, `water`),
`geo/depth.png`, `img/plate_flat.jpg`, `layers/layers.json`. In `layers.json` every layer has
`h` as before (pixel height of the crop) and a new `height_m`: the height in metres of a prop
on walkable ground, else null. There is no `solid` entry and `suns` is empty.
