"""Game masks taken from a painting instead of from the geometry behind it.

A painting follows its blockout only roughly: the painter adds barrels, widens a trough, moves a
rope. What the player sees is the paint, so click areas, occlusion and obstacles must follow the
paint. gpt-image draws two technical maps of a painting that sit on its pixels:

  mask.png   black = bare ground, blue = open water, white = every thing that stands up or floats
  ids.png    one flat colour per clickable object, black elsewhere

This module turns them, with the blockout's depth where the two agree, into the game's data:

  read_segments one number per painted object, from seg.png (a flat colour per object)
  paint_depth   the frame's depth, one surface per painted object
  paint_ids     the hotspot number per pixel
  paint_walk    the walk map with the painted things as obstacles
  write_walk_glb
"""

import json
import struct

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, binary_dilation, binary_erosion, binary_fill_holes, binary_opening, distance_transform_edt, find_objects, label, maximum_filter, minimum_filter

GEO_OBJECT_M = 0.12      # the blockout has a thing at a pixel when its surface is this far above the paving
OBSTACLE_M = (0.5, 1.8)   # a surface point between these heights blocks the ground under it; lower things are stepped over


def read_mask(path, size):
    m = np.asarray(Image.open(path).convert("RGB").resize(size, Image.NEAREST), np.int16)
    blue = (m[:, :, 2] > 128) & (m[:, :, 0] < 128)
    white = (m.min(2) > 128) & ~blue
    return white, blue


class Frame:
    """The orthographic camera of a frame: depths of the ground planes and world points of pixels."""

    def __init__(self, cam, w, h, water_z):
        self.w, self.h = w, h
        self.loc, self.right, self.up, self.back = (np.array(cam[k], float) for k in ("location", "right", "up", "back"))
        self.ppm = max(w, h) / cam["ortho_scale"]     # Blender's ortho_scale spans the longer side
        yy, xx = np.mgrid[0:h, 0:w]
        self.sx = (xx + 0.5 - w / 2) / self.ppm
        self.sy = (h / 2 - (yy + 0.5)) / self.ppm
        z = self.loc[2] + self.right[2] * self.sx + self.up[2] * self.sy
        self.ground = z / self.back[2]                 # depth of the paving (z = 0) at each pixel
        self.water = (z - water_z) / self.back[2]

    def height(self, depth):
        return (self.ground - depth) * self.back[2]

    def world_xy(self, depth):
        """Blender x and y of the surface point each pixel shows."""
        x = self.loc[0] + self.right[0] * self.sx + self.up[0] * self.sy - self.back[0] * depth
        y = self.loc[1] + self.right[1] * self.sx + self.up[1] * self.sy - self.back[1] * depth
        return x, y

    def pixel_of_ground(self, x, y):
        d = np.stack([x - self.loc[0], y - self.loc[1], np.zeros_like(x) - self.loc[2]], -1)
        return d @ self.right * self.ppm + self.w / 2, self.h / 2 - d @ self.up * self.ppm


def drop_streaks(white, geo, min_px=300, max_fill=0.12):
    """Without the long thin streaks the mask sometimes paints white on bare ground (wheel tracks in mud).

    Only marks the blockout has nothing under are judged; a streak fills little of its bounding box.
    """
    lab, n = label(white & ~binary_dilation(geo, iterations=4))
    out = white.copy()
    for k, sl in enumerate(find_objects(lab), 1):
        part = lab[sl] == k
        if part.sum() >= min_px and part.mean() < max_fill:
            out[sl][part] = False
    return out


def read_segments(paths, size, min_px=40):
    """One number per painted object from the segmentation maps of the picture's parts, stacked top to bottom.

    A map has a flat colour per object, black ground and blue water. Edge pixels blend two colours, so a
    pixel counts for an object only when its neighbourhood has one colour; every other pixel of a thing
    joins the nearest such object. Objects that continue across the join of two parts are one.
    """
    parts, base = [], 0
    for path in paths:
        a = np.asarray(Image.open(path).convert("RGB").resize(size, Image.NEAREST), np.int16)
        r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
        thing = (a.max(2) >= 70) & ~((b > r + 40) & (b > g + 40) & (r < 150) & (g < 150))    # not black, not blue
        key = ((r >> 5) << 6 | (g >> 5) << 3 | (b >> 5)).astype(np.int32)   # 3 bits per channel
        key[~thing] = -1
        core = thing & (minimum_filter(key, 5) == maximum_filter(key, 5))
        lab = np.zeros(key.shape, np.int32)
        n = 0
        for k in np.unique(key[core]):
            part, m = label(core & (key == k))
            sizes = np.bincount(part.ravel())
            keep = np.flatnonzero(sizes >= min_px)[1:]
            remap = np.zeros(m + 1, np.int32)
            remap[keep] = n + 1 + np.arange(len(keep))
            lab += remap[part]
            n += len(keep)
        dist, near = distance_transform_edt(lab == 0, return_indices=True)
        lab = np.where(thing & (dist <= 8), lab[near[0], near[1]], 0)
        parts.append(np.where(lab > 0, lab + base, 0))
        base += n
    out = np.vstack(parts)
    y = 0
    for part in parts[:-1]:                       # the same object on both sides of a join
        y += part.shape[0]
        top, bot = out[y - 1], out[y]
        both = (top > 0) & (bot > 0)
        pairs, counts = np.unique(np.stack([top[both], bot[both]], 1), axis=0, return_counts=True)
        for (t, b_), c in zip(pairs, counts):
            if c >= 12:
                out[out == b_] = t
    return out


STRUCTURE_PX = 30000     # an object this large that the blockout also has keeps the blockout's depth
STRUCTURE_COVER = 0.6
OPENING_COVER = 0.3     # an object the blockout mostly lacks, set in a structure, is an opening in it


def paint_depth(frame, depth_geo, seg, blue, hanging=()):
    """The frame's depth, one consistent surface per painted object. Returns (depth, lean, structure labels).

    `lean` is for the walk map: the same depth, but a board leans back from its ground line, so that the
    ground it marks as covered is as deep as the object is high.

    Painted ground and water take their plane's depth. A building, wall, ship or tree that the blockout
    has keeps the blockout's depth; paint that hangs a little over the blockout's silhouette continues
    its surface. Every other object is an upright board on its ground line: the line under the lowest
    painted pixels, bridged in front across legs and posts. A figure whose feet are in front of that line
    covers the whole object, and one behind it is covered by it, with no stray pixels either way.
    An object that stands on another one stands on that one's surface. An opening in a structure
    (an arch, an open door) shows the blockout's inside.

    `hanging` lists what hangs over the ground on a rope (a washing line): {"rope": [[x0, y0], [x1, y1]] in
    picture px, "height_m": the rope's height, "drop_px": how far the things hang down}. An object that
    lies under such a rope is a board on the ground line straight under the rope, and it blocks no ground:
    a figure walks under it, in front of it or behind it. The fourth return value lists these objects.
    """
    h, w = seg.shape
    geo = frame.height(depth_geo) > GEO_OBJECT_M
    flat = np.where(blue, frame.water, frame.ground).astype(np.float32)
    out = np.where(seg > 0, depth_geo, flat).astype(np.float32)
    lean = None
    run = frame.ground[0, 0] - frame.ground[1, 0]              # depth the ground gains per row upward
    rise = frame.back[2] / (frame.up[2] * frame.ppm)          # depth a vertical surface loses per row upward
    n = int(seg.max())
    area = np.bincount(seg.ravel(), minlength=n + 1)
    cover = np.bincount(seg.ravel(), weights=geo.ravel(), minlength=n + 1) / np.maximum(area, 1)
    boxes = find_objects(seg)
    order = sorted((k for k in range(1, n + 1) if boxes[k - 1] is not None), key=lambda k: -boxes[k - 1][0].stop)
    done = np.zeros(seg.shape, bool)
    structures = [k for k in order if area[k] >= STRUCTURE_PX and cover[k] >= STRUCTURE_COVER]
    for k in structures:
        sl = boxes[k - 1]
        m, g = seg[sl] == k, geo[sl]
        own = m & g
        dist, near = distance_transform_edt(~own, return_indices=True)
        fill = m & ~g                     # paint beyond the blockout's outline (a wider roof, a lower wall foot) continues it
        d = depth_geo[sl]
        out[sl][fill] = np.minimum(d[near[0][fill], near[1][fill]], flat[sl][fill])     # never behind the ground it covers
        done[sl] |= own | fill
    for k in order:
        sl = boxes[k - 1]
        y0, x0 = sl[0].start, sl[1].start
        m = (seg[sl] == k) & ~done[sl]
        if not m.any():
            continue
        if cover[k] < OPENING_COVER:
            edge = binary_dilation(m) & ~m
            if np.isin(seg[sl][edge], structures).mean() >= 0.5:
                continue                                                      # an open arch or door: the blockout's inside shows
        cols = np.flatnonzero(m.any(0))
        bottom = m.shape[0] - 1 - np.argmax(m[::-1], axis=0)[cols] + y0      # lowest row of the object per column
        below = np.minimum(bottom + 1, h - 1)
        xs = cols + x0
        on_ground = seg[below, xs] == 0
        # the board through a column: depth = level + row * rise
        level = out[below, xs] - below * rise
        if on_ground.sum() >= 2:
            line = _front_line(xs[on_ground], level[on_ground], xs)
        elif on_ground.any():
            line = np.full(len(xs), level[on_ground][0])
        else:
            line = np.full(len(xs), level.min())
        full = np.zeros(m.shape[1], np.float32)
        full[cols] = line
        rows = np.arange(y0, y0 + m.shape[0], dtype=np.float32)[:, None]
        board = np.minimum(full[None, :] + rows * rise, flat[sl])              # never behind the ground it covers
        out[sl][m] = board[m]
        if lean is None:
            lean = out.copy()
        foot = (frame.ground[0, 0] - full) / (rise + run)                      # the row where each column's board meets the ground
        lean[sl][m] = np.broadcast_to(full + foot * rise, m.shape)[m]
    hung = []
    cols_all = np.arange(w, dtype=np.float32)
    for hg in hanging:
        (xa, ya), (xb, yb) = hg["rope"]
        rope = ya + (cols_all - xa) * (yb - ya) / (xb - xa)                     # the rope's row in each column
        rows = np.arange(h, dtype=np.float32)[:, None]
        band = (cols_all[None] >= xa) & (cols_all[None] <= xb) & (rows >= rope[None] - 8) & (rows <= rope[None] + hg["drop_px"])
        foot = rope + hg["height_m"] * frame.up[2] * frame.ppm                  # the row of the ground under the rope
        level = frame.ground[0, 0] - foot * (run + rise)
        board = level[None] + rows * rise
        inside = np.bincount(seg[band], minlength=n + 1)
        for k in np.flatnonzero(inside > 0.6 * np.maximum(area, 1)):
            if k == 0 or k in structures:
                continue
            m = seg == k
            out[m] = board[m]
            if lean is None:
                lean = out.copy()
            lean[m] = flat[m]
            hung.append(int(k))
    return out, (out if lean is None else np.where(seg > 0, lean, out)), structures, hung


def _front_line(x, level, at):
    """The nearest straight-edged line over the points (x, level): their lower convex hull, read at `at`."""
    hull = []
    for p in zip(x.tolist(), level.tolist()):
        while len(hull) >= 2 and (hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1]) <= (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0]):
            hull.pop()
        hull.append(p)
    hx, hy = zip(*hull)
    return np.interp(at, hx, hy)


def paint_ids(path, size, white, colours):
    """Hotspot numbers from the colour map: colours[k - 1] is hotspot k. Only painted things count."""
    a = np.asarray(Image.open(path).convert("RGB").resize(size, Image.NEAREST), np.int32)
    pal = np.array([(0, 0, 0)] + list(colours), np.int32)
    d = ((a[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(3)
    ids = d.argmin(2).astype(np.uint8)
    ids[d.min(2) > 70 ** 2] = 0                      # a blend of two colours at an edge
    ids[~white] = 0
    out = np.zeros_like(ids)
    for k in range(1, len(pal)):                     # drop specks; close the hairline gaps the two maps leave
        m = binary_opening(ids == k, iterations=2)
        out[binary_dilation(m, iterations=2) & white & (ids != 0) & (out == 0)] = k
    for k in range(1, len(pal)):                     # cargo in a hull and the mesh of a net belong to the object around them
        out[binary_fill_holes(binary_closing(out == k, iterations=5)) & (out == 0)] = k
    return out


def paint_walk(frame, depth, white, blue, free, kind, origin, cell, area=None, steady=None):
    """The walk map with the painted things as obstacles.

    A cell is blocked when a painted surface point between OBSTACLE_M heights lies over it, and it is
    free when the player sees bare painted ground at its centre. Cells nobody sees keep the blockout's
    answer. `area` limits where cells may become free. `steady` marks the pixels whose depth is a surface's own:
    a depth from a model blends the two sides of an outline, and such a pixel floats in the air behind the outline.
    """
    ny, nx = free.shape
    hgt = frame.height(depth)
    solid = white & (hgt > OBSTACLE_M[0]) & (hgt < OBSTACLE_M[1])
    if steady is not None:
        solid &= steady
    x, y = frame.world_xy(depth)
    ci = np.floor((x[solid] - origin[0]) / cell).astype(int)
    cj = np.floor((y[solid] - origin[1]) / cell).astype(int)
    ok = (ci >= 0) & (ci < nx) & (cj >= 0) & (cj < ny)
    hits = np.zeros((ny, nx), np.int32)
    np.add.at(hits, (cj[ok], ci[ok]), 1)
    blocked = hits >= 3
    gx, gy = np.meshgrid(origin[0] + (np.arange(nx) + 0.5) * cell, origin[1] + (np.arange(ny) + 0.5) * cell)
    px, py = frame.pixel_of_ground(gx, gy)
    inside = (px >= 0) & (px < frame.w) & (py >= 0) & (py < frame.h)
    pxi, pyi = np.clip(px.astype(int), 0, frame.w - 1), np.clip(py.astype(int), 0, frame.h - 1)
    bare = inside & ~white[pyi, pxi] & ~blue[pyi, pxi]
    seen_water = inside & blue[pyi, pxi]
    out = (free | bare) & ~blocked & ~seen_water
    if area is not None:
        out &= area
    return out


BODY_M = (1.75, 0.5)      # a figure's height and width at scale 1
INSIDE_M = 0.12           # a surface this close in front of the figure is one the figure stands in
INSIDE_PX = 60


def inside_px(frame, depth, px, py, scale=1.0, bias=0.05):
    """How many pixels of a figure with its feet at ground pixel (px, py) are hidden by a surface less than
    INSIDE_M in front of it: the figure stands in the thing. Returns (count, hidden pixels, the figure's slices)."""
    up_px = frame.up[2] * frame.ppm
    rows, hw = int(round(BODY_M[0] * scale * up_px)), int(round(BODY_M[1] * scale * frame.ppm / 2))
    if px - hw < 0 or px + hw >= frame.w or py - rows < 0 or py >= frame.h:
        return None
    sl = (slice(py - rows, py + 1), slice(px - hw, px + hw + 1))
    z = (py - np.arange(py - rows, py + 1)) / up_px
    d_fig = (frame.ground[py, px] - z * frame.back[2])[:, None]
    hide = depth[sl] < d_fig - bias
    inside = hide & (depth[sl] > d_fig - INSIDE_M) & (z[:, None] > 0.3)       # not the ground's own tolerance at the feet
    return int(inside.sum()), hide, sl


SPECK_PX = 60


def specks(patch, thing):
    """Pixels of `patch` in pieces smaller than SPECK_PX that do not reach the figure's outline or the things' edge."""
    lab, n = label(patch)
    if n == 0:
        return 0
    size = np.bincount(lab.ravel())
    rim = np.zeros(patch.shape, bool)
    rim[0], rim[-1], rim[:, 0], rim[:, -1] = True, True, True, True
    rim |= ~binary_erosion(thing, border_value=1)
    small = size < SPECK_PX
    small[np.unique(lab[rim])] = False
    small[0] = False
    return int(size[small].sum())


def wrong_px(frame, depth, things, px, py, scale=1.0, bias=0.05):
    """(inside, speck) pixels of a figure with its feet at ground pixel (px, py) that the picture cannot show right:
    hidden by a thing the figure stands in, or stray patches hidden or shown alone. None outside the picture."""
    r = inside_px(frame, depth, px, py, scale, bias)
    if r is None:
        return None
    thing = things[r[2]]
    return r[0], specks(r[1] & thing, thing) + specks(~r[1] & thing, thing)


def keep_showable(frame, depth, things, free, origin, cell, scale=1.0):
    """The walk map without the cells where the picture cannot show a figure right (it would stand in a thing:
    a stair, the low end of an awning). Returns the map and the number of cells taken out."""
    out = free.copy()
    n = 0
    for j, i in zip(*np.nonzero(free)):
        px, py = frame.pixel_of_ground(np.array(origin[0] + (i + 0.5) * cell), np.array(origin[1] + (j + 0.5) * cell))
        r = wrong_px(frame, depth, things, int(px), int(py), scale)
        if r is not None and sum(r) > INSIDE_PX:
            out[j, i] = False
            n += 1
    return out, n


def write_walk_glb(path, free, kind, origin, cell, names=("cobble", "mud", "straw")):
    """The walk map as a glTF mesh: runs of free cells in a row become one quad, one primitive per surface."""
    ny, nx = free.shape
    verts = {k: [] for k in range(len(names))}
    for j in range(ny):
        i = 0
        while i < nx:
            if not free[j, i]:
                i += 1
                continue
            k = i
            while k + 1 < nx and free[j, k + 1] and kind[j, k + 1] == kind[j, i]:
                k += 1
            x0, x1 = origin[0] + i * cell, origin[0] + (k + 1) * cell
            y0, y1 = origin[1] + j * cell, origin[1] + (j + 1) * cell
            # glTF axes: (x, up, -y) of the plan
            verts[int(kind[j, i])] += [(x0, 0.0, -y0), (x1, 0.0, -y0), (x1, 0.0, -y1), (x0, 0.0, -y1)]
            i = k + 1
    blob, views, accessors, prims, mats = b"", [], [], [], []
    for k, name in enumerate(names):
        v = np.array(verts[k], "<f4").reshape(-1, 3)
        if len(v) == 0:
            continue
        q = np.arange(0, len(v), 4, dtype="<u4")[:, None]
        idx = (q + np.array([0, 1, 2, 0, 2, 3], "<u4")).ravel().astype("<u4")
        for data, target in ((v.tobytes(), 34962), (idx.tobytes(), 34963)):
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
            blob += data
        accessors.append({"bufferView": len(views) - 2, "componentType": 5126, "count": len(v), "type": "VEC3",
                          "min": v.min(0).tolist(), "max": v.max(0).tolist()})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5125, "count": len(idx), "type": "SCALAR"})
        prims.append({"attributes": {"POSITION": len(accessors) - 2}, "indices": len(accessors) - 1, "material": len(mats)})
        mats.append({"name": name})
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "walk", "mesh": 0}],
           "meshes": [{"name": "walk", "primitives": prims}], "materials": mats, "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    blob += b"\0" * (-len(blob) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def shore_distance(water, shore_px):
    """0 at anything that is not water (and up to 3 px from it), 1 from shore_px away; the frame's edge counts as shore."""
    return np.clip((distance_transform_edt(np.pad(water, 1))[1:-1, 1:-1] - 3.0) / shore_px, 0.0, 1.0)
