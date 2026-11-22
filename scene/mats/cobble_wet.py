"""Wet cobbles with a ground history: worn paths, ruts, puddles in the low spots, drier high ground.

Two parts.

1. `ground_maps(plan)` bakes the history of the courtyard floor into 2D maps in
   world meters, from plan.json (wall footprints, grate, gate, well, cart, shed,
   braziers) and a few named sites. Nothing in it depends on a camera. A ground
   height field is built from physical causes: the camber toward the drain grate,
   slow settlement, wear hollows along the paths, wheel ruts and hoof pits, gutters
   along the wall feet, pooling in the corners, splash trenches under the eaves,
   a hollow in front of the gate, a drain channel from the gate road to the grate
   with an overflow channel on to the parapet, and bowls worn where people stand
   at the fires. Water stands wherever that height is below one water level. The
   level is set so that WATER_COVER of the open floor is under water: connected
   sheets along ruts, channels, gutters and bowls, with the stones of the higher
   ground standing out as islands. The same paths drive the mud, the trodden
   straw, the patches of packed earth, and the drier, lighter setts on the high
   spots and in the rain shadow of the gatehouse and the roofs.

2. `build(mat, nt, bsdf)` is the material. Warped Voronoi setts of 10 to 18 cm give
   the stones, in two sizes: the larger ones lie in relaid patches. Each sett is a
   worn, slightly tilted top with its own gloss. The maps decide where the stones
   are worn into mud, patched with earth, strewn with straw, dry, or under water.
   Standing water is a dark base (brown where wheels and boots stir it up) with a
   mirror (roughness 0.03) and wind-driven ripples whose crests run along x, so a
   lit point is smeared into a streak along y. It carries no emission: the
   reflections are the raytraced scene, so a torch, brazier or door light shows up
   in any puddle that lies between it and the viewer.

The maps are 8-bit images made in memory when the material is built. Their
channels:

    map A   R water depth (signed, see DEPTH_MIN/DEPTH_MAX)   G traffic (wear)
            B wheel ruts                                       A packed earth
    map B   R dryness                                          G straw
            B silt and mud halo                                A hoof pits

Object coordinates are meters because kit.py keeps object scale at 1.
"""

import json
import math
import zlib
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- sett look
STONES_PER_M = 9.0  # stone size is about 1 / this
LARGE_STONES_PER_M = 6.4  # the larger setts of relaid patches
LARGE_PATCH_AT = 0.585  # noise level above which the paving is the larger kind; raise for fewer patches
STONE_RANDOMNESS = 0.8  # 1 gives spiky cells, lower gives rounder, more even stones
STONE_WARP = 0.045  # meters of domain warp: makes the outlines irregular
JOINT_HALF = 0.06  # mud half-width between stones, in stone-cell units
STONE_RELIEF = 0.008  # meters from joint to crown
STONE_TILT = 0.4  # how much each stone slants; each flat top then catches the light on its own
MISSING_SETTS = 0.035  # share of setts that are gone, patched with earth; more along paths
MISSING_EXTRA = 0.06  # extra share on the busiest paths

STONE_COLORS = [  # ramp over the per-stone random value; grey-brown and olive, warmth comes from the fires
    (0.00, (0.066, 0.062, 0.050)),  # dark brown-grey
    (0.30, (0.094, 0.091, 0.070)),  # olive grey-brown
    (0.55, (0.128, 0.125, 0.105)),  # light worn grey
    (0.78, (0.108, 0.108, 0.099)),  # neutral grey
    (1.00, (0.082, 0.083, 0.086)),  # dark grey
]
DRY_LIFT = 0.3  # how much lighter the dry setts are
WEAR_DARKEN = 0.25  # how much darker the stone tops of a busy path are
WEAR_FLATTEN = 0.55  # how far worn setts on a path fade toward one average color
MEAN_STONE = (0.095, 0.092, 0.075)
WORN_FROM, WORN_FULL = 0.1, 0.7  # traffic below this leaves the setts alone, above this the path is fully worn
PATINA = (0.74, 1.18)  # lightness range of the broad washes across the floor
MUD_DARK = (0.066, 0.047, 0.027)
MUD_LIGHT = (0.150, 0.108, 0.060)
EARTH_DARK = (0.034, 0.028, 0.018)
EARTH_LIGHT = (0.060, 0.050, 0.034)  # packed earth: warmer and a touch lighter than the mud
STRAW_COLOR = (0.240, 0.198, 0.092)
DAMP_TINT = (0.53, 0.52, 0.49)
DRY_TINT = (0.90, 0.89, 0.85)
ROUGH_DRY, ROUGH_CROWN, ROUGH_JOINT = 0.58, 0.46, 0.14  # dry stone, damp crowns, damp joints
ROUGH_MUD, ROUGH_EARTH, ROUGH_FRINGE = 0.26, 0.55, 0.18  # trodden wet mud, packed earth, wet film at a puddle's rim
STONE_GLOSS_SPREAD = 0.26  # how far the roughness of one stone top differs from the next
DAMP_SPECULAR = 0.8  # Specular IOR Level of damp stone: a satin sheen

# ---------------------------------------------------------------- water
WATER_BASE = (0.024, 0.027, 0.031)  # deep water over silt: nearly black, the mirror does the rest
TURBID_WATER = (0.058, 0.042, 0.026)  # water churned up by wheels and boots: brown, not black
WATER_SHALLOW = (0.72, 0.67, 0.58)  # stones and mud seen through a film of water
ROUGH_WATER = 0.03
PUDDLE_SPECULAR = 1.0  # Specular IOR Level in puddles (0.5 is the neutral default)
COAT_IOR = 1.8  # water film on dark ground: stronger than real water so it holds a sky sheen from a high view
WATER_COAT = 1.0  # weight of the water film's own reflection over the silt
SETT_CROWN_M = 0.010  # meters a sett crown stands above its joints: crowns stay dry at a puddle's rim
RIPPLE_SCALES = (16.0, 4.5)  # rain ripple noise per meter: fine, swell
RIPPLE_STRETCH = 0.15  # ripples are wind-driven: crests run along x, so a reflection is smeared along y
RIPPLE_TILT = (0.0062, 0.0046)  # meters of height of those two
RING_LAYERS = [(1.15, (0.0, 0.0), 0.20), (0.8, (13.7, 7.3), 0.15)]  # rain rings: (cells per m, offset, share of cells with a ring)
RING_TILT = 0.0018  # meters of height of the rings

# ---------------------------------------------------------------- the baked map
PPM = 48  # map pixels per meter
MAP_X0, MAP_Y0 = -13.8, -15.0  # world meters of the map's lower left corner
MAP_W, MAP_H = 1350, 1200  # pixels; covers x -13.8..14.3 and y -15..10, the whole floor
DEPTH_MIN, DEPTH_MAX = -0.04, 0.08  # water depth range stored in map A, meters; negative is dry ground below the level
GROUND_SEED = 11

WATER_COVER = 0.26  # share of the open floor that stands under water; the water level is found from it
CAMBER_DEPTH, CAMBER_RADIUS = 0.016, 2.2  # the floor falls toward the grate: depth at the rim, 1/e radius in meters
SETTLE = [(6.0, 0.008), (2.4, 0.011), (0.8, 0.0035)]  # (feature size m, meters std) of the uneven ground
HOLLOW_DEPTH = 0.020  # wear hollow at full traffic: paths are worn below the setts around them
RUT_DEPTH = 0.060  # wheel ruts, meters
RUT_GAUGE, RUT_HALF = 1.25, 0.17  # wheel distance and rut half-width, meters
HOOF_DEPTH = 0.040  # hoof pits
GUTTER_DEPTH, GUTTER_AT, GUTTER_WIDTH = 0.022, 0.55, 0.30  # wall-foot gutter: depth, distance from the wall, half-width
CORNER_DEPTH, CORNER_REACH = 0.020, 0.75  # extra sag where two walls meet
DRIP_DEPTH, DRIP_WIDTH = 0.040, 0.24  # splash trench under an eave
GATE_DEPTH = 0.012  # hollow in front of the gate, where everyone stops
DRAIN_DEPTH, DRAIN_WIDTH = 0.024, 0.75  # shallow channel along the middle of the gate road down to the grate
OUTFALL_DEPTH, OUTFALL_WIDTH = 0.026, 0.45  # the overflow channel from the grate to the parapet
BOWL_DEPTH = 0.034  # worn bowls in front of the fires
STAND_DEPTH = 0.022  # bowls worn where people stand around the braziers, the well and the forge
EARTH_DEPTH = 0.007  # packed earth sits lower than the setts around it
SILT_RAISE = 0.012  # silt and rubble banked against the wall foot
MEANDER = 0.22  # meters: how far paths and ruts wander from their drawn line
HIGH_SHARE = (0.72, 0.95)  # ground height quantiles of the open floor between which a sett turns from damp to dry

DRY_UNDER_GATE = 1.4  # meters out from the gatehouse face that stay dry
APRON_FULL, APRON_FADE = 0.25, 0.85  # silt apron along wall bases: solid to here, gone by there, in meters


# ---------------------------------------------------------------- plan and sites
def _plan():
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "plan.json").read_text())
    except (OSError, ValueError):
        return {}


def _wall_rects(plan):
    """(cx, cy, half width, half depth, rotation in radians) of every wall block, as build_block lays them out."""
    out = []
    for b in plan.get("blocks", {}).values():
        if not isinstance(b, dict):
            continue
        if "from" in b:
            ax, ay = b["from"]
            bx, by = b["to"]
            out.append(((ax + bx) / 2, (ay + by) / 2, (math.hypot(bx - ax, by - ay) + b["t"] * 0.5) / 2, b["t"] / 2,
                        math.atan2(by - ay, bx - ax)))
        elif "center" in b:
            out.append((*b["center"], b["size"][0] / 2, b["size"][1] / 2, math.radians(b.get("rot_z", 0))))
    return out


def _gatehouse(plan):
    """The wall block with the gate opening, as a rectangle like _wall_rects gives, or None."""
    for b in plan.get("blocks", {}).values():
        if isinstance(b, dict) and "cut_gate" in b and "center" in b:
            return (*b["center"], b["size"][0] / 2, b["size"][1] / 2, math.radians(b.get("rot_z", 0)))
    return None


def _frame(pos, rot_deg):
    """Local meters of a prop to world: a function (x, y) -> (X, Y), and the prop's rotation in radians."""
    r = math.radians(rot_deg)
    c, sn = math.cos(r), math.sin(r)
    return (lambda x, y: (pos[0] + x * c - y * sn, pos[1] + x * sn + y * c)), r


def _sites(plan):
    """Named places that wear the ground. Props in plan.json win over the defaults.

    The stable and the forge are given as frames (local meters to world), since both are placed
    with a rotation: the stable's open front is local -Y, its roof spans local x -2..2 and
    y -1.65..1.5; the forge's front is local -Y and its work area lies 1 to 2 m in front.
    """
    props = plan.get("props", {})
    south = plan.get("blocks", {}).get("south_parapet")
    parapet = (tuple(south["from"]), tuple(south["to"])) if south else ((-10.4, -12.9), (2.9, -10.4))

    def at(key, default):
        return tuple(props[key]["pos"]) if key in props else default

    def frame(key, pos, rot):
        p = props.get(key)
        return _frame(tuple(p["pos"]) if p else pos, p.get("rot_z", rot) if p else rot)

    return {
        "gate": at("gate_door", (-1.15, 3.0)),
        "well": at("well", (-4.6, -6.9)),
        "cart": at("cart", (2.9, -6.6)),
        "shed": at("shed", (-8.25, 0.87)),
        "brazier": at("brazier", (-7.0, -0.5)),
        "brazier2": at("brazier#2", (-7.6, -7.9)),
        "grate": at("grate", (-0.4, -2.6)),
        "gallows": at("gallows", (5.78, -0.72)),
        "stair": at("wall_stair", (-9.8, -7.6)),
        "parapet": parapet,
        "stable": frame("stable", (9.8, -6.3), -90.0),  # against the east wall, x 8.2..11.3
        "forge": frame("forge", (5.8, -3.95), 0.0),
    }


def _paths(s):
    """Worn routes as waypoint lists: (name, points, half width m, weight 0..1, hooves)."""
    gx, gy = s["gate"]
    wx, wy = s["well"]
    return [
        ("gate road", [(gx, gy - 0.5), (gx + 0.05, 1.2), (gx + 0.2, -0.3)], 1.0, 1.0, False),
        ("cart road", _tracks(s)[0][0] + _tracks(s)[1][0][1:], 0.78, 0.9, False),
        ("stable road", _tracks(s)[0][0] + _tracks(s)[2][0][1:], 0.82, 0.95, True),
        ("well road", [(gx + 0.2, -0.3), (-1.9, -1.8), (-3.2, -3.9), (wx + 0.2, wy + 1.3)], 0.95, 0.9, False),
        ("shed road", [(gx + 0.2, -0.3), (-2.8, -0.8), (-4.9, -1.0), (s["brazier"][0] + 0.2, s["brazier"][1] - 0.8)],
         0.8, 0.85, False),
        ("stair road", [(wx - 0.9, wy - 0.4), (-7.3, -6.9), (s["stair"][0] + 0.6, s["stair"][1] + 0.2)], 0.7, 0.65, False),
        ("gallows spur", [(3.1, -4.5), (3.6, -3.4), (4.0, -2.4)], 0.5, 0.35, False),
        ("parapet walk", _parapet_walk(s), 0.6, 0.5, False),
    ]


def _parapet_walk(s):
    """Where the sentries pace: a line 1.7 m inside the south parapet, from the wall stair eastward."""
    (ax, ay), (bx, by) = s["parapet"]
    length = math.hypot(bx - ax, by - ay)
    nx, ny = -(by - ay) / length, (bx - ax) / length
    return [(ax + (bx - ax) * t + nx * 1.7, ay + (by - ay) * t + ny * 1.7) for t in (0.08, 0.3, 0.55, 0.8)]


def _tracks(s):
    """Wheel tracks as (waypoints, point before them): the gate road, then the cart and the stable branches.

    Each track is the line two wheel ruts follow. The branches start at the fork and take the
    gate road's direction with them.
    """
    gx, gy = s["gate"]
    cx, cy = s["cart"]
    stable = s["stable"][0]
    trunk = [(gx, gy - 0.5), (gx + 0.05, 1.2), (gx + 0.2, -0.3), (0.7, -1.4), (1.8, -3.0)]
    cart = [(1.8, -3.0), (cx - 0.5, cy + 1.7), (cx - 0.1, cy + 0.9)]
    forge = s["forge"][0]
    to_stable = [(1.8, -3.0), (3.1, -4.5), forge(-1.2, -2.2), stable(-0.3, -3.2), stable(0.0, -1.9)]
    return [(trunk, None), (cart, trunk[-2]), (to_stable, trunk[-2])]


def _drain_line(s):
    """The channel water follows from the gate down the middle of the road to the grate."""
    gx, gy = s["gate"]
    grate = s["grate"]
    return [(gx + 0.1, gy - 2.6), (gx + 0.3, -0.4), (grate[0] - 0.3, grate[1] + 1.2), (grate[0], grate[1] + 0.2),
            (grate[0] - 0.1, grate[1] - 1.4), (grate[0] - 0.6, grate[1] - 3.0)]


def _outfall(s):
    """The stone-lined channel that carries the grate's overflow south to a scupper in the parapet."""
    grate = s["grate"]
    (ax, ay), (bx, by) = s["parapet"]
    t = (grate[0] - 0.6 - ax) / (bx - ax)
    return [(grate[0] - 0.6, grate[1] - 3.0), (grate[0] - 1.1, grate[1] - 5.6), (grate[0] - 1.4, ay + (by - ay) * t + 0.9)]


def _spline(pts, per=12, lead=None):
    """Catmull-Rom curve through the waypoints, so ruts and paths bend smoothly instead of kinking.

    `lead` is the point before the first waypoint, which a branch needs to leave its trunk without a kink.
    """
    p = [np.array(q, float) for q in pts]
    p = [np.array(lead, float) if lead else 2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0.0, 1.0, per, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(p[-2])
    return [(float(q[0]), float(q[1])) for q in out]


def _discs(s):
    """Trodden standing places: (center, radius m, weight): around the braziers, the well, in front of the forge and stable."""
    stable, forge = s["stable"][0], s["forge"][0]
    return [
        (s["brazier"], 1.15, 0.7),
        (s["brazier2"], 1.1, 0.6),
        (s["well"], 1.7, 0.75),
        (forge(0.4, -1.6), 1.6, 0.8),
        (stable(0.9, -2.5), 1.4, 0.85),
        (stable(-0.9, -2.5), 1.4, 0.85),
        (stable(0.0, -3.6), 1.5, 0.65),
    ]


def _bowls(s):
    """Shallow low places (cx, cy, half length m, half width m, rotation rad) where water gathers in front of the fires.

    People stand there to warm their hands and the ground has been worn down, one in front of each
    brazier, one under the gate torches and one at the forge mouth.
    """
    forge, forge_rot = s["forge"]
    fx, fy = forge(0.0, -1.9)
    gx = s["gate"][0]
    return [
        (s["brazier"][0] + 0.3, s["brazier"][1] - 1.9, 1.5, 0.75, 0.10),
        (s["brazier2"][0] + 0.3, s["brazier2"][1] - 1.6, 1.5, 0.70, -0.12),
        (gx - 2.6, -1.9, 1.5, 0.70, 0.05),
        (fx, fy, 1.6, 0.80, forge_rot),
    ]


def _roofs(s):
    """Footprints (cx, cy, half x, half y, rotation rad) that keep the rain off the ground below."""
    shed = s["shed"]
    stable, rot = s["stable"]
    return [
        (shed[0], shed[1], 2.2, 2.15, 0.0),
        (*s["gallows"], 1.8, 1.5, math.radians(-46.0)),
        (*s["well"], 1.1, 0.95, 0.0),
        (*stable(0.0, -0.075), 2.0, 1.575, rot),
    ]


def _drips(s):
    """Eave lines where roof water falls: ((x0, y0), (x1, y1)) just outside the roof edge."""
    shed, well, stable = s["shed"], s["well"], s["stable"][0]
    return [
        ((shed[0] - 2.2, shed[1] - 2.4), (shed[0] + 2.2, shed[1] - 2.4)),
        ((well[0] - 1.1, well[1] - 1.12), (well[0] + 1.1, well[1] - 1.12)),
        ((well[0] - 1.1, well[1] + 1.12), (well[0] + 1.1, well[1] + 1.12)),
        (stable(-2.0, -1.8), stable(2.0, -1.8)),
    ]


# ---------------------------------------------------------------- numpy helpers
def _grid():
    xs = MAP_X0 + (np.arange(MAP_W) + 0.5) / PPM
    ys = MAP_Y0 + (np.arange(MAP_H) + 0.5) / PPM
    X, Y = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
    return X, Y


def _smooth(e0, e1, x):
    """GLSL smoothstep; e0 > e1 gives a falling edge."""
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _blur(a, sigma_m):
    """Gaussian blur through the FFT; the map edges wrap, which is outside the floor."""
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None, :]
    sp = sigma_m * PPM
    gain = np.exp(-2.0 * math.pi ** 2 * sp ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * gain, s=a.shape).astype(np.float32)


def _fbm(rng, size_m, octaves=3, gain=0.55):
    """Smooth noise of unit standard deviation with features of about size_m."""
    out = np.zeros((MAP_H, MAP_W), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        n = _blur(rng.standard_normal((MAP_H, MAP_W)).astype(np.float32), size_m * 0.35 / 2 ** o)
        out += n / n.std() * amp
        norm += amp * amp
        amp *= gain
    return out / math.sqrt(norm)


def _segment(X, Y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    return np.hypot(X - (a[0] + t * dx), Y - (a[1] + t * dy)), t, math.hypot(dx, dy)


def _polyline(X, Y, pts, offset=0.0):
    """Distance to a waypoint line (every segment shifted sideways by `offset`) and arc length at the nearest point."""
    best = np.full(X.shape, 1e9, np.float32)
    along = np.zeros(X.shape, np.float32)
    start = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, ny = -(b[1] - a[1]) / length * offset, (b[0] - a[0]) / length * offset
        d, t, _ = _segment(X, Y, (a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny))
        closer = d < best
        best = np.where(closer, d, best)
        along = np.where(closer, start + t * length, along)
        start += length
    return best, along


def _point_on(pts, s):
    """Point, and unit direction, at arc length s along a waypoint line."""
    for a, b in zip(pts[:-1], pts[1:]):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if s <= length:
            u = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            return (a[0] + u[0] * s, a[1] + u[1] * s), u
        s -= length
    return None, None


def _rect(X, Y, r):
    """Meters from each point to a rotated rectangle (0 inside)."""
    cx, cy, hx, hy, rot = r
    c, s = math.cos(rot), math.sin(rot)
    px, py = X - cx, Y - cy
    qx = np.maximum(np.abs(px * c + py * s) - hx, 0.0)
    qy = np.maximum(np.abs(-px * s + py * c) - hy, 0.0)
    return np.hypot(qx, qy)


def _inside(X, Y, r, margin=0.0):
    """1 inside a rotated rectangle grown by `margin`, 0 outside, soft over 0.15 m."""
    cx, cy, hx, hy, rot = r
    c, s = math.cos(rot), math.sin(rot)
    px, py = X - cx, Y - cy
    q = np.maximum(np.abs(px * c + py * s) - hx - margin, np.abs(-px * s + py * c) - hy - margin)
    return _smooth(0.08, -0.08, q)


def _in_polygon(X, Y, poly):
    """True inside a polygon (even-odd rule), for a list of (x, y) corners."""
    inside = np.zeros(X.shape, bool)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if y0 == y1:
            continue
        crosses = (Y < y0) != (Y < y1)
        inside ^= crosses & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
    return inside


def _window(X, Y, cx, cy, reach):
    """Slices of the map around a world point, for painting small marks."""
    i0 = max(int((cy - reach - MAP_Y0) * PPM), 0)
    i1 = min(int((cy + reach - MAP_Y0) * PPM) + 1, MAP_H)
    j0 = max(int((cx - reach - MAP_X0) * PPM), 0)
    j1 = min(int((cx + reach - MAP_X0) * PPM) + 1, MAP_W)
    return slice(i0, i1), slice(j0, j1)


# ---------------------------------------------------------------- the ground history
def _stream(name):
    """A random generator of its own for each feature, so tuning one leaves the others where they are."""
    return np.random.default_rng([GROUND_SEED, zlib.crc32(name.encode())])


def ground_maps(plan):
    """All 2D fields of the floor, each (MAP_H, MAP_W) float32 with row 0 at MAP_Y0. See the module docstring."""
    rng = _stream("paths")
    X, Y = _grid()
    s = _sites(plan)
    walls = _wall_rects(plan)

    # ---- walls: distance to the nearest face, and where two walls meet
    reach = [np.exp(-_rect(X, Y, w) / CORNER_REACH) for w in walls]
    d_wall = np.min([_rect(X, Y, w) for w in walls], axis=0) if walls else np.full(X.shape, 9.0, np.float32)
    corner = np.clip(np.sum(reach, axis=0) - np.max(reach, axis=0), 0.0, 1.0) if walls else 0 * X
    wander = _fbm(_stream('wander'), 1.6, 2) * 0.12  # meters the wall-foot features wobble

    # ---- paths: traffic, wheel ruts, hoof pits
    Xw = X + _fbm(rng, 3.2, 3) * MEANDER
    Yw = Y + _fbm(rng, 3.2, 3) * MEANDER
    traffic = np.zeros_like(X)
    ruts = np.zeros_like(X)
    hooves = np.zeros_like(X)
    patchy = _fbm(rng, 1.1, 2)
    rut_break = _fbm(rng, 1.3, 2)
    for _, pts, half, weight, hoofed in _paths(s):
        pts = _spline(pts)
        d = _polyline(Xw, Yw, pts)[0]
        t = weight * _smooth(half * 1.3, half * 0.3, d) * np.clip(0.8 + 0.2 * patchy, 0.0, 1.0)
        traffic = 1.0 - (1.0 - traffic) * (1.0 - t)
        if hoofed:
            length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:]))
            step = 0
            for sl in np.arange(0.4, length - 0.2, 0.34):
                (px, py), (ux, uy) = _point_on(pts, sl)
                side = 1.0 if step % 2 == 0 else -1.0
                step += 1
                px += -uy * side * 0.2 + rng.normal(0, 0.05) + ux * rng.normal(0, 0.05)
                py += ux * side * 0.2 + rng.normal(0, 0.05) + uy * rng.normal(0, 0.05)
                rows, cols = _window(X, Y, px, py, 0.35)
                u = (X[rows, cols] - px) * ux + (Y[rows, cols] - py) * uy
                v = -(X[rows, cols] - px) * uy + (Y[rows, cols] - py) * ux
                size = rng.uniform(0.9, 1.25)
                pit = np.exp(-(u * u / (2 * (0.085 * size) ** 2) + v * v / (2 * (0.058 * size) ** 2)))
                hooves[rows, cols] = np.maximum(hooves[rows, cols], pit * weight)
    for track, lead in _tracks(s):
        pts = _spline(track, lead=lead)
        dr = np.minimum(_polyline(Xw, Yw, pts, RUT_GAUGE / 2)[0], _polyline(Xw, Yw, pts, -RUT_GAUGE / 2)[0])
        ruts = np.maximum(ruts, _smooth(RUT_HALF * 1.6, RUT_HALF * 0.35, dr) * _smooth(-2.4, -1.1, rut_break))
    stand = np.zeros_like(X)
    for (cx, cy), radius, weight in _discs(s):
        dist = np.hypot(Xw - cx, Yw - cy)
        t = weight * _smooth(radius + 0.45, radius - 0.15, dist) * np.clip(0.8 + 0.2 * patchy, 0.0, 1.0)
        traffic = 1.0 - (1.0 - traffic) * (1.0 - t)
        stand = np.maximum(stand, weight * _smooth(radius * 1.1, radius * 0.2, dist))
    traffic = np.clip(traffic, 0.0, 1.0)

    # ---- rain shadow and drips
    shadow = np.max([_inside(X, Y, r) for r in _roofs(s)], axis=0)
    drip = np.zeros_like(X)
    pool = _smooth(-0.5, 0.5, _fbm(_stream('drip'), 0.9, 2))  # a drip trench holds water in stretches
    for a, b in _drips(s):
        d, _, _ = _segment(X, Y, a, b)
        drip = np.maximum(drip, np.exp(-(d / DRIP_WIDTH) ** 2) * (0.55 + 0.45 * pool))
    drip *= 1.0 - shadow

    # ---- the front of the gate: a worn hollow where carts and people stop
    gx, gy = s["gate"]
    gate_hollow = np.exp(-(((X - gx) / 1.9) ** 2 + ((Y - (gy - 1.25)) / 0.62) ** 2))

    # ---- bowls in front of the fires, with ragged outlines
    bowls = np.zeros_like(X)
    ragged_edge = _fbm(_stream('bowls'), 0.8, 2) * 0.12
    for cx, cy, hx, hy, rot in _bowls(s):
        c, sn = math.cos(rot), math.sin(rot)
        u = ((X - cx) * c + (Y - cy) * sn) / hx
        v = (-(X - cx) * sn + (Y - cy) * c) / hy
        bowls = np.maximum(bowls, _smooth(1.0, 0.3, np.hypot(u, v) + ragged_edge))

    # ---- the drain channel: rain runs down the middle of the gate road to the grate
    drain = np.exp(-(_polyline(Xw, Yw, _spline(_drain_line(s)))[0] / DRAIN_WIDTH) ** 2)
    outfall = np.exp(-(_polyline(Xw, Yw, _spline(_outfall(s), lead=_drain_line(s)[-2]))[0] / OUTFALL_WIDTH) ** 2)
    outfall *= 0.45 + 0.55 * _smooth(-0.6, 0.6, _fbm(_stream("outfall"), 1.2, 2))  # it silts up in stretches

    # ---- the ground height, meters relative to the datum
    d_grate = np.hypot(X - s["grate"][0], Y - s["grate"][1])
    base = -CAMBER_DEPTH * np.exp(-(d_grate / CAMBER_RADIUS) ** 2)
    for size, std in SETTLE:
        base += _fbm(_stream(f'settle{size}'), size, 3 if size > 1 else 2) * std
    gutter = np.exp(-(((d_wall + wander) - GUTTER_AT) / GUTTER_WIDTH) ** 2) * (0.35 + 0.65 * _smooth(-0.8, 0.5, _fbm(_stream('gutter'), 1.7, 2)))
    gutter = np.maximum(gutter * 0.8, corner * (1.0 - _smooth(0.25, 1.1, d_wall)))
    apron = _smooth(APRON_FADE, APRON_FULL, d_wall + wander * 1.8)

    earth = _earth_patches(_stream('earth'), X, Y, d_wall, traffic, shadow)
    ground = (base - HOLLOW_DEPTH * _blur(traffic, 0.22) - RUT_DEPTH * ruts * np.clip(0.75 + 0.25 * rut_break, 0.3, 1.2)
              - HOOF_DEPTH * hooves - GUTTER_DEPTH * gutter * (1.0 - apron * 0.5) - CORNER_DEPTH * corner * 0.5
              - DRIP_DEPTH * drip - GATE_DEPTH * gate_hollow - DRAIN_DEPTH * drain - OUTFALL_DEPTH * outfall - STAND_DEPTH * stand - BOWL_DEPTH * bowls
              - EARTH_DEPTH * earth + SILT_RAISE * apron * (1.0 - gutter))
    ground += 0.03 * shadow  # sheltered ground stays above the water

    # ---- water: the level is where the given share of the open floor lies below it
    open_floor = _in_polygon(X, Y, plan["platform"]["polygon"]) & (d_wall > 0.4) & (shadow < 0.5)
    level = float(np.clip(np.quantile(ground[open_floor], WATER_COVER), -0.07, 0.0))
    depth = np.clip(level - ground, DEPTH_MIN, DEPTH_MAX)
    standing = _smooth(0.0, 0.004, depth)
    halo = np.clip(_blur(standing, 0.30) * 2.2, 0.0, 1.0) * (1.0 - standing)

    # ---- dry setts: the highest ground, the lee of the gatehouse, the shelter of roofs
    q_lo, q_hi = np.quantile(ground[open_floor], HIGH_SHARE)
    high = _smooth(q_lo, q_hi, ground)
    gatehouse = _gatehouse(plan)
    lee = _smooth(DRY_UNDER_GATE, 0.5, _rect(X, Y, gatehouse)) * 0.9 if gatehouse else 0 * X
    dry = np.clip(np.maximum(np.maximum(high, lee) * (1.0 - 0.75 * traffic), shadow * 0.9) * (1.0 - standing), 0.0, 1.0)

    straw = _straw(_stream('straw'), X, Y, s, plan, traffic, shadow)
    silt = np.clip(np.maximum(apron * 0.9, halo), 0.0, 1.0)

    return {
        "depth": depth, "traffic": traffic, "ruts": np.clip(ruts, 0.0, 1.0), "earth": earth,
        "dry": dry, "straw": straw, "silt": silt, "hooves": np.clip(hooves, 0.0, 1.0),
        "ground": ground, "walls": d_wall,
    }


def _earth_patches(rng, X, Y, d_wall, traffic, shadow):
    """Soft blobs of packed earth where setts have been lost: mostly on the busy paths, some at wall feet."""
    out = np.zeros_like(X)
    placed, tries = 0, 0
    while placed < 46 and tries < 4000:
        tries += 1
        x, y = rng.uniform(-12.5, 12.8), rng.uniform(-13.2, 8.6)
        i, j = int((y - MAP_Y0) * PPM), int((x - MAP_X0) * PPM)
        if d_wall[i, j] < 0.15:
            continue
        chance = 0.10 + 0.9 * traffic[i, j] + 0.25 * math.exp(-d_wall[i, j] / 0.6)
        if rng.random() > chance * (1.0 - shadow[i, j] * 0.6):
            continue
        placed += 1
        r0 = rng.uniform(0.12, 0.30) * (1.0 + 0.5 * traffic[i, j])
        rows, cols = _window(X, Y, x, y, r0 * 2.4)
        patch = np.zeros(X[rows, cols].shape, np.float32)
        for _ in range(rng.integers(3, 7)):
            ox, oy = rng.normal(0, r0 * 0.7, 2)
            r = r0 * rng.uniform(0.3, 0.85)
            d = np.hypot(X[rows, cols] - (x + ox), Y[rows, cols] - (y + oy))
            patch = np.maximum(patch, _smooth(r * 1.15, r * 0.55, d))
        out[rows, cols] = np.maximum(out[rows, cols], patch)
    return out


def _straw(rng, X, Y, s, plan, traffic, shadow):
    """Straw trodden into the setts: around the shed and the stable, the piles in the plan, the cart, the forge."""
    out = np.zeros_like(X)

    def blob(c, sigma, amp):
        return amp * np.exp(-((X - c[0]) ** 2 + (Y - c[1]) ** 2) / (2 * sigma ** 2))

    for key, p in plan.get("props", {}).items():
        if key.split("#")[0] == "straw_pile":
            out += blob(p["pos"], 0.85 * p.get("scale", 1.0), 0.8)
    out += blob((s["shed"][0] + 0.5, s["shed"][1] - 0.8), 1.7, 0.9)
    out += 0.7 * _inside(X, Y, _roofs(s)[0], margin=0.3)
    stable, forge = s["stable"][0], s["forge"][0]
    out += blob(stable(0.0, -2.2), 1.9, 0.9) + 0.8 * _inside(X, Y, _roofs(s)[3], margin=0.3)
    out += blob(forge(0.4, -1.6), 1.2, 0.35)
    out += blob((s["cart"][0] - 0.4, s["cart"][1] + 0.4), 1.5, 0.45)
    stable_road = _polyline(X, Y, _spline(_tracks(s)[0][0] + _tracks(s)[2][0][1:]))[0]
    out += 0.45 * _smooth(1.2, 0.2, stable_road) * traffic
    return np.clip(out * np.clip(0.65 + 0.35 * _fbm(rng, 0.8, 2), 0.2, 1.2), 0.0, 1.0)


# ---------------------------------------------------------------- images
def _image(name, channels):
    """An 8-bit data image, one channel per entry, in the order of `channels`."""
    import bpy
    data = np.clip(np.stack(channels, axis=-1), 0.0, 1.0).astype(np.float32)
    img = bpy.data.images.new(name, MAP_W, MAP_H, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(data.ravel())
    img.update()
    try:
        img.pack()  # a saved .blend keeps the maps
    except RuntimeError:
        pass
    return img


def ground_images(plan):
    m = ground_maps(plan)
    depth = (m["depth"] - DEPTH_MIN) / (DEPTH_MAX - DEPTH_MIN)
    a = _image("floor_map_a", [depth, m["traffic"], m["ruts"], m["earth"]])
    b = _image("floor_map_b", [m["dry"], m["straw"], m["silt"], m["hooves"]])
    return a, b


# ---------------------------------------------------------------- node helpers
def _link(nt, sock, value):
    if hasattr(value, "node"):
        nt.links.new(value, sock)
    elif value is not None:
        if sock.type == "RGBA" and len(value) == 3:
            value = (*value, 1.0)
        sock.default_value = value


def _node(nt, idname, inputs=None, **attrs):
    n = nt.nodes.new(idname)
    for k, v in attrs.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        _link(nt, n.inputs[k], v)
    return n


def _math(nt, op, a, b=None, c=None, clamp=False):
    n = _node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)):
        _link(nt, n.inputs[i], v)
    return n.outputs[0]


def _vec(nt, op, a, b=None, c=None):
    n = _node(nt, "ShaderNodeVectorMath", operation=op)
    for i, v in enumerate((a, b, c)):
        _link(nt, n.inputs[i], v)
    return n.outputs[0]


def _range(nt, value, lo, hi, to_lo=0.0, to_hi=1.0, smooth=False):
    n = _node(nt, "ShaderNodeMapRange",
              {"Value": value, "From Min": lo, "From Max": hi, "To Min": to_lo, "To Max": to_hi},
              interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
    return n.outputs["Result"]


def _mix(nt, fac, a, b, blend="MIX"):
    n = _node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[6], a)
    _link(nt, n.inputs[7], b)
    return n.outputs[2]


def _mix_vec(nt, fac, a, b):
    n = _node(nt, "ShaderNodeMix", data_type="VECTOR")
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[4], a)
    _link(nt, n.inputs[5], b)
    return n.outputs[1]


def _noise(nt, vec, scale, detail=2.0, dims="3D", rough=0.5, distortion=0.0):
    n = _node(nt, "ShaderNodeTexNoise",
              {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": distortion},
              noise_dimensions=dims)
    return n.outputs["Fac"]


def _xyz(nt, vec):
    n = _node(nt, "ShaderNodeSeparateXYZ", {"Vector": vec})
    return n.outputs["X"], n.outputs["Y"], n.outputs["Z"]


def _mix_float(nt, fac, a, b):
    n = _node(nt, "ShaderNodeMix", data_type="FLOAT")
    _link(nt, n.inputs[0], fac)
    _link(nt, n.inputs[2], a)
    _link(nt, n.inputs[3], b)
    return n.outputs[0]


def _sett_layer(nt, warped, per_m):
    """One Voronoi paving: joint distance, per-stone random values, height tilt."""
    args = {"Vector": warped, "Scale": per_m, "Randomness": STONE_RANDOMNESS}
    edge = _node(nt, "ShaderNodeTexVoronoi", args, voronoi_dimensions="2D",
                 feature="DISTANCE_TO_EDGE").outputs["Distance"]
    cell = _node(nt, "ShaderNodeTexVoronoi", args, voronoi_dimensions="2D", feature="F1")
    rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": cell.outputs["Color"]})
    value, tilt_x, tilt_y = rnd.outputs["Red"], rnd.outputs["Green"], rnd.outputs["Blue"]

    # offset from the stone center in cell units; tilt makes each stone a slanted plane
    scaled = _node(nt, "ShaderNodeVectorMath", {0: warped, 3: per_m}, operation="SCALE").outputs[0]
    lx, ly, _ = _xyz(nt, _vec(nt, "SUBTRACT", scaled, cell.outputs["Position"]))
    tilt = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tilt_x, 0.5), lx),
                 _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tilt_y, 0.5), ly))
    return edge, value, tilt, tilt_x, tilt_y


def _stones(nt, pos):
    """Warped Voronoi setts of two sizes: joint distance, per-stone values, height tilt, two random values.

    Patches of larger setts, where the paving was relaid, sit in the field of smaller ones.
    A seam of joint runs along the border of a patch.
    """
    wobble = _node(nt, "ShaderNodeTexNoise", {"Vector": pos, "Scale": 7.0, "Detail": 2.0, "Roughness": 0.5},
                   noise_dimensions="3D").outputs["Color"]
    warped = _vec(nt, "MULTIPLY_ADD", _vec(nt, "SUBTRACT", wobble, (0.5, 0.5, 0.5)),
                  (STONE_WARP * 2, STONE_WARP * 2, 0.0), pos)
    small = _sett_layer(nt, warped, STONES_PER_M)
    large = _sett_layer(nt, warped, LARGE_STONES_PER_M)
    field = _noise(nt, pos, 0.28, 2.0, "2D")
    patch = _range(nt, field, LARGE_PATCH_AT - 0.004, LARGE_PATCH_AT + 0.004)
    mixed = [_mix_float(nt, patch, a, b) for a, b in zip(small, large)]
    seam = _math(nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", field, LARGE_PATCH_AT)), 14.0)
    mixed[0] = _math(nt, "MINIMUM", mixed[0], seam)
    return mixed


def water_ripples(nt, pos):
    """Height (0.03 m bump distance) of a puddle surface; also used by mud.py.

    Fine ripples and a slow swell, wind-driven: their crests run along x, so a lit
    point is smeared along y into a streak. Rain rings from two sparse Voronoi layers
    sit on top, each ring with its own size and wavelength.
    """
    crests = _vec(nt, "MULTIPLY", pos, (RIPPLE_STRETCH, 1.0, 1.0))
    fine = _noise(nt, crests, RIPPLE_SCALES[0], 2.0, "3D", rough=0.6)
    swell = _noise(nt, crests, RIPPLE_SCALES[1], 2.0, "3D", rough=0.5)
    rings = 0.0
    for scale, offset, cover in RING_LAYERS:
        cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": _vec(nt, "ADD", pos, (*offset, 0.0)), "Scale": scale,
                                                   "Randomness": 1.0}, voronoi_dimensions="2D", feature="F1")
        rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": cell.outputs["Color"]})
        r = cell.outputs["Distance"]  # 0 at the center, about 0.5 at the cell edge
        on = _range(nt, rnd.outputs["Red"], 1.0 - cover - 0.03, 1.0 - cover)
        radius = _math(nt, "MULTIPLY_ADD", rnd.outputs["Green"], 0.22, 0.18)  # each ring has its own size
        waves = _math(nt, "MULTIPLY_ADD", rnd.outputs["Blue"], 3.0, 4.0)  # and its own wavelength
        wave = _math(nt, "SINE", _math(nt, "MULTIPLY", r, _math(nt, "MULTIPLY", waves, 2 * math.pi)))
        fade = _range(nt, r, 0.04, radius, 1.0, 0.0, smooth=True)
        rings = _math(nt, "ADD", rings, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", wave, fade), on))
    surface = _math(nt, "ADD", _math(nt, "MULTIPLY", fine, RIPPLE_TILT[0] / 0.03),
                    _math(nt, "MULTIPLY", swell, RIPPLE_TILT[1] / 0.03))
    return _math(nt, "ADD", surface, _math(nt, "MULTIPLY", rings, RING_TILT / 0.03))


def _strands(nt, pos, per_m, length, width):
    """Loose straw: one random-angled stalk per Voronoi cell, 1 on the stalk and 0 off it."""
    cell = _node(nt, "ShaderNodeTexVoronoi", {"Vector": pos, "Scale": per_m, "Randomness": 1.0},
                 voronoi_dimensions="2D", feature="F1")
    rnd = _node(nt, "ShaderNodeSeparateColor", {"Color": cell.outputs["Color"]})
    angle = _math(nt, "MULTIPLY", rnd.outputs["Green"], math.pi)
    ca, sa = _math(nt, "COSINE", angle), _math(nt, "SINE", angle)
    scaled = _node(nt, "ShaderNodeVectorMath", {0: pos, 3: per_m}, operation="SCALE").outputs[0]
    lx, ly, _ = _xyz(nt, _vec(nt, "SUBTRACT", scaled, cell.outputs["Position"]))
    along = _math(nt, "ADD", _math(nt, "MULTIPLY", lx, ca), _math(nt, "MULTIPLY", ly, sa))
    across = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", ly, ca), _math(nt, "MULTIPLY", lx, sa))
    stalk = _math(nt, "MULTIPLY",
                  _range(nt, _math(nt, "ABSOLUTE", across), width * per_m, width * per_m * 0.4, 0.0, 1.0, smooth=True),
                  _range(nt, _math(nt, "ABSOLUTE", along), length * per_m, length * per_m * 0.6, 0.0, 1.0, smooth=True))
    return _math(nt, "MULTIPLY", stalk, _range(nt, rnd.outputs["Red"], 0.25, 0.4))  # not every cell holds a stalk


# ---------------------------------------------------------------- material
def build(mat, nt, bsdf):
    plan = _plan()
    img_a, img_b = ground_images(plan)
    pos = _node(nt, "ShaderNodeTexCoord").outputs["Object"]
    x, y, _ = _xyz(nt, pos)

    # ---- the baked ground history
    sx, sy = MAP_W / PPM, MAP_H / PPM
    uv = _node(nt, "ShaderNodeCombineXYZ", {"X": _math(nt, "MULTIPLY_ADD", x, 1.0 / sx, -MAP_X0 / sx),
                                            "Y": _math(nt, "MULTIPLY_ADD", y, 1.0 / sy, -MAP_Y0 / sy)}).outputs[0]
    tex_a = _node(nt, "ShaderNodeTexImage", {"Vector": uv}, interpolation="Linear", extension="EXTEND")
    tex_a.image = img_a
    tex_b = _node(nt, "ShaderNodeTexImage", {"Vector": uv}, interpolation="Linear", extension="EXTEND")
    tex_b.image = img_b
    sep_a = _node(nt, "ShaderNodeSeparateColor", {"Color": tex_a.outputs["Color"]})
    sep_b = _node(nt, "ShaderNodeSeparateColor", {"Color": tex_b.outputs["Color"]})
    water_m = _math(nt, "MULTIPLY_ADD", sep_a.outputs["Red"], DEPTH_MAX - DEPTH_MIN, DEPTH_MIN)
    traffic, ruts, earth_map = sep_a.outputs["Green"], sep_a.outputs["Blue"], tex_a.outputs["Alpha"]
    traffic = _range(nt, traffic, WORN_FROM, WORN_FULL, smooth=True)  # a path has a body and an edge
    dry, straw_density, silt, hooves = sep_b.outputs["Red"], sep_b.outputs["Green"], sep_b.outputs["Blue"], tex_b.outputs["Alpha"]

    edge, stone_value, tilt, tilt_x, stone_rand = _stones(nt, pos)
    crown_mask = _range(nt, edge, 0.04, 0.12, smooth=True)  # 1 on a stone's crown, 0 in the joint

    # ---- stone height, and from it where stones stand out of shallow water
    crown = _math(nt, "POWER", _range(nt, edge, 0.0, 0.26, smooth=True), 0.7)  # a rounded shoulder, then a worn top
    stone_height = _math(nt, "MULTIPLY", crown, _math(nt, "ADD", _math(nt, "MULTIPLY_ADD", stone_value, 0.25, 0.6),
                                                      _math(nt, "MULTIPLY", tilt, STONE_TILT)))
    hammered = _math(nt, "ADD", _math(nt, "MULTIPLY", _noise(nt, pos, 18.0, 2.0, "2D"), 0.14),
                     _math(nt, "MULTIPLY", _noise(nt, pos, 55.0, 2.0, "2D"), 0.08))  # tool marks and wear on the tops
    stone_height = _math(nt, "ADD", stone_height, _math(nt, "MULTIPLY", hammered, _math(nt, "MINIMUM", crown, 1.0)))

    # ---- earth: patches from the map and single lost setts, both with ragged edges
    ragged = _noise(nt, pos, 12.0, 3.0, "2D")
    missing_at = _math(nt, "SUBTRACT", 1.0 - MISSING_SETTS, _math(nt, "MULTIPLY", traffic, MISSING_EXTRA))
    lost = _range(nt, stone_rand, missing_at, _math(nt, "ADD", missing_at, 0.012))
    earth = _math(nt, "MAXIMUM", lost,
                  _range(nt, _math(nt, "ADD", earth_map, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", ragged, 0.5), 0.55)),
                         0.42, 0.55, smooth=True))

    # ---- water depth at this sett: the map's level minus the crown that stands above it
    micro = _math(nt, "MULTIPLY", stone_height, SETT_CROWN_M * 1.0)
    micro = _math(nt, "MULTIPLY", micro, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", earth, 0.8)))
    depth = _math(nt, "ADD", _math(nt, "SUBTRACT", water_m, micro),
                  _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _noise(nt, pos, 40.0, 2.0, "2D"), 0.5), 0.003))
    puddle = _range(nt, depth, 0.0002, 0.0035, smooth=True)  # 1 under water
    deep = _range(nt, depth, 0.008, 0.06, smooth=True)  # water gets black as it gets deep
    fringe = _math(nt, "MULTIPLY", _range(nt, depth, -0.018, 0.0, smooth=True), _math(nt, "SUBTRACT", 1.0, puddle))
    soak = _range(nt, depth, -0.06, -0.004, smooth=True)  # wet ground around water

    # ---- where it is muddy: trodden paths, joints, silt near water and walls, wet rims
    wet_spots = _noise(nt, pos, 0.9, 4.0, "2D", distortion=0.2)
    smear = _range(nt, _noise(nt, pos, 3.5, 3.0, "2D"), 0.3, 0.7, smooth=True)
    trodden = _math(nt, "MULTIPLY", traffic, _math(nt, "MULTIPLY_ADD", _range(nt, wet_spots, 0.3, 0.55), 0.3, 0.7))
    joint_half = _math(nt, "ADD", JOINT_HALF, _math(nt, "ADD", _math(nt, "MULTIPLY", traffic, 0.05), _math(nt, "MULTIPLY", silt, 0.03)))
    joint = _range(nt, _math(nt, "SUBTRACT", edge, 0.0), joint_half, _math(nt, "ADD", joint_half, 0.07), 1.0, 0.0, smooth=True)
    mud = _math(nt, "MAXIMUM", joint, _math(nt, "MULTIPLY", trodden, _math(nt, "MULTIPLY_ADD", smear, 0.25, 0.75)))
    silt_cover = _math(nt, "MULTIPLY", silt, _range(nt, _noise(nt, pos, 22.0, 3.0, "2D"), 0.25, 0.5, 0.7, 1.0))
    mud = _math(nt, "MAXIMUM", mud, _math(nt, "MAXIMUM", silt_cover, _math(nt, "MULTIPLY", fringe, 0.9)))
    mud = _math(nt, "MAXIMUM", mud, _math(nt, "MULTIPLY", ruts, 0.9))

    # ---- color ----
    ramp = _node(nt, "ShaderNodeValToRGB", {"Fac": stone_value})
    ramp.color_ramp.elements[0].position = STONE_COLORS[0][0]
    ramp.color_ramp.elements[0].color = (*STONE_COLORS[0][1], 1)
    ramp.color_ramp.elements[1].position = STONE_COLORS[-1][0]
    ramp.color_ramp.elements[1].color = (*STONE_COLORS[-1][1], 1)
    for p, c in STONE_COLORS[1:-1]:
        ramp.color_ramp.elements.new(p).color = (*c, 1)
    grain = _range(nt, _noise(nt, pos, 34.0, 3.0, "2D"), 0.25, 0.75, 0.7, 1.2)
    worn = _range(nt, edge, 0.12, 0.45, 0.80, 1.12, smooth=True)  # crowns are lighter, edges darker
    patina = _range(nt, _noise(nt, pos, 0.5, 4.0, "2D", rough=0.55), 0.3, 0.7, PATINA[0], PATINA[1])  # wet and dry washes, a few meters wide
    patina = _math(nt, "MULTIPLY", patina, _range(nt, _noise(nt, pos, 0.17, 3.0, "2D"), 0.3, 0.7, 0.9, 1.1))
    lift = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "ADD", 1.0, _math(nt, "MULTIPLY", dry, DRY_LIFT)),
                                      _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", traffic, WEAR_DARKEN))), patina)
    stone = _mix(nt, 1.0, _mix(nt, 1.0, ramp.outputs["Color"], grain, "MULTIPLY"), worn, "MULTIPLY")
    stone = _mix(nt, _math(nt, "MULTIPLY", traffic, WEAR_FLATTEN), stone, MEAN_STONE)  # worn setts look alike
    stone = _mix(nt, 1.0, stone, _node(nt, "ShaderNodeCombineColor", {"Red": lift, "Green": lift, "Blue": lift}).outputs["Color"], "MULTIPLY")
    stone = _mix(nt, 1.0, stone, _mix(nt, dry, DAMP_TINT, DRY_TINT), "MULTIPLY")  # rain darkens the stone, more where it is drier

    mud_tone = _node(nt, "ShaderNodeValToRGB", {"Fac": _noise(nt, pos, 9.0, 4.0, "2D")})
    mud_tone.color_ramp.elements[0].color = (*MUD_DARK, 1)
    mud_tone.color_ramp.elements[1].color = (*MUD_LIGHT, 1)
    silt_tone = _mix(nt, _math(nt, "MULTIPLY", silt, 0.45), mud_tone.outputs["Color"], (0.7, 0.68, 0.64), "MULTIPLY")  # silt is the darkest mud
    earth_tone = _node(nt, "ShaderNodeValToRGB", {"Fac": _noise(nt, pos, 20.0, 4.0, "2D", rough=0.6)})
    earth_tone.color_ramp.elements[0].color = (*EARTH_DARK, 1)
    earth_tone.color_ramp.elements[1].color = (*EARTH_LIGHT, 1)
    pebbles = _range(nt, _noise(nt, pos, 90.0, 2.0, "2D"), 0.5, 0.65, 0.75, 1.7)  # grit in the packed earth
    earth_color = _mix(nt, 1.0, earth_tone.outputs["Color"], _node(nt, "ShaderNodeCombineColor", {"Red": pebbles, "Green": pebbles, "Blue": pebbles}).outputs["Color"], "MULTIPLY")
    color = _mix(nt, mud, stone, silt_tone)
    color = _mix(nt, earth, color, earth_color)

    straw = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", _strands(nt, pos, 11.0, 0.5, 0.11), _strands(nt, pos, 6.0, 0.55, 0.11)),
                  _range(nt, straw_density, 0.08, 0.5, smooth=True))
    matted = _math(nt, "MULTIPLY", straw_density, _range(nt, _noise(nt, pos, 3.0, 3.0, "2D"), 0.35, 0.65, 0.15, 0.5, smooth=True))
    color = _mix(nt, matted, color, _mix(nt, 0.5, STRAW_COLOR, mud_tone.outputs["Color"]))  # straw trodden into the mud
    color = _mix(nt, _math(nt, "MULTIPLY", straw, 0.9), color, STRAW_COLOR)
    color = _mix(nt, _math(nt, "MULTIPLY", soak, 0.25), color, (0.72, 0.70, 0.66), "MULTIPLY")  # the ground around a puddle is wetter
    shallow = _mix(nt, 1.0, color, WATER_SHALLOW, "MULTIPLY")
    turbid = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", traffic, 0.85), _math(nt, "MAXIMUM", ruts, _math(nt, "MULTIPLY", silt, 0.6)))
    water_base = _mix(nt, turbid, WATER_BASE, TURBID_WATER)
    water_color = _mix(nt, deep, shallow, water_base)
    color = _mix(nt, puddle, color, water_color)
    nt.links.new(color, bsdf.inputs["Base Color"])

    # ---- roughness and specular: dry stone, damp film, wet mud, mirror water ----
    rough_dry = _range(nt, grain, 0.7, 1.2, ROUGH_DRY + 0.08, ROUGH_DRY - 0.12)
    rough_stone = _math(nt, "MULTIPLY_ADD", _math(nt, "SUBTRACT", tilt_x, 0.5), STONE_GLOSS_SPREAD,
                        _range(nt, crown_mask, 0.0, 1.0, ROUGH_JOINT, ROUGH_CROWN))
    rough = _range(nt, dry, 0.0, 1.0, rough_stone, rough_dry)
    rough = _range(nt, mud, 0.0, 1.0, rough, ROUGH_MUD)
    rough = _range(nt, earth, 0.0, 1.0, rough, ROUGH_EARTH)
    rough = _range(nt, _math(nt, "MULTIPLY", straw, 0.7), 0.0, 1.0, rough, 0.85)
    rough = _range(nt, fringe, 0.0, 1.0, rough, ROUGH_FRINGE)
    rough = _range(nt, puddle, 0.0, 1.0, rough, ROUGH_WATER)
    nt.links.new(rough, bsdf.inputs["Roughness"])
    spec = _range(nt, _math(nt, "MAXIMUM", dry, 0.0), 0.0, 1.0, DAMP_SPECULAR, 0.5)
    spec = _range(nt, puddle, 0.0, 1.0, spec, PUDDLE_SPECULAR)
    nt.links.new(spec, bsdf.inputs["Specular IOR Level"])

    # ---- relief: worn paths are smoother, ruts and earth lie lower, water is flat and rippled ----
    smooth_stone = _math(nt, "MULTIPLY", stone_height, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", traffic, 0.75)))
    earth_height = _math(nt, "MULTIPLY_ADD", _noise(nt, pos, 45.0, 2.0, "2D"), 0.12, 0.28)
    height = _math(nt, "ADD", _math(nt, "MULTIPLY", smooth_stone, _math(nt, "SUBTRACT", 1.0, earth)),
                   _math(nt, "MULTIPLY", earth_height, earth))
    height = _math(nt, "SUBTRACT", height, _math(nt, "MULTIPLY", ruts, 1.2))
    height = _math(nt, "SUBTRACT", height, _math(nt, "MULTIPLY", hooves, 1.2))
    height = _math(nt, "SUBTRACT", height, _math(nt, "MULTIPLY", traffic, 0.35))
    stone_normal = _node(nt, "ShaderNodeBump", {"Height": height, "Distance": STONE_RELIEF, "Strength": 1.0}).outputs["Normal"]
    water_normal = _node(nt, "ShaderNodeBump", {"Height": water_ripples(nt, pos), "Distance": 0.03,
                                                 "Strength": 1.0}).outputs["Normal"]
    normal = _mix_vec(nt, _range(nt, puddle, 0.2, 0.8, smooth=True), stone_normal, water_normal)
    normal = _vec(nt, "NORMALIZE", normal)
    nt.links.new(normal, bsdf.inputs["Normal"])

    # ---- the water film is a second glossy layer over the dark silt, which doubles the sheen of the sky ----
    nt.links.new(_math(nt, "MULTIPLY", puddle, WATER_COAT), bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = ROUGH_WATER
    bsdf.inputs["Coat IOR"].default_value = COAT_IOR
    nt.links.new(normal, bsdf.inputs["Coat Normal"])
