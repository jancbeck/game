"""Medieval garments cut from the surface of the body, so they fit every body shape.

Each garment is a shell: a copy of some faces of the body, pushed out along the vertex normals.
The copy keeps the body's bone weights, so a garment bends with the rig exactly where the skin
would. The skirt and the cloak hem are lofted from the waist ring and weighted from the
hips. Runs inside Blender (see build_human.py).

All heights come from the rig's own joints, so a tall or a heavy body needs no new numbers.
"""

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

WOOL_BONES = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r",
              "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "neck_01")
HAND_BONES = ("hand_l", "hand_r")


class Measures:
    """Rest-pose heights and positions taken from the rig, in metres."""

    def __init__(self, body, rig):
        b = rig.data.bones
        self.height = max(v.co.z for v in body.data.vertices)
        self.pelvis_z = b["pelvis"].head_local.z
        self.waist_z = b["spine_01"].head_local.z
        self.chest_z = b["spine_03"].head_local.z
        self.neck_z = b["neck_01"].head_local.z
        self.head_z = b["head"].head_local.z
        self.knee_z = b["calf_l"].head_local.z
        self.ankle_z = b["foot_l"].head_local.z
        # the crotch is the lowest vertex on the centre line between the legs
        centre = [v.co.z for v in body.data.vertices if abs(v.co.x) < 0.012 and 0.4 * self.height < v.co.z < self.pelvis_z]
        self.crotch_z = min(centre) if centre else self.pelvis_z - 0.1
        head_top = self.height
        lips = [v.co for v in body.data.vertices if "lips" in body.vertex_groups
                and any(g.group == body.vertex_groups["lips"].index and g.weight > 0.3 for g in v.groups)]
        self.lips_z = sum(v.z for v in lips) / len(lips) if lips else head_top - 0.185
        self.chin_z = self.lips_z - 0.065
        self.eye_z = self.lips_z + 0.072
        self.brow_z = self.lips_z + 0.105
        self.collar_z = self.chin_z - 0.045
        skull = [v.co for v in body.data.vertices if v.co.z > self.chin_z]
        ys = [v.y for v in skull]
        self.head_centre = Vector((0.0, (min(ys) + max(ys)) * 0.5, (self.chin_z + head_top) * 0.5))


def vertex_weight_sum(vertex, deform, indices):
    return sum(w for i, w in vertex[deform].items() if i in indices)


def group_indices(body, names):
    return {body.vertex_groups[n].index for n in names if n in body.vertex_groups}


def new_bm_from(body):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.layers.deform.verify()
    return bm


def keep_faces(bm, keep):
    doomed = [f for f in bm.faces if not keep(f)]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")


def face_centre(f):
    return f.calc_center_median()


def cut_z(bm, z, keep):
    """Cut the mesh with the plane z, so the edge of the garment is a clean loop; keep 'below' or 'above'."""
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, z)), plane_no=Vector((0, 0, 1)),
                           clear_inner=(keep == "above"), clear_outer=(keep == "below"))
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")


def offset(bm, amount_fn):
    """Push every vertex out along its normal by amount_fn(vertex, normal)."""
    bm.normal_update()
    moves = [(v, v.normal.copy() * amount_fn(v, v.normal)) for v in bm.verts]
    for v, d in moves:
        v.co += d


def smooth(bm, iterations=2, factor=0.5):
    for _ in range(iterations):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)


def to_object(bm, name, material=None):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def copy_groups(src, dst):
    for g in src.vertex_groups:
        dst.vertex_groups.new(name=g.name)


def tag(obj, kind, color):
    """Colour and kind of a garment, read when the mesh is merged."""
    obj["garment"] = kind
    obj["color"] = list(color)


# ---------------------------------------------------------------- garments

def tunic(body, rig, m, spec):
    """Torso, sleeves and collar, cut from the body between the neck and the hip."""
    idx = group_indices(body, WOOL_BONES)
    hand_idx = group_indices(body, HAND_BONES)
    bm = new_bm_from(body)
    deform = bm.verts.layers.deform.active

    def keep(f):
        c = face_centre(f)
        if c.z < m.pelvis_z + 0.06 and abs(c.x) < 0.30:
            return True       # the hips: the whole column, whichever bone owns the skin
        wool = sum(vertex_weight_sum(v, deform, idx) for v in f.verts) / 4.0
        hand = sum(vertex_weight_sum(v, deform, hand_idx) for v in f.verts) / 4.0
        return wool > 0.5 and hand < 0.5

    keep_faces(bm, keep)
    cut_z(bm, m.collar_z + spec.get("collar_rise", 0.0), "below")
    cut_z(bm, m.pelvis_z - 0.02, "above")
    ease = spec.get("ease", 0.016)
    sleeve_ease = spec.get("sleeve_ease", 0.012)
    offset(bm, lambda v, n: sleeve_ease if abs(v.co.x) > 0.2 else ease)
    smooth(bm, 2, 0.4)
    obj = to_object(bm, "tunic")
    copy_groups(body, obj)
    tag(obj, "tunic", spec["color"])
    return obj


def hose(body, rig, m, spec):
    bm = new_bm_from(body)
    keep_faces(bm, lambda f: abs(face_centre(f).x) < 0.30 and face_centre(f).z < m.pelvis_z)
    cut_z(bm, m.pelvis_z - 0.03, "below")
    offset(bm, lambda v, n: spec.get("ease", 0.005))
    obj = to_object(bm, "hose")
    copy_groups(body, obj)
    tag(obj, "hose", spec["color"])
    return obj


def boots(body, rig, m, spec):
    top = m.ankle_z + spec.get("height", 0.26)
    bm = new_bm_from(body)
    keep_faces(bm, lambda f: face_centre(f).z < top + 0.05 and abs(face_centre(f).x) < 0.30)
    cut_z(bm, top, "below")

    def amount(v, n):
        t = max(0.0, (v.co.z - m.ankle_z) / (top - m.ankle_z))
        flare = 0.012 * max(0.0, t - 0.75) / 0.25      # the cuff stands off the calf
        return spec.get("ease", 0.010) + flare

    offset(bm, amount)
    smooth(bm, 1, 0.3)
    obj = to_object(bm, "boots")
    copy_groups(body, obj)
    tag(obj, "boots", spec["color"])
    return obj


def skin(body, rig, m, spec):
    """What shows: head and neck above the collar, and the hands below the cuffs."""
    hand_idx = group_indices(body, HAND_BONES)
    bm = new_bm_from(body)
    deform = bm.verts.layers.deform.active
    neck_cut = m.collar_z - spec.get("neck_cut", 0.025)

    def keep(f):
        c = face_centre(f)
        if c.z > neck_cut:
            return True
        hand = sum(vertex_weight_sum(v, deform, hand_idx) for v in f.verts) / 4.0
        return hand > 0.3 and c.z < m.chest_z

    keep_faces(bm, keep)
    obj = to_object(bm, "skin")
    copy_groups(body, obj)
    obj["garment"] = "skin"
    return obj


def hood(body, rig, m, spec):
    """A hood over the back and top of the head, the face open toward -Y, and a cowl on the shoulders."""
    bm = new_bm_from(body)
    cowl_z = m.collar_z - spec.get("cowl_drop", 0.12)
    hc = m.head_centre
    open_bottom = m.chin_z - 0.012
    open_top = m.brow_z + 0.035
    zc = (open_bottom + open_top) * 0.5
    face_h = (open_top - open_bottom) * 0.5
    face_w = spec.get("face_half_width", 0.080)
    keep_faces(bm, lambda f: face_centre(f).z > cowl_z - 0.03 and abs(face_centre(f).x) < 0.30)
    cut_z(bm, cowl_z, "above")
    # shoulders end where the arms start
    for sign in (1, -1):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((sign * spec.get("cowl_half_width", 0.20), 0, 0)),
                               plane_no=Vector((sign, 0, 0)), clear_outer=True)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")

    def keep(f):
        c = face_centre(f)
        facing_front = f.normal.y < -0.15 and c.y < hc.y
        if facing_front and c.z > open_bottom - 0.02:
            nx = c.x / face_w
            nz = (c.z - zc) / face_h
            if nx * nx + nz * nz < 1.0:
                return False
        if c.z < m.collar_z + 0.01 and f.normal.y < -0.1:
            # the cowl is open in a V on the chest
            if abs(c.x) < 0.035 + (m.collar_z + 0.01 - c.z) * 0.3:
                return False
        return True

    keep_faces(bm, keep)
    head_ease = spec.get("head_ease", 0.022)
    cowl_ease = spec.get("cowl_ease", 0.040)

    def amount(v, n):
        z = v.co.z
        if z > m.collar_z + 0.03:
            back = max(0.0, v.co.y - hc.y) / 0.1
            return head_ease + 0.014 * min(1.0, back)
        t = min(1.0, (m.collar_z + 0.03 - z) / max(1e-3, (m.collar_z + 0.03 - cowl_z)))
        return head_ease + (cowl_ease - head_ease) * t

    offset(bm, amount)
    peak = spec.get("peak", 0.045)
    for v in bm.verts:
        if v.co.z > hc.z + 0.02 and v.co.y > hc.y + 0.01:
            k = min(1.0, (v.co.z - hc.z - 0.02) / 0.08) * min(1.0, (v.co.y - hc.y) / 0.08)
            v.co.y += 0.6 * peak * k
            v.co.z += 0.5 * peak * k
    smooth(bm, 2, 0.4)
    obj = to_object(bm, "hood")
    copy_groups(body, obj)
    tag(obj, "hood", spec["color"])
    return obj


def belt(body, rig, m, spec):
    z0 = m.waist_z - 0.02 + spec.get("raise", 0.0)
    z1 = z0 + spec.get("width", 0.045)
    bm = new_bm_from(body)

    def keep(f):
        c = face_centre(f)
        return z0 < c.z < z1 and abs(c.x) < 0.24

    keep_faces(bm, keep)
    offset(bm, lambda v, n: spec.get("ease", 0.028))
    obj = to_object(bm, "belt")
    copy_groups(body, obj)
    tag(obj, "belt", spec["color"])
    return obj


def smoothstep(x):
    """0 below -1, 1 above +1, smooth between."""
    t = max(0.0, min(1.0, 0.5 + 0.5 * x))
    return t * t * (3 - 2 * t)


def skirt(body, rig, m, tunic_obj, spec):
    """The tunic skirt: the tunic's hip edge extruded down in rings, with room for the legs.

    The hem swings with the thighs only partly, so the skirt is wide in front and behind: a leg that
    steps forward 0.15 m must not come through the cloth.
    """
    hem_z = spec.get("hem_z", m.knee_z + spec.get("hem_above_knee", 0.07))
    rows = spec.get("rows", 5)
    flare = spec.get("flare", 0.06)
    stride_room = spec.get("stride_room", 0.07)
    thigh_share = spec.get("thigh_share", 0.45)
    bm = bmesh.new()
    bm.from_mesh(tunic_obj.data)
    deform = bm.verts.layers.deform.verify()
    z_min = min(v.co.z for v in bm.verts if abs(v.co.x) < 0.25)
    edges = [e for e in bm.edges if e.is_boundary and all(v.co.z < z_min + 0.02 for v in e.verts)]
    ring = {v for e in edges for v in e.verts}
    centre = sum((v.co for v in ring), Vector()) / len(ring)
    centre.z = z_min
    legs = [v.co for v in body.data.vertices if hem_z - 0.05 < v.co.z < z_min and abs(v.co.x) < 0.3]

    kd = KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    body_w = {v.index: {body.vertex_groups[g.group].name: g.weight for g in v.groups} for v in body.data.vertices}
    group_index = {g.name: g.index for g in body.vertex_groups}

    skirt_faces = set()
    lower = []
    for k in range(1, rows + 1):
        t, t_prev = k / rows, (k - 1) / rows
        ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
        new_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        edges = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
        skirt_faces.update(g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace))
        z = z_min + (hem_z - z_min) * t
        for v in new_verts:
            d = Vector((v.co.x - centre.x, v.co.y - centre.y, 0.0))
            r_prev = d.length
            direction = d / r_prev if r_prev > 1e-6 else Vector((1, 0, 0))
            reach = r_prev
            for p in legs:
                if abs(p.z - z) < 0.04:
                    q = Vector((p.x - centre.x, p.y - centre.y, 0.0))
                    along = q.dot(direction)
                    if along > 0 and (q - direction * along).length < 0.08:
                        reach = max(reach, along + 0.04)
            front_back = abs(direction.y)
            r = max(r_prev + flare * (t * t - t_prev * t_prev), reach + stride_room * t * (0.4 + 0.6 * front_back))
            v.co = Vector((centre.x + direction.x * r, centre.y + direction.y * r, z))
            # the hem follows the thigh on its own side: left of the middle with the left leg, right with the
            # right, blended across the middle so the front and back do not tear
            side = smoothstep((v.co.x - centre.x) / 0.08)
            share = thigh_share * t
            for g in list(v[deform].keys()):
                del v[deform][g]
            v[deform][group_index["pelvis"]] = 1.0 - share
            v[deform][group_index["thigh_l"]] = share * side
            v[deform][group_index["thigh_r"]] = share * (1.0 - side)
        lower.extend(new_verts)
    bmesh.ops.smooth_vert(bm, verts=lower, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    bmesh.ops.smooth_vert(bm, verts=lower, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    doomed = [f for f in bm.faces if f not in skirt_faces]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = to_object(bm, "skirt")
    copy_groups(body, obj)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    tag(obj, "tunic", spec["color"])
    return obj


def hose_trim(obj, m, hem_z, boot_top):
    """Drop the part of the hose that the skirt and the boots always cover."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    cut_z(bm, hem_z + 0.12, "below")
    cut_z(bm, boot_top - 0.03, "above")
    bm.to_mesh(obj.data)
    bm.free()


def coif(body, rig, m, spec):
    """A close collar over the neck and shoulders, seen between the hood and the tunic."""
    bm = new_bm_from(body)
    keep_faces(bm, lambda f: m.collar_z - 0.10 < face_centre(f).z < m.chin_z + 0.04 and abs(face_centre(f).x) < 0.22)
    cut_z(bm, m.chin_z + 0.005, "below")
    cut_z(bm, m.collar_z - 0.10, "above")
    for sign in (1, -1):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((sign * 0.19, 0, 0)), plane_no=Vector((sign, 0, 0)),
                               clear_outer=True)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    offset(bm, lambda v, n: spec.get("ease", 0.024) + (0.012 if v.co.z < m.collar_z else 0.0))
    smooth(bm, 2, 0.4)
    obj = to_object(bm, "coif")
    copy_groups(body, obj)
    tag(obj, "coif", spec["color"])
    return obj


def satchel(body, rig, m, spec):
    """A strap across the chest from the right shoulder to the left hip, and a bag on the hip."""
    side = spec.get("side", 1.0)           # +1: bag on the character's left (+X)
    a = Vector((-side * 0.17, 0.0, m.collar_z - 0.05))     # shoulder
    b = Vector((side * 0.25, 0.02, m.pelvis_z - 0.06))     # hip
    bm = new_bm_from(body)
    ab = b - a

    a2, ab2 = Vector((a.x, 0.0, a.z)), Vector((ab.x, 0.0, ab.z))

    def dist(p):
        """Distance in the front view, so the strap is a band on the chest and the back."""
        q = Vector((p.x, 0.0, p.z))
        t = max(0.0, min(1.0, (q - a2).dot(ab2) / ab2.length_squared))
        return (q - (a2 + ab2 * t)).length

    width = spec.get("strap_width", 0.022)
    keep_faces(bm, lambda f: dist(face_centre(f)) < width and m.pelvis_z - 0.08 < face_centre(f).z < m.collar_z
               and abs(face_centre(f).x) < 0.24)
    offset(bm, lambda v, n: spec.get("strap_ease", 0.028))
    strap = to_object(bm, "strap")
    copy_groups(body, strap)
    tag(strap, "leather", spec["color"])
    # the bag: a flattened, softened box hanging at the hip
    bag_bm = bmesh.new()
    deform = bag_bm.verts.layers.deform.verify()
    w, d, h = spec.get("bag", (0.075, 0.20, 0.17))
    centre = Vector((side * 0.255, 0.10, m.pelvis_z - 0.15))
    bmesh.ops.create_cube(bag_bm, size=1.0)
    for v in bag_bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h)) + centre
    bmesh.ops.bevel(bag_bm, geom=list(bag_bm.verts) + list(bag_bm.edges), offset=0.02, segments=1, affect="EDGES")
    gi = {g.name: g.index for g in body.vertex_groups}
    for v in bag_bm.verts:
        v[deform][gi["pelvis"]] = 0.75
        v[deform][gi["spine_01"]] = 0.25
    bag = to_object(bag_bm, "bag")
    copy_groups(body, bag)
    tag(bag, "leather", spec["color"])
    return [strap, bag]


def jerkin(body, rig, m, spec):
    """A leather jerkin over the tunic: the torso from the hip to below the collar bones, without sleeves."""
    idx = group_indices(body, ("pelvis", "spine_01", "spine_02", "spine_03"))
    bm = new_bm_from(body)
    deform = bm.verts.layers.deform.active
    keep_faces(bm, lambda f: abs(face_centre(f).x) < 0.30 and (face_centre(f).z < m.pelvis_z + 0.06 or (
        sum(vertex_weight_sum(v, deform, idx) for v in f.verts) / 4.0 > 0.55 and abs(face_centre(f).x) < 0.17)))
    cut_z(bm, m.pelvis_z - 0.02, "above")
    cut_z(bm, m.chest_z + spec.get("top", 0.22), "below")
    offset(bm, lambda v, n: spec.get("ease", 0.030))
    smooth(bm, 2, 0.4)
    obj = to_object(bm, "jerkin")
    copy_groups(body, obj)
    tag(obj, "leather", spec["color"])
    return obj
