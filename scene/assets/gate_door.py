"""Castle gate seen from inside the courtyard: arched stone surround and two plank leaves.

Origin: bottom center of the opening at ground level. The wall face is the XZ
plane at y = 0 and is not part of this prop. Surround stones stand 0.1-0.2 m
proud toward -Y; the door face is recessed 0.3 m toward +Y.

Opening: 3.0 m wide, straight sides to 3.0 m, round arch to 4.5 m.

A portcullis stands in its slot between the surround and the doors, raised
so that only its spiked lower edge hangs in the crown of the arch.
"""

import math

import bpy

HALF = 1.5  # half the opening width, also the arch radius
SPRING = 3.0  # height where the arch starts
BACK = 0.3  # back face of the surround stones, front face of the door
VOUSSOIRS = 15


def _wedge(kit, name, a0, a1, r0, r1, y0, y1, mat, parent):
    """Arch stone between angles a0..a1 (radians, measured from +X) and radii r0..r1."""
    verts = []
    for a in (a0, a1):
        for r in (r0, r1):
            for y in (y0, y1):
                verts.append((r * math.cos(a), y, SPRING + r * math.sin(a)))
    v = lambda i, j, k: i * 4 + j * 2 + k  # noqa: E731
    faces = [
        (v(0, 0, 0), v(0, 1, 0), v(0, 1, 1), v(0, 0, 1)),
        (v(1, 0, 0), v(1, 0, 1), v(1, 1, 1), v(1, 1, 0)),
        (v(0, 0, 0), v(0, 0, 1), v(1, 0, 1), v(1, 0, 0)),
        (v(0, 1, 0), v(1, 1, 0), v(1, 1, 1), v(0, 1, 1)),
        (v(0, 0, 0), v(1, 0, 0), v(1, 1, 0), v(0, 1, 0)),
        (v(0, 0, 1), v(0, 1, 1), v(1, 1, 1), v(1, 0, 1)),
    ]
    return kit.mesh(name, verts, faces, mat=mat, parent=parent, bevel=0.018)


def _dressed(mat):
    """Copy of the wall material with `dressed` on: one chiseled stone per piece, paler than the rubble."""
    copy = bpy.data.materials.get("stone_dressed")
    if copy is None:
        copy = mat.copy()
        copy.name = "stone_dressed"
        copy.node_tree.nodes["dressed"].outputs[0].default_value = 1.0
    return copy


FRONT = 0.09  # surround stones stand this far proud of the wall face
KEY_FRONT = 0.14  # the keystone stands a little further out
RING = 0.40  # radial depth of the arch ring
KEY_RING = 0.55  # the keystone reaches a little higher
KEY_SPAN = 0.085  # keystone angle as a share of the half circle


def _surround(kit, mats, rng, root):
    stone = _dressed(mats["stone_wall"])

    # Arch ring: odd count so the middle stone is the keystone. The keystone is wider,
    # taller and further out; the others are equal and alternate a little in height.
    n = VOUSSOIRS
    key = n // 2
    key_span = KEY_SPAN * math.pi
    span = (math.pi - key_span) / (n - 1)
    gap = 0.010
    a0 = 0.0
    for i in range(n):
        w = key_span if i == key else span
        r1 = HALF + (KEY_RING if i == key else RING + (0.03 if i % 2 else 0.0))
        front = KEY_FRONT if i == key else FRONT
        _wedge(kit, f"voussoir_{i}", a0 + gap, a0 + w - gap, HALF + kit.jitter(rng, 0.004), r1,
               -front, BACK, stone, root)
        a0 += w

    # Jamb stones: courses of alternating width up to the impost (long-and-short work).
    top = SPRING - 0.2
    courses = 7
    base = top / courses
    for side in (-1, 1):
        z = 0.0
        for c in range(courses):
            h = base + kit.jitter(rng, 0.04) if c < courses - 1 else top - z
            width = 0.38 if c % 2 == 0 else 0.58
            width += kit.jitter(rng, 0.02)
            kit.box(f"jamb_{'R' if side > 0 else 'L'}{c}",
                    (width, BACK + FRONT, h - 0.03),
                    (side * (HALF + width / 2), (BACK - FRONT) / 2, z + h / 2),
                    mat=stone, bevel=0.018, parent=root)
            z += h

    # Imposts mark where the arch springs from the jambs.
    for side in (-1, 1):
        w = 0.65
        kit.box(f"impost_{'R' if side > 0 else 'L'}", (w, BACK + 0.16, 0.16),
                (side * (HALF - 0.04 + w / 2), (BACK - 0.16) / 2, SPRING - 0.08),
                mat=stone, bevel=0.02, parent=root)

    kit.box("sill", (2 * HALF, 0.65, 0.07), (0, 0.025, 0.035), mat=stone, bevel=0.015, parent=root)


def _leaf(kit, mats, rng, root, side):
    wood, iron = mats["door_wood"], mats["iron"]
    tag = "R" if side > 0 else "L"

    # Vertical planks whose tops follow the arch and tuck in behind the voussoirs.
    n = 6
    x0 = 0.01
    pw = (HALF - x0) / n
    for k in range(n):
        xa, xb = x0 + k * pw + 0.004, x0 + (k + 1) * pw - 0.004
        xc = (xa + xb) / 2
        top = SPRING + math.sqrt(1.75 ** 2 - xc ** 2) + kit.jitter(rng, 0.02)
        bottom = 0.07
        face = BACK + abs(kit.jitter(rng, 0.02))
        kit.box(f"plank_{tag}{k}", (xb - xa, 0.10, top - bottom),
                (side * xc, face + 0.05, (top + bottom) / 2),
                mat=wood, bevel=0.012, parent=root)

    # Iron straps across the leaf, each ending in a hinge eye at the outer edge.
    for b, z in enumerate((0.55, 1.35, 2.15, 2.95)):
        length = HALF - 0.02
        kit.box(f"band_{tag}{b}", (length, 0.05, 0.15),
                (side * (0.02 + length / 2), BACK - 0.02, z + kit.jitter(rng, 0.01)),
                mat=iron, bevel=0.01, parent=root)
        kit.cylinder(f"hinge_{tag}{b}", 0.06, 0.22, (side * (HALF - 0.07), BACK - 0.06, z),
                     mat=iron, segments=8, bevel=0.008, parent=root)
        for s in range(5):
            kit.cylinder(f"stud_{tag}{b}_{s}", 0.034, 0.045,
                         (side * (0.15 + s * 0.26), BACK - 0.05, z + kit.jitter(rng, 0.006)),
                         rot_deg=(90, 0, 0), mat=iron, segments=6, parent=root)

    # Short strap in the arch, where the leaf is narrower.
    za = 3.7
    length = math.sqrt(HALF ** 2 - (za - SPRING + 0.08) ** 2) - 0.04
    kit.box(f"band_{tag}4", (length, 0.05, 0.15), (side * (0.02 + length / 2), BACK - 0.02, za),
            mat=iron, bevel=0.01, parent=root)
    for s in range(3):
        kit.cylinder(f"stud_{tag}4_{s}", 0.034, 0.045, (side * (0.16 + s * 0.3), BACK - 0.05, za),
                     rot_deg=(90, 0, 0), mat=iron, segments=6, parent=root)

    # Ring handle hanging from a boss near the meeting edge.
    hx = side * 0.34
    kit.cylinder(f"boss_{tag}", 0.065, 0.045, (hx, BACK - 0.03, 1.65), rot_deg=(90, 0, 0),
                 mat=iron, segments=10, parent=root)
    kit.torus(f"ring_{tag}", 0.095, 0.017, (hx, BACK - 0.065, 1.65 - 0.09), rot_deg=(90, 0, 0),
              mat=iron, major_segments=16, minor_segments=6, parent=root)


PORTCULLIS_Y = 0.2  # bar plane, between the surround's back face and the doors
BAR = 0.055  # bar section
CELL = (0.32, 0.38)  # lattice spacing, x and z
RAISED = 3.7  # height of the spike tips; the rest of the grille is hidden in the wall


def _arch_top(x):
    """Height of the opening at x: straight jambs below SPRING, a half circle above."""
    return SPRING + math.sqrt(max(HALF ** 2 - x ** 2, 0.0))


def _portcullis(kit, mats, rng, root):
    iron = mats["iron"]
    n = int(2 * HALF / CELL[0])
    xs = [-HALF + 0.12 + i * (2 * HALF - 0.24) / (n - 1) for i in range(n)]
    for i, x in enumerate(xs):
        top = _arch_top(x) + 0.3  # runs up into the slot behind the arch stones
        foot = max(RAISED, 0.06)
        if foot > _arch_top(x) - 0.05:
            continue
        kit.box(f"pc_bar_{i}", (BAR, BAR, top - foot), (x, PORTCULLIS_Y, (top + foot) / 2),
                rot_deg=(0, kit.jitter(rng, 0.4), 0), mat=iron, bevel=0.006, parent=root)
        kit.cylinder(f"pc_spike_{i}", BAR * 0.6, 0.16, (x, PORTCULLIS_Y, foot - 0.02),
                     rot_deg=(180, 0, 0), mat=iron, segments=4, radius_top=0.0, parent=root)
    z = RAISED + 0.3
    k = 0
    while z < SPRING + HALF - 0.15:
        # horizontal bars stop where the arch closes in
        half = HALF - 0.04 if z <= SPRING else math.sqrt(HALF ** 2 - (z - SPRING) ** 2) - 0.04
        kit.box(f"pc_rail_{k}", (2 * half, BAR * 0.8, BAR), (0, PORTCULLIS_Y - BAR * 0.6, z),
                mat=iron, bevel=0.006, parent=root)
        z += CELL[1] + kit.jitter(rng, 0.01)
        k += 1


def build(kit, mats, rng):
    root = kit.group("gate_door")
    _surround(kit, mats, rng, root)
    _portcullis(kit, mats, rng, root)
    for side in (-1, 1):
        _leaf(kit, mats, rng, root, side)
    # Cover strip over the seam between the leaves.
    kit.box("seam_strip", (0.07, 0.04, 4.25), (0, BACK - 0.03, 0.07 + 4.25 / 2),
            mat=mats["iron"], bevel=0.008, parent=root)
    return root
