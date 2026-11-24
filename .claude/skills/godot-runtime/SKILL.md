---
name: godot-runtime
description: The Godot 4.7 game of the garrison project (game/) - module map of game/scripts, how the pre-rendered frame is composited live, camera zoom, rain, crows, navigation, interaction, NPC dialogue, audio, debug keys and command-line flags, headless checks, screenshots and the performance log. Use it for any change to game code or shaders, for running or screenshotting the game, measuring frame times, or debugging what the player sees, even if the user only says "the rain looks off" or "it stutters".
---

# Godot runtime

```bash
G=/Applications/Godot.app/Contents/MacOS/Godot
$G --path game                                         # play
$G --path game --audio-driver Dummy -- --no-intro      # silent
$G --path game --headless --audio-driver Dummy -- ...  # no window, no GPU queue needed
```

Windowed runs need the sandbox disabled; run those that measure or screenshot through
`scripts/gpu.py run`. When you start the game for the user, stop it afterwards: a running game
keeps the Mac busy and plays audio in the background.

## How the frame is drawn

`game/config.json` names the data (`data/scene.json`, `data/sounds.json`); `main.gd` wires the
modules.

- The 3D world renders into a linear HDR SubViewport at the window's pixel size; the 16:9 frame
  is letterboxed when the aspect differs (fullscreen too).
- `compositor.gd` draws `base + Σ group × intensity` and writes the frame's depth, so the figure
  and crows hide behind walls. Per pixel it picks the main frame, the wide view (zoom < 1, freed
  after the intro) or the focused hotspot's tile. Tiles refill one fixed texture slot, one layer
  per frame, so a tile never stalls a frame. Intensity is level^1.3 of a curve in `curves.gd`, a
  port of Blender's `anim.py` (same hashes and seeds).
- `view.gd` applies AgX "Punchy" through a baked 3D LUT and the still's post (saturation 0.9,
  bloom, lift/gamma/gain, vignette) in linear light, dividing by 2^exposure first.
  `"post": false` in config.json turns the post off.
- `camera_rig.gd`: one orthographic camera; intro eases 0.5 → 1; an interaction eases to 2 on
  the hotspot's tile and back. It moves only across its own axis so depth stays valid.
- `lights.gd` real-time lights follow their group; `flipbooks.gd` plays flipbooks at their depth.
- `rain.gd` GPU particles with terminal velocity, wind, gusts and depth-tested splashes.
- `crows.gd` / `crow.gd` idle on perches, take off when the figure comes within 3 m.

## Play

- `navigation.gd` bakes a navmesh from `walk.glb` plus stair links and reads each face's
  surface; `portals.gd` takes the figure through tower doors; exits show a title card when the
  target has no export.
- `interaction.gd`: click a walkable surface to walk, the object to interact; Shift-click or
  right-click always interacts; hover glows, Tab outlines every hotspot.
- `player.gd`: the figure (`walk_to`, `stop`, `face`, `palette`); SPEED 1.75 m/s.
- `npc.gd`: people from `data/npcs/<id>.json`: a figure, the conversation, a talking portrait
  (InfiniteTalk frames per line) and a listening loop between lines in `ui.gd`'s dialogue column
  (keys 1–9 pick options). See `npc-pipeline`.
- `audio.gd`: rain bed and fire loop on an "Ambience" bus with a low-pass that follows the zoom,
  footsteps by surface (puddle mask under the figure), clicks, hotspot sounds, doors. No reverb.

## Debug keys and flags

| Key / flag | Does |
|------------|------|
| F1 | Proxy edges, walk mesh, stand points, exits |
| F2 | Rain on/off |
| F3 | Frame-time overlay: fps, mean, 1 % low, worst, draw calls, video memory, last hitch |
| Tab | Outline every hotspot |
| `--no-intro` | Start at zoom 1 |
| `--off=rain,flipbooks,crows,background` | Hide parts |
| `--data=<path>` | Load another scene.json |
| `--capture` | Measures the view transform against `reference.png`, frame times, saves check frames to `game/shots/` (window) |
| `--snap` | One screenshot |
| `--clip=rain1\|rain2\|intro\|interact` | Clips under Movie Maker (`--write-movie shots/clip/<n>/f.png --fixed-fps 24`) |
| `--npc-check` | Talks to the first person, saves screenshots |
| `--perf-check` | Loads four tiles and zooms onto each, for `logs/perf.csv` |

`game/logs/perf.csv` (not in git) gets one row per 5 s (mean, p99, worst, fps, 1 % low, video
MB) and one per hitch over 50 ms, blamed on the last `perf.mark(event)`. Steady state is about
57–60 fps at 1440p with vsync, video memory ~1.7 GB.

## Checks

`python3 scripts/game.py check` runs `smoke.gd` headless (90 frames) and fails on any script
error. Add a short check for each new system to the smoke test or a `--<name>-check` flag:
something that proves the core behaviour (a save/load round trip, a dialogue choice advancing),
not exhaustive coverage.
