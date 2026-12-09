# Nano Banana 3 spike: the inn corner in Byzantium

Date: 2026-12-09. Model: `gemini-nano-banana-3` over the public Gemini API. 76 calls,
7.87 USD (`ledger.csv`). The spike stopped when the API account ran out of prepaid credit
(HTTP 402), so some tests did not run. They are listed in section 10.

The test scene is one hard screen: an inn with an outside stair and a timber gallery, a shop
with an awning, a passage and an alley behind the inn, a fountain, a tree, a cart, jars and a
stepped road. A figure must be hidden behind each of these, walk up the stair, stand behind
balusters and vanish in the alley.

To look at it: `cd spikes/nb3-byzantium/page && python3 -m http.server 8765`, then open
`http://localhost:8765`. Click to walk. `M` switches the occlusion method, `P` the plate,
`S` the shadows (afternoon plate), `A` the fountain loop (morning plate), `T` tints what is in
front of the figure, `R` walks a tour. A recording of the tour is in
`evidence/core/07_walk_tour_afternoon_3x_speed.webm`.

## 1. Short answers

| Question | Answer | Evidence |
|---|---|---|
| Can a figure hide behind painted houses, posts, foliage? | Yes, with paint for the outline and a box model for the distance | `evidence/core/03_occlusion_modes_*.jpg` |
| Can it walk up a painted stair and stand behind balusters? | Yes | same, rows `stair_*`, `gallery_*` |
| Does the layer split work in one call? | The cutouts yes, the background plate no | `evidence/core/05_layers_from_one_call.jpg` |
| Do relit plates keep the geometry? | Yes, to under 0.1 px, so one set of cutouts serves all plates | `evidence/edit/06_alpha_fit_branch_200pct.jpg` |
| Long shadows that stop at walls? | Yes, from the hidden box model | `evidence/shadow/01_*.jpg`, `02_*.jpg` |
| Painted shadows that agree with the live ones? | Partly. The painter's shadows fit one sun direction to about 1 m | `evidence/shadow/05_*.jpg` |
| Flipbook loops? | Calm water yes, with work. Jets no. Character not tested | `evidence/flip/` |
| Whole district as one map, then upscale? | Map yes. Upscale adds no detail. A repaint of a crop does | `evidence/district/` |
| SVG layers as vectors? | No. Every SVG layer is a raster | `evidence/probe/07_svg_layers.jpg` |
| Depth or segment maps from the model? | Not good enough to replace a box model | `evidence/probe/10_*.jpg` |

## 2. The pipeline that held

1. **Box model first** (`blockout.py`). Boxes in metres, the game's orthographic camera
   (elevation 38°, yaw 11°, 2560 × 1440, 73 px per metre). It writes a shaded picture, a
   depth buffer, an id map and the walk zones. No Blender is needed for this step.
2. **One painting over the box picture** (`prompts/master.txt`, 2560 × 1440, 0.12 USD, 56 s).
   The custom size is returned exactly
   ([model page](https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3)).
3. **One call splits the painting into 10 named layers** (`prompts/decompose_all.txt`,
   0.63 USD, 187 s). Each layer comes back on the full canvas at 0 px offset, with clean
   alpha: gaps in the foliage, wheel spokes, single balusters
   ([transparent images](https://docs.cloud.google.com/gemini/platform/models/capabilities/transparent-images)).
4. **The layers are used only as cutout masks.** The colour always comes from the current
   plate. That removes seams, and one set of masks serves every relit plate.
5. **Per figure pixel, the mask says where an object is and the box model says how far it
   is.** Each layer gets the depth of its own boxes, spread 90 px beyond the box outline so
   that the painted outline can differ from the box outline. Page mode `hybrid`.

Checked on 26 spots and a 100-frame walk through every zone, on the morning and the
afternoon plate: behind the fountain rim, up the stair behind the stair wall, on the gallery
with legs visible between balusters, under the gallery behind posts, under the awning, half
hidden at the roof corner, gone in the alley, under the tree with a leaf-accurate edge,
behind the cart.

Two simpler methods are in the page for comparison:

- `layers` (draw the whole layer over the figure when it stands behind the object's
  footprint) fails at building corners: the figure is drawn over the inn's roof corner in
  the passage.
- `depth` (box depth only) cuts the figure along box edges. The tree crown, the cart and the
  fountain are wrong by up to 0.5 m.

## 3. Limits of the model

Each line is one run unless it says otherwise. The model has no seed.

- **The painter keeps structure and changes soft things.** Posts, deck, stair and walls sit
  within a few pixels of the boxes. The tree crown is about 0.5 m wider, the fountain got a
  second step ring, the cart is turned, a tiled pier was invented next to the jars, and the
  building at the frame edge reaches about 190 px lower
  (`evidence/core/02_blockout_outlines_on_master.jpg`).
- **Walk blocking still comes from the boxes.** Where the painter added something, the
  figure can stand in it: on the fountain's extra ring
  (`evidence/shadow/02_*.jpg`, first column).
- **The background plate of the split is repainted.** It differs from the master on 58 % of
  the frame and has invented terraces behind the objects. Do not use it as a plate. A prop
  that must move or vanish needs its own repaint of the ground under it.
- **One layer was wrong.** The gallery front came with the deck floor filled in behind the
  balusters. One extra call with a list of what is not part of the subject fixed it
  (`prompts/extract_screen.txt`, 0.13 USD).
- **Baked shadows stay.** The master was asked for overcast light and still has soft
  shadows to the right. Afternoon, dusk and night keep them in place. The dusk prompt asked
  for no shadows and kept them (`evidence/edit/09_shadows_master_afternoon_dusk.jpg`).
- **Brightness is not repeatable.** The same dusk prompt gave mean luminance 85 and 67
  (`evidence/edit/13_dusk_four_runs.jpg`).
- **A chain of relights hardens.** Six turns keep geometry under 0.1 px, but from turn 4
  grain and dark outlines build up, and lamp fixtures stay after the lamps go out
  (`evidence/edit/08_chain_detail_200pct.jpg`). Relight in one hop from the master.
- **Prop size is not predictable.** Asked for 250 px, got 421. Asked for 500, got 860.
  Scale by the alpha box afterwards (`evidence/probe/02_props_scale_tests.jpg`).
- **The figure's camera is wrong.** The front view is seen from about 20° above, the game
  camera is 38°. Stronger wording did not change it (`evidence/probe/06_figure_front_only.jpg`).
- **Upscale adds pixels, no content.** 2K to 8K keeps geometry at 0 px and turns a handcart
  into barrels (`evidence/district/04_*.jpg`).

## 4. Player shadows

Question: a long shadow that follows the place. Sun from the left, the shadow falls to the
right, meets a wall, climbs it, and does not show up behind the wall.

**This works from the hidden box model, and the picture is never read.** Built in
`page/app.js` (`castShadow`, `shadeFigure`) and `blockout.py` (`sun_map`):

- The box model is drawn once from the sun's side into a depth map (a shadow map).
- For every screen pixel near the figure, the page takes the world point of the visible box
  surface, walks towards the sun, and checks whether the figure's own silhouette is in the
  way. So the shadow has the figure's shape.
- The receiver is whatever surface is visible there. The shadow lies on the ground, climbs
  the stair wall and the inn wall, and steps over the stair treads
  (`evidence/shadow/01_shadow_ground_and_walls_on_off.jpg`, `02_*.jpg`).
- A point the sun does not reach gets no figure shadow. This is why nothing appears behind a
  wall or inside a building's shadow.
- The figure goes dark when it stands in a building's shadow, row by row, so it can be half
  in the sun (`evidence/shadow/03_*.jpg`).
- Cost: 5.6 ms per frame in plain JavaScript on the CPU. In Godot this is one shadow-map
  lookup in the plate's shader.

**The sun must match the painting.** I fitted a sun to the shadows in the afternoon plate
(`sunfit.py`): the sun stands in the south-west, 45° high. The box model's shadow edge then
follows the painted shadow of the inn across the stepped road
(`evidence/shadow/05_blockout_shadow_edges_on_painted_afternoon.jpg`). The fit is not exact:

- The painted inn shadow is up to about 1 m longer than the box shadow at its top end.
- Painted post and cart shadows are shorter than a 45° sun gives, and point slightly
  different ways.
- Where the two disagree, the figure casts a live shadow inside a painted shadow
  (`evidence/shadow/03_*.jpg`, first column).

The fix to test next: give the painter the sunlit box picture with hard shadows
(`page/geo/blockout_afternoon.png`, `evidence/shadow/06_*.jpg`) as the base, so the painted
shadows start where the geometry puts them. The call could not run (credit).

A day cycle with a moving sun needs a master without baked shadows. Section 3 says the model
keeps them. Options: one sun direction for all plates of a place, or a master painted from a
shadowless box picture (untested).

## 5. Can the painted 2D assets become 3D models for collisions and shadows?

Three different jobs, with different answers.

- **Collisions: no 3D model needed.** Walking is a ground-plane question. The fix for
  section 3's gap is a footprint per layer: take the layer's mask, keep the part that
  touches the ground, and block the walk there. Low props (fountain, cart, jars) can use the
  rule "feet hidden by the mask means inside the object". Not built in this spike.
- **Hiding the figure: the box model is enough.** The paint gives the outline, so a box that
  is 0.5 m off does not show (section 2).
- **Receiving shadows: this is where shape matters.** The figure's shadow on the painted
  cart or the tree crown follows the box, and the cart box is not where the painted cart is
  (`evidence/shadow/03_*.jpg`, last column). A better proxy per prop would fix that.

Image-to-3D models such as [TRELLIS](https://github.com/microsoft/TRELLIS),
[Hunyuan3D-2](https://github.com/Tencent/Hunyuan3D-2),
[Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) and
[SAM 3D Objects](https://github.com/facebookresearch/sam-3d-objects) take one cutout and
return a mesh. I could not run one here: no GPU in this container and no key for a hosted
one. `timings.csv` shows TRELLIS 2 weights are already on the Mac, so the test is cheap
there. What it has to prove:

1. **Registration.** The mesh comes in its own frame and scale. It must be turned and
   scaled until its outline in the game camera matches the layer mask. The mask and the
   known camera make this a small search (yaw, scale, ground position), scored by overlap.
2. **The hidden side.** The model invents the back. For shadows and collisions that is fine
   as long as the footprint is plausible.
3. **Props only.** For buildings, stairs and the gallery the boxes are already exact and a
   generated mesh would be worse.

My recommendation: boxes for architecture, mask footprints for collisions, and image-to-3D
only for the few organic props that receive visible shadows (cart, tree, fountain). The
generated mesh would replace that prop's box in `blockout.py`, and everything else stays.

## 6. Flipbook animation

Tested on the fountain with three methods, one run each (`evidence/flip/notes.md`).

| Method | Still parts stay still? | Water motion | Cost |
|---|---|---|---|
| Chain: "paint the next frame", 9 turns | Yes, 0.97 of 255, below JPEG noise | Ordered: rings travel outward 2 to 3 px per frame | 0.57 USD, 105 s |
| Branch: every frame one hop from the master | Yes, 1.01 | Not ordered: rings jitter in place | 0.51 USD |
| Sheet: 10 cells in one image | No, rows sit 6 to 7 px apart | Mixed with the misregistration | 0.12 USD |

- The model does not close the loop by itself, and the chain drifts. A loop needs a
  water-only paste and a cross-fade. The result is 6 frames at 8 fps (0.75 s), in the page
  on the morning plate (`A` key, `page/anim/`). It stays inside the basin and the figure is
  still hidden correctly behind the rim
  (`evidence/flip/fountain_loop_in_page_still_vs_frame3.jpg`).
- The falling jets only shimmer in every method.
- The first hop redesigns the water, so the master's own water cannot be a loop frame.
- I have seen single frames and difference pictures. I could not watch it play. Judge
  `evidence/flip/flip_fountain_xfade6_8fps.webp` by eye.
- Not tested: tree, awning, character walk cycle (credit).

A video model stays the better tool for jets, flags and tree crowns. The chain is usable for
small calm water at about 1.2 USD per 16-frame loop (estimate).

## 7. District map and upscale

From `evidence/district/notes.md`, built on `harbor-district-layout.md`.

- **One map from a labelled plan works.** All 16 named buildings, the roads, piers and the
  breakwater land in the right place, to about 3 m, in three of three tries
  (`evidence/district/02_t1_candidate_a_plan_overlay.jpg`).
- **With a plan only, the model flattens buildings so every street stays visible.** That is
  a good map and a false projection. With a box model it draws the true 38° view, and then
  the back alley is hidden behind the shops.
- **The upscale task adds no detail** (2K to 8K, 0.34 USD). An 8K repaint and a native 8K
  generation hold about 2K worth of content too (`06_t2_8k_three_ways_vs_zoom_1to1.jpg`).
- **A repaint of a screen-sized crop works.** A 522 × 294 px crop repainted at 2560 × 1440
  keeps positions to 0 to 1 px and adds single tiles, cracked plaster and door planks, for
  about 0.10 USD (`07_t3_zoom_inn_input_vs_output.jpg`).
- **Two overlapping repaints agree in shape and differ in detail.** One awning is red cloth
  in one screen and tan sackcloth in the other. Giving the neighbour as a reference fixes
  the overlap and makes the rest of the screen coarser (`08_*.jpg`, `12_*.jpg`).
- The map style came out as line and wash, the screens as gouache. The prompt did not
  change that.

Use: the district picture as concept and in-game map, and screens from a box model in the
true camera. If screens are cut from the map, each place must belong to one screen.

## 8. Precise edits and long sessions

From `evidence/edit/notes.md`.

- **Mask edit works on this endpoint** with the reference types `BASE_IMAGE` and `MASK`.
  Beyond 25 px from the mask the picture is a copy of the input. A rim of 16 to 25 px
  outside the mask is repainted. Without the labels the mask is ignored.
- **Prompt-only edit with a keep clause** changes nothing over 20 of 255 outside the object.
  A pass through the model costs about as much quality as one JPEG save.
- **A red ellipse works as a second image.** Drawn on the only input it leaves a faint ghost.
- **A changed object needs a new cutout.** The covered cart of the "Act 3" plate sticks out
  of the handcart mask (`evidence/edit/10_act3_branch.jpg`).
- **Night lamps** come as painted fixtures and flames at the four places named. They do not
  flicker and no layer knows them. Lamps should stay live light on top.
- Thinking level `minimal` gave the same stability as `high` at half the price (one run).

## 9. Cutouts, figure, SVG, maps

From `evidence/probe/notes.md`.

- **Props on transparent ground work.** Clean alpha, matching style and light, contact
  shadow as partial alpha. Pasted at 73 px per metre they sit in the picture
  (`evidence/probe/04_props_composite_crop_100pct.jpg`).
- **Layered SVG** (0.56 USD, 53 MB): ten named groups, each a full-canvas raster, no vector
  shape at all. It also replaces painted shadows with filter shadows. No gain over the layer
  split ([developer guide](https://cloud.google.com/blog/topics/developers-practitioners/devs-guide-to-nano-banana-3)).
  The request for vector polygons of walkable ground dropped the connection and was not
  repeated.
- **Segment map:** 98.2 % pixel agreement with the layer masks, but balusters merged and
  holes filled. **Depth map:** rank order right (Spearman 0.947), median error 0.8 m, the
  fountain and cart 3 m too near. Neither replaces the box model.
- **Single extraction** of one object matches the one-call layer (IoU 0.997). Good for
  redoing one bad layer at 0.058 USD.

## 10. API facts and money

- Endpoint: `generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent`.
  Accepted in `imageConfig`: `imageSize` (1K, 2K, 4K, 8K or a custom size such as
  `2560x1440`), `aspectRatio`, `background`, `task` (`UPSCALE`, `SVG_LAYERING`). Rejected
  here: `imageOutputOptions`, `outputMimeType`. Opaque output is JPEG, transparent is PNG.
  `2K` at 16:9 returns 2720 × 1530.
- Prices ([Google list](https://cloud.google.com/model-garden/pricing), read 2026-12-09):
  1K 0.034, 2K 0.05, 4K 0.113, 8K 0.34 USD per image. Every layer of a split is billed as
  one image.
- Spent: master 0.12, layer split 0.63, gallery fix 0.13, district 2.03, edits 1.92,
  cutouts and maps 1.60, flipbook 1.41, smoke test 0.04. Total 7.87 USD of the 50 USD cap.
- One screen with its cutouts and three relit plates costs about 1.2 USD.

**Not run, because the account's prepaid credit ran out:**

- A second master and split, to see how often the pipeline works (everything in section 2
  is one run).
- The master painted from the sunlit box picture (section 4).
- A master with no box model at all ("paint first").
- Figure views back, left and right, and a walk cycle.
- Flipbook for the tree and the awning.
- Vector polygons from the SVG task.
- The end of the relight chain (back to morning after 6 turns).

## 11. Proposal for the next round

1. Top up the Gemini account, then run the three calls that decide the method: a second
   master and split (repeatability), the master from the sunlit box picture (shadow
   agreement), and a shadowless master (day cycle). About 3 USD.
2. Port the page's `hybrid` mode and the shadow map to Godot: one quad per layer that writes
   depth from the layer's depth texture, alpha from the mask, the real 3D figure tested by
   the GPU. This also gives the 3D figure in place of the 2D stand-in.
3. Build walk blocking from the layer masks, so that what the painter adds is solid.
4. On the Mac: one prop through TRELLIS 2, registered to its mask, as the shadow receiver.

## Sources

- Google Cloud, "A developer's guide to Nano Banana 3":
  https://cloud.google.com/blog/topics/developers-practitioners/devs-guide-to-nano-banana-3
- Google Cloud, "The ultimate prompting guide for Nano Banana":
  https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana
- Google Cloud docs, Nano Banana 3 model page:
  https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3
- Google Cloud docs, transparent images:
  https://docs.cloud.google.com/gemini/platform/models/capabilities/transparent-images
- Google Cloud, Model Garden pricing: https://cloud.google.com/model-garden/pricing
- TRELLIS: https://github.com/microsoft/TRELLIS
- Hunyuan3D-2: https://github.com/Tencent/Hunyuan3D-2
- Stable Fast 3D: https://github.com/Stability-AI/stable-fast-3d
- SAM 3D Objects: https://github.com/facebookresearch/sam-3d-objects
- Own measurements: `ledger.csv`, `evidence/*/notes.md`, and the pictures named in the text.
  The four track notes were written by sub-agents. I checked their main pictures by eye; I
  did not repeat their measurements.
- Earlier painted scene and its failure modes: `POSTMORTEM.md`,
  `.claude/skills/painted-location/SKILL.md`.
