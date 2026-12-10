# Track WATER: painted loop for the harbour water

Result: a painted loop of 8 frames is in `page/scenes/wide/anim/water/`, entry `water` in
`page/scenes/wide/anim/anim.json` (blend normal, 5 fps, patch 704 x 1440 at x 4416). The page only
shows the frames in turn. No pixel is moved by code.

## Why the earlier tries returned the input

Calm water has no feature the model can be told to move. Asked to "move the ripples and keep the
rest", it keeps everything. Two more tries of that kind failed the same way this round:

| Try | Water change frame to frame (of 255) | Verdict |
|---|---|---|
| One edit, "paint the water anew, 40 px on" | 0.95 | input returned |
| Sheet of 6 cells, "animate the water" | 1.1 to 1.2 | input returned |

## What worked: a guide per frame, all frames in one call

The same idea as the stick figure for the walk frames. A script blurs the water flat and lays faint
pale and dark bands on it: where the crests and hollows are in this frame. The bands are four wave
trains; over the loop each one moves on by exactly one of its own wavelengths, so frame 9 would be
frame 1. All 8 cells go to the model as one sheet, with a small mirrored patch of the plate's own
water as a sample of the look. The model paints finished water over the bands.

| Try | Guide | Water change | Last-to-first | Look |
|---|---|---|---|---|
| g1 | hard marks, 4 x 2 sheet | 5.7 | 5.7 | moves well, but one blob per mark |
| g2 | very faint, whole strip as look reference | 1.8 | 2.0 | right look, no motion: the reference was copied into every cell |
| g3 | strong soft bands, mirrored look patch | 7.8 | 7.8 | moves, far too choppy, fish-scale pattern |
| g4 | longer waves with calm patches, 4 x 2 sheet | 2.9 (4.4 at the row change) | 4.4 | right look, but a jump between the two rows of the sheet |
| **g5** | same, **8 x 1 sheet** | **2.8 to 3.0** | **2.9** | right look, even steps, kept |

Numbers for g5: change grows with the distance in frames (2.9, 3.7, 4.3, 4.5 for 1 to 4 frames apart),
so the motion is coherent and not flicker. Picture shift against the plate: 0 px in every frame.
Outside the mask the frames are the plate's own pixels.

Rules that came out of it:
- Put all frames in one row. A second row gets a different brushwork and the loop jumps there.
- Give the look as a mirrored patch, never as the same picture: the model pastes it in.
- The guide must be faint and have calm patches, or the water turns choppy.

## Limits

- The frames are painted at 0.65 of plate size and scaled up. Water is soft, so it holds at zoom 1;
  at zoom 2 it will be soft.
- Some fine strokes stay in place while the bands pass under them. It reads as reflections.
- The water's look differs a little from the still plate (seen only if loops are switched off).
- I looked at single frames and at the page with the loop running in one still; I did not watch
  the played loop as motion (no video review here). The numbers say it is even.

## Cost and recipe

One loop: one call, 0.10 USD, about one minute. This track: 7 calls, 0.67 USD, no GPT image call.

```bash
python3 water.py prep
python3 water.py guided water_g5 8 1
python3 water.py build water_g5 8 1
```

`prep` cuts the strip and builds the mask from the scene's water plane minus the object mattes.
For another scene: set `SCENE`, `X0`, `X1` and the list of layers that stand in the water. A strip
wider than about 700 px needs a second sheet with the same guide (the guide is a function of plate
position, so two strips join).

Sources: `water.py`, `prompts/water_g5.txt`, `out/water_g*_measure.json`, `ledger.csv`.
