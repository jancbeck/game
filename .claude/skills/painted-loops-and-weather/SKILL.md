---
name: painted-loops-and-weather
description: Everything painted that changes on a flat plate - flipbook loops (fountain, tree, fire, harbour water), lamps and braziers as body, flame and glow patches, the wet plate with puddles and wet lamp reflections, rain rings, and how day, weather and night use them in the page. Holds the standing rule that water is never simulated. Use it when something in a scene should move, burn, shine, get wet or reflect, when a loop flickers, jumps or does not move, when adding a lamp or a puddle, when carrying loops to a 2x plate, and whenever water comes up.
---

# Painted loops, lamps and weather

A scene has one flat plate. Everything that moves, shines or gets wet is a painted patch laid
on it, listed in `anim/anim.json`. The page shows patches; it never moves pixels. Scripts are
in `spikes/nb3-byzantium/`: `light.py`, `wet.py`, `water.py`, `flip_*.py`. They were written
on the inn corner, with its paths and crops at the top of each file. For another scene, set
those constants.

## Standing rule: never simulate water

The user, 2026-12-10: "Do never ever in your life simulate water with live ripple." A live
ripple (shifting plate pixels by sines, a shader wobble, optical flow) had been used as a
fallback about five times, and each time it was rejected. The ripple code in the page is
deleted.

- Water is a flipbook of painted frames.
- Slow water is painted frames faded into each other at about 2.5 frames a second
  (`"fps": 2.5, "fade": true` in the entry).
- When a painted loop fails, try another way to paint it (smaller crop, a guide, one sheet).
  If none works, show still water and say that the loop failed. Do not put a procedural
  effect in its place.

The same holds for every painted thing: no warping or displacing of painted pixels to fake
motion.

## The three kinds of patch

| `blend` | Drawn | Use | File type |
|---------|-------|-----|-----------|
| `normal` | Before the shadows and the grade, so it is lit like the plate | Loops of things in the picture, a lamp's unlit body, a puddle, wet twins | JPG frames and one `mask.png` |
| `emissive` | After the grade, at full brightness | A flame, a lit pane | PNG frames with their own alpha |
| `add` | After the grade, added | Painted glow on the ground and walls, reflections in a puddle | JPG, black where there is no light |

An `emissive` entry with a `group` also becomes a lamp in the page: it lights the ground
(stopped by the model's walls) and the figure casts a shadow away from it. Entry keys are
listed in [ENGINE.md](../../../ENGINE.md), "`anim/anim.json`".

## Loops: what works for which subject

| Subject | Method | Result |
|---------|--------|--------|
| Fire, glitter, anything that may flicker in place | The lit crop tiled 4 x 2 as input, one call (`prompts/lite_brazier_sheet.txt`) | 8 frames at 0 px shift. Unordered motion, which is right for fire. 0.21 USD with the glow. |
| Fountain basin | Chain: "paint the next frame", 9 turns, then a water-only paste and a cross-fade to close the loop (`flip_loop.py`) | 6 frames at 8 frames a second. Rings travel 2 to 3 px a frame. The jets only shimmer. 0.6 to 0.9 USD; two or three chains to pick one. |
| Open calm water | A guide per frame, all frames in one 8 x 1 sheet (`water.py`) | 8 frames, even steps, loop closes (2.9 of 255 last to first). 0.10 USD, one call. |
| Tree crown | Chain, then a ping-pong loop in post | A rigid lean of 1 to 2 px. Hardly a sway. Open. |
| Awning, banner, jets | Chain | Failed: flicker, no travelling fold. A video model is the better tool. |

### Open water, the recipe that worked

```bash
python3 water.py prep                  # strip, and a mask from the scene's water plane minus the mattes
python3 water.py guided water_g5 8 1   # one call
python3 water.py build water_g5 8 1    # frames into page/scenes/<scene>/anim/water
```

Calm water has no feature the model can be told to move: asked to "move the ripples", it
returned the input five times. The fix is the same idea as a mannequin for a walk frame.

1. A script blurs the water flat and lays faint pale and dark bands on it: where crests and
   hollows are in this frame. The bands are four wave trains. Over the loop each moves on by
   exactly one of its own wavelengths, so the frame after the last is the first.
2. All 8 cells go to the model as one sheet, in one row. With two rows the second row got
   other brushwork and the loop jumped there.
3. The look is given as a small mirrored patch of the plate's own water. Given the same
   picture, the model pasted it into every cell and nothing moved.
4. The guide is faint and has calm patches. With strong bands the water turned choppy, with
   a fish-scale pattern.
5. Outside the mask the frames are the plate's own pixels.

Limits: the frames were painted at 0.65 of plate size, so the water is soft at zoom 2. A strip
wider than about 700 px needs a second sheet with the same guide. Some fine strokes stay in
place while the bands pass.

### Rules for every loop

- A loop that belongs to a layer has its mask cut by that layer's matte, grown 3 px. Without
  this the ground under the tree flickered.
- Each frame is shifted by the low-passed colour difference to the plate, so the patch has no
  seam.
- The first edit redesigns the subject, so the plate's own picture cannot be a loop frame.
- The model does not close a loop by itself, and it follows "more than before" but not "back
  to where it was". Close loops in post (cross-fade) or by construction (the guide).
- Measure: change from frame to frame, change last to first, and shift of the still parts
  (must be 0 px). Change should grow with the distance in frames; if it does not, the loop
  is flicker.
- Numbers do not show how a loop plays. Agents here could not watch a loop play. Say so in
  the report and give the user the loop to judge.

## Lamps and fire (`light.py`)

One method for every light, no hand work:

1. **Body.** Masked edit of a 640 x 512 daylight crop, sent at 2x: paint the unlit object.
2. **Off.** That crop times the fixed dusk rule (0.35, 0.42, 0.62).
3. **On.** One edit of "off": "light it, change nothing else". No mask.
4. **Glow** (`add`) = max(0, on - off), gated by a blurred threshold of 7 to 20 of 255. The
   difference is taken in sRGB numbers, so the page's plain addition gives back the painted
   "on" at dusk.
5. **Flame** (`emissive`) = the flame-bright, warm pixels of "on" inside the object's box.
6. **Loop.** "On" tiled 4 x 2 as input, one call, each cell differenced against "off".

Cost: lantern 0.12 USD, brazier with puddle and loop 0.21 USD. Registration 0.00 to 0.04 px.

- A prop painted in this way has no box in the model. Give its body entry a `solid_box`
  `[x0, x1, y0, y1, z]` so the page blocks walking there and places the lamp.
- Lamp reach in the page: brazier 8 m, lantern 5.5 m, hand lamp 4.2 m. Override with
  `light: {pos, r, power, col}` in the flame's entry.
- Night lamps painted into a plate by a relight do not flicker and no layer knows them. Keep
  lamps as patches.
- The art rule from `AGENTS.md` still holds: a flame burns only where someone is on duty or
  working.

## Wet ground (`wet.py`)

```bash
python3 wet.py plate wet_plate2   # 1 call: the dry plate with lamp and brazier baked in -> wet paint
python3 wet.py fuse               # page/img/plate_wet.jpg, page/layers/puddles.png
python3 wet.py lights             # 2 calls: lantern and brazier reflections on the wet crop
python3 wet.py build              # wet patches and entries with "wet": true
python3 wet.py rings              # 1 call: rain rings in one puddle, 3 x 2 sheet
python3 wet.py comp               # evidence pictures
```

- Ask for "many clear puddles" and "no new shadows". The first take had few, pale puddles.
- The fuse rule: outside puddles the wet plate is the dry plate times a smooth gain, so every
  stone joint stays on its pixel. Inside puddles the model's paint is taken through a soft
  matte. Walls and props cannot hold a puddle; the matte is cut to ground with the model.
- Registration of the wet paint: 0.02 px median, 0.08 px largest. Wet over dry brightness:
  0.82 on ground, 0.85 on buildings.
- Wet lamp light: light the wet dusk crop the dry way first, then ask the model to "let the
  wet ground answer the light". The patch is max(0, result - wet dusk crop).
- Contract in the page, with wetness w from 0 to 1: plate = dry (1 - w) + wet w; `normal`
  entries with `wet` are drawn over their dry twin with alpha w; an `add` entry with a wet
  twin is drawn times (1 - w) and the twin times w; `rain_only` entries only while rain falls.
- Known faults on the inn corner: the puddle matte misses grey, shallow puddles (about four
  fifths are in); a reflection of the cart wheel is painted into one puddle; rain rings
  exist in one puddle only.
- At 2x the page builds the wet plate itself: 2x plate + enlarged (wet - dry). Do not upscale
  the wet plate, or the fade from dry to wet shows two sets of detail.

## Day, weather and night in the page

| Control | Values | What happens |
|---------|--------|--------------|
| time of day | 0 to 24 | A colour grade over the day. The sun stands from 6:00 to 20:00. |
| day runs | `stopped`, `smooth`, `steps` | `steps`: the sun jumps once an hour and the shadows dissolve over 4 s. The user prefers this to a crawling shadow, and likes the idea of 12 Roman hours of daylight (not built). |
| weather | `clear`, `shower`, `overcast`, `rain` | Cloud and rain are two values that ease. `shower` is rain with sun. Ground wet in 12 s, dry in 30 s. |
| hand lamp | `auto`, `on`, `off` | Fades with the darkness. The user rates the night with the hand lamp as good. |
| groups (`lamps`, `brazier`) | `auto`, `on`, `off` | In `auto` they light when the grade is dark. |

- A shadow change is a dissolve between two full-strength shadow pictures, with the sun's
  strength applied after it. An earlier blend made shadows vanish and come back.
- Rain splashes are drawn under the grade, so at night they show only where there is light.
- Painted glow (`add`) is dimmer at deep night than painted, because it was differenced
  against dusk.

## What a new scene needs

The district block has fountain, tree and water loops (`block_loops.py`, `block_water.py`).
It has no wet plate and no lamps yet. `block_water.py` is the water recipe for a whole block:
the mask is the model's sea plus painted water minus every matte, the guide is one field
over the block, strips of 704 px overlap by 48 px and fade into each other.
Per screen, after the plate is final and flat: one call per loop, one for the wet plate, two
or three per lamp. Do these after shadow removal and before the 2x plate is judged, since a
painted shadow that a loop covers cannot be removed without redoing the loop's frames.
