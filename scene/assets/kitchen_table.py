"""Work table of a garrison kitchen with two stools: bread, a board and cleaver, bowls, a pot.

The table is the cookhouse's (assets/_shed_props.work_table, 1.3 x 0.8 m, top at 0.9 m), moved so
that its center is the prop's origin. Its long side runs along X. One stool stands at each long side.
"""

import bpy

from . import _shed_props as props

LIGHTS = []
CENTER = (0.8, 0.75)     # center of the table in work_table's own frame


def build(kit, mats, rng):
    root = kit.group("kitchen_table")
    props.work_table(kit, mats, rng, root)
    inner = next(ob for ob in root.children if ob.name.startswith("work_table"))
    inner.location = (1.95 - CENTER[0], 0.05 - CENTER[1], 0.0)
    props.stool(kit, mats, rng, root, "stool_a", -0.15, -0.72)
    props.stool(kit, mats, rng, root, "stool_b", 0.55, 0.78)
    return root
