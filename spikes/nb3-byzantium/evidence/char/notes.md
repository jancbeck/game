# Character: painted walk and idle, and a live 3D figure

44 calls, 3.01 USD (names `char_*`). Scripts: `char_mannequin.py` (poses), `char_run.py` (painting),
`char_retake.py` (one retake by rule), `char_sprites.py` (measuring and cutting), `char_evidence.py`.
Prompt: `prompts/char_head.txt` plus a view text and a leg text written per frame by `char_run.py`.

## 2D sprites

- The mannequin is posed through 8 walk phases and one stand, for front, back, left, right, at 38
  degrees. Every frame is painted over its own mannequin. Character reference in another view,
  garment sides named as picture sides.
- **The legs alternate.** Test: is there a painted boot where each mannequin foot is? 31 of 32 walk
  frames pass with a hit of 0.85 to 1.0 on both feet. One fails: `left_w2`, where the lifted far foot
  is painted on the ground (two takes, both wrong).
- **Camera:** feet follow the mannequin, so the view is 38 degrees by construction. The lowest point
  of the figure is within 10 px of the mannequin's (of 1152) in 29 of 32 frames.
- **Size:** painted height against mannequin height is 1.02 to 1.03 (front), 0.99 to 1.03 (back),
  1.03 to 1.07 (left), 1.02 to 1.05 (right). The head is painted a little taller than the sphere.
- **Same man:** yes in all 36 frames. Cloak folds differ a little between frames, which shows as a
  light flicker when it plays. Back frame 7 drapes the cloak across both shoulders.
- **Retakes by rule** (boot at each foot, lowest point within 20 px, cloak on the same side as the
  other frames): 8 frames repainted once, 6 got better and were kept.
- **Idle:** one painted standing frame per view. The breath is a warp of the upper body (2.2 % taller,
  2 % wider, nothing moves below the belt), 8 frames. At game size that is about 1 px. Four separately
  painted idle frames would flicker more than they breathe.
- **Cutting:** one scale (126.62 px per metre) and one window (168 x 236) for all 64 files, ground
  point at (84, 204) in each. Nothing jumps between frames or views.
- **Stride:** 1.428 m per 8-frame cycle. The page should pick the frame from the distance walked.
- Cost: 0.068 USD and about 30 s per frame. A full four-view walk is 2.2 USD.
- I looked at all frames as strips. I could not watch the loops play.

## 3D figure

- `page/char3d.js` with three.js r160 as local files in `page/vendor/` (MIT licence text beside them).
- It draws a jointed figure built from primitives with a coded walk and a breathing stand, by the
  game's camera, into a 200 x 240 canvas with the ground point at (100, 215). Measured: head top at
  row 108, as it must be for 1.8 m.
- If `page/figure/character.glb` exists, it is loaded instead (clips whose names contain "walk" and
  "idle", scaled to 1.8 m, held in place if the clip travels). **This path has not been run**: the
  old game's `player.glb` (1.0 MB, clips idle, talk, walk) is on the Mac only.
- No CC0 model was downloaded: the user's own figure exists, so the stand-in only has to bridge.
- WebGL ran here with a software renderer. Without WebGL `Char3D.ready` gives false.

## 2D against 3D

- The painted man looks far better than the primitive stand-in and matches the plate.
- Painted: 4 directions, 8 frames, no in-betweens, every new action is a new set of paintings
  (about 0.07 USD a frame, plus retakes). Turning snaps by 90 degrees.
- 3D: any direction, smooth, new actions are clips. Its look depends on the model and its texture.
