# Wet plate, puddles and lights on wet ground

Date: 2026-12-10. Code: `wet.py` (uses `light.py`). 5 calls, 0.43 USD (`wet_` rows in `ledger.csv`), 29 to 64 s each.
Scene: the inn corner, `page/img/plate_flat.jpg`.

## Recipe

```bash
python3 wet.py plate wet_plate2   # 1 call: dry plate (lantern, brazier, its puddle baked in) -> wet paint, 2560 x 1440
python3 wet.py fuse               # page/img/plate_wet.jpg, page/layers/puddles.png, numbers
python3 wet.py lights             # 2 calls: lantern (2x crop), brazier (4 x 2 sheet of the 8 flame frames)
python3 wet.py build              # wet patches and entries with "wet": true in page/anim/anim.json
python3 wet.py rings              # 1 call: 3 x 2 sheet, rain rings in one puddle
python3 wet.py comp               # evidence pictures, show.json
```

## Numbers

| | Value |
|---|---|
| Wet paint against dry plate, whole frame | 0.01, -0.02 px |
| Same, per 256 px tile (50 tiles) | median 0.02 px, largest 0.08 px |
| Brightness, wet / dry | ground 0.82, buildings and props 0.85 |
| Change left after a smooth gain is taken out (of 255) | buildings and props 6.3, ground without puddles 7.2, puddles 21.0 |
| Puddle matte | 2.8 % of the frame, 5.9 % of the ground |
| Lantern on wet, against its input | 0.00, 0.01 px |
| Brazier on wet, 8 cells against their inputs | 0.00 to 0.01 px |
| Rain rings, 6 cells | 0.01 px each; change inside the puddle 3.5 to 4.3, frame to frame 2.9 to 6.0 |

- The first take (0.07 USD) was registered too but had few, pale puddles. The second take asks for
  many clear puddles and "no new shadows". Take 2 is the plate.
- Nothing moved and no object was added. One thing is new in the picture: the puddle left of the
  cart holds a painted reflection of the cart's wheel. The figure has no such reflection.
- `plate_wet.jpg` is the model's paint as it came (JPEG 92). No frequency fusing was needed at 0.02 px.

## Puddle matte (`page/layers/puddles.png`, alpha = puddle)

Rule: a pixel is puddle if it is cooler than the dry stone (blue minus red up by 7 to 21) and not much
darker (wet / dry above 0.84), and no layer matte covers it. Holes the size of a stone are closed,
specks dropped, edge blurred 1.5 px.

Limits, seen on the overlay: the matte covers the blue parts of the puddles. It misses the grey, shallow
parts (left of the cart, bottom centre) and the dark puddle at the brazier. About four fifths of the
visible puddle area is in.

## Lights on wet ground

Method: the wet dusk crop gets the light the dry way first (dry glow patch added, dry flame frame on
top). That picture goes to the model with one request: let the wet ground answer the light. The patch
is max(0, result - wet dusk crop), as in `light.py`. The flames stay the dry frames, so the wet
reflections of frame k belong to flame frame k.

What the model added: glints on the wet stones and a second reflection below the brazier's puddle; a
warm sheen and small glints on the gallery planks under the lantern. The change is modest: the mean of
the patch is the same as the dry one (3.4 of 255), the light sits in other places.

## For the page

New entries in `page/anim/anim.json`, all with `"wet": true`. Existing entries are unchanged.

| Entry | Blend | Group | Frames | twin_of |
|---|---|---|---|---|
| lamp_body_wet, brazier_body_wet, brazier_puddle_wet | normal | | 1 | the dry body |
| fountain_wet, tree_wet | normal | | 6, 8 | the dry loop (frames times smooth gain wet / dry) |
| lamp_glow_wet | add | lamps | 1 | lamp_glow |
| brazier_glow_wet | add | brazier | 8 | brazier_glow |
| puddle_rings | normal | | 6, fps 6 | none; `"rain_only": true` |

Contract with a wetness w from 0 to 1 (this is what `wet.composite()` does):

1. plate = dry * (1 - w) + wet * w.
2. normal entries without `wet`: as now. Normal entries with `wet`: drawn over them with alpha * w.
   `puddle_rings` only while rain falls.
3. grade, then emissive as now.
4. add entries: a wet twin times w, its dry entry times (1 - w), others as now.

`layers/puddles.png` is not used by these patches. It is there for splashes and for reflections drawn live.

## Not done

- The matte's missing grey puddle parts.
- Rain rings in the other puddles (one crop only).
- A wet plate for the harbour scene.
- I saw the loops as frame sheets, not playing.
