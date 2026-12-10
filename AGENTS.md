# A pre-rendered point-and-click RPG

The long-term goal is a story-driven RPG of Disco Elysium scale and immersion (10–20 hours):
characters, dialogue and choices matter more than new tech. The repository is a workbench for
experiments, not a game in production.

**Current direction (December 2026).** Locations are painted scenes made from a box model. One
box model of the place (heights, walk zones, objects) is the single source. An image model
paints each screen on the model's render. The screens are played in a browser page
(`spikes/nb3-byzantium/page/`), which is the engine in the making. The test place is a harbour
district in Constantinople in 542; its first finished screen is an inn corner. The user's
verdict on 2026-12-10: the inn corner is "finished", and the method has reached "escape
velocity".

**Older test builds.** The rendered garrison (Blender 5.2, Cycles, Godot 4.7) and a first
painted harbour in Godot. Both are closed. The Godot game stays the reference for dialogue,
audio and UI.

Before planning a scene, read [POSTMORTEM.md](POSTMORTEM.md): it compares the three methods and
gives the rules for the next scene. [ENGINE.md](ENGINE.md) describes the page, the data a scene
must give it, and what is engine and what is content. Everything about *how to do a task* is in
a project skill (`.claude/skills/`, table at the end).

## The game

- **Form.** Fixed orthographic camera (elevation 38°, yaw 11°, 73 px per metre, one screen is
  2560 × 1440). A scene is one flat painting without cast shadows. The page lays on live: a
  rigged 3D figure hidden behind painted things, sun shadows from the box model, a day in
  steps, weather with a wet plate, lamps, painted loops, rain. Zoom goes from "whole place"
  to 2, with a plate at twice the size for zoom 2.
- **Storytelling.** Disco Elysium style: a dialogue column with a talking portrait per line
  (InfiniteTalk clips of an AI portrait with a designed or cloned voice). No 3D lip sync.
  Six skills (`game/data/skills.json`) speak as inner voices (passive checks), gate responses
  with white and red dice checks, and fill a journal. This exists in the Godot game only; the
  Ink tags and externals are in `npc-pipeline`.
- **Locations.** Painted, current: the inn corner (`page/`, finished) and a 2 by 2 block of
  the harbour district (`page/scenes/district`, in work), both from
  `spikes/nb3-byzantium/`. The district's layout is `harbor-district-layout.md` there.
  Older: the garrison courtyard, cookhouse and commander's tower (`locations/<name>/`) and
  the first harbour (`game/locations/harbour`).
- **Input.** Mouse in the page. The Godot game also takes an Xbox controller.

## What the place is

The harbour district: the only walkable area of the planned game, a small harbour quarter of
Constantinople in 542, where the plague arrives by grain ship. Every building is something a
6th-century harbour quarter had. The layout is the user's design
(`spikes/nb3-byzantium/harbor-district-layout.md`, as data in `harbour_plan.py`).

The garrison (older build): a garrison outpost guarding a road north, not a royal seat. Everything has a use a garrison
needs and the layout works as a working place: barracks and guardroom, stable, cookhouse with
chimney, armoury, latrine and garderobes, well, forge, stores, a gate passage that leads
somewhere, guard posts, tower doors onto the wall-walks and stairs to reach them. On the south
the rock ends in a 10 m cliff with a parapet; the commander lives in a residential stone tower
(Wohnturm) on the cliff edge at the south-west.

## Art direction

Painted scenes: hand-painted gouache and oil, gritty and lived-in, muted colours, no drawn
outlines. The plate is lit flat; light is added live. The finished inn plate is the standard
for the finish of every new screen. The points below were written for the garrison; time,
rain and photoreal apply to it alone, the others to both.

- **Time.** Post-sunset blue hour under rain clouds, not pitch-black night. The whole castle
  reads in dim sky light; fire light stays physically plausible.
- **Rain.** Everything is wet, puddles reflect the fire, rain falls.
- **Gritty and lived-in.** Weathered, washed-out stone with grime and moss; mud in the joints;
  clutter (straw, debris, tools, sacks); wear where people walk and work.
- **Photoreal.** Path-traced light, scanned materials, no painterly filter. Muted palette:
  cool blue-grey night, warm firelight pools, olive-brown mud.
- **Scale.** Every prop fits a 1.8 m person. Check new elements against a scale figure.
- **Reference.** `ref/courtyard.webp` (an AI image) is mood and style, not a blueprint. Where it
  makes no physical sense, build what a real castle would be.

## Consistency rules

Written for the garrison. Light, use and weather, age and one era apply to the harbour too.

- **Light.** A flame burns only where someone is on duty or working, and only under a roof or
  an arch; nothing burns unattended in the open. Lanterns have horn panes: dim amber, 1–2 m reach.
- **Floors.** Towers have floors at 0, 3 and 6 m (wall-walk level) and a roof platform at 9 m.
  Windows sit 1.0–1.2 m above a floor; doors sit on a floor.
- **Circulation.** The wall-walk is continuous; every stair, door and latrine is reachable.
- **Use and weather.** Iron, shields and food are kept dry. Fire is kept away from straw and hay.
- **Age.** Decades of use on a small budget: weeds on wall tops, moss under spouts,
  mismatched repairs, worn thresholds.
- **One era.** Every building must read as the same century as the rest.

Standing review checks (an outside critic repeats these): exposure and value structure at the
main camera, uniform masonry, anything clean or saturated, empty areas. Features that do not
read at the main camera count as missing.

## Taste

- **No synthetic reverb** on voices, rain or effects ("a church", "a microphone in a barrel").
  The courtyard is open to the sky. At most a 0.3 s soft ambience 18 dB under a voice.
- **Portraits close on the face**: head and a little shoulder, the face filling the square.
- **No click marker** or other UI where the player clicked; a period cursor is fine.
- Sound comes from recorded libraries first and from Stable Audio 3 for gaps. The user picks
  every take by ear; scripts only reject. The title music is a Lyria take the user chose
  (`audio/music/menu`).
- **Never simulate water.** No live ripple, pixel shift or shader wobble. Water is a painted
  flipbook loop; slow water is painted frames faded into each other at about 2.5 frames a
  second. If a painted loop fails, the water stays still.
- **The day runs in steps.** The sun jumps and the shadows dissolve, like a film dissolve. The
  user prefers this to a crawling shadow and likes the idea of 12 Roman hours of daylight.
- **Flat plates.** No painted cast shadows, lit lamps or moving things in a plate.
- **Vignette on.** Zoom 2 must be sharp ("retina quality"), from a real 2x plate.
- **The figure is a rigged 3D figure**, even while it looks rough.
- **Night is pitch black.** No street lighting in 542. Most of the game plays by day. Night
  is the hand lamp's bubble of light, 3 to 4 m, and lamp light stops at walls and corners.
- **The figure's shadow is faint and soft**, never darker than a building's shadow, with no
  hard cut where the two meet.
- **The player walks broadly**, never through gaps between posts, cart shafts or close along
  a prop. Wide blocked margins are right. Walk areas are never fully hidden by a building.
- **Painted scenes are lived-in, not clean.** The user called early screens "too clean".

## How the user wants to work

- One round at a time, with everything for that round in it. Within a round, Claude drives
  autonomously and reports once at the end. Each round ends with a proposal of what to improve
  next towards the full game.
- Use agents in parallel for independent work; the main session coordinates and merges.
- Quality control is Claude's job. Before reporting a scene, look at it at 1:1 with the
  figure in it, compare it with the inn corner, and name every kind of defect. The user
  should not be the one who finds them.
- No hand edits of pixels. Fix the model, the prompt or the rule and run again.
- When an account, a gated model or an approval blocks the best tool, ask the user to
  unblock it. Do not switch to a weaker tool silently.
- Every model call goes through a ledger with a cap (`ledger.csv`, `gpt_ledger.csv`). State
  the spend in the report. Ask before a large run.
- Every claim in a report comes with a picture in the gallery.
- Never send the user's name, email or the project's name to an outside service.
- Do not hold work for an answer it does not depend on.
- Final Cycles renders (up to 2 h) run only when the user says so, overnight. Use preview and
  draft tiers while working.
- Log estimate against actual time in `timings.csv`.
- A passing check is not a result.
- The user reports a defect as a sample of a kind. Explain how it happened, fix the rule that
  let it through, and check the other places of the same kind. Do not patch the one place.
- Say plainly when a shortcut was taken (for example frames made by two methods). Do not
  describe your own shortcut as a property of the method.
- A report is for the user: what to look at, what to decide, what is still wrong. Notes
  Claude needs for itself go into the skills and `findings_detail.md`, not into the report.
- The main session writes ENGINE.md, POSTMORTEM.md and the skills itself, in the same round
  as the change. A sub-agent has none of the conversation, so it cannot do this job.
- When a second fix of the same kind only moves the defect, stop and propose another
  foundation.
- Keep the workspace small: no archive of old versions, one raw take per generated clip, no
  new all-caps files in the repository root.
- Git is only a checkpoint: no commits or branch care during a round; commit when the user
  asks. On the Mac commits are signed (Secretive); if signing fails with "agent refused
  operation", the Mac is locked: ask the user to unlock it. No attribution lines. Push only
  when the user asks.

## Quick start

```bash
# The page (current): then open http://localhost:8765/ or ?scene=district
cd spikes/nb3-byzantium/page && python3 -m http.server 8765

# The Godot and Blender build (older, on the Mac):
python3 scripts/fetch_textures.py      # once per machine: Poly Haven scans into scene/textures/
python3 scripts/game.py check          # build, validate the game data, run the game headless (~1 min)
python3 scripts/game.py preview        # EEVEE still -> renders/preview/
/Applications/Godot.app/Contents/MacOS/Godot --path game
```

Blender (Metal) and windowed Godot do not run inside the Claude Code sandbox or a cloud
session. On the Mac every GPU job goes through `scripts/gpu.py run`.

## Skills

| Skill | Use it for |
|-------|------------|
| `painted-location` | Start here: the model-first method, its rules, what the user decided, state of the scenes |
| `painted-scene-pipeline` | Box model → screens → paint → checks → layers → 2x → walk area: commands, prompts, thresholds, costs |
| `image-model-calls` | Nano Banana and GPT image: which for what, reference pictures, ledgers, caps, privacy |
| `painted-loops-and-weather` | Loops, lamps, fire, wet plate, water (never simulated), day and weather |
| `scene-page-engine` | The browser page: run, `window.sim`, screenshots, gallery, publishing, the figure, adding a feature |
| `agent-workflow` | Running a round: tracks, briefs, budgets, evidence, report; and the Mac way with worktrees and the GPU queue |
| `story-bible` | The garrison's world and the writing rules; read before writing any line |
| `npc-pipeline` | A speaking character: portrait, voice, lines, talking clips, dialogue |
| `sound-effects` | Sound sources, Stable Audio 3 effects, footsteps, normalisation, `sounds.json` |
| `godot-runtime`, `game-export`, `scene-build` | The older Godot and Blender build |

## Stack

The page: plain JavaScript on a 2D canvas, three.js r160 for the figure, Python 3 with numpy,
scipy and Pillow for the pipeline, Playwright for screenshots. Image models: Nano Banana 3
(`nb3.py`) and GPT image (`gpt_img.py`).

The older build: Blender 5.2 (`/Applications/Blender.app`), Godot 4.7
(`/Applications/Godot.app`), Python 3.13 venv at `.venv` via uv. `scripts/game.py` and `scripts/gpu.py` need only the standard library.
Galley v2 tools (`~/workspace/projects/galley-v2/tools`) provide voices (`say`), sound effects
(`sfx`) and audio checks (`listen`). `huggingface_hub` fails inside the sandbox (system TLS):
download with `curl` from `huggingface.co/<repo>/resolve/main/<file>` or run outside it.
