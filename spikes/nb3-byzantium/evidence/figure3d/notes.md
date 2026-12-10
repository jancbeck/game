# The painted man as a rigged 3D figure

Result: `page/figure/character.glb` (0.9 MB, 6464 triangles, 23 bones, one 1024 px texture) with clips
`idle` (5.9 s), `talk` (7.0 s), `walk` (0.875 s, in place, 1.27 m per cycle) and `pickup` (1.6 s).
`page/char3d.js` loads it and plays the clip named by the state. Facts for the page are in
`page/figure/character.json`. Build: `python3 fig3d_build.py` (needs `pip install bpy`), about 20 s.

## How it was made

1. Three reference views by Nano Banana 3 (front, back, left side, A-pose, flat light): 3 calls,
   0.15 USD, 12 to 19 s each. Front and back came out with the same outline.
2. Image to 3D with TripoSR on the container's CPU (18 s): not usable. The mesh lies on its side,
   the tunic is a slab, colour is washed out. See picture 6.
3. What is used instead: the old game's commander figure (`out/figure_src/commander.glb`, not in
   git) gives the skeleton, the skin weights and the motion-capture clips. A warp that follows the
   skeleton moves every vertex and joint from where it is in the commander to where the same joint
   is in the front painting (15 joint positions read off the painting by eye, in `JOINT_PX` in
   `fig3d_build.py`). The body takes the painted man's stocky proportions: legs 0.84 as long, larger head.
4. The three paintings are projected onto the warped body as its texture. The tall boot shafts of
   the commander are taken in to a bare calf.
5. The cloak is a second skin 2 to 5 cm off the body over every face the paintings show as teal.
6. `pickup` is made by script: pelvis down and back, spine bent, knees solved so the feet stay
   planted, right hand to a point on the ground 46 cm in front.

## What looks wrong

- This is a re-dressed body from the old game, with the paintings on it. The clothes are paint on
  a body, with only the cloak and the tunic skirt as shapes of their own.
- The cloak is smaller than in the painted sprites, sticks to the back and does not swing. It
  slides onto the neck in the pick-up.
- Sides of arms, legs and trunk get stretched paint where the front and back paintings meet.
- Walk: the arms swing wide and the forward hand turns palm up (this is in the motion capture; the
  changed arm angle makes it stronger). The skirt has no cloth fit any more (the old figure had one
  per walk frame), so a knee can poke through it.
- Pick-up: both arms reach forward; the left was meant to rest on the knee.
- No shape for the belt end or the brooch; hair is the commander's hair shape painted dark.
- The joints were placed by eye. A second character needs the same 15 points again.

## What would make it better, and what that needs from you

- A real image-to-3D model for the body and clothes (cloak, sleeves, hem as true shapes), then the
  same skeleton and clips by weight transfer. Candidates: TRELLIS.2 or Hunyuan3D 2 on the Mac's GPU.
  TRELLIS.2 needs your Hugging Face account to accept two gated models: `facebook/dinov3-vitl16-pretrain-lvd1689m`
  and `briaai/RMBG-2.0` (open each model page while logged in, press "Agree and access"), and a
  token on the Mac (`hf auth login`). Its 15 GB of weights are already in `spikes/nb3-mesh/` on the Mac.
  Then: run TRELLIS.2 on `out/fig3d_front_0.png` (plus back and side as extra views), and bring the
  mesh here. Moving files from the Mac to this session is the open problem: the routes through git
  objects were blocked twice, so the file would have to be dropped into the chat as you did with the figures.
- The player figure of the old game (`player.glb`) did not arrive; the commander was used. Any of
  the three that arrived would do, the clips are the same kind.

## Spend and time

Nano Banana 3: 3 calls, 0.15 USD. Container CPU only, no GPU. Build 20 s, TripoSR 18 s.
