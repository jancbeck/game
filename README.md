# Screenshot → 3D scene loop

Rebuilds [ref/courtyard.webp](ref/courtyard.webp), an AI-generated isometric
castle courtyard, as a 3D scene in Blender. Each iteration renders the scene
from a camera matched to the reference and scores how close it is. The goal
and art direction are in [DIRECTION.md](DIRECTION.md).

The reference is art direction, not ground truth. Where the AI image makes no
physical sense, the scene follows what a real castle would be, for example:

- one height for every curtain wall;
- a closed, plausible floor plan;
- props sized so a 1.8 m person fits them.

The work runs in two phases, the way a 3D artist works:

1. **Blockout.** Procedural geometry, the camera matched to the reference, and
   scale checked against human figures.
2. **Look.** A shared set of 12 materials, lighting and post-processing.

## Run one iteration

```bash
scripts/iterate.sh
```

This builds the scene, saves `scene/courtyard.blend`, and renders four views.
The main view is path-traced in Cycles (about 15–20 min on an M1 Pro); the
three check views use the EEVEE preview in `scene/layout_preview.json` (about
2 min each):

| File | Shows |
|------|-------|
| `renders/iter_NNN.png` | The reference camera; scored against the reference |
| `renders/iter_NNN_scale.png` | The same, with 1.8 m cyan figures |
| `renders/iter_NNN_plan.png` | Top-down floor plan |
| `renders/iter_NNN_eye.png` | Eye level from the courtyard, looking at the gate |

The compare step then writes:

- `renders/compare_iter_NNN.png`: reference | render | difference.
- `renders/blend_iter_NNN.png`: a 50/50 overlay, the quickest alignment check.
- `renders/iter_NNN.scores.txt` with two scores:
  - `edges` measures geometry (1 = same outlines). It drops wherever realism
    deliberately departs from the reference.
  - `MAE` measures color (0 = identical).

Blender needs the Metal GPU, so run it outside the Claude Code sandbox.

The wood, stone and iron materials use scanned Poly Haven textures (CC0) in
`scene/textures/`, which is not in git. Fetch them once per machine:

```bash
python3 scripts/fetch_textures.py
```

For a quick look test at the same framing, copy `scene/layout.json`, set
`render.percent` to 50 and pass the copy with `--layout`. `--passes` also
writes depth, normal and mist to `<out>.passes.exr` for compositing real-time
objects over the still.

### Orbit video

```bash
scripts/orbit.sh
```

The main camera turns 360° about the courtyard centre and comes back to its
start, with eased motion and a slight drift. It renders 480 frames at 24 fps
with the EEVEE preview look to `renders/orbit/`, then encodes
`renders/orbit.mp4` with a soundtrack mixed from the Stable Audio 3 clips.
`scripts/orbit.sh --frames 25 --even-yaw --res 768 512` is a quick preview.

```mermaid
flowchart LR
    P["scene/plan.json<br/>castle in meters"] --> B["scene/build_scene.py"]
    T["scene/trace.json<br/>camera matched to reference"] --> B
    L["scene/layout.json<br/>light, exposure"] --> B
    A["scene/assets/*.py<br/>procedural props"] --> B
    M["scene/materials.py<br/>12 shared materials"] --> B
    B --> R["renders/iter_NNN*.png<br/>ref, scale, plan, eye"]
    R --> C["scripts/compare.py<br/>edges + MAE"]
    C -->|edit plan, materials| P
```

## The plan

[scene/plan.json](scene/plan.json) is the castle in meters: X east, Y north,
Z up.

**Levels.** The courtyard floor is z = 0. It is a raised inner ward over a
lower ward at z = -3, and a crenellated parapet runs along its south edge.

**Heights.**

| Part | Height |
|------|--------|
| Curtain walls | 6 m |
| Corner towers | 8.5 m |
| Gatehouse | 7.5 m |

**Sections.**

| Section | Holds |
|---------|-------|
| `blocks` | Masonry boxes, given as center and size or as `from`/`to` with a thickness. Each has battlements on the chosen edges. `cut_gate` cuts an arched opening. |
| `platform` | The courtyard floor polygon |
| `props` | Floor props: position, rotation and scale |
| `mounted` | Torches and banners, given as an explicit point on a wall face |
| `crows` | Perch points |
| `humans` | Scale figures, rendered only with `--check-scale` |

**Camera.** [scene/trace.json](scene/trace.json) holds the orthographic camera
matched to the reference: vertical edges stay vertical and parallel wall edges
stay parallel. Its settings:

- **Elevation 38°:** from the barrel lid ellipse.
- **Yaw 11°:** from the slope of the gatehouse.
- **70 px/m:** from barrels, crates and the cart wheel.

**Departures from the reference.** The reference draws the gate oversized and
the front walls low. In the scene the gate is a real 3 m gate. The front is a
6 m curtain on the south-east plus the inner ward's parapet. The towers stand
only at the back, so they don't hide the courtyard from this camera.

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/build_scene.py -- \
  --view eye --check-scale --out renders/check.png
```

## Props

Each prop is a module `scene/assets/<name>.py` with
`build(kit, mats, rng) -> root`. The contract is in
[scene/assets/\_\_init\_\_.py](scene/assets/__init__.py). Modules use the
helpers in [scene/kit.py](scene/kit.py) and only the materials in
[scene/materials.py](scene/materials.py). A key like `barrel#2` places
another instance of a module.

Preview one prop alone, or every material as a swatch:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/prop_preview.py -- gallows
/Applications/Blender.app/Contents/MacOS/Blender --background --python scene/prop_preview.py -- --swatches
```

Props are independent files, so subagents can model them in parallel.

## Look

[scene/layout.json](scene/layout.json) holds the lighting and the
post-processing.

| Part | Setup |
|------|-------|
| Moonlight | A cool sun from high in the north-west, so faces toward the camera stay dark and the torch pools read |
| Sky light | The world's blue-hour gradient lights the scene; Cycles occludes it, so corners, eaves and wall feet go dark naturally |
| Fire light | Each fire prop declares point lights (`LIGHTS`), scaled by `prop_light_scale`. Flame meshes cast no shadow, otherwise they would block their own light. |
| Renderer | Cycles on the Metal GPU, denoised, for the main still; EEVEE with raytracing for previews and video |
| Post-processing | In the compositor: bloom, a lift/gamma/gain grade and a vignette. The Kuwahara filter is still available (`post.kuwahara`) but off. |

Materials are the twelve keys in [scene/materials.py](scene/materials.py). A
file `scene/mats/<key>.py` replaces the built-in recipe for that key, so each
material is developed in its own file (see
[scene/mats/README.md](scene/mats/README.md)).

## Known issues

- **Rain streaks** are quads facing the reference camera; the orbit script
  rebuilds them every frame for the moving camera.
- **Coplanar solids:** Cycles shades a face that lies inside another solid as
  black. Blocks of the same height that meet get an `h_offset` of a few mm.
- **Hidden from the main camera:** the stable and most of the forge stand
  behind the south-east curtain; check them in the plan and eye views.
- **Shadow budget:** every point light uses EEVEE shadow tiles. Watch for
  "Shadow buffer full" and raise `shadow_pool_size` in `render()` or drop a
  light.
- **Static only:** nothing is animated except the smoke noise, which follows
  scene time. There are no colliders.

## Generated meshes (TRELLIS.2)

`scripts/gen_prop.sh <name>` turns `props/crops/<name>_rgba.png` into
`props/meshes/<name>.glb` with TRELLIS.2 on MLX. It takes 5–9 min per prop on
an M1 Pro, and the meshes come out dark and noisy, so `build_scene.py` does not
use them. Keep this route for a hero prop that procedural modeling cannot
reach.

- `scripts/crop_props.py` cuts crops from [props/crops.json](props/crops.json).
- `scripts/mask_props.py` adds alpha mattes with rembg. TRELLIS.2 then skips
  its own background remover, whose bundled checkpoint does not load.

## Timings

[timings.csv](timings.csv) logs every slow step with its estimate and the
measured time. `iterate.sh` and `gen_prop.sh` append to it.

## Stack

- Python 3.13 venv at `.venv`, managed by uv, with its cache in `.uv-cache/`.
- [mlx-spatial](https://github.com/appautomaton/mlx-spatial), installed from
  the GitHub main tarball. The PyPI 0.0.3 release does not match the weights.
- Weights:
  - `weights/trellis2/` is the `appautomaton/trellis2-mlx-8bit` bundle
    (11 GB). It includes RMBG, which is licensed for non-commercial use only.
  - `weights/u2net/` holds the rembg models.
- Blender 5.2 at `/Applications/Blender.app`.
- `huggingface_hub` fails inside the sandbox with `OSStatus -26276`
  (system TLS). Download with plain `curl` from
  `huggingface.co/<repo>/resolve/main/<file>` instead.
