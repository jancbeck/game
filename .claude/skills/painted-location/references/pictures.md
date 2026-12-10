# Pictures: what gpt-image draws, plates, upscaling, extending

> Older pipeline (first harbour in Godot, stopped 2026-12-06). The current method takes depth and walk area from a box model and paints loops as flipbooks: see `painted-scene-pipeline` and `painted-loops-and-weather`. Read this file only when working on `game/locations/harbour`.

## What gpt-image can draw from a painting

Tested with `gpt-image-2.6-sunburst`, edits at 2560 x 1440 and 2560 x 2880.

| Product | Result | Used for |
|---------|--------|----------|
| Mask (black ground, blue water, white things) | Sits on the painted pixels, thin ropes included. It sometimes marks wheel tracks as things; `painted_masks.drop_streaks` removes them. | Water, ground |
| Id map (flat colour per named object) | Sits on the painted pixels | Click areas |
| Object map (a different flat colour for every separate thing) | Sits on the painted pixels, down to single jars. It marks puddles blue; they count as ground. | Clips, puddles; the source for obstacles in a next scene |
| Relight of the base painting for another hour | Right light, but other brush strokes, and small things move by a few pixels | Light only, through `relight_plates.py` |
| Night with every lamp lit (input: the night plate and a copy with an orange dot on each lamp) | Plausible light pools | Lamp layers |
| Upscale of a 1408 x 792 part to twice the size | Faithful: nothing moves, edges and textures become crisp. The tile lies a few pixels off the original. | Zoom |
| Outpaint with a blockout below the painting | Keeps the blockout's scale and the painting's style; the join is invisible after `compose.py join` | Larger scenes |
| Outpaint without a blockout | Right style and projection, but buildings come out too small | Not used |
| Depth map, height map | Not metric | Not used |

## Plates per time of day

gpt-image relights the base, but its relit picture has other strokes. Mixing two relit
pictures shows double edges. `scripts/relight_plates.py` takes only the light from the relit
picture: the ratio to the base, smoothed inside each surface and kept sharp at object edges
and cast shadows, multiplied onto the base. Every plate then has every stone on the same pixel.

`scripts/plate_register.py measure <ref> <other...>` reports how far two paintings are apart,
block by block.

## Upscaling

`upscale_painting.py <in.png> <out.png>` cuts a painting into overlapping tiles of 1408 x 792
and has gpt-image repaint each at 2816 x 1584. A repainted tile does not lie on the original:
the harbour's tiles were 5 px too high and drifted by up to 8 px inside a tile. Blending such
tiles shows everything twice. So the script

1. slides each tile onto the original (one shift per tile, then one per 256 px block),
2. joins neighbours along the path of least difference through the overlap, 1.5 px soft, and
   never blends,
3. sets the low frequencies back to the original's so colour and light do not change,
4. stops when more than 1 % of the overlaps still join differing tiles, or when more than 10 %
   of the result's blocks lie 2 px or more off the original.

Only the base painting is upscaled. `--work <dir>` keeps finished tiles, so a second run
repaints only the missing ones; without the folder every tile is paid for again.

```bash
.venv/bin/python scripts/upscale_painting.py concept-art/harbour/v7/base.png concept-art/harbour/v9/up2/base.png --work concept-art/harbour/v7/up/base
.venv/bin/python scripts/relight_plates.py concept-art/harbour/v7/base.png concept-art/harbour/v7/2_noon.png \
    concept-art/harbour/v8/2_noon.png --fine concept-art/harbour/v9/up2/base.png concept-art/harbour/v8/up2/2_noon.png
```

The assemble step uses the plates in `v8/up2` when they exist. The game draws no sharpening
filter; the detail is in the paintings. Masks and lamp layers are at the picture's size, the
depth at the plates' size. `background.gdshader` multiplies the lamp light by the plate's
finest detail; the lamp light still reads as blurred (see the verdict in
[../SKILL.md](../SKILL.md)).

## Extending a picture downward

The harbour's picture is 2560 x 2880: the harbour frame on top and the town square below it.

1. Add the new buildings to the blockout and render it at the new size. The old frame must
   stay on the same pixels.
2. `concept-art/harbour/v7/compose.py guide <painting> <blockout> <guide>`: the painting over
   the lower half of the blockout.
3. Paint the guide with gpt-image (`v7/prompts/0_base.txt`), then `compose.py join` to put the
   original top back.
4. For each time of day: guide from that time's painting and the new base, relight with
   `v7/prompts/relight.txt`, join, then `relight_plates.py`.
5. Draw the mask, the object map and the id map of the new part, export the blockout,
   assemble, run the occlusion check.

A second screen doubles every recovered layer and its defects. Extend only a scene that plays
without defects.
