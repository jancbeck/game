# probe track: props, figure, SVG, maps, single extraction

Model `gemini-nano-banana-3`, 2026-12-09. Master: `out/master_a_0.jpg` (2560 x 1440).
16 paid calls, 1.60 USD of the 7 USD cap. Then the API account ran out of prepaid credit
(HTTP 402). Everything below comes from those 16 calls.

## Not run: API credit depleted

State after the first run. The second run (end of this file) did the figure views and the vector SVG.

| Test | What is missing | Prompt ready in |
|------|-----------------|-----------------|
| 2 | Figure views back, left, right. Only the front view exists. | `prompts/probe_fig_back_a.txt`, `_left_a`, `_right_a` |
| 2 | The consistency check of four views. | |
| 3 | The SVG with vector polygons (walkable ground, footprints, doors). The one try ended with a dropped connection, was not billed and gave no output. So the question "can the model place useful vector shapes" is open. | `prompts/probe_svg_game.txt` |
| 3 | The comparison of a "walkable" polygon with the zones of `scene.json`. | |
| 1 | A second scale method by editing the prop into a crop was planned and not run. | |

## What ran

| Call | Size | Thinking | USD | Seconds |
|------|------|----------|-----|---------|
| `probe_prop_{sacks,bodycart,bench,dog}_a` | 1K 1:1, transparent | medium | 0.043 to 0.052 each | 12 to 16 |
| `probe_prop_sacks_px250`, `_px500`, `probe_prop_bench_px400` | 1024x1024 / 1024x768, transparent | medium | 0.049 to 0.068 | 13 to 38 |
| `probe_prop_bodycart_crop`, `probe_prop_dog_crop` | 1024x768, transparent, 2 images in | medium | 0.053, 0.088 | 16, 57 |
| `probe_fig_front_a`, `_b` | 1K 3:4, transparent | medium | 0.055, 0.059 | 21, 23 |
| `probe_svg_layers` | 2560x1440, task svg | medium | 0.559 | 116 |
| `probe_map_seg` | 2560x1440 | high | 0.140 | 111 |
| `probe_map_depth` | 2560x1440 | high | 0.139 | 85 |
| `probe_map_height` | 2560x1440 | medium | 0.080 | 39 |
| `probe_extract_fountain` | 2560x1440, transparent | medium | 0.058 | 14 |

Scripts: `probe_run.py` (parallel calls), `probe_composite.py` (paste props at 73 px per metre),
`probe_analyse.py` (maps against layers and blockout), `probe_svg.py` (take the SVG apart),
`probe_tools.py`.

## 1. Props as transparent cutouts

Evidence: `01_props_cutouts_and_alpha.jpg`, `02_props_scale_tests.jpg`,
`03_props_composite_full.jpg`, `04_props_composite_crop_100pct.jpg`, `05_props_composite_200pct.jpg`.

| Question | Result |
|----------|--------|
| Alpha clean? | Yes. All nine PNGs are RGBA, the corners are alpha 0 (two files have 2 to 5 of 255 in a corner), no halo, no leftover backdrop. Without a shadow the soft edge is 0.2 to 0.6 % of the canvas. |
| Style and light | Match the master. The body cart is close to a twin of the master's handcart (same build, same brushwork). |
| Camera | Elevation is right: tops are visible as in the master. The turn is not: the first bench and the sacks came in a 45 degree game-isometric view. Text that says how the object lies ("long side left to right, parallel to the inn's front wall") reduced the turn to about 25 degrees. The carts came side-on like the master's cart. |
| Contact shadow as partial alpha | Yes. It is real partial alpha: median alpha 77 to 157 of 255, dark neutral colour, 1 to 7 % of the canvas. Under the sacks and the dog it is a thin rim. Under the bench and the cart it is a full shadow to the right. |
| "No cast shadow" | Obeyed in all three calls (partial alpha 0.2 % of the canvas, edges only). |
| Scale by pixel count in the prompt | Not predictable. Asked 250 px wide on 1024: got 421. Asked 500: got 860. Asked 400 on 1024x768: got 420. Bigger asks give bigger objects, the number is not kept. |
| Scale by a crop of the master (true size, with the handcart) | Absolute size wrong, relative size right. Body cart "same size as the handcart, about 310 px": got 770 px. Dog "0.8 m": got 263 px, wanted about 60. Ratio dog to cart 0.34, asked 0.36. |
| Custom canvas size | Exact: 1024x1024 and 1024x768 came back as asked. |
| Does it sit in the picture? | Yes at game scale. Pasted at 73 px per metre the sacks, the body cart and the dog read as part of the painting. The bench without a shadow floats a little. The body cart's shadow gets faint when shrunk to 39 %. |

What to do in a pipeline: ask for the prop large (1K), with a contact shadow, and say in words how
it is turned. Do not ask the model for a size. Measure the alpha box and scale to metres x 73 px
yourself. To keep several props in scale to each other, generate them in one call with a crop of
the master: ratios hold even though the absolute size does not.

## 2. Figure sprite (first run; superseded by 2a and 2b in the second run)

Evidence at the time: a sheet of the front view only. It is replaced by `06_figure_sprites_on_master.jpg` from the second run.

- After the first run only the front view existed. The other three were not run: API credit
  depleted. The files now in `page/figure/` come from the second run.
- Alpha is clean, no shadow, as asked.
- Two separate calls with the same text and no reference image (`_a`, `_b`) gave nearly the same
  man: same face, tunic, stripes, belt, cloak, boots, same size on the canvas (968 and 966 px tall).
  That is a good sign for the four views, but it is not the four-view test.
- Camera: the figure is seen from about 20 degrees above, not 38. Stronger camera text in `_b`
  ("look down onto the crown of his head", "squashed to four fifths") changed little: slightly
  shorter legs. On the master at 104 px he stands a bit too upright next to the buildings. Good
  enough for a stand-in.
- Detail: the face and belt buckle are finer than anything in the master. At 104 px that does not show.

## 3. Layered SVG (`task='svg'`)

Evidence: `07_svg_layers.jpg`.

| Question | Result |
|----------|--------|
| Cost and size | 0.559 USD (ten images billed, like the ten-layer decomposition at 0.633). One SVG of 53 MB plus a PNG preview. |
| Named groups? | Yes: `plate`, `shop`, `awning`, `inn`, `gallery_front`, `official_building`, `cart`, `fountain`, `tree`, `amphorae`, each with a `<title>`. The ids I asked for were used. |
| What is in a group? | A raster. The plate is a JPEG, the nine objects are RGBA PNGs in `<defs>`, used by `<use>`. Every raster is full canvas: `x=0 y=0 width=2560 height=1440`. No path, polygon, rect or text anywhere. |
| Layer quality | Same as the decomposition call. Alpha IoU with `dec_all_1..9`: 0.985 to 0.998. Outline distance mean 0.25 to 0.8 px. Colour error on opaque pixels against the master: mean 2.7 to 5.7 of 255 (shop 14.5). |
| Agrees with the master? | No, not as a whole. The plate has the ground repainted without the painted cast shadows. The SVG adds its own drop shadows with a filter (blur, offset 36/18 px) and erodes every cutout by 0.6 px. Rendered in Chrome it differs from the master by more than 12/255 on 16 % of the frame: around the buildings, under the awning and gallery, around the fountain. Chrome's render equals the model's PNG preview. |
| Useful? | As a container, no gain over the ten-layer call: same layers, same price, one 53 MB file. The filter shadows are a loss. Strip the filters and it is a layer stack with names. |

Vector shapes for the game (walkable polygon, footprints, door rectangles): not run, API credit
depleted. The layered call used no vector element at all, so there is no evidence either way.

## 4. The model as map maker

Evidence: `08_seg_map.jpg`, `09_seg_edges_200pct.jpg`, `10_depth_height_maps.jpg`,
`11_depth_height_detail_100pct.jpg`.

### (a) Segmentation map against the layer alphas

Truth: the nine layer alphas stacked back to front, the front layer wins.
Pixel agreement over the frame: 98.2 %. The map came back as JPEG; the borders are a band about
2 px wide of mixed colour.

| Object | IoU | Layer outline to map outline: mean / median / within 1 px | Note |
|--------|-----|-----|------|
| shop | 0.978 | 1.9 px / 1 / 83 % | |
| awning | 0.833 | 2.4 px / 1 / 89 % | shape of the cloth simplified |
| inn | 0.969 | 0.7 px / 0 / 90 % | |
| gallery front | 0.734 | 0.6 px / 0 / 97 % | the gallery floor was added to this class; balusters redrawn as blobs |
| official building | 0.932 | 3.8 px / 1 / 81 % | took the stone pier |
| cart | 0.923 | 1.0 px / 0 / 95 % | spokes and gaps filled |
| fountain | 0.991 | 0.7 px / 1 / 95 % | |
| tree | 0.914 | 0.4 px / 0 / 98 % | gaps in the crown filled |
| amphorae | 0.330 | 9.3 px / 1 / 55 % | the pier is missing from the class; gaps between jars filled |

No object is shifted: the best shift is 0 px for eight objects, 1 px up for one.

Reading: the outer outlines are at the master's pixels to about 1 px. That is the same class of
error as the maps of the earlier project (1 to 2 px along long edges), not better. On top of
that the map is a redrawing: thin parts are fattened or merged, holes are filled, and two things
went to the wrong class. It is a picture of a segmentation, not a pixel-true one.

### (b) Depth map and height map against the blockout

| Map | Spearman over the frame | After mapping grey to metres by rank: median error / p90 / share over 1 m |
|-----|------|------|
| depth (white = near) | 0.947 | 0.80 m / 2.02 m / 40 % |
| height (black = ground, white = 10 m) | 0.944 | 0.23 m / 1.69 m / 18 % |

Where the depth map is wrong:
- Small objects pop toward the camera: fountain 3.1 m and cart 3.3 m too near (median). The
  official building is 1.3 m too near, the tenement 1.4 m and the shop 0.8 m too far.
- Within the tree (Spearman 0.51) and the cart (0.55) the order is poor.
- Gallery posts have one grey value from foot to top. A post should get nearer with height.
- Ground: order is right (0.972). Walls: mostly right (0.85 to 0.97).

Where the height map is wrong:
- Walls and roofs are good (0.98 to 0.99 within the inn, shop, official building).
- Flat low things are not ordered: fountain -0.02, cart -0.04, awning -0.47, gallery floor 0.28.
- The tree is 1.8 m too low, the gallery floor 1.5 m too low.
- The stepped street gets lighter upward as asked, but the upper terrace is too light.

Outlines of both maps are crisp and sit on the layer outlines for cart, fountain and tree
(a step of the map within 1 px on 94 to 100 % of the outline; the tree number is flattered by
the texture inside the crown). Gallery front: 65 %.

Reading: both maps look right and are right in order over the frame. They are not metric. An
occlusion test needs depth to about 0.3 m at an outline; the depth map is off by 0.8 m in the
median and by 3 m on the props. Not usable as a z-buffer.

### Are such maps still needed?

No. The decomposed layers already carry what the id map was for: one alpha per object, at the
master's pixels, with thin parts and holes kept (balusters, spokes, crown gaps), where the
segmentation map fills them. Depth comes from the blockout, which is exact, per layer. A model
map adds nothing to that and is worse on both counts. Use the model's maps only as a quick
look, for example a height map as a rough starting point for a painting with no blockout.

## 5. Single extraction against the ten-layer call

Evidence: `12_fountain_single_vs_layer.jpg`.

| | Single extraction (0.058 USD, 14 s) | `dec_all_7.png` |
|-|-----|-----|
| Box on the canvas | 1318,1036 to 1746,1342 | 1318,1036 to 1746,1341 |
| Opaque px / soft px | 100808 / 2099 | 100565 / 2106 |
| Colour error to the master on opaque px | mean 2.84, over 12: 0.38 % | mean 2.88, over 12: 0.42 % |

- Position: kept exactly. IoU of the two alphas 0.997, best shift 0 px.
- Outline: the same to within 1 px (mean distance 0.26 px, largest 2 px). The single extraction
  is 259 px fatter and 78 px thinner: it keeps a little more of the dark rim line at the foot.
  At 200 % I see no difference that matters.
- Neither is better. One object alone costs 0.058 USD; ten layers in one call cost 0.063 each and
  come with the rebuilt plate. Use the single call to redo one bad layer.

## What I would use in a game pipeline (first run; see the updated list at the end)

1. Props as transparent PNGs with the master as reference: yes. Scale them yourself.
2. Contact shadow as partial alpha: yes, for props that stay put.
3. Layers from the decomposition call, plus a single extraction to repair one layer: yes.
4. `task='svg'` for a layer stack: no. Same layers, same price, added shadows, 53 MB.
5. Segmentation, depth and height maps from the model: no, the layers and the blockout replace them.
6. Figure sprites: one view works and two calls agree. Four views are untested.
7. Vector shapes for walk areas and doors: untested.

# Second run

The API credit was topped up. Cap for this run: 4 USD on `probe_` calls. Spent: 1.25 USD in
11 calls. Both runs together: 27 calls, 2.85 USD.

| Call | Size | Thinking | USD | Seconds | Result |
|------|------|----------|-----|---------|--------|
| `probe_fig_back_a`, `_left_a`, `_right_a` | 1K 3:4, transparent | medium | 0.056 to 0.060 | 16 to 21 | views without a mannequin |
| `probe_figm_front`, `_back`, `_left`, `_right` | 864x1152, transparent | medium | 0.061 to 0.077 | 22 to 34 | views painted over a mannequin |
| `probe_figm_front_b`, `_back_b` | 864x1152, transparent | medium | 0.065, 0.071 | 24, 29 | repairs of front and back |
| `probe_svg_game` | 2560x1440, svg | high | 0.494 | 258 | no output, MAX_TOKENS |
| `probe_svg_game_b` | 2560x1440, svg | medium | 0.179 | 100 | vector SVG |

New scripts: `probe_mannequin.py` (the mannequin renderer), `probe_sprites.py` (measures the
views, cuts the sprites), `probe_vector.py` (vector polygons against `scene.json`).

## 2a. Four views without a mannequin

Evidence: top row of `13_figure_views_free_vs_mannequin.jpg`.
Inputs: the master and the approved front view.

- Same man, tunic, stripes, belt, cloak colour and boots in all four. Style and light agree.
- Size: box heights 966 (front), 965 (back), 929 (left), 965 (right) px on a 1152 px canvas. The
  top of the head is at row 102 to 104 in all four. "Same size as image 2" was obeyed.
- Fault 1, the cloak flips. In the left view the brooch sits on the near shoulder, which is his
  left. In the front view it is on his right. The prompt said which side shows.
- Fault 2, the camera. The side views are close to eye level: both feet on one line, boots in
  pure side view. Front and back are seen from slightly above.

## 2b. Views painted over a mannequin

Evidence: rows 2 and 3 of `13_figure_views_free_vs_mannequin.jpg`, `06_figure_sprites_on_master.jpg`.

The mannequin: capsules, a sphere head with a nose bump, box feet, 1.8 m, mid-stride, right leg
and left arm forward. Orthographic, 38 degrees down, facing the camera exactly or turned by 90,
180, 270 degrees. 864 x 1152 px at 560 px per metre. The model gets the mannequin as image 1
("paint the figure over exactly this pose, size and camera"), the character as image 2 and the
master as image 3. Output on the same canvas size.

Does the mannequin fix the camera? Yes, with one trap.

Measure: the lowest point of each foot, in canvas rows. The two feet are a known distance apart
along the depth axis (0.54 m in front and back view, 0.18 m in the side views), so the drop
between them gives the elevation.

| View (final call) | Foot drop painted / mannequin | Elevation from the feet | Feet off the mannequin by | Head top painted / mannequin | Box height painted / mannequin |
|------|------|------|------|------|------|
| front (`probe_figm_front_b`) | 187 / 186 px | 38.2 deg | 2 and 1 px | 135 / 155 | 973 / 951 |
| back (`probe_figm_back_b`) | 186 / 187 px | 38.0 deg | 6 and 5 px | 103 / 141 | 967 / 924 |
| left (`probe_figm_left`) | 70 / 62 px | 44 deg | 1 and 9 px | 119 / 148 | 886 / 848 |
| right (`probe_figm_right`) | 61 / 62 px | 37.2 deg | 2 and 1 px | 132 / 148 | 862 / 848 |

- Feet and legs follow the mannequin to a few pixels. The camera is then 38 degrees by
  construction. In the side views the far foot now sits higher than the near foot, as it must.
- The trap: the first front call (`probe_figm_front`) ignored the mannequin. Its box is the same
  as the reference image's to the pixel (229,104 to 644,1070), foot drop 109 px in place of 186.
  The reference showed the same view, so the model copied it. With that 109 px and the
  mannequin's stride the old front view is about 21 degrees down. The earlier "about 20 degrees"
  was a judgment by eye; this agrees with it, but the stride of the free figure is not known.
- The repair: give a character reference in another view. `probe_figm_front_b` got the
  mannequin-guided right view plus a crop of the face, and followed the mannequin.
- The head does not follow: the painted head is taller than the sphere and reaches 16 to 38 px
  higher. Height against the mannequin varies from 1.02 to 1.05 between views. So the head is
  about 2 % of the figure bigger in the back and left view than in the front and right view.
- Clothes drape outside the mannequin (cloak, tunic skirt). 92 to 98 % of the mannequin is covered.

Do the four views agree?

| | front | back | left | right |
|-|-------|------|------|-------|
| Cloak, mean RGB | 73 86 82 | 85 99 94 | 73 86 82 | 86 99 94 |
| Tunic, mean RGB | 200 180 150 | 198 178 148 | 196 176 145 | 200 181 151 |
| Skin, mean RGB | 161 112 82 | 165 117 87 | 157 105 76 | 163 113 83 |
| Tunic brightness, left half / right half of the picture | 187 / 174 | 184 / 180 | 183 / 173 | 185 / 180 |

- Clothes: same tunic, stripes, belt, boots. Tunic and skin colour agree to 5 of 255. The cloak
  comes in two shades, 12 of 255 apart (front and left darker, back and right lighter).
- Cloak side: right in the front, left and right view (brooch on his right shoulder, cloak over
  his left). The first back call put a brooch on his left shoulder. `probe_figm_back_b`, with the
  sides named as picture sides ("the left half of his back in the picture"), is right.
- Light: the left half of the tunic is lighter in all four, as in the scene (light from upper left).
- Size: one scale for all four, because all are painted on the mannequin's canvas.
- Not checked: more than one take per view, and a walk cycle. One stride pose per view only.

## The sprites in `page/figure/`

`front.png` (96 x 220), `back.png` (90 x 220), `left.png` (120 x 220), `right.png` (120 x 220).
RGBA, transparent, cropped at the sides.

- All four have one scale: 126.6 px per metre. The tallest view (front) fills 220 px. The others
  have empty rows on top: the figure is 219 px in the back view, 201 px left, 196 px right. A
  man seen from 38 degrees is taller on screen when he walks toward the camera, because the
  forward foot reaches down. Scaling each view to 220 px would make him 10 to 13 % bigger sideways.
- The lowest foot is on the bottom row. The centre column is the ground point between the feet.
- `probe_sprites.json` gives, per view, the row of the ground point (184, 193, 207, 209). Anchor
  there and the figure does not jump when it turns. Anchored at the bottom row it jumps by up
  to 25 rows of the sprite (14 px on screen).
- True size on the 73 px per metre screen: draw the 220 px canvas 127 px tall (57.7 %). At
  104 px the man is 1.48 m tall. 104 px is a standing man without the stride: 1.8 m x cos 38.
- On the master at that size the four views stand right next to the door (2.2 m), the cart and
  the gallery rail.

What I would use: the mannequin. It costs nothing, fixes the size and the camera, and removes
the need to trim and guess a scale. Never give a character reference in the same view as the
one asked for. Name garment sides as picture sides.

## 3b. SVG with vector polygons

Evidence: `14_svg_vector_overlay.jpg`. Overlays at full size: `out/probe_svg_game_overlay.jpg`,
`out/probe_svg_game_overlay_truth.jpg`.

The coordinator asked for one try. The first try gave nothing, so I made a second with lower
thinking. That is two calls, 0.67 USD.

- `probe_svg_game`, thinking high: thought for 65533 tokens, stopped with MAX_TOKENS, returned no
  image, no SVG, no text. 0.494 USD for nothing.
- `probe_svg_game_b`, thinking medium, same prompt: a 3.5 kB SVG with real vector elements and a
  PNG preview. 0.179 USD. No raster inside. Four named groups: `walkable` (7 polygons),
  `footprints` (4), `doors` (4 rects, each with an editable `<text>`), `obstacles` (4).
- The shapes form a clean partition: walk polygons and obstacles share the same vertices, so
  the fountain's hole in the walk area is exactly the fountain polygon.

Accuracy against `scene.json` (projected with its camera) and the painted layers:

| Shape | Result |
|-------|--------|
| Walkable area against the zones of `scene.json` | IoU 0.70 (ground-level zones). The model covers 83 % of the zones; 82 % of its area is inside them. The zones are designed rectangles and leave out ground the picture shows, so this number is low for a second reason. |
| Walkable area against the visible free ground (blockout ground, no painted object on it) | IoU 0.82, precision 88 %, recall 93 %. Boundary error: median 16 px, 90 % under 55 px, 31 % within 5 px. |
| Where it leaks | `walk_street` runs over the roof of the building at the right edge (3 % of the walk area). It covers the stair parapet and the gallery posts. |
| `footprint_inn` | Front corners 10 and 34 px off. Hidden back corners 77 and 106 px off: the depth is 405 px where it is 485. IoU 0.77. |
| `footprint_shop` | Visible front corner 40 px off, the others 115 to 474 px (two lie outside the frame). IoU 0.71. |
| `footprint_official`, `footprint_tenement` | Names swapped: the polygon called "official" lies on the tenement at the top, the one called "tenement" on the building at the right. Corners 160 to 570 px off. |
| Depth direction | Both side edges run 22 degrees off vertical; the true axis is 17.5 degrees. The model guessed one consistent direction, not the camera's. |
| Doors | Good. `door_inn_upper` x 828..908 (blockout 828..907), top 605 (603). `door_inn_ground` x 900..982 (900..986), top 810 (807). Bottom edges 9 and 20 px short of the blockout door. `door_shop_front` frames the awning. It added a `door_shop_side` on the shop's side wall. |
| `obstacle_fountain` | The painted outline, not the ground contact: IoU 0.945 with the fountain layer, outline 4 px off on average (16 straight segments). |
| `obstacle_tree` | The planter only, fully on the object. |
| `obstacle_cart`, `obstacle_amphorae` | Rough boxes: IoU 0.47 and 0.75 with the painted objects. |

Reading: the model can write vector shapes on a picture. Doors and compact objects land within
a few pixels. Wall foot lines land within 10 to 40 px where they are visible. Anything hidden
or outside the frame is a guess, and names of similar things can swap. The walkable polygon is
right in outline and wrong by 16 px in the median at its border, with one leak over a roof.

For this game it is not good enough to replace the blockout. `scene.json` already has exact
zones. Use it where there is no blockout: door rectangles and hotspot boxes on a finished
painting, as a first draft that a person corrects. Use thinking medium, not high.

## Updated list: what I would use

1. Props as transparent PNGs with the master as reference: yes. Scale them yourself.
2. Figure sprites painted over a mannequin render: yes for stand-ins. Camera and size are right.
   Check the cloak side and the head size by eye.
3. Layers from the decomposition call, single extraction to repair one: yes.
4. Vector door and hotspot boxes from `task='svg'`: as a draft only.
5. `task='svg'` for layer stacks, and model-made id, depth and height maps: no.
