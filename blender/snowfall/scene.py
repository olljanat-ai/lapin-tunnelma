"""Snowy forest in the blue light of the polar night. Renders only the still landscape; snow falls in snowfall_real.c.

./tools/win/blender.ps1 blender/snowfall/trees.py N1 (and N2)          first, once
./tools/win/blender.ps1 blender/snowfall/scene.py --preset still       picture and depth map to cache/still/
./tools/win/blender.ps1 blender/snowfall/prepare.py --preset still     sky and haze, for the C program

The sky is left transparent. The depth map has no smoothing: one exact distance for each pixel.
Units are metres. The camera stands at x = 0, y = 0 and looks along +y.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
shared = os.path.abspath(os.path.join(here, "..", "shared", "assets"))
# Width, height, samples, size of the depth map. 'still' is averaged down to 1280x720 by the C program, as the final
# picture is to 1920x1080: needles rendered straight at 1280 look like black dots.
PRESETS = {"still": (2560, 1440, 48, 1), "tv4k": (3840, 2160, 160, 1)}
EYE = 1.75
FOCAL, HORIZON = .62, .64  # focal length as part of the width, row of the horizon as part of the height
rng = np.random.default_rng(20261225)

# name, x, y, height (1 = 22.5 m), width, turn. These frame the picture.
NEAR = [("N1", -10.3, 13.6, .62, 1.05, .6), ("N2", 11.6, 14.6, .66, 1.05, 2.1), ("N2", -10.6, 21.5, .50, 1.0, 4.4),
        ("N1", 11.0, 22.5, .47, 1.05, 3.3), ("T5", -15.0, 25.0, .60, 1.1, 1.0), ("T1", 16.8, 24.0, .62, 1.1, 5.1),
        ("T4", -11.4, 31.0, .52, 1.1, 2.6), ("T2", 12.4, 32.5, .56, 1.1, .3),
        ("Y1", -6.3, 17.6, .42, 1.1, .9), ("Y2", 7.0, 18.4, .40, 1.15, 2.2), ("Y2", -7.6, 26.0, .55, 1.1, 3.9),
        ("Y1", 8.2, 28.5, .50, 1.1, 5.0),
        ("Y2", -3.7, 9.4, .17, 1.3, 5.2), ("Y1", 5.3, 11.2, .16, 1.3, 1.4), ("Y2", 4.7, 11.9, .11, 1.4, 3.0)]
MOUNDS = [(-2.6, 11.8, .42, .9), (3.4, 14.4, .50, 1.1), (4.4, 13.6, .28, .6), (-3.6, 20.0, .6, 1.3), (2.2, 27.0, .7, 1.6),
          (-1.0, 7.2, .16, .5)]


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


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ground(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    z = 1.7 * (noise(x / 13, y / 9, 3, 2) - .5) + .75 * (noise(x / 4.2 + y / 14, y / 2.6, 5, 2) - .5)
    z = z + .13 * (noise(x / 1.1 + y / 5, y / .8, 7, 2) - .5)
    z = z + .9 * step(5, 22, np.abs(x - .8)) + .016 * np.maximum(y - 30, 0)
    for mx, my, high, wide in MOUNDS:
        z = z + high * np.exp(-(((x - mx) / wide) ** 2 + ((y - my) / (wide * .8)) ** 2) ** 1.3)
    for name, tx, ty, *_ in NEAR:
        d = np.hypot(x - tx, y - ty)
        size = 1.0 if name[0] != "Y" else .4
        z = z - .42 * size * np.exp(-(d / (.95 * size)) ** 2) + .16 * size * np.exp(-((d - 2.3 * size) / (.8 * size)) ** 2)
    return z


def add(name, data, matrix=None):
    o = bpy.data.objects.new(name, data)
    if matrix is not None:
        o.matrix_world = matrix
    bpy.context.scene.collection.objects.link(o)
    return o


def grid(name, x0, x1, y0, y1, cell, material):
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    points = np.stack([x, y, ground(x, y)], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange(nx * ny).reshape(ny, nx)
    quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(points))
    me.vertices.foreach_set("co", points.ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", quads.ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    me.materials.append(material)
    return add(name, me)


def snow_material():
    m = bpy.data.materials.new("snow_ground")
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    nodes.clear()
    place = nodes.new("ShaderNodeNewGeometry").outputs["Position"]

    def scaled(v):
        n = nodes.new("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        link(place, n.inputs[0])
        n.inputs[1].default_value = v
        return n.outputs[0]

    def image(path, size):
        n = nodes.new("ShaderNodeTexImage")
        link(scaled((1 / size,) * 3), n.inputs[0])
        n.image = bpy.data.images.load(os.path.join(shared, path), check_existing=True)
        n.image.colorspace_settings.name = "Non-Color"
        return n.outputs[0]

    def bump(height, distance, before=None):
        n = nodes.new("ShaderNodeBump")
        n.inputs["Distance"].default_value = distance
        link(height, n.inputs["Height"])
        if before:
            link(before, n.inputs["Normal"])
        return n.outputs[0]

    soft = nodes.new("ShaderNodeTexNoise")
    soft.inputs["Scale"].default_value, soft.inputs["Detail"].default_value = 1.0, 4.0
    link(scaled((1.1, 1.9, 1)), soft.inputs["Vector"])
    normal = bump(soft.outputs[0], .10)
    normal = bump(image("snow_02/textures/snow_02_disp_4k.png", 2.3), .035, normal)
    normal = bump(image("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9), .010, normal)
    s = nodes.new("ShaderNodeBsdfPrincipled")
    s.inputs["Base Color"].default_value = (.84, .86, .89, 1)
    s.inputs["Roughness"].default_value = .75
    s.inputs["Specular IOR Level"].default_value = .15
    s.inputs["Subsurface Weight"].default_value = .25
    s.inputs["Subsurface Radius"].default_value = (.5, .8, 1.0)
    s.inputs["Subsurface Scale"].default_value = .03
    link(normal, s.inputs["Normal"])
    link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def forest():
    models = {}
    for name in ("N1", "N2", "T1", "T2", "T4", "T5", "Y1", "Y2"):
        with bpy.data.libraries.load(os.path.join(shared, "spruces", name + ".blend"), link=False) as (src, dst):
            dst.objects = src.objects
        models[name] = [o.data for o in dst.objects]
    for image in bpy.data.images:  # the trees of the aurora scene point to that scene's textures
        path = os.path.join(shared, "spruce_tall", "textures", os.path.basename(image.filepath.replace("\\", "/")))
        if "spruce_tall" in image.filepath and os.path.exists(path):
            image.filepath = path

    def plant(name, x, y, high, wide, turn, lean, sink):
        m = Matrix.Translation((x, y, float(ground(x, y)) - sink)) @ Matrix.Rotation(lean[0], 4, "X") @ \
            Matrix.Rotation(lean[1], 4, "Y") @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((wide * high, wide * high, high, 1))
        for me in models[name]:
            add(name, me, m)

    for name, x, y, high, wide, turn in NEAR:
        plant(name, x, y, high, wide, turn, rng.normal(0, .02, 2), .35 if name[0] != "Y" else .3)
    count = 0
    for front, back, cell in ((24, 60, 3.4), (60, 120, 4.2), (120, 230, 6.5)):
        for gx in np.arange(-210, 210, cell):
            for gy in np.arange(front, back, cell):
                x, y = gx + rng.uniform(-.5, .5) * cell, gy + rng.uniform(-.5, .5) * cell
                if abs(x) > .85 * y + 8 or min(math.hypot(x - n[1], y - n[2]) for n in NEAR) < 3.2:
                    continue
                # The clearing is open in the middle and closes about 50 m away, with an uneven edge.
                edge = float(noise(x / 9, y / 9, 41, 2)) - .5
                away = math.hypot((x - .8) / 10.5, (y - 20) / 33) + .55 * edge
                if away < 1 or rng.random() > step(.30, .52, float(noise(x / 12, y / 12, 43, 2))) * .8 + .18:
                    continue
                tall = float(noise(x / 26, y / 26, 51, 2))
                if rng.random() < (.42 if away < 1.25 else .16):
                    name, high, sink = rng.choice(["Y1", "Y2"]), rng.uniform(.45, 1.0), rng.uniform(.2, 1.0)
                else:
                    name = rng.choice(["N1", "N2", "T1", "T2", "T4", "T5"])
                    high, sink = float(np.clip(.26 + .52 * tall + rng.normal(0, .08), .25, .72)), rng.uniform(.2, .8)
                lean = rng.normal(0, .025, 2) if rng.random() > .08 else rng.normal(0, .11, 2)
                plant(name, x, y, high, rng.uniform(.95, 1.25), rng.uniform(0, 6.283), lean, sink)
                count += 1
    print("trees in the forest", count)


def lumps(material):
    """Small pieces of snow that have fallen from the branches."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
    ball = bpy.context.object
    me = ball.data
    bpy.data.objects.remove(ball)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co *= (.62 + .75 * noise(co[:, 0] * 1.4 + co[:, 2], co[:, 1] * 1.4 - co[:, 2], 71, 3))[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.materials.append(material)
    me.shade_smooth()
    for name, tx, ty, high, *_ in NEAR[:8]:
        for _ in range(16):
            a, r, size = rng.uniform(0, 6.283), rng.uniform(1.8, 4.2), .025 + .10 * rng.random() ** 2.5
            x, y = tx + r * math.cos(a), ty + r * math.sin(a)
            add("lump", me, Matrix.Translation((x, y, float(ground(x, y)) + size * .1)) @ Matrix.Rotation(a * 3, 4, "Z") @
                Matrix.Diagonal((size, size * rng.uniform(.7, 1.2), size * .65, 1)))


def light():
    """Only the sky: blue from above, a little brighter overhead, and a faint pink low behind the forest."""
    world = bpy.data.worlds.new("kaamos")
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    nodes.clear()
    way = nodes.new("ShaderNodeSeparateXYZ")
    link(nodes.new("ShaderNodeTexCoord").outputs["Generated"], way.inputs[0])

    def smooth(value, a, b):
        n = nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        link(value, n.inputs[0])
        return n.outputs[0]

    def mix(amount, a, b):
        n = nodes.new("ShaderNodeMixRGB")
        link(amount, n.inputs[0])
        for socket, v in ((n.inputs[1], a), (n.inputs[2], b)):
            if isinstance(v, tuple):
                socket.default_value = (*v, 1)
            else:
                link(v, socket)
        return n.outputs[0]

    pink = mix(smooth(way.outputs["Y"], -.1, .9), (.30, .42, .74), (.82, .54, .78))
    colour = mix(smooth(way.outputs["Z"], .02, .40), pink, (.34, .52, 1.0))
    colour = mix(smooth(way.outputs["Z"], .35, 1.0), colour, (.52, .74, 1.28))
    back = nodes.new("ShaderNodeBackground")
    link(colour, back.inputs[0])
    link(back.outputs[0], nodes.new("ShaderNodeOutputWorld").inputs[0])
    # The brighter side of the sky, as one very wide light: it shapes the drifts and leaves no shadow edges.
    side = bpy.data.lights.new("bright_sky", "SUN")
    side.energy, side.angle, side.color = 1.5, math.radians(75), (.46, .60, 1.0)
    a, e = math.radians(-62), math.radians(24)
    add("bright_sky", side, Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
                                   ).to_track_quat("Z", "Y").to_matrix().to_4x4())
    back.inputs[1].default_value = .62
    world.mist_settings.start, world.mist_settings.depth, world.mist_settings.falloff = 0, 400, "LINEAR"
    bpy.context.scene.world = world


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
    else:
        clean = tree.nodes.new("CompositorNodeDenoise")
        for a, b in (("Image", "Image"), ("Denoising Albedo", "Albedo"), ("Denoising Normal", "Normal")):
            tree.links.new(source.outputs[a], clean.inputs[b])
        save(clean.outputs[0], "light", "RGBA")
        save(source.outputs["Alpha"], "alpha", "FLOAT")
        save(source.outputs["Mist"], "mist", "FLOAT")
    return tree


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    preset = option("--preset", "still")
    width, height, samples, larger = PRESETS[preset]
    folder = os.path.join(here, "cache", "final" if preset == "tv4k" else preset)
    os.makedirs(folder, exist_ok=True)
    begin = time.time()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene, layer = bpy.context.scene, bpy.context.scene.view_layers[0]
    white = snow_material()
    grid("near", -19, 19, 1.2, 21, .045, white)
    grid("far", -230, 230, 20.95, 260, .45, white)
    forest()
    lumps(white)
    light()
    c = add("camera", bpy.data.cameras.new("camera"))
    c.data.sensor_width, c.data.lens = 36, 36 * FOCAL
    c.data.clip_start, c.data.clip_end = .3, 2000
    c.location = (0, 0, float(ground(0, 0)) + EYE)
    c.rotation_euler = (math.pi / 2, 0, 0)
    c.data.shift_y = (HORIZON - .5) * height / width
    scene.camera = c

    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.samples, k.seed = "GPU", int(option("--samples", samples)), 7
    k.use_adaptive_sampling = k.use_denoising = False
    k.max_bounces, k.diffuse_bounces, k.transparent_max_bounces = 6, 4, 32
    k.sample_clamp_indirect = 4
    k.tile_size = 2048
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    layer.use_pass_mist = layer.use_pass_z = True
    k_layer = layer.cycles
    k_layer.denoising_store_passes = True
    layer.pass_alpha_threshold = .5
    picture, depth = output(folder, False), output(folder, True)
    print(f"scene built in {time.time() - begin:.0f} s")
    for tree, w, h in ((picture, width, height), (depth, width * larger, height * larger)):
        scene.compositing_node_group = tree
        scene.render.resolution_x, scene.render.resolution_y = w, h
        if tree == depth:
            k.samples, k.filter_width = 1, .01
        start = time.time()
        bpy.ops.render.render(write_still=False)
        print(f"{tree.name}: {time.time() - start:.0f} s")


main()
