# Flipbook track: can Nano Banana 3 make looping frame animations?

Status: **two runs.** The first run stopped after 23 calls (1.41 USD) because the Gemini account ran out
of credit. The second run (56 calls, 3.77 USD) did the tree, the awning, the character and the two
fountain tests that were left. The first part of this file is the first run as written then; where it
says "not run", read the section "Second run" at the end.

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

56 calls, 3.77 USD of the 5 USD cap. Total for the track: 79 calls, 5.18 USD.
Prompts: `prompts/flip_tree.txt`, `flip_tree2.txt`, `flip_awn.txt`, `flip_walkc.txt`, `flip_walks.txt`,
`flip_walkf.txt`, `flip_walkp.txt`, `flip_slow.txt`, `flip_tiled.txt`. Code added: `flip_patch.py`,
`flip_pingpong.py`, `flip_walk.py`, more steps in `flip_run.py`.

## Short answer of the second run

- **Tree: weak.** The chain can move the whole crown in order, but only by 1 to 2 px, and it cannot bring
  it back. A ping-pong in post closes the loop. The result is a clean, very small sway without leaf
  flutter. A video model is still the better tool for the tree.
- **Awning: fails.** No travelling fold. Small unordered repaints at the cloth's edge.
- **Character: a one-call sheet works best, the chain is worst.** This is the reverse of the fountain. The
  man stays the same man in every method. No method makes the legs alternate: the second half of the
  cycle is a copy of the first half. A drawn grid does not fix where the figure stands in its cell.
  After trimming and aligning in post the sheet gives a usable-looking 8-frame strip. Handed back.
- **Fountain, tiled sheet:** registered to the pixel, but the water is not ordered. **Fountain, second
  chain:** less drift, weaker flow. The handed-back fountain loop stays the one from the first run.

## Tree crown (crop x 1712..2224, y 856..1368, 512 x 512, sent at 2x)

| | Chain 1: 11 turns, phases named (gust builds, holds, eases, swings back) | Chain 2: 5 turns, "the whole crown sways, 3 px per frame at game size", build-up only |
|---|---|---|
| Cost, time | 0.53 USD, 82 s | 0.21 USD, 38 s |
| Stillness (still parts, frame to frame; JPEG floor 2.2) | 0.99, no shift | 0.91, no shift |
| Share of the crop that changes | 7 % (15 % of the tree) | 20 % (the whole crown) |
| Ordered? Difference to frame 1 per frame | 2.3, 3.4, 7.5, 9.8, 11.3, 13.9, then **2.2, 2.4, 2.3, 2.3, 2.0** | 7.2, 10.8, 13.6, 15.0, 17.0: rises every frame |
| What moves | A thin rim on the right edge of the crown creeps for 6 frames. The inner crown does not move | The whole crown shifts as one: 0.4 px per frame on average, 1.7 px in x and 2.0 px in y after 5 frames, 4 px at most. Asked for: about 15 px after 5 frames |
| Return and seam | "Swing back one third" and "two thirds" were ignored: frames 6 and 7 went further out. Frame 8 **snaps** back to the master (jump 13.7 against 2 to 6). Frames 8 to 12 are the master again (1.5 = noise): the small swing to the left was not painted | Not asked. Ping-pong in post (frames 2 3 4 5 6 5 4 3): steps 5.7, 5.4, 3.3, 4.9 and back, no seam by construction |

Compared with the fountain: for water the chain gave clear, ordered travel of 2 to 3 px per frame. For the
tree the model is far more careful. With the same kind of keep clause it changes almost nothing; when told
to move everything it moves the crown as one rigid piece by a fraction of a pixel per frame. It follows
"more than before" but not "back to where it was", except as a hard jump. There is no leaf flutter and no
bending of single branches, which is what made the video-model tree look alive. So: the chain result for
the tree is ordered and still, but it is a slow lean, not wind in leaves.

Handed back as `tree` all the same, so it can be judged in the page: 8 frames, 8 fps, through a mask made
from the measured changes. Check by eye whether a 1 to 2 px sway is visible at all and whether the turn
at both ends looks natural. Proofs: `flip_tree_frames.jpg`, `flip_tree_diff.jpg`, `flip_tree_raw_8fps.webp`
(chain 1, with the snap), `flip_tree2_frames.jpg`, `flip_tree2_diff.jpg`, `flip_tree2_pingpong_8fps.webp`.

## Awning (crop x 0..448, y 760..1144, sent at 2x; 7 turns, 0.31 USD, 48 s)

- Stillness 0.91, no shift. Only 5 % of the crop changes.
- Not ordered. Difference at 1 to 6 frames apart: 6.4 / 6.9 / 5.6 / 8.0 / 6.4 / 5.6 (flat).
- What changes: the corner of the cloth at the left pole flips between two shapes, the scalloped front edge
  wiggles by a pixel, a few fold lines come and go. No fold travels across the cloth.
- Frame 8 was asked to lead back to frame 1. It is a near copy of frame 7 instead (2.2), 9.2 away from frame 1.
- Not handed back. Proofs: `flip_awn_frames.jpg`, `flip_awn_diff.jpg`, `flip_awn_raw_8fps.webp`.

## Character walk cycle

Reference: `page/figure/front.png` (98 x 220, front view; `left.png` did not exist). All outputs
transparent. Numbers: figure height = alpha box height; foot = lowest opaque pixel; head centre = middle of
the top 12 % of the figure; leg spread = width of the lowest 12 %. "Copy" = two frames differ by 5 to 10
where different poses differ by 12 to 22.

| Method | Cost, time | Same man | Size (height spread) | Foot line, head centre (raw) | Leg cycle | Copies |
|---|---|---|---|---|---|---|
| (a) Chain, 8 turns, phase named per turn, 1024 px | 0.61 USD, 180 s | Yes | 837 to 934 px, **11.5 %**. Frames 5 and 6 are bigger | Foot line moves 40 px, head centre 6 px | Spread 346, 255, 158, 393, 389, 388, 158, 346. Expected wide, mid, narrow, mid twice. Got three wide frames in a row | Frame 7 = frame 3, frame 8 = frame 1 |
| (b) Sheet 4 x 2 with a drawn grid as image 1, 2048 x 1024, run 1 | 0.17 USD, 93 s | Yes | 414 to 442 px, 6.6 % (part of it is real body bob) | Foot line 36 px, head centre 5 px. Ground line of the guide was at 450: feet at 454 to 490 | 212, 228, 74, 227, 277, 228, 67, 205: contact, a deep "down", passing, "up" | 6 = 2, 7 = 3, 8 = 4 |
| (b) same, run 2 | 0.20 USD, 109 s | Yes | 372 to 408 px, 9.0 % | Foot line 29 px, head centre 21 px | 185, 211, 63, 174, 187, 211, 51, 175 | 5 = 1, 6 = 2, 7 = 3, 8 = 4 |
| Control: the same sheet without the grid image | 0.17 USD, 88 s | Yes | 422 to 449 px, 6.2 % | Foot line 33 px, head centre 13 px | 227, 164, 68, 193, 288, 163, 64, 268: closest to the expected pattern | 6 = 2, 7 = 3 |
| (c) Extra: 8 single frames, each from one reference frame plus a drawn stick-figure pose | 0.55 USD, about 50 s in parallel | Yes, most constant | 817 to 844 px, **3.2 %** | Foot line 27 px, head centre 0 in 7 of 8 frames. Size and place come from the reference frame, not from the stick figure | 370, 294, 158, 396, 394, 405, 158, 158. Wide and narrow follow the guide roughly. Frame 8 ignored its guide | 8 = 3 (the reference frame) |

What this says:

- **Same man: yes, everywhere.** Face, hair, tunic, stripes, belt, cloak and boots hold in all 40 figures.
- **Same size and foot position: no, in no method, but post fixes it.** The chain is worst (it suddenly
  paints two frames 10 % bigger). Sheets vary 6 to 9 %, part of which is the body sinking and rising.
- **The grid guide does not fix registration.** The model puts one figure in each cell and does not draw the
  lines, with or without the guide. Inside the cell the figure floats 29 to 36 px up and down with the
  grid and 33 px without it. Head centre: 5 and 21 px with the grid, 13 px without. No measurable gain.
  For a sprite this matters little: trim each cell, scale all by one factor, put the head centre and the
  lowest foot on fixed places. That is what `flip_walk.py` does.
- **The legs do not alternate.** Every method paints one step (contact, down, passing, up) and then repeats
  it for the "mirrored" half, often as a pixel-near copy. Naming near and far leg, and even drawing them
  in red and blue, did not change that. In a side view at 104 px a repeated step reads almost like two
  steps, because the two legs look alike. Up close it is the same leg leading every time.
- **Order inside the step: right in the sheets.** Contact (wide), down (body low), passing (legs together,
  body high), up (push-off). The "down" frame is a deep lunge, deeper than a calm walk. The chain and the
  pose-guided frames mostly swap between two poses: stride and legs together.
- **Loop: yes for the sheets.** Frame 8 is an "up" pose and leads into the contact of frame 1 just as frame
  4 leads into frame 5.
- **Camera: not the game camera.** All figures are seen nearly from eye level, in three-quarter side view,
  like the reference. None shows the 38 degree view from above.
- I could not watch the cycle play. The lunge may read as a bouncy, hurried walk. Judge by eye:
  `flip_walkf_8fps.webp` (handed back), `flip_walks_8fps.webp` (grid sheet), `flip_walkc_8fps.webp` (chain).
  Strips: `flip_walkf_norm.jpg`, `flip_walkf_raw.jpg`, `flip_walks_raw.jpg`, `flip_walks2_raw.jpg`,
  `flip_walkc_raw.jpg`, `flip_walkp_guides.jpg` (results above their stick-figure guides).

Handed back: the control sheet (no grid), because its leg spread follows a walk best and it has the fewest
copies. `page/figure/walk_left/00.png` .. `07.png`, each 260 x 250 RGBA, one scale for all frames, head
centre at x 130, lowest foot at y 241 or 242, figure 214 to 228 px tall (the difference is the body bob).
`page/figure/walk.json`: `{"frames_n": 8, "fps": 8}`.

What it means next to live 3D characters:

- **Player: no.** The player turns in any direction, stops, starts and is seen at up to 2x zoom. A sprite
  needs one sheet per direction (8 or more), has no in-between when turning, takes no light from the lamps
  and casts no shadow, and the same-leg step shows at that size. The model also does not hold the camera angle.
- **Background extras: maybe.** For a far, small figure that crosses the screen sideways, an 8-frame strip
  at 0.17 USD and 90 s is cheap, and identity is stable. Open points: the camera angle, the lunge, the
  missing leg change, and a second direction (not tested). I would test one extra in the page before
  planning a crowd on it.
- A 3D figure with a painted texture (the present way) stays the safer base for anything that is watched closely.

## Fountain: the two tests left from the first run

| | Tiled sheet: the crop tiled 5 x 2 as input, one edit call | Second chain: 13 turns, "one eighth of the gap per frame" |
|---|---|---|
| Cost, time | 0.14 USD, 81 s | 0.88 USD, 156 s |
| Stillness | 2.2 frame to frame (cells are at 1x; JPEG floor 2.16). **Shift 0 px in all 10 cells.** Cell 1 is the master (water 2.0) | 0.89, no shift |
| Water, frame to frame | 5.0 | 7.4 |
| Ordered? (1 to 5 frames apart) | 5.2 / 6.2 / 6.7 / 7.0 / 7.0. Ring profiles do not travel (best shift 0 px). Looks like branch: jitter in place | 7.4 / 8.2 / 8.6 / 8.7 / 8.7. Weaker than the first chain (8.5 to 12.5). Front splash: rings stay. Left splash: rings travel 9 px per frame at 2x, faster than in the first chain, not slower |
| Drift, seam | Seam 1.4x | Much less drift than the first chain: ripple contrast 15.2 to 15.8 (first chain 15.3 to 17.7). Hard seam 1.3x; cross-fade to 10 frames 1.0x |

- **A tiled input fixes sheet registration for patches.** The free sheet was 6 to 7 px off; the tiled one is
  0 px off. It costs a quarter of a chain. But the motion is unordered, so it is only good for things
  that may flicker in place (glitter on water, a flame), not for flow.
- **The step size cannot be set by the prompt.** Asking for smaller steps did not give smaller steps.
- **Chains differ from run to run** (no seed). The first chain had clear travelling rings at both splashes,
  the second only at one. Plan for two or three chains and pick by kymograph (`flip_kymograph2.jpg`).
- The handed-back fountain loop is unchanged (first chain, 6 frames).

## Hand-back after the second run

`page/anim/anim.json` is a list with one entry per patch:
`{"name", "x", "y", "w", "h", "ext", "fps", "mask", "frames_n", "plate"}`. `x`, `y` = canvas position of
the patch's top-left corner; frames are `page/anim/<name>/00.<ext>` ..; `mask` = file in the same folder,
white = moving, feathered; `plate` = `"morning"`.

| Entry | Place and size | Frames | Loop made by | State |
|---|---|---|---|---|
| `fountain` | x 1212, y 928, 640 x 512 | 6, 8 fps | chain, water-only paste, 3-frame cross-fade | Best result of the track. Judge the 0.75 s repeat by eye |
| `tree` | x 1712, y 856, 512 x 512 | 8, 8 fps | chain 2, crown-only paste, ping-pong | Clean but very small sway. May be too little to see |

No awning entry. Walk cycle: `page/figure/walk_left/` and `page/figure/walk.json`, see above.

## What I would do in a game pipeline, after both runs

- Small calm water: chain, as written in the first part. Make two or three chains, pick by kymograph.
- Glitter or flicker in place: one tiled-sheet edit.
- Tree, cloth, flag, smoke, falling water: video model. The image model keeps these still parts perfectly
  but does not make the motion.
- Walking extras: one sheet per direction, aligned in post, if a test in the page looks right. Not for the player.
- Always: the model does not close loops, does not return to an earlier state smoothly and does not obey
  step sizes. Close loops in post (cross-fade for flow, ping-pong for sway).
