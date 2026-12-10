# Things that move in the picture

> Older pipeline (first harbour in Godot, stopped 2026-12-06). The current method takes depth and walk area from a box model and paints loops as flipbooks: see `painted-scene-pipeline` and `painted-loops-and-weather`. Read this file only when working on `game/locations/harbour`.

A tree in the wind, washing, a banner, a fountain and the harbour's water are clips from a
video model, shown frame by frame in place of the painting. The user accepted the tree, the
banner and the water. Never move, warp or displace painted pixels to fake motion, also not
with optical flow taken from a clip: it does not look real.

## Steps

1. Crop the object from the noon plate at twice the size
   (`concept-art/harbour/v8/up2/2_noon.png`), longest side 1280, into
   `concept-art/harbour/anim/in/`.
2. Write a prompt in `concept-art/harbour/anim/prompts/`: locked camera, what moves and how,
   what stays still, the last frame returns to the first.
3. `.venv/bin/python concept-art/harbour/anim/scripts/seedance.py <name> <prompt.txt> <crop.png> --last <crop.png>`
   (Seedance 2.5, 6 s; 720p is about 1.40 USD, `--res 1080p` about 3 USD; needs the sandbox off).
4. `.venv/bin/python scripts/painted_motion.py <id> <clip.mp4> --box x0 y0 x1 y1` slides the
   clip onto the plate and cuts 72 frames at 12 fps into `build/harbour/motion/<id>/`. Look at
   `check.jpg`: the plate, a frame as the game shows it, the mask and the silhouette.
5. Add the id to `MOTION` in `scripts/harbour_assemble.py`, assemble, run the occlusion check.

The accepted takes are in `concept-art/harbour/anim/raw/`: `tree_v9`, `washing_v8`,
`banner_v11`, `fountain_v9`, `water_v12`.

## What the cutter does, and why

- **The frames replace the whole painted object.** The clip's banner hangs a little
  differently from the painted one. If the frames cover only what moves, the painted one shows
  under it. The mask is every painted object of which a quarter moves, plus all that moves,
  grown by 10 px. `--at x y` names the objects by a point; `--cover x0 y0 x1 y1` gives a rect
  when the object map has the object merged into a wall.
- **The object's painted shadow is part of the object.** A banner's shadow on the wall stays
  behind as a second, still banner when only the cloth is replaced. Draw `--cover` around
  cloth and shadow.
- **Never two frames at once.** The game mixes two frames only where they are nearly alike.
  Where an edge has moved it switches from one frame to the next at half time (`moving()` in
  `background.gdshader`). A plain cross-fade shows every moving edge twice.
- **The moving outline hides the figure.** `sil.png` is every pixel the object covers in any
  frame. The assemble step gives those pixels the object's depth.
- **Colour.** The clip drifts in colour. The drift is measured in the parts that stand still
  and taken out.
- **One clip for every hour.** The game multiplies a frame by the current hour's light over
  the noon light (`ref.png`), both averaged over 4 px. A wider average makes white cloth glow
  at night.
- **Large regions** such as water: `--mask <png>` gives the region. Keep the frames at the
  picture's size and ask for the clip at 1080p: water stored smaller (`--scale`) is a blurred
  patch between sharp quays. With a `water` clip the game's own water effect is off.

## How much motion

A normal day has a faint breeze. Ask the model for less than feels natural to write.

- Tree: "The air is almost still. Here and there a small cluster of leaves at the edge of the
  crown stirs and settles again. The crown as a whole does not sway, the branches and the
  trunk stand completely still, most of the foliage is at rest at any moment."
  (`prompts/tree_v3.txt`). "A steady breeze, twigs sway in gusts" makes the whole tree shake.
- Cloth: "sway gently, lower hems flutter softly" (`prompts/washing_v1.txt`).
- Water: many small wind waves across the whole surface, and no foam at all: "The water stays
  dark green everywhere and never turns white: no foam, no spray, no white lines"
  (`prompts/water_v4.txt`). Any foam the prompt allows becomes one white line along the whole
  quay wall.
- Fountain: thin trickles from the bowl, rings of ripples in the basin
  (`prompts/fountain_v1.txt`).

`painted_motion.py` prints the mean change between frames (of 255). The assemble step stops
above 3.0 for every object but water and fountain: a tree that shakes measures 4.2, a calm
tree 1.5, the washing 2.5.

## Open defects

- The fountain's top bowl glows blue at night: the clip shows water where the plate has a
  stone cap.
- The washing line moves well but plays wrongly, because the figure cannot pass under it (see
  [depth-and-walk.md](depth-and-walk.md)).
