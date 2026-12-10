#!/usr/bin/env python3
"""The painted Byzantine man as a rigged 3D figure.

    python3 fig3d_build.py      (needs: pip install bpy)

Takes the skeleton, the skin weights and the motion-capture clips (idle, talk, walk) of one of the
old game's figures (out/figure_src/commander.glb, not in git) and gives it the body of the painted
man: every vertex and every joint is moved by a warp that follows the skeleton, from where the
joint lies in the old figure to where it lies in the A-pose reference paintings
(out/fig3d_front_0.png, _back_, _side_). The paintings are then projected onto the warped body as
its texture, the teal cloak becomes a second skin over the faces the paintings show as cloak, and
a pick-up clip is made by script. Writes page/figure/character.glb and page/figure/character.json.
"""
import json, math
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import bpy, bmesh
from mathutils import Matrix, Vector, Quaternion

HERE = Path(__file__).parent
SRC = HERE / "out/figure_src/commander.glb"
SRC_JSON = json.loads((HERE / "out/figure_src/commander.json").read_text())
S = 568.0            # px per metre in the reference paintings: hair top at row 68, soles at row 1090
U0, V0 = 432.0, 1090.0
TEX = 1024

# Where each joint of the skeleton lies in the FRONT painting (px). Left = his left = picture right.
# Only the left side and the middle are listed; the right side is the mirror image.
JOINT_PX = {
    "pelvis": ((432, 630), (432, 500)), "spine_01": ((432, 500), (432, 470)), "spine_02": ((432, 470), (432, 440)),
    "spine_03": ((432, 440), (432, 270)), "neck_01": ((432, 238), (432, 173)), "head": ((432, 173), (432, 109)),
    "clavicle_l": ((445, 274), (534, 295)), "upperarm_l": ((534, 295), (602, 420)), "lowerarm_l": ((602, 420), (660, 548)),
    "hand_l": ((660, 548), (686, 640)), "thigh_l": ((498, 640), (504, 830)), "calf_l": ((504, 830), (516, 1053)),
}
WIDTH = {"neck_01": 1.05, "head": 1.10, "upperarm": 1.25, "lowerarm": 1.2, "hand": 1.15, "thigh": 1.15, "calf": 1.15, "foot": 1.15, "ball": 1.15}
FOLLOW = {"foot_l": "calf_l", "ball_l": "calf_l", "foot_r": "calf_r", "ball_r": "calf_r"}     # no length in the front view


def px2m(p): return np.array([(p[0] - U0) / S, (V0 - p[1]) / S])


def make_maps(arm):
    """bone name -> function(points (n,3)) -> moved points, and the moved head and tail of every bone."""
    maps, ends = {}, {}
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones}
    def seg(name):
        A, B = bones[name]
        key = name[:-2] + "_l" if name.endswith("_r") else name
        a2, b2 = (px2m(p) for p in JOINT_PX[key])
        if name.endswith("_r"): a2, b2 = a2 * [-1, 1], b2 * [-1, 1]
        k = next((v for n, v in WIDTH.items() if name.startswith(n)), 1.0)
        return A, B, a2, b2, k
    def mapper(A, B, a2, b2, k, anchor=None, anchor2=None, below=None):
        d = np.array([B[0] - A[0], B[2] - A[2]]); L = np.hypot(*d); e = d / L; n = np.array([-e[1], e[0]])
        d2 = b2 - a2; L2 = np.hypot(*d2); e2 = d2 / L2; n2 = np.array([-e2[1], e2[0]])
        O = A if anchor is None else anchor; o2 = a2 if anchor2 is None else anchor2
        def f(P):
            P = np.atleast_2d(P); rel = np.stack([P[:, 0] - O[0], P[:, 2] - O[2]], 1)
            a = rel @ e; c = rel @ n
            al = a * L2 / L if below is None else np.where(a < 0, a * below, a * L2 / L)     # below the hips the skirt hangs at the legs' scale
            xz = o2 + np.outer(al, e2) + np.outer(c * k, n2)
            t = ((np.stack([P[:, 0] - A[0], P[:, 2] - A[2]], 1)) @ e) / L
            yax = A[1] + (B[1] - A[1]) * t if anchor is None else np.full(len(P), O[1])
            return np.stack([xz[:, 0], yax + (P[:, 1] - yax) * k, xz[:, 1]], 1)
        return f
    tA, tB, ta2, tb2, _ = seg('thigh_l'); LEG_SCALE = np.hypot(*(tb2 - ta2)) / np.hypot(tB[0] - tA[0], tB[2] - tA[2])
    for name in bones:
        if name in FOLLOW or name == "Root": continue
        maps[name] = mapper(*seg(name), below=LEG_SCALE if name == 'pelvis' else None)
    for name, par in FOLLOW.items():
        A, B, a2, b2, k = seg(par)
        head = bones[name][0]
        maps[name] = mapper(A, B, a2, b2, k, anchor=head, anchor2=maps[par](head)[0][[0, 2]])
    maps["Root"] = lambda P: np.atleast_2d(P) * 1.0
    for name, (h, t) in bones.items(): ends[name] = (maps[name](h)[0], maps[name](t)[0])
    return maps, ends


def fill_inward(path, flip=False):
    """The painting with its outline and soft edge replaced by the colour a few pixels further in, and its mask."""
    im = Image.open(path).convert("RGBA")
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    a = np.asarray(im).astype(np.float32); mask = a[..., 3] > 128
    core = ndi.distance_transform_edt(mask) >= 5
    idx = ndi.distance_transform_edt(~core, return_distances=False, return_indices=True)
    rgb = a[..., :3][idx[0], idx[1]]
    return rgb, mask


def sample(img, u, v):
    h, w = img.shape[:2]; u = np.clip(u, 0, w - 1.001); v = np.clip(v, 0, h - 1.001)
    x0 = u.astype(int); y0 = v.astype(int); fx = (u - x0)[:, None]; fy = (v - y0)[:, None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def is_teal(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return (g > r + 12) & (b > r + 8) & (np.abs(g - b) < 45)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC))
    ob = bpy.data.objects["mesh"]; arm = bpy.data.objects["rig"]; me = ob.data
    bpy.data.objects.remove(bpy.data.objects["Icosphere"])
    if me.shape_keys:
        if me.shape_keys.animation_data: me.shape_keys.animation_data_clear()
        bpy.context.view_layer.objects.active = ob; ob.shape_key_clear()

    # ---- the warp ----
    maps, ends = make_maps(arm)
    names = [g.name for g in ob.vertex_groups]
    V = np.array([v.co[:] for v in me.vertices]); Wt = np.zeros((len(V), len(names)))
    for v in me.vertices:
        for g in v.groups: Wt[v.index, g.group] = g.weight
    Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-9)
    for sd in "lr":                    # the old figure wears tall boots; ours has ankle boots: take the shaft in to a bare calf
        b = arm.data.bones[f"calf_{sd}"]; A = np.array(b.head_local); ax = np.array(b.tail_local) - A; ax /= np.linalg.norm(ax)
        w = Wt[:, names.index(f"calf_{sd}")]; rel = V - A; along = rel @ ax; radial = rel - np.outer(along, ax); d = np.linalg.norm(radial, axis=1)
        z = V[:, 2]; rmax = np.interp(z, [0.15, 0.42], [0.043, 0.056]); zone = np.clip((z - 0.17) / 0.05, 0, 1) * np.clip((0.46 - z) / 0.05, 0, 1) * (w > 0.4)
        over = np.maximum(d - rmax, 0); V += -(radial / np.maximum(d, 1e-9)[:, None]) * (over * 0.85 * zone)[:, None]
    NV = np.zeros_like(V)
    for k, n in enumerate(names):
        if Wt[:, k].any(): NV += Wt[:, [k]] * maps[n](V)
    zmin = NV[:, 2].min(); NV[:, 2] -= zmin
    me.vertices.foreach_set("co", NV.ravel()); me.update()
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for eb in arm.data.edit_bones:
        h, t = ends[eb.name]; roll = eb.roll
        eb.use_connect = False
        eb.head = Vector(h) - Vector((0, 0, zmin)); eb.tail = Vector(t) - Vector((0, 0, zmin)); eb.roll = roll
    bpy.ops.object.mode_set(mode="OBJECT")
    height = NV[:, 2].max()
    hip = arm.data.bones["thigh_l"].head_local.z; leg_ratio = hip / 0.952

    # ---- one material, new texture coordinates ----
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    for uv in list(me.uv_layers): me.uv_layers.remove(uv)
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004); bpy.ops.object.mode_set(mode="OBJECT")
    me.calc_loop_triangles()
    nrm = np.array([n.vector[:] for n in me.vertex_normals])
    uvs = np.array([l.uv[:] for l in me.uv_layers[0].data])

    front, fmask = fill_inward(HERE / "out/fig3d_front_0.png")
    back, bmask = fill_inward(HERE / "out/fig3d_back_0.png", flip=True)       # flipped: now his left is picture right, like the front
    side, smask = fill_inward(HERE / "out/fig3d_side_0.png")
    def box(m): ys, xs = np.nonzero(m); return xs.min(), xs.max(), ys.min(), ys.max()
    fb, bb = box(fmask), box(bmask)
    bsx = (bb[1] - bb[0]) / (fb[1] - fb[0]); bsy = (bb[3] - bb[2]) / (fb[3] - fb[2])        # back painting against the front one
    headw = Wt[:, names.index("head")] + Wt[:, names.index("neck_01")] * 0.5
    hv = NV[headw > 0.6]
    srows = smask[90:185]; sx = np.nonzero(srows.any(0))[0]                                   # the head in the side painting
    s_top = np.nonzero(smask.any(1))[0].min(); f_top = fb[2]

    tex = np.zeros((TEX, TEX, 3), np.float32); cover = np.zeros((TEX, TEX), bool)
    vert_teal_back = np.zeros(len(V)); vert_teal_front = np.zeros(len(V))
    def colour(P, N, hw):
        u = U0 + P[:, 0] * S; v = V0 - (P[:, 2] + zmin) * S
        cf = sample(front, u, v)
        cb = sample(back, bb[0] + (u - fb[0]) * bsx, bb[2] + (v - fb[2]) * bsy)
        us = sx.min() + (P[:, 1] - hv[:, 1].min()) / (hv[:, 1].max() - hv[:, 1].min()) * (sx.max() - sx.min())
        cs = sample(side, us, v + (s_top - f_top))
        wf = np.clip(0.5 - N[:, 1] * 2.2, 0, 1); wb = 1 - wf                      # front half takes the front painting
        ws = np.clip((np.abs(N[:, 0]) - 0.55) / 0.3, 0, 1) * np.clip((hw - 0.5) / 0.3, 0, 1)
        c = cf * wf[:, None] + cb * wb[:, None]
        return c * (1 - ws[:, None]) + cs * ws[:, None], cf, cb
    for t in me.loop_triangles:
        vi = list(t.vertices); tuv = uvs[list(t.loops)] * [TEX, TEX]
        x0, x1 = int(max(0, tuv[:, 0].min() - 2)), int(min(TEX - 1, tuv[:, 0].max() + 2)); y0, y1 = int(max(0, tuv[:, 1].min() - 2)), int(min(TEX - 1, tuv[:, 1].max() + 2))
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = tuv; den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9: continue
        l0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den; l1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den; l2 = 1 - l0 - l1
        m = (l0 >= -0.35) & (l1 >= -0.35) & (l2 >= -0.35)                       # a little past the edge, so seams have paint
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        m &= inside | ~cover[y0:y1 + 1, x0:x1 + 1]
        if not m.any(): continue
        L = np.stack([l0[m], l1[m], l2[m]], 1)
        P = L @ NV[vi]; N = L @ nrm[vi]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        col, _, _ = colour(P, N, L @ headw[vi])
        ys, xs = np.nonzero(m); tex[TEX - 1 - (ys + y0), xs + x0] = col; cover[ys + y0, xs + x0] |= inside[m]
    # spread paint into the empty texture space so that filtering never reaches black
    filled = tex.sum(2) > 0
    idx = ndi.distance_transform_edt(~filled, return_distances=False, return_indices=True); tex = tex[idx[0], idx[1]]
    out_png = HERE / "out/fig3d_texture.png"; Image.fromarray(tex.clip(0, 255).astype(np.uint8)).save(out_png)

    img = bpy.data.images.load(str(out_png)); img.pack()
    mat = bpy.data.materials.new("painted"); mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]; tn = mat.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = img
    mat.node_tree.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 1.0; bsdf.inputs["Metallic"].default_value = 0.0
    me.materials.clear(); me.materials.append(mat)
    for p in me.polygons: p.material_index = 0

    # ---- the cloak: a second skin over the faces the paintings show as cloak ----
    cen = np.array([p.center[:] for p in me.polygons]); fn = np.array([p.normal[:] for p in me.polygons])
    _, cf, cb = colour(cen, fn, np.zeros(len(cen)))
    cloak_face = (is_teal(cb) & (fn[:, 1] > 0.15)) | (is_teal(cf) & (fn[:, 1] < -0.15)) | (is_teal(cb) & is_teal(cf))
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); uvl = bm.loops.layers.uv.active; dl = bm.verts.layers.deform.active
    sel = [f for f in bm.faces if cloak_face[f.index]]
    # grow once and drop lonely faces, so the cloak is one sheet
    grow = set(sel)
    for f in sel:
        for e in f.edges:
            for g in e.link_faces:
                if g not in grow and sum(1 for e2 in g.edges for h in e2.link_faces if h in grow) >= 2: grow.add(g)
    sel = [f for f in grow if sum(1 for e in f.edges for h in e.link_faces if h in grow and h is not f) >= 1]
    left = set(sel); comps = []
    while left:
        f0 = left.pop(); comp = [f0]; stack = [f0]
        while stack:
            f = stack.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if g in left: left.discard(g); comp.append(g); stack.append(g)
        comps.append(comp)
    comps.sort(key=len, reverse=True); sel = [f for c in comps if len(c) >= max(12, len(comps[0]) // 6) for f in c]
    ret = bmesh.ops.duplicate(bm, geom=sel)
    new_faces = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]; new_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    vmap = {v: k for k, v in ret["vert_map"].items() if isinstance(k, bmesh.types.BMVert) and v in set(new_verts)}
    bm.normal_update()
    zs = np.array([v.co.z for v in new_verts]); ztop = zs.max()
    for v in new_verts:
        down = min(1.0, (ztop - v.co.z) / 0.5)
        v.co += v.normal * (0.018 + 0.03 * down)                       # hangs a little further off the body lower down
    for f in new_faces:
        for e in f.edges:
            if sum(1 for g in e.link_faces if g in set(new_faces)) == 1:
                a, b = e.verts
                try:
                    nf = bm.faces.new([a, b, vmap[b], vmap[a]])
                    la = next(l for l in f.loops if l.vert is a)[uvl].uv.copy(); lb = next(l for l in f.loops if l.vert is b)[uvl].uv.copy()
                    for l in nf.loops: l[uvl].uv = la if l.vert in (a, vmap[a]) else lb
                except ValueError: pass
    for _ in range(3): bmesh.ops.smooth_vert(bm, verts=new_verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    bm.to_mesh(me); bm.free(); me.update()
    n_cloak = len(new_faces)

    # ---- clips ----
    ad = arm.animation_data
    for tr in list(ad.nla_tracks):
        if tr.name in ("sit", "sit_talk"): ad.nla_tracks.remove(tr)
    for a in list(bpy.data.actions):
        if a.name in ("sit", "sit_talk"): bpy.data.actions.remove(a)
    pickup_s = make_pickup(arm)

    out = HERE / "page/figure/character.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_animations=True, export_animation_mode="NLA_TRACKS", export_image_format="JPEG", export_jpeg_quality=88,
                              export_skins=True, export_morph=False, export_yup=True, export_force_sampling=True, export_optimize_animation_size=True)
    w = SRC_JSON["animations"]["walk"]
    info = {"source": "skeleton, weights and motion capture of the old game's commander figure; body warped to the A-pose paintings; texture projected from them",
            "height_m": round(float(height), 3), "triangles": len(me.loop_triangles), "cloak_faces": n_cloak, "bytes": out.stat().st_size,
            "clips": {"idle": SRC_JSON["animations"]["idle"]["period_s"], "talk": SRC_JSON["animations"]["talk"]["period_s"], "walk": w["period_s"], "pickup": pickup_s},
            "stride_m": round(2 * w["step_m"] * leg_ratio, 3), "leg_ratio": round(leg_ratio, 3)}
    (HERE / "page/figure/character.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info))


def make_pickup(arm):
    fps = bpy.context.scene.render.fps
    """Bend the knees, lean down, reach the right hand to the ground in front, come up again. Feet stay planted."""
    B = {b.name: b for b in arm.data.bones}
    rest = {n: b.matrix_local.to_3x3() for n, b in B.items()}
    head = {n: np.array(b.head_local) for n, b in B.items()}; tail = {n: np.array(b.tail_local) for n, b in B.items()}
    order = [b.name for b in arm.data.bones]
    Rx = lambda a: np.array(Matrix.Rotation(a, 3, "X"))
    def arc(a, b):
        a = Vector(a).normalized(); b = Vector(b).normalized(); return np.array(a.rotation_difference(b).to_matrix())
    hang = {s: arc(tail[f"upperarm_{s}"] - head[f"upperarm_{s}"], (0.10 * (1 if s == "l" else -1), -0.02, -1)) for s in "lr"}
    hang_low = {s: arc(tail[f"lowerarm_{s}"] - head[f"lowerarm_{s}"], (0.05 * (1 if s == "l" else -1), -0.12, -1)) for s in "lr"}
    hang_hand = {s: arc(tail[f"hand_{s}"] - head[f"hand_{s}"], (0.0, -0.1, -1)) for s in "lr"}
    L1 = np.linalg.norm((tail["thigh_l"] - head["thigh_l"])[1:]); L2 = np.linalg.norm((tail["calf_l"] - head["calf_l"])[1:])
    def pose(k):                                   # k: 0 standing with the arms hanging, 1 down
        W = {}; t = np.array([0, 0.20 * k, -0.40 * k])       # pelvis goes down and back
        W["Root"] = np.eye(3); W["pelvis"] = Rx(math.radians(38) * k); W["spine_01"] = Rx(math.radians(52) * k); W["spine_02"] = Rx(math.radians(66) * k); W["spine_03"] = Rx(math.radians(84) * k)
        W["neck_01"] = Rx(math.radians(60) * k); W["head"] = Rx(math.radians(48) * k)
        for s in "lr": W[f"clavicle_{s}"] = W["spine_03"]
        pos = {"Root": head["Root"], "pelvis": head["pelvis"] + t}
        def place(n): p = B[n].parent.name; pos[n] = pos[p] + W[p] @ (head[n] - head[p])
        for n in ("spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01", "head", "thigh_l", "thigh_r"): place(n)
        for s in "lr":                             # legs: the ankle stays where it stands
            H = pos[f"thigh_{s}"]; A = head[f"foot_{s}"]; d = A - H; dy, dz = d[1], d[2]; D = min(math.hypot(dy, dz), L1 + L2 - 1e-4)
            a1 = math.acos((L1 * L1 + D * D - L2 * L2) / (2 * L1 * D)); base = math.atan2(dy, -dz)       # angle from straight down, towards +y
            th = base - a1                                                                                 # the knee goes forward (-y)
            K = H + np.array([0, math.sin(th) * L1, -math.cos(th) * L1]) + np.array([(tail[f"thigh_{s}"] - head[f"thigh_{s}"])[0], 0, 0])
            r1 = tail[f"thigh_{s}"] - head[f"thigh_{s}"]; r2 = tail[f"calf_{s}"] - head[f"calf_{s}"]
            ang = lambda v: math.atan2(v[1], -v[2])
            W[f"thigh_{s}"] = Rx(-(th - ang(r1))); kd = A - K
            W[f"calf_{s}"] = Rx(-(ang(kd) - ang(r2))); W[f"foot_{s}"] = np.eye(3); W[f"ball_{s}"] = np.eye(3)
        for s in "lr":
            place(f"upperarm_{s}")
            if s == "r" and k > 0:                 # right arm: from hanging to straight at a point on the ground in front
                target = np.array([-0.14, -0.46, 0.09]); sh = pos["upperarm_r"]
                if k == 1: print('pickup: shoulder', sh.round(2), 'to target', round(float(np.linalg.norm(target - sh)), 2), 'arm', round(float(np.linalg.norm(tail['upperarm_r'] - head['upperarm_r']) + np.linalg.norm(tail['lowerarm_r'] - head['lowerarm_r']) + np.linalg.norm(tail['hand_r'] - head['hand_r'])), 2))
                reach = arc(tail["upperarm_r"] - head["upperarm_r"], target - sh); reach_low = arc(tail["lowerarm_r"] - head["lowerarm_r"], target - sh)
                q0 = Matrix(hang["r"]).to_quaternion(); W["upperarm_r"] = np.array(q0.slerp(Matrix(reach).to_quaternion(), k).to_matrix())
                q0 = Matrix(hang_low["r"]).to_quaternion(); W["lowerarm_r"] = np.array(q0.slerp(Matrix(reach_low).to_quaternion(), k).to_matrix())
                W["hand_r"] = W["lowerarm_r"] @ np.linalg.inv(reach_low) @ hang_hand["r"] if False else np.array(Matrix(hang_hand["r"]).to_quaternion().slerp(Matrix(reach_low).to_quaternion(), k).to_matrix())
            else:
                W[f"upperarm_{s}"] = hang[s] if s == "r" else np.array(Matrix(hang[s]).to_quaternion().slerp(Matrix(arc(tail["upperarm_l"] - head["upperarm_l"], (0.05, -0.75, -1))).to_quaternion(), k).to_matrix())
                W[f"lowerarm_{s}"] = hang_low[s] if s == 'r' else np.array(Matrix(hang_low[s]).to_quaternion().slerp(Matrix(arc(tail['lowerarm_l'] - head['lowerarm_l'], (-0.35, -0.5, -1))).to_quaternion(), k).to_matrix()); W[f"hand_{s}"] = hang_hand[s] if s == 'r' else W[f"lowerarm_{s}"] @ np.linalg.inv(hang_low[s]) @ hang_hand[s]
        return W, t
    act = bpy.data.actions.new("pickup"); ad = arm.animation_data; ad.action = act
    ease = lambda x: x * x * (3 - 2 * x)
    T_DOWN, T_HOLD, T_UP = 0.6, 0.25, 0.75
    n = int(round((T_DOWN + T_HOLD + T_UP) * fps))
    for pb in arm.pose.bones: pb.rotation_mode = "QUATERNION"
    for f in range(n + 1):
        s = f / fps
        k = ease(s / T_DOWN) if s < T_DOWN else 1.0 if s < T_DOWN + T_HOLD else ease(max(0.0, 1 - (s - T_DOWN - T_HOLD) / T_UP))
        W, t = pose(k)
        for nme in order:
            pb = arm.pose.bones[nme]; par = B[nme].parent
            D = (np.linalg.inv(W[par.name]) if par else np.eye(3)) @ W[nme]
            q = (rest[nme].inverted() @ Matrix(D) @ rest[nme]).to_quaternion()
            pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=f + 1)
            pb.location = rest["pelvis"].inverted() @ Vector(t) if nme == "pelvis" else Vector((0, 0, 0)); pb.keyframe_insert("location", frame=f + 1)
    tr = ad.nla_tracks.new(); tr.name = "pickup"; st = tr.strips.new("pickup", 1, act); ad.action = None
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    return round(n / fps, 3)


if __name__ == "__main__":
    main()
