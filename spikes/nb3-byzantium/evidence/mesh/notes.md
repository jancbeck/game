# Track MESH: a painted prop turned into a 3D model

Date: 2026-12-10. Run on the Mac (Apple Silicon, 32 GB), folder `spikes/nb3-mesh/` in the Mac's
copy of the project. The scripts are there, not in the cloud copy: `cut.py` (cutouts),
`tsr_run.py` (image to mesh), `register.py` (fit and shadow test).

## Model

- **Wanted: TRELLIS.2**, because its MLX tool is still installed in the Mac's `.venv`. Its
  weights were gone. The download is 15 GB, more than the 11 GB noted before and over my 12 GB
  limit. It then could not run: its two helper models (DINOv3, RMBG-2.0) are gated on Hugging
  Face and the Mac's account is refused ("requires approval"). I did not go around the gate.
  The 15 GB stay in `spikes/nb3-mesh/weights/trellis2`; with access to the two models it can run.
- **Used: TripoSR** ([code](https://github.com/VAST-AI-Research/TripoSR),
  [weights](https://huggingface.co/stabilityai/TripoSR), MIT, not gated). 1.7 GB of weights plus a
  torch environment in `spikes/nb3-mesh/venv`. Its C++ marching cubes was replaced by
  scikit-image, so nothing had to be compiled.
- Speed: 3.4 to 4.6 s per prop on the Mac's GPU, 19 s for three with loading.
- The folder on the Mac holds 18 GB now.

## Input

Cart, fountain and tree cut from the shadowless plate through their layer mattes, 768 px square.

## Fit to the matte

`register.py` tries 4000 evenly spread rotations, fits scale and ground position from the
outline, refines the best, and scores the overlap (IoU) of the mesh's outline with the matte in
the game camera (38 degrees, yaw 11, 73 px per metre).

| Prop | Best IoU | Height the fit implies | Box model height | Ground point off by | Verdict |
|---|---|---|---|---|---|
| Tree | 0.82 | 6.1 m | 6.4 m | 0.5 m | Fits. Crown outline is ragged where the matte is leafy |
| Fountain | 0.97 with no rule, 0.88 held to the box height | 5.8 m, then 3.0 m | 2.3 m | 2.1 m | Wrong pose. See below |
| Cart | 0.80 | 2.5 to 2.9 m | 1.3 m | 1 m | Wrong shape. No rotation at all fits at the right height |

What goes wrong:

- **The picture is taken from 38 degrees above and the model does not know that.** The fountain
  comes out as a good disc with a column, but leaning about 45 degrees
  (`02_fountain_fit_outline.jpg`). A leaning disc and a flat disc seen from above have the same
  outline, so the outline cannot pick the right pose. Held to the box model's height the fit is
  still a leaning disc.
- **Depth is guessed too fat.** The cart's mesh is 2.4 m thick where a cart is 1.4 m wide and
  1.3 m high. It has a body, a wheel and both shafts, so the parts are right and the
  proportions are not.
- The tree works because a tree is roughly round from every side.

## Shadows (afternoon sun, 245 degrees, 45 degrees high)

Overlap of the ground shadow with the shadow painted in `sun_polish_afternoon`, around the prop:

| Prop | Mesh shadow | Box model shadow |
|---|---|---|
| Tree | 0.68 | 0.84 |
| Fountain | 0.07 | 0.55 |
| Cart | 0.14 | 0.37 |

- Tree (`01_*.jpg`): the mesh's shadow lies in the right place and has a leafy edge, which the
  box model's stacked discs do not have. It is 0.5 m off and a bit small.
- Fountain (`03_*.jpg`): the mesh's shadow is a large ring far outside the rim. Useless.
- Cart (`04_*.jpg`): the mesh's shadow has the two shafts, which is nice, but it is twice too long.
- The painted shadow is a soft thing and my mask of it is a threshold, so read these numbers as
  rough. The pictures say the same.

## Answer

For collisions: no. The walk area needs the foot of the prop on the ground, and that is exactly
what these meshes get wrong (lean, thickness, ground point 0.5 to 2 m off). Boxes plus the matte
do it better and cost nothing.

For shadows: no for built things (fountain, cart), where a box is closer to the truth. Maybe for
trees and bushes, where the mesh gives a ragged shadow edge for 4 seconds of work. The same
ragged edge can be had with no model at all by casting the layer matte as a flat cut-out turned
to the sun, which is how the figure's shadow is already made.

Not tested: TRELLIS.2 (gated helpers), a model that is told the camera (none of the small ones
take an elevation), and a two-step fit that first removes the lean with the known 38 degrees.
The last one is the cheapest next try if this is picked up again.

Delivered: `page/geo/mesh_tree.json` (1993 triangles, world metres, 109 kB).

## Sources

- TripoSR code: https://github.com/VAST-AI-Research/TripoSR
- TripoSR weights: https://huggingface.co/stabilityai/TripoSR
- TRELLIS.2 weights: https://huggingface.co/microsoft/TRELLIS.2-4B
- Gated helpers: https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m and https://huggingface.co/briaai/RMBG-2.0
- Numbers: `out/*_fit.json` on the Mac, printed by `register.py`.
