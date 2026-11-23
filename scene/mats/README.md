# Material overrides

A file `<key>.py` here replaces the built-in recipe for that key in
[../materials.py](../materials.py). Keys are those in `SPECS`.

```python
def build(mat, nt, bsdf):
    """mat: bpy Material; nt: its node tree; bsdf: its Principled BSDF node."""
```

The node-building helpers in `materials.py` (`_obj_coords`, `_noise`, `_ramp`,
`_map`, `_bump`) can be imported with `from materials import _noise, ...`,
because `scene/` is on `sys.path` during a build. Object coordinates are in
meters, since kit.py keeps object scale at 1. A recipe that depends on the layout of the place
reads the current location's plan with `location.plan()`.

## Scanned textures

Wood (`_wood.py`), `stone_wall.py` and `iron.py` layer scanned CC0 texture sets from
[Poly Haven](https://polyhaven.com) under their procedural weathering. The files are not in
git; `python3 scripts/fetch_textures.py` downloads them into `scene/textures/`. The projection
helpers are in [_scan.py](_scan.py).
