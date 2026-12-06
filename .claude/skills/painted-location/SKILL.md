---
name: painted-location
description: Builds a game location from a painting instead of a full 3D render - Blender blockout with a true orthographic camera, gpt-image base painting, relit plates per time of day, depth and walk map from the painting, live layers (lamps, water, smoke, figure shadows, video-model clips, a crowd), and the verdict of the harbour test scene - what holds, what fails and how to plan the next scene. Use it before planning or building any painted location, when a painted scene is extended, relit, assembled or checked, when a painted object should move, or when figures are hidden or blocked wrongly by the picture.
---

# Painted locations

A painted location is a picture first. A simple 3D blockout fixes the camera and the scale,
gpt-image paints over it, and the game adds everything that moves or shines. The harbour
(`game/locations/harbour`) is the test scene of this method. It is an experiment, not a
finished location.

```bash
/Applications/Godot.app/Contents/MacOS/Godot --path game -- --start=harbour --no-intro --raw
```

Flags: `--hour=<h>` holds the clock, `--start-hour=<h>` starts it there, `--day-s=<s>` sets the
length of a day, `--flat-shadows` and `--figure-style=` switch a layer for comparison. F6 and
Shift+F6 step the hour. Blender and windowed Godot run through
`python3 scripts/gpu.py run --name <n> -- <command>`.

## Verdict of the harbour

The user played the harbour on 2026-12-06 and stopped work on it. The method is not proven.

**Holds up.** Use these again as they are.

| Part | Where |
|------|-------|
| The painted look, one detail for every hour, no double edges | [references/pictures.md](references/pictures.md) |
| Figures in the painting's style: contour, three tones, brush texture | "Figures" below |
| The crowd: standers with tasks, lanes, routines | "Crowd" below |
| Things that move as video-model clips: tree, banner, water, fountain | [references/motion.md](references/motion.md) |
| Time of day by mixing plates | "What the game adds" below |
| Figure shadows that bend onto walls and crates | "What the game adds" below |
| Music and a busy street ambience: with them the picture reads as a real place. The harbour has no ambience of its own; the user added both. | `sound-effects` skill |

**Fails.** About 90 % of the picture is right. The other 10 % breaks immersion at once.

| Defect the user found | Cause |
|-----------------------|-------|
| The figure walks over a cart, a pile and a bench | The walk map blocks only things between 0.5 m and 1.8 m high. Low solid things count as steps. |
| An empty patch of ground cannot be walked on, and cuts the figure and its shadow | The depth model reads a thing where the paint shows bare ground. Every later step trusts it. |
| The figure walks around washing that hangs overhead | A hanging thing has no footprint. Its depth is a guess (`HANGING`), and its ground line blocks the floor. |
| A roof outline is a few pixels too wide and cuts the figure | The depth's outlines lie a median 1.2 px from the paint's, and 47 % of them more than 1.5 px. |
| Lamp light looks like a blurred bloom at low resolution | Lamp layers are at the picture's size, not the plates', and are blurred over 50 px. Putting the plate's fine detail on them does not hide it. |
| A shadow that climbs a wall goes on behind the wall | The shadow is tested against the body only. Nothing tests whether a wall stands between the surface and the light. |

**The root cause is one.** The painter moves and reshapes what the blockout gives it. After
that the geometry and the picture disagree, and every game layer (depth, walk map, click areas,
lamp light, shadows) has to be recovered from the paint. Each recovery is right for most pixels.
The checks compare one recovered layer with another, so they pass while the game is wrong: the
occlusion audit reported 0 bad points on the build in which the user found the defects above.

## Rules for the next scene

These are recommendations from the harbour. The first four are the important ones.

1. **Start small.** One screen (2560 x 1440), under 50 painted objects, one or two clips, a
   handful of lamps. The harbour has two screens, about 560 objects, five clips, eleven lamps
   and a crowd, and every fix moved a defect to another place. Grow a scene only after the user
   has played it without finding a defect.
2. **Decide the walk area before painting, and keep it.** Draw it on the blockout as open
   ground. Tell the painter to leave it empty. Things stand against walls and at the edges.
   Do not derive the walk area from depth.
3. **Every painted thing on the ground blocks, whatever its height.** Take obstacles from the
   object map, not from a height band.
4. **Nothing hangs or reaches over ground a figure can stand on:** no washing lines, awnings,
   arches or low tree crowns over the walk area. The user's words: in a real game this would
   be removed, it is too complicated.
5. **Few occluders, each one checked by eye.** A figure can pass behind only a short list of
   things. For each one, look at the figure crossing its outline in a recording at full size.
6. **Lamp light at the plates' resolution, without blur.** Untested: paint the lit night at
   2x and treat "lamps on" as a plate state like an hour, with the base's detail from
   `relight_plates.py`. Keep separate layers only for lamps that flicker.
7. **Shadows need an occluder test.** Untested: march from the surface point toward the light
   through the picture's depth and drop the shadow when something is in the way.
8. **A different order may fit better.** The paint disagrees with the geometry because it comes
   after it. Two orders are not tried yet: model the scene in enough detail that the painter
   only restyles surfaces, or paint first and build the proxy geometry by hand on the finished
   picture.
9. **Play before reporting.** Record a walk through every zone (`--write-movie` with
   `--walk-to=<hotspot>`, the output folder must exist) and look at the frames at full size.
   A passing check is not a result.

## Pipeline

```mermaid
flowchart TD
    B["blockout.py<br/>boxes, true orthographic camera"] -->|render| G["blockout picture"]
    B -->|--export| X["build/harbour<br/>depth, lamp reach, walk map, proxy"]
    G -->|gpt-image paints over it| P0["base painting<br/>overcast, nothing lit"]
    P0 -->|gpt-image relights| R["relit painting per time of day"]
    P0 -->|gpt-image draws| M["mask, object map, id map"]
    P0 -->|upscale_painting.py| P2["base painting at twice the size"]
    R -->|relight_plates.py| PT["plates per time of day<br/>the base's detail, that time's light"]
    P2 --> PT
    PT -->|depth_model.py, painted_depth.py| D["depth in metres"]
    X --> D
    D --> A["harbour_assemble.py"]
    PT --> A
    M --> A
    A --> L["game/locations/harbour<br/>plates, lamp layers, depth, masks, walk mesh, scene.json"]
```

| Step | Tool | Result |
|------|------|--------|
| Blockout | `concept-art/harbour/blockout/blockout.py` in Blender | A flat-coloured picture, and with `--export` the depth, each lamp's reach, the walk map and a proxy mesh in `build/harbour` |
| Paint | `concept-art/harbour/edit.sh` with the prompts in `concept-art/harbour/v*/prompts` | The base painting and one painting per time of day |
| Maps | gpt-image, prompts `mask*.txt`, `ids*.txt`, `concept-art/harbour/v8/seg/prompt.txt` | Mask (ground, water, things), object map, id map |
| Upscale, plates | `scripts/upscale_painting.py`, `scripts/relight_plates.py` | Plates per time of day at both sizes |
| Depth | `scripts/depth_model.py`, `scripts/painted_depth.py` | Depth in metres at the plates' size |
| Assemble | `scripts/harbour_assemble.py` (about 8 min) | The game location |
| Check | `scripts/occlusion_audit.py`, `python3 scripts/game.py check` | Counts of wrong occlusion; the game's own checks |
| QA | `scripts/painted_qa.py`, run by the assemble step | Probes photographed in the game and judged by an outside reviewer |

`harbour_assemble.py` is written for the harbour: its paths, lamp table, hotspot texts and
constants are at the top of the file. A second painted location needs these moved into a data
file per location first.

Details: pictures, maps, upscaling and extending in
[references/pictures.md](references/pictures.md); depth, walk map and the occlusion checks in
[references/depth-and-walk.md](references/depth-and-walk.md); clips of moving things in
[references/motion.md](references/motion.md).

## Rules for a painting

- Nothing that moves and no artificial light is painted into a plate: no lamp glow, flames,
  smoke, people, or glints on water. The game adds them.
- The blockout's own shapes never reach the picture. A blockout render laid over the painting
  shows as ghost outlines. The blockout gives the camera, the scale and the metres; every pixel
  of light and colour comes from a painting.
- The base painting is overcast. Its even light stands in for the colour of the surfaces.
- All times of day share the base painting's detail (`relight_plates.py`). Two relit paintings
  mixed directly show double edges.
- One picture, never two: every layer the game draws lies on the same pixels as the painting.
- Never move, warp or displace painted pixels to fake motion, also not with optical flow from
  a clip.

## What the game adds

| Layer | Source | Code |
|-------|--------|------|
| Time of day | Two plates around the hour, mixed | `compositor.gd` `_update_daylight`, `layers.daylight` in scene.json |
| Lamp light | gpt-image paints the night with every lamp lit (`concept-art/harbour/v9/prompts/lamps.txt`). `painted_lamps` in `harbour_assemble.py` takes the night plate off and splits the light by lamp with the blockout's reach. Each lamp is lit `lit_after_h` hours after `lamps_on_h`. | Light groups, `background.gdshader` |
| Water, tree, washing, banner, fountain | Frames of a video-model clip, relit by the hour | `layers.motion`, `moving()` in `background.gdshader` |
| Puddles | Wind ripples as light on the painted puddles; no paint moves | `layers.puddle_wind`, `masks.puddle` |
| Smoke, flames | Shared flipbooks, tinted by the hour | `flipbooks.gd` |
| Figure light | Ambient and sun colour per plate | `main.gd` `_apply_daylight` |
| Figure shadow | From the sun or moon and the three strongest lamps, on the surface rebuilt from the picture's depth, tested against the body's capsule | `figure_shadow.gdshader`, `figure_look.gd` `use_picture`, `lights.gd` `sky` |
| Focus | The frame darkens away from the figure | `layers.post.focus`, `view_transform.gdshader` |
| A view that follows the figure | `camera.resolution` is the picture, `camera.screen` what the screen shows at zoom 1 | `camera_rig.gd` `follow` |

## Figures

`layers.figure_style: "painted"` in scene.json gives every figure a dark contour
(`figure_outline.gdshader`), light in three tones with ragged edges, brush texture fixed on the
figure, and colour pulled toward the painting under its feet (`figure.gdshader`,
`figure_look.gd`). Without the key a location keeps the photoreal look.

## Crowd

`game/locations/<name>/data/crowd.json` places the people; `crowd.gd` runs them.

- About 80 % stand still, alone or in groups. Only groups stand idle.
- Every single person carries something or does a task that fits the place (`crowd_pose.gd`,
  `crowd_props.gd`). A single without a task fails the check.
- A few have a routine: a short line with nothing in the way, walked forward and back.
- The rest walk lanes. A lane has one route that nobody else uses, starts and ends outside the
  picture, and gets a new walker every 12-20 s.
- Nobody looks at the player. A walker that would run into the player waits. Figures never
  overlap. The player's path goes around standers; a click inside a group ends next to it.
- Lanes and stand points are placed by hand on a plan image of the walk map. Moving them by
  script after a walk-map change gives crossing and bent lanes.

`Godot --path game --headless --audio-driver Dummy -- --start=harbour --no-intro --raw --crowd-check`
simulates three minutes and walks the player to every hotspot and into every group. It fails on
an overlap, a step off the walk mesh, an empty lane or a walk that does not arrive.
`game.py check` runs it for every location with a crowd.json.

## Checks the build runs

| Standard | Limit | Where |
|----------|-------|-------|
| The large plates lie on the small ones | at most 10 % of blocks 2 px or more off | `lies_on` in `harbour_assemble.py`, `upscale_painting.py` |
| Tiles are joined, not blended | at most 1 % of overlap pixels join differing tiles | `upscale_painting.py` |
| A moving object replaces its painted self | at most 200 px of the painted object uncovered | `write_motion` |
| Motion fits a calm day | mean change between frames at most 3.0 of 255 (not water, fountain) | `write_motion` |
| The depth's outlines are the painting's | median distance to the painted edge at most 1.5 px | `painted_depth.edge_check` |
| No figure stands in a thing | no stand point with more than 60 wrong px | `keep_showable`, `scripts/occlusion_audit.py` |
| The crowd keeps clear of objects and people | nobody off the walk mesh | `--crowd-check` |

These checks stop known defects from coming back. They do not show that the scene is right:
see "The root cause is one" above. The QA pass below is the check that looks at the game.

## The QA pass

`scripts/painted_qa.py` finds what a player would notice, without a player. The assemble step
runs it after every build (`--no-qa` skips it while iterating). `game.py check` fails for a
painted location whose current build has no finished pass, or has open findings.

```bash
.venv/bin/python scripts/painted_qa.py --location harbour            # plan, shots, review (about 10 min)
.venv/bin/python scripts/painted_qa.py --location harbour report     # the verdicts again
.venv/bin/python scripts/painted_qa.py --location harbour accept "<reason>"
```

Run it outside the sandbox: the game needs a window and the reviewer needs the network. The
game's window stays on top of all others for about two minutes.

| Step | What it does |
|------|--------------|
| plan | Truth checks against the object map, which the depth does not come from: walkable cells that lie on a painted thing, and bare ground that is not walkable. It also picks places to photograph (probes). |
| shots | The game puts the figure on every probe at zoom 2 (`--qa-shots`, `game/scripts/qa_shots.gd`) and the frames become sheets of four in `renders/<location>/qa/`. |
| review | A fresh `claude -p` run that has not seen the build judges every tile against the checklist in the script: ok, defect or unsure. |

| Probe kind | The figure is put | The reviewer looks for |
|------------|-------------------|------------------------|
| `on_thing` | on each painted thing with walkable cells on it | feet on a cart, a bench, a well |
| `blocked` | on bare ground the walk map blocks | open ground a player would expect to walk on |
| `outline` | half behind each large thing | a cut that leaves the painted outline |
| `shadow` | in front of a wall, late afternoon | a shadow that goes on behind the wall |
| `lamp` | near each lamp at night | lit paint blurrier than unlit paint |
| `overhead` | under each rope of `HANGING` | a figure cut wrongly by what hangs above |

Results are in `game/locations/<location>/data/qa.json`. A probe the reviewer calls a defect is
an open finding. `accept` writes `qa_accepted.json` for the current build only; it is the
user's decision, not the builder's. A new kind of defect from a playtest becomes a new probe
kind with its checklist line.

Result on the harbour (58 probes): 28 findings. It found the bench, the handcart, the pile,
the well, the fountain basin, the boats and the quay edge as walkable, one blocked patch of
open paving, three ragged outlines and blurred lamp light. It did not find the shadow that
goes on behind a wall (four shadow tiles came back unsure) and it passed the washing line.
The findings are open, so `game.py check` reports them for the harbour until the user accepts
them or the scene is fixed.

Limits: the reviewer judges stills, so it does not see motion or hear sound. It sees one
figure pose per place. A playtest by the user is still the last word; the pass is there so
that the playtest does not start with defects a still shows.

## Disk

- `game/shots/` has a `.gdignore`. Without it Godot imports every recorded frame into
  `game/.godot/imported` (12 GB after a few recordings).
- Keep one raw take per clip and one work folder per upscale. gpt-image `*.response.json`
  files are over 1 MB each.
- `build/harbour` (about 1 GB) is needed to assemble. `.uv-cache` holds the depth model's
  environment.
