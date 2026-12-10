---
name: scene-page-engine
description: The browser page that plays painted scenes (spikes/nb3-byzantium/page - app.js, char3d.js, index.html), the engine in the making - how to run it, the scene folder it reads, the window.sim test hook, screenshots and tour checks with Playwright, the evidence gallery, publishing the page as a Claude artifact, the rigged 3D figure, and how to add a feature. Use it for any change to the page's code, for looking at or photographing a scene, for checking walking, hiding, shadows, lamps, weather or zoom, for publishing, or when the user says "the page", "the engine", "the artifact", "the gallery" or reports something they saw while playing.
---

# The scene page

`spikes/nb3-byzantium/page/` is the reference implementation of the painted-scene engine. The
user calls it the engine in the making: features are added here first. It is not being ported
to Godot now. The full description (data contract, draw order, shadows, lamps, path-finding)
is in [ENGINE.md](../../../ENGINE.md). Read that before changing `app.js`.

## Run it

```bash
cd /home/user/game/spikes/nb3-byzantium/page && python3 -m http.server 8765
```

Start it as a background command. `http://localhost:8765/` is the inn corner,
`?scene=district` the district block, `?scene=wide` the old harbour. Opened as a file the page
stays black. `document.title` becomes `ready` when the scene is loaded; wait for that.

| File | What it is |
|------|------------|
| `app.js` | Everything: loading, camera maths, walking, shadows, lamps, weather, drawing, controls, `window.sim`. About 820 lines, long lines, no build step. |
| `char3d.js` | The rigged figure, drawn with three.js into a 200 x 240 canvas the page treats as a sprite. |
| `index.html` | Stage, control bar, vignette (CSS). |
| `gallery.html`, `gallery/` | The evidence pictures. Built by `build_gallery.py`; do not edit. |
| `geo/`, `img/`, `layers/`, `anim/` | The inn corner's data. |
| `scenes/<name>/` | Other scenes, same layout. |
| `figure/`, `vendor/` | The figure and three.js, shared by all scenes. |

## Look at a scene from a script

Playwright for node is installed. The scripts in the spike folder show the pattern:
`lookshots.js` (page shots of the district), `flat_shots.js` (reads the canvas itself, so a
zoom 2 shot is the full 5120 x 2880 picture), `tourcheck.js`, `shots.js` (probe spots).

```js
const { chromium } = require('playwright');
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1600, height: 900 } });
p.on('pageerror', e => console.log('pageerror:', e.message));
await p.goto('http://localhost:8765/index.html?scene=district&still');
await p.waitForFunction(() => document.title === 'ready', null, { timeout: 180000 });
await p.evaluate(() => { sim.place('square', 3, -2, 'front'); sim.set({ time: 15, zoom: 2, weather: 'clear' }); });
await p.waitForTimeout(1500);
await p.locator('canvas').first().screenshot({ path: 'out/shot.jpg', type: 'jpeg', quality: 90 });
```

- `?still` draws once and does not start the loop. Use it for stills. Leave it out to test
  walking, loops or a running day.
- `sim.set({...})` snaps weather and lamp groups to their end state, so a still at
  `weather: 'rain'` is fully wet at once.
- `sim.place(zone, x, y, face)` needs a zone name of the scene and a point in metres. Zone
  names and rectangles: `sim.scene().zones`.
- `sim.walk(zone, x, y)` starts a walk; `sim.state.path` is empty when he has arrived.
- `sim.blocked(zone, x, y)` and `sim.nearestFree` ask the walk grid.
- `sim.lights()` lists the lamps with their place, reach and group.
- `sim.bench()` times one shadow picture.
- Keys and URL parameters are listed in ENGINE.md, "Test hooks".

Tour check: `node tourcheck.js [scene]` walks the tour fast and prints samples, steps on
blocked cells, zones visited, page errors and frames a second. It must print `on blocked 0`
and `errors 0`. It stops at 900 samples and prints every blocked step with zone and place.
Headless Chromium runs the page at about 4.5 frames a second; that number says nothing about
a real browser.

## What to look at before reporting

The user should not be the quality control. Before any report on a scene, look at these
yourself, at 1:1, and name every kind of defect you see:

1. The figure on every side of every prop, and half behind every building edge and post.
   Switch on "tint what hides him" (T) to see which layer cuts him.
2. Walk area overlay (Z): free ground on painted things, blocked open ground, closed doors.
3. Shadows at 9:00, 15:00 and 18:00: a painted shadow under a live one, a shadow with the
   wrong shape next to a painted prop, an outline around leaves.
4. Night with the hand lamp off and on: lamp light that passes a wall or ends in a hard line.
5. Rain, then clear: the wet plate fading in and out, splashes only where there is light.
6. Zoom 2: softness, redrawn small things, a loop that is softer than the plate around it.
7. Joins between screens, at 1:1.
8. Compare with the inn corner, the scene the user accepted. A new scene that looks worse
   next to it is not done.

## The evidence gallery

Every claim in a report comes with a picture the user can open.

- Each track writes `evidence/<track>/notes.md`, its pictures, and `show.json`: a list of
  `{"file", "title", "caption"}`. The caption states the number the picture shows.
- `python3 build_gallery.py` copies the listed pictures to `page/gallery/` and writes
  `page/gallery.html`. Add a new track to `ORDER` at the top of the script.
- The evidence pictures are not in git; the notes and `show.json` are.

## Publishing the page

The page is published as a Claude artifact so the user can play it. The link is in the first
lines of `spikes/nb3-byzantium/findings.md`.

- Use the artifact server's `publish_files` on the existing artifact, in patch mode, with
  only the files that changed. Call `list_files` first when the conversation does not hold a
  recent list, and `get_artifact` for the current version id.
- The host does not serve `.glb`. The figure ships as base64 in `figure/character.glb.json`.
- The page reads pictures through `fetch` and blob addresses, so that it can read pixels
  inside the artifact's sandboxed frame. Keep that when you add a loader.
- After publishing, check the local page once more with a screenshot; the local server and
  the artifact serve the same files.

## The figure

- Decided by the user: a rigged 3D figure, even if it looks rough for now. Sprites stay only
  as the fallback without WebGL.
- `python3 fig3d_build.py` (needs `pip install bpy`, about 20 s) writes
  `page/figure/character.glb` and `character.json`. It takes skeleton, skin weights and
  motion-capture clips from an old game figure (`out/figure_src/commander.glb`, not in git),
  warps the body to 15 joint positions read off the front painting (`JOINT_PX`), and projects
  three A-pose paintings (`out/fig3d_front_0.png`, back, side) as the texture.
- After a build, pack the `.glb` into `character.glb.json` as `{"glb_base64": "..."}`. The
  page loads only that file, and no script in the folder does this step yet.
- Clips: `idle`, `walk` (in place, 1.27 m per cycle), `talk`, `pickup`. The page plays `walk`
  by distance walked.
- Known faults: clothes are paint on a body, the cloak does not swing, arms swing wide, a
  knee can poke through the skirt.
- A true mesh of the painted man needs TRELLIS.2 on the user's Mac, which needs two gated
  Hugging Face models accepted by the user (`facebook/dinov3-vitl16-pretrain-lvd1689m`,
  `briaai/RMBG-2.0`). Ask the user; do not fall back to TripoSR, which gave an unusable mesh.

## Adding a feature

1. Read ENGINE.md and the part of `app.js` you will touch. One person edits `app.js` in a
   round: the coordinator, or the one agent whose brief names it.
2. Decide what is data and what is code. A new thing per scene belongs in `scene.json`,
   `layers.json` or `anim.json` with a key the page reads, and the page must still load a
   scene that lacks the key.
3. Keep the draw order in mind (ENGINE.md, "How a frame is drawn"). What gives light is drawn
   after the grade. What lies on the ground is drawn before the figure.
4. Add the state to `S`, a control to `UI`, and make `sim.set` able to set it, so a script
   can photograph it.
5. Take geometry from the box model's faces (`recvAt`, `scene.faces`), never from the plate's
   pixels.
6. Photograph before and after at the same place and time. Run `tourcheck.js` on every scene.
7. Add the new key or behaviour to ENGINE.md in the same round.

Standing rules for the page:

- Never animate water or anything painted by shifting pixels, by sines or by a shader wobble.
  The live ripple code was deleted on the user's order. A loop is painted frames.
- Shadow changes are a dissolve between two full-strength shadow pictures. The sun's strength
  is applied after the fade. An earlier blend made shadows vanish and come back.
- The day cycle the user prefers is `steps`: the sun jumps once an hour and the shadows
  dissolve over 4 s.
- No click marker where the player clicked.
- The vignette stays on.
- The figure's shadow stays faint and soft: softer and paler with distance, the darker of
  figure shadow and building shadow is drawn (no cut line), and it is never drawn on top of
  a thing that hides the figure. Each of these was a defect the user reported once.
- Near a lamp the figure casts one long shadow away from it. The legs must not give two or
  three separate streaks (the gap between the legs is closed in `castShadow`).
- Lamp light stops at walls and corners. The hand lamp stays on until the sky is as bright
  as its light.
- Zoom changes ease in place around the figure. A slide from the top left was a bug.
- Crossing from one zone to the next follows the straight line where both sides are free.
  Gate points are the fallback only.
- Every switch is a visible control with its state shown. Key presses without feedback
  confused the user. Names in the controls must be plain ("show walk area", not "zones").
- While the time slider is dragged, shadows are built coarse and then fine. They must never
  blink off between two positions.

## Known gaps

No hotspots, dialogue, sound or saves. One figure, no crowd. Rectangular zones only. One
block of screens at a time. Frame rate in a real browser not measured. Scene list, start
point and tour are constants in `app.js` (`SCENES`, `TOUR`).
