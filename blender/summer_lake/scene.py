"""Midnight sun over a still lake, with mist.

python blender/summer_lake/scene.py --shot shore|jetty --preset draft|check|still

The camera stands on the near shore and looks along +y towards the sun. The water is at z = 0.
"""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "shared"))
from nature import *  # noqa: E402,F403
from mathutils import Vector  # noqa: E402

rng = np.random.default_rng(5)
SHORE = 210.  # distance to the middle of the far shore


def far_shore(x):
    return SHORE + 60 * (noise(x / 160, 0 * x + 3, 4, 3) - .5) - .00045 * (np.asarray(x) - 40) ** 2 * .6


def land(x, y):
    """Far side: a low shore, then forest hills and two fells."""
    d = y - far_shore(x)
    z = np.where(d < 0, d * .05, 1.2 * step(0, 14, d) + .035 * np.maximum(d, 0))
    z = np.minimum(z, 16 + .004 * d)
    fells = 330 * np.exp(-(((x + 900) / 1000) ** 2 + ((y - 4300) / 1000) ** 2)) + 270 * np.exp(-(((x - 1500) / 900) ** 2 + ((y - 4000) / 900) ** 2))
    return z + fells * step(500, 2600, d) + 26 * step(120, 900, d) * (noise(x / 420, y / 420, 8, 4) - .32)


def forest_ground():
    m, n = material("forest_ground")
    p = n("NewGeometry").outputs["Position"]
    c = n.ramp(n("TexNoise", p, Scale=.06, Detail=8., Roughness=.7), (.35, (.012, .020, .010)), (.65, (.035, .045, .018)))
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=.95))
    return m


def water(ripple=1.):
    m, n = material("water")
    p = n("NewGeometry").outputs["Position"]
    d = n("CameraData").outputs["View Distance"]
    small = n("TexNoise", n("Mapping", p, Scale=(1.0, 2.6, 1)), Scale=1.7, Detail=3., Roughness=.5)
    long = n("TexNoise", n("Mapping", p, Scale=(.10, .34, 1)), Scale=1., Detail=3.)
    # Bands of calm and of light breeze
    breeze = n.ramp(n("TexNoise", n("Mapping", p, Scale=(.006, .035, 1)), Scale=1., Detail=4.), (.40, .22), (.62, 1.))
    h = n.math("ADD", n.math("MULTIPLY", small, .010 * ripple), n.math("MULTIPLY", long, .040 * ripple))
    h = n.math("MULTIPLY", h, breeze)
    fade = n("MapRange", d, 20., 320., 1., .35)
    b = n("Bump", fade, 1., Height=h)
    far = n("MapRange", d, 30., 330., .0, .075)
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=(.006, .010, .011, 1), Roughness=far, IOR=1.33, Specular_IOR_Level=.5, Normal=b))
    add("water", mesh("water", [(-3000, -20, 0), (3000, -20, 0), (3000, 900, 0), (-3000, 900, 0)], [(0, 1, 2, 3)], [m]))


def mist(strength=1.):
    """A thin layer on the water, thicker towards the far shore, and thin haze above everything."""
    m, n = material("mist")
    p = n("NewGeometry").outputs["Position"]
    x = n("SeparateXYZ", p)
    big = n("TexNoise", n("Mapping", p, Scale=(.014, .022, .10)), Scale=1., Detail=5., Roughness=.55, Distortion=.5)
    body = n.ramp(big, (.42, .05), (.68, 1.))
    top = n("MapRange", x.outputs["Z"], .2, 5.5, 1., 0., a_interpolation_type="SMOOTHERSTEP")
    start = n("MapRange", x.outputs["Y"], 40., 160., 0., 1.)
    dens = n.math("MULTIPLY", n.math("MULTIPLY", body, top), n.math("MULTIPLY", start, .020 * strength))
    n("OutputMaterial", Volume=n("VolumeScatter", (1, .95, .93, 1), dens, .55))
    box("mist", -420, 420, 40, 300, .02, 6, m, 0)
    m, n = material("haze")
    n("OutputMaterial", Volume=n("VolumeScatter", (1, .90, .86, 1), (.00011 * strength), .5))
    box("haze", -4500, 4500, 425, 6500, -5, 260, m, 0)


def far_forest(twigs, birches):
    trees = [spruce(i, h, twigs, w, .75) for i, (h, w) in enumerate(((13, .085), (11, .10), (15, .075), (9, .11), (12, .09)))]
    n = 9000
    x = rng.uniform(-420, 420, n)
    d = 3 + 260 * rng.random(n) ** 1.7
    y = far_shore(x) + d
    keep = noise(x / 34, y / 34, 21, 2) + .35 * step(8, 60, d) > .42
    x, y = x[keep], y[keep]
    at = np.stack([x, y, land(x, y) - .1], 1)
    scatter("far_spruce", trees, at, rng.uniform(0, 6.28, len(x)), rng.normal(.85, .2, len(x)).clip(.35, 1.35), rng, .02)
    x = rng.uniform(-420, 420, 900)
    y = far_shore(x) + 2 + 22 * rng.random(900) ** 1.5
    keep = noise(x / 40, y / 40, 5, 2) > .46
    x, y = x[keep], y[keep]
    scatter("far_birch", birches, np.stack([x, y, land(x, y) - .1], 1), rng.uniform(0, 6.28, len(x)), rng.uniform(.5, 1.1, len(x)), rng)


def rocks(places):
    models = [o.data for o in load("rock_moss_set_01") + load("rock_moss_set_02")]
    plain_rocks = [load("namaqualand_boulder_0%d" % i, lambda n: "LOD1" in n)[0].data for i in (5, 6)]
    # Lapland granite is grey: take the desert colour away, and darken the wet line at the water
    for me in models + plain_rocks:
        m = me.materials[0]
        for t in [t for t in m.node_tree.nodes if t.type == "TEX_IMAGE" and "diff" in t.image.filepath.lower()]:
            n = Nodes(m.node_tree, False)
            targets = [k.to_socket for k in t.outputs["Color"].links]
            z = n("SeparateXYZ", n("NewGeometry").outputs["Position"]).outputs["Z"]
            wet = n("MapRange", n.math("ADD", z, n.math("MULTIPLY", n("TexNoise", Scale=30.), .04)), .04, .09, .28, 1.)
            c = n("HueSaturation", Saturation=.35 if me in plain_rocks else .7, Value=n.math("MULTIPLY", wet, .75), Color=t)
            for k in targets:
                n.tree.links.new(c.outputs[0], k)
    for i, (x, y, z, size, turn) in enumerate(places):
        me = (models + plain_rocks)[i * 5 % 15]
        s = size / max(np.array([v[:] for v in bpy.data.objects.new("b", me).bound_box]).max(0) - np.array([v[:] for v in bpy.data.objects.new("b", me).bound_box]).min(0))
        add("rock", me, Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(s, 4))


def jetty(x0, x1, y0, y1, z):
    """Old grey planks on two beams and round posts."""
    m, n = material("planks")
    p = n("NewGeometry").outputs["Position"]
    each = n("ObjectInfo").outputs["Random"]
    shift = n("CombineXYZ", n.math("MULTIPLY", each, 50.), 0., 0.)
    q = n("VectorMath", p, shift, a_operation="ADD")
    grain = n("TexNoise", n("Mapping", q, Scale=(2.2, 60, 60)), Scale=1., Detail=8., Roughness=.65, Distortion=.4)
    crack = n.ramp(n("TexNoise", n("Mapping", q, Scale=(1.3, 45, 45)), Scale=1., Detail=3.), (.36, 1.), (.42, 0.))
    c = n.ramp(grain, (.3, (.085, .072, .062)), (.7, (.30, .275, .25)))
    c = n.mix(1, c, n.ramp(each, (0, .65), (1, 1.15)), "MULTIPLY")
    c = n.mix(crack, c, (.02, .016, .013))
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=n("MapRange", grain, .3, .7, .38, .62),
                          Normal=n("Bump", .7, .004, Height=n.math("SUBTRACT", grain, crack))))
    y = y0
    while y < y1:
        w = rng.uniform(.105, .135)
        o = box("plank", x0 + rng.normal(0, .012), x1 + rng.normal(0, .012), y, y + w, z - .032, z, m, .004)
        o.rotation_euler = (0, rng.normal(0, .004), rng.normal(0, .005))
        o.location.z += rng.normal(0, .002)
        y += w + rng.uniform(.006, .013)
    for x in (x0 + .14, x1 - .24):
        box("beam", x, x + .10, y0, y1 - .03, z - .17, z - .034, m, .006)
    lines = []
    for yy in np.arange(y0 + .6, y1 + .1, 2.1):
        for x, up in ((x0 - .05, .0), (x1 + .05, .0)):
            top = z + (.42 if yy > y1 - 1.5 else -.03)
            k = np.linspace(-1.2, top, 8)
            lines.append((np.stack([x + .01 * np.sin(k * 3 + yy), 0 * k + yy, k], 1), np.r_[np.full(7, .062), .058]))
    p, q = tubes(lines, 18)
    caps = [list(range(i * 144 + 126, i * 144 + 144)) for i in range(len(lines))]
    add("posts", mesh("posts", p, [list(f) for f in q] + caps, [m]))


def main():
    shot, preset = arguments(["shore", "jetty"])
    start()
    turn = {"shore": .035, "jetty": .012}[shot]  # the sun is a little to the right, or left
    if shot == "shore":
        sky("rosendal_park_sunset_puresky", .60 - turn, up=-1.5, strength=.30, tint=(1.0, .80, .74), saturation=1.3)
    else:
        sky("belfast_sunset_puresky", .663 - turn, strength=.33, tint=(1.0, .84, .72), saturation=1.3)
    a, high = 2 * math.pi * turn, math.radians({"shore": 4.3, "jetty": 3.9}[shot])
    sun = Vector((math.sin(a) * math.cos(high), math.cos(a) * math.cos(high), math.sin(high)))
    lamp("sun", "SUN", (0, 0, 0), 3.2, (1, .50, .22), -sun, math.radians(.6))
    # The sun itself, as the camera sees it
    disc = add("disc", mesh("disc", [(math.cos(t) * 150, math.sin(t) * 150, 0) for t in np.linspace(0, 6.283, 65)[:-1]],
                            [list(range(64))], [glowing("disc", (1, .55, .20), 22)]))
    disc.location = sun * 19000
    disc.rotation_euler = (-sun).to_track_quat("-Z", "Y").to_euler()
    disc.visible_diffuse = disc.visible_shadow = disc.visible_volume_scatter = False
    ground = forest_ground()
    fan("far_land", 130, 7000, 320, 520, 1.1, land, ground)
    twigs = spruce_twigs((.60, .66, .45))
    green = leaf_material("green", [(0, (.045, .10, .012)), (.6, (.10, .17, .02)), (1, (.17, .22, .03))])
    far_forest(twigs, [birch(30 + i, 9, green, 1, .11, 7000, .05, .22) for i in range(3)])
    reed = leaf_material("reed", [(0, (.05, .085, .015)), (.7, (.11, .15, .03)), (1, (.22, .19, .07))], .4)
    tufts = [sedge(i, reed, .62, .07, 34) for i in range(5)]

    def reeds(count, x0, x1, y0, y1, seed, edge=.55):
        x, y = rng.uniform(x0, x1, count), rng.uniform(y0, y1, count)
        keep = noise(x / 1.6, y / 1.1, seed, 2) > edge
        x, y = x[keep], y[keep]
        scatter("reeds", tufts, np.stack([x, y, 0 * x - .12], 1), rng.uniform(0, 6.28, len(x)), rng.uniform(.6, 1.25, len(x)), rng, .06)

    mist(1.)
    if shot == "shore":
        water(1.)
        rocks([(-1.9, 5.2, -.18, 1.5, .4), (-3.3, 6.6, -.20, 2.0, 2.0), (-.75, 6.4, -.10, .75, 1.1), (3.0, 6.2, -.12, .9, 1.0),
               (3.6, 7.6, -.22, 1.9, 5.0), (-4.6, 9.5, -.22, 1.7, 4.1), (-2.6, 9.8, -.12, .8, .2),
               (5.8, 11., -.2, 1.5, 1.9)])
        reeds(900, -8, -1.2, 6.5, 13, 3)
        reeds(700, 2.6, 9, 5.5, 14, 14)
        camera((0, 0, 1.25), (0, 30, .85), 30, 9., 9.)
        render(__file__, shot, preset, .3, "AgX - Medium High Contrast", .3, volume_step=1.)
    else:
        water(.75)
        jetty(-.15, 1.15, .4, 9.6, .40)
        reeds(1300, -9, -1.3, 4.5, 14, 3, .50)
        reeds(700, 3.2, 9, 6, 14, 8, .52)
        # A birch on the right hangs over the water
        for i, (x, y, h, t) in enumerate(((5.6, 9.5, 7.5, .6), (7.6, 12.5, 8.5, 2.6), (6.6, 7.2, 5.5, 4.))):
            o = add("birch", birch(40 + i, h, green, 1, .052, 30000, .06, .27, .16))
            o.location, o.rotation_euler = (x, y, .1), (0, -.10, t)
        bank = lambda x, y: .75 * step(4.4, 7.4, x + .5 * (noise(x, y / 1.4, 31, 2) - .5)) - .12 + .10 * (noise(x * 2, y * 2, 2, 3) - .5)
        grid("bank", np.linspace(3.6, 16, 160), np.linspace(1, 20, 240), bank, ground)
        x, y = rng.uniform(4.7, 14, 5200), rng.uniform(2, 19, 5200)
        grass = [sedge(50 + i, reed, .38, .08, 60, .0026) for i in range(5)]
        scatter("grass", grass, np.stack([x, y, bank(x, y) - .02], 1), rng.uniform(0, 6.28, 5200), rng.uniform(.6, 1.2, 5200), rng)
        camera((.15, -1.1, 1.75), (.55, 30, .25), 28, 9., 9.)
        render(__file__, shot, preset, .5, "AgX - Medium High Contrast", .3, volume_step=1.)


main()
