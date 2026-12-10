# District tiles: a 2 x 2 block of the district map at play resolution

Date: 2026-12-10. Model: `gemini-nano-banana-3`. Script: `tiles.py`. Prompts: `prompts/tile_*.txt`.
14 calls, 1.52 USD (`ledger.csv`, names `tile_*`). One run per method; the model has no seed.

Source: the 2720 x 1530 district map painted from the labelled plan (`out/district_t1_a_0.jpg`).
Block: map pixels 1000..2044 x 630..1218, four windows of 522 x 294 px. Each becomes one
2560 x 1440 screen. The block shows the inn, the fountain, the harbour office, the piers and water.

## Short answer

- The user's overlap idea works. A tile that reaches 12.5 % into its finished neighbours, with
  their finished pixels pasted into the input and "keep this strip", joins without a seam I can
  find at 1:1. This is method C.
- Passing the neighbours only as reference pictures (B) is worse than painting every tile alone.
  The model copies content from the reference: at one join the fountain is cut in two.
- Painting every tile alone (A) is better than expected. Shapes line up to 1 or 2 px. The joins
  show as a change in paving pattern and brightness, not as broken lines.
- The upscale task on a tile gives clean lines and no new content
  (`03_upscale_vs_repaint_1to1.jpg`).
- The earlier finding "a kept strip makes the rest of the screen coarser" did not repeat. The
  new prompt calls the soft part "only a layout sketch" and the detail holds to the far edge.

## Methods and numbers

| | A alone | B neighbours as reference | C overlap strip kept | D overlap + reference |
|---|---|---|---|---|
| Calls for 3 new tiles, cost, time | 0.31 USD, parallel | 0.32 USD, 144 s | 0.36 USD, 190 s | 0.41 USD, 233 s |
| Cost per screen | 0.10 USD | 0.11 USD | 0.12 USD | 0.14 USD |
| Vertical join: pixel jump at the join / inside a tile | 7.4 / 5.5 | 6.2 / 5.4 | 5.5 / 5.8 (faded 3.7) | 4.7 / 5.3 (faded 3.4) |
| Horizontal join: pixel jump at the join / inside | 12.1 / 6.9 | 16.4 / 6.6 | 7.8 / 7.8 (faded 5.5) | 6.4 / 7.1 (faded 4.9) |
| Colour step of 24 px bands, vertical / horizontal (inside: 9 / 17) | 9.2 / 8.1 | 7.9 / 10.6 | 7.0 / 8.7 | 6.1 / 7.8 |
| Do lines run through? Correlation of fine structure across the join, vertical / horizontal (inside: 0.65) | 0.88 / 0.56 | 0.75 / 0.43 | 0.85 / 0.70 | 0.86 / 0.76 |
| Kept strip: painted against given | none | none | 1.0, 1.7, 5.2 of 255, offset 0 px | 1.1, 2.1, 5.0, offset 0 px |
| Drift from the map, largest block offset | 1 to 2 px | 1 px, one tile 10 px | 1 to 3 px | 1 px |
| Detail in the half far from the neighbours (A = 6.6, 5.2, 5.0) | | 5.5, 4.6, 3.9 | 8.7, 5.8, 6.6 | 7.7, 5.7, 5.7 |

"Pixel jump" is the mean difference between the two pixel lines that touch at the join. Equal to
"inside" means the join is no stronger than any other line in the picture.

Tile 0,0 is the same picture in all methods (it has no finished neighbour).

## What I saw at 1:1

- **A.** The vertical join is hard to find. At the horizontal join the paving changes pattern and
  the lower tiles are darker (mean brightness 131 against 151). No building is broken.
- **B.** The lower left tile painted the fountain base again, lower down, so the join cuts the
  fountain (`10_all_methods_one_join.jpg`). A roof at the lower right also breaks at the join.
  The far half of each tile is flatter than in A.
- **C.** Roof tiles, paving joints, pier planks and ripples run through. The mosaic reads as one
  picture (`04_best_mosaic.jpg`). The tile with two kept strips changed its strips a little (5 of
  255), which the cross-fade hides.
- **D.** As clean as C at the joins. The new paving is paler and flatter than in C. It costs more
  and gains nothing.
- All methods: each tile keeps every building of the map in place. The tiles add things the map
  left open (sacks, barrels, ropes on the piers), each tile by itself.

## Limits

- The API refuses a custom size above about 4.1 megapixels. 2880 x 1440 and 2560 x 1620 pass,
  2880 x 1620 does not. The tile with two strips was painted at 2698 x 1518 and enlarged by 7 %.
- The order matters: a tile needs its west and north neighbours first, so a district is painted
  in reading order, one call after the other. About 60 to 90 s per screen.
- The map is not a true projection (see `evidence/district/notes.md`), so a box model will not fit
  these screens. This route gives one large picture, not depth.
- Cast shadows of the map are kept. For the one-plate idea the map would have to be shadowless.
- One block, one run. Not tested: a longer row, where colour could drift from tile to tile.

## What I would use

Method C with a cross-fade over the strip: 0.12 USD and about a minute per screen. The whole
district of about 25 to 30 screens would cost 3 to 4 USD.
