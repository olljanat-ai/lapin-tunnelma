"""Ruska: the autumn colours of Lapland.

python blender/ruska/scene.py --shot fell|pond --preset draft|check|still

fell: from a hillside over a valley with a lake to rounded fells. pond: yellow birches and dark spruces mirrored in still water.
"""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "shared"))
from nature import *  # noqa: E402,F403
from mathutils import Vector  # noqa: E402

rng = np.random.default_rng(9)
LAKE = -92.  # height of the lake in the valley, metres from the feet of the camera


def valley(x, y):
    """The camera stands on a slope at (0, 0). The valley floor is about 90 m lower, and the fells rise behind it."""
    r = np.hypot(x * .8, y)
    z = -.055 * y - 90 * step(16, 480, y + .12 * x) + .055 * np.minimum(y, 520) * step(35, 520, y)
    z = z + 1.0 * (noise(x / 9, y / 9, 3, 3) - .5) * step(2, 12, r) + 7 * step(60, 300, r) * (noise(x / 90, y / 90, 6, 3) - .5)
    z = z + .22 * (noise(x / 1.3, y / 1.3, 13, 2) - .5)
    # The lake lies in a hollow
    lake = np.exp(-(((x - 90 - .10 * (y - 900)) / 330) ** 2 + ((y - 1050) / 260) ** 2) ** 1.5)
    z = z - 13 * lake
    rise = 0
    for cx, cy, w, d, h in ((-1700, 5000, 1150, 1300, 640), (450, 6600, 1250, 1400, 860), (2700, 5300, 1100, 1300, 560),
                            (-4300, 7500, 1700, 1700, 800), (5200, 8000, 1700, 1700, 840)):
        rise = rise + h * np.exp(-((np.abs(x - cx) / w) ** 2.3 + (np.abs(y - cy) / d) ** 2.3))
    z = z + rise * (.94 + .16 * noise(x / 700, y / 700, 17, 4)) * step(1300, 3600, y)
    return z + step(500, 2600, y) * 60 * (noise(x / 800, y / 800, 23, 4) - .42)


def tundra():
    """Ground between the shrubs near by, and the colours of the whole forest far away."""
    m, n = material("tundra")
    p = n("NewGeometry").outputs["Position"]
    x = n("SeparateXYZ", p)
    fine = n("TexNoise", p, Scale=5., Detail=9., Roughness=.7)
    near = n.ramp(fine, (.30, (.030, .018, .010)), (.48, (.10, .045, .018)), (.62, (.16, .075, .022)), (.75, (.21, .20, .15)))
    # Far: yellow birch woods, dark spruce, red bog, and grey-brown bare tops
    patch = n("TexNoise", n("Mapping", p, Scale=(.0042, .0060, .010)), Scale=1., Detail=9., Roughness=.66)
    speck = n("TexNoise", p, Scale=.075, Detail=5., Roughness=.75)
    mixd = n.math("ADD", n.math("MULTIPLY", patch, .62), n.math("MULTIPLY", speck, .38))
    wood = n.ramp(mixd, (.38, (.018, .026, .012)), (.46, (.050, .045, .013)), (.51, (.25, .115, .012)), (.57, (.34, .165, .014)), (.64, (.21, .050, .014)))
    top = n.ramp(n("TexNoise", p, Scale=.018, Detail=9., Roughness=.7), (.35, (.13, .058, .032)), (.52, (.17, .105, .065)), (.7, (.20, .17, .14)))
    line = n("MapRange", n.math("ADD", x.outputs["Z"], n.math("MULTIPLY", n("TexNoise", p, Scale=.004, Detail=6.), 160.)), 120., 260., 0., 1., a_interpolation_type="SMOOTHSTEP")
    far = n.mix(line, wood, top)
    c = n.mix(n("MapRange", x.outputs["Y"], 90., 420., 0., 1.), near, far)
    bumps = n("Bump", .8, .05, Height=fine)
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=.95, Specular_IOR_Level=.1, Normal=bumps))
    return m


def rocks(places, height):
    """Grey lichen-covered stones."""
    models = [o.data for o in load("rock_moss_set_01") + load("rock_moss_set_02")]
    seen = set()
    for me in models:
        m = me.materials[0]
        if m.name in seen:
            continue
        seen.add(m.name)
        for t in [t for t in m.node_tree.nodes if t.type == "TEX_IMAGE" and "diff" in t.image.filepath.lower()]:
            n = Nodes(m.node_tree, False)
            targets = [k.to_socket for k in t.outputs["Color"].links]
            p = n("NewGeometry").outputs["Position"]
            lichen = n.ramp(n("TexNoise", p, Scale=9., Detail=9., Roughness=.7), (.52, 0.), (.60, .75))
            c = n.mix(lichen, n("HueSaturation", Saturation=.4, Value=.95, Color=t), (.33, .36, .27))
            for k in targets:
                n.tree.links.new(c.outputs[0], k)
    for i, (x, y, size, turn) in enumerate(places):
        add("rock", models[(i * 5 + 1) % len(models)], Matrix.Translation((x, y, float(height(np.array(x), np.array(y))) - .12 * size)) @
            Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(size * .42, 4))


def place(count, x0, x1, y0, y1, height, keep, sink=.03):
    x, y = rng.uniform(x0, x1, count), rng.uniform(y0, y1, count)
    k = keep(x, y)
    x, y = x[k], y[k]
    return np.stack([x, y, height(x, y) - sink], 1)


def wedge(count, near, far, wide, height, keep, sink=.03):
    """Points in front of the camera, as dense everywhere in the picture."""
    y = near * (far / near) ** (rng.random(count) ** .75)
    x = rng.uniform(-wide, wide, count) * (y + 1.5)
    k = keep(x, y)
    x, y = x[k], y[k]
    return np.stack([x, y, height(x, y) - sink], 1)


def put(name, models, at, low, high, lean=.05):
    return scatter(name, models, at, rng.uniform(0, 6.28, len(at)), rng.uniform(low, high, len(at)), rng, lean)


YELLOW = [(0, (.36, .12, .006)), (.3, (.60, .26, .010)), (.65, (.74, .42, .022)), (1, (.46, .38, .035))]
RED = [(0, (.16, .008, .008)), (.35, (.36, .020, .010)), (.6, (.50, .060, .010)), (.82, (.55, .17, .012)), (1, (.42, .24, .025))]
BERRY = [(0, (.10, .010, .014)), (.5, (.24, .018, .016)), (.8, (.30, .06, .015)), (1, (.10, .11, .02))]


def haze(density, top, y0, y1, colour):
    m, n = material("haze")
    n("OutputMaterial", Volume=n("VolumeScatter", (*colour, 1), density, .3))
    box("haze", -9000, 9000, y0, y1, -200, top, m, 0)


def sunlight(column, side, high, power, colour):
    """Sun at 'side' degrees to the right of the view."""
    a, h = math.radians(side), math.radians(high)
    sun = Vector((math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h)))
    lamp("sun", "SUN", (0, 0, 0), power, colour, -sun, math.radians(.6))


def still_water(z, size, y0, y1, bump=.004):
    m, n = material("water")
    p = n("NewGeometry").outputs["Position"]
    h = n("TexNoise", n("Mapping", p, Scale=(.8, 2.4, 1)), Scale=1.2, Detail=3.)
    breeze = n.ramp(n("TexNoise", n("Mapping", p, Scale=(.03, .14, 1)), Scale=1., Detail=3.), (.42, .15), (.62, 1.))
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=(.010, .009, .006, 1), Roughness=.015, IOR=1.33,
                          Normal=n("Bump", .8, 1., Height=n.math("MULTIPLY", n.math("MULTIPLY", h, bump), breeze))))
    add("water", mesh("water", [(-size, y0, z), (size, y0, z), (size, y1, z), (-size, y1, z)], [(0, 1, 2, 3)], [m]))


def fell():
    ground = tundra()
    fan("land", .8, 12000, 760, 700, 1.25, valley, ground)
    still_water(LAKE - 3.5, 900, 600, 1600, .02)
    yellow, red, berry = leaf_material("yellow", YELLOW), leaf_material("red", RED), leaf_material("berry", BERRY)
    dry = leaf_material("dry", [(0, (.20, .12, .04)), (1, (.42, .30, .12))], .3)
    anywhere = lambda x, y: noise(x / 2.2, y / 2.2, 41, 3) > .43
    other = lambda x, y: noise(x / 1.7, y / 1.7, 77, 3) > .44
    # Patches: red dwarf birch, amber dwarf birch, green and purple bilberry, crowberry and dry grass between them
    amber = leaf_material("amber", [(0, (.34, .09, .008)), (.5, (.55, .22, .014)), (1, (.44, .32, .04))])
    green = leaf_material("green", [(0, (.030, .050, .010)), (.6, (.075, .095, .018)), (1, (.17, .10, .02))])
    zone = lambda x, y: noise(x / 4.5, y / 6, 91, 3)
    put("dwarf_birch", [shrub(i, red, .30, .30, 30, .021, 2200) for i in range(6)], wedge(13000, 1.6, 90, .95, valley, lambda x, y: anywhere(x, y) & (zone(x, y) > .49)), .6, 1.45, .10)
    put("amber_birch", [shrub(i + 8, amber, .32, .30, 30, .021, 2000) for i in range(5)], wedge(12000, 1.6, 90, .95, valley, lambda x, y: anywhere(x, y) & (zone(x, y) < .47) & (zone(x, y) > .37)), .6, 1.5, .10)
    put("crowberry", [shrub(i + 14, green, .11, .26, 34, .013, 2200) for i in range(4)], wedge(15000, 1.3, 60, .95, valley, lambda x, y: zone(x, y) < .50), .7, 1.4, .10)
    put("bilberry", [shrub(20 + i, berry, .15, .24, 30, .016, 1800) for i in range(5)], wedge(17000, 1.3, 45, .95, valley, other), .7, 1.4, .10)
    put("dry_grass", [sedge(i, dry, .30, .06, 40, .0022) for i in range(4)], wedge(6500, 1.6, 50, .95, valley, lambda x, y: noise(x / 1.2, y / 1.2, 5, 2) > .55), .6, 1.2)
    rocks([(-1.9, 4.6, 1.0, .5), (2.7, 6.5, 1.5, 2.2), (-4.6, 9.8, 2.0, 1.2), (1.2, 11.5, .9, 4.0), (7.6, 13.5, 2.2, .1), (-9.5, 19, 2.4, 3.3),
           (4.0, 24, 1.6, 5.1), (-2.4, 17, 1.0, 2.9), (13, 27, 2.6, 1.)], valley)
    birches = [birch(60 + i, h, yellow, s, .046, 21000, .13, .33, .18) for i, (h, s) in enumerate(((3.4, 4), (2.7, 3), (4.0, 5), (3.0, 2)))]
    near = np.array([(-6.4, 11.5), (-8.3, 14.5), (6.9, 17.5), (9.5, 21), (-13, 22), (12.5, 18.5), (-4.6, 26), (17, 30), (-17, 31)], float)
    at = np.stack([near[:, 0], near[:, 1], valley(near[:, 0], near[:, 1]) - .05], 1)
    put("birch_near", birches, at, .8, 1.2, .06)
    clear = lambda x, y: (noise(x / 26, y / 26, 51, 3) > .50) & (np.abs(x + 2) > 2 + .05 * y)
    put("birch_slope", birches, wedge(1500, 28, 330, .95, valley, clear), .7, 1.4, .06)
    small = [birch(70 + i, 5.5, yellow, 3, .15, 2600, .12, .32, .15) for i in range(4)]
    twigs = spruce_twigs((.60, .66, .45))
    spruces = [spruce(i, h, twigs, w, .7) for i, (h, w) in enumerate(((13, .085), (11, .10), (9, .10)))]
    dryland = lambda x, y: valley(x, y) > LAKE - 2.8
    put("birch_valley", small, wedge(30000, 200, 2600, .85, valley, lambda x, y: dryland(x, y) & (noise(x / 130, y / 130, 61, 3) > .43)), .8, 1.5)
    put("spruce_valley", spruces, wedge(17000, 170, 2600, .85, valley, lambda x, y: dryland(x, y) & (noise(x / 150, y / 150, 62, 3) > .50)), .55, 1.2, .02)
    haze(.000050, 700, 700, 11000, (.80, .88, 1.0))
    sky("kloppenheim_06_puresky", .14, strength=.95, tint=(1., .97, .95))
    sunlight(0, -78, 13, 5.0, (1, .70, .42))
    camera((0, 0, 2.7), (.6, 30, -.75), 32)
    return .35


def bank_edge(x):
    return 34 + 15 * (noise(x / 15, 0 * x + 5, 3, 3) - .5) + .006 * x * x * .5


def shore(x, y):
    d = y - bank_edge(x)
    z = np.where(d < 0, .12 * np.maximum(d, -6), .55 * step(0, 2.2, d) + .05 * np.maximum(d, 0) + .10 * np.maximum(d - 18, 0))
    return z + .30 * step(0, 4, d) * (noise(x / 3, y / 3, 8, 3) - .5)


def pond():
    ground = tundra()
    grid("shore", np.linspace(-60, 60, 420), np.linspace(24, 100, 300), shore, ground)
    still_water(0, 90, -5, 60, .0045)
    yellow, red, berry = leaf_material("yellow", YELLOW), leaf_material("red", RED), leaf_material("berry", BERRY)
    dry = leaf_material("dry", [(0, (.26, .13, .03)), (1, (.50, .34, .11))], .35)
    land = lambda x, y: y > bank_edge(x) + .25
    put("dwarf_birch", [shrub(i, red, .42, .40, 30, .028, 2000) for i in range(5)], place(5200, -48, 48, 28, 55, shore, lambda x, y: land(x, y) & (noise(x / 2.4, y / 2.4, 41, 2) > .40)), .7, 1.5, .1)
    put("bilberry", [shrub(20 + i, berry, .20, .34, 26, .024, 1300) for i in range(4)], place(5200, -48, 48, 28, 50, shore, land), .7, 1.4, .1)
    put("sedge", [sedge(i, dry, .62, .10, 50, .0035) for i in range(5)], place(9000, -48, 48, 26, 42, lambda x, y: np.maximum(shore(x, y), -.12), lambda x, y: (np.abs(y - bank_edge(x) - .1) < .3 + 1.6 * noise(x / 5, 0 * x, 14, 2) ** 2) & (noise(x / 2.6, y / 2.6, 4, 2) > .50), .04), .6, 1.25)
    put("sedge_near", [sedge(i + 9, dry, .55, .06, 26, .003) for i in range(5)], place(420, -7, 7, 4.2, 9.5, lambda x, y: 0 * x - .10, lambda x, y: (np.abs(x + .4) > 1.9 + .12 * y) & (noise(x / 1.1, y / .8, 6, 2) > .52)), .6, 1.15)
    for i, (x, dy, h, stems) in enumerate(((-14.5, 2.0, 6.2, 3), (-11.6, 4.4, 8.4, 2), (-9.9, 1.6, 4.2, 4), (-2.6, 5.2, 5.6, 3), (3.6, 1.7, 6.6, 3), (5.9, 3.2, 8.2, 2), (8.0, 1.8, 3.8, 5),
                                           (15.8, 2.0, 5.6, 4), (-19.5, 2.6, 6.8, 3), (21., 3.4, 7.2, 2), (-25, 3., 6.4, 3), (26, 3, 6, 3))):
        y = float(bank_edge(np.array(x))) + dy
        o = add("birch", birch(80 + i, h, yellow, stems, .055, 34000, .10, .30, .15))
        o.location = (x, y, float(shore(np.array(x), np.array(y))) - .05)
    twigs = spruce_twigs((.62, .68, .46))
    spruces = [spruce(i, h, twigs, w) for i, (h, w) in enumerate(((13, .085), (11, .10), (15, .078), (8, .12), (12, .09)))]
    put("spruce", spruces, place(420, -55, 55, 37, 92, shore, lambda x, y: y > bank_edge(x) + 4.5), .6, 1.15, .02)
    small = [birch(70 + i, 7, yellow, 2, .085, 12000, .09, .28, .2) for i in range(4)]
    put("birch_behind", small, place(260, -52, 52, 38, 90, shore, lambda x, y: (y > bank_edge(x) + 4) & (noise(x / 9, y / 9, 3, 2) > .45)), .7, 1.3)
    places = [(-7.2, 33.2, 1.5, .4), (-2.0, 32.0, 1.9, 2.), (3.4, 32.6, 1.4, 4.), (8.8, 34.2, 2.2, 1.1), (-15.6, 34.2, 2.3, 3.), (17.5, 36., 2.0, 5.)]
    rocks([(x, float(bank_edge(np.array(x))) - .1, s, t) for x, _, s, t in places], lambda x, y: 0 * x - .02)
    haze(.0011, 40, 40, 140, (.95, .93, 1.0))
    sky("kloppenheim_06_puresky", .92, strength=.80, tint=(1., .97, .95))
    sunlight(0, -118, 17, 5.2, (1, .72, .45))
    camera((0, 0, 1.55), (0, 34, 2.35), 32)
    return .4


def main():
    shot, preset = arguments(["fell", "pond"])
    start()
    exposure = {"fell": fell, "pond": pond}[shot]()
    render(__file__, shot, preset, exposure, "AgX - Medium High Contrast", .15)


main()
