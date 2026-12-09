#!/usr/bin/env python3
"""Side test "district": draw the harbour district of harbor-district-layout.md.

    district_plan.py            -> out/district_plan.png   top-down plan, north up, labels
                                   out/district_blockout.png  the same boxes in the game camera

World: metres, origin at the fountain, x east, y north (uphill), z up.
Importable: ELEMENTS, project(), draw_projected().
"""
import math, pathlib
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
ELEV = math.radians(38)
SE, CE = math.sin(ELEV), math.cos(ELEV)

# name: (label, x0, x1, y0, y1, height m, kind)
BUILDINGS = {
    "warehouse1": ("WAREHOUSE 1", -29, -3, -23, -2, 8, "store"),
    "warehouse2": ("WAREHOUSE 2", -61, -32, -17, -4, 7, "store"),
    "unlabeled": ("STORE 3", -80, -64, -20, -5, 6, "store"),
    "trade_shops": ("TRADE SHOPS (10)", -65, -13, 1, 13, 8, "shop"),
    "tavern": ("TAVERN", -63, -52, 15, 24, 5, "house"),
    "res_small": ("HOUSING S", -52, -35, 15, 30, 9, "house"),
    "res_large": ("HOUSING L", -31, 0, 15, 31, 10, "house"),
    "bathhouse": ("BATHHOUSE", -32, 0, 37, 61, 8, "bath"),
    "inn": ("INN", -13, 1, 3, 19, 7, "inn"),
    "post_office": ("POST", 14, 28, 3, 19, 7, "state"),
    "stables": ("STABLES", 28, 71, 4, 19, 5, "state"),
    "harbor_office": ("HARBOUR OFFICE", 28, 76, -18, -2, 11, "state"),
    "copper_b1": ("COPPERSMITHS B", 18, 67, 26, 36, 4, "craft"),
    "copper_b2": ("", 18, 67, 39, 49, 4, "craft"),
    "copper_a": ("COPPERSMITHS A", 25, 68, 54, 66, 4, "craft"),
    "chapel": ("CHAPEL", 12, 25, 51, 65, 10, "chapel"),
}
FILL = {"store": (214, 196, 160), "shop": (232, 190, 140), "house": (226, 206, 178),
        "bath": (200, 205, 214), "inn": (236, 170, 130), "state": (205, 190, 205),
        "craft": (222, 180, 120), "chapel": (240, 232, 200)}
WATER, LAND, ROAD, SQUARE = (120, 165, 195), (196, 200, 170), (236, 232, 222), (246, 240, 226)
STONE, WOOD, INK = (128, 128, 136), (150, 110, 70), (30, 30, 30)

# land outline (the shore), clockwise from the north-west
SHORE = [(-90, 76), (88, 76), (88, -20), (28, -20), (28, -12), (-3, -12), (-3, -25),
         (-32, -25), (-32, -22), (-90, -22)]
ROADS = {"west_road": (-80, 0, -4, 1), "north_road": (1, 13, 3, 69), "east_road": (14, 78, -2, 4),
         "back_alley_n": (-73, -65.5, 1, 15), "back_alley_e": (-73, 1, 13, 15),
         "narrow_lane": (-64.6, -62.4, -22, -4), "copper_lane": (18, 68, 49, 54),
         "copper_lane2": (18, 67, 36, 39)}
SQUARE_BOX = (-10, 28, -12, 3)
PIERS = [((-1, -12), (-3, -24)), ((8, -12), (6.5, -23)), ((17, -12), (16, -24)),
         ((26, -12), (25.5, -22))]
GATES = {"west_gate": ("W GATE", (-76, -4), (-76, 1)), "north_gate": ("N GATE", (1, 69), (13, 69)),
         "east_gate": ("E GATE", (76, -2), (76, 4))}
EAST_EDGE = [(71, 6), (73, 14), (70, 22), (73, 30), (70, 38), (73, 46), (70, 54), (73, 62), (71, 69)]
FOUNTAIN = (0, 0, 2.5)
LIGHTHOUSE = (30, -65)


def breakwater(n=40):
    """Quadratic curve from the shore west of warehouse 1 to the lighthouse."""
    a, c, b = (-35, -22), (-42, -62), LIGHTHOUSE
    return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0],
             (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1])
            for t in (i / n for i in range(n + 1))]


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if pathlib.Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def plan(path, ppm=14, x0=-92, x1=90, y0=-74, y1=78):
    W, H = int((x1 - x0) * ppm), int((y1 - y0) * ppm)
    P = lambda x, y: ((x - x0) * ppm, (y1 - y) * ppm)
    box = lambda a, b, c, d: [P(a, d), P(b, c)]
    im = Image.new("RGB", (W, H), WATER)
    d = ImageDraw.Draw(im)
    d.polygon([P(*p) for p in SHORE], fill=LAND)
    d.rectangle(box(*SQUARE_BOX), fill=SQUARE)
    for r in ROADS.values():
        d.rectangle(box(*r), fill=ROAD)
    d.line([P(*p) for p in SHORE[2:]], fill=STONE, width=5)                # quay edge
    d.line([P(*p) for p in breakwater()], fill=STONE, width=int(4.5 * ppm), joint="curve")
    for a, b in PIERS:
        d.line([P(*a), P(*b)], fill=WOOD, width=3 * ppm)
    lx, ly = P(*LIGHTHOUSE)
    d.ellipse([lx - 3 * ppm, ly - 3 * ppm, lx + 3 * ppm, ly + 3 * ppm], fill=(235, 225, 190), outline=INK, width=4)
    f, fs = font(int(2.6 * ppm)), font(int(2.0 * ppm))
    for name, (label, a, b, c, e, h, kind) in BUILDINGS.items():
        d.rectangle(box(a, b, c, e), fill=FILL[kind], outline=INK, width=4)
        if label:
            ff = f if (b - a) > 20 else fs
            d.text(P((a + b) / 2, (c + e) / 2), label, fill=INK, font=ff, anchor="mm")
    fx, fy = P(0, 0)
    r = FOUNTAIN[2] * ppm
    d.ellipse([fx - r, fy - r, fx + r, fy + r], fill=WATER, outline=INK, width=4)
    for label, a, b in GATES.values():
        d.line([P(*a), P(*b)], fill=(170, 40, 40), width=int(1.6 * ppm))
    d.line([P(*p) for p in EAST_EDGE], fill=STONE, width=6)
    T = lambda x, y, s, ff=fs, **k: d.text(P(x, y), s, fill=INK, font=ff, anchor="mm", **k)
    T(16, -7, "SQUARE"); T(0, -4.2, "FOUNTAIN"); T(-40, -1.5, "WEST ROAD"); T(46, 1, "EAST ROAD")
    T(-78, 4, "W GATE"); T(7, 72, "N GATE"); T(82, 7, "E GATE"); T(12, -28, "PIERS")
    T(-30, 14, "back alley", font(int(1.5 * ppm))); T(42, 51.5, "lane", font(int(1.5 * ppm)))
    T(-46, -50, "BREAKWATER"); T(42, -65, "LIGHTHOUSE"); T(-20, -45, "HARBOUR WATER", f)
    T(70, -45, "OPEN SEA", f); T(81, 40, "EAST\nWALL", align="center")
    im2 = Image.new("RGB", (W, H))
    im2.paste(im)
    d = ImageDraw.Draw(im2)
    nr = Image.new("RGBA", (int(60 * ppm), int(3 * ppm)), (0, 0, 0, 0))
    ImageDraw.Draw(nr).text((nr.width / 2, nr.height / 2), "NORTH ROAD (uphill)", fill=INK, font=fs, anchor="mm")
    nr = nr.rotate(90, expand=True)
    cx, cy = P(7, 36)
    im2.paste(nr, (int(cx - nr.width / 2), int(cy - nr.height / 2)), nr)
    # north arrow and scale bar
    ax, ay = P(-84, 68)
    d.line([(ax, ay + 8 * ppm), (ax, ay)], fill=INK, width=6)
    d.polygon([(ax, ay - 2 * ppm), (ax - ppm, ay + ppm), (ax + ppm, ay + ppm)], fill=INK)
    d.text((ax, ay + 10 * ppm), "N = uphill", fill=INK, font=fs, anchor="mm")
    sx, sy = P(-86, -70)
    d.line([(sx, sy), (sx + 20 * ppm, sy)], fill=INK, width=8)
    d.text((sx + 10 * ppm, sy - 1.8 * ppm), "20 m", fill=INK, font=fs, anchor="mm")
    im2.save(path)
    return im2


# ---------------------------------------------------------------- game camera (orthographic, looking north)
def project(x, y, z=0.0):
    """World -> (sx, su) in metres on the picture plane: sx to the right, su up."""
    return x, y * SE + z * CE


def ground_z(y):
    """Guess from the layout doc: quay 2 m above water, rising to 10 m at the north gate."""
    return 2.0 if y < 3 else 2.0 + 8.0 * (y - 3) / 66.0


class Frame:
    """Maps picture-plane metres to pixels. cx, cu: metres at the frame centre."""
    def __init__(self, W, H, ppm, cx, cu):
        self.W, self.H, self.ppm, self.cx, self.cu = W, H, ppm, cx, cu

    def px(self, x, y, z=0.0):
        sx, su = project(x, y, z)
        return (self.W / 2 + (sx - self.cx) * self.ppm, self.H / 2 - (su - self.cu) * self.ppm)


def blockout(path, W=2752, H=1536):
    fr = Frame(W, H, W / 182.0, -3.0, 9.0)
    im = Image.new("RGB", (W, H), WATER)
    d = ImageDraw.Draw(im)
    g = lambda x, y: fr.px(x, y, ground_z(y) if y > -30 else 2.0)
    d.polygon([g(*p) for p in SHORE], fill=LAND)
    d.polygon([g(*p) for p in [(-10, -12), (28, -12), (28, 3), (-10, 3)]], fill=SQUARE)
    for a, b, c, e in ROADS.values():
        d.polygon([g(a, c), g(b, c), g(b, e), g(a, e)], fill=ROAD)
    # quay face
    for p, q in zip(SHORE[2:-1], SHORE[3:]):
        if p[1] == q[1]:
            d.polygon([fr.px(*p, 2), fr.px(*q, 2), fr.px(*q, 0), fr.px(*p, 0)], fill=STONE)
    bw = breakwater()
    d.line([fr.px(x, y, 0) for x, y in bw], fill=(100, 100, 108), width=int(4.5 * SE * fr.ppm + 2 * CE * fr.ppm))
    d.line([fr.px(x, y, 2) for x, y in bw], fill=(160, 160, 166), width=int(4.5 * SE * fr.ppm))
    for a, b in PIERS:
        d.line([fr.px(*a, 1.5), fr.px(*b, 1.5)], fill=WOOD, width=int(3 * fr.ppm))
    lx, ly = LIGHTHOUSE
    boxes = [(lx - 2.5, lx + 2.5, ly - 2.5, ly + 2.5, 2, 14, (225, 215, 185), (200, 190, 160))]
    for name, (label, a, b, c, e, h, kind) in BUILDINGS.items():
        z0 = ground_z(c)
        boxes.append((a, b, c, e, z0, ground_z((c + e) / 2) + h, FILL[kind], (176, 96, 62)))
    for a, b, c, e, z0, z1, wall, roof in sorted(boxes, key=lambda t: -t[3]):   # far to near
        d.polygon([fr.px(a, c, z0), fr.px(b, c, z0), fr.px(b, c, z1), fr.px(a, c, z1)], fill=wall, outline=INK)
        d.polygon([fr.px(a, c, z1), fr.px(b, c, z1), fr.px(b, e, z1), fr.px(a, e, z1)], fill=roof, outline=INK)
    fx, fy = fr.px(0, 0, 2.5)
    r = 2.5 * fr.ppm
    d.ellipse([fx - r, fy - r * SE, fx + r, fy + r * SE], fill=WATER, outline=INK, width=2)
    for label, a, b in GATES.values():
        za = ground_z(a[1])
        d.polygon([fr.px(*a, za), fr.px(*b, za), fr.px(*b, za + 6), fr.px(*a, za + 6)], fill=(170, 150, 130), outline=INK)
    im.save(path)
    return fr


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    plan(OUT / "district_plan.png")
    blockout(OUT / "district_blockout.png")
    print("ok")
