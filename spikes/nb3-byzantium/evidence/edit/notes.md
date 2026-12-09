# Edit and relight track (`edit_`): notes

Model: `gemini-nano-banana-3` on the public Gemini API. Master: `out/master_a_0.jpg`
(2560 x 1440). 22 calls, 1.92 USD of a 9 USD cap. Tools: `edit_tools.py` (measurements),
`edit_sheets.py` (alpha sheets), `edit_run.py` (the calls). Prompts: `prompts/edit_*.txt`.
All differences are the mean absolute RGB difference per pixel on a 0..255 scale.

## Short answer

- A relight in one hop keeps the geometry to the pixel. Afternoon, dusk and night all
  still fill the master's layer alphas exactly. The offset is under 0.1 px everywhere.
- A chain of 6 turns also keeps the geometry (under 0.1 px). It does not get soft. It gets
  harsh: grain and dark outlines build up from turn 4 on.
- The relight changes colour and brightness. It does not move the shadows that are painted
  into the master. Dusk and night still show the morning's shadows.
- A mask edit with reference types works on this endpoint and copies the picture outside
  the mask, but repaints a rim of about 25 px around the mask.
- A prompt-only edit with the keep clause changes nothing over 20/255 outside the object.
- Brightness is not repeatable: the same dusk prompt gave mean luminance 85 and 67.

## Not run

| Test | Status |
|---|---|
| Chain turn 7, "back to overcast morning" | not run: API credit depleted (HTTP 402) |
| Chain turn 8, "Act 3" at the end of the chain | not run: API credit depleted |
| Test 4, does the last turn return to the master | not run: API credit depleted (needs turn 7) |

The chain has 6 turns, not the 8 asked for. The first try at turn 7 failed with HTTP 404
"Requested entity was not found" (cause unknown; the request body was about 80 MB because
every turn carries its image and a thought signature of 5 to 14 MB). The retry failed with
HTTP 402. Neither cost anything. Act 3 exists only as a one-hop branch. The session state
is not kept (it sat in the scratch folder); to continue, restart the chain.

## Noise floor

| What | mean | over 8 | over 20 | max |
|---|---|---|---|---|
| Master re-encoded as JPEG q95 | 1.06 | 0.00 % | 0.00 % | 7 |
| Master re-encoded as JPEG q85 | 2.59 | 1.31 % | 0.0001 % | 22 |
| Master through the model, "return exactly as it is" (`edit_identity`) | 1.81 | 0.05 % | 0.0004 % | 79 |

A pass through the model costs about as much as one JPEG re-encode at q90. Edges do not move.

## Tests 1 and 2: one local change, three ways

Change A: the handcart becomes a covered body cart. Mask: rectangle 550,1040 to 920,1280.
Change B: the inn's upper door stands open. Mask: rectangle 818,596 to 912,734.
All at 2560 x 1440, thinking high. "Outside" is everything outside the mask rectangle.

| Call | How | outside mean | outside over 8 | outside over 20 | 0-16 px ring over 20 | beyond 64 px over 8 |
|---|---|---|---|---|---|---|
| `edit_mask_cart` | PNG base + PNG mask, reference types BASE_IMAGE / MASK | 0.95 | 0.32 % | 0.14 % | 7 to 24 % | 0.00 % |
| `edit_masknr_cart` | the same two images, no reference types | 1.58 | 0.012 % | 0.000 % | 0.00 % | 0.01 % |
| `edit_prompt_cart` | prompt + keep clause, no mask | 1.74 | 0.024 % | 0.000 % | 0.00 % | 0.02 % |
| `edit_circle_cart` | clean master + a second copy with a red ellipse | 1.81 | 0.033 % | 0.000 % | 0.00 % | 0.02 % |
| `edit_circle1_cart` | only the copy with the red ellipse drawn on it | 1.58 | 0.093 % | 0.020 % | 0.6 to 1.0 % | 0.01 % |
| `edit_mask_door` | mask + reference types | 0.92 | 0.15 % | 0.06 % | 14 to 28 % | 0.00 % |
| `edit_prompt_door` | prompt + keep clause | 1.72 | 0.038 % | 0.000 % | 0.00 % | 0.02 to 0.2 % |
| `edit_circle_door` | clean master + marked copy | 1.75 | 0.021 % | 0.000 % | 0.00 % | 0.01 to 0.08 % |

"0.000 %" means fewer than 40 pixels in the frame. Edge alignment for all eight: best
offset 0,0; 99.0 to 99.7 % of the master's edge pixels have a result edge on the same pixel
(the missing part is the edited object itself).

- **The mask call works on the public Gemini endpoint.** `imageMetadata.referenceType`
  BASE_IMAGE / MASK was accepted at 2560 x 1440 with no error, first try. The labels
  matter. With them, the picture more than about 25 px from the mask is a copy of the
  input (mean 0.86, nothing over 8; that is below one JPEG re-encode). Without the labels
  the same two images behave like a prompt-only edit.
- **The mask is not a hard edge.** A rim of 16 to 25 px outside the white area is
  repainted. It is a real change, not noise: paving joints are redrawn around the cart,
  and the door's stone jambs next to the mask got new stones. Farthest change over
  20/255: 25 px (cart), 22 px (door). See `02_cart_edit_three_ways.jpg`,
  `03_door_edit_three_ways.jpg`.
- **Prompt-only with the keep clause is as stable as the identity pass.** No seam, no
  shift. The whole frame carries the same faint noise as the identity pass (mean 1.7).
- **Red ellipse.** Sent as a second image next to the clean master, it is as clean as
  prompt-only. Drawn onto the only input, it leaves a faint ghost of the ellipse on the
  paving (clear in the difference picture, hard to see by eye). Use the two-image form.
- **Which is most stable?** Far from the edit: the labelled mask (true copy). Next to the
  edit: prompt-only or the two-image ellipse (no seam). None moved any geometry.
- **The size of the change differs.** The mask call drew a new, taller cart with a big
  bundle. The prompt-only calls kept the old cart's body and wheels and laid a sheet in
  it. The mask gives the model more freedom inside and none far outside.
- One run per variant. These are single samples, not rates.

## Test 3a: relight in one hop (branch)

`01_relight_branch_strip.jpg`, `06_alpha_fit_branch_200pct.jpg`, `13_dusk_four_runs.jpg`.

Edge measure: gradient of log luminance. "same px / within 1 / within 2" is the share of
the master's strong edge pixels (top 8 %) that have a result edge (top 14 %) at that
distance. Control: the master moved by 2,1 px scores 54 / 87 / 99 %; the master zoomed by
1 % scores 37 / 60 / 72 %. "Worst layer" is the largest offset found inside the boxes of
`dec_all_3`, `_4`, `_6`, `_8`. "Tiles" is the largest offset of 48 tiles of 320 x 240.
"Detail" is fine detail over medium detail (master 0.68; a blur of 1 px gives 0.35).

| Plate | offset px | correlation | same px | within 1 | within 2 | worst layer | tiles max | detail |
|---|---|---|---|---|---|---|---|---|
| `edit_identity` | 0.00, 0.00 | 0.998 | 100.0 % | 100.0 % | 100.0 % | 0.00 | 0.0 | 0.683 |
| `edit_rl_afternoon` | -0.01, +0.01 | 0.990 | 100.0 % | 100.0 % | 100.0 % | 0.02 | 0.0 | 0.687 |
| `edit_rl_dusk` | -0.01, +0.03 | 0.982 | 99.6 % | 100.0 % | 100.0 % | 0.03 | 0.1 | 0.718 |
| `edit_rl_dusk_b` (same prompt again) | -0.01, +0.04 | 0.975 | 99.3 % | 99.9 % | 100.0 % | 0.04 | 0.1 | 0.732 |
| `edit_rl_dusk_min` (thinking minimal) | -0.01, +0.02 | 0.983 | 99.7 % | 100.0 % | 100.0 % | 0.03 | 0.0 | 0.724 |
| `edit_rl_night` | -0.02, +0.07 | 0.964 | 98.1 % | 99.7 % | 99.9 % | 0.07 | 0.1 | 0.715 |
| `edit_act3_branch` | 0.00, 0.00 | 0.935 | 95.7 % | 97.0 % | 97.8 % | 0.09 | 0.1 | 0.696 |

By eye at 200 % (through the alpha on magenta, and punched out): afternoon, dusk and night
fill the outlines of the inn, the gallery front, the cart and the tree exactly as the
master does. Posts, braces, balusters, wheel spokes and the leaf edge of the crown sit on
the same pixels. I found no sliver that the master does not have too. The slivers that are
there (leaf tips outside the tree alpha, the gallery floor inside the gallery alpha) come
from the decomposition and are the same in every plate.

Other findings:

- **Thinking level does not matter for stability.** Minimal: 14 s, 0.056 USD. High: 51 to
  73 s, 0.09 to 0.11 USD. Same geometry, same look.
- **Brightness is not repeatable.** The same dusk prompt gave mean luminance 85
  (`edit_rl_dusk`) and 67 (`edit_rl_dusk_b`). The two differ by 17.6 on average.
- **Lamps.** Night has four small warm pools at the four named places: beside the upper
  door, beside the ground-floor door, under the awning, on the pier. The model painted the
  lamp fixtures and the flames. They are new small objects that no layer alpha knows, and
  a painted flame does not flicker. See `12_lamps_branch_vs_chain.jpg`.
- **Act 3 in one hop** works as a picture: shutters closed, shop boarded, weeds, green
  low water, no water jets, a covered cart. Buildings, gallery and tree stay on their
  pixels. The new cart does not fit the old cart alpha: its rails and far wheel stick
  out (`10_act3_branch.jpg`). The closed shutters replace the open shutter leaves, inside
  the inn alpha. New weeds grow in front of post feet and the fountain base; they are
  ground-level paint with no layer.

### Which way the shadows fall

The master is "overcast" but already has soft shadows painted in, as if lit from the left.
Every relight keeps these shadows in place. See `09_shadows_master_afternoon_dusk.jpg`.

- **Master.** Shadows fall to screen-right. The inn's shadow lies on the stepped street
  right of the inn, about 220 px wide (about two thirds of the wall's height on screen).
  Gallery posts and awning poles: thin shadows to the right and slightly up-screen, 60 to
  130 px. Tree: a soft patch to the right and slightly down-screen, reaching the jars.
- **Afternoon** (`edit_rl_afternoon`, `edit_chain_t1`). Shadows fall to screen-right, as
  in the master, only darker and cool violet. They are not longer. Inn: to the right onto
  the street, about two thirds of the wall's height. Gallery posts and awning poles: to
  the right and up-screen at about 25 degrees, about 100 px, half the height of the post
  below the gallery. Tree: to the
  right and slightly down-screen, about 200 px, under half the tree's height. Cart: a
  short patch to the right and slightly down-screen, about a third of the cart's height.
  Fountain: a narrow crescent on its right side. New: a broad soft shade over the
  bottom-left corner of the frame, from nothing visible. The directions do not agree with
  each other (posts up-screen, tree and cart down-screen). The "long shadows" in the
  prompt did not come.
- **Dusk** (`edit_rl_dusk`, `_b`, `_min`, `_2k`, `edit_chain_t2`). The prompt asked for
  no cast shadows. The master's shadows stay where they are, to screen-right, same length,
  a little darker. No new shadows.
- **Night** (`edit_rl_night`). The master's shadows stay as darker blue shapes to
  screen-right (the inn's shadow on the street is still there). The lamps add short
  shadows that point away from each flame, for example the post shadows near the
  ground-floor door.

## Test 3b: chain, 6 turns in one session

`05_relight_chain_strip.jpg`, `07_alpha_fit_chain_200pct.jpg`, `08_chain_detail_200pct.jpg`.
Thinking high. Cost 0.08 to 0.11 USD per turn.

| Turn | Change | offset px | correlation | same px | within 1 | within 2 | worst layer | detail | mean luminance | fits the alphas? |
|---|---|---|---|---|---|---|---|---|---|---|
| t1 | afternoon | -0.01, +0.01 | 0.989 | 99.9 % | 100.0 % | 100.0 % | 0.03 | 0.692 | 110 | yes |
| t2 | dusk | -0.01, +0.03 | 0.977 | 99.3 % | 99.9 % | 100.0 % | 0.04 | 0.730 | 69 | yes |
| t3 | four lamps lit | -0.01, +0.03 | 0.971 | 99.0 % | 99.9 % | 99.9 % | 0.04 | 0.732 | 69 | yes |
| t4 | deeper night | -0.01, +0.05 | 0.928 | 94.2 % | 98.8 % | 99.4 % | 0.05 | 0.801 | 38 | yes |
| t5 | rain-wet paving | -0.01, +0.05 | 0.918 | 93.6 % | 98.6 % | 99.3 % | 0.05 | 0.801 | 37 | yes |
| t6 | dawn | -0.02, +0.06 | 0.914 | 92.6 % | 98.3 % | 99.1 % | 0.06 | 0.792 | 41 | yes |
| t7 | back to morning | | | | | | | | | not run: API credit depleted |
| t8 | Act 3 | | | | | | | | | not run: API credit depleted |

- **Geometry holds for all 6 turns.** No shift, no warp, no tile over 0.1 px. At 200 %
  the posts, balusters, cart wheel and tree crown fill the master's alphas in t1, t4 and
  t6 as in the master. Nothing breaks.
- **Detail does not soften. It hardens.** From t4 on the plaster gets a speckled grain,
  outlines get darker and thicker, hinges and tile edges get hard highlights. The detail
  number rises from 0.69 (t1) to 0.80 (t4 to t6). The one-hop night stays at 0.72 and
  looks calm next to it. The fall of "same px" from 99.9 % to 92.6 % is this grain and
  the darkness, not movement: "within 1 px" stays over 98 %.
- **A turn follows the brightness of the turn before it.** t6 asked for dawn light. The
  lamps went out, but the picture stayed as dark as the night (luminance 41). A faint
  pale patch stays on the wall where lamp 1 had been.
- **Things added in a turn stay.** The lamp fixtures of t3 are still there, unlit, in t6.
- **Chain and branch do not agree on details.** The chain's lamps hang on iron brackets
  and lamp 3 hangs at another spot under the awning. The branch's lamps hang on cords and
  lamp 4 stands on a foot. Two plates of the "same" lamps do not match.
- **Rain-wet paving (t5)** reads well: dark slabs, lamp reflections in the joints, no
  falling rain. Geometry is unchanged.

## Test 4: return to the master

Not run: API credit depleted. From t6 I would expect that the lamp fixtures, the grain and
the darker outlines stay. That is a guess, not a result.

## Test 5: another output size

`edit_rl_dusk_2k`: the dusk prompt with size `2K` and aspect 16:9. The result is
2720 x 1530. Resized to 2560 x 1440 (Lanczos) it sits on the master: offset -0.01, +0.04
px, within 1 px 99.9 %, worst layer 0.05 px, no tile over 0.1 px. The alphas fit
(`11_size_2k_vs_custom_alpha_fit.jpg`). The framing is the same; only the scale differs
(exactly 1.0625). After resizing, fine detail is a little lower (0.678 against 0.718 to
0.732 at the custom size). It costs more (0.136 against 0.09 to 0.11 USD). No gain: ask
for the custom size.

## What I would do in a game pipeline

1. **Branch every plate from the master in one hop.** Time of day, weather and story
   state each as one call from the same sharp master. Do not chain. The chain is safe for
   geometry but it builds up grain, keeps old additions and gets stuck at the last
   brightness.
2. **The master's alphas can be used for all relit plates.** No new decomposition per
   time of day is needed. Keep a cheap check in the build: `edit_tools.py geo PLATE` must
   report offsets under 0.3 px.
3. **A changed object needs a new alpha.** The body cart does not fit the handcart's
   alpha. Either paint the new object to the old outline (the prompt-only edit nearly did
   this by itself), or cut a new layer for that story state.
4. **Paint the master with no cast shadows.** The relight cannot remove them. Ask the
   master for flat ambient light with contact shadows only, and add sun shadows per time
   of day from the 3D blockout as a live layer. That also fixes the shadow directions,
   which the model does not keep consistent.
5. **Put unlit lamp fixtures into the master first** (one edit), decompose after that,
   then relight. Then every plate has the same lamps at the same pixels. Flames and their
   flicker belong in a live layer, not in the plate.
6. **Normalise brightness after the call.** Runs differ by 20 % in luminance. Fit each
   plate to a target (mean and a simple curve or a LUT) so that screens match.
7. **Local story edits:** prompt-only with the keep clause, or the labelled mask. In both
   cases paste the result back into the master through our own mask with a feather of a
   few px, so the rest of the plate is bit-identical. With the mask call keep the white
   area 25 px away from anything that must not change.
8. **Use thinking minimal for relights.** Same result at half the price and a quarter of
   the time.
9. The master has the fountain's water jets painted in. They move in the game, so they
   should not be in the plate. The Act 3 edit removed them, so one edit can do that.

## Limits of these results

- One master, one scene, one run per variant (dusk: four runs). Stability was the same in
  all 22 pictures, but look and content vary from run to run.
- The edge measures show movement and loss of edges. They do not judge whether the light
  is right. That part is by eye.
- The alpha check used four layers (3, 4, 6, 8) at five spots, at 200 %.

## Files

Best full-size plates in `out/` (2560 x 1440 JPEG, same pixel grid as the master):

| Use | File | Note |
|---|---|---|
| Late afternoon | `out/edit_rl_afternoon_0.jpg` | shadows to screen-right, as in the master |
| Dusk, blue hour | `out/edit_rl_dusk_b_0.jpg` | the darker, bluer run; best match for "blue hour" |
| Dusk, lighter | `out/edit_rl_dusk_0.jpg` | same prompt, brighter |
| Night, four lamps | `out/edit_rl_night_0.jpg` | one hop; calm detail |
| Deep night, four lamps | `out/edit_chain_t4_0.jpg` | darker; some chain grain |
| Deep night, wet paving | `out/edit_chain_t5_0.jpg` | lamp reflections; some chain grain |
| Act 3, morning | `out/edit_act3_branch_0.jpg` | the cart needs a new alpha |

Also kept: `out/edit_chain_t1..t6_0.jpg`, `out/edit_rl_dusk_min_0.jpg`,
`out/edit_rl_dusk_2k_0.jpg` (2720 x 1530), the eight local edits
(`out/edit_mask_*`, `edit_masknr_cart`, `edit_prompt_*`, `edit_circle_*`,
`edit_circle1_cart`), `out/edit_identity_0.jpg`, and the inputs `out/edit_master.png`,
`out/edit_mask_cart.png`, `out/edit_mask_door.png`, `out/edit_marked_cart.png`,
`out/edit_marked_door.png`. Each call has its `out/edit_*.json`.

Evidence in this folder:

- `01_relight_branch_strip.jpg`: master, afternoon, dusk, night.
- `02_cart_edit_three_ways.jpg`, `03_door_edit_three_ways.jpg`: the edits and their
  difference to the master.
- `04_edit_diff_whole_frame.jpg`: difference over the whole frame.
- `05_relight_chain_strip.jpg`: the chain, t1 to t6.
- `06_alpha_fit_branch_200pct.jpg`, `07_alpha_fit_chain_200pct.jpg`: plates cut through
  the master's alphas (dark plates are brightened for reading).
- `08_chain_detail_200pct.jpg`: detail along the chain against the one-hop night.
- `09_shadows_master_afternoon_dusk.jpg`: where the shadows are.
- `10_act3_branch.jpg`: Act 3 and the cart alpha.
- `11_size_2k_vs_custom_alpha_fit.jpg`: the 2K plate against the alphas.
- `12_lamps_branch_vs_chain.jpg`: the four lamps.
- `13_dusk_four_runs.jpg`: the same dusk prompt four times.
