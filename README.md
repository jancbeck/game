# Screenshot → 3D scene loop

Rebuilds [ref/courtyard.webp](ref/courtyard.webp), an AI-generated isometric
castle courtyard, as a 3D scene in Blender. Each iteration renders the scene
from a camera matched to the reference and scores how close it is. The goal
and art direction are in [DIRECTION.md](DIRECTION.md).

The reference is art direction, not ground truth. Where the AI image makes no
physical sense, the scene follows what a real castle would be, for example:

- one height for every curtain wall;
- a closed, plausible floor plan;
- props sized so a 1.8 m person fits them.

The work runs in two phases, the way a 3D artist works:

1. **Blockout.** Procedural geometry, the camera matched to the reference, and
   scale checked against human figures.
2. **Look.** A shared set of 12 materials, lighting and post-processing.

## Run one iteration

```bash
scripts/iterate.sh
```

This builds the scene, saves `scene/courtyard.blend`, and renders four views.
The main view is path-traced in Cycles (about 15–20 min on an M1 Pro); the
three check views use the EEVEE preview in `scene/layout_preview.json` (about
2 min each):

| File | Shows |
|------|-------|
| `renders/iter_NNN.png` | The reference camera; scored against the reference |
| `renders/iter_NNN_scale.png` | The same, with 1.8 m cyan figures |
| `renders/iter_NNN_plan.png` | Top-down floor plan |
| `renders/iter_NNN_eye.png` | Eye level from the courtyard, looking at the gate |

The compare step then writes:

- `renders/compare_iter_NNN.png`: reference | render | difference.
- `renders/blend_iter_NNN.png`: a 50/50 overlay, the quickest alignment check.
- `renders/iter_NNN.scores.txt` with two scores:
  - `edges` measures geometry (1 = same outlines). It drops wherever realism
    deliberately departs from the reference.
  - `MAE` measures color (0 = identical).

Blender needs the Metal GPU, so run it outside the Claude Code sandbox.

The wood, stone and iron materials use scanned Poly Haven textures (CC0) in
`scene/textures/`, which is not in git. Fetch them once per machine:

```bash
python3 scripts/fetch_textures.py
```

For a quick look test at the same framing, copy `scene/layout.json`, set
`render.percent` to 50 and pass the copy with `--layout`. `--passes` also
writes depth, normal and mist to `<out>.passes.exr` for compositing real-time
objects over the still.

### Orbit video

```bash
scripts/orbit.sh
```

The main camera turns 360° about the courtyard centre and comes back to its
start, with eased motion and a slight drift. It renders 480 frames at 24 fps
with the EEVEE preview look to `renders/orbit/`, then encodes
`renders/orbit.mp4` with a soundtrack mixed from the Stable Audio 3 clips.
[scene/orbit_audio.py](scene/orbit_audio.py) mixes it as heard from the moving
camera, 30 m above the courtyard: a distant rain bed, and the fire basket, forge,
spouts, roof rain, horse and crows at their places in `plan.json`, each with
distance gain, sound delay, air absorption, pan and courtyard reverb.
`python3 scene/orbit_audio.py --out renders/orbit/orbit.wav` remixes it without
Blender (needs numpy).
`scripts/orbit.sh --frames 25 --even-yaw --res 768 512` is a quick preview.

`scripts/orbit.sh --move descent` renders the second move to `renders/descent.mp4`:
16 s from the main view down to the `eye` view at 1.65 m in the courtyard
([scene/descent.py](scene/descent.py)). It uses a perspective camera all the
way: at the start it stands 400 m back with a long lens, which frames the
same as the orthographic main camera. The camera then moves in, the lens
shortens, and the pitch levels out once the camera is inside the walls. The
soundtrack follows the same path: the far rain bed gives way to rain on the
ground below 14 m, and the fire basket and spouts come close.

```mermaid
flowchart LR
    P["scene/plan.json<br/>castle in meters"] --> B["scene/build_scene.py"]
    T["scene/trace.json<br/>camera matched to reference"] --> B
    L["scene/layout.json<br/>light, exposure"] --> B
    A["scene/assets/*.py<br/>procedural props"] --> B
    M["scene/materials.py<br/>12 shared materials"] --> B
    B --> R["renders/iter_NNN*.png<br/>ref, scale, plan, eye"]
    R --> C["scripts/compare.py<br/>edges + MAE"]
    C -->|edit plan, materials| P
```

## The plan

[scene/plan.json](scene/plan.json) is the castle in meters: X east, Y north,
Z up.

**Levels.** The courtyard floor is z = 0. The castle stands on a rock spur over
ground at about z = -3. On the north, east and south-east the walls stand in a
low mound that follows their outline, on battered plinths. On the south the rock
ends in a cliff about 10 m high, so that side has only a crenellated parapet, and
the commander's hall (`palas`) stands on the cliff edge at the south-west corner,
one storey below the courtyard. The ground heights, the mound and the cliff are
in [scene/terrain.py](scene/terrain.py).

**Heights.**

| Part | Height |
|------|--------|
| Curtain walls | 6 m |
| Corner towers | 8.5 m |
| Gatehouse | 7.5 m |

**Sections.**

| Section | Holds |
|---------|-------|
| `blocks` | Masonry boxes, given as center and size or as `from`/`to` with a thickness. Each has battlements on the chosen edges. `cut_gate` cuts an arched opening. |
| `platform` | The courtyard floor polygon; its edges run inside the wall footprints, except at the south parapet, the west ledge and the bridge abutment |
| `props` | Props: position, rotation and scale; `"z": "ground"` stands one on the terrain outside the walls |
| `mounted` | Torches and banners, given as an explicit point on a wall face |
| `crows` | Perch points |
| `humans` | Scale figures, rendered only with `--check-scale` |

**Camera.** [scene/trace.json](scene/trace.json) holds the orthographic camera
matched to the reference: vertical edges stay vertical and parallel wall edges
stay parallel. Its settings:

- **Elevation 38°:** from the barrel lid ellipse.
- **Yaw 11°:** from the slope of the gatehouse.
- **70 px/m:** from barrels, crates and the cart wheel.

**Departures from the reference.** The reference draws the gate oversized and
the front walls low. In the scene the gate is a real 3 m gate. The front is a
6 m curtain on the south-east, stepping down to a lower stage where it meets the
parapet on the cliff edge. The towers stand
only at the back, so they don't hide the courtyard from this camera.

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/build_scene.py -- \
  --view eye --check-scale --out renders/check.png
```

## Props

Each prop is a module `scene/assets/<name>.py` with
`build(kit, mats, rng) -> root`. The contract is in
[scene/assets/\_\_init\_\_.py](scene/assets/__init__.py). Modules use the
helpers in [scene/kit.py](scene/kit.py) and only the materials in
[scene/materials.py](scene/materials.py). A key like `barrel#2` places
another instance of a module.

Preview one prop alone, or every material as a swatch:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/prop_preview.py -- gallows
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/prop_preview.py -- --swatches
```

Props are independent files, so subagents can model them in parallel.

## Look

[scene/layout.json](scene/layout.json) holds the lighting and the
post-processing.

| Part | Setup |
|------|-------|
| Moonlight | A cool sun from high in the north-west, so faces toward the camera stay dark and the torch pools read |
| Sky light | The world's blue-hour gradient lights the scene; Cycles occludes it, so corners, eaves and wall feet go dark naturally |
| Fire light | Each fire prop declares point lights (`LIGHTS`), scaled by `prop_light_scale`. Flame meshes cast no shadow, otherwise they would block their own light. |
| Renderer | Cycles on the Metal GPU, denoised, for the main still; EEVEE with raytracing for previews and video |
| Post-processing | In the compositor: bloom, a lift/gamma/gain grade and a vignette. The Kuwahara filter is still available (`post.kuwahara`) but off. |

Materials are the twelve keys in [scene/materials.py](scene/materials.py). A
file `scene/mats/<key>.py` replaces the built-in recipe for that key, so each
material is developed in its own file (see
[scene/mats/README.md](scene/mats/README.md)).

## Game (Godot)

`game/` is a Godot 4.7 project on top of a pre-rendered frame. The frame is
2560 × 1440 at the main camera (trace.json: elevation 38°, yaw 11°), with the
still's image centre and vertical coverage (19.69 m) and a wider view
(35.0 m, 73.1 px/m). [scene/game_frame.py](scene/game_frame.py) builds the
camera and the static scene. Several Blender runs write `game/assets/` and
`game/data/`; the data contract is in `game/data/scene.json` and its `_doc`
keys.

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B --background --python scene/game_layers.py      # Cycles frame, about 35 min
$B --background --python scene/game_flipbooks.py   # moving parts in EEVEE, about 3 min
$B --background --python scene/game_views.py -- --view ids                # hotspot ids, about 3 min
$B --background --python scene/game_views.py -- --view wide --samples 64  # zoom 0.5 view
$B --background --python scene/game_views.py -- --view tiles --samples 80 # zoom 2 tiles
$B --background --python scene/export_game.py      # data; merges the runs above
/Applications/Godot.app/Contents/MacOS/Godot --path game
```

**Layers** ([scene/game_layers.py](scene/game_layers.py)). One Cycles render
of the static frame with one light group per flickering source of
[scene/anim.py](scene/anim.py): each open fire, each lit window and door and
the banked forge. Every group is denoised on its own and written as a
half-float EXR (`assets/layers/lg_<id>.exr`); `base.exr` holds the sky and
the moon. The EXRs are scene-linear with the exposure multiplied in, so
`base + Σ group × intensity(t)` through AgX with the "AgX - Punchy" look is
the picture. `reference.png` is that sum at intensity 1 through Blender's own
view transform, for calibrating the runtime; `reference_post.png` adds the
compositor post (bloom, grade, vignette). The script checks the sum against
Cycles' combined pass and writes the numbers to `game/build/layers.json`.

What is not in the frame: rain, splashes, drip strands, smoke, flying embers,
the ground mist and the crows. Open-fire flames are hidden from camera rays
only: they still light the scene and show in reflections, so their
reflections in puddles land in their light group. Coals, interior lamps and
the room glow stay in the frame, in their group. The haze box is static and
stays in the frame; the firelight it scatters is in each fire's group.

The same render gives `depth.f32` (Cycles' Z, metres along the camera axis)
and the masks: `puddle.png` and `wet.png` come from the shading roughness
(a shader AOV) and the normal, `normal.png` is the camera-space normal.
Cycles writes no depth for a pixel whose sample scattered in the haze; those
pixels are filled from their neighbours.

**Flipbooks** ([scene/game_flipbooks.py](scene/game_flipbooks.py)). The
flames, smoke and embers of each open fire and the chimney and forge smoke,
rendered in EEVEE at the game camera with every static object a holdout, so
whatever stands in front of an element is already cut out. The motion is
anim.py's. The scene is built once; each kind is one animation render of a
region that covers all its elements, cropped per element afterwards. Embers
loop exactly; flames and smoke cross-fade their last frames into the first
ones. Flames and embers only emit and carry the Cycles exposure, so they sit
in the base layer's units; smoke is lit with the EEVEE balance of
`layout_preview.json`, as in the videos. Atlases are premultiplied PNGs,
sRGB-encoded after dividing by `scale`. The whole pass takes about 3 minutes
(about 1 minute of it is the scene build).

**Zoom views and ids** ([scene/game_views.py](scene/game_views.py)). The
game camera zooms from 0.5 (the intro) through 1.0 (the main frame) to 2.0
(close on an object). `wide` is 2560 × 1440 over twice the main frame's width
and height. `tiles` are one 1280 × 720 main-frame rectangle around each
hotspot, rendered at twice the density (2560 × 1440 each). The tiles overlap,
so the script renders their union once, as a few border renders of the
5120 × 2880 frame that overlap by 24 main-frame pixels and are cross-faded
there, and cuts the tiles out. Each view has the main frame's light groups,
denoising and checks; a tile lists only the groups that reach it and adds the
faint rest of the others to its base. A second, fast render without the haze
and fog volumes gives depth, the masks and the hotspot ids: 8-bit, 0 for
nothing, k for hotspot k in `hotspots.json` order, from the object index of
each hotspot's objects. `--view ids` writes the main frame's `masks/ids.png`.
`--measure` renders a reduced pass and prints time estimates first.

**Data** ([scene/export_game.py](scene/export_game.py)):

- `proxy.glb`: wall and tower boxes with the gate passage open up to the
  barred leaves, prop footprint hulls and the floor;
- `walk.glb` ([scene/game_walk.py](scene/game_walk.py)): only the surfaces a
  person stands on, from the asset geometry: the courtyard floor without
  obstacles, the gate passage, the 24 treads and landing of the wall stair,
  the gallows stair and deck, and the curtain wall-walks at 6 m behind the
  parapets: the west curtain from the NW tower door, and the east chamfer,
  east and south-east curtains from the NE tower door. Each face's material
  names the surface underfoot (`cobble`, `mud`, `straw` from the floor
  material's own maps, `stone_stair`, `stone_walk`, `wood`), for footstep
  sounds. Plus stair links, the exits (gate, guardroom, cookhouse, stable) and
  one portal: the NW and NE tower doors are the two ends of the way through
  the towers and the gatehouse at wall-walk level;
- `crow.glb`: one perched crow with `body`, `head`, `tail`, `wing_l` and
  `wing_r` nodes pivoting at the joints, and the perch list (the plan's crow
  points and the merlon tops);
- the lights, each tagged with its light group, and the hotspots.

`scripts/game_overlay.py` projects the walk mesh, exits and perches onto
`reference.png` (`game/build/overlay_walk.png`, and by surface type
`overlay_surfaces.png`) to check that they match the picture. Its `views`
mode draws the id masks over the frames and each tile beside the main frame
upscaled (`game/build/check_*.png`).

### Runtime

`game/config.json` names the data to load: `data` is the scene.json (`data/scene.json` is the
Blender export), `sounds` the sounds.json (`data/sounds.json` from the audio pass). The stand-ins
in `game/assets_stub/r20/` come from
[scene/make_game_stub_r20.py](scene/make_game_stub_r20.py), which adds the round-20 keys to the
round-19 export: a wide view made by mirroring the frame, five zoom tiles made by upscaling, an
ids mask from the hotspot click boxes, surface materials and wall-walks on walk.glb, the NW
tower portal, an upscaled `@2` flame and stand-in sounds. Switching to the real data is a
change of those two keys.

```bash
/Applications/Godot.app/Contents/MacOS/Godot --path game --resolution 2560x1440 -- --capture
/Applications/Godot.app/Contents/MacOS/Godot --path game --resolution 2560x1440 \
    --write-movie shots/clip/rain1/f.png --fixed-fps 24 -- --clip=rain1
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 scene/make_game_stub_r20.py
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python scene/bake_view_lut.py -- --look "AgX - Punchy"
```

How the frame is drawn:

- The 3D world renders into a linear HDR SubViewport at the window's own pixel size; the
  16:9 frame is fitted and letterboxed when the window aspect differs, fullscreen included.
- [camera_rig.gd](game/scripts/camera_rig.gd) zooms one orthographic camera: the intro eases from
  0.5 (the wide view) to 1 over `camera.intro_s` seconds; an interaction eases to 2 on the
  hotspot's tile and back to 1 when the dialogue closes (a critically damped spring on log zoom
  and centre). The camera moves only across its own axis, so the frame's depth stays valid and
  the figure, crows, rain and flipbooks stay registered at every zoom.
- [compositor.gd](game/scripts/compositor.gd) draws base + sum(group x intensity) on a
  full-screen quad and writes the frame's depth, so the figure and the crows hide behind walls.
  It picks per pixel between the main frame, the wide view (zoom < 1, freed after the intro) and
  the focused hotspot's 2x tile (loaded on a worker thread, blended in above zoom 1.2). Each
  group's intensity is level^1.3 of its curve in [curves.gd](game/scripts/curves.gd), a port of
  scene/anim.py with the same hashes and seeds.
- [view.gd](game/scripts/view.gd) applies Blender's view transform and look through a 3D LUT
  baked from Blender's own OCIO config by [scene/bake_view_lut.py](scene/bake_view_lut.py)
  (`game/luts/<view>__<look>.f32`). A look without a LUT falls back to plain sRGB with a warning.
- The still's compositor post runs in the game too ([view.gd](game/scripts/view.gd)): saturation,
  bloom, lift/gamma/gain and the vignette of `setup_post()` in build_scene.py, in linear light
  before the view transform. The layers carry the exposure and Blender grades before it, so the
  post divides by 2^`exposure_applied_ev` first and multiplies back after. `"post": false` in
  `config.json` turns it off.
- Real-time lights follow their group ([lights.gd](game/scripts/lights.gd)); flipbooks play in
  their pixel rect at their depth ([flipbooks.gd](game/scripts/flipbooks.gd)); an `@2`
  entry replaces its 1x entry while a zoom tile that contains it is shown.
- Rain ([rain.gd](game/scripts/rain.gd)) is GPU particles, one per drop. Each falls at its own
  terminal velocity (7 to 9 m/s) and follows the wind at its own position with its own lag and
  turbulence; gust bands travel downwind across the yard. A drop lands where its depth crosses
  the frame's depth at its pixel, and the same particle becomes a splash there. Ripple rings in
  the puddle mask and faint splashes on wet upward faces stay in background.gdshader.
- Crows ([crows.gd](game/scripts/crows.gd), [crow.gd](game/scripts/crow.gd)) idle on perches
  like scene/anim_crows.py, take off when the figure comes within 3 m, and fly to a free perch.
- [navigation.gd](game/scripts/navigation.gd) bakes a navmesh from walk.glb plus links and
  reads each face's surface material; walking into an exit shows a title card.
  [portals.gd](game/scripts/portals.gd) takes the figure through tower doors: it disappears,
  and after the portal's seconds steps out at the other end. A click on another part of the walk
  mesh is routed through a portal.
- [audio.gd](game/scripts/audio.gd) plays the rain bed and the fire loop on an "Ambience" bus
  whose level, low-pass and reverb follow the zoom, footsteps by surface (puddle mask under the
  foot) on each footfall of the gait, click sounds, each hotspot's sound and the portal doors.

[interaction.gd](game/scripts/interaction.gd) decides what a click does. A click on a walkable
surface walks there, even on a hotspot's own boards (the gallows deck); a click on the object
itself, where nothing is walkable within 0.4 m, interacts. Shift-click or a right click always
interacts. The hotspot under the pointer comes from the ids masks; it glows with a soft outline,
and holding Tab outlines and names every hotspot. F1 shows the proxy edges, the walk mesh,
stand points and exits; F2 toggles rain. `--capture` measures the view transform against
`reference.png` and the frame times, and saves check frames to `game/shots/` (needs a window).
`--clip=rain1|rain2|intro|interact` records motion clips under Movie Maker.
`--off=rain,flipbooks,crows,background` hides parts for debugging; `--no-intro` starts at zoom 1.

## Known issues

- **Rain streaks** in the Blender videos are quads facing the reference camera; the orbit
  script rebuilds them every frame for the moving camera.
- **Coplanar solids:** Cycles shades a face that lies inside another solid as
  black. Blocks of the same height that meet get an `h_offset` of a few mm.
- **Hidden from the main camera:** the stable and most of the forge stand
  behind the south-east curtain; check them in the plan and eye views.
- **Shadow budget:** every point light uses EEVEE shadow tiles. Watch for
  "Shadow buffer full" and raise `shadow_pool_size` in `render()` or drop a
  light.
- **Motion only in the videos:** [scene/anim.py](scene/anim.py) moves fires,
  window light, the banked forge, crows ([scene/anim_crows.py](scene/anim_crows.py))
  and trees as functions of time, and only `render_orbit.py` calls it; the
  Cycles still is static. The fire and smoke shader noise follows scene frames,
  not `anim.apply(t)`. There are no colliders.

## Generated meshes (TRELLIS.2)

`scripts/gen_prop.sh <name>` turns `props/crops/<name>_rgba.png` into
`props/meshes/<name>.glb` with TRELLIS.2 on MLX. It takes 5–9 min per prop on
an M1 Pro, and the meshes come out dark and noisy, so `build_scene.py` does not
use them. Keep this route for a hero prop that procedural modeling cannot
reach.

- `scripts/crop_props.py` cuts crops from [props/crops.json](props/crops.json).
- `scripts/mask_props.py` adds alpha mattes with rembg. TRELLIS.2 then skips
  its own background remover, whose bundled checkpoint does not load.

## Timings

[timings.csv](timings.csv) logs every slow step with its estimate and the
measured time. `iterate.sh` and `gen_prop.sh` append to it.

## Stack

- Python 3.13 venv at `.venv`, managed by uv, with its cache in `.uv-cache/`.
- [mlx-spatial](https://github.com/appautomaton/mlx-spatial), installed from
  the GitHub main tarball. The PyPI 0.0.3 release does not match the weights.
- Weights:
  - `weights/trellis2/` is the `appautomaton/trellis2-mlx-8bit` bundle
    (11 GB). It includes RMBG, which is licensed for non-commercial use only.
  - `weights/u2net/` holds the rembg models.
- Blender 5.2 at `/Applications/Blender.app`.
- `huggingface_hub` fails inside the sandbox with `OSStatus -26276`
  (system TLS). Download with plain `curl` from
  `huggingface.co/<repo>/resolve/main/<file>` instead.
