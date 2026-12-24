"""Top of a fell in moonlight, with tykky spruces. Renders only the still landscape; compose.py adds the sky and the haze.

./tools/win/blender.ps1 blender/stars/trees.py build                 first, once
./tools/win/blender.ps1 blender/stars/scene.py --preset still        picture and depth map to cache/still/
./tools/win/blender.ps1 blender/stars/compose.py --number NN         the finished still

Moonlight and the light of the sky are saved separately. Units are metres. The camera stands at x = 0, y = 0 and looks
along +y, which is south.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from sky import FOCAL, HORIZON, ss  # noqa: E402

shared = os.path.abspath(os.path.join(here, "..", "shared", "assets"))
PRESETS = {"still": (2560, 1440, 48), "tv4k": (3840, 2160, 160)}
EYE = 1.75
GROUPS = ("moon", "sky")
KINDS = ("K1", "K2", "K3", "K4", "K5", "K6")
rng = np.random.default_rng(20270115)
# name, x, y, height in metres, width, turn. These frame the picture.
NEAR = [("K1", -7.6, 10.6, 6.4, 1.15, .5), ("K6", -11.0, 13.4, 7.2, 1.2, 2.2), ("K5", -7.6, 17.5, 4.0, 1.3, 4.0),
        ("K3", -15.5, 20.5, 6.6, 1.2, 1.2), ("K4", -12.6, 27.0, 4.6, 1.3, 5.2),
        ("K2", 9.4, 13.2, 6.3, 1.2, 2.5), ("K5", 14.2, 16.6, 7.4, 1.15, 1.9), ("K3", 11.6, 22.5, 3.4, 1.4, .8),
        ("K1", 20.0, 25.5, 6.0, 1.2, 3.4), ("K6", 14.6, 31.0, 4.8, 1.3, 4.4),
        ("K5", -5.1, 12.6, 1.4, 1.8, 1.0), ("K6", 7.0, 11.6, 1.1, 1.9, 2.9)]
# Fells far away: bearing in degrees from south (west is +), distance, height over the valley, width across, depth. Metres.
FELLS = [(-41, 9500, 390, 2300, 1900), (-25, 15500, 560, 3300, 2600), (-10, 24000, 700, 4300, 3000), (-2, 11500, 235, 2500, 1700),
         (9, 19000, 640, 3000, 2500), (21, 12500, 470, 2500, 2100), (35, 8000, 400, 2100, 1700), (47, 14000, 620, 3200, 2600),
         (15, 31000, 860, 5200, 3000), (-34, 28000, 850, 5000, 3000)]


def hashed(i, j, seed):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(x, y, seed, octaves=3):
    x, y = np.asarray(x, float), np.asarray(y, float)
    total, size, amount = 0, 0, 1.0
    for o in range(octaves):
        i, j = np.floor(x), np.floor(y)
        u, v = x - i, y - j
        u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
        a, b = hashed(i, j, seed + o), hashed(i + 1, j, seed + o)
        c, d = hashed(i, j + 1, seed + o), hashed(i + 1, j + 1, seed + o)
        total = total + amount * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v)
        size, amount = size + amount, amount * .5
        x, y = x * 2.03 + 17.1, y * 2.03 + 5.3
    return total / size


def ground(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = np.hypot(x, y)
    # The top: wide drifts, and low ridges carved by the wind across the view.
    bent = 1.6 * (noise(x / 6, y / 6, 9, 2) - .5)
    z = 1.0 * (noise(x / 15, y / 10, 3, 2) - .5) + .34 * (noise(x / 6 + bent, y / 2.8 + .6 * bent, 5, 2) - .5)
    ridge = 1 - 2 * np.abs(noise(x / 2.6 + bent, y / .9 + 1.3 * bent, 7, 2) - .5)
    z = z + .15 * ridge ** 3 * ss(.40, .66, noise(x / 5, y / 4, 11, 2)) * ss(60, 25, r)
    # The side of the fell, the valley, and the fells far away.
    # The slope is even, so that the hilltop does not hide it: every place farther away is seen a little higher.
    z = z - 160 * (1 - np.exp(-np.maximum(r - 7, 0) / 1350)) * ss(5, 16, r)
    z = z + 9 * (noise(x / 260, y / 260, 21, 3) - .5) * ss(90, 700, r) + 90 * (noise(x / 2100, y / 2100, 23, 4) - .5) * ss(900, 4000, r)
    if np.max(r) > 1500:
        far, plain_x, plain_y = 0, x, y
        # Bent outlines, shoulders and gullies, so that the fells are not even domes.
        x = x + 2400 * (noise(x / 4600, y / 4600, 71, 3) - .5)
        y = y + 2400 * (noise(x / 4600, y / 4600, 77, 3) - .5)
        for bearing, away, high, wide, deep in FELLS:
            a = math.radians(bearing)
            across, along = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a) - away
            uneven = 1 + .55 * (noise(x / 3000, y / 3000, 31, 3) - .5)
            far = np.maximum(far, 1.55 * high * np.exp(-((across / wide) ** 2 + (along / deep) ** 2) * 1.5 * uneven ** 2))
        x, y = plain_x, plain_y
        gully = np.abs(noise(x / 1300, y / 1300, 81, 4) - .5) * 2
        z = z + far * ss(1500, 5000, r) * (.94 + .17 * gully)
    for name, tx, ty, high, *_ in NEAR:
        d, size = np.hypot(x - tx, y - ty), high / 6
        z = z + .30 * size * np.exp(-(d / (1.5 * size)) ** 2)  # snow gathers around the trees
    return z


def add(name, data, matrix=None):
    o = bpy.data.objects.new(name, data)
    if matrix is not None:
        o.matrix_world = matrix
    bpy.context.scene.collection.objects.link(o)
    return o


def relief(path, size, high):
    """Height map as a function of place, in metres, averaged down to 1024 points and repeated every 'size' metres."""
    import OpenImageIO as oiio
    a = oiio.ImageBuf(os.path.join(shared, path)).get_pixels(oiio.FLOAT)[..., 0]
    k = a.shape[0] // 1024
    a = a.reshape(1024, k, 1024, k).mean((1, 3))
    low, top = np.percentile(a, (1, 99))
    a = (np.clip((a - low) / (top - low), -.2, 1.2) - .5) * high

    def at(x, y):
        u, v = np.asarray(x) / size * 1024, np.asarray(y) / size * 1024
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        fu, fv = u - i, v - j
        return ((a[j % 1024, i % 1024] * (1 - fu) + a[j % 1024, (i + 1) % 1024] * fu) * (1 - fv)
                + (a[(j + 1) % 1024, i % 1024] * (1 - fu) + a[(j + 1) % 1024, (i + 1) % 1024] * fu) * fv)
    return at


def far_material(white):
    """Snow with dark forest on the lower slopes, from the attribute 'wood'."""
    m = bpy.data.materials.new("fells")
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    nodes.clear()
    wood = nodes.new("ShaderNodeAttribute")
    wood.attribute_name = "wood"
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value, mix.inputs[2].default_value = (.82, .84, .87, 1), (.17, .20, .25, 1)
    link(wood.outputs["Fac"], mix.inputs[0])
    s = nodes.new("ShaderNodeBsdfDiffuse")
    link(mix.outputs[0], s.inputs["Color"])
    link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def land():
    """One fan of ground from the feet of the camera to the horizon. Its squares grow with the distance."""
    with bpy.data.libraries.load(os.path.join(shared, "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    big = relief("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
    fine = relief("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)
    angles = np.radians(np.linspace(-54, 54, 2300))
    rings = np.r_[np.geomspace(3.6, 30, 1150)[:-1], np.geomspace(30, 450, 380)[:-1], np.geomspace(450, 45000, 780)]
    cut = int(np.searchsorted(rings, 450))
    for name, part in (("near", rings[:cut + 1]), ("far", rings[cut:])):
        a, r = np.meshgrid(angles, part)
        x, y = r * np.sin(a), r * np.cos(a)
        z = ground(x, y)
        if name == "near":
            z = z + (.13 * big(x, y) + .20 * fine(x, y)) * ss(26, 12, r)
        ny, nx = x.shape
        i = np.arange(nx * ny).reshape(ny, nx)
        quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4).astype(np.int32)
        me = bpy.data.meshes.new(name)
        me.vertices.add(nx * ny)
        me.vertices.foreach_set("co", np.stack([x, y, z], -1).astype(np.float32).ravel())
        me.loops.add(quads.size)
        me.loops.foreach_set("vertex_index", np.ascontiguousarray(quads).ravel())
        me.polygons.add(len(quads))
        me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
        me.update(calc_edges=True)
        me.shade_smooth()
        if name == "far":
            line = -10 + 130 * (noise(x / 1100, y / 1100, 61, 4) - .5)  # the tree line
            wood = ss(70, -60, z - line) * (.50 + .45 * ss(.30, .55, noise(x / 700, y / 1900, 63, 4)))
            wood = wood * (.35 + 1.1 * noise(x / 40, y / 200, 65, 3)) * ss(700, 2600, r)
            me.attributes.new("wood", "FLOAT", "POINT").data.foreach_set("value", np.clip(wood, 0, .92).astype(np.float32).ravel())
        me.materials.append(white if name == "near" else far_material(white))
        add(name, me)
    print("ground", len(rings) * len(angles), "points")


def forest():
    models = {}
    for name in KINDS:
        with bpy.data.libraries.load(os.path.join(here, "cache", "trees", name + ".blend"), link=False) as (src, dst):
            dst.objects = src.objects
        models[name] = [o.data for o in dst.objects]

    def plant(name, x, y, high, wide, turn, lean):
        s = high / 22.5
        m = Matrix.Translation((x, y, float(ground(x, y)) - .04 * high)) @ Matrix.Rotation(lean[0], 4, "X") @ \
            Matrix.Rotation(lean[1], 4, "Y") @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((wide * s, wide * s, s, 1))
        for me in models[name]:
            add(name, me, m)

    for name, x, y, high, wide, turn in NEAR:
        plant(name, x, y, high, wide, turn, rng.normal(0, .03, 2))
    count = 0
    for front, back, cell in ((24, 70, 5.0), (70, 220, 7.5), (220, 900, 15), (900, 1900, 24)):
        for gx in np.arange(-1.1 * back, 1.1 * back, cell):
            for gy in np.arange(front, back, cell):
                x, y = gx + rng.uniform(-.5, .5) * cell, gy + rng.uniform(-.5, .5) * cell
                if abs(x) > 1.08 * y + 8 or min(math.hypot(x - n[1], y - n[2]) for n in NEAR) < 3:
                    continue
                if y < 90 and -.46 < x / y < -.30:  # Sirius stands above this line
                    continue
                # Groups with open snow between them, more trees lower down, and an open view in the middle.
                thick = float(noise(x / 34, y / 34, 43, 3)) + .10 * float(ss(60, 500, y)) \
                    - .16 * float(ss(.42, .10, abs(x / y + .02))) * float(ss(160, 40, y))
                if rng.random() > float(ss(.47, .66, thick)):
                    continue
                high = float(np.clip(rng.lognormal(1.0, .5), .8, 6.5))
                name = str(rng.choice(KINDS, p=[.2, .08, .2, .2, .14, .18]))
                plant(name, x, y, high, rng.uniform(1.15, 1.8), rng.uniform(0, 6.283), rng.normal(0, .05, 2))
                count += 1
    print("trees on the slope", count)


def light():
    scene, layer = bpy.context.scene, bpy.context.scene.view_layers[0]
    for g in GROUPS:
        layer.lightgroups.add(name=g)
    moon = bpy.data.lights.new("moon", "SUN")
    moon.energy, moon.angle = 1.0, math.radians(2.5)
    a, e = math.radians(-114), math.radians(24)  # behind the camera, to the left
    add("moon", moon, Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
                             ).to_track_quat("Z", "Y").to_matrix().to_4x4()).lightgroup = "moon"
    world = bpy.data.worlds.new("night")
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (1, 1, 1, 1)
    world.lightgroup = "sky"
    scene.world = world


def output(folder, depth):
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new("depth" if depth else "picture", "CompositorNodeTree")
    source = tree.nodes.new("CompositorNodeRLayers")
    source.scene = scene
    file = tree.nodes.new("CompositorNodeOutputFile")
    file.directory, file.file_name = folder, "depth_" if depth else "picture_"
    file.format.media_type, file.format.file_format = "MULTI_LAYER_IMAGE", "OPEN_EXR_MULTILAYER"
    file.format.color_depth, file.format.exr_codec = "32", "ZIP"

    def save(socket, name, kind):
        file.file_output_items.new(kind, name)
        tree.links.new(socket, file.inputs[name])

    if depth:
        save(source.outputs["Depth"], "depth", "FLOAT")
        return tree
    for g in GROUPS:
        clean = tree.nodes.new("CompositorNodeDenoise")
        for a, b in (("Combined_" + g, "Image"), ("Denoising Albedo", "Albedo"), ("Denoising Normal", "Normal")):
            tree.links.new(source.outputs[a], clean.inputs[b])
        save(clean.outputs[0], g, "RGBA")
    save(source.outputs["Alpha"], "alpha", "FLOAT")
    return tree


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    preset = args[args.index("--preset") + 1] if "--preset" in args else "still"
    width, height, samples = PRESETS[preset]
    folder = os.path.join(here, "cache", "final" if preset == "tv4k" else preset)
    os.makedirs(folder, exist_ok=True)
    begin = time.time()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene, layer = bpy.context.scene, bpy.context.scene.view_layers[0]
    land()
    forest()
    light()
    c = add("camera", bpy.data.cameras.new("camera"))
    c.data.sensor_width, c.data.lens = 36, 36 * FOCAL
    c.data.clip_start, c.data.clip_end = .3, 60000
    c.location = (0, 0, float(ground(0, 0)) + EYE)
    c.rotation_euler = (math.pi / 2, 0, 0)
    c.data.shift_y = (HORIZON - .5) * height / width
    scene.camera = c
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.samples, k.seed = "GPU", samples, 7
    k.use_adaptive_sampling = k.use_denoising = False
    k.max_bounces, k.diffuse_bounces, k.transparent_max_bounces = 6, 4, 64
    k.sample_clamp_indirect = 4
    k.tile_size = 2048
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    layer.use_pass_z = True
    layer.cycles.denoising_store_passes = True
    layer.pass_alpha_threshold = .5
    scene.render.resolution_x, scene.render.resolution_y = width, height
    print(f"scene built in {time.time() - begin:.0f} s")
    for tree in (output(folder, False), output(folder, True)):
        scene.compositing_node_group = tree
        if tree.name.startswith("depth"):
            k.samples, k.filter_width = 1, .01
        start = time.time()
        bpy.ops.render.render(write_still=False)
        print(f"{tree.name}: {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
