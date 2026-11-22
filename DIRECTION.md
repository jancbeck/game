# Direction

What this scene is aiming for. The README covers how the loop works; this
file covers where it should go. The tools are means and can be replaced. The
goal is the fixed part.

## Goal

A realistic, lived-in 3D castle courtyard at dusk, just after sunset (blue
hour), that can be used in a film or game. [ref/courtyard.webp](ref/courtyard.webp) gives the mood and the
style. It is not a blueprint: geometry follows realism wherever the AI image
makes no physical sense.

## Where it is heading

The scene will become a playable game level. The current rounds optimize
still frames, but prefer choices that will also animate and work from other
camera angles: real geometry over camera-facing tricks, effects that can move
(rain, smoke, embers, flames), and nothing that only reads from the reference
camera. Animation and multi-angle checks come in later rounds.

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
- **Painterly but real.** The reference has visible brushwork and a muted
  palette:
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
- **Audio round** after the last image round: generate the scene's sound
  effects (rain, fire, crows, wind, distant ambience) with both Stable Audio 3
  and MOSS-SoundEffect, and slow, moody, near-ambient music with both
  MiniMax-Music3 and ACE-Step, so the user can A/B them. Run one model at a
  time, never in parallel, because of memory limits.
- Keep a short changelog of rounds in git or the final report, not in the docs.

## State after round 14

- **Rendered rounds:** `renders/iter_005` to `iter_014` (main, `_eye`, `_plan`,
  `_scale`); each round is a git commit. Round 14 is the baseline.
- **Garrison function:** gate passage with portcullis and murder holes, bridge
  and road to the north gate, cookhouse, forge, stable, weapon rack, well,
  trough, gallows, tower doors onto the wall-walks, wall stair, west ditch.
- **Strongest view:** eye level. At the main camera, round 14 has the most
  content but a flat, hazy, blue value range; round 10 had the stronger mood.
  Next target: round 14's content with round 10's darks and a concentrated
  warm pool (less ambient and fog inside the walls, haze kept outside).
- **Open look issues:** torch flames and their wall glow, eave drip strands
  that read as wires, stiff cart and banner, merlon proportions, putlog holes
  that read as noise at the main camera, trees too close to the walls.
- **Game readiness:** smoke and flames follow scene time; puddles, lights and
  drips work from any angle. Rain streaks still face the reference camera. No
  colliders, no interiors beyond the shallow lit rooms behind doors and
  windows.

## Patterns in the outside reviews

The Fable advisor repeats these every round; treat them as standing checks:

- exposure and value structure at the main camera (too dark or too hazy);
- the painterly filter reading as cel-shaded or plastic;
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
