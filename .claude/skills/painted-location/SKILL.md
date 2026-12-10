---
name: painted-location
description: The current way to build a game location - one box model as the single source, each screen painted by an image model on the model's render, a flat plate with live light, layers as alpha mattes, a derived walk area, played in the browser page. Holds the method in one view, the rules, what the user has decided, what is still open, and what is kept from the older harbour test. Use it before planning or building any location or screen, before changing a layout, when a figure is hidden or blocked wrongly, and whenever the user talks about the inn corner, the harbour district, plates, screens or "the method".
---

# Painted locations: the model-first method

A location is a box model first. An image model paints each screen on a render of that model.
The browser page (`spikes/nb3-byzantium/page/`) plays the painting and takes everything that
is geometry from the model. The user called the inn corner made this way "finished" and
"brilliant" on 2026-12-10, and said the method has reached "escape velocity": from here it is
optimising and spending money.

Read next, by task:

| Task | Skill |
|------|-------|
| Build or repaint a screen: commands, prompts, checks, costs | `painted-scene-pipeline` |
| Call an image model, pick the model, budgets | `image-model-calls` |
| Loops, lamps, wet plate, water, weather | `painted-loops-and-weather` |
| Run, test, screenshot, publish or extend the page | `scene-page-engine` |
| Run a round with sub-agents | `agent-workflow` |

History and reasons: [POSTMORTEM.md](../../../POSTMORTEM.md). Data contract:
[ENGINE.md](../../../ENGINE.md).

## The method in one view

```mermaid
flowchart TD
    P["Plan as data<br/>harbour_plan.py: land, zones, houses, props"] --> M["Box model<br/>district.py model"]
    M -->|ground rules A B C D| M
    M --> R["Box render, ids, depth per screen"]
    R -->|Nano Banana + a finished plate as finish standard| F["Flat plate 1x"]
    F -->|checks, one retry that names the faults| F
    F -->|split call| L["Layer mattes (alpha only)"]
    M --> L
    F -->|flat_shadows.py| F
    F -->|GPT image tiles| H["Plate 2x"]
    F -->|one call each| X["Wet plate, loops, lamps"]
    L --> W["walkmask.py: walk.json"]
    M --> W
    F --> S["Scene folder"]
    H --> S
    L --> S
    W --> S
    X --> S
    S --> G["page/app.js"]
```

What comes from where:

| Thing | Source | Never from |
|-------|--------|------------|
| Camera, scale, heights, depth | The box model | Words in a prompt, a depth map from an image model |
| Colour and detail | The painting | The box render (it must not show through) |
| Outline of an object | The painting's matte | The box outline, except as a fallback |
| Distance of an object | The box model (proxy depth per layer) | The painting |
| Walk area | `walkmask.py` from model, mattes and rules | A drawing by hand |
| Sun shadows, lamp reach | Live, from the model's faces | Paint |
| Wet ground, loops, flames, glow | Painted patches on the plate | Simulation or pixel shifts |

## Rules

Each rule has its reason. The first six caused the most rework when they were broken.

1. **One box model is the single source.** Screens, overview, depth, layers and walk area are
   cut from it, so two screens can never disagree in height.
2. **Paint with a finished plate as the standard for the finish.** The painter copies the
   finish of what it sees. A blurred overview gave coarse comic paint; an old draft made it
   return the old painting. The standard is `page/img/plate_flat.jpg` (the inn).
3. **The plate is flat.** No painted cast shadows, no lit lamps, nothing that moves. The page
   adds them, and a painted shadow would lie under a live one at the wrong angle.
   `flat_shadows.py` finds and removes painted shadows by rule.
4. **No geometry from a painting.** Depth maps, meshes and walk polygons from image models
   were all tested and all wrong somewhere. Mattes are the only thing taken from paint.
5. **Refit prop boxes to the paint and check them.** A prop painted off its box breaks hiding
   and blocking (the "man stuck in the cart" case). `block_props.py refit` and `audit`.
6. **No hand edits of pixels.** Fix the model, the prompt or the rule and run again, so the
   next screen gets the fix too.
7. **The walk area is derived.** Exceptions go into `layers.json` (`walk_open`, `gates_open`)
   with a `why`.
8. **Walk areas should never be fully hidden behind buildings.** Rule D measures it. The plan
   is the user's design work: report hidden ground, do not change the layout alone.
9. **An object cut by a frame edge is painted whole in the later frame.** Two frames that each
   paint half of a ship give two ships.
10. **Never simulate water.** Water is a painted flipbook loop, or it stays still. The user
    forbids live ripples and pixel shifts.
11. **Look at every screen yourself, with the figure in it,** at 1:1, zoom 1 and 2, day and
    night. Checks pass on pictures with invented steps. Quality control is Claude's job.
12. **A second fix of the same kind that only moves the defect means the foundation is wrong.**
    Stop and propose another one.

## What the user has decided

Taken from the user's own messages of 9 and 10 December 2026. Where a point is a quote, it is
in quotation marks. Open points are marked as open; do not treat them as decided.

**The goal of the work**

- This is a method being built, and the page is "the engine of building the actual game". The
  user: "I'm not doing a QA check with you right now. I don't want you to manually patch
  something and say, oh yeah, look, I fixed it now... figure out what went wrong and how we
  can systematically avoid this in the future."
- The target is the whole harbour district, made by rule: "you should be confident that you
  don't have to check every one because the process is repeatable and reliable."
- Next step agreed on 10 December: "just one scene, everything pulled together" (the district
  block with all the inn's features), "and then once we are confident with it then we try it
  on a new scene to validate it", from zero, with no hand edits.
- Not needed in the page now: hotspots, portraits, dialogue ("a QED, we already know we can do
  that"), a Godot port, frame-rate work ("don't worry about the frame rate").

**Setting and layout**

- Constantinople, 542, a small harbour district. The plan is
  `spikes/nb3-byzantium/harbor-district-layout.md`, with the user's changes of 10 December at
  the top of `harbour_plan.py`: bakery and bread hall near the chapel in place of the
  coppersmiths; an aqueduct along the north edge with the north gate between its legs; a
  steep cliff with trees in the north-west, with the housing nestled into it and no way from
  the west gate to the north gate; a breakwater with a real wall out to the lighthouse; a
  bigger square that reaches into the water, with one long stone pier and wooden jetties off
  it; the post office as its own house next to the inn.
- "Walk areas should never be covered by a building." Cut off a little or squeezed through an
  alley is fine; fully hidden is not. The fix is in the layout (more open space), not in a
  steeper camera, which the user does not want.
- Wishes the user called game design, not yet in the plan: more nature and soft grass around
  the chapel; the road steeper towards the top left.
- How the user wants to design a district: talk back and forth on the box model until the
  layout is right, with the whole district painted over the box render as the picture to
  judge ("Holy shit, that looks amazing. This is exactly what I need."). That overview is a
  design picture. It is never a source for game screens.
- A box model that is all boxes gives a boxy district. Draw the plan more organically or say
  so in the prompt.

**Look**

- Hand-painted gouache and oil, gritty and lived-in, no drawn outlines, muted colours.
- The first district and single screens were "just too clean". Dirt, wear and clutter belong
  in the prompt.
- The inn plate is the bar. The user on the first district block: "Nano Banana thought that
  you wanted it to be so ugly and low resolution."
- Nano Banana is the art director; GPT image is the 2x upscaler ("easily wins on the
  upscaling job"). GPT image "needs a lot of prompt control"; by default it draws its own
  camera and unreal geometry.

**Walking and hiding**

- The player "only must be able to walk broadly through the city", not squeeze through gaps:
  not between the gallery posts, not between the awning posts, not between a cart's shafts,
  not close enough to the fountain that "a couple of pixels overlap". Wide margins are right.
- An exception opened by hand to reach a door is fine, with its reason in `layers.json`.
- Zones cross anywhere on a shared edge. Walking through a marked gate point on an open
  square "looks awkward".

**Light, shadow, time**

- One flat plate for every hour, with grade and shadows live. This was the user's idea.
- The figure's shadow is faint and soft: softer and paler with distance, never darker than a
  building's shadow, no hard cut where it meets one (the darker of the two is drawn). The
  figure gets darker inside a building's shadow; the user loved that.
- Day cycle: "steps". The sun jumps and the shadows dissolve, "like a fade transition in a
  movie". A crawling shadow "feels more hurried". Idea the user likes, not built: 12 Roman
  hours of daylight, maybe more steps. Game time will not be real time; when time passes
  (in dialogue, indoors, as an occasional time lapse) is an open game-design question.
- Night is "pitch black". No street lighting in 542. Most of the game plays by day. Night is
  the hand lamp's bubble of light, 3 to 4 m, "almost like a survival horror game". Lamp light
  must stop at corners. The hand lamp must not go out before the sky is as bright as its
  light. Rain splashes show only where there is light.
- Lamps are painted on and off patches that fade over 2 to 3 seconds.
- Weather: clear, shower (rain with sun), overcast, rain; the ground dries slowly. The game's
  opening wants clear, then rain, then overcast.

**Camera**

- The view follows the figure; vignette on. Zoom steps ease smoothly. On talking to someone
  or using a thing the camera goes to zoom 1.5 or 2, so zoom 2 must be "retina quality" from
  a real 2x plate. "Whole place" zoom "looks awesome".

**Moving things**

- Loops are painted flipbooks ("so much better than what we had before with the video").
  Water is never simulated. Old-harbour water: "half the speed and double the frame rate",
  solved by fading frames at 2.5 a second.
- The figure is a rigged 3D figure, "100 %", even while it looks rough. Its low resolution
  is "not something that should concern us" yet. A convincing figure matters later.

## State of the scenes (2026-12-10)

| Scene | Where | State |
|-------|-------|-------|
| Inn corner | `page/` (root) | Finished: flat plate 1x and 2x, wet plate, 9 layers, loops, lamp, brazier, walk area. Left in: the tree's and the fountain's painted shadow, brace shadows under the gallery. |
| District block (2 by 2 screens) | `page/scenes/district/` | Repainted by one method on 10 December: flat 1x plate, 21 layers cut from the paint, prop boxes refitted, inn stair and gallery walkable, fountain, tree and water loops. Missing: 2x plate (OpenAI credit), wet plate, lamps. Notes: `evidence/block/notes.md`. |
| Old harbour, two screens | `page/scenes/wide/` | Retired. Kept for its water loop. |
| Whole district | `harbour_plan.py` | Model only: 48 frames, 38 with land. Estimate 45 to 60 USD with 2x. |

## What still holds from the first harbour (Godot, 2026-12-06)

The first painted harbour recovered depth and walk map from the painting and failed in play.
Its pipeline is not used any more. These parts are still good:

- Nothing that moves and no artificial light is painted into a plate.
- The box render's own shapes never reach the picture.
- Never move, warp or displace painted pixels to fake motion.
- Upscale by tiles that are joined along seams, never blended: `scripts/upscale_painting.py`
  is still the 2x upscaler (called through `hires_gpt.py` and `district_look.py up`).
- A crowd of standers with tasks, lanes and routines (`game/scripts/crowd.gd`). Not in the
  page yet.
- Figures in the painting's style: contour, three tones, brush texture
  (`game/shaders/figure.gdshader`). Not in the page yet.
- A QA pass in which a fresh reviewer judges photographed probes
  (`scripts/painted_qa.py`). The idea fits the page too; not ported.

The files in `references/` describe that older pipeline (`pictures.md`, `depth-and-walk.md`,
`motion.md`). Read them only when working on `game/locations/harbour`.
