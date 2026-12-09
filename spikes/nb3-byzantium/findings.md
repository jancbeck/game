# Nano Banana 3 spike: the inn corner in Byzantium

Date: 2026-12-09. Model: `gemini-nano-banana-3` over the public Gemini API. 155 calls,
14.56 USD of the 50 USD cap (`ledger.csv`). The work ran in two parts: the account ran out of
prepaid credit at 7.87 USD (HTTP 402) and the rest ran after a top-up. What is still open is
listed in section 10.

The test scene is one hard screen: an inn with an outside stair and a timber gallery, a shop
with an awning, a passage and an alley behind the inn, a fountain, a tree, a cart, jars and a
stepped road. A figure must be hidden behind each of these, walk up the stair, stand behind
balusters and vanish in the alley.

To look at it: `cd spikes/nb3-byzantium/page && python3 -m http.server 8765`, then open
`http://localhost:8765`. The page needs a server; opened as a file it stays black. Click to walk. `M` switches the occlusion method, `P` the plate
(`sun_afternoon` and `sun_early` have matching shadows), `S` the figure's shadow, `B` walk
blocking by painted props, `A` the fountain loop (morning plate), `T` tints what is in front
of the figure, `Z` shows zones and blocked ground, `R` walks a tour. A recording of the tour is in
`evidence/core/07_walk_tour_afternoon_3x_speed.webm`.

## 1. Short answers

| Question | Answer | Evidence |
|---|---|---|
| Can a figure hide behind painted houses, posts, foliage? | Yes, with paint for the outline and a box model for the distance | `evidence/core/03_occlusion_modes_*.jpg` |
| Can it walk up a painted stair and stand behind balusters? | Yes | same, rows `stair_*`, `gallery_*` |
| Does the layer split work in one call? | The cutouts yes, the background plate no | `evidence/core/05_layers_from_one_call.jpg` |
| Do relit plates keep the geometry? | Yes, to under 0.1 px, so one set of cutouts serves all plates | `evidence/edit/06_alpha_fit_branch_200pct.jpg` |
| Long shadows that stop at walls? | Yes, from the hidden box model | `evidence/shadow/01_*.jpg`, `02_*.jpg` |
| Painted shadows that agree with the live ones? | Yes, when the box model lays the shadows and the painter only polishes them: 1 to 3 px | `evidence/shadow/10_*.jpg`, `07_*.jpg` |
| A sun that moves over the day? | Yes, from a shadowless plate. Two suns tested | `evidence/shadow/10_*.jpg` |
| Painted props that block walking? | Yes, from the layer masks | `evidence/core/08_walk_blocking_from_masks.jpg` |
| A painting without a box model? | Pretty, but the model picks its own camera | `evidence/core/11_paint_first_no_box_model.jpg` |
| Flipbook loops? | Calm water yes, with work. Jets, tree crown and awning no. A walk cycle keeps the man but repeats one step | `evidence/flip/` |
| A figure painted at the game camera? | Yes, over a mannequin render: 37° to 44° where 38° was asked | `evidence/probe/13_*.jpg`, `15_*.jpg` |
| Whole district as one map, then upscale? | Map yes. Upscale adds no detail. A repaint of a crop does | `evidence/district/` |
| SVG as vectors? | The layer task gives rasters. A plain request gives real polygons: doors to 4 px, walk area off by 16 px | `evidence/probe/07_svg_layers.jpg`, `14_*.jpg` |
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

**Second run.** The same prompts again gave a second master and a second split
(`evidence/core/09_second_master_and_split.jpg`, `10_second_split_details.jpg`). One setting
differed: the second split asked for a transparent background, the first did not.

- Posts, deck, stair wall and roofs sit on the box outlines again. The soft things differ
  again: crates and a bench appear in front of the shop, the jars stand in one row.
- All 9 object layers come at 0 px offset again, with clean alpha.
- The background plate is repainted again (55 % of the frame differs).
- The gallery front has the deck floor baked in again. This defect is repeatable, so the
  extra call for that layer belongs in the pipeline.
- The split prompt still named "the pier" from the first master. The second master has no
  pier, and the model invented one for that layer. A layer list must be written from the
  picture it is used on.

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
- **Walk blocking from the boxes misses what the painter added.** The figure could stand on
  the fountain's extra ring. Fixed in the page with footprints from the layer masks
  (section 5).
- **Without a box picture the camera is the model's own.** The prompt gave the projection,
  38° elevation, 11° turn and 73 px per metre in words. The result is a 45° isometric view
  at about twice the scale (`evidence/core/11_paint_first_no_box_model.jpg`). The same
  happened with the figure: words do not set a camera, a picture does.
- **The background plate of the split is repainted.** It differs from the master on 58 % of
  the frame and has invented terraces behind the objects. Do not use it as a plate. A prop
  that must move or vanish needs its own repaint of the ground under it.
- **One layer was wrong.** The gallery front came with the deck floor filled in behind the
  balusters. One extra call with a list of what is not part of the subject fixed it
  (`prompts/extract_screen.txt`, 0.13 USD).
- **Baked shadows stay unless an edit is only about them.** The master was asked for
  overcast light and still has soft shadows to the right. Afternoon, dusk and night keep
  them. A new master from a flat-lit box picture with "no cast shadows" in the prompt has
  them too. An edit whose only job is "remove every cast shadow" takes the object shadows
  out and leaves a faint rest of the inn's shadow on the street: the street in shadow goes
  from 71 % to 79 % of the sunlit brightness
  (`evidence/shadow/08_shadowless_edit_vs_new_master.jpg`, 0.07 USD, 22 s).
- **Brightness is not repeatable.** The same dusk prompt gave mean luminance 85 and 67
  (`evidence/edit/13_dusk_four_runs.jpg`).
- **A chain of relights hardens.** Six turns keep geometry under 0.1 px, but from turn 4
  grain and dark outlines build up, and lamp fixtures stay after the lamps go out
  (`evidence/edit/08_chain_detail_200pct.jpg`). Relight in one hop from the master.
- **Prop size is not predictable.** Asked for 250 px, got 421. Asked for 500, got 860.
  Scale by the alpha box afterwards (`evidence/probe/02_props_scale_tests.jpg`).
- **Words do not set the figure's camera.** The front view came from about 20° above, the
  game camera is 38°, and stronger wording did not change it. A mannequin picture does set
  it (section 9).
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

**The sun must match the painting. Three ways were tested** (`suncheck.py` compares the
painted shadow with the box model's shadow on the ground):

| How the painted shadows are made | Overlap with the box shadow (IoU) | Edge distance, median / 90 % |
|---|---|---|
| Relight by words ("late afternoon sun"), then fit a sun to it (`sunfit.py`) | 0.40 | 14 px / over 40 px |
| Relight with the sunlit box picture as a second image, afternoon | 0.72 | 5 px / 23 px |
| The same, early sun from the other side | 0.45 | 27 px / over 40 px |
| Shadows multiplied onto the shadowless plate from the box model, then one polish call | 0.97 and 0.98 (two suns) | 1 px / 2 to 3 px |
| A new master painted from the sunlit box picture | 0.94 on the street | not measured |

- **Words only:** the painter's shadows fit one sun to about 1 m, and the figure casts a
  live shadow inside a painted one (`evidence/shadow/03_*.jpg`, first column).
- **Box picture as a guide image:** a soft hint. For the early sun the model kept the old
  shadow of the inn and added half of the new ones (`evidence/shadow/11_*.jpg`).
- **Film, then polish:** the computer lays the shadows, the painter only makes them look
  painted. The polish call keeps every edge (`prompts/sun_polish.txt`, 0.09 USD, 40 s).
  Tested with two suns: afternoon from the south-west and an early sun from the south-east
  (`evidence/shadow/10_sun_plates_film_then_polish.jpg`).
- On these plates the figure's shadow and the painted shadows agree. The figure standing in
  the inn's painted shadow is dark and casts nothing, and at the shadow's edge its own
  shadow starts on the lit ground (`evidence/shadow/07_*.jpg`; page plates `sun_afternoon`
  and `sun_early`).
- A master painted from the sunlit box picture also follows the guide, including the
  stepped shadow edge on the flights (`evidence/shadow/09_master_from_sunlit_boxes.jpg`).
  It is a new painting, so it needs its own layer split.

Limits of the film method:

- The shadow has the shape of the boxes. The tree casts a blocky crown, the gallery a solid
  slab without baluster gaps. Better proxies for those few things would fix it (section 5).
- The plate is two edits away from the master (shadow removal, then polish). Edges still sit
  within 1 px on 99.8 % of the master's edges.
- The shadow removal leaves a faint rest of the old inn shadow, visible where the new sun
  lights that street.

Since the shadows now come from the box model, the engine could also cast them live on the
shadowless plate, for any time of day, and skip the painted sun plates. That trades the
painter's bounce light for a continuous day. Not built.

## 5. Can the painted 2D assets become 3D models for collisions and shadows?

Three different jobs, with different answers.

- **Collisions: no 3D model needed, and now built.** Walking is a ground-plane question. A
  prop of height h shows on screen as its footprint swept upwards by h, so the footprint is
  the part of the layer's mask that is still mask h higher up (`build_page.py`, `SOLID`).
  Grown by the figure's radius, this blocks the walk. The page routes around it on a 0.25 m
  grid (`pathIn` in `page/app.js`, 8.5 ms per route). The fountain's extra ring, the turned
  cart and the invented pier are solid now (`evidence/core/08_walk_blocking_from_masks.jpg`;
  `B` switches back to the boxes). The cart's thin shafts are not blocked.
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

**Second run** (56 more calls, 3.77 USD):

| Subject | Result | Cost |
|---|---|---|
| Tree crown, chain | Ordered, but a rigid lean of 0.4 px per frame where 3 px was asked. "Swing back" is ignored or comes as a snap. No leaf flutter | 0.21 to 0.53 USD |
| Awning, chain | Fails. No fold travels; the cloth edge flickers | 0.31 USD |
| Walk cycle, 8 frames in one sheet | The same man in all frames. Size varies 6 to 9 %, fixed in post. The legs never alternate: one step is painted twice. Camera near eye level | 0.17 USD, 90 s |
| Walk cycle, chain | Worst: two frames 10 % bigger, three wide poses in a row | 0.61 USD |
| Fountain, the crop tiled 5 × 2 as input | Registered to 0 px (the free sheet was 6 to 7 px off). Water flickers in place, no flow | 0.14 USD |
| Fountain, second chain | Rings travel at one of two splashes only. Chains differ from run to run | 0.88 USD |

- The tree is in the page as a ping-pong loop made in post (`page/anim/tree/`, morning
  plate). At 1 to 2 px it is hardly a sway.
- The step size and the way back cannot be set by the prompt. The model follows "more than
  before" and does not follow "back to where it was".
- A tiled input fixes registration for a patch. Use it for things that may flicker in
  place (glitter, a flame).
- The walk strip is in `page/figure/walk_left/`, not wired into the page. I looked at the
  frames: the man is the same, the step repeats. For the player it is out: one sheet per
  direction, no light from lamps, and the same-leg step shows at 2× zoom. For a small extra
  crossing far away it may do at 0.17 USD.

A video model stays the better tool for jets, flags and tree crowns. The chain is usable for
small calm water at about 0.6 to 0.9 USD per 10-frame loop, and two or three chains are
needed to pick one.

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
- **Layered SVG** (`task: SVG_LAYERING`, 0.56 USD, 53 MB): ten named groups, each a
  full-canvas raster, no vector shape at all. It also replaces painted shadows with filter
  shadows. No gain over the layer split
  ([developer guide](https://cloud.google.com/blog/topics/developers-practitioners/devs-guide-to-nano-banana-3)).
- **Vector SVG by plain request** (0.18 USD at thinking medium, 100 s): a 3.5 kB file with
  real polygons in four named groups, no raster. Doors land within 0 to 4 px at the sides
  and top. The walkable polygon has IoU 0.82 with the free ground, its border is 16 px off
  in the median, and one piece runs over a roof. Building footprints are poor: hidden
  corners are 77 to 570 px off and two names are swapped. The same request at thinking high
  thought until MAX_TOKENS and returned nothing for 0.49 USD
  (`evidence/probe/14_svg_vector_overlay.jpg`). Use: a first draft of door and hotspot
  boxes on a finished painting. The box model's zones stay exact.
- **A mannequin sets the figure's camera.** A capsule man rendered at 38°, facing front,
  back, left and right, goes in as image 1 ("paint over exactly this pose, size and
  camera"). Feet follow it to 1 to 9 px, and the elevation measured from the feet is 38.2°,
  38.0°, 44° and 37.2°. All four views share one scale because they share the mannequin's
  canvas. Two traps: a character reference in the same view as the one asked for is copied
  and the mannequin ignored, and garment sides must be named as picture sides or the cloak
  flips (`evidence/probe/13_figure_views_free_vs_mannequin.jpg`, six calls, 0.40 USD).
  The four views are in the page with a ground anchor per view and cast their own
  silhouette as shadow (`evidence/probe/15_four_views_in_page_with_shadow.jpg`).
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
- Spent, both parts: flipbook 5.18 (79 calls), cutouts, figure and maps 2.85 (27), district
  2.03 (11), edits and relights 1.92 (22), layer splits 1.36 (3), masters 0.61 (5), sun
  plates and the shadowless plate 0.51 (5), smoke tests 0.12 (3). Total 14.56 USD of the
  50 USD cap. One call ended with MAX_TOKENS and cost 0.49 USD for nothing.
- One screen with its cutouts, a shadowless plate and two sun plates costs about 1.2 USD.
- Thinking high on a hard request can run out of tokens. Medium was enough for everything
  that worked here.

**Still not run:**

- The end of the relight chain (back to morning after 6 turns).
- More than one take per figure view, and a walk cycle over mannequin frames.
- A second sun plate set on another master (the film method was run on one master, two suns).
- Any 2D to 3D model on a painted prop (needs the Mac's GPU; section 5 is from reading).

## 11. Proposal for the next round

1. Port the page to Godot as one screen: a quad per layer that writes depth from the
   layer's depth texture and alpha from the mask, the real 3D figure tested by the GPU, the
   sun's shadow map on the box model, and the walk mask from the layers. This replaces the
   2D stand-in and tells us whether the method holds at 2× zoom with a lit 3D figure.
2. Night on the same screen: a lamp as a live light on the box model over the night plate.
   In the harbour test the lamp light looked like bloom (`POSTMORTEM.md`), so it is the next
   hard case.
3. One walk cycle over eight mannequin frames (about 0.6 USD), only for a background extra.
4. On the Mac: one prop through TRELLIS 2, registered to its mask, as the shadow receiver
   (section 5).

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
