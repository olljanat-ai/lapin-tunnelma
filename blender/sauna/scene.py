"""Sauna stove: dark stones, glow from below and steam.

python blender/sauna/scene.py --shot stones|stove --preset draft|check|still

The stones are dropped into the stove with Blender's own physics. The pile is kept in cache/pile.npy.
"""
import os
import sys

import bpy
import numpy as np
import bmesh  # after bpy
from mathutils import Euler, Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "shared"))
from common import *  # noqa: E402,F403

# The stove: half width, half depth, height of the rim, depth of the stone space
W, D, RIM, DEEP = .27, .23, .78, .20
STONES = ["namaqualand_boulder_03", "namaqualand_boulder_04", "namaqualand_boulder_05", "namaqualand_boulder_06",
          "rock_07", "rock_09", "moon_rock_02", "moon_rock_03", "moon_rock_04", "moon_rock_06"]
COUNT = 215
rng = np.random.default_rng(7)


def stone_material(old, name):
    """Olivine and peridotite: nearly black, a little green or rusty. Some faces are wet. Low stones are hot."""
    images = {k: next((x.image for x in old.node_tree.nodes if x.type == "TEX_IMAGE" and k in x.image.filepath.lower()),
                      None) for k in ("diff", "nor", "rough", "arm")}
    m, n = material("stone_" + name)

    def tex(kind):
        t = n("TexImage", a_image=images[kind])
        return t
    grey = n("RGBToBW", tex("diff"))
    level = {"moon": 1.6}.get(name[:4], 1.0)
    base = n.ramp(n.math("POWER", n.math("MULTIPLY", grey, level), 1.1), (0, .008), (.25, (.045, .046, .043)),
                  (.7, (.16, .158, .145)))
    each = n("ObjectInfo").outputs["Random"]
    tint = n.ramp(each, (0, (.75, .85, .78)), (.35, (1, 1, 1)), (.65, (1.0, .86, .74)), (1, (.6, .62, .66)))
    base = n.mix(1, base, tint, "MULTIPLY")
    where = n("NewGeometry").outputs["Position"]
    patch = n("TexNoise", where, Scale=11., Detail=6., Roughness=.62)
    wet = n.ramp(patch, (.50, 0.), (.60, 1.))
    # Pale dust and lime left by years of water
    lime = n.ramp(n("TexNoise", where, Scale=34., Detail=9., Roughness=.7), (.55, 0.), (.80, .35))
    base = n.mix(lime, base, (.23, .22, .20))
    base = n.mix(wet, base, n.mix(1, base, (.45, .45, .45), "MULTIPLY"))
    rough = n("MixRGB", wet, (.72,) * 3 + (1,), (.16,) * 3 + (1,))
    grain = n("Bump", .35, .002, Height=n("TexNoise", where, Scale=420., Detail=5.))
    normal = grain
    if images["nor"]:
        images["nor"].colorspace_settings.name = "Non-Color"
        normal = n("NormalMap", 1.3, tex("nor"))
        n.tree.links.new(normal.outputs[0], grain.inputs["Normal"])
        normal = grain
    z = n("SeparateXYZ", where).outputs["Z"]
    hot = n("MapRange", z, RIM + .0, RIM - .15, 0., 1., a_interpolation_type="SMOOTHSTEP")
    spots = n.ramp(n("TexNoise", where, Scale=16., Detail=4.), (.35, .15), (.7, 1.))
    heat = n.math("MULTIPLY", hot, n.math("MULTIPLY", spots, 7.0))
    b = n("BsdfPrincipled", Base_Color=base, Roughness=rough, Normal=normal, Specular_IOR_Level=.5,
          Emission_Color=(1., .16, .018, 1), Emission_Strength=heat)
    n("OutputMaterial", b)
    return m


def stone_models():
    models = []
    for name in STONES:
        o = load(name)[0]
        me = o.data
        p = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3)
        p -= (p.max(0) + p.min(0)) / 2
        size = p.max(0) - p.min(0)
        # Not too long, about 1 m across
        p *= np.power(size.max() / size, .45) / size.max()
        me.vertices.foreach_set("co", p.ravel())
        me.update()
        old = me.materials[0]
        me.materials.clear()
        me.materials.append(stone_material(old, name))
        me.shade_smooth()
        models.append(me)
    print("stones ready", flush=True)
    return models


def drop(models):
    """Let the stones fall. Returns model number and matrix of each."""
    path = os.path.join(here, "cache", "pile.npy")
    if os.path.exists(path):
        return np.load(path)
    s = bpy.context.scene
    bpy.ops.rigidbody.world_add()
    s.rigidbody_world.collection = bpy.data.collections.new("bodies")
    s.rigidbody_world.point_cache.frame_end = 260
    s.rigidbody_world.substeps_per_frame = 4
    bodies = s.rigidbody_world.collection
    dull = plain("dull", (.1, .1, .1))
    t = .05
    walls = [box("w", -W - t, W + t, -D - t, D + t, RIM - DEEP - t, RIM - DEEP, dull, 0)]
    i = .022  # the real stones are a little larger than their hulls
    for x0, x1, y0, y1 in ((-W - t, -W + i, -D, D), (W - i, W + t, -D, D), (-W, W, -D - t, -D + i), (-W, W, D - i, D + t)):
        walls.append(box("w", x0, x1, y0, y1, RIM - DEEP, RIM + .015, dull, 0))
    for o in walls:
        bodies.objects.link(o)
        o.rigid_body.type, o.rigid_body.collision_shape, o.rigid_body.friction = "PASSIVE", "BOX", .9
    # Physics uses light copies: the convex hull of about 60 points
    light = []
    for me in models:
        p = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", p)
        b = bmesh.new()
        for v in p.reshape(-1, 3)[::max(1, len(me.vertices) // 60)]:
            b.verts.new(v)
        hull = bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=[g for g in hull["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        light.append(bpy.data.meshes.new("hull"))
        b.to_mesh(light[-1])
        b.free()
    stones = []
    for i in range(COUNT):
        k = int(rng.integers(len(models)))
        size = rng.uniform(.07, .11) if i < COUNT * .5 else rng.uniform(.085, .14)
        spread = .75 if i < COUNT * .5 else .30
        at = Vector((rng.uniform(-W, W) * spread, rng.uniform(-D, D) * spread, RIM + .10 + i * .035))
        m = Matrix.LocRotScale(at, Euler(rng.uniform(0, 6.28, 3)), Vector((size,) * 3))
        o = add("s", light[k], m)
        bodies.objects.link(o)
        o.rigid_body.collision_shape, o.rigid_body.friction, o.rigid_body.mass = "CONVEX_HULL", 1.6, 1.5
        o.rigid_body.collision_margin, o.rigid_body.angular_damping = .0005, .75
        stones.append((k, o))
    began = time.time()
    for f in range(1, 261):
        s.frame_set(f)
        if f % 50 == 0:
            print("frame", f, round(time.time() - began, 1), flush=True)
    deps = bpy.context.evaluated_depsgraph_get()
    pile = np.array([[k, *np.array(o.evaluated_get(deps).matrix_world).ravel()] for k, o in stones])
    pile = pile[pile[:, 12] > RIM - DEEP - .1]
    for _, o in stones:
        bpy.data.objects.remove(o)
    for o in walls:
        bpy.data.objects.remove(o)
    bpy.ops.rigidbody.world_remove()
    s.frame_set(1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.save(path, pile)
    print("stones in the pile", len(pile), "top", pile[:, 12].max())
    return pile


def steam():
    """Wisps that rise and curl. Densest just above the stones."""
    m, n = material("steam")
    at = n("NewGeometry").outputs["Position"]
    x = n("SeparateXYZ", at)
    h = n("MapRange", x.outputs["Z"], RIM + .05, RIM + 1.1, 0., 1.)
    warp = n("TexNoise", n("Mapping", at, Scale=(1, 1, .55), Location=(3, 1, 0)), Scale=3.2, Detail=3.)
    push = n("VectorMath", n("VectorMath", warp.outputs["Color"], (.5, .5, .5), a_operation="SUBTRACT"), (.55, .55, .3),
             a_operation="MULTIPLY")
    bent = n("VectorMath", at, push, a_operation="ADD")
    wisp = n("TexNoise", n("Mapping", bent, Scale=(1, 1, .33)), Scale=7.5, Detail=7., Roughness=.56, Distortion=.6)
    body = n.ramp(wisp, (.50, 0.), (.72, 1.))
    # A column that widens as it rises
    r = n.math("SQRT", n.math("ADD", n.math("POWER", n.math("ADD", x.outputs["X"], .03), 2.), n.math("POWER", x.outputs["Y"], 2.)))
    edge = n("MapRange", n.math("SUBTRACT", r, n.math("MULTIPLY", h, .16)), .10, .34, 1., 0., a_interpolation_type="SMOOTHSTEP")
    fade = n.ramp(h, (0, 0.), (.07, 1.), (.45, .5), (1, 0.))
    density = n.math("MULTIPLY", n.math("MULTIPLY", body, edge), n.math("MULTIPLY", fade, 9.))
    n("OutputMaterial", Volume=n("VolumePrincipled", Color=(.97, .97, .98, 1), Density=density, Anisotropy=.35))
    box("steam", -.55, .55, -.45, .45, RIM + .02, RIM + 1.15, m, 0)


def steel(name, colour=(.018, .018, .02), rough=.42):
    m, n = material(name)
    at = n("NewGeometry").outputs["Position"]
    worn = n("TexNoise", at, Scale=18., Detail=8., Roughness=.65)
    r = n("MapRange", worn, .3, .7, rough - .1, rough + .18)
    c = n.mix(n.ramp(worn, (.55, 0.), (.75, .5)), colour, (.05, .035, .028))
    b = n("BsdfPrincipled", Base_Color=c, Roughness=r, Metallic=.6,
          Normal=n("Bump", .12, .001, Height=n("TexNoise", at, Scale=600., Detail=3.)))
    n("OutputMaterial", b)
    return m


def wood(name, colour_low, colour_high, along="X", board=.095, rough=.55):
    """Sauna boards: procedural spruce or aspen with grain, knots and a groove between boards."""
    m, n = material(name)
    at = n("NewGeometry").outputs["Position"]
    p = n("SeparateXYZ", at)
    across = p.outputs["Z"] if along == "X" else p.outputs["X"]
    number = n.math("FLOOR", n.math("DIVIDE", across, board))
    each = n("TexWhiteNoise", W=number, a_noise_dimensions="1D")
    move = n("CombineXYZ", n.math("MULTIPLY", each.outputs["Value"], 40.), n.math("MULTIPLY", number, 3.7), n.math("MULTIPLY", number, 7.1))
    local = n("VectorMath", at, move, a_operation="ADD")
    stretch = (.9, 9, 9) if along == "X" else (9, 9, .9)
    bend = n("TexNoise", n("Mapping", local, Scale=tuple(v * .35 for v in stretch)), Scale=1., Detail=3.)
    rings = n("TexNoise", n("Mapping", local, Scale=stretch), Scale=2.2, Detail=8., Roughness=.6, Distortion=.7)
    fine = n("TexNoise", n("Mapping", local, Scale=tuple(v * (3 if v < 1 else 22) for v in stretch)), Scale=1., Detail=4.)
    wave = n.math("ABSOLUTE", n.math("SINE", n.math("MULTIPLY", n.math("ADD", rings, bend), 28.)))
    grain = n.math("ADD", n.math("MULTIPLY", wave, .5), n.math("MULTIPLY", fine, .5))
    c = n.mix(grain, colour_low, colour_high)
    c = n.mix(1, c, n.ramp(each.outputs["Value"], (0, .72), (1, 1.12)), "MULTIPLY")
    knots = n("TexVoronoi", n("Mapping", local, Scale=(2.6, 7, 7) if along == "X" else (7, 7, 2.6)), Scale=1.)
    c = n.mix(n.ramp(knots.outputs["Distance"], (.05, .85), (.12, 0.)), c, tuple(v * .22 for v in colour_low))
    side = n.math("PINGPONG", n.math("FLOORED_MODULO", across, board), board / 2)
    groove = n("MapRange", side, 0., .005, 0., 1.)
    c = n.mix(n("MapRange", side, 0., .003, 1., 0.), c, (.004, .003, .002))
    b1 = n("Bump", .25, .001, Height=grain)
    b2 = n("Bump", 1., .006, Height=groove, Normal=b1)
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=rough, Normal=b2))
    return m


def fire_material():
    m, n = material("fire")
    p = n("TexCoord").outputs["Object"]
    x = n("SeparateXYZ", p)
    warp = n("TexNoise", n("Mapping", p, Scale=(1, 1, .5)), Scale=9., Detail=4.)
    side = n.math("ADD", x.outputs["X"], n.math("MULTIPLY", n.math("SUBTRACT", warp, .5), .22))
    tongue = n("TexNoise", n("CombineXYZ", n.math("MULTIPLY", side, 9.), 0., n.math("MULTIPLY", x.outputs["Z"], 3.6)), Scale=1., Detail=5., Roughness=.5)
    high = n("MapRange", x.outputs["Z"], -.10, .13, .95, .12)
    level = n.math("SUBTRACT", n.math("ADD", tongue, high), .78, clamp=True)
    c = n.ramp(level, (0, (.0, .0, .0)), (.08, (.35, .03, .002)), (.25, (1, .20, .02)), (.55, (1, .50, .12)))
    n("OutputMaterial", n("Emission", c, n("MapRange", level, 0., .6, .0, 6.)))
    return m


def stove(models):
    black = steel("steel")
    t = .006
    low = RIM - DEEP
    for i, (x0, x1, y0, y1) in enumerate(((-W - t, -W, -D - t, D + t), (W, W + t, -D - t, D + t), (-W, W, D, D + t))):
        box("side%d" % i, x0, x1, y0, y1, .10, RIM + .012, black, .002)
    box("front_top", -W, W, -D - t, -D, low - .02, RIM + .012, black, .002)
    # A folded rim
    for x0, x1, y0, y1 in ((-W - .022, -W + .002, -D - .022, D + .022), (W - .002, W + .022, -D - .022, D + .022),
                           (-W, W, -D - .022, -D + .002), (-W, W, D - .002, D + .022)):
        box("rim", x0, x1, y0, y1, RIM + .004, RIM + .018, black, .004)
    # Door with a glass, and the fire behind it
    dx, dz0, dz1 = .165, .20, .47
    for x0, x1, z0, z1 in ((-W, -dx, .10, low), (dx, W, .10, low), (-dx, dx, .10, dz0), (-dx, dx, dz1, low)):
        box("front", x0, x1, -D - t, -D, z0, z1, black, .002)
    for x0, x1, z0, z1 in ((-dx - .02, -dx + .018, dz0 - .02, dz1 + .02), (dx - .018, dx + .02, dz0 - .02, dz1 + .02),
                           (-dx, dx, dz0 - .02, dz0 + .018), (-dx, dx, dz1 - .018, dz1 + .02)):
        box("door", x0, x1, -D - .026, -D - .004, z0, z1, black, .004)
    box("handle", dx + .002, dx + .014, -D - .062, -D - .026, .30, .38, steel("handle", (.3, .3, .3), .3), .005)
    glass, n = material("door_glass")
    soot = n.ramp(n("TexNoise", n("NewGeometry").outputs["Position"], Scale=9., Detail=5.), (.45, 0.), (.8, .55))
    n("OutputMaterial", n("MixShader", n("Fresnel", 1.45), n("BsdfTransparent", n.mix(soot, (.95, .9, .85), (.25, .16, .1))),
                          n("BsdfGlossy", Roughness=.03)))
    box("glass", -dx, dx, -D - .014, -D - .010, dz0, dz1, glass, 0)
    for x in (-.17, .17):
        for y in (-.15, .15):
            box("leg", x - .02, x + .02, y - .02, y + .02, 0, .11, black, .003)
    brick = plain("inside", (.05, .035, .028), .95)
    box("ash", -W, W, -D, D, .10, .19, brick, 0)
    fire = fire_material()
    for i, y in enumerate((-.10, -.02, .07)):
        o = add("fire", mesh("fire", [(-.17, 0, -.12), (.17, 0, -.12), (.17, 0, .15), (-.17, 0, .15)], [(0, 1, 2, 3)], [fire]),
                Matrix.Translation((.02 * i, y, .335)))
        # Each card its own flames
        o.data.transform(Matrix.Translation((i * 1.7, 0, 0)))
        o.location.x -= i * 1.7
    log, n = material("log")
    where = n("NewGeometry").outputs["Position"]
    crack = n("TexNoise", where, Scale=38., Detail=6., Roughness=.6)
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=(.012, .010, .009, 1), Roughness=.9, Emission_Color=(1, .17, .02, 1),
                          Emission_Strength=n("MapRange", crack, .52, .72, 0., 7.)))
    for x0, y, z, turn in ((-.05, -.06, .215, .25), (.05, .03, .215, -.2), (0, -.02, .27, .9)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=.034, depth=.27, location=(x0, y, z), rotation=(0, 1.57, turn))
        bpy.context.object.data.materials.append(log)
    lamp("door_light", "AREA", (0, -D + .03, .33), 9, (1, .38, .09), (0, -2, .1), .22)
    # The glow under the stones
    lamp("glow", "AREA", (0, 0, low + .005), 45, (1, .24, .035), (0, 0, 2), .42)
    box("floor_of_fire", -W, W, -D, D, low - .012, low, glowing("coals", (1, .2, .025), 3.5), 0)
    for k, *m in drop(models):
        add("stone", models[int(k)], Matrix(np.array(m).reshape(4, 4).tolist()))


def ladle(at, turn):
    """Copper bowl and a long wooden handle."""
    copper = plain("copper", (.72, .30, .16), .28, 1.)
    a, b = np.linspace(0, math.pi / 2 * .98, 14), np.linspace(0, 2 * math.pi, 49)[:-1]
    p = [(.062 * math.sin(i) * math.cos(j), .062 * math.sin(i) * math.sin(j), -.045 * math.cos(i)) for i in a for j in b]
    f = [(i * 48 + j, i * 48 + (j + 1) % 48, (i + 1) * 48 + (j + 1) % 48, (i + 1) * 48 + j) for i in range(13) for j in range(48)]
    m = Matrix.Translation(at) @ Euler(turn).to_matrix().to_4x4()
    o = add("bowl", mesh("bowl", p, f, [copper], True), m)
    o.modifiers.new("thick", "SOLIDIFY").thickness = .0018
    stick = wood("stick", (.16, .075, .03), (.42, .23, .11), "X", 9.)
    o = box("stick", .055, .46, -.009, .009, -.010, .006, stick, .006)
    o.matrix_world = m @ Matrix.Rotation(-.20, 4, "Y") @ o.matrix_world


def room():
    wall = wood("wall", (.085, .036, .014), (.27, .135, .058))
    box("back", -3, 3, .95, 1.0, 0, 2.6, wall, 0)
    box("left", -1.75, -1.7, -3, 1, 0, 2.6, wall, 0)
    stone_wall, n = material("floor")
    at = n("NewGeometry").outputs["Position"]
    tile = n("TexBrick", at, (.050, .046, .042, 1), (.075, .068, .060, 1), (.012, .011, .010, 1), a_offset=0., Scale=1.,
             Mortar_Size=.006, Brick_Width=.30, Row_Height=.30)
    dirt = n("TexNoise", at, Scale=7., Detail=8., Roughness=.65)
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=n.mix(.7, tile, dirt, "OVERLAY"), Roughness=n("MapRange", dirt, .3, .7, .22, .6),
                          Normal=n("Bump", .6, .003, Height=n.math("SUBTRACT", n.math("MULTIPLY", dirt, .3), tile.outputs[1]))))
    box("floor", -3, 3, -4, 1, -.05, 0, stone_wall, 0)
    # Benches on the right
    seat = wood("seat", (.17, .085, .036), (.44, .26, .125), "X", 4.)
    for z, y0, y1 in ((.50, .02, .42), (.98, .46, .92)):
        for i in range(4):
            w = (y1 - y0) / 4
            box("seat", .78, 3., y0 + i * w + .006, y0 + (i + 1) * w - .006, z - .03, z, seat, .006)
        for x in (.86, 1.9):
            box("leg", x, x + .05, y0 + .04, y0 + .09, 0, z - .03, seat, .004)
        box("front", .80, 3., y0 + .01, y0 + .035, z - .12, z - .03, seat, .004)


def main():
    shot, preset = arguments(["stones", "stove"])
    start()
    models = stone_models()
    stove(models)
    room()
    steam()
    Nodes(bpy.context.scene.world.node_tree)  # black
    warm = (1, .60, .28)
    if shot == "stones":
        lamp("key", "AREA", (-1.15, .55, 1.75), 26, warm, (0, 0, .85), .35)
        lamp("back", "AREA", (.75, .80, 1.55), 15, (1, .55, .25), (0, 0, .95), .30)
        lamp("fill", "AREA", (.6, -1.6, 1.9), 5, (.55, .68, 1.), (0, 0, .8), .9)
        lamp("wall", "SPOT", (-.9, .65, 2.1), 14, warm, (-.75, .95, 1.1), .06, spot_size=1.6, spot_blend=1.)
        camera((.16, -1.02, 1.16), (.0, .03, .885), 47, (0., -.10, .87), 5.)
        render(__file__, shot, preset, .55)
    else:
        bucket = load("wooden_bucket_01")
        for o in bucket:
            link(o)
            o.location.x, o.location.y = o.location.x + 1.12, o.location.y + .22
            o.location.z += .50
        water = plain("water", (.01, .012, .012), .02)
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=.145, fill_type="NGON", location=(1.12, .22, .77))
        bpy.context.object.data.materials.append(water)
        ladle((1.50, .13, .547), (0, 0, .25))
        lamp("key", "AREA", (-1.25, .30, 2.25), 34, warm, (-.1, .1, .7), .25)
        lamp("back", "AREA", (.75, .45, 2.2), 12, warm, (.5, .3, .8), .20)
        lamp("corner", "POINT", (2.0, .70, .62), 5, (1, .50, .2), size=.05)
        lamp("fill", "AREA", (1.4, -2.6, 2.1), 20, (.50, .65, 1.), (.4, 0, .5), 1.1)
        camera((.62, -2.75, 1.16), (.42, .1, .73), 36, (0., -.23, .7), 3.2)
        render(__file__, shot, preset, .55)


main()
