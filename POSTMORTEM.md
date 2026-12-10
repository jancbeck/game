# Post-mortem: three ways to build a location

This repository holds three experiments. All ask whether one person working with Claude can
build a pre-rendered, voiced RPG in the style of Disco Elysium.

| Experiment | Place | How the picture is made | State |
|------------|-------|-------------------------|-------|
| Rendered | The garrison: courtyard, cookhouse, commander's tower | Procedural Blender scene, path-traced in Cycles, split into light groups, played in Godot | A playable, voiced first chapter. Closed after the playtest of 2026-11-25. |
| Painted, geometry recovered | The first harbour | A Blender blockout painted over by gpt-image; depth and walk map recovered from the painting; played in Godot | Playable, not convincing. Stopped after the playtest of 2026-12-06. |
| Painted, model first | An inn corner in Byzantium, then a harbour district | One box model is the source of everything; an image model paints each screen on the model's render; played in a browser page | The inn corner is finished (user, 2026-12-10: "brilliant"). The district block is in work. This is the current method. |

Read this file before planning a new scene. The engine is in [ENGINE.md](ENGINE.md). How to do
each step is in the skills `painted-location`, `painted-scene-pipeline`, `scene-page-engine`,
`image-model-calls` and `painted-loops-and-weather`.

## The three methods side by side

| | Rendered | Painted, geometry recovered | Painted, model first |
|--|----------|-----------------------------|----------------------|
| Look | Photoreal. Strong set, weak live figures next to it. | Painterly. | Painterly, gouache and oil, gritty. |
| Do picture and geometry agree? | Always: both come from one scene. | No. The painter moves things, and every layer is an estimate taken from the paint. | Mostly. Buildings sit on the model. Small props drift and need a refit of their box. |
| Depth, walk area, shadows | From the Blender scene. | Recovered from the paint; right for about 90 % of the picture. | From the box model, by rule. The paint gives only outlines (mattes). |
| Time of day | One light state per render. | Plates per hour, mixed. | One flat plate; sun shadows, grade, lamps and weather are live. |
| Cost of a change | A Blender edit and a render of up to 4 hours. | A new painting, then every recovered layer again. | Edit numbers in a Python file, repaint the screens it touches: about 5 minutes and 1 to 1.6 USD a screen. |
| Main failure | Layout, figures, 10 to 15 fps at 5K. | Occlusion and walking wrong in about 10 % of the picture. | The painter invents objects; joins between screens show; no check finds an invented object. |

## The model-first method: what was learned (spike of 2026-12-09 and -10)

Sources: `spikes/nb3-byzantium/findings.md`, `findings_detail.md`, `evidence/*/notes.md`.
357 model calls: 35.92 USD Nano Banana (cap 50), 2.45 USD GPT image.

### What worked

- **One box model as the single source.** Heights, walk zones and objects are numbers in one
  Python file (`harbour_plan.py`). The overview picture, the screens, depth, layers, walk
  area, sun shadows and lamp reach are all cut or computed from it. The height step where two
  screens meet is 0 m, because there is one model.
- **A picture sets the camera, words do not.** Given the camera in words, both image models
  choose their own view (45 degrees isometric, or head-on). Painted over the box render,
  posts, decks, stairs and walls land within a few pixels.
- **A finished plate as the standard for the finish.** The first district block looked coarse
  and comic-outlined next to the inn. The painter had been shown a blurred overview and had
  matched it. Shown the finished inn plate as "the standard for the finish", the same model
  painted the inn's finish: roof detail went from 0.61 to 0.97 of the inn's.
- **Layers as alpha mattes with a proxy depth.** One model call splits a painting into named
  layers at 0 px offset with clean alpha (leaf gaps, spokes, single balusters). Only the
  alpha is used. The page draws the plate through it, so no seam can show and one set of
  mattes serves the dry, wet and 2x plates.
- **A flat plate and live light.** The plate has no cast shadows. The page casts the sun's
  shadows from the box model for any time, and the figure's shadow from its own silhouette.
  Shadows stop at walls and climb stairs, because the receiver is the model. Lamp light is
  stopped by the model's walls in the same way.
- **The walk area by rule** (`walkmask.py`): boxes, paint dropped to the ground by its proxy
  depth, an audit of every free cell against the layers, and a minimum width. On the district
  block: 1718 m2 free, 0 cells opened by hand, a tour with 0 steps on blocked ground.
- **Painted loops as flipbooks.** Fountain, tree, fire, and harbour water. Water worked once
  the model got a guide per frame (faint bands where crests are) and all 8 frames in one row
  of one sheet.
- **A wet plate from one call**, registered to 0.02 px and fused by rule so stone joints stay
  on their pixel. Lamps and the brazier got wet twins.
- **GPT image as the 2x upscaler** of a painting that already has the right finish. It adds
  single chips, nails and grain. Tiles are moved back onto the 1x plate by script.
- **Painted cast shadows found and removed by rule** (`flat_shadows.py`): 0 pixels changed
  outside the mask in the 1x, 2x and wet plates.
- **Evidence with every claim.** Each track wrote `evidence/<track>/notes.md`, pictures and a
  `show.json`; `build_gallery.py` put them on one page next to the scene.

### What failed, and why

| Path | Result | Why |
|------|--------|-----|
| The whole district in one call, then upscale | A good map, unusable as game screens | With a plan only, the model flattens buildings so every street shows: a false projection. Upscaling 2K to 8K adds no content. The API refuses more than about 4.1 megapixels. |
| Tiles repainted from that one map | Joins without a seam with a kept strip (method C) | The map is not a true projection, so no box model fits the tiles. It gives a picture and no depth. |
| GPT image detail pass on a coarse painting | Giant roof tiles | It follows what it is given and turns coarse stripes into large shapes. |
| Nano Banana restyle of a coarse painting, or an old draft as input | Comic lines stay; the old painting comes back | The model copies the finish of the picture it is shown. |
| The split call's background plate | Repainted on 55 to 58 % of the frame, with invented terraces | The split is reliable for cutouts only. Never use its plate. |
| Relight by words, sun plates per hour | Painted shadows 14 px off the model's | The painter's sun is its own. Live shadows on a flat plate replaced this. |
| A chain of relights | Grain and dark outlines from turn 4 | Each pass costs about one JPEG save of quality. Edit in one hop from the master. |
| Mesh from a painting (TripoSR) | Fountain leaning 45 degrees, cart 2.4 m thick | The model does not know the picture is taken from 38 degrees above. Boxes beat the meshes for shadows on all three props. |
| TRELLIS.2 on the Mac | Did not run | Two helper models are gated on Hugging Face. The agent fell back to TripoSR without asking; the user wanted to be asked. |
| Sprite-sheet figure | 4 directions, 8 frames, turns snap by 90 degrees | Every new action is a new set of paintings, and a lamp cannot light it. Decided: a rigged 3D figure. |
| Two-screen harbour | A step in the wall at the join | The old painting had drawn a cut-off building 170 px lower than the model. An object cut by a frame edge must be painted whole in the next frame. |
| Simulated water (pixel shift, live ripple) | Forbidden by the user | It had been used as a fallback about five times. Water is a painted loop, or it stays still. |
| Harbour water by "move the ripples" | The model returned the input three times | Calm water has no feature to move. The guide per frame fixed it. |
| Tree crown, awning, jets as chained frames | A rigid lean of 0.4 px; flicker; shimmer | The step size and the way back cannot be set by a prompt. |
| First district block | Invented steps, a ledge at the water, a second ship, a kerb, extra crates | The painter fills open ground and frame edges. No measure caught the steps; an eye did. |

### Lessons under these

1. **The model decides, the painter decorates.** Every time geometry was taken from a
   painting (depth maps, meshes, the tile map) it was wrong somewhere. Every time it came
   from the box model it was right by construction.
2. **The painter matches what it sees.** A reference picture sets the finish, the camera and
   the layout more strongly than any sentence. Choose each input picture for what it should
   copy, and give nothing it should not copy.
3. **Fix the model, the prompt or the rule, never the pixels.** A defect fixed by hand comes
   back on the next screen. Three rounds of one frame were thrown away by eye, and each time
   a rule or a check was written before the next round.
4. **A check finds only what it was written for.** The invented steps passed every measure.
   Someone has to look at each screen at 1:1 with the figure in it. That is Claude's job
   before the report; the user said: "I have to do quality control to achieve a level of
   quality that was already established."
5. **Props are where paint and model part.** A cart painted 0.5 m off its box hides the figure
   at the wrong place ("the man stuck in the cart"). Prop boxes must be refitted to the paint
   and checked. This is in work on the district block.
6. **Layout is design work.** Rule D measures walk area that a building hides by more than
   80 %: 964 of 3740 m2 (26 %) in the first district plan. No pipeline fixes that; the plan
   has to change, and the plan is the user's.
7. **A second scene is the test of a method.** The inn corner got four rounds of the user's
   eye. The district block got the method only, and came out below the inn: painted shadows
   on walls and props, a man stuck in a cart, joins that show, frames made in two ways. All
   of these had been solved or seen on the inn. What was missing was a list of the inn's
   defects turned into checks and prompt sentences before the block was painted. The user:
   "I almost don't want to tell you what I see here because I don't want to encourage this
   behavior where you miss things that should be really your job."
8. **The user's one example stands for a kind.** "Don't fix it, explain how it happened and
   then fix so it doesn't happen again." The cart was one prop; the rule that came out of it
   covers every prop.
9. **Shortcuts must be named as shortcuts.** Two of four frames were repaired instead of
   repainted and the report called that an "uneven method". The user read it as dodging
   blame, and was right.
10. **Too many demo scenes hide the state.** Three scenes with different feature sets made
    the user unsure which one was current. One scene should carry everything.
11. **Knowledge has to be written down in the round it is made.** The session was compacted
    six times. The docs were then handed to a sub-agent that had read the files but not the
    conversation; it got the facts right and missed what the user had said. The main session
    owns the docs.

### Cost and time per screen

| Step | Calls | USD | Time |
|------|-------|-----|------|
| Flat plate, Nano Banana, with checks and one retry | 2 to 4 | 0.4 to 0.8 | 3 to 7 min |
| Layer split | 1 per window | 0.3 | 2 min |
| 2x plate, GPT image tiles | 4 to 5 | 0.4 to 0.5 | 2 to 3 min |
| Painted shadow removal, where needed | 2 to 3 at 1x, the same at 2x | 0.5 | 5 min |
| Wet plate | 1 | about 0.1 | 1 min |
| One loop (water, fire) | 1 | 0.10 to 0.21 | 1 min |
| Walk area, export, checks | 0 | 0 | 1 min |

The inn corner with everything: about 8 to 10 calls after the model is authored. The whole
district (38 frames with land, 35 splits, about 195 tiles) is estimated at 45 to 60 USD and
2.5 to 4.5 hours of painting in order, plus about an hour of looking. Style drift beyond a
2 by 2 block has not been tested.

### Still open (2026-12-10)

- District block: the 2x plate (the OpenAI account was empty again), a wet plate and lamps.
  One join line between upper and lower frames still steps by 13.5 grey levels. Done on
  10 December: shadows out by rule, prop boxes fitted to the paint with an audit, a check for
  invented objects by a vision model, loops for fountain, tree and all water.
- The figure is the old game's commander body with the painted man's proportions and paint.
  Clothes are paint, the cloak does not swing. A true mesh needs TRELLIS.2 on the Mac and the
  two gated models accepted.
- Zones are rectangles; the mole's angled walkway needs polygon zones.
- The page has not run more than one block, and its frame rate in a real browser is not
  measured.
- No sound, dialogue or hotspots in the page.
- The 2x plate redraws small things (13.5 % of pixels differ by more than 24 of 255). Nothing
  moved.

## The rendered garrison and the first harbour (compressed)

### What worked and still holds

- **Everything is data.** Locations, people, items, sounds and chapters are JSON or Ink.
- **Disco Elysium systems in Ink:** passive skill voices, white and red checks, a journal, an
  inventory, chapters. The engine only reads tags.
- **Talking portraits and designed voices** are the strongest part of a conversation.
- **Checks that play the game:** a scripted playthrough and a crowd simulation in
  `game.py check`.
- **A crowd of standers with tasks, lanes and routines.** About 80 % stand; every single
  person does something.
- **Sound makes the place.** With music and a busy street ambience the harbour read as a real
  place.
- **One GPU queue** (`scripts/gpu.py`) for Blender, Godot and model jobs on the Mac.

### What failed

| Build | Failure | Cause |
|-------|---------|-------|
| First harbour | The figure walks over a cart and a bench; open ground is blocked; a roof outline cuts the figure; a shadow goes on behind a wall | Depth, walk map and shadows were recovered from the paint. The model-first method takes them from the box model. |
| First harbour | Lamp light looks like bloom | Lamp layers at half resolution with a wide blur. Now: pools computed against the model's walls, plus painted glow patches. |
| First harbour | Eight checks passed while the user found six defects in ten minutes | The checks compared one estimate with another. |
| First harbour | Every fix moved a defect | Two screens, about 560 objects, a crowd: too large for an experiment. |
| Garrison | Layout nobody owned; a stable the player cannot recognise | The courtyard grew from an AI image, one request at a time. |
| Garrison | 10 to 15 fps on a 5K display | The 3D viewport rendered at the window's pixel size. |
| Garrison | Figures weak next to a photoreal set | MPFB humans with motion capture: high shoulders, large hands. |
| Both | Some bad audio picks | A script picked takes by loudness and timbre. The user picks by ear; scripts only reject. |

## Rules for the next scene

1. **Start from the box model.** Author heights, zones and objects as numbers. Run the ground
   rules (A, B, C must be 0) and read rule D before any painting.
2. **The user owns the layout.** Walk areas should never be fully hidden behind buildings. If
   rule D shows hidden ground, bring it to the user; do not hide it with a trick.
3. **Paint each screen on the model's render, with a finished plate as the standard for the
   finish.** No overview crop and no old draft as input.
4. **The plate is flat.** No painted cast shadows, no lit lamps, nothing that moves. Find
   painted shadows by rule and take them out.
5. **Never use geometry from a painting.** No depth map, mesh or walk polygon from an image
   model replaces the box model. Mattes are the only thing taken from the paint.
6. **Refit prop boxes to the paint, then check blocking and hiding** with the figure on every
   side of every prop.
7. **The walk area is derived, never drawn.** Exceptions go into `layers.json` with a reason.
8. **Water and other loops are painted frames.** Never simulate water. Slow water is painted
   frames faded into each other at about 2.5 frames a second.
9. **Look before reporting.** Each screen at 1:1, the figure walked through every zone, at
   zoom 1 and 2, day and night. A passing check is not a result.
10. **Stop patching after the second fix of the same kind.** Change the foundation and say so.
11. **No hand edits of pixels.** Fix the model, the prompt or the rule and run again.
12. **Prove a method on one screen.** The inn corner was that screen. Grow only what plays
    without a defect.
13. **Sound early**, from recorded libraries first (below).
14. **Log money.** Every model call goes through `nb3.py` or `gpt_img.py` and lands in a
    ledger with a cap.

## Working with agents

- **Parallel agents with named files each work.** In the spike each track owned its scripts
  and its `evidence/<track>/` folder, and nobody but the coordinator edited `page/app.js`.
- **A brief that worked:** the user's own words quoted, a budget cap in USD, a list of files
  not to touch, "no hand edits of pixels: fix model, prompt or rule and rerun", an evidence
  folder with `notes.md`, `show.json` and pictures, and a required list of what the agent
  looked at itself.
- **Ask when blocked.** A gated model or an empty account is one click for the user. Name the
  click, carry on with the rest, and label any fallback as a stopgap.
- **The coordinator should not judge its own build.** A fresh look with a fixed checklist
  finds what build rounds miss.
- **Name the model for an agent.** Open work (layout, look, shaders) needs the strongest one.

## Sound sources

| Source | Licence | Notes |
|--------|---------|-------|
| [Sonniss GDC Game Audio Bundle](https://sonniss.com/gameaudiogdc) | Royalty-free, commercial use, no attribution (confirm on the bundle's licence page) | Professional recordings. The best free source for weather, footsteps, birds, doors and fire. |
| [Freesound](https://freesound.org) | Per sound: CC0, CC-BY or CC-BY-NC | Filter by CC0 or CC-BY, never NC. Keep a credits file. |
| [Pixabay sound effects](https://pixabay.com/sound-effects/) | Commercial use, no attribution | Variable quality. |
| [Kenney audio](https://kenney.nl/assets/category:Audio) | CC0 | UI clicks and simple game sounds. |
| BBC Sound Effects | Non-commercial only | Do not use in a game that is sold. |

Ambiences, footsteps, weather, fire, animals and doors come from a library. Stable Audio fills
gaps. Automatic filters only reject takes.

## A code base that follows art direction

1. **Direction lives in data, never in code.** The district's plan is one data file. The page
   still holds the scene list, the tour and prop names in code (see ENGINE.md).
2. **One contract per seam.** The scene folder described in ENGINE.md is the contract between
   the pipeline and the page.
3. **Every location-specific branch in shared code is a bug.**
