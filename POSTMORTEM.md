# Post-mortem: two ways to build a location

This repository holds two experiments on one engine. Both ask whether one person working with
Claude can build a pre-rendered, voiced RPG of Disco Elysium style.

| Experiment | Location | How the picture is made | State |
|------------|----------|-------------------------|-------|
| Rendered | The garrison: courtyard, cookhouse, commander's tower | Procedural Blender scene, path-traced in Cycles, split into light groups | A playable, voiced first chapter. Closed after the playtest of 2026-11-25. |
| Painted | The harbour | A Blender blockout, painted over by gpt-image, with depth and walk map recovered from the painting | Playable, not convincing. Stopped after the playtest of 2026-12-06. |

Read this file before planning a new scene. The engine and its features are in
[ENGINE.md](ENGINE.md). How to do each task is in the project skills (`.claude/skills/`);
the painted method is in
[painted-location](.claude/skills/painted-location/SKILL.md).

## The two methods side by side

| | Rendered | Painted |
|--|----------|---------|
| Look | Photoreal. Strong set, weak live figures next to it. | Painterly. Figures drawn in the same style sit well in it. |
| Geometry and picture | Always agree: depth, walk mesh, click areas and light come from the same scene. | Disagree: the painter moves and reshapes things, and every layer is recovered from the paint. |
| Cost of a change | A Blender edit and a render of up to 4 hours. | A new painting in minutes, then every recovered layer again. |
| Time of day | One light state per render. | Plates per hour, mixed live. |
| Layout quality | Depends on a plan nobody owned. | The painter composes a believable place by itself. |
| Main failure | Layout, figures, performance at 5K. | Occlusion and walkability are right for about 90 % of the picture. |

Neither method is the answer yet. The rendered method is reliable and slow. The painted
method is fast and looks better, and fails in play. See "Open question" at the end.

## What worked in both

- **Everything is data.** Locations, people, items, sounds and chapters are JSON or Ink.
  A new person is a recipe and one command.
- **Disco Elysium systems in Ink:** passive skill voices, white and red checks, a journal, an
  inventory, chapters and a summary of choices. The engine only reads tags.
- **Talking portraits and designed voices.** InfiniteTalk clips of a generated portrait with a
  voice designed from a text description are the strongest part of a conversation.
- **Checks that play the game.** `--playthrough-check` plays the quest through real clicks and
  doors, and `--crowd-check` simulates the crowd, so a broken quest or a walker inside a wall
  fails `game.py check`.
- **The single-GPU queue.** `scripts/gpu.py` runs Blender, Godot and model jobs one at a time
  and logs timings.
- **Live layers on a still picture.** Fire light, rain, crows and smoke on the render; lamps,
  moving water, a tree in the wind and a crowd on the painting.
- **Sound makes the place.** With music and a busy street ambience the harbour reads as a real
  place. The user added both by hand.

## What worked in the painted harbour

- **Figures in the painting's style:** a dark contour, three tones, brush texture. The user
  rates the look and the animations as good.
- **A crowd of standers with tasks, lanes and routines.** About 80 % stand; every single
  person does something.
- **One detail for every hour.** Only the light of a relit painting is used, on the base
  painting's detail, so two hours mix without double edges.
- **Upscaling by tiles that are joined, not blended.** No ghost outlines.
- **Moving things as video-model clips** that replace the painted object: tree, banner, water.
- **Figure shadows that bend** onto walls and crates, from the picture's depth.

## What failed in the painted harbour

The user's summary: it works 90 %, and when it does not work it breaks immersion. Six defects
from ten minutes of play:

| Defect | Cause |
|--------|-------|
| The figure walks over a cart, a pile and a bench | The walk map counts things under 0.5 m as steps. |
| An empty patch of ground is blocked and cuts the figure and its shadow | The depth model reads a thing where the paint shows ground. |
| The figure walks around washing that hangs overhead | A hanging thing has no true depth or footprint in a painting. |
| A roof outline cuts the figure by a few pixels | The recovered depth lies 1–2 px off the painted outline along long edges. |
| Lamp light looks like bloom from an old game | Lamp layers have half the plates' resolution and a wide blur. |
| A shadow goes on behind the wall it climbs | The shadow is not tested against other things between surface and light. |

Three lessons sit under these defects.

### The picture and the geometry disagree

The blockout fixes camera and scale. The painter then adds barrels, moves ropes and reshapes
roofs. From that moment depth, walk map, click areas, lamp light and shadows are estimates
taken from the paint. Three ways to get depth were built one after another (the blockout's
own, a board per painted object, a depth model fitted to the blockout). Each was better than
the one before, and none was right everywhere.

### The checks compared estimates with estimates

Every reported defect became a fix, a check and a rule. The checks grew to eight and all
passed: outlines 1.2 px from the paint, no stand point with wrong pixels. The user then found
the six defects above. A check built on the recovered depth cannot tell that the depth is
wrong. Only a look at the figure in the place can.

### The scene was too large for an experiment

The harbour has two screens, about 560 painted objects, five clips, eleven lamps and a crowd.
Every fix in one layer moved a defect to another. A method has to be proven on a small scene
before the scene grows.

## What failed in the rendered garrison

### Layout followed a reference image, not a plan

The courtyard grew from an AI image, and changes came one request at a time. Nobody owned
the function of the place. Marl talks about a stable the player cannot recognise, the
building at the bottom is cut off, and wall joints stayed wrong for 20 rounds.

### Checks proved that code runs, not that the game is good

`game.py check` caught script errors and broken quests. It did not catch a slow frame on a
5K screen, rain that looks like snow, or a crow sound with a car in it. This is the same
lesson as in the harbour.

### Automatic audio picking

A script picked one of several generated takes by loudness and timbre. Some picks are bad.
Generated effects also lack the weight of a recorded library.

### Figures

MPFB humans with CMU motion capture are good enough for a demo, not next to a photograph:
high shoulders, large hands, a tunic that reads as a skirt.

### Playtest findings of 2026-11-25

| Finding | Cause | Fix |
|---------|-------|-----|
| 10–15 fps fullscreen on a 5K display | The 3D viewport renders at the window's pixel size | A fixed internal resolution, scaled up |
| Rain looks like snow | Drops are drawn short | A streak as long as the drop's travel in 1/48 s |
| Shadow does not follow the body, and passes through objects | A capsule projected on the floor, with no occluder test | Project the mesh; test against proxy geometry |
| A/B sometimes do nothing in menus | A mouse hover takes the focus away | Give focus back on pad input |
| Walking into a door teleports | An exit triggers on contact | Confirm with A or a click |
| The camera does not follow the player | The frame is exactly the screen | A picture larger than the screen (built for the harbour) |
| Zoom at 2x looks softer | Tiles stream one layer per frame | Preload tiles near the player |
| Hard to find the stable | Layout and texts were written apart | A location brief; check that every place a line names is a hotspot |

## Rules for the next scene

1. **Write a brief first.** One page: what every building is for, the camera, the walk
   routes, the exits, what must be readable. The user approves it. A change is a new revision
   of the brief.
2. **Prove the method on one screen.** Under 50 objects, one or two clips, a few lamps. The
   user plays it. Only a scene that plays without a defect grows.
3. **Keep the walk area and the occluders few and authored.** Open ground decided before
   painting, every thing on the ground an obstacle, nothing hanging over the walk area, a
   short list of things a figure can pass behind. The full list is in the
   [painted-location](.claude/skills/painted-location/SKILL.md) skill.
4. **Look at the game before reporting.** Record a walk through every zone and read the
   frames at full size, at the target screen. A passing check is not a result.
5. **Stop patching after the second fix of the same kind.** When a fix moves the defect, the
   foundation is wrong. Say so and propose another foundation.
6. **The user's ear and eye decide.** Audio takes and character art go to the user on a
   contact sheet. Scripts only reject.
7. **Sound early.** Ambience and music change how a scene is judged. Use recorded libraries
   first (see "Sound sources").
8. **Keep the workspace small.** One raw take per clip, no archive of old versions, recorded
   frames outside Godot's import (`game/shots/.gdignore`). The experiments reached 60 GB.

## Open question: which foundation next

The painted look is worth keeping. The recovered geometry is not good enough. Three ways to
close the gap, none tried yet:

| Way | Idea | Risk |
|-----|------|------|
| Simple painted scene | The painted method with the rules above: authored walk area, few occluders | May still leave outline errors at the occluders |
| Geometry first, in detail | Model every object the figure can touch or pass behind; the painter only restyles surfaces and must not move an outline | gpt-image does not keep outlines exactly; needs a per-object or masked paint step |
| Paint first, geometry by hand | Paint freely, then build proxy boxes and a walk polygon by hand on the finished picture | Hand work per scene; sloped and round things need more than boxes |

## Sound sources

| Source | Licence | Notes |
|--------|---------|-------|
| [Sonniss GDC Game Audio Bundle](https://sonniss.com/gameaudiogdc) | Royalty-free, commercial use, no attribution (confirm on the bundle's licence page) | Professional recordings. The best free source for weather, footsteps, birds, doors and fire. |
| [Freesound](https://freesound.org) | Per sound: CC0, CC-BY or CC-BY-NC | Filter by CC0 or CC-BY, never NC. Keep a credits file. |
| [Pixabay sound effects](https://pixabay.com/sound-effects/) | Commercial use, no attribution | Variable quality. |
| [Kenney audio](https://kenney.nl/assets/category:Audio) | CC0 | UI clicks and simple game sounds. |
| BBC Sound Effects | Non-commercial only | Do not use in a game that is sold. |

Ambiences, footsteps, weather, fire, animals and doors come from a library. Stable Audio fills
gaps. Automatic filters only reject takes: energy below 80 Hz on a bird call, broadband noise,
clipping.

## Working with agents

- **Parallel agents in private worktrees, each owning named files, work.** Conflicts happen in
  hub files: `main.gd`, `project.godot`, `scene_data.gd`, `game.py`, the Ink entry file.
- **Fresh agents with a good brief work.** The skills carry the context. Continue an agent
  only for follow-ups on its own diff.
- **Opus for open work** (layout, look, shaders, systems), a cheaper model for renames and
  data entry. The default subagent model is the cheaper one: name the model.
- **Sequence work that shares a contract.** Contract first, then both sides.
- **The coordinator should not judge its own build.** A separate reviewer with a fixed
  checklist finds what three build rounds miss.
- **One GPU queue.** Preview tiers answer most questions; long renders run overnight.

## A code base that follows art direction

1. **Direction lives in data, never in code.** `scripts/harbour_assemble.py` breaks this: it
   holds the harbour's paths, lamps and texts. So do `terrain.py`, `game_walk.py` and
   `orbit_audio.py` for the courtyard.
2. **One contract file per seam**, with a validator in `game.py check`.
3. **Every location-specific branch in shared code is a bug.**
4. **A brief per revision** is the source of truth, not the conversation.
