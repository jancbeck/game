"""Mesh gathering for the stable and the forge: many small boxes and domes merged into one object.

A shingle roof has hundreds of pieces, so one object per piece would be slow to build and to
render. `Mesh` collects boxes in prop space (optionally through a `frame` matrix, for pieces laid
on a sloped plane) and `finish` makes one object whose origin is its bounding-box center, so the
wood shader's grain and size estimates stay correct.

Not a prop module: the leading underscore keeps it out of assets.available().
"""

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

_DEG = 0.017453292519943295


def frame(origin, u, v, n):
    """Matrix that maps a plane space (u, v, n axes) to prop space with `origin` as its zero."""
    m = Matrix((u, v, n)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


class Mesh:
    def __init__(self):
        self.bm = bmesh.new()

    def box(self, size, loc, rot_deg=(0, 0, 0), xform=None):
        geom = bmesh.ops.create_cube(self.bm, size=1.0)
        m = (Matrix.Translation(loc) @ Euler([a * _DEG for a in rot_deg]).to_matrix().to_4x4()
             @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
        if xform is not None:
            m = xform @ m
        bmesh.ops.transform(self.bm, matrix=m, verts=geom["verts"])

    def dome(self, loc, radii, rng, jitter=0.25, xform=None):
        """Lumpy half-ellipsoid resting on `loc`: moss cushions."""
        geom = bmesh.ops.create_icosphere(self.bm, subdivisions=2, radius=1.0)
        verts = geom["verts"]
        for v in verts:
            k = 1.0 + rng.uniform(-jitter, jitter)
            v.co = Vector((v.co.x * radii[0] * k, v.co.y * radii[1] * k, v.co.z * radii[2] * k)) + Vector(loc)
        low = [v for v in verts if v.co.z < loc[2] - 0.15 * radii[2]]
        bmesh.ops.delete(self.bm, geom=low, context="VERTS")
        if xform is not None:
            bmesh.ops.transform(self.bm, matrix=xform, verts=[v for v in verts if v.is_valid])

    def finish(self, name, mat, parent, bevel=0.0, smooth=False):
        bm = self.bm
        if not bm.verts:
            bm.free()
            return None
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        lo = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts),
                     min(v.co.z for v in bm.verts)))
        hi = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts),
                     max(v.co.z for v in bm.verts)))
        c = (lo + hi) / 2
        bmesh.ops.translate(bm, vec=-c, verts=bm.verts)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        ob.location = c
        if mat is not None:
            me.materials.append(mat)
        ob.parent = parent
        for p in me.polygons:
            p.use_smooth = smooth
        if bevel:
            mod = ob.modifiers.new("bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 1
            mod.limit_method = "ANGLE"
        return ob
