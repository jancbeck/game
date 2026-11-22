# Rounds 5–14 and the audio A/B round

Ten autonomous image rounds on the courtyard scene, then the audio round. Each image round is one git commit; renders are in `renders/iter_NNN*.png` (main, `_eye`, `_plan`, `_scale`).

## Rounds

| Round | Main changes | Agents | Estimate | Actual |
|---|---|---|---|---|
| 5 | Camera reframe, rain and splashes, haze box, terrain, trees, clutter, fire, merlon jitter, arrow slits, portcullis | 7 | 25 min | 22 min |
| 6 | Floor readability, arch, smoke, lit door and windows, lanterns, blue-hour lighting | 4 | 12 min | 11 min |
| 7 | Macro weathering, flagstones, shed rebuild, crates, barrels, banners, wall stair | 4 | 15 min | 13 min |
| 8 | Taller towers, plinths, raised portcullis, well, trough, ladder, wall-base dressing | 3 | 15 min | 12 min |
| 9 | Parapet wall-walks, rain layers, treeline, damp cobbles with ruts, sacks, drip buckets | 6 | 15 min | 2 min* |
| 10 | Light hierarchy, camera sky, soot, organic ruts, south brazier, broken merlons | 6 | 15 min | 8 min |
| 11 | Readable masonry, cookhouse, stable and forge, volumetric smoke, readable crows, physical puddles, merlon coping and ruins, tower doors | 6 | 20 min | 82 min |
| 12 | Coursed wet masonry, puddle sheets, gate passage with portcullis and murder holes, soaked banner, north bridge and fog, lit door rooms | 4 | 20 min | 68 min |
| 13 | Wall grit (putlogs, damp band), rounded setts, broadside gallows with rope noose, weapon rack, tarp, cloak, lit window interiors, west ditch | 5 | 20 min | 77 min |
| 14 | Flush masonry with zone variation, flagstone wall-walks, mud aprons, wall-foot dressing, eave drips, ground mist, organic flames, soaked wood | 3 | 20 min | 83 min |

\* Round 9's timer row was logged wrong; the round took about 10 min.

Rounds 11–14 ran 3–4× over the estimate. Agents iterated longer, a full render took about 3 min while several agents shared the GPU, and after parallel edits broke the live tree, agents switched to private copies of the scene.

## Outside reviews

At the end of each round a Fable reviewer critiqued only the renders. The standing patterns are in [DIRECTION.md](../DIRECTION.md). Its verdict on round 14: far ahead of round 10 in architecture, props, scale and lived-in feel, but round 10 still had the stronger value range (deep darks and one concentrated warm pool). After round 14 an object-level realism scan produced the consistency rules and the next round's list in DIRECTION.md.

## Audio A/B

The listening page is [audio/index.html](../audio/index.html); builds, settings and failures are in [audio/README.md](../audio/README.md). Models ran one at a time.

| Model | Output | Time | Peak memory |
|---|---|---|---|
| Stable Audio 3 (SFX) | 12 items × 2 takes | 3.3 min total | 4.2 GB |
| MOSS-SoundEffect v2 (SFX) | 12 items × 1 take | 41 min | 13.9 GB |
| MiniMax-Music3 4-bit (music) | 1 piece, 77 s | 19 min | 12.8 GB |
| ACE-Step 1.5 turbo (music) | 2 pieces, 90 s | 9 min plus 5 min load | 14.9 GB |

Known caveats before listening:

- MOSS forge and gallows came out nearly empty, probably because of the negative prompt copied from Stable Audio 3. Very quiet MOSS clips are boosted 30–48 dB in the normalized copies, so their noise floor is audible.
- MiniMax ends early without a workaround, and its stereo is partly out of phase.
- ACE-Step `drone_strings` may contain drums; check by ear.
