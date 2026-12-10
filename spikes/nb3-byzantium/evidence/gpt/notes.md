# GPT image on four steps where Nano Banana 3 was weak

Model: `gpt-image-2.6-sunburst` over the OpenAI Images API (the endpoint also lists
`gpt-image-2.6-flare`). 7 calls, quality high, 33 to 48 s each, 0.61 USD estimated. The estimate
uses the token counts the API reports at the gpt-image-1 rates, because I found no price list
for 2.6. It gives 2560 x 1440 directly, so nothing was resized. One take per test, except dusk.
Code: `gpt_img.py`, `gpt_run.py`, ledger `gpt_ledger.csv`. Prompts are the NB3 prompts, unchanged.

| Step | NB3 | GPT | I would use | GPT cost, time |
|---|---|---|---|---|
| 1 Shadow removal: shadow brightness against sunlit paving (master 0.57) | 0.70 | **0.95** | GPT for the result, NB3 for registration (see below) | 0.09 USD, 37 s |
| 1 Pixels changed by more than 12 of 255 | 6.9 % | 73.8 % | | |
| 1 Geometry against the master: tiles of 320 x 240 | 0.00 px, edges on the same pixel 99.6 % | median 0.9 px, max 1.3 px, same pixel 68 %, within 1 px 91 % | | |
| 1 Layer outlines still fit (score at 0 shift, of the best) | 0.87 to 1.0 | 0.98 to 1.0 | | |
| 2 Dusk three times: mean brightness | 85 and 67 (spread 18) | **80.6, 81.9, 81.4** (spread 1.3) | GPT if a fixed brightness matters | 0.09 USD, 37 s each |
| 2 Geometry against the input plate | under 0.1 px | median 0.2 to 0.5 px, max 0.8 px | | |
| 3 District crop to a screen: place of things against the crop (12 tiles) | 0 to 2 px | 1 to 10 px, sliding down toward the bottom; one tile lost | NB3 | 0.09 USD, 37 s |
| 3 Fine detail (high-pass energy; the crop has 2.1) | 8.2 | 9.2 | | |
| 4a Figure from words: foot drop over body height (mannequin at 38 deg: 0.192) | 0.121, about 23 deg | 0.172, about 34 deg | the mannequin still; GPT if there is none | 0.08 USD, 33 s |
| 4b Scene from words, no box model | 45 deg isometric, turned 45 deg | upright parallel view from above, turned 0 deg in place of 11 | neither replaces the box model | 0.08 USD, 48 s |

## What the pictures show

- **Shadow removal.** GPT removes every cast shadow, also the big one on the street that NB3 only
  lightened. But it repaints the whole picture to do it: the paving stones are other stones, the
  picture is 20 % brighter, and edges sit up to 1.3 px away. The outlines of houses, cart and
  tree stay where the layer masks expect them. So GPT's result works as a new flat plate (masks
  fit to about 1 px), but it is not the same painting any more: plates made from the NB3 master
  (the sun plates, the fountain loop) would not match its stones.
- **Dusk.** Three runs land on the same brightness and nearly the same colour. The look is a flat
  violet veil with low contrast; NB3's dusk has deeper darks and reads better. Sub-pixel shifts of
  0.2 to 0.5 px differ from run to run, so two GPT plates blended show a slight shimmer on fine
  lines; NB3 plates blend clean.
- **District crop.** GPT adds real detail (tiles, planks, plaster, bricks) and the inn stays the
  same inn: same posts, doors, windows, roof shape. It changes more than NB3: shutters and a
  window turn into other windows, colours get more saturated, the style moves from inked gouache
  toward a smooth oil look, and the content slides 2 to 10 px downward. For tiles that must
  line up with their neighbours that is worse than NB3's 0 to 2 px.
- **Camera by words.** The GPT figure is seen from clearly higher than NB3's free figure: head
  and shoulders from above, forward foot far below the rear foot. The angle is an estimate from
  the feet and assumes the mannequin's stride. The GPT scene keeps upright walls and no
  perspective and does not turn the houses by 45 degrees, but it shows the fronts head-on,
  moves things around and picks its own scale.

## Use in the workflow

1. Shadowless plate: worth a second look. Best test next: paint the flat plate with GPT first and
   make the layer split from that plate, so nothing else has to match the old stones.
2. Relit plates with a fixed brightness: GPT is repeatable. With one plate and colour grading
   this step may not be needed at all.
3. Detail on district tiles: stay with NB3.
4. Camera: keep the box model and the mannequin. GPT's words-only figure is a fallback.

Not tested: `gpt-image-2.6-flare`, lower quality settings, masks, a second take of tests 1, 3, 4.
