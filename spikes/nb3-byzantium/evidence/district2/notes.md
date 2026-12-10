# District from one box model (track DISTRICT)

One script builds the whole harbour district as boxes from a plan file. The overview picture, every game screen, the
depth, the layers and the walk area are cut from that one model. A block of 2 by 2 screens (5120 x 2880 px at
73 px per metre) is painted and runs in the page as scene "district block".

## What is in the model
`harbour_plan.py` holds land heights, 30 walk zones, 30 houses, walls and gates, the aqueduct, the mole, pier, jetties
and props. It has the changes of 10 December: bakery with a bread hall near the chapel, aqueduct across the north edge
with the north gate between two piers, cliff with trees and houses at the top left (no way from west gate to north
gate), mole with a wall out to the lighthouse, bigger square that reaches into the water with one stone pier and
wooden jetties, post office next to the inn. Houses are turned by a few degrees and differ in size and roof.

Ground rules, checked by script on the whole district, all 0:
- A: the ground under a walk zone has the zone's height.
- B: where two zones meet their heights agree, or something stands between them.
- C: no open drop of more than 0.5 m onto land at a zone's edge.
Self-test: a zone stretched over a flight of steps gives A 156, B 50. Links between zones are derived from the same data.

## Numbers
| Check | Result |
|---|---|
| Ground rules A, B, C (whole district) | 0, 0, 0 |
| Overview, Nano Banana: roofs on model roofs (IoU), water (IoU), largest shift | 0.76, 0.91, 2 px of 2464 |
| Overview, GPT image: same | 0.58, 0.93, 4 px of 2400 |
| Height step where screens meet | 0 m (one model; 6 zones cross a screen border) |
| Join side by side: brightness step on open ground | 6.0 grey levels at the worst line; other lines: median 1.8, largest 6.4 |
| Join above each other: same | 8.6; other lines: median 5.5, largest 28 |
| Paving detail across the joins (after / before) | 0.92 and 1.01 |
| Layers | 19, picked by rule. Overlap with the model: lowest 0.73, 15 of 19 over 0.85 (4 of those are box outlines, so 1.0 by construction) |
| Layer parts from the model call / from the box outline | 17 / 8 |
| Walk area | 16 zones, 1718 m2 free, 143 m2 blocked by objects, 0 opened by hand, 0 of 15 links closed |
| Tour | 0 samples on blocked cells, 0 errors. Full tour needs about 1200 samples; tourcheck.js stops at 500 |

## What ran how
By rule, no judgement: model, ground rules, links, overview frame and screen grid, renders, depth, which objects become
layers, the object list and step count in each prompt, zone clipping to the frame, proxy depths, matching returned
layers to objects, fallback to the box outline, walk area, all measures, the pictures.

Model call with an automatic check:
- Overview painting (1 call). Measured, no retry rule.
- Frame painting (4 frames). Checks: roofs on the model, no darkening of ground next to objects, finished part left
  alone, new paving as crisp as the finished paving, water edge. A failed check triggers one more call that names the
  fault. 3 of 4 frames needed it and passed on the second try.
- Layer split (4 calls). Each returned layer is matched to an object by overlap with the model; under 0.4 the box
  outline is used. The object's core (14 px inside the box outline) always belongs to its layer.

Needed my eye:
- First pass: the painter invented two flights of steps and a lower ledge along the water on flat ground, and made
  the stone pier wooden. No measure of mine catches this (a line detector could not tell steps from paving courses).
  Cure: quay walls dark in the model, and the prompt now counts the flights of steps and names pier and quay.
  The second pass has none of these faults.
- Small things still in the picture: a sack beside the stall that the model does not have, a faint shadow at the
  stall and at the warehouse's east wall, mooring bollards a little off their model places.
- Whether the look is gritty enough. Outlines read as drawn ink lines.
- The roof measure is weak in frames with little roof; algae disturbs the water edge measure.

## Cost and time
Track total: 6.23 USD Nano Banana (23 calls, 45 minutes of call time), 0.11 USD GPT image.
The kept block: frames 1.34 USD and 11.6 min (7 calls for 4 frames), splits 1.89 USD and 9.7 min (4 calls, run side
by side), export 1 min, walk area 11 s. Per screen: 0.81 USD, about 3 min of painting and 2.5 min of split.

Whole district at 73 px per metre: 14585 x 9755 px. 48 frames, 38 with land; 35 split windows with land, 21 with
walkable ground. Estimate: 25 to 35 USD. Painting in order takes 2.3 hours, or about 45 minutes when frames on one
diagonal run together. Splits and export add about 30 minutes. Looking at 48 frames: about 1 hour.
Not tested: style drift beyond 2 by 2, and the page with more than one block (the whole district is 142 MP).

## Open for the coordinator
- `build_gallery.py`: add `("district2", "The district from one box model")` to ORDER.
- Zones are axis-aligned rectangles. The mole's walkway runs at an angle and needs a polygon zone in walkmask.py and app.js.
- tourcheck.js: 500 samples are too few for this scene at 4 frames per second headless.
- Assumptions where the layout document is silent: the unlabeled building is a customs store, the east edge is a wall with a gate.
