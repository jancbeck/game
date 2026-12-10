# Depth, walk map and occlusion from a painting

> Older pipeline (first harbour in Godot, stopped 2026-12-06). The current method takes depth and walk area from a box model and paints loops as flipbooks: see `painted-scene-pipeline` and `painted-loops-and-weather`. Read this file only when working on `game/locations/harbour`.

The painter adds barrels, widens a trough and moves ropes, so the blockout's depth and masks
do not match the picture. The game's depth is read from the painting, and the walk map and
the click areas follow from it. Read "Verdict of the harbour" in [../SKILL.md](../SKILL.md)
first: this chain passes its own checks and still fails in play.

## Contents

- Ways to get depth, and their results
- The depth steps
- Walk map, click areas, water
- The two occlusion checks
- What the checks do not catch

## Ways to get depth, and their results

| Way | Result |
|-----|--------|
| The blockout's depth as it is | Wrong wherever the painter moved or added a thing. Figures are cut by outlines that are not in the picture. |
| gpt-image draws a depth or height map | Right shapes and order, not metric (0.76 correlation with the real heights). |
| One standing board per object of the gpt-image object map, at its ground line | Outlines a median 3.0 px off the paint. Sloped things such as roofs are wrong. |
| Depth Anything V2 Small on the plate, fitted to the blockout's metres | Outlines 1.2 px off, roofs right after `in_front`. This is the built way. |

Depth Anything V2 Small is Apache-2.0. The Base and Large weights are non-commercial.

## The depth steps

`scripts/depth_model.py` runs the model on 1280 px tiles of the 2x noon plate, 640 px apart,
so every pixel has four readings (56 tiles, about 40 s, `uv run` through the GPU queue).
`scripts/painted_depth.py` turns them into metres and stores `assets/depth.f32` at the plates'
size. The model gives the outlines; the blockout gives the metres.

1. **Fit per tile.** A monotone curve from the model's values to the blockout's depth, then
   the remaining difference taken off from coarse to fine (`FIT_ROUNDS`). The model bends by
   metres across a tile.
2. **Blend tiles by trust.** Trust is how well a tile agrees with the blockout on flat
   surfaces around a pixel, never at outlines. One tile now and then reads a roof corner 5 m
   off; its neighbour reads it right.
3. **`in_front`.** Where painting and blockout both show a thing, the painting is never the
   farther one. The model reads the far slope of every roof metres too low, and a figure
   behind the house would show over the roof. The shift travels along the painted surface in
   8 px steps, also onto paint outside the blockout's outline.
4. **Snap.** Ground within 0.25 m of its plane, patches that never rise over 0.6 m and water
   snap to their plane.

Look at a height map of the whole picture after every change. The roof errors of steps 2 and
3 did not show in the edge metric; a height map showed them at once.

Tried and dropped, with the reason:

| Idea | Result |
|------|--------|
| Sharpen every outline of the final depth to one step (`crisp`) | Edge distance rises to 1.8 px. `crisp` is used for the walk map only. |
| Snap depth jumps to the nearest colour edge | 2.0 px and speckle. |
| Weight tiles by agreement per pixel | Pulls outlines to the blockout's. |
| More fine fit rounds | No gain. |

**Things on a rope.** A model cannot know how far back a washing line hangs. `HANGING` in
`harbour_assemble.py` lists the rope (two ends in picture px, height in metres, how far the
things hang down); objects under it become a board over the rope's ground line. The result
still plays wrongly: do not paint hanging things over a walk area.

## Walk map, click areas, water

- **Walk map** (`painted_masks.paint_walk`). A thing is every pixel more than 0.25 m off the
  ground's plane. A cell is blocked when surface points of things between 0.5 m and 1.8 m
  (`OBSTACLE_M`) lie over it, and free where bare ground is seen. The walk map reads the depth
  with every outline as one step and leaves out pixels on a jump (`steady`): the model ramps
  between two surfaces, and a ramp pixel floats in the air. `keep_showable` removes every cell
  where the game's depth cannot show a figure.
- **Known faults of this walk map.** Solid things under 0.5 m (a bench, a cart's bed, a pile)
  are walkable. A patch of ground the model reads as a thing is blocked and cuts the figure.
  The next scene takes its walk area from a drawing and its obstacles from the object map.
- **Click areas.** The id map, limited to painted things, with holes inside an object filled.
- **Water.** Where the mask is blue, the blockout has water, and the paint has no rope or
  rigging.
- **Stand points** move to the nearest walkable cell whose ground the player can see.
- **Crowd points** in `crowd.json` are hand data. After the walk map changes, `game.py check`
  names the ones to move.

## The two occlusion checks

The game hides a figure's pixel where the picture's depth is nearer than the figure.

- **Outlines** (`painted_depth.edge_check`, inside the assemble step). For every jump in
  depth, the distance to the strongest colour edge of the painting. The build stops when the
  median is over 1.5 px of the 2x plate.
- **Figures** (`scripts/occlusion_audit.py`). A figure on every walkable point of a 0.75 m
  grid, one cell in from the walk map's edge. It counts pixels hidden by a surface less than
  0.12 m in front (the figure stands in the thing) and specks hidden or shown alone
  (`painted_masks.wrong_px`, the same count `keep_showable` uses). It exits with 1 when a
  point has more than 60 such pixels and draws `renders/harbour/occlusion.jpg`.

## What the checks do not catch

Both checks compare the depth with itself or with the paint's colour edges. Neither knows
what a pixel really is. They pass when

- the depth shows a thing on bare ground, because the walk map then blocks that ground;
- a low solid thing is walkable, because the figure's pixels there are consistent;
- an outline is 2 px wide of the paint on a long roof edge, because the median is still low;
- a hanging thing is placed at the wrong distance.

Only a recording of the figure at the place shows these.
