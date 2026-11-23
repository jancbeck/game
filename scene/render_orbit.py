"""Render a 360 degree turn of the main camera around the courtyard, with its soundtrack.

    Blender --background --python scene/render_orbit.py -- [options]

The scene is built once by build_scene.main() with the default `ref` view;
this script then turns that camera and redraws the rain, and renders all
frames in the same Blender process.

Camera: the `ref` camera (orthographic, 38 deg elevation, trace.json) at the
main render's resolution turns 360 deg counter-clockwise around a vertical
axis through the courtyard centre PIVOT, keeping elevation and distance. The
first and last frame are the main render's framing. The yaw follows a
smootherstep curve: it starts and lands at rest, with no step in speed or
acceleration. Mid-turn the frame eases (weight sin^2(pi t)) to centre on the
pivot and zooms out by up to ZOOM_OUT, so the castle swings around the image
centre; wall edges and tower corners may leave the frame at some angles.
A slow drift of a few cm and a fraction of a degree, windowed to zero at both
ends, keeps the move from looking mechanical.

Rain: build_scene.build_rain makes the streak and splash objects with quads
facing one fixed yaw. Before every frame their meshes are rebuilt here facing
the camera, from a fresh random draw seeded by the frame index. Real streaks
fall about one streak length per 1/24 s, so independent draws read as rain.

Sound (--audio-only, or after the render): mixed only from
audio/sfx/stable-audio-3/norm clips: a rain bed and roof rain, fire crackle
that swells as the camera passes the gate on the north side, one horse from
the stable in the south-east and crows. Each source is panned and attenuated
from its position relative to the camera. It fades in and out with the move.

Options:
  --out-dir DIR        frames go to DIR/frame_NNNN.png, sound to DIR/orbit.wav
  --frames N           frames in the turn (default 480); the last one equals the first
  --even-yaw           space frames evenly in angle, not time (previews: --frames 25 = every 15 deg)
  --duration S         seconds (default 20); fps = N / S
  --res W H            resolution (default: layout.json, the main render's size);
                       a different aspect changes the framing
  --only i,j,..        render only these frame indices
  --layout PATH        render layout (default: scene/layout_preview.json, the EEVEE look;
                       Cycles per frame is too slow for a video)
  --samples N          EEVEE render samples (default 32, half of layout.json: the
                       per-frame rain draw and the Kuwahara pass hide the extra noise)
  --volume-samples N   haze volume samples (default: layout.json)
  --no-raytracing      turn EEVEE raytracing off
  --overwrite          re-render frames that already exist (default: skip them)
  --audio-only         mix the soundtrack, render nothing
"""

import argparse
import json
import math
import sys
import time
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scene"))

PIVOT = (0.5, -3.0)     # courtyard centre, scene/plan.json
CAM_DIST = 45.0         # camera_ref's distance along the view axis
DRIFT_POS = 0.05        # m, peak camera drift
DRIFT_TILT = 0.25       # deg, peak camera tilt drift
ZOOM_OUT = 0.12         # mid-turn ortho_scale increase, eased in and out
SEED = 11

SFX = ROOT / "audio" / "sfx" / "stable-audio-3" / "norm"
RATE = 44100


# ---------- camera move ----------

def smootherstep(t):
    return t * t * t * (t * (6 * t - 15) + 10)


def yaw_deg(t):
    """Turn angle at time fraction t (0..1): at rest at both ends."""
    return 360.0 * smootherstep(min(max(t, 0.0), 1.0))


def drift(t):
    """Smooth low-frequency offsets (dx, dy, dz in m; tilt, roll in deg), zero at t = 0 and 1."""
    w = math.sin(math.pi * t) ** 2
    rng = np.random.default_rng(SEED)
    out = []
    for amp in (DRIFT_POS, DRIFT_POS, DRIFT_POS * 0.6, DRIFT_TILT, DRIFT_TILT * 0.4):
        f = rng.uniform(0.6, 1.6, 2)          # cycles per turn
        ph = rng.uniform(0, 2 * math.pi, 2)
        v = 0.6 * math.sin(2 * math.pi * f[0] * t + ph[0]) + 0.4 * math.sin(2 * math.pi * f[1] * t + ph[1])
        out.append(amp * w * v)
    return out


def frame_time(i, args):
    """Time fraction of frame i; with --even-yaw, the time at which yaw is 360 * i / (N - 1)."""
    u = i / (args.frames - 1)
    if not args.even_yaw:
        return u
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if smootherstep(mid) < u else (lo, mid)
    return (lo + hi) / 2


def ref_angles():
    trace = json.loads((ROOT / "scene" / "trace.json").read_text())["camera"]
    return trace["elevation_deg"], trace["yaw_deg"]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(ROOT / "renders" / "orbit"))
    ap.add_argument("--frames", type=int, default=480)
    ap.add_argument("--duration", type=float, default=20.0)
    ap.add_argument("--res", type=int, nargs=2, default=None)
    ap.add_argument("--even-yaw", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--layout", default=str(ROOT / "scene" / "layout_preview.json"))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--volume-samples", type=int, default=None)
    ap.add_argument("--no-raytracing", action="store_true")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--audio-only", action="store_true")
    return ap.parse_args(argv)


# ---------- scene ----------

def build(args):
    """Run build_scene.main() without its still render; return the rain inputs it used."""
    import bpy
    import build_scene as bs

    captured = {}
    build_rain, render = bs.build_rain, bs.render

    def capture_rain(spec, cam_yaw_deg, platform, mats, rng, clear=None):
        captured.update(spec=spec, platform=platform)
        build_rain(spec, cam_yaw_deg, platform, mats, rng, clear)

    class _Ops:
        render = SimpleNamespace(render=lambda **kw: None)

        def __getattr__(self, name):
            return getattr(bpy.ops, name)

    class _NoRender:
        ops = _Ops()

        def __getattr__(self, name):
            return getattr(bpy, name)

    def settings_only(out_path, spec, passes=False):
        # build_scene.render applies the render settings, then renders; keep only the settings
        bs.bpy = _NoRender()
        try:
            render(out_path, spec)
        finally:
            bs.bpy = bpy

    bs.build_rain, bs.render = capture_rain, settings_only
    sys.argv = [sys.argv[0], "--", "--out", str(Path(args.out_dir) / "_unused.png"), "--layout", args.layout]
    bs.main()
    bs.build_rain, bs.render = build_rain, render
    return captured


class Turn:
    """Poses the main camera along the turn."""

    def __init__(self, cam):
        import bpy
        from mathutils import Vector
        bpy.context.view_layer.update()
        self.cam = cam
        self.base = cam.matrix_world.copy()
        self.ref_scale = cam.data.ortho_scale
        # the pivot in the camera's image plane, in m right and up of the image centre
        local = self.base.inverted() @ Vector((PIVOT[0], PIVOT[1], 0.0))
        self.pivot_offset = (local.x, local.y)

    def pose(self, t, with_drift=True):
        """Set the camera at time fraction t; returns its world matrix."""
        from mathutils import Matrix, Vector
        p = Vector((PIVOT[0], PIVOT[1], 0.0))
        rot = Matrix.Translation(p) @ Matrix.Rotation(math.radians(yaw_deg(t)), 4, "Z") @ Matrix.Translation(-p)
        m = rot @ self.base
        w = math.sin(math.pi * t) ** 2
        # re-centre: slide the camera in its image plane until the pivot is at the image centre mid-turn
        m = m @ Matrix.Translation(Vector((self.pivot_offset[0] * w, self.pivot_offset[1] * w, 0.0)))
        if with_drift:
            dx, dy, dz, tilt, roll = drift(t)
            loc, q, _ = m.decompose()
            local = q.to_matrix().to_4x4()
            local = local @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Z")
            m = Matrix.Translation(loc + Vector((dx, dy, dz))) @ local
        self.cam.matrix_world = m
        self.cam.data.ortho_scale = self.ref_scale * (1 + ZOOM_OUT * w)
        return m


class Rain:
    """Re-draws the streak and splash meshes of build_rain, facing a given view direction."""

    def __init__(self, spec, platform):
        import bpy
        self.spec = spec
        self.layers = spec.get("layers", [[1.0, 1.0, 1.0, 1.0]])
        self.objects = [bpy.data.objects[f"rain_{i}"] for i in range(len(self.layers))]
        self.splashes = bpy.data.objects["splashes"]
        self.platform = np.array(platform, dtype=float)
        self.sheltered = np.array(spec.get("sheltered", []), dtype=float).reshape(-1, 3, 2)

    def update(self, view, seed):
        s = self.spec
        rng = np.random.default_rng(seed)
        view = np.array(view, dtype=float)
        lo = np.array([r[0] for r in s["region"]], dtype=float)
        hi = np.array([r[1] for r in s["region"]], dtype=float)
        wind = np.array([*s.get("wind", (0.0, 0.0)), -1.0])
        wind /= np.linalg.norm(wind)
        lmin, lmax = s["length"]
        # side vector across a streak, perpendicular to the (orthographic) view
        across = np.cross(wind, view)
        across /= np.linalg.norm(across)
        for ob, (share, _bright, lscale, wscale) in zip(self.objects, self.layers):
            n = int(s["count"] * share)
            p = rng.uniform(lo, hi, size=(n, 3))
            keep = np.ones(n, bool)
            for box in self.sheltered:
                keep &= ~np.all((p > box[:, 0]) & (p < box[:, 1]), axis=1)
            p = p[keep]
            n = len(p)
            d = wind * (rng.uniform(lmin, lmax, n) * lscale)[:, None]
            side = across * (s["width"] * wscale * rng.uniform(0.6, 1.4, n) / 2)[:, None]
            verts = np.stack([p + side, p - side, p + d - side * 0.3, p + d + side * 0.3], axis=1)
            self._replace(ob, verts.reshape(-1, 3), 4)

        # splashes: 3-6 upward flecks per impact, as in build_rain
        n = s.get("splashes", 0)
        xy = rng.uniform(lo[:2], hi[:2], size=(n, 2))
        z = np.where(_inside(xy, self.platform), 0.0, s.get("lower_ward_z", -3.0)) + 0.005
        c = np.repeat(np.column_stack([xy, z]), rng.integers(3, 7, n), axis=0)
        m = len(c)
        a = rng.uniform(0, 2 * math.pi, m)
        out = np.column_stack([np.cos(a), np.sin(a), np.zeros(m)])
        h = rng.uniform(0.04, 0.10, m)[:, None]
        tip = c + out * h * 0.6 + np.array([0, 0, 1.0]) * h
        side = np.cross([0, 0, 1.0], view)
        side *= 0.006 / np.linalg.norm(side)
        base = c + out * 0.02
        verts = np.stack([base + side, base - side, tip], axis=1)
        self._replace(self.splashes, verts.reshape(-1, 3), 3)

    @staticmethod
    def _replace(ob, co, per_face):
        import bpy
        old = ob.data
        me = bpy.data.meshes.new(old.name)
        me.vertices.add(len(co))
        me.vertices.foreach_set("co", co.astype(np.float32).ravel())
        me.loops.add(len(co))
        me.loops.foreach_set("vertex_index", np.arange(len(co), dtype=np.int32))
        me.polygons.add(len(co) // per_face)
        me.polygons.foreach_set("loop_start", np.arange(0, len(co), per_face, dtype=np.int32))
        me.update()
        for mat in old.materials:
            me.materials.append(mat)
        ob.data = me
        bpy.data.meshes.remove(old)


def _inside(xy, poly):
    """Even-odd point-in-polygon for an (n, 2) array."""
    x, y = xy[:, 0], xy[:, 1]
    inside = np.zeros(len(xy), bool)
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        if ay == by:
            continue
        inside ^= ((ay > y) != (by > y)) & (x < ax + (y - ay) * (bx - ax) / (by - ay))
    return inside


def render_frames(args):
    import bpy
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    captured = build(args)
    sc = bpy.context.scene
    if args.res:
        sc.render.resolution_x, sc.render.resolution_y = args.res
    sc.render.resolution_percentage = 100
    turn = Turn(sc.camera)
    if args.samples:
        sc.eevee.taa_render_samples = args.samples
    if args.volume_samples:
        sc.eevee.volumetric_samples = args.volume_samples
    if args.no_raytracing and hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = False
    sc.render.image_settings.file_format = "PNG"
    rain = Rain(captured["spec"], captured["platform"]) if captured.get("spec") else None
    print(f"ORBIT built in {time.time() - t0:.1f}s; ortho_scale={turn.ref_scale:.2f} m at the ends, "
          f"{turn.ref_scale * (1 + ZOOM_OUT):.2f} m mid-turn; samples={sc.eevee.taa_render_samples} "
          f"volume_samples={sc.eevee.volumetric_samples} raytracing={getattr(sc.eevee, 'use_raytracing', None)} "
          f"res={sc.render.resolution_x}x{sc.render.resolution_y}", flush=True)

    todo = [int(i) for i in args.only.split(",")] if args.only else list(range(args.frames))
    t_frames, done = time.time(), 0
    for k, i in enumerate(todo):
        path = out_dir / f"frame_{i:04d}.png"
        if path.exists() and not args.overwrite:
            continue
        t = time.time()
        m = turn.pose(frame_time(i, args))
        if rain:
            rain.update(-np.array(m)[:3, 2], SEED * 100003 + i)
        sc.frame_set(i + 1)
        sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        done += 1
        left = (time.time() - t_frames) / done * (len(todo) - k - 1)
        print(f"ORBIT frame {i} {time.time() - t:.1f}s -> {path.name}, about {left / 60:.0f} min left", flush=True)
    print(f"ORBIT done in {time.time() - t0:.1f}s", flush=True)


# ---------- sound ----------

def read_wav(name):
    with wave.open(str(SFX / name)) as w:
        assert w.getsampwidth() == 2 and w.getframerate() == RATE and w.getnchannels() == 2, name
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return a.reshape(-1, 2).astype(np.float32) / 32768.0


def looped(clip, n):
    """n samples of a clean loop clip, tiled."""
    return np.tile(clip, (math.ceil(n / len(clip)), 1))[:n]


def loudest(clip, seconds):
    """The `seconds`-long window of the clip with the most energy, with short fades."""
    n = int(seconds * RATE)
    e = np.convolve((clip ** 2).sum(1), np.ones(n), "valid")
    i = int(np.argmax(e[::256])) * 256
    seg = clip[i:i + n].copy()
    f = int(0.25 * RATE)
    seg[:f] *= np.linspace(0, 1, f)[:, None]
    seg[-f:] *= np.linspace(1, 0, f)[:, None]
    return seg


def camera_xy(n):
    """Horizontal camera position per sample, following the eased turn."""
    elev, yaw0 = ref_angles()
    dist = CAM_DIST * math.cos(math.radians(elev))
    t = np.linspace(0, 1, n)
    s = t * t * t * (t * (6 * t - 15) + 10)
    a = np.radians(-yaw0 + 360.0 * s)       # the ref camera sits south-south-west of the pivot
    return np.column_stack([PIVOT[0] + dist * np.sin(a), PIVOT[1] - dist * np.cos(a)])


def source_gain_pan(src, cam, dist_ref, power):
    """Per-sample gain (by distance to the camera) and stereo pan of a source."""
    elev, _ = ref_angles()
    height = CAM_DIST * math.sin(math.radians(elev))
    fwd = np.array(PIVOT) - cam
    fwd /= np.linalg.norm(fwd, axis=1)[:, None]
    right = np.column_stack([fwd[:, 1], -fwd[:, 0]])
    rel = np.array(src[:2]) - cam
    dist = np.hypot(np.linalg.norm(rel, axis=1), height - src[2])
    pan = np.clip((rel * right).sum(1) / np.linalg.norm(rel, axis=1), -1, 1) * 0.7
    return (dist_ref / dist) ** power, pan


def _lr(pan):
    return np.stack([np.cos((pan + 1) * math.pi / 4), np.sin((pan + 1) * math.pi / 4)], -1) * math.sqrt(2)


def place(mix, seg, centre, gain, pan):
    """Add a one-shot centred on sample `centre`, clipped to the track, with gain and pan there."""
    n = len(mix)
    start = min(max(centre - len(seg) // 2, 0), n - len(seg))
    mid = start + len(seg) // 2
    mix[start:start + len(seg)] += seg * gain[mid] * _lr(pan[mid])


def mix_sound(args, path):
    n = int(round(args.duration * RATE))
    mix = np.zeros((n, 2), np.float32)
    cam = camera_xy(n)

    # steady beds
    mix += looped(read_wav("rain_bed_t1_loop.wav"), n) * 0.55
    mix += looped(read_wav("rain_roof_t2_loop.wav"), n) * 0.18
    mix += looped(read_wav("spout_t1_loop.wav"), n) * 0.06

    # fire near the gate on the north side: a crackle loop that swells as the camera passes it
    g, p = source_gain_pan((-1.0, 4.5, 1.0), cam, 30.0, 4.0)
    mix += looped(read_wav("brazier_t1_loop.wav"), n) * (0.35 * np.minimum(g, 1.0))[:, None] * _lr(p)

    # one horse from the stable in the south-east, at the closest pass
    stable = (9.8, -6.3, 1.5)
    g, p = source_gain_pan(stable, cam, 35.0, 2.0)
    place(mix, loudest(read_wav("stable_t1.wav"), 3.5) * 0.35, int(np.argmax(g)), g, p)

    # crows on the gallows and on the west wall, each at the camera's closest pass
    for src, clip, sec, gain in (((4.5, -0.75, 4.0), "crows_t1.wav", 3.0, 0.30),
                                 ((-12.5, -6.0, 6.5), "crows_t2.wav", 2.5, 0.22)):
        g, p = source_gain_pan(src, cam, 35.0, 2.0)
        place(mix, loudest(read_wav(clip), sec) * gain, int(np.argmax(g)), g, p)

    # quiet: about -20 dBFS RMS, peaks soft-limited; fades follow the move's ease in and out
    mix *= 10 ** (-20 / 20) / float(np.sqrt((mix ** 2).mean()))
    mix = np.tanh(mix / 0.9) * 0.9
    fi, fo = int(1.5 * RATE), int(2.5 * RATE)
    mix[:fi] *= (np.sin(np.linspace(0, math.pi / 2, fi)) ** 2)[:, None]
    mix[-fo:] *= (np.cos(np.linspace(0, math.pi / 2, fo)) ** 2)[:, None]
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    print(f"ORBIT sound {args.duration:.1f}s -> {path}", flush=True)


def main():
    args = parse_args()
    if not args.audio_only:
        render_frames(args)
    mix_sound(args, Path(args.out_dir).resolve() / "orbit.wav")


if __name__ == "__main__":
    main()
