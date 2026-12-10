# Painted cast shadows out of the flat plate

Date: 2026-12-10. Scripts: `flat_shadows.py` (find, repaint, fuse, carry, check, evidence), `jpegpatch.py`
(writes a JPEG so that only the changed blocks differ), `flat_shots.js` (page shots). Numbers: `measure.json`.
Prompt: `prompts/flatfix.txt`. Backups of the three plates: `out/flat_backup/`.

## What is now true

- The diagonal streaks from the gallery posts and from the two awning poles are gone from the paving, and so
  is the awning's hard-edged shadow. With shadows on, only the page's own moving shadows lie there
  (looked at 09:00, 15:00, 18:00, zoom 1 and 2).
- Three files changed: `page/img/plate_flat.jpg`, `plate_flat@2x.jpg`, `plate_wet.jpg`. In each, pixels changed
  outside the mask: 0.
- No layer changed: the files in `page/layers/` hold outlines only, no paint. No loop patch changed: none of
  the painted patches is drawn inside the changed area (the script checks this and stops if one is).

## How it works (one rule for every screen)

1. **Find.** The box model says which pixels are open ground and where posts and poles stand. A painted cast
   shadow is a band on open ground that is at least 10 % darker than the paving 0.6 m around it, not greener
   (grass), straight for at least 0.9 m, and not a strip along a wall foot. Dark along a wall under a roof of
   the model is left alone (wanted).
2. **Repaint.** Tiles of 704 x 396 plate pixels around posts and poles go to Nano Banana 3, enlarged 3 times,
   with the order "take the cast shadows out, move nothing".
3. **Fuse.** The model's paint is never used. Inside the region the OLD plate is multiplied by
   low-passed new / low-passed old (1.3 px). So stones and joints stay on their pixel. A lift under 5 % is
   dropped as drift; a lift far from a real shadow core (12 % or more) is dropped; under a roof a pixel is
   lifted only up to the paving tone around it, so the dimness there stays.
4. **Carry.** Wet plate: the same gain. 2x plate: the same model call on the 2x plate itself, inside the same
   area (2 calls). The 1x gain alone left a ghost of each streak at zoom 2, because the 2x plate has crisper
   shadow edges of its own.
5. **Write.** A plain re-save of a JPEG moves 4 % of all pixels by 1 to 4 levels. `jpegpatch.py` keeps the
   old file's coded blocks and replaces only the blocks that hold a changed pixel.

Commands, in order: `measure`, `paint`, `fuse`, `paint2x`, `carry`, `check`, `evidence`.

## Numbers

| | 1x plate | wet plate | 2x plate |
|---|---|---|---|
| Pixels changed outside the mask | 0 | 0 | 0 |
| Mask (whole JPEG blocks), pixels | 169 728 (4.6 %) | 99 968 (2.7 %) | 266 944 (1.8 %) |
| Pixels made brighter | 84 908 | 84 104 | 177 990 |
| Shift of the picture inside the mask | 0 px | 0 px | 0 px |
| Joints in the same place, in the lifted area (1 = same) | 0.989 | 0.992 | 0.997 |
| Joints in the same place, across the mask edge | 1.000 | 0.999 | 1.000 |
| Fine detail in the lifted area, before to after | 0.0486 to 0.0469 | 0.0828 to 0.0792 | 0.0754 to 0.0739 |

Fine detail drops 2 to 4 %: the stone grain is kept.

Painted shadow left, by rule:

| Measure | Before | After |
|---|---|---|
| Free-standing posts and poles whose foot has a dark streak, all pointing the same way | 3 of 5, towards 45 degrees, 22 % darker | 1 of 5 (one alone is a joint, not a sun) |
| Long dark bands on open ground, whole plate | 13 bands, 27 684 px | 12 bands, 26 907 px |

The first measure shows the fix. The second barely moves, see below.

## Cost and time

8 model calls, 0.89 USD (3 of them wasted: 0.23 USD on two first tries that the model returned unchanged,
0.31 USD on one tile with no shadow in it). A clean run on a new screen: 2 to 3 tiles at 1x and the same at
2x, about 0.5 USD and 5 minutes. No GPT image call.

## What failed first

- A mask call on the whole plate (base + mask): the model returned the plate as it was.
- One crop of the whole area at plate size: the model removed half and turned the rest into darker stones.
  Enlarged 3 times it removed all of them. A streak has to be a large thing in the picture.

## Not fixed

- The tree's soft grey shadow on the paving and the dark rim at the fountain are still painted in
  (`12_not_fixed.jpg`). They overlap the tree and fountain loops, so their frames would have to follow.
- Thin shadows of the braces on the wall under the gallery and of the balusters on the gallery floor. The
  rule only looks at open ground.
- The dark passage between the two houses is counted by the band rule as shadow. It reads as ambient and was
  left. This is why the band count barely moves.
- The band rule misses streaks thinner than 0.18 m (it takes them for joints) and merges streaks with the
  dimness under the gallery. As a measure for a new screen, trust the post measure; read the band picture by eye.
- The right awning pole is painted 34 px away from its box in the model. The post measure does not see it.
- A faint ghost of the streak edges is left at four times enlargement of the 1x plate.
- Under the gallery the front half of the paving is a little brighter than before; the dimness is kept near the wall.

## To revert

Copy the three files from `out/flat_backup/` back to `page/img/`.
