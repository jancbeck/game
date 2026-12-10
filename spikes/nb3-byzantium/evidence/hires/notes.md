# A 2x plate for zoom 2

Date: 2026-12-10. Scripts: `hires.py` (A), `hires_gpt.py` (B), `hires_measure.py`. Numbers: `measure.json`.
Result: `page/img/plate_flat@2x.jpg`, 5120 x 2880, 5.6 MB (JPEG quality 88). It is method B.

## What was tried

| | A+ Nano Banana tiles | B GPT image tiles (the project's `scripts/upscale_painting.py`) | C Lanczos |
|---|---|---|---|
| How | 4 crops of 1360 x 765 to 2720 x 1530, each keeps a strip of its finished neighbours, cross-fade, coarse colour set back to the 1x plate | 4 crops of 1408 x 792 to 2816 x 1584, each laid onto the 1x plate part by part, joined along seams, coarse colour set back to the 1x plate | resize |
| Calls, cost, time | 4, 0.35 USD, about 3 min (tiles wait for their neighbours) | 4, 0.38 USD (estimate from tokens), about 2 min (tiles in parallel) | 0 |
| Fine detail, 1 px scale (C = 1.97) | 2.78 | 6.35 | 1.97 |
| Blocks of 128 px that lie 1 px off the 1x plate / 2 px or more | 0 % / 0 % | 13 % / 0 % | 0 / 0 |
| Shift inside each layer's box, at 2x | 0 px | 0 or 1 px | 0 |
| Pixels that differ by more than 24 of 255 when shrunk back to 1x | 1.3 % | 13.5 % | 0 % |
| Coarse colour drift, of 255 | 0.5 | 1.2 | 0 |

The raw GPT tiles came back 5 px too high and bent by up to 4.8 px inside a tile. The script measures
that and moves them back; the numbers above are after that step. The Nano Banana tiles came back in
place with no correction (0 px in all 48 blocks).

## What I saw at 1:1

- **B** looks painted at twice the size: single chips in the plaster, nails and grain on the cart,
  pitted stone on the fountain rim, crisp roof tiles. No join is visible.
- **A+** is the 1x plate with crisper outlines. Inside the shapes it stays soft. It is the faithful
  one and the weaker one.
- B redraws small things: the braces on the shutters changed shape, the door ring is larger, stair
  stones have new chips. Nothing moved, nothing was added on open ground, no new cast shadow.
- The cut-outs made for the 1x plate still sit on the objects of the 2x plate
  (`06_mattes_on_2x_plate.jpg`).

Because B redraws small things, the page should show the 2x plate at every zoom (shrunk at zoom 1),
not fade from the 1x plate to the 2x plate. Then there is one picture and nothing changes on zoom.

## What else has to follow at 2x

| Part | What it needs | Cost |
|---|---|---|
| Depth, box model, walk area, shadows, grade | Nothing. They are data at 1x and stay soft by design. | 0 |
| Cut-outs (layers) | Enlarge the 1x mattes. They fit within 1 px at 2x. Crisper edges would need a new cut at 2x. | 0 now; a re-cut is one call per layer |
| Loops with blend `normal` (fountain, tree, lamp and brazier bodies, puddle) | Do not upscale the frames one by one: each repaint would differ and the loop would flicker. By script: frame at 2x = 2x plate crop + enlarged (1x frame - 1x plate crop). Still parts get the 2x detail, moving parts stay as soft as now. | 0, one script. Not done here. |
| Loops with blend `emissive` and `add` (flames, glows) | Enlarge. Glows are soft anyway. | 0 |
| Wet plate | Same rule as the loops: wet at 2x = 2x plate + enlarged (1x wet - 1x flat). A second upscale would redraw the small things differently and the fade from dry to wet would show two sets of detail. | 0, one script |
| Harbour screen (5120 x 1440) | The same upscaler: 8 tiles. | about 0.8 USD |
| Page | Load the 2x plate, draw it scaled by 0.5 in world pixels. Not done: `app.js` is not mine to edit. | |

## Not done

- No separate upscaling model was found on the Mac. The earlier workflow's upscaler is the
  gpt-image script above, which is in the repository, so B ran here.
- The loops and the wet plate were not brought to 2x.

## Sources

- `evidence/hires/measure.json`, `ledger.csv` (names `hires_*`), `gpt_ledger.csv` (names `hires_tile_*`)
- `scripts/upscale_painting.py`, `.claude/skills/painted-location/SKILL.md` (the checks "the large plates lie on the small ones")
- `prompts/hires_first.txt`, `prompts/hires_strip.txt`, `concept-art/harbour/v7/prompts/upscale.txt`
