"""Beehive bread oven of a garrison kitchen: a stone platform with a dome, mouth toward the room.

The oven is the cookhouse's (assets/_shed_hearth.oven) with its own warm light. Origin: the oven's
footprint is centered at x = 0.62 and y = -0.36 of the prop frame, so place the root 0.62 m west
and 0.36 m south of where the oven's center goes. The mouth faces -Y, the back of the platform
is at about y = +0.06, so a root 0.1 m in front of a south-facing wall puts the oven against it.
"""

from . import _lights
from . import _shed_hearth as hearth

LIGHTS = []
LIGHT = dict(pos=(0.62, -0.7, 0.98), color=(1.0, 0.3, 0.05), watts=26.0, radius=0.1, specular=0.2, reach=4.5)


def build(kit, mats, rng):
    root = kit.group("kitchen_oven")
    _lights.add(root, "kitchen_oven", **LIGHT)
    hearth.oven(kit, mats, rng, root)
    return root
