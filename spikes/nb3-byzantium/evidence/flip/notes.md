# Flipbook track: can Nano Banana 3 make looping frame animations?

Status: **stopped early.** The Gemini account ran out of prepaid credit (HTTP 402) after 23 calls
(1.41 USD of this track's 8 USD). The fountain was tested with the chain, branch and sheet methods, and
one masked call. **Not run: API credit depleted:** a full masked loop, the tiled sheet, a slower and longer
chain, the tree or awning, and the whole character test. Everything below is from the 23 calls.

## Short answer

- A **chain** of edits ("paint the next frame") gives real, ordered ripple motion and keeps the stone
  still to below JPEG noise. With a water-only paste and a cross-fade it becomes a clean 6-frame loop.
  That loop is handed back. Whether it reads as water when it plays is for the user to judge: I cannot
  watch it.
- **Branch** (every frame one hop from the master) gives unrelated repaints. No order, so no flow.
- A **sheet** in one call is not registered. It cannot be played in place.
- A **mask** is not needed and did not help in the one test.
- The falling jets never got ordered motion in any method. They only shimmer.

## Setup

- Crop of the master around the fountain: canvas x 1212..1852, y 928..1440 (640 x 512), `out/flip_crop.png`.
- The model got the crop scaled 2x (1280 x 1024) and returned exactly 1280 x 1024. Frames are scaled back
  to 640 x 512. (A probe at native 640 x 512 also worked: stillness 1.85 instead of 1.46, cost 0.039
  instead of 0.056 USD.)
- Thinking `minimal` for single frames (`medium` gave the same stillness for 10 % more money), `high` for
  the sheet.
- Water mask drawn by hand from ellipses: `out/flip_water_mask.png`. "Still" = more than 6 px away from it.
- Numbers are the mean absolute difference per pixel on a 0..255 scale.
- Noise floor: the crop re-encoded as JPEG quality 90 differs from itself by 2.16 in the still region.
- Prompts: `prompts/flip_chain.txt`, `flip_branch.txt`, `flip_sheet.txt`, `flip_masked.txt`. Prepared but
  never run: `flip_slow.txt`, `flip_tiled.txt`. Code: `flip_run.py` (calls), `flip_measure.py`,
  `flip_kymo.py`, `flip_loop.py` (final loop and hand-back), `flip_lib.py`.

## The four methods on the fountain

| Method | Calls, cost, time | (a) Stillness: still region, frame to frame | (b) Motion: water, frame to frame, and is it ordered? | (c) Loop seam: frame 10 to 1 against neighbours | (d) Cost per 10-frame loop |
|---|---|---|---|---|---|
| 1 Chain | 9 calls, 0.57 USD, 105 s one after the other | **0.97**, below the JPEG floor of 2.16. No shift in any frame | 7.96. **Ordered.** Difference grows with distance in time: 8.5 / 11.0 / 12.0 / 12.4 / 12.5 at 1 to 5 frames apart. Rings at the two splashes move outward 2 to 3 px per frame | 13.8 against 8.0 = **1.7x**. A jump. The model did not lead frame 10 back to frame 1 | 0.57 USD. Each turn costs more than the last (0.056 rising to 0.071) because the history grows |
| 2 Branch | 9 calls, 0.51 USD, about 15 s in parallel | **1.01**, below the JPEG floor. No shift | 6.95. **Not ordered.** Flat: 7.1 / 7.2 / 7.1 / 7.3 / 7.0. Rings stay in place and jitter. The phase in the prompt is ignored | 8.5 against 7.0 = 1.2x. No real seam, because no frame follows from another | 0.51 USD |
| 3 Sheet, 5 x 2 cells in one 3200 x 1024 image | 1 call, 0.12 USD, 61 s | **6.4** mean, **20** at the row change. Top row sits 6 to 7 px above the bottom row, cells drift 1 to 2 px sideways, and the stones are repainted (7 to 10 even after aligning) | 10.5, mixed with the misregistration | 18.8 against 10.5 = 1.8x | 0.12 USD, but not usable |
| 4 Masked | 1 test call, 0.056 USD. No loop: credit depleted | Far from the mask 0.94 (unmasked 1.36). In the 6 px ring around the mask **11.1** (unmasked 3.6): it draws an outline along the mask edge | Water 8.0, like the unmasked call. Order not tested | Not tested | About the same as chain |

One try per method. The model has no seed, so a second run can differ.

## What the pictures show

- `flip_kymograph.jpg` is the clearest proof. It plots one line through the picture over time. Right
  half: brightness against distance from the front splash. Chain: slanted streaks, so the rings travel
  outward at a steady speed. Branch: upright streaks, so the rings stand still and flicker. Left half: a
  line down the front jet. No slant in either method: the jets do not flow, they shimmer.
- Measured ring speed in the chain: 4 to 6 px per frame at 2x, so 2 to 3 px per frame at game size. Ring
  spacing about 10 px at game size, so a ring takes about 4 frames to reach the next one. At 8 fps that is
  0.2 to 0.3 m/s at 73 px per metre, which is a believable speed for small ripples. 12 fps is on the fast
  side. The water in the bowl on the pillar barely moves.
- **The first hop redesigns the water.** Frame 2 has longer, straighter jets that land in other places
  than in the master. Frames 2 to 10 agree with each other. So the master's own water cannot be a frame
  of the loop. The loop is made of generated frames only.
- **The chain drifts.** Each turn adds a little more ripple detail (edge contrast in the water rises
  15 % from frame 2 to frame 10) and the picture moves steadily away from frame 2. It never comes back.
  The stone does not drift or soften over 9 turns.
- **Where the model really paints**: almost only water (`out/flip_final_mask.png` is my mask plus those
  places). Outside my mask it changed only the water lines on the pedestal foot, the pillar base and the
  inside of the bowl.

## Post-processing rescue (the handed-back loop)

`flip_loop.py`, no model calls:

1. Take chain frames 2 to 10 (9 generated frames). Drop the master.
2. Mask = hand-drawn water mask plus every place near it where a frame differs from the master by more
   than 14. Feather 1.2 px.
3. Paste only the masked water of each frame over the untouched master crop. Stillness is now exactly
   0.00 by construction.
4. Cross-fade: the loop is frames 5 to 10, and its last 3 frames fade into frames 2 to 4, which lead into
   frame 5. Result: 6 frames.

| Loop | Frames | Water, frame to frame | Seam | Seam against neighbours |
|---|---|---|---|---|
| Hard cut, frames 2 to 10 | 9 | 7.3 | 12.4 | 1.7x |
| Cross-fade (handed back) | 6 | 6.7 | 6.6 | **1.0x** |

The kymograph of the cross-fade loop shows the ring streaks running through the seam without a break.

What I could verify: no still pixel changes; the seam is numerically as smooth as any other step; the
rings travel outward in order; the paste has no visible edge in single frames (looked at 2x).
What I could not verify: how it looks in motion. Risks to check by eye: the loop is only 0.75 s long at
8 fps, so the repeat may show; the three faded frames are a little softer, which can read as a pulse;
the jets shimmer instead of falling.
Proofs: `flip_fountain_xfade6_8fps.webp`, `..._12fps.webp`, `flip_fountain_hard9_8fps.webp` (with the
jump), `flip_branch_comp_8fps.webp` (random repaint, for comparison), `flip_sheet_raw_8fps.webp` (the
sheet cells played in place: the whole picture jumps).

## Hand-back

- `page/anim/fountain/00.jpg` .. `05.jpg`: 6 frames, each 640 x 512, the full crop (water pasted over the
  master crop). `page/anim/fountain/mask.png`: 640 x 512, white = moving water, feathered.
- `page/anim/anim.json`:
  `[{"name":"fountain","x":1212,"y":928,"w":640,"h":512,"frames":6,"ext":"jpg","fps":8,"mask":"mask.png"}]`.
  `x`, `y` = canvas position of the crop's top-left corner. Use 8 fps.
- Draw through the mask. `page/img/plate_morning.jpg` differs from `out/master_a_0.jpg` by 1.7 on average
  (a re-encode), so an unmasked 640 x 512 patch could show as a faint rectangle. It would not shimmer.
- No tree or awning entry. No `page/figure/walk_left/` and no `walk.json`: not run.

## Not run: API credit depleted

- **Masked loop (method 4).** Only one call. It worked without an error with `roles=['base_image','mask']`.
  It is a soft hint, not a hard mask: pixels far away still change by 0.94, and the mask edge gets an
  outline. Since the unmasked edit is already below the JPEG floor and the paste makes stillness exact,
  I would not spend more on masks for this.
- **Tiled sheet.** Idea: tile the crop 10 times into one 3200 x 1024 image and ask for an edit of the water
  per cell. Edits keep pixels, so the cells might stay registered, and the model sees all frames at once.
  Input and prompt are ready (`out/flip_tiled_in.png`, `prompts/flip_tiled.txt`). Untested.
- **Slower, longer chain** (`prompts/flip_slow.txt`): smaller steps and 13 frames, to get a longer loop.
  Untested.
- **Tree crown or awning.** Untested. Open question: a crown or a cloth is one object that must bend and
  come back, not a texture that flows. The chain's drift (it never returns) is a bad sign for that, but
  this is a guess.
- **Character walk cycle.** Untested, no calls. No judgement on same man, same size, leg order, loop or
  ground line. The only related fact: sheet cells came back 1 to 7 px off their grid. For a transparent
  sprite that can be repaired by trimming each cell and aligning the feet, so it matters less than for a
  patch in a painting. Whether a model-made walk is good enough for crowd extras or the player is open.

## What I would do in a game pipeline

- For small calm water (a basin, a trough, a puddle): chain from a 2x crop, `minimal` thinking, 14 to 20
  turns instead of 9, drop the master frame, mask from the measured changes, water-only paste, 3-frame
  cross-fade, 8 fps. About 0.06 to 0.08 USD and 12 s per frame, so about 1.2 USD and 4 minutes for a
  16-frame loop. Check the loop with a kymograph before anyone looks at it.
- Do not use branch or a one-call sheet for anything that must sit in a painting.
- Do not ask the model to close the loop. Close it with a cross-fade.
- A video model is still the better tool when: the motion must be ordered inside a shape (falling jets,
  a flag, a tree crown, smoke); the loop must be longer than about 2 s (20 chained turns cost more than
  one video clip and drift further); or the moving thing is large. The image model's own strength is the
  opposite one: its still pixels really are still, so no stabilising is needed.

# Second run

Credit was topped up. New cap for this run: 5 USD on `flip_` calls. This section is extended test by test.

- Tree crown in wind, chain method: running.
- Awning: only if the tree gives ordered motion or money allows.
- Character walk cycle, (a) chain with named phases, (b) one sheet with a drawn grid as guide: running.

## Second run, interim results (to be replaced by the full write-up below)

- Tree chain (11 turns, 0.53 USD): stillness fine (1.0 frame to frame). Motion: only a thin rim on the
  right edge of the crown creeps 1 to 2 px over frames 3 to 7, then frame 8 snaps back to the master
  (jump 13.7 against 3 to 5), and frames 8 to 12 are the master again (difference 1.5 = noise). Not a sway.
- Walk chain with named phases (8 turns, 0.61 USD): same man in every frame. Size not constant (837 to
  934 px tall). Legs do not alternate: frame 7 is a copy of frame 3 and frame 8 a copy of frame 1.
- Walk sheet with a drawn grid, and walk frames with drawn stick-figure pose guides: generated, being measured.
