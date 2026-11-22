"""Perched raven, about 0.5 m from beak to tail tip, head toward -Y. Origin at the feet.

rng picks the posture (alert, head turned, hunched, preening), a mirror side and a size
within +-6 %. The silhouette carries the read against dark stone: full chest, heavy curved
bill, folded wings crossing over a long wedge tail, thin legs with spread toes.
Also exports make_tf, head_and_beak and tail_fan for the flying raven.
"""

import math

from mathutils import Matrix, Vector

from ._sweep import blade, curve, ribbons, smooth, sweep

LIGHTS = []

# body-frame rings along +Y (tail): y, center z, half width, half height
BODY = [(-0.125, 0.030, 0.030, 0.034), (-0.105, 0.018, 0.047, 0.050), (-0.070, 0.004, 0.062, 0.064),
        (-0.020, 0.000, 0.068, 0.068), (0.040, -0.004, 0.064, 0.064), (0.095, -0.012, 0.048, 0.048),
        (0.140, -0.020, 0.030, 0.030), (0.175, -0.026, 0.010, 0.012)]


def make_tf(pitch_deg, origin, k, roll_deg=0.0):
    """Map body-frame points (scaled by k) into root space after a pitch about X and a roll about Y."""
    m = Matrix.Rotation(math.radians(roll_deg), 3, "Y") @ Matrix.Rotation(math.radians(pitch_deg), 3, "X")
    o = Vector(origin)
    return lambda p: o + m @ (Vector(p) * k)


def head_and_beak(kit, mat, parent, tf, k, tilt, head, yaw_deg, droop_deg, via=None,
                  neck_from=(0.0, -0.10, 0.03)):
    """Neck, head, throat tuft and a curved two-part bill; yaw turns the face about Z."""
    H = Vector(head)
    yaw, dr = math.radians(yaw_deg), math.radians(droop_deg)
    d = Vector((math.sin(yaw) * math.cos(dr), -math.cos(yaw) * math.cos(dr), -math.sin(dr)))
    down = Vector((0, 0, -1))

    ctrl = [neck_from] + ([via] if via else []) + [tuple(H)]
    sweep(kit, "neck", [tf(p) for p in curve(ctrl, 0.02)], [0.040 * k, 0.034 * k, 0.030 * k],
          [0.038 * k, 0.032 * k, 0.029 * k], mat, parent, sides=10)
    smooth(kit.sphere("head", 1.0, tf(H), scale=(0.034 * k, 0.043 * k, 0.035 * k),
                      rot_deg=(tilt, 0, yaw_deg), mat=mat, segments=14, parent=parent))
    smooth(kit.sphere("throat", 1.0, tf(H + Vector((0, 0.012, -0.026)) + d * 0.01),
                      scale=(0.024 * k, 0.030 * k, 0.025 * k), rot_deg=(tilt, 0, yaw_deg), mat=mat,
                      segments=10, parent=parent))

    up_ctrl = [H + d * 0.018, H + d * 0.050 + down * 0.002, H + d * 0.095 + down * 0.013]
    sweep(kit, "beak_upper", [tf(p) for p in curve(up_ctrl, 0.015)], [0.0170 * k, 0.0135 * k, 0.0025 * k],
          [0.0200 * k, 0.0160 * k, 0.0030 * k], mat, parent, sides=6)
    lo_ctrl = [H + d * 0.016 + down * 0.012, H + d * 0.048 + down * 0.015, H + d * 0.083 + down * 0.017]
    sweep(kit, "beak_lower", [tf(p) for p in curve(lo_ctrl, 0.015)], [0.0125 * k, 0.0095 * k, 0.0022 * k],
          [0.0085 * k, 0.0065 * k, 0.0020 * k], mat, parent, sides=6)


def tail_fan(kit, mat, parent, tf, count=5, step_deg=7.0, length=0.32, base=(0.0, 0.12, -0.02),
             lift=8.0, width=0.034):
    """Wedge of overlapping tail feathers; the middle pair is longest."""
    mid = (count - 1) / 2
    up = math.radians(lift)
    blades = []
    for i in range(count):
        a = math.radians((i - mid) * step_deg)
        d = Vector((math.sin(a) * math.cos(up), math.cos(a) * math.cos(up), math.sin(up)))
        side = Vector((math.cos(a), -math.sin(a), 0.0))
        blades.append(blade(Vector(base) + side * (0.004 * (i - mid)), d, side,
                            length * (1.0 - 0.05 * abs(i - mid) / max(mid, 1)), width,
                            bend=(0, 0, -0.012)))
    return ribbons(kit, "tail", blades, mat, parent, tf)


def build(kit, mats, rng):
    root = kit.group("crow")
    bird = mats["feather"]
    k = 0.86 * rng.uniform(0.94, 1.06)
    side = rng.choice((-1, 1))
    mode = rng.choices(("alert", "look", "hunch", "preen"), weights=(3, 3, 2, 2))[0]
    pose = {
        "alert": dict(tilt=-32, head=(0.0, -0.145, 0.088), yaw=rng.uniform(-12, 12), droop=6,
                      via=(0.0, -0.115, 0.06), fluff=1.0),
        "look": dict(tilt=-30, head=(side * 0.014, -0.135, 0.078), yaw=side * rng.uniform(55, 85),
                     droop=10, via=(side * 0.01, -0.11, 0.055), fluff=1.0),
        "hunch": dict(tilt=-18, head=(0.0, -0.105, 0.052), yaw=rng.uniform(-15, 15), droop=14,
                      via=(0.0, -0.09, 0.04), fluff=1.1),
        "preen": dict(tilt=-24, head=(side * 0.062, -0.03, 0.056), yaw=-side * rng.uniform(140, 165),
                      droop=18, via=(side * 0.045, -0.085, 0.07), fluff=1.04),
    }[mode]
    tilt, fluff = pose["tilt"], pose["fluff"]
    tf = make_tf(tilt, (0.0, 0.0, 0.163 * k), k)

    # torso: smooth loft from neck base to rump
    ctrl = [(0.0, y, cz) for y, cz, _, _ in BODY]
    sweep(kit, "body", [tf(p) for p in ctrl],
          [r * k * fluff for _, _, r, _ in BODY], [r * k * fluff for _, _, _, r in BODY],
          bird, root, sides=14)

    head_and_beak(kit, bird, root, tf, k, tilt, pose["head"], pose["yaw"], pose["droop"],
                  via=pose["via"])

    # folded wings lying along the flanks, tips crossing the tail base
    for sx in (1, -1):
        path = [(sx * 0.058, -0.075, 0.022), (sx * 0.070, -0.02, 0.018), (sx * 0.073, 0.05, 0.004),
                (sx * 0.066, 0.12, -0.010), (sx * 0.050, 0.20, -0.020), (sx * 0.034, 0.275, -0.028)]
        sweep(kit, f"wing_{'r' if sx > 0 else 'l'}", [tf(p) for p in curve(path, 0.025)],
              [0.008 * k, 0.016 * k, 0.018 * k, 0.015 * k, 0.009 * k, 0.002 * k],
              [0.026 * k, 0.045 * k, 0.050 * k, 0.040 * k, 0.024 * k, 0.006 * k], bird, root, sides=8)

    tail_fan(kit, bird, root, tf, length=0.26, lift=16.0, width=0.040)

    # legs: feathered thigh, thin tarsus, three toes forward and one back, curled to grip
    for sx in (1, -1):
        name = "r" if sx > 0 else "l"
        hip = tf((sx * 0.036, 0.015, -0.05))
        ankle = Vector((hip.x, hip.y - 0.006 * k, 0.012 * k))
        smooth(kit.sphere(f"thigh_{name}", 1.0, tf((sx * 0.040, 0.012, -0.040)),
                          scale=(0.026 * k, 0.040 * k, 0.034 * k), rot_deg=(tilt, 0, 0), mat=bird,
                          segments=10, parent=root))
        sweep(kit, f"tarsus_{name}", [hip, hip.lerp(ankle, 0.5) + Vector((0, -0.004 * k, 0)), ankle],
              [0.0075 * k, 0.0065 * k, 0.0062 * k], mat=bird, parent=root, sides=6)
        for n, (a, ln) in enumerate(((-26, 0.040), (0, 0.044), (26, 0.040), (180, 0.026))):
            fwd = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0.0))
            toe = [ankle, ankle + fwd * ln * 0.55 * k + Vector((0, 0, -0.0035 * k)),
                   ankle + fwd * ln * k + Vector((0, 0, -0.0055 * k))]
            sweep(kit, f"toe_{name}{n}", toe, [0.0048 * k, 0.0042 * k, 0.0018 * k], mat=bird,
                  parent=root, sides=5)
    return root
