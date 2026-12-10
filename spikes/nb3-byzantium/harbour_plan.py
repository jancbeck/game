"""The harbour district as data: the one plan every picture and every game screen is cut from.

Metres, origin at the fountain, x east, y north (uphill), z up. Source: harbor-district-layout.md
plus the changes of 10 December 2026 (bakery and bread hall instead of the coppersmiths, aqueduct
along the north edge with the north gate under it, cliff with trees in the north-west, breakwater
with a wall, bigger square with one long stone pier and wooden jetties, post office as its own house).

LAND     rectangles of ground with a height; later ones lie on top of earlier ones
ZONES    where a figure may walk: rectangle and height (or a ramp); the ground model is checked against them
STAIRS   flights of steps (they are zones with a ramp)
HOUSES   name, x0, x1, y0, y1, base z, wall height, roof, turn in degrees, colour, words for the painter
PROPS    things that stand on walkable ground
"""
WATER_Z = -1.6
SHORE_Y = -27.5          # the quay edge west of the square
APRON_Y = -32.0          # the square reaches 4.5 m further into the water
ROAD_X = (-1.0, 14.0)     # the north road

# x0, x1, y0, y1, z, kind
LAND = [
    (-110, 28, SHORE_Y, 110, 0.0, "ground"),          # the low ground: square, west road, quays
    (28, 100, -22, 110, 0.0, "ground"),
    (-3, 28, APRON_Y, SHORE_Y + 0.01, 0.0, "ground"),  # the square's apron               # east of the square the shore runs at y = -22
    (-84, -1, 13.2, 22, 1.0, "ground"), (-84, -1, 22, 37, 2.0, "ground"), (-34, -1, 37, 53, 3.0, "ground"), (-34, -1, 53, 110, 4.0, "ground"),
    (14, 80, 19, 22, 1.0, "ground"), (14, 80, 22, 37, 2.0, "ground"), (14, 80, 37, 53, 3.0, "ground"), (14, 80, 53, 110, 4.0, "ground"),
    (-1, 14, 10, 110, 1.0, "ground"), (-1, 14, 23, 110, 2.0, "ground"), (-1, 14, 38, 110, 3.0, "ground"), (-1, 14, 54, 110, 4.0, "ground"),
    # the cliff in the north-west: shelves of rock, each higher than the last
    (-84, -53, 24, 34, 3.2, "rock"), (-84, -34, 34, 46, 5.0, "rock"), (-84, -34, 46, 60, 8.0, "rock"), (-110, -34, 60, 110, 11.0, "rock"),
    (-110, -84, 30, 60, 9.0, "rock"),
]

# name: rect [x0, x1, y0, y1], z or ramp [axis, a, za, b, zb]
ZONES = {
    "square":      ([-13.2, 28, -5, 3], 0.0),
    "apron":       ([-3, 28, APRON_Y, -5], 0.0),
    "pier":        ([10, 15, -56, APRON_Y], 0.0),
    "jetty_w1":    ([0, 10, -37, -34.8], 0.0),
    "jetty_e":     ([15, 26, -47, -44.8], 0.0),
    "jetty_w2":    ([-1, 10, -54, -51.8], 0.0),
    "quay_w":      ([-80, -3, SHORE_Y, -24.5], 0.0),
    "quay_e":      ([28, 77, -22, -18.5], 0.0),
    "west_road":   ([-81.5, -13.2, -5, 1], 0.0),
    "east_road":   ([28, 77, -1.5, 4], 0.0),
    "under_gallery": ([-12.8, -6.2, 2.5, 3.9], 0.0),
    "stair_foot":  ([-1.0, 0.6, 2.2, 3.9], 0.0),
    "passage":     ([-15.2, -13.4, 1, 11], 0.0),
    "passage_steps": ([-15.2, -13.2, 11, 13.2], ["y", 11, 0.0, 13.2, 1.0]),
    "passage_top": ([-15.2, -13.2, 13.2, 19.5], 1.0),
    "alley_w":     ([-72, -15.2, 13.2, 15.2], 1.0),
    "alley_e":     ([-13.2, -1, 17.2, 19.5], 1.0),
    "lane_w":      ([-72, -69.7, 1, 10], 0.0),
    "lane_steps":  ([-72, -69.7, 10, 13.2], ["y", 10, 0.0, 13.2, 1.0]),
    "road0":       ([-1, 14, 3, 8], 0.0),
    "flight_a":    ([-1, 14, 8, 10], ["y", 8, 0.0, 10, 1.0]),
    "terrace1":    ([-1, 14, 10, 21], 1.0),
    "flight_b":    ([-1, 14, 21, 23], ["y", 21, 1.0, 23, 2.0]),
    "terrace2":    ([-1, 14, 23, 36], 2.0),
    "flight_c":    ([-1, 14, 36, 38], ["y", 36, 2.0, 38, 3.0]),
    "terrace3":    ([-1, 14, 38, 52], 3.0),
    "flight_d":    ([-1, 14, 52, 54], ["y", 52, 3.0, 54, 4.0]),
    "terrace4":    ([-1, 14, 54, 72], 4.0),
    "mill_lane":   ([14, 62, 23.2, 25.4], 2.0),
    "bread_yard":  ([14, 36, 38.2, 44.3], 3.0),
    "bakery_lane": ([36, 64, 38.2, 40], 3.0),
    "chapel_court": ([14, 30, 54.2, 56.8], 4.0),
}

# name, x0, x1, y0, y1, base z, wall height, roof (kind, ridge axis, ridge height), turn, colour, words
HOUSES = [
    ("warehouse_1", -29, -3.5, -24, -6, 0, 7.5, ("gable", "x", 2.8), -0.8, "wall",
     "the grain warehouse: a long hall of banded grey stone and red brick with a patched clay-tile roof and wide plank doors in its east wall"),
    ("warehouse_2", -62, -32, -21, -6, 0, 6.5, ("gable", "x", 2.4), 1.2, "wall2", "a second storehouse of rough plastered rubble"),
    ("west_store", -81, -66, -22, -6, 0, 6.0, ("gable", "x", 2.0), -1.5, "wall", "a customs store by the west gate"),
    ("guard_house", -81.5, -72, 3, 13.2, 0, 4.6, ("shed", "y", 1.4), 0, "wall2", "the low guard house of the west gate"),
    ("shop_1", -69.7, -57, 1.0, 13.2, 0, 6.2, ("gable", "x", 2.0), 0, "wall2", "a house with an open shop front on the ground floor"),
    ("shop_2", -57, -46.5, 1.5, 13.2, 0, 7.4, ("gable", "x", 2.2), 0, "wall", "a taller shop house"),
    ("shop_3", -46.5, -36, 0.8, 13.2, 0, 6.0, ("gable", "x", 1.8), 0, "wall2", "a shop house"),
    ("shop_4", -36, -26, 1.3, 13.2, 0, 7.8, ("gable", "x", 2.2), 0, "wall", "a tall shop house of three storeys"),
    ("shop_5", -26, -15.2, 1.0, 13.2, 0, 6.4, ("gable", "x", 2.0), 0, "wall2",
     "a two-storey shop house with rose plaster that has fallen off in patches, an open shop front under a striped awning"),
    ("inn", -13, -1, 4, 17, 0, 6.6, ("gable", "x", 2.3), 0, "wall",
     "the inn: two storeys of ochre plaster over a stone base, a plank door at ground level under its wooden gallery and a second door on the gallery"),
    ("tavern", -63, -53, 15.4, 24, 1, 4.2, ("gable", "x", 1.6), 2.0, "wall2", "a small rough wine shop"),
    ("tenement_small", -51, -35, 15.4, 30, 1, 8.0, ("gable", "y", 2.2), -1.5, "wall", "a packed tenement of three storeys"),
    ("tenement_large", -32, -1, 19.7, 33, 1, 9.0, ("gable", "x", 2.4), 0.7, "wall2", "a large tenement of three storeys with many small windows and washing lines"),
    ("bathhouse", -32, -1, 39, 60, 2, 7.0, ("domes", "x", 2.6), 0, "wall", "the bathhouse: brick-banded walls, a flat roof with two low domes and a smoking chimney"),
    ("post_office", 14, 28, 3, 19, 0, 7.0, ("gable", "x", 2.2), 0, "wall",
     "the post station: a sober official house of banded grey stone and red brick, small arched windows, one plank door in its west wall"),
    ("stables", 28.6, 71, 4.6, 19, 0, 4.6, ("gable", "x", 2.0), 0.6, "wall2", "the long low stables of the post, with a row of stall doors to the road"),
    ("harbour_office", 36, 76, -18, -2, 0, 8.5, ("gable", "x", 2.6), 0, "wall",
     "the harbour office: the largest and most official building, dressed stone with brick bands and a row of arched windows"),
    ("office_tower", 28, 36, -18, -2, 0, 12.0, ("hip", "x", 2.6), 0, "wall", "the square corner tower of the harbour office with its door to the square"),
    ("flour_store", 40, 66, 26, 36, 2, 6.5, ("gable", "x", 2.2), -1.2, "wall2", "the flour store of the bakery"),
    ("bread_hall", 15, 34, 44.5, 51, 3, 4.4, ("shed", "y", 1.6), 0, "wall", "the hall where bread is handed out: an open front with counters under a lean-to roof"),
    ("bakery", 37, 62, 40.4, 55, 3, 6.0, ("gable", "x", 2.4), 1.5, "wall", "the bakery with two brick chimneys"),
    ("chapel", 15, 27, 57, 69, 4, 7.5, ("chapel", "x", 2.4), 0, "wall", "the chapel: a small church with a low dome and an apse"),
    # houses nestled into the cliff
    ("cliff_house_1", -80, -70, 36, 44, 5, 5.0, ("gable", "x", 1.8), 2, "wall2", "a small house on the cliff"),
    ("cliff_house_2", -66, -56, 35.5, 43, 5, 5.5, ("gable", "y", 1.8), 4, "wall", "a small house on the cliff"),
    ("cliff_house_3", -52, -40, 36, 45, 5, 6.0, ("gable", "x", 2.0), -3, "wall2", "a house on the cliff"),
    ("cliff_house_4", -78, -66, 49, 57, 8, 5.0, ("gable", "x", 1.8), 3, "wall", "a house high on the cliff"),
    ("cliff_house_5", -60, -48, 48, 58, 8, 5.5, ("gable", "y", 2.0), -4, "wall2", "a house high on the cliff"),
    ("cliff_house_6", -46, -37, 50, 58, 8, 5.0, ("gable", "x", 1.6), 1, "wall", "a house high on the cliff"),
    ("cliff_house_7", -74, -62, 62, 69, 11, 5.0, ("gable", "x", 1.8), 2, "wall2", "a house at the top of the cliff"),
    ("cliff_house_8", -55, -42, 61.5, 69, 11, 5.2, ("gable", "x", 1.8), -3, "wall", "a house at the top of the cliff"),
]

# city walls: x0, x1, y0, y1, z0, z1
WALLS = [("west_wall", -84, -82.5, SHORE_Y, -5.6, 0, 7), ("west_wall", -84, -82.5, 1.6, 34, 0, 7), ("west_gate", -85.5, -81.5, -5.6, 1.6, 0, 10.5),
         ("east_wall", 78, 79.5, -22, -2.6, 0, 7), ("east_wall", 78, 79.5, 4.6, 72, 0, 7), ("east_gate", 77, 81, -2.6, 4.6, 0, 10.5)]
AQUEDUCT = dict(y0=72.5, y1=75.5, x0=-108, x1=98, deck0=14.5, deck1=17.0, piers_w=range(0, -112, -8), piers_e=range(15, 100, 8))

# the breakwater: its centre line, from the quay to the lighthouse
MOLE = [(-50, SHORE_Y), (-49.5, -52), (-31, -68), (2, -77), (31, -79)]
LIGHTHOUSE = (35, -79)
PIER = (10, 15, -56, APRON_Y)
JETTIES = [(0, 10, -37, -34.8), (15, 26, -47, -44.8), (-1, 10, -54, -51.8)]

# The inn's outside stair and gallery, as in the inn corner scene (blockout.py STAIR, GALLERY), against the south wall (y = 4), with the same measures as there:
# stone steps rising to the west, a wooden gallery on four posts that the stair reaches. Walkable (UPPER below).
INN_STAIR = dict(x_top=-6.0, x_bottom=-1.0, y0=2.6, y1=4.0, rise=3.5)
INN_GALLERY = dict(x0=-13.0, x1=-6.0, y0=2.3, y1=4.0, z=3.5, posts=(-13.0, -10.7, -8.35, -6.0))
# walk zones that lie on a building, not on the ground: name -> rect, z or ramp, links. The ground rules A, B, C do not apply to them.
UPPER = {
    "stair":   ([-6.0, -1.0, 2.75, 3.9], ["x", -1.0, 0.0, -6.0, 3.5]),
    "gallery": ([-12.8, -6.0, 2.55, 3.9], 3.5),
}
UPPER_LINKS = [("stair_foot", "stair"), ("stair", "gallery")]
# authored exceptions of the walk area, as in the inn corner scene (page/layers/layers.json), each with its reason
WALK_OPEN = [
    {"zone": "under_gallery", "rect": [-10.6, -9.1, 2.5, 3.9], "why": "the inn's lower door is reached through the bay between the second and third post"},
    {"zone": "square", "rect": [-10.6, -9.1, 1.0, 2.5], "why": "way into that bay"},
]
GATES_OPEN = [["square", "under_gallery", [-9.85, 2.5]]]

TREES = [(7.6, -2.4, "tree"), (20, 30, None), (27, 31.5, None), (33, 29, None), (29.5, 60, None), (30, 66.5, None),
         (-70, 31, None), (-78, 28, None), (-62, 30.5, None), (-38, 34.5, None), (-45, 47.5, None), (-82, 47, None), (-64, 59.5, None),
         (-36, 62, None), (-80, 60.5, None), (-58, 70, None), (-37, 70, None), (-90, 40, None), (-95, 52, None), (-92, 66, None),
         (-20, 35.5, None), (-8, 35.5, None), (68, 40, None), (72, 47, None), (70, 60, None), (45, 62, None), (56, 66, None)]

# things on walkable ground: name -> (height in metres that blocks walking, words)
PROPS = {
    "fountain": (0.5, "the round stone fountain with its bowl of water and its central column"),
    "tree": (0.4, "the tree in its round stone planter"),
    "cart": (0.8, "the two-wheeled wooden hand cart with its two shafts"),
    "awning": (None, "the striped cloth awning on its two wooden posts"),
    "jars": (0.8, "the row of clay amphorae against the wall"),
    "crates": (0.6, "the stack of wooden crates"),
    "sacks": (0.6, "the pile of grain sacks"),
    "stall": (0.9, "the market stall: a plank table with a cloth roof on poles"),
    "beacon": (1.0, "the stone beacon: a round stone stand that carries an iron fire basket"),
    "bollards": (0.5, "the short stone mooring bollards on the quay edge"),
    "boat": (None, "the moored wooden boat with its mast and furled sail"),
}
