# Painted light on one shadowless plate

Date: 2026-12-10. Code: `light.py`. 5 calls, 0.33 USD (`lite_` rows in `ledger.csv`), 13 to 30 s each.
Everything is on the inn corner and on `page/img/plate_flat.jpg`.

## Method (the same for every light)

1. **Body.** Masked edit of a 640 x 512 daylight crop, sent at 2x: paint the unlit object inside a box.
2. **Off.** That crop times the fixed dusk rule (0.35, 0.42, 0.62).
3. **On.** One edit of "off": "light it, change nothing else". No mask.
4. **Light** = max(0, on - off), gated by a blurred threshold (7 to 20 of 255). This is the "add" patch.
5. **Emissive** = the flame-bright, warm pixels of "on" inside the object's box, with their own alpha.
6. **Loop.** "On" tiled 4 x 2 as input, one call, each cell differenced against "off".

The difference is taken in the picture's own numbers (sRGB), not in linear light. Reason: a page
that adds the patch with plain addition then gets back the painted "on" exactly at dusk.

## Results

| | Lantern by the upper door | Brazier with puddle |
|---|---|---|
| Body edit: shift against the plate | 0.0 px | 0.0 px |
| On against off: shift | 0.00, 0.01 px | 0.04, -0.01 px |
| Change far from the light (mean of 255) | 1.7 | 2.0 |
| Share of the crop that gets light | 4 % | 11.5 % |
| Loop cells against "on": shift | no loop | 0.0 px in all 8 cells |
| Cost | 0.12 USD | 0.21 USD |

- The model lit the lamp and the fire and left the rest alone. No edges show in the light patches.
- The puddle got the flame's reflection as broken orange streaks without being asked twice.
- The tiled sheet gave 8 different flame shapes at 0 px shift. The motion is not ordered, which is
  right for fire. I saw the frames side by side; I could not watch the loop play.
- In daylight the flame patch carries a faint orange haze around the basket. It is small.
- The lantern has no flicker (one frame).

## Old loops on the flat plate

- Rule now in `light.py`: a loop that belongs to a layer has its mask cut by that layer's matte,
  grown 3 px. The tree mask went from 53134 to 48140 px; the lost 9 % was ground under the tree,
  where the fallen leaves flickered. The fountain mask did not change.
- Each frame is shifted by the low-passed colour difference between the flat plate and the loop's
  mean frame. Mean difference inside the mask: fountain 10.9 to 9.1, tree 13.6 to 12.9. Most of what
  remains is the motion itself. At 1:1 I see no seam on the flat plate.

## Entries in `page/anim/anim.json`

| Name | Blend | Group | Frames | Note |
|---|---|---|---|---|
| fountain | normal | | 6 | layer fountain |
| tree | normal | | 8 | layer tree |
| lamp_body | normal | | 1 | mask.png |
| lamp_flame | emissive | lamps | 1 | PNG with alpha |
| lamp_glow | add | lamps | 1 | |
| brazier_body | normal | | 1 | solid_box [-4.9, -3.9, 1.5, 2.4, 1.1] |
| brazier_puddle | normal | | 1 | |
| brazier_flame | emissive | brazier | 8 | PNG with alpha |
| brazier_glow | add | brazier | 8 | firelight and puddle reflection together |

## For the page

- Emissive frames are PNG with their own alpha (one mask per entry cannot follow a flame).
- Draw emissive and add patches before the figure, or a figure in front of the brazier is covered.
  The figure itself gets no light from these patches.
- At night the add patch is dimmer than painted, because it was differenced against dusk.

## Not done

- A second take of any light. One run each.
- A lantern that flickers, and a light inside a window.
