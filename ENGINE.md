# The engine: a template for pre-rendered RPGs

This repository holds an engine for pre-rendered, voiced, Disco Elysium-style games and two
sets of test content built on it: the rendered garrison and the painted harbour. This file
separates engine from content, lists what the engine can do and how, and describes how to start
a new scene or a new game. What worked and what failed is in [POSTMORTEM.md](POSTMORTEM.md);
read it first.

## Two ways to make a location

Both end in the same game data: a picture in scene-linear light, a depth map, masks, a walk
mesh, light layers and a `scene.json`. The runtime does not know which way made them.

```mermaid
flowchart LR
    subgraph rendered["Rendered location"]
        PL["locations/&lt;name&gt;/<br/>plan, trace, layout, location"] --> BL["Blender build<br/>scene/build_scene.py"]
        BL --> EX["Export steps (Cycles)<br/>layers, ids, wide, tiles, flipbooks, fire, walk"]
    end
    subgraph painted["Painted location"]
        BO["Blockout<br/>concept-art/&lt;name&gt;/blockout"] --> GP["gpt-image<br/>base, hours, maps, upscale"]
        GP --> AS["Recover and assemble<br/>painted_depth, painted_masks, harbour_assemble"]
        BO --> AS
    end
    EX --> GD["game/locations/&lt;name&gt;/<br/>scene.json, assets"]
    AS --> GD
    CH["characters/&lt;id&gt;/"] -->|"TTS, InfiniteTalk, MPFB"| RT["Godot runtime<br/>game/scripts"]
    ST["game/data/story/*.ink<br/>game/data/*.json"] --> RT
    GD --> RT
```

| | Rendered | Painted |
|--|----------|---------|
| Skills | `scene-build`, `game-export` | `painted-location` |
| Geometry and picture | Agree by construction | Disagree; depth and walk map are estimates |
| State | Reliable, slow to change | Experimental; fails in play (see the post-mortem) |

## Engine and content, file by file

### Engine: keep these

| Area | Files |
|------|-------|
| Blender build | `scene/build_scene.py`, `kit.py`, `planlib.py`, `location.py`, `materials.py`, `mats/_scan.py`, `game_room.py`, `terrain.py` (still courtyard-specific) |
| Export | `scene/export_game.py`, `game_frame.py`, `game_layers.py`, `game_views.py`, `game_walk.py`, `game_fire.py`, `game_flipbooks.py`, `bake_view_lut.py`, `anim.py`, `anim_crows.py` |
| Generic props | `scene/assets/__init__.py`, `_fire.py`, `_lights.py`, `_tube.py`, `_sweep.py`, `human.py`, `crow.py`, `crow_flying.py`, `ground_mist.py`, `drips.py`, `grass_tuft.py`, `debris.py` |
| Painted pipeline | `scripts/upscale_painting.py`, `relight_plates.py`, `plate_register.py`, `depth_model.py`, `painted_depth.py`, `painted_masks.py`, `painted_motion.py`, `occlusion_audit.py` |
| Godot runtime | everything in `game/scripts/` and `game/shaders/`, `game/addons/inkgd` |
| Tools | `scripts/game.py`, `gpu.py`, `release.py`, `ink.py`, `character.py`, `design_voice.py`, `make_character.py`, `walkcheck.py`, `fetch_textures.py`, `fetch_character_assets.py`, `compare.py` |
| Process | `.claude/skills/` except `story-bible`, and `AGENTS.md` without its game sections |

### Content: replace these

`locations/*`, the garrison props in `scene/assets/`, `characters/*`, `game/data/*`, `audio/`,
`ref/`, `concept-art/*`, `build/*`, `.claude/skills/story-bible`, and the game sections of
`AGENTS.md`. `scripts/harbour_assemble.py` is harbour content inside a script: its paths,
lamp table and texts must move to a data file before a second painted location is built.

## Features and how each is built

### The picture

| Feature | How |
|---------|-----|
| Pre-rendered set | Rendered: Cycles, once, offline. Painted: gpt-image over a blockout. |
| Fixed orthographic camera per location | `camera` in scene.json. Rooms use a steeper, squarer camera. |
| A picture larger than the screen | `camera.resolution` is the picture, `camera.screen` what shows at zoom 1; the view follows the figure and stops at the edges (`camera_rig.gd` `follow`). |
| Live light | `base + Σ group × intensity`, with flicker curves ported from Blender (`curves.gd`, `anim.py`). |
| Time of day | Painted locations only: plates per hour, mixed (`layers.daylight`, `compositor.gd`). Lamps come on by the hour. |
| Characters behind walls | Live figures, crows and rain are depth-tested against the picture's depth. |
| Zoom | Rendered: a wide frame for 0.5 and tiles at 2x per hotspot. Painted: plates at twice the size. |
| Colour grading | AgX "Punchy" baked to a 3D LUT, plus saturation, bloom, lift/gamma/gain, vignette, and an optional focus that darkens away from the figure. |
| Weather | GPU rain particles with wind, gusts and depth-tested splashes. |
| Animated elements | Flipbooks for smoke, fire and banners. Live 3D crows. Video-model clips that replace a painted object (`layers.motion`). |
| Interiors | A location with `"kind": "room"`: cutaway walls, an invisible ceiling, point lights only, no rain, a room tone. |

### People

| Feature | How |
|---------|-----|
| 3D figure | MPFB human plus CMU motion capture (`make_character.py`, `characters/<id>/recipe.json`). AnimationTree blends idle, walk and talk. |
| Figure look | `figure.gdshader`. Photoreal by default; `layers.figure_style: "painted"` gives a contour, three tones and brush texture. |
| Figure shadow | Rendered: a capsule on the floor from three lamps. Painted: on the surface rebuilt from the depth, also from sun or moon. Neither tests for things between surface and light. |
| Crowd | `data/crowd.json`: standers with tasks, routines, lanes (`crowd.gd`, `crowd_pose.gd`, `crowd_props.gd`). |
| Talking portrait | A gpt-image portrait framed on the face; InfiniteTalk turns each line into a clip; a listening loop between lines. |
| Voice | Designed from a text description (Qwen3-TTS VoiceDesign) or cloned; every line through `tools/say`. |
| One command per person | `scripts/character.py <id> voice pick clips game`. |

### Play

| Feature | How |
|---------|-----|
| Click to walk | Navmesh baked from the walk mesh plus stair links. Footsteps by surface. |
| Hotspots | An id mask. Hover glows, Tab outlines everything. Look texts are Ink knots `look_<id>`. |
| Doors and locations | Portals within a location; exits to other locations with a fade and an autosave. |
| Dialogue | Ink through inkgd. Tags for speaker, voice line, skill line, check and journal; externals for items, flags, rolls and chapter end. |
| Skills and checks | Six skills from JSON. Passive checks speak as inner voices. White checks can be retried, red checks not. Dice are seeded, so a loaded save never rerolls. |
| Character creation, journal, inventory, sheet | `archetypes.gd`, `journal.gd`, `inventory.gd`, `sheet_ui.gd`. |
| Chapters | `end_chapter("<id>")`: a card, then a page of the player's choices and rolls. |
| Saves | Slots, quick save, autosave on location change. |
| Menus and settings | Title, pause, load and save; volumes, text speed, auto-advance, fullscreen. |
| Controller | Xbox pad through InputMap actions. |
| Audio | Ambience bus with a zoom low-pass, a fire loop, voices duck the ambience, no reverb. Title music on its own bus (`music.gd`). Locations have no music or street ambience yet. |

### Tooling

| Feature | How |
|---------|-----|
| Render tiers | `game.py check` (no GPU), `preview`, `draft`, `final`. Only stale steps re-run. |
| GPU queue | `gpu.py run` runs every GPU job alone and logs timings. |
| Automatic checks | Smoke test, systems test, a scripted playthrough, a crowd simulation, menu/UI/character screenshot runs, walkability and occlusion checks without the game. |
| QA pass for painted locations | `scripts/painted_qa.py`: truth checks against the object map, the figure photographed on every probe, an outside reviewer's verdicts. Runs after every assemble; `game.py check` needs it finished. |
| Release | `release.py`: compressed textures, one `.pck`, a Mac app, a check inside the exported app. Its outputs (`game/release`, `dist`) are not kept; build them when needed. |

## What the engine still needs

**Picture and camera**
- A fixed internal render resolution with upscaling, so 5K screens run at 60 fps.
- Figure shadows that stop at things between surface and light.
- Lamp light at the plates' resolution for painted locations.
- Time of day for rendered locations.
- Golden screenshots per location with a diff threshold.
- A painted location defined by data, not by a script per location.

**Characters**
- NPCs that change position with story state and say ambient barks.
- Props and hotspots that appear or vanish by Ink variable.
- A local talking-head model.
- Better photoreal figures: corrected rest pose, cloth, hand scale.

**Role-playing systems**
- A thought cabinet, health and morale, experience and level-up, clothing that changes skills,
  a clock that events depend on, a map with travel, a dialogue log, a location voice.

**Production**
- Ambience and music per location, with stems and stingers.
- Localisation, accessibility, a graph export of the Ink story.
- A bug log and a QA pass at the target screen every round.

## Starting a new scene

1. Read [POSTMORTEM.md](POSTMORTEM.md), "Rules for the next scene" and "Open question".
2. Agree the method with the user: rendered, painted with the simple-scene rules, or one of
   the untried foundations.
3. Write the brief: function of every building, camera, walk routes, exits, what must be
   readable. The user approves it.
4. Build one screen. Add sound early. Record a walk through every zone and look at it.
5. The user plays it. Grow the scene only when it plays without a defect.

## Starting a new game

1. Copy the engine files of the table above. Keep one small test location and one test
   character so every check still runs.
2. Write the world and story outline (a new `story-bible` skill), the art direction, and one
   brief per location and per character.
3. Set the target machine, screen and frame rate, and measure there from the first round.
4. Build in rounds: the coordinator splits work by file ownership, a separate reviewer looks
   at the game, the user approves art direction, character art and audio.

## The skills

| Skill | Reuse |
|-------|-------|
| `agent-workflow` | As is. |
| `scene-build` | The generic parts: locations, rooms, props, materials, look. The courtyard facts are content. |
| `game-export` | As is. |
| `painted-location` | As is; it holds the verdict and the rules for a next painted scene. |
| `godot-runtime` | As is. |
| `npc-pipeline` | As is. |
| `sound-effects` | Library first, generation for gaps, the user picks on a contact sheet. |
| `story-bible` | New per game. |
