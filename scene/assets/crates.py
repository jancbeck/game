"""Crates: a large (0.9 m) and a small (0.65 m) wooden crate standing side by side.

Each crate has horizontal plank faces, a raised dark frame (corner posts and
top/bottom battens), a diagonal brace on every side face and one on the lid,
and iron brackets on the top corners. Plank, frame, brace and bracket parts are
merged into one mesh each, so a crate is five objects.
"""

import math

from mathutils import Euler, Matrix, Vector

CUBE_VERTS = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
              (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
CUBE_FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

PLANK_T = 0.03   # plank thickness
FRAME_W = 0.075  # frame batten width
FRAME_T = 0.05   # frame batten thickness


def _rot(x=0.0, y=0.0, z=0.0):
    return Euler([math.radians(x), math.radians(y), math.radians(z)]).to_matrix()


def _merged(kit, name, boxes, mat, parent, bevel):
    """One mesh object from many boxes given as (size, loc, 3x3 rotation matrix)."""
    verts, faces = [], []
    for size, loc, rot in boxes:
        base = len(verts)
        m = Matrix.Translation(loc) @ rot.to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        verts += [tuple(m @ Vector(v)) for v in CUBE_VERTS]
        faces += [tuple(base + i for i in f) for f in CUBE_FACES]
    return kit.mesh(name, verts, faces, mat=mat, parent=parent, bevel=bevel)


def _crate(kit, mats, rng, root, name, s, loc, yaw):
    J = lambda a: kit.jitter(rng, a)
    h = s / 2
    g = kit.group(name, loc=loc, parent=root)
    g.rotation_euler = (0, 0, math.radians(yaw))
    face_rot = [_rot(z=90 * k) for k in range(4)]

    # core visible through plank gaps
    kit.box(f"{name}_core", (s - 0.12, s - 0.12, s - 0.04), (0, 0, (s - 0.04) / 2),
            mat=mats["wood_dark"], parent=g)

    # plank faces: horizontal boards on four sides, boards along X on the lid
    planks = []
    n = max(3, round(s / 0.17))
    ph = s / n
    plane = h - 0.03 - PLANK_T / 2
    for k in range(4):
        for i in range(n):
            loc_f = Vector((J(0.008), -plane + J(0.004), ph * (i + 0.5) + J(0.003)))
            rot = face_rot[k] @ _rot(J(0.4), J(0.8), J(0.4))
            planks.append(((s - 0.06 + J(0.012), PLANK_T, ph - 0.012), face_rot[k] @ loc_f, rot))
    nt = max(3, round(s / 0.19))
    lid_w = (s - 0.1) / nt
    for i in range(nt):
        x = -h + 0.05 + lid_w * (i + 0.5)
        planks.append(((lid_w - 0.012, s - 0.06 + J(0.012), PLANK_T),
                       Vector((x + J(0.004), J(0.008), s - 0.03 - PLANK_T / 2 + J(0.003))),
                       _rot(J(0.3), J(0.3), J(0.6))))
    _merged(kit, f"{name}_planks", planks, mats["wood_old"], g, 0.006)

    # raised frame: corner posts plus top and bottom battens on every face
    frame = []
    c = h - FRAME_W / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            frame.append(((FRAME_W, FRAME_W, s), Vector((sx * c, sy * c, h)), _rot(0, 0, J(1.0))))
    for k in range(4):
        for z in (FRAME_W / 2, s - FRAME_W / 2):
            frame.append(((s - 2 * FRAME_W + 0.02, FRAME_T, FRAME_W),
                          face_rot[k] @ Vector((J(0.004), -(h - FRAME_T / 2), z)), face_rot[k]))
    _merged(kit, f"{name}_frame", frame, mats["wood_dark"], g, 0.01)

    # diagonal braces: one per side face (alternating direction) and one on the lid
    braces = []
    e = h - 0.06
    for k in range(4):
        flip = -1 if k % 2 else 1
        p0 = face_rot[k] @ Vector((-flip * e, -(h - FRAME_T / 2 + 0.005), 0.06))
        p1 = face_rot[k] @ Vector((flip * e, -(h - FRAME_T / 2 + 0.005), s - 0.06))
        d = p1 - p0
        braces.append(((0.04, 0.075, d.length), (p0 + p1) / 2, d.to_track_quat("Z", "Y").to_matrix()))
    p0, p1 = Vector((-e, -e, s - 0.03)), Vector((e, e, s - 0.03))
    d = p1 - p0
    braces.append(((0.075, 0.04, d.length), (p0 + p1) / 2, d.to_track_quat("Z", "Y").to_matrix()))
    _merged(kit, f"{name}_braces", braces, mats["wood_dark"], g, 0.006)

    # iron brackets on the four top corners: lid plate plus a strap down each face
    iron = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            iron.append(((0.12, 0.12, 0.014), Vector((sx * (h - 0.06), sy * (h - 0.06), s + 0.002)), _rot()))
            iron.append(((0.045, 0.014, 0.15), Vector((sx * (h - 0.0375), sy * (h + 0.003), s - 0.075)), _rot()))
            iron.append(((0.014, 0.045, 0.15), Vector((sx * (h + 0.003), sy * (h - 0.0375), s - 0.075)), _rot()))
    _merged(kit, f"{name}_brackets", iron, mats["iron"], g, 0.003)
    return g


def build(kit, mats, rng):
    root = kit.group("crates")
    _crate(kit, mats, rng, root, "crate_big", 0.9, (-0.36, 0.12, 0.0), 6.0)
    _crate(kit, mats, rng, root, "crate_small", 0.65, (0.58, -0.28, 0.0), -14.0)
    return root
