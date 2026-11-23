# Codebase map

What lives where, the entry points, and how a change travels from Blender to the game.
[pipeline.md](pipeline.md) has the export steps and the data contract. [agents.md](agents.md)
says how to work on it in parallel.

## Folders

| Path | Holds |
|------|-------|
| [locations/](../locations) | One folder per location: the data that makes a place (below) |
| [scene/](../scene) | Shared Blender code: scene build, materials, props, animation, game export steps |
| [scene/assets/](../scene/assets) | One procedural prop per module, `build(kit, mats, rng) -> root`; `_name.py` files are helpers |
| [scene/mats/](../scene/mats) | One material recipe per key of [materials.py](../scene/materials.py); `_name.py` files are helpers |
| `scene/textures/` | Poly Haven scans (not in git; `python3 scripts/fetch_textures.py`) |
| [game/](../game) | Godot 4.7 project: [scripts/](../game/scripts), [shaders/](../game/shaders), `data/`, `assets/` (export output, not in git), `luts/`, `config.json` |
| [scripts/](../scripts) | Command-line tools: [game.py](../scripts/game.py), [gpu.py](../scripts/gpu.py), compare, overlays, videos, texture fetch |
| [audio/](../audio) | Sound effects (Stable Audio 3), prompts, normalisation, the game audio pass |
| [characters/](../characters) | One folder per person: portraits, lines, voice takes, talking-head clips, and the recipe ([marl](../characters/marl/README.md)) |
| [docs/](.) | These pages |
| `renders/` | Previews, drafts, check views, videos (not in git) |
| [ref/](../ref) | The AI reference image (art direction, not a blueprint) |
| [props/](../props) | Crops of the reference for the TRELLIS.2 mesh route (unused by the build) |
| [reports/](../reports) | Round reports |

## A location

`locations/<name>/` holds everything that is specific to one place:

| File | Content |
|------|---------|
| `plan.json` | The place in metres: heights, merlon style, wall blocks, floor polygon, props, mounted parts, crows, scale figures |
| `trace.json` | The main orthographic camera (elevation, yaw, px/m, image centre) |
| `layout.json` | The Cycles look: resolution, samples, exposure, sky and moon, haze, post, rain, `prop_light_scale` |
| `layout_preview.json` | The EEVEE look for previews, check views and videos |
| `location.json` | Tables: check-view cameras, light-group names, crow perch names, fire simulations, hotspots with their look texts |

[scene/location.py](../scene/location.py) is the only code that knows these paths. Every script
takes `--location <name>` (default `courtyard`, or `GAME_LOCATION`). Shared code reads the
current location's files through `location.plan()`, `location.load(name)` and
`location.table(key)`.

Still courtyard-specific in shared code: [terrain.py](../scene/terrain.py) (the mound and the
cliff), [game_walk.py](../scene/game_walk.py) (the gate passage, wall stair, gallows and
wall-walk portal), the video soundtrack sources in [orbit_audio.py](../scene/orbit_audio.py), and
props that place themselves from plan keys (`age_dressing`, `ground_dressing`, `drips`,
`west_ditch`). A second location will move these behind the location as well, for example as a
`locations/<name>/location.py` hook.

### Game data per location (planned)

Today every location exports into `game/` (`location.game_dir()`), which fits one location.
With more locations:

- The export of location `<name>` goes to `game/locations/<name>/` with the same layout as
  `game/` has now: `assets/`, `data/scene.json`, `data/hotspots.json`, `build/`.
  `location.game_dir()` is the one place that changes.
- Shared game files stay at the top: `luts/`, shared audio (footsteps, clicks), `config.json`.
- `config.json` gets `start` (the first location) and the game resolves `walk.exits[].target`
  to `locations/<target>/data/scene.json`. An exit whose target has no export shows its title
  card, as now.
- `sounds.json` splits into a shared part (footsteps, clicks, portals) and a per-location part
  (hotspot sounds, ambience).
- Each location keeps its own `build/steps/` stamps, so `scripts/game.py final --location <name>`
  renders only that place.

## Entry points

| Command | Does |
|---------|------|
| `scripts/game.py check` | Builds the scene without rendering, validates the game data, runs the game headless (about a minute) |
| `scripts/game.py preview` | EEVEE still of the location to `renders/preview/` |
| `scripts/game.py draft [steps]` | The export steps at low quality into `renders/draft/<location>/` |
| `scripts/game.py final [steps]` | The game export into `game/`; only stale steps run |
| `scripts/game.py status` | Which steps are stale, and the changed inputs |
| `scripts/gpu.py status` | The GPU queue |
| `scripts/iterate.sh` | Main Cycles still plus scale, plan and eye views, scored against the reference |
| `scripts/orbit.sh [--move descent]` | The 360° orbit or the descent video, with soundtrack |
| `scene/build_scene.py` | One still of the location (`--view ref|plan|eye`, `--check-scale`, `--layout`, `--percent`) |
| `scene/prop_preview.py <prop>` | One prop on its own, or `--swatches` for every material |
| `scripts/game_overlay.py` | Check images of the export (walk mesh, exits, perches, ids, tiles) |
| `Godot --path game` | The game |

## Scene code

| Module | Role |
|--------|------|
| [build_scene.py](../scene/build_scene.py) | `build_world()`: sky and moon, wall blocks, props, crows, ground. Cameras, haze, rain, compositor post, still render |
| [game_frame.py](../scene/game_frame.py) | The 2560 × 1440 game camera, the static frame, light groups, Godot axes, hotspot volumes |
| [location.py](../scene/location.py) | The current location and its files |
| [planlib.py](../scene/planlib.py) | Plan helpers: entries, heights, wall blocks, point in polygon |
| [kit.py](../scene/kit.py) | Geometry helpers for props |
| [materials.py](../scene/materials.py) | The shared material library; `mats/<key>.py` replaces a built-in recipe |
| [terrain.py](../scene/terrain.py) | Ground height outside the walls |
| [anim.py](../scene/anim.py), [anim_crows.py](../scene/anim_crows.py) | Motion as functions of time: fires, windows, smoke, trees, crows |
| `game_layers.py`, `game_views.py`, `game_flipbooks.py`, `game_fire.py`, `bake_view_lut.py`, `export_game.py`, `game_walk.py` | The game export steps ([pipeline.md](pipeline.md)) |
| [check_scene.py](../scene/check_scene.py) | The scene part of `game.py check` |
| `render_orbit.py`, `descent.py`, `orbit_audio.py` | Videos and their soundtrack |
| `game_fire_check.py` | Check frames of the fire flipbooks over the frame |

## How a change flows

```mermaid
flowchart LR
    L["locations/&lt;name&gt;/<br/>plan, trace, layout, tables"] --> B["scene/build_scene.build_world<br/>+ assets, mats, terrain"]
    B --> P["preview<br/>EEVEE still, ~1 min"]
    B --> F["game_frame.build<br/>game camera, static frame"]
    F --> R["render steps<br/>layers, ids, wide, tiles,<br/>flipbooks, fire"]
    R -->|"build/*.json"| E["export_game.py"]
    F --> E
    E -->|"data/scene.json, hotspots.json,<br/>assets/*.glb"| G["Godot game/"]
    A["audio pass"] -->|"data/sounds.json"| G
    G --> C["check: data + headless run"]
```

1. Edit a location file, a prop or a material.
2. `scripts/game.py preview` to look at it, `scripts/game.py check` to catch breakage.
3. `scripts/game.py draft <step>` for a quick look at one game step in the real pipeline.
4. `scripts/game.py final` (or the nightly run) re-renders only what the change touched:
   a hotspot text reruns only the export; a hotspot's click box reruns ids, wide, tiles and the
   export; a prop or material reruns everything but the LUT.
5. Open the game: `/Applications/Godot.app/Contents/MacOS/Godot --path game`.

## Game runtime

`game/config.json` names the data (`data/scene.json`, `data/sounds.json`).
[main.gd](../game/scripts/main.gd) wires the parts.

- The 3D world renders into a linear HDR SubViewport at the window's pixel size. The 16:9 frame
  is fitted and letterboxed when the window aspect differs, fullscreen included.
- [camera_rig.gd](../game/scripts/camera_rig.gd) zooms one orthographic camera: the intro eases
  from 0.5 to 1 over `camera.intro_s` seconds; an interaction eases to 2 on the hotspot's tile and
  back to 1 when the dialogue closes. The camera moves only across its own axis, so the frame's
  depth stays valid at every zoom.
- [compositor.gd](../game/scripts/compositor.gd) draws base + Σ(group × intensity) and writes
  the frame's depth, so the figure and the crows hide behind walls. It picks per pixel between
  the main frame, the wide view (zoom < 1, freed after the intro) and the focused hotspot's tile.
  Each group's intensity is level^1.3 of its curve in [curves.gd](../game/scripts/curves.gd), a
  port of anim.py with the same hashes and seeds.
- [view.gd](../game/scripts/view.gd) applies Blender's view transform and look through a 3D LUT
  baked by [bake_view_lut.py](../scene/bake_view_lut.py), and the still's compositor post
  (saturation, bloom, lift/gamma/gain, vignette) in linear light. `"post": false` in
  `config.json` turns the post off.
- [lights.gd](../game/scripts/lights.gd): real-time lights follow their group.
  [flipbooks.gd](../game/scripts/flipbooks.gd): flipbooks play in their rect at their depth.
- [rain.gd](../game/scripts/rain.gd): GPU particles, one per drop, with terminal velocity, wind,
  travelling gusts and splashes where the drop's depth crosses the frame's depth.
- [crows.gd](../game/scripts/crows.gd), [crow.gd](../game/scripts/crow.gd): crows idle on
  perches like anim_crows.py, take off when the figure comes within 3 m, and land elsewhere.
- [navigation.gd](../game/scripts/navigation.gd) bakes a navmesh from walk.glb plus links and
  reads each face's surface; walking into an exit shows a title card.
  [portals.gd](../game/scripts/portals.gd) takes the figure through tower doors.
- [audio.gd](../game/scripts/audio.gd): rain bed and fire loop on an "Ambience" bus that follows
  the zoom, footsteps by surface, clicks, hotspot sounds and doors.
- [interaction.gd](../game/scripts/interaction.gd): a click on a walkable surface walks there; a
  click on the object itself interacts; Shift-click or right click always interacts. Hover glows,
  Tab outlines every hotspot.
- [npc.gd](../game/scripts/npc.gd): people from `data/npcs/<id>.json`: a figure on the walk, a
  conversation tree, a talking portrait (InfiniteTalk frames per line) and a listening loop
  between lines, in the dialogue column of [ui.gd](../game/scripts/ui.gd).
- [perf.gd](../game/scripts/perf.gd): F3 frame-time overlay; `game/logs/perf.csv` gets one row
  per 5 s and one per hitch (a frame over 50 ms) with the event before it.
- [compositor.gd](../game/scripts/compositor.gd) swaps zoom tiles into one fixed set of textures
  allocated at start, one texture or layer per frame, so a tile never stalls a frame.
- [smoke.gd](../game/scripts/smoke.gd): the headless smoke test of `game.py check`.

Debug keys and flags: F1 shows the proxy edges, walk mesh, stand points and exits; F2 toggles
rain. `--capture` measures the view transform against `reference.png` and the frame times and
saves check frames to `game/shots/` (needs a window). `--clip=rain1|rain2|intro|interact` records
clips under Movie Maker. `--off=rain,flipbooks,crows,background` hides parts; `--no-intro` starts
at zoom 1; `--data=<path>` loads another scene.json. `--npc-check` talks to the first person and
saves screenshots; `--perf-check` loads four tiles and zooms onto each, for `logs/perf.csv`.

```bash
/Applications/Godot.app/Contents/MacOS/Godot --path game --resolution 2560x1440 -- --capture
/Applications/Godot.app/Contents/MacOS/Godot --path game --resolution 2560x1440 \
    --write-movie shots/clip/rain1/f.png --fixed-fps 24 -- --clip=rain1
```
