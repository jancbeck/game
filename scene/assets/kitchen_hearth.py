"""Open hearth of a garrison kitchen, against a wall, under a masonry hood and a chimney stack.

Origin: center of the hearth on the wall face at floor level. The wall face is the XZ plane at y = 0
and the wall (at least 0.8 m thick) lies toward +Y; the room is toward -Y. Place it with rot_z 0
against a wall that faces south.

- A raised stone hearth 1.9 m wide and 1.1 m deep, a hood on two jambs and a timber lintel
  that tapers into a stack. The stack climbs the wall (inside its thickness) and stands 0.8 m over a
  3.2 m wall, with a sooty crown and a plume of smoke above it.
- The fire: crossed logs on a bed of coals, four tongues of flame, an iron fireback. A cauldron
  hangs over it from the lintel on a chain; tongs and a poker lean on the right jamb.
- One warm point light, placed through _lights with a low specular so that the wall does not
  mirror it. It is the kitchen's main light.
"""

from . import _fire, _lights
from . import _shed_geo as geo
from . import _soot

LIGHTS = []
LIGHT = dict(pos=(0.0, -0.55, 0.95), color=(1.0, 0.34, 0.06), watts=170.0, radius=0.2, specular=0.25, reach=9.0)

W = 1.9                      # hearth width
DEPTH = 1.1
STACK_TOP = 4.0
FIRE = (0.0, -0.55, 0.3)     # center of the coal bed


def build(kit, mats, rng):
    root = kit.group("kitchen_hearth")
    st, wd, iron = mats["stone_wall"], mats["wood_dark"], mats["iron"]
    from .gate_door import _dressed
    cut = _dressed(st)
    embers, fire = mats["embers"], mats["fire"]
    _lights.add(root, "kitchen_hearth", **LIGHT)
    fx, fy, fz = FIRE

    kit.box("hearth_base", (W, DEPTH, 0.26), (0, -DEPTH / 2, 0.13), mat=st, bevel=0.02, parent=root)
    for n, s in enumerate((-1, 1)):
        kit.box(f"hood_jamb_{n}", (0.26, 0.28, 1.29), (s * (W / 2 + 0.06), -DEPTH + 0.14, 0.26 + 0.645), mat=st,
                bevel=0.015, parent=root)
    kit.box("hood_lintel", (W + 0.46, 0.24, 0.2), (0, -DEPTH + 0.14, 1.64), mat=wd, bevel=0.012, parent=root)
    hood = geo.Mesh()
    hood.prism(geo.rect(-W / 2 - 0.2, W / 2 + 0.2, -DEPTH - 0.02, 0.0, 1.74),
               geo.rect(-0.45, 0.45, -0.42, 0.0, 2.75))
    hood.finish("hood", st, root, bevel=0.012)
    # the stack: a shaft through the wall's thickness, cut stone bands, a corbelled crown
    kit.box("stack_shaft", (0.9, 1.17, STACK_TOP - 2.7), (0, 0.235, (STACK_TOP + 2.7) / 2), mat=st, bevel=0.012,
            parent=root)
    for n, z in enumerate((3.55, 4.05)):
        kit.box(f"stack_band_{n}", (1.0, 1.28, 0.1), (0, 0.235, z), mat=cut, bevel=0.012, parent=root)
    kit.box("stack_corbel", (1.06, 1.34, 0.14), (0, 0.235, STACK_TOP - 0.07), mat=cut, bevel=0.008, parent=root)
    kit.box("crown_front", (1.0, 0.22, 0.26), (0, -0.28, STACK_TOP + 0.13), mat=cut, bevel=0.008, parent=root)
    kit.box("crown_back", (1.0, 0.3, 0.5), (0, 0.72, STACK_TOP + 0.25), mat=cut, bevel=0.008, parent=root)
    for n, s in enumerate((-1, 1)):
        kit.box(f"crown_side_{n}", (0.26, 0.7, 0.4), (s * 0.37, 0.225, STACK_TOP + 0.2), mat=cut, bevel=0.008,
                parent=root)
    kit.box("flue_floor", (0.48, 0.66, 0.02), (0, 0.225, STACK_TOP + 0.01), mat=wd, parent=root)
    for n, (dx, w, drop) in enumerate(((-0.3, 0.08, 0.7), (-0.1, 0.1, 0.35), (0.08, 0.07, 0.9), (0.25, 0.09, 0.5))):
        kit.box(f"soot_{n}", (w, 0.012, drop), (dx, -0.43, 2.72 - drop / 2), mat=wd, parent=root)
    _soot.plume(kit, root, "wall_soot", (0.0, -0.01, 1.74), 1.5, 1.3, strength=0.7)
    # iron fireback against the wall, behind the fire
    kit.box("fireback", (1.3, 0.04, 0.8), (0, -0.03, 0.66), mat=iron, bevel=0.006, parent=root)

    # fire: crossed logs, a bed of coals, tongues of flame
    logs = geo.Mesh()
    for p0, p1 in (((-0.4, fy - 0.1, 0.32), (0.4, fy + 0.15, 0.35)), ((-0.3, fy + 0.22, 0.32), (0.34, fy - 0.12, 0.34)),
                   ((-0.06, fy - 0.17, 0.40), (0.06, fy + 0.27, 0.44))):
        logs.cyl(p0, p1, 0.055, 0.05, sides=7)
    logs.finish("hearth_logs", wd, root)
    kit.sphere("hearth_coals", 0.27, (fx, fy, fz - 0.02), scale=(1.0, 0.78, 0.3), mat=embers, segments=14, parent=root)
    for n, (dx, dy, h, r, lean) in enumerate(((-0.08, -0.02, 0.62, 0.12, (0.0, 0.14)), (0.14, 0.05, 0.5, 0.11, (0.04, 0.12)),
                                              (0.0, -0.1, 0.38, 0.09, (-0.02, 0.08)), (-0.2, 0.06, 0.3, 0.08, (-0.06, 0.1)))):
        _fire.flame(kit, fire, root, f"hearth_flame_{n}", (fx + dx, fy + dy, fz + 0.05), h, r, lean=lean,
                    twist=1.2 + n * 0.4, phase=n * 2.1)

    # cauldron on a chain from the lintel
    cx, cy = 0.0, fy
    kit.cylinder("chain_rod", 0.01, 0.34, (cx, cy, 1.38), mat=iron, segments=6, parent=root)
    for n in range(5):
        kit.torus(f"chain_link_{n}", 0.022, 0.006, (cx, cy, 1.24 - 0.065 * n), (90 * (n % 2), 90 * ((n + 1) % 2), 0),
                  iron, major_segments=10, minor_segments=4, parent=root)
    kit.cylinder("cauldron", 0.19, 0.34, (cx, cy, 0.76), mat=iron, radius_top=0.28, segments=18, bevel=0.006,
                 parent=root)
    kit.cylinder("cauldron_broth", 0.255, 0.02, (cx, cy, 0.905), mat=wd, segments=18, parent=root)
    kit.torus("cauldron_rim", 0.28, 0.016, (cx, cy, 0.93), mat=iron, major_segments=18, minor_segments=5, parent=root)
    kit.torus("cauldron_bail", 0.28, 0.008, (cx, cy, 0.93), (90, 0, 0), iron, major_segments=18, minor_segments=4,
              parent=root)
    # tongs and a poker on the right jamb, ash and charcoal on the apron
    kit.beam("poker", (0.98, -DEPTH - 0.02, 0.28), (0.97, -DEPTH + 0.2, 1.05), (0.016, 0.016), iron, parent=root)
    kit.beam("fire_tongs", (1.1, -DEPTH - 0.02, 0.28), (1.12, -DEPTH + 0.18, 1.0), (0.02, 0.012), iron, parent=root)
    ash = geo.Mesh()
    for _ in range(24):
        px, py = rng.gauss(0.0, 0.3), rng.uniform(-1.3, -DEPTH + 0.1)
        s = rng.uniform(0.015, 0.04)
        ash.box((s, s * rng.uniform(0.6, 1.3), s * 0.6), (px, py, 0.01 + s * 0.25),
                (rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 180)))
    ash.finish("hearth_ash", iron, root)

    # smoke over the crown, blown east like the other fires, and three sparks that rise with it
    top = (0.0, 0.225, STACK_TOP + 0.5)
    _fire.smoke(kit, mats["smoke"], root, "chimney_smoke", base=top, rise=1.8, drift=2.2, r0=0.3, r1=1.4,
                density=1.5, seed=rng.uniform(0, 50))
    _fire.sparks(kit, mats["embers"], root, "chimney_sparks", rng, 3, (0.0, 0.225, STACK_TOP + 0.4), 1.6, 0.08,
                 (0.9, 0.2), 0.035)
    return root
