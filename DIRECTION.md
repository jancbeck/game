# Direction

What this scene is aiming for. The README and docs/ cover how the work is done; this
file covers where it should go. The tools are means and can be replaced. The
goal is the fixed part.

## Goal

A realistic, lived-in 3D castle courtyard at dusk, just after sunset (blue
hour), that can be used in a film or game. [ref/courtyard.webp](ref/courtyard.webp) gives the mood and the
style. It is not a blueprint: geometry follows realism wherever the AI image
makes no physical sense.

## Where it is heading

The scene will become a location in a point-and-click adventure with a mostly
fixed camera. It is built in 3D because lighting, modelling and animation are
easier that way. The static set is pre-rendered offline in Cycles at the
main camera and ships as a background image, with depth, normal and mist
passes (`--passes`). Characters and interactive objects run in a real-time
engine on top of it, against invisible proxy geometry for occlusion, shadows
and light. Ambient motion (rain, fire, smoke, drips) becomes loops or particles
over the background.

So the still at the main camera is the product, and render time per still
does not matter much. Prefer real geometry over camera-facing tricks anyway:
the orbit video and other camera angles still need it.

## What the place is

A garrison outpost guarding a strategic point, not a royal seat. Everything in
it should have a use a garrison needs, and the layout should make sense as a
working place: barracks, stable, kitchen with chimney, armory, latrine, well,
forge, stores, a gate passage that leads somewhere, guard posts and tower
doors onto the wall-walks, stairs to reach them. Check new elements against
this function as well as against the 1.8 m scale figures.

## Art direction

- **Time of day.** Post-sunset blue hour under rain clouds, not pitch-black
  night. The torch and brazier light stays physically plausible; the
  environment carries enough dim sky light that the whole castle reads.
- **Rain.** The reference is a rainy evening: everything is wet, puddles
  reflect the fire, and rain is falling. Particle effects are welcome, for
  example rain streaks, splashes, drips from roofs and battlements, drifting
  embers and smoke from the brazier and torches.
- **Gritty and lived-in.** It should be dirty and old:
  - Weathered, washed-out textures with grime and moss.
  - Mud in the joints and puddles.
  - Clutter: straw, debris, a broken board, tools, sacks.
  - Wear where people walk and work.
- **Life around the edges.** Bare, gnarled trees and roots outside the walls,
  at the bottom-left in the reference, and crows on the battlements.
- **Photoreal.** Path-traced light, scanned materials and no painterly
  filter: every surface should hold up at full size. Keep the reference's
  muted palette:
  - cool blue-grey night;
  - warm firelight pools;
  - olive-brown mud.
- **Detail density.** Higher-resolution detail wherever it reads at the
  reference camera: stone chipping, rope fibers, iron rivets, plank ends,
  arrow slits, the portcullis spikes on the gatehouse.
- **Scale.** Every prop must fit a 1.8 m person. The `--check-scale`, plan and
  eye views exist for that.

## How the user wants to work

- Claude drives several rounds autonomously and reports once at the end. The
  user does not review each round.
- Each round should move realism or detail forward and can mix geometry and
  look work. Pick what most improves the image.
- Use subagents in parallel for independent work.
- A round is a best effort, not a theme. Do everything that can improve the
  image now, render, critique the result, and only then decide the next round.
  Rounds run one at a time. At the end of each round a separate advisor
  (a Fable subagent) critiques only the finished renders, like showing them
  to a colleague, without looking at code or data.
- Log estimate against actual time in `timings.csv`.
- **Audio:** Stable Audio 3 makes the sound effects (see
  [audio/README.md](audio/README.md)). No music model was usable, so music is
  out of the workflow.
- Do not hold work for an answer it does not depend on; start it and let the
  user look at the result.
- Keep a short changelog of rounds in git or the final report, not in the docs.

## State after round 17

- **Look:** Cycles path tracing at the main camera, without the Kuwahara
  filter, with Poly Haven scans for wood, stone detail and iron. Wet tops are
  a thin water film over grey stone; rain streaks are faint clear water; water
  stains under the crenels are damp stone, not black. Timber boards vary per
  board. The check views (scale, plan, eye) and the videos use the faster
  EEVEE preview in `locations/courtyard/layout_preview.json`.
- **Site:** the castle stands on a rock. A mound rises to the wall feet on the
  north and east; on the south the rock ends in a 10 m cliff, which is why the
  south side has only a breast-high parapet. The commander's hall (palas)
  stands on the cliff edge at the south-west corner, one storey below the
  courtyard, out of the main frame.
- **Garrison function:** gate passage with portcullis and a torch; a bridge
  abutment and a bretèche over the outer gate; a watch shelter with the gate
  bell and the one fire basket; cookhouse beside the stair to the NW tower
  door, with a store door and water butt; tool rack; roofed, banked forge;
  stable with hay loft, oat bin and muck heap; well and trough; gallows; NE
  tower garderobe; a timber watch hood on the NW tower; west ditch; road and
  bridge north.
- **Motion and sound:** two videos, the 360° orbit and the descent to eye
  level (`scripts/orbit.sh [--move descent]`). Fires, window light, crows
  and trees move; the soundtrack places each source in the world.
- **Open issues:** the stable and garderobe are hidden from the main camera;
  the cliff reads poorly in the haze.
- **Game:** a Godot 4.7 location in `game/` ([docs/codebase.md](docs/codebase.md)): a
  2560×1440 Cycles frame split into a base and one light group per flickering
  source, composited live with the videos' flicker curves and the still's
  post; flipbooks for flames, smoke and embers; live rain, puddle ripples and
  crows; a multi-level navmesh over the stairs, the gallows deck and the gate
  passage; exits to locations not built yet; 12 hotspots with look texts.

## Consistency rules

These come from an object-level realism scan after round 14. They apply to
every new or moved element.

- **Light:** a flame burns only where someone is on duty or working, and only
  under a roof or an arch; nothing burns outside the walls or unattended in
  the open. At dusk that means the cookhouse hearth, the guardroom hearth,
  the porter's lantern in the gate passage, one fire basket in a watch
  shelter by the gate, one hand lantern at a chore, the banked forge, and one
  dim upper room. Lanterns have horn panes: dim amber, 1–2 m reach.
- **Floors:** towers have floors at 0, 3 and 6 m (wall-walk level) and a roof
  platform at 9 m. Windows sit 1.0–1.2 m above a floor; doors sit on a floor.
- **Circulation:** the wall-walk is continuous through the gatehouse, and
  every stair, door and latrine is reachable from a floor or the wall-walk.
- **Use and weather:** iron, shields and food are kept dry, under a roof or
  indoors. Fire is kept away from straw and hay.
- **Age:** the place has been in use for decades on a small budget: weeds on
  wall tops, moss under spouts, mismatched repairs, worn thresholds, ivy only
  outside and cut back near the gate.

## Patterns in the outside reviews

The Fable advisor repeats these every round; treat them as standing checks:

- exposure and value structure at the main camera (too dark or too hazy);
- uniform masonry;
- anything clean, new or saturated;
- an empty outside and an empty south half of the courtyard.

It calls features missing when they exist but do not read at the main
camera, so readability at that scale is part of the job. Its comparisons with
earlier rounds can be stale.

## Open ideas (not a plan)

Rain and splash particles, and a bounded fog volume. Mud and grime decals.
Moss in the stone joints, and straw and debris scattered on the floor. Trees
outside the walls, and a better sky or backdrop beyond them. Softer flame
meshes, drifting embers and smoke. A light that lifts the gate door out of
the dark. Long vertical torch reflections in the puddles. Higher render
quality for final frames, such as Cycles or more samples. The reference also
shows rope, chains and a portcullis grille.
