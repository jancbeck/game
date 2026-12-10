# The engine: painted scenes from a box model

The engine in the making is a browser page: `spikes/nb3-byzantium/page/` (`index.html`,
`app.js`, `char3d.js`). It plays a painted location with a live figure, sun shadows, a day,
weather, lamps and painted loops. Features are added to this page first. It is not being
ported to Godot now.

This file says what the page does, what data a scene must give it, and which parts are engine
and which are content. How a scene's data is made is in the skills `painted-location` and
`painted-scene-pipeline`. What worked and what failed is in [POSTMORTEM.md](POSTMORTEM.md).
The Godot game in `game/` is the older build; its section is at the end.

State on 2026-12-10: three scenes run in the page. The inn corner (one screen, finished: day,
weather, lamps, wet plate, 2x plate, loops). The district block (2 by 2 screens from the
district box model: 1x plate, fountain, tree and water loops; no 2x plate, wet plate or lamps yet). The old two-screen
harbour (kept only for its water loop).

## Run it

```bash
cd spikes/nb3-byzantium/page && python3 -m http.server 8765
# http://localhost:8765/                     the inn corner
# http://localhost:8765/?scene=district      scenes/district/
# http://localhost:8765/?scene=wide          scenes/wide/
```

The page needs a server. Opened as a file it stays black, because it loads every picture
with `fetch`. It sets `document.title` to `ready` when a scene is loaded.

Code: plain JavaScript on a 2D canvas, about 820 lines in `app.js`. No build step. three.js
r160 (local files in `vendor/`) is used only by `char3d.js` to draw the figure into a small
canvas. Everything else runs on the CPU.

## The idea

A scene is one flat painting (the plate) and the data of the box model it was painted from.
The plate holds no sun, no cast shadow, no lit lamp and nothing that moves. The page lays all
of that on live. The box model is never shown. It gives the distance of every pixel, the
faces that cast and receive shadows, the walls that stop lamp light, and the walk zones.

World: metres, origin at the fountain, x east, y north (uphill), z up. Camera: orthographic,
38 degrees down, turned 11 degrees, 73 px per metre. One screen is 2560 x 1440 px. A scene
may be larger than a screen; the view then follows the figure.

```js
// world -> frame pixel and distance along the view axis (app.js, project)
sx = x*cos(yaw) + y*sin(yaw);   dh = -x*sin(yaw) + y*cos(yaw)
px = (sx - sx0) * px_per_m
py = H - (dh*sin(elev) + z*cos(elev) - su0) * px_per_m
t  = dh*cos(elev) - z*sin(elev)
```

## The data contract of a scene

The inn corner lies at the page root. Every other scene lies in `scenes/<name>/` with the
same layout. A scene without a file marked optional still loads.

| File | What it holds |
|------|---------------|
| `geo/scene.json` | The box model as data. See the keys below. |
| `geo/depth.png` | Distance of the box model per frame pixel. 16 bit: red is the high byte, green the low byte, mapped from `camera.depth_near` to `camera.depth_far`. Frame size. |
| `geo/mesh_tree.json` | Optional. `{layer, tris}`: a mesh that casts the sun shadow of one prop in place of its box. Off by default. |
| `img/plate_flat.jpg` | The plate at 1x (`scene.size`). Flat light, no cast shadows. |
| `img/plate_flat@2x.jpg` | Optional. The plate at twice the size. When it exists it is the picture at every zoom. `?lowres` skips it. |
| `img/plate_wet.jpg` | Optional. The same plate after rain, at 1x, registered to the dry plate. Without it wet ground is a flat blue-grey tint. |
| `layers/layers.json` | The list of layers and the authored exceptions. See the keys below. |
| `layers/<name>.png` | One layer: an alpha matte, cropped. It holds no colour of its own; the page draws the plate through it. |
| `layers/<name>_depth.png` | The layer's proxy depth, same crop, same 16 bit coding as `geo/depth.png`. |
| `layers/walk.json` | Where the figure may stand. Written by `walkmask.py`, never by hand. |
| `layers/walk_view.png` | Optional. The walk overlay for the "show walk area" switch. |
| `layers/puddles.png` | Puddle matte from `wet.py`. Not read by the page yet. |
| `anim/anim.json` | The list of painted patches: loops, lamp bodies, flames, glows, wet twins. May be `[]`. |
| `anim/<name>/00.jpg ...` | The frames of one patch, plus `mask.png` where the entry names one. |

Shared by all scenes, at the page root:

| File | What it holds |
|------|---------------|
| `figure/character.glb.json` | The rigged figure as `{"glb_base64": ...}`. The artifact host does not serve `.glb`. |
| `figure/character.json` | Facts of the figure: `stride_m` (metres per walk cycle), `clips` (seconds per clip), `height_m`. |
| `figure/sprites.json`, `figure/walk_*/`, `figure/idle_*/` | Painted sprite frames in four views. Fallback when WebGL is missing, or `?figure=sprite`. |
| `vendor/` | three.js and its glTF loader. |

### `geo/scene.json`

| Key | Meaning |
|-----|---------|
| `size` | `[W, H]` of the scene in 1x pixels. |
| `camera` | `elev_deg`, `yaw_deg`, `px_per_m`, `sx0`, `su0` (the frame's corner in camera metres), `depth_near`, `depth_far`. |
| `faces` | `[[layer, [[x, y, z], ...]], ...]`: every flat face of the box model. The page builds the sun's depth map, the shadow receiver and the lamp walls from these. The layer `plate` is the ground sheet. |
| `zones` | Walk zones by name. `rect` is `[x0, x1, y0, y1]` in plan. Height is `z`, or `ramp: [axis, a0, z0, a1, z1]` for a stair. `blocks` (circles and rectangles, with `of` naming a prop) is read by `walkmask.py`. |
| `links` | `[[zoneA, zoneB], ...]`: zones that touch. A link is usable only if `walk.json` has a gate for it. |
| `objects` | `id`, `layer`, `footprint`, `z0`, `z1` per box. The page uses it only for the "show box model" overlay. |
| `water` | Optional `{x0, z}`: the water plane, read by `water.py`. |
| `suns` | Left over from the painted sun plates. Not read. |

### `layers/layers.json`

| Key | Meaning |
|-----|---------|
| `layers[]` | `name`, `file`, `depth`, `x`, `y` (the crop's corner in the frame), `prisms` (names of the box-model layers this matte stands for), `height_m` (height of a prop that stands on walkable ground, else null), `source`. Width and height come from the picture. |
| `zone_rules` | Per zone `{behind: [...], front: [...]}`: a fixed order, for example a stair behind its parapet. `walkmask.py` skips its audit there. |
| `walk_open` | `[{zone, rect, why}]`: ground the rules close and the game needs. Every entry carries its reason. |
| `gates_open` | `[[zoneA, zoneB, [x, y]]]`: a crossing opened by hand. |
| `include_root_anims` | `false` stops a scene from also loading the inn corner's patches. |

### `layers/walk.json`

`zones[name]` is a grid: `x0`, `y0`, `cell` (0.125 m), `nx`, `ny`, `bits` (base64, one bit per
cell, highest bit first, 1 = blocked). `gates["a|b"]` lists the checked crossing points
between two zones; an empty list closes the link. `stats` and `params` record how the grid
was made.

### `anim/anim.json`

Each entry is one patch at a fixed place on the plate.

| Key | Meaning |
|-----|---------|
| `name`, `x`, `y`, `w`, `h` | Folder name and place in 1x frame pixels. |
| `frames_n`, `ext`, `fps` | Frames `00.<ext>` to `NN.<ext>`, shown in turn. |
| `blend` | `normal`: part of the picture, graded like the plate. `emissive`: a flame, drawn after the grade at full brightness, PNG with its own alpha. `add`: light only, added after the grade. |
| `mask` | A mask picture for the patch's alpha (`normal` patches). |
| `fade` | `true` fades each frame into the next. Used for slow water at 2.5 frames a second. |
| `group` | Light group (`lamps`, `brazier`). Each group gets an auto/on/off switch and fades over 2.5 s. An `emissive` entry with a group becomes a lamp. |
| `light` | Optional `{pos, r, power, col}` for that lamp. Without it the place comes from the patch and the box under it. |
| `solid_box` | `[x0, x1, y0, y1, z]`: a prop that was painted in later. The page blocks walking there. |
| `wet`, `twin_of` | A wet version of another entry. Drawn with the wetness as alpha. |
| `rain_only` | Shown only while rain falls (rings in a puddle). |
| `layer` | The layer the loop belongs to. Used by the build scripts to cut the loop's mask. |

## How a frame is drawn

`draw()` in `app.js`, in this order. The canvas is in 1x frame pixels, or 2x when a 2x plate
exists and the zoom is above 1.

1. The plate (the 2x plate when there is one, drawn at half scale).
2. The wet plate over it, with the wetness (0 to 1) as alpha.
3. `normal` patches: loops, lamp and brazier bodies, wet twins, puddle rings.
4. The sun's shadows of the box model, multiplied. One half-size picture per sun position.
5. The figure is drawn into its own small buffer (400 x 480, feet at a fixed point).
6. The figure's sun shadow, multiplied. The figure's picture is darkened where it stands in a
   building's shadow.
7. Rain splashes on the ground. They come before the grade, so at night they show only where
   there is light.
8. The grade: one colour for the time of day and the clouds, plus a pool of light per lit
   lamp and for the hand lamp. Built at quarter size, multiplied.
9. `emissive` patches (flames), then `add` patches (painted glow), which the grade must not
   darken.
10. The figure's shadows away from each lamp near it. A soft contact shadow under the feet
    when there is neither sun nor lamp.
11. Occlusion: the figure's pixels are cut where a layer stands in front. The figure is tinted
    by the light at its place and drawn.
12. Rain streaks.
13. Debug overlays: tint of what hides the figure, walk area, box model.

The vignette is a CSS gradient over the stage in `index.html`.

### Occlusion

Mode `hybrid` (the default; `boxes` and `off` are for comparison). For every figure pixel and
every layer whose crop it touches: if the layer's matte has alpha there and the layer's proxy
depth is nearer than the figure at that height, the pixel's alpha is cut by the matte's alpha.
The matte says where an object is, the proxy says how far. A prop whose painted shape left
its box breaks this: the figure is hidden or shown at the wrong place. The fix is in the
data (refit the box to the paint), see `painted-scene-pipeline`.

### Sun shadows

- `buildSun` draws all faces from the sun's side into a depth map (20 texels per metre).
- `buildRecv` holds, per half-size frame pixel, the visible face and its distance. A prop's
  box counts only where the prop's matte covers the pixel, so a building's shadow falls
  correctly on the ground next to painted leaves.
- `shadowJob` computes the shadow picture: faces turned away from the sun are dark by their
  normal; other pixels sample the depth map with 12 taps, and the edge gets softer with the
  distance to what casts it. The job runs in slices of 7 ms so a frame never stalls.
- `castShadow` makes the figure's shadow from its own silhouette, for the sun or for a lamp.
  It is combined with the buildings' shadow as the darker of the two, so there is no cut line
  where the figure walks into a building's shadow. It gets softer and paler with the distance
  from the feet. The user asked for a faint shadow: it must never be darker than a
  building's.
- For a lamp, the gap between the legs is closed and the shadow fades out over a few metres,
  so the figure casts one long shadow away from the lamp, not one streak per leg.
- The figure's shadows and the contact ellipse are hidden by the same layers that hide the
  figure. They are never drawn on top of a tree or a house he stands behind.

### Day, weather, lamps

- `time` is 0 to 24. The sun stands between 6:00 and 20:00, highest 55 degrees. `GRADE` is a
  table of colours over the day. One hour of the day runs in 5 seconds.
- `day`: `stopped`, `smooth` or `steps`. In `steps` the sun jumps once an hour and the old
  shadow picture fades into the new one over 4 s. The fade is a true dissolve between two
  full-strength shadow pictures; the sun's strength is applied after it, so no shadow gets
  lighter or vanishes on the way (an earlier blend made shadows vanish and come back). In `smooth` the sun moves in slices of ten
  minutes, each faded in over 0.35 s. The user prefers `steps`.
- `weather`: `clear`, `shower`, `overcast`, `rain`. Each is a pair (cloud, rain). Rain eases
  in over 3 s, cloud over 8 s. The ground gets wet over 12 s and dries over 30 s.
- Lamps: a pool of light per lamp (`lightPool`), stopped by the upright faces of the box
  model with the ray's height (`buildWalls`, `seen`). Brazier 8 m, lantern 5.5 m, hand lamp
  4.2 m. Groups in `auto` light up when the grade is dark. The hand lamp fades with the
  darkness.

### Walking and path-finding

- A click is turned into a zone and a point (`pick`): the zone whose ground is visible under
  the pixel, then the nearest free cell.
- `route`: a breadth-first search over `links` that have a gate, then a path inside each zone.
- Crossing between two zones follows the straight line to the goal where the ground on both
  sides is free and level within 0.15 m (`crossing`). Else the nearest gate of `walk.json`.
- `pathIn`: a straight line when it is free, else A* on a 0.25 m grid, then the path is
  pulled tight.
- The figure walks 1.5 m per second. The walk clip is driven by distance, so feet do not slide.
- Zones are rectangles. A walkway at an angle needs polygon zones in `walkmask.py` and
  `app.js`; this is not built.

### Zoom and view

Zoom 0 is "whole place", then 1, 1.5 and 2. The view follows the figure and stops at the
scene's edges. Zoom 2 is sharp only with a 2x plate. At load, with a 2x plate, the wet plate
and all `normal` patches are carried to 2x by rule: new picture = 2x plate crop + enlarged
(1x picture - 1x plate crop). They are never upscaled one by one, since each repaint would
differ and a loop would flicker.

### The figure

`char3d.js` draws a rigged glTF figure with the scene's camera into a 200 x 240 canvas, ground
point at (100, 215), and returns it like a sprite. Clips: `idle`, `walk`, `talk`, `pickup`.
`Char3D.render(heading, state, t)`. The figure is built by `fig3d_build.py`. Without WebGL
the page falls back to painted sprites, then to a plain stand-in.

## Test hooks

URL: `?scene=<name>`, `?still` (draw once, no loop; for screenshots), `?time=`, `?weather=`,
`?figure=3d|sprite|dummy`, `?occl=hybrid|boxes|off`, `?noshadow`, `?noanim`, `?lowres`,
`?fast` (walk three times as fast), `?tour` (walk the tour at start).

`window.sim` after load:

| Call | Use |
|------|-----|
| `sim.place(zone, x, y, face)` | Put the figure there and draw. Returns its frame pixel. |
| `sim.set({time, weather, zoom, day, lamp, shadow, ...})` | Set state, snap weather and lamps to their end values, draw. |
| `sim.walk(zone, x, y)` | Start a walk. Returns the path. |
| `sim.state` | The state object `S` (figure, path, tour, groups). |
| `sim.blocked(zone, x, y)`, `sim.nearestFree(zone, [x, y])` | The walk grid. |
| `sim.lights()`, `sim.scene()` | Lamps and scene data. |
| `sim.bench()` | Milliseconds for one shadow picture at half size and at one sixth. |

Keys: S shadows, A loops, Z walk area, T tint, F box model, R tour, 2 zoom.
Scripts that use the hooks are in the spike folder: `tourcheck.js`, `lookshots.js`,
`flat_shots.js`. See the skill `scene-page-engine`.

## Performance

- Everything but the figure is CPU work on canvases. Known costs: a route inside a zone about
  8.5 ms; the figure's shadow about 5.6 ms a frame in an earlier version.
- Headless Chromium with a software renderer reaches about 4.5 frames a second on the
  district block. The frame rate in a real browser has not been measured.
- The district block is 5120 x 2880 px at 1x. The whole district would be 14585 x 9755 px
  (142 megapixels). The page has never run more than one block.
- The page folder is 78 MB.

## Engine and content

| Engine: reuse | Content: replace per scene |
|---------------|----------------------------|
| `page/app.js`, `page/char3d.js`, `page/index.html`, `page/vendor/` | `geo/`, `img/`, `layers/`, `anim/` of each scene |
| `walkmask.py`, `flat_shadows.py`, `jpegpatch.py`, `nb3.py`, `gpt_img.py`, `build_gallery.py`, `tourcheck.js` | `harbour_plan.py` (the district as data), `blockout.py` (the inn corner as code) |
| `district.py`, `district_paint.py`, `district_look.py`, `district_hidden.py` (the pipeline; still tied to the district's names and files) | `prompts/*.txt`, the kept frames in `out/` |
| `wet.py`, `water.py`, `light.py`, `hires_gpt.py`, `fig3d_build.py` (the method is general; the paths and crops are the inn corner's) | `figure/` (one figure for now) |

Content inside engine code, to move into data before a second place is built: the list of
scenes (`SCENES`), the start point and the tour (`TOUR`) in `app.js`; the names of prop layers
in `buildRecv`; the lamp sizes by kind; crops and paths at the top of `wet.py`, `water.py`,
`light.py`.

## What the page does not have yet

- Hotspots, dialogue, portraits, sound, saves, a controller, menus. The Godot game has them.
- More than one figure. No crowd.
- More than one block of a district, and loading blocks as the figure moves.
- Polygon walk zones.
- A wet plate, lamps and a 2x plate for the district block.
- A day in 12 Roman hours: the user likes the idea; `steps` uses clock hours now.
- Drawing on the GPU.

## The Godot game (`game/`): the older build

Godot 4.7, with two test locations: the rendered garrison (Blender and Cycles) and the first
painted harbour. Both are closed. The code is still the reference for everything the page
lacks:

| Area | Where | What to take from it |
|------|-------|----------------------|
| Dialogue | Ink through `game/addons/inkgd`, `game/data/story/*.ink` | Tags for speaker, voice line, skill line, check and journal; externals for items, flags and rolls |
| Skills and checks | `game/data/skills.json` | Six skills as inner voices, white and red checks, seeded dice |
| Talking portraits and voices | `characters/<id>/`, `scripts/character.py` | Portrait, designed or cloned voice, InfiniteTalk clips (`npc-pipeline`) |
| Audio | `game/data/sounds.json`, `audio/` | Buses, ducking under voices, footsteps by surface, no reverb (`sound-effects`) |
| UI | `game/scripts/` | Journal, inventory, character sheet, saves, menus, controller |
| Crowd | `crowd.gd`, `data/crowd.json` | Standers with tasks, lanes, routines |
| Checks that play the game | `scripts/game.py check` | Scripted playthrough and crowd simulation |

How to run and change it: skills `godot-runtime`, `game-export`, `scene-build`. The Blender
build (`scene/`), the export steps and the first painted pipeline (`scripts/painted_*.py`,
`harbour_assemble.py`) are kept and not developed further.
