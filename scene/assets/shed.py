"""Old lean-to smithy and workshop shelter against the north-west tower.

Footprint 4.45 m wide (X) and 4.3 m deep (Y), built at full size, so place it at scale 1.
The back (+Y) stands against the tower, the left (-X) against the curtain wall. The front is
open: two heavy posts on stone pads carry a bowed header, with a patched-in third post and
knee braces. The roof is staggered split shingles on open battens, sagging between header and
wall, with lost, broken and slipped shingles, wet dark patches, moss along the eave and a
rotted stretch of fascia. The right side is closed by a ragged board wall.

The area about 1.25 m right of center and 1.4 m in front of the center line is kept open for
the brazier; the roof and header are above 2.5 m there. Inside: workbench with vise, shelves
with crocks and pots, tool rack, anvil on a stump, quench tub, chopping block, log stack,
crate and sacks, a hanging rope coil.
"""

from . import _shed_geo as geo
from . import _shed_props as props
from . import _shed_roof as roof


def _pad(kit, mats, rng, root, name, x, y, s=0.5):
    sx, sy = s * rng.uniform(0.9, 1.15), s * rng.uniform(0.9, 1.15)
    kit.box(name, (sx, sy, 0.2), (x, y, 0.04), (rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-12, 12)),
            mats["stone_wall"], bevel=0.035, parent=root)


def _moss_on_pad(kit, mats, rng, root, name, x, y):
    m = geo.Mesh()
    for _ in range(rng.randint(3, 5)):
        px, py = x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2)
        r = rng.uniform(0.04, 0.08)
        m.dome((px, py, 0.1), (r * 1.2, r, rng.uniform(0.025, 0.045)), rng)
    m.finish(name, mats["moss"], root)


def _post(kit, mats, rng, root, name, x, y, top_z, section=0.19, mat=None, lean=0.012):
    kit.beam(name, (x, y, 0.1), (x + rng.uniform(-lean, lean), y + rng.uniform(-lean, lean), top_z),
             (section, section), mat or mats["wood_dark"], bevel=0.015, parent=root)


def _frame(kit, mats, rng, root):
    wd, wo, iron = mats["wood_dark"], mats["wood_old"], mats["iron"]
    Y_P = roof.Y_P

    def header_bottom(x):
        return roof.surface(x, Y_P) - roof.UNDER - roof.HEADER_H

    # front posts on stone pads, a patched-in third post, and the right side's own posts
    front = [(-1.95, wd, 0.2), (2.0, wd, 0.2)]
    for n, (x, mat, sec) in enumerate(front):
        _pad(kit, mats, rng, root, f"pad_front_{n}", x, Y_P)
        _moss_on_pad(kit, mats, rng, root, f"pad_moss_{n}", x, Y_P)
        _post(kit, mats, rng, root, f"front_post_{n}", x, Y_P, header_bottom(x) + 0.03, sec, mat)
    _pad(kit, mats, rng, root, "pad_prop", -0.5, Y_P, 0.36)
    _post(kit, mats, rng, root, "prop_post", -0.5, Y_P, header_bottom(-0.5) + 0.02, 0.13, wo, lean=0.02)
    kit.box("prop_post_wedge", (0.07, 0.07, 0.1), (-0.5, Y_P, header_bottom(-0.5) - 0.04), (0, 0, 20), wo, parent=root)

    # braces: left one across the front bay, right one in the side plane, out of the brazier's way
    kit.beam("brace_left", (-1.95, Y_P, 1.72), (-1.1, Y_P, header_bottom(-1.1) + 0.05), (0.1, 0.1), wd, bevel=0.01,
             parent=root)
    kit.beam("brace_right", (2.0, Y_P, 1.72), (2.0, Y_P + 0.85, roof.surface(2.0, Y_P + 0.85) - roof.UNDER - 0.02),
             (0.1, 0.1), wd, bevel=0.01, parent=root)
    for n, (x, y) in enumerate(((-1.95, Y_P), (2.0, Y_P))):
        kit.box(f"post_strap_{n}", (0.2, 0.2, 0.05), (x, y, header_bottom(x) - 0.08), mat=iron, bevel=0.004, parent=root)

    # right side posts, rails and the back corner post
    for n, y in enumerate((0.1, 1.95)):
        _pad(kit, mats, rng, root, f"pad_side_{n}", 2.0, y, 0.45)
        top = roof.surface(2.0, y) - roof.UNDER - 0.02
        _post(kit, mats, rng, root, f"side_post_{n}", 2.0, y, top, 0.17, wd)
    for n, z in enumerate((0.5, 1.35)):
        kit.box(f"side_rail_{n}", (0.08, 2.9, 0.1), (1.99, 0.55, z), (0, 0, rng.uniform(-0.4, 0.4)), wd, bevel=0.008,
                parent=root)

    # tie beam from the header to the tower side, only a stub left over the bench end
    kit.beam("tie_stub", (-1.95, Y_P, header_bottom(-1.95) + 0.1), (-1.95, Y_P + 1.1, header_bottom(-1.95) + 0.14),
             (0.1, 0.12), wd, bevel=0.008, parent=root)


def _side_wall(kit, mats, rng, root):
    """Upright boards on the right side and the back corner, some gone, some rotted short."""
    wo, wd = mats["wood_old"], mats["wood_dark"]

    def build_run(coords, name, along_y):
        y = coords[0]
        n = 0
        while y < coords[1] - 0.1:
            w = rng.uniform(0.17, 0.25)
            gap = rng.uniform(0.01, 0.03)
            lo, hi = y, min(y + w, coords[1])
            y += w + gap
            n += 1
            if n in (4, 5, 9, 14):
                continue    # missing
            yc = (lo + hi) / 2
            if along_y:
                top_full = roof.surface(2.1, yc) - roof.UNDER - 0.04
            else:
                top_full = roof.surface(yc, 2.0) - roof.UNDER - 0.04
            short = n in (2, 3, 6, 11, 12)
            h = top_full * (rng.uniform(0.35, 0.75) if short else rng.uniform(0.93, 1.0))
            slant = rng.uniform(0.08, 0.3) if short else rng.uniform(-0.02, 0.02)
            lean = rng.uniform(-0.02, 0.03)
            t = 0.032
            if along_y:
                x0, x1 = 2.095, 2.095 + t
                m = geo.Mesh()
                bot = [(x0, lo, 0.0), (x1, lo, 0.0), (x1, hi, 0.0), (x0, hi, 0.0)]
                top = [(x0 + lean, lo, h), (x1 + lean, lo, h), (x1 + lean, hi, h - slant), (x0 + lean, hi, h - slant)]
            else:
                y0, y1 = 2.0, 2.0 + 0.0
                m = geo.Mesh()
                x_lo, x_hi = lo, hi
                y0, y1 = 2.05 - t, 2.05
                bot = [(x_lo, y0, 0.0), (x_hi, y0, 0.0), (x_hi, y1, 0.0), (x_lo, y1, 0.0)]
                top = [(x_lo, y0 + lean, h), (x_hi, y0 + lean, h - slant), (x_hi, y1 + lean, h - slant),
                       (x_lo, y1 + lean, h)]
            m.prism(bot, top)
            m.finish(f"{name}_{n}", wo if rng.random() < 0.7 else wd, root, bevel=0.005)

    build_run((-0.9, 2.04), "side_board", True)
    build_run((1.4, 2.08), "back_board", False)


def _rafter_hangings(kit, mats, rng, root):
    """Bundle of dried straw and an iron hook hanging from a rafter over the workshop end."""
    straw = mats["straw"]
    x, y = -0.95, 0.35
    top = roof.surface(x, y) - roof.UNDER - 0.01
    kit.cylinder("hook_pin", 0.012, 0.12, (x, y, top - 0.05), mat=mats["iron"], segments=6, parent=root)
    kit.cylinder("straw_bundle", 0.055, 0.32, (x, y, top - 0.22), mat=straw, segments=8, radius_top=0.025,
                 parent=root)
    kit.cylinder("straw_bundle_end", 0.07, 0.12, (x, y, top - 0.42), mat=straw, segments=8, radius_top=0.05,
                 parent=root)


def build(kit, mats, rng):
    root = kit.group("shed")
    roof.frame(kit, mats, rng, root)
    roof.shingles(kit, mats, rng, root)
    roof.moss(kit, mats, rng, root)
    roof.tarp(kit, mats, rng, root)
    roof.eave_scraps(kit, mats, rng, root)
    _frame(kit, mats, rng, root)
    _side_wall(kit, mats, rng, root)
    props.workbench(kit, mats, rng, root)
    props.wall_shelves(kit, mats, rng, root)
    props.tool_rack(kit, mats, rng, root)
    props.rope_coil_hanging(kit, mats, root, (-2.07, -0.95, 1.85))
    props.anvil(kit, mats, rng, root)
    props.quench_tub(kit, mats, rng, root)
    props.chopping_block(kit, mats, rng, root)
    props.log_stack(kit, mats, rng, root)
    props.crate_and_sacks(kit, mats, rng, root)
    props.leaning_planks(kit, mats, rng, root)
    props.litter(kit, mats, rng, root)
    _rafter_hangings(kit, mats, rng, root)
    return root
