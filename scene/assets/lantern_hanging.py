"""Lantern on a wall bracket: origin at the mount point on the wall, the arm sticks out toward -Y.

Same model as lantern.py with the hanging variant forced, so a plan entry does not depend on the
rng seed. Put it under "mounted" with the usual rot_z.
"""

from . import lantern

LIGHTS = lantern.LIGHTS_HANGING


def build(kit, mats, rng):
    return lantern.build(kit, mats, rng, hanging=True)
