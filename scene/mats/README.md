# Material overrides

A file `<key>.py` here replaces the built-in recipe for that key in
[../materials.py](../materials.py). Keys are the twelve in `SPECS`.

```python
def build(mat, nt, bsdf):
    """mat: bpy Material; nt: its node tree; bsdf: its Principled BSDF node."""
```

The node-building helpers in `materials.py` (`_obj_coords`, `_noise`, `_ramp`,
`_map`, `_bump`) can be imported with `from materials import _noise, ...`,
because `scene/` is on `sys.path` during a build. Object coordinates are in
meters, since kit.py keeps object scale at 1.
