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
NEAR = [("N6", -10.3, 13.6, .62, 1.05, .6), ("N7", 11.6, 14.6, .66, 1.05, 2.1), ("N7", -10.6, 21.5, .50, 1.1, 4.4),
        ("N6", 11.0, 22.5, .47, 1.1, 3.3),("N6", -15.0, 25.0, .60, 1.1, 1.0), ("N5", 16.8, 24.0, .62, 1.1, 5.1),
        ("T4", -11.4, 31.0, .52, 1.1, 2.6), ("T2", 12.4, 32.5, .56, 1.1, .3),
        ("Y1", -6.3, 17.6, .42, 1.1, .9), ("Y2", 7.0, 18.4, .40, 1.15, 2.2), ("Y2", -7.6, 26.0, .55, 1.1, 3.9),
        ("Y1", 8.2, 28.5, .50, 1.1, 5.0),
        ("Y2", -3.7, 9.4, .17, 1.3, 5.2), ("Y1", 5.3, 11.2, .16, 1.3, 1.4), ("Y2", 4.7, 11.9, .11, 1.4, 3.0)]
MOUNDS = [(3.6, 14.4, .42, 1.0), (4.5, 13.7, .22, .55), (-4.4, 19.0, .5, 1.2), (-2.5, 10.4, .16, .7)]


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
    # Wide calm drifts, as in the reference photos. A bend in the noise keeps them from looking alike.
    bent = 2.2 * (noise(x / 7, y / 7, 9, 2) - .5)
    z = 1.7 * (noise(x / 13, y / 9, 3, 2) - .5) + .62 * (noise(x / 6.5 + bent, y / 3.6 + .5 * bent, 5, 2) - .5)
    z = z + .10 * (noise(x / 1.7 + bent, y / 1.1, 7, 2) - .5)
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


def grid(name, x0, x1, y0, y1, cell, material, tuck=0):
    """A piece of ground. Its first 'tuck' metres go below the finer piece in front of it, so that no gap can be seen."""
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    z = ground(x, y)
    if tuck:
        z = z - .05 * step(tuck, 0, y - y0)
    points = np.stack([x, y, z], -1).reshape(-1, 3).astype(np.float32)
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


def forest(whole=True):
    models = {}
    for name in ("N5", "N6", "N7", "T2", "T4", "T5", "Y1", "Y2"):
        with bpy.data.libraries.load(os.path.join(shared, "spruces", name + ".blend"), link=False) as (src, dst):
            dst.objects = src.objects
        models[name] = [o.data for o in dst.objects]
    # The textures are packed in the tree files. Blender's "Unable to pack file" messages are harmless.
    # Needles in winter shade are nearly black, as in the reference photos: the bought colours are for summer light.
    dark = 0
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for n in [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]:
            name = (n.image.name + n.image.filepath).lower()
            if "needle" not in name or "diff" not in name:
                continue
            targets = [link.to_socket for link in n.outputs["Color"].links]
            shade = m.node_tree.nodes.new("ShaderNodeMixRGB")
            shade.blend_type = "MULTIPLY"
            shade.inputs[0].default_value, shade.inputs[2].default_value = 1, (.55, .62, .66, 1)
            m.node_tree.links.new(n.outputs["Color"], shade.inputs[1])
            # A dusting of frost on the needles that face up, uneven, so that they are not one black surface.
            new, link = m.node_tree.nodes.new, m.node_tree.links.new
            place, up = new("ShaderNodeNewGeometry"), new("ShaderNodeSeparateXYZ")
            link(place.outputs["Normal"], up.inputs[0])
            level, uneven, amount, frost = (new("ShaderNodeMath"), new("ShaderNodeTexNoise"), new("ShaderNodeMath"),
                                            new("ShaderNodeMixRGB"))
            level.operation, amount.operation = "ABSOLUTE", "MULTIPLY_ADD"
            link(up.outputs["Z"], level.inputs[0])
            link(place.outputs["Position"], uneven.inputs["Vector"])
            uneven.inputs["Scale"].default_value, uneven.inputs["Detail"].default_value = 9.0, 5.0
            link(level.outputs[0], amount.inputs[0])
            link(uneven.outputs[0], amount.inputs[1])
            amount.inputs[2].default_value, amount.use_clamp = .04, True
            link(amount.outputs[0], frost.inputs[0])
            link(shade.outputs[0], frost.inputs[1])
            frost.inputs[2].default_value = (.62, .67, .74, 1)
            for t in targets:
                link(frost.outputs[0], t)
            dark += 1
    print("needle textures darkened", dark)

    def plant(name, x, y, high, wide, turn, lean, sink):
        m = Matrix.Translation((x, y, float(ground(x, y)) - sink)) @ Matrix.Rotation(lean[0], 4, "X") @ \
            Matrix.Rotation(lean[1], 4, "Y") @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((wide * high, wide * high, high, 1))
        for me in models[name]:
            add(name, me, m)

    for name, x, y, high, wide, turn in NEAR:
        lean = rng.normal(0, .02, 2)
        plant(name, x, y, high, wide, turn, lean, .35 if name[0] != "Y" else .3)
        if name in ("N6", "N7"):  # the same tree again, turned: as dense as a real spruce, and no more memory
            plant(name, x, y, high * .965, wide * .97, turn + 2.0, lean, .35)
    if not whole:
        return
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
                    name = rng.choice(["N5", "N6", "N7", "T2", "T4", "T5"], p=[.12, .13, .13, .18, .22, .22])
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
    side.energy, side.angle, side.color = 2.5, math.radians(60), (.46, .60, 1.0)
    a, e = math.radians(-58), math.radians(20)
    add("bright_sky", side, Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
                                   ).to_track_quat("Z", "Y").to_matrix().to_4x4())
    back.inputs[1].default_value = .50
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
        if "--parts" in sys.argv:  # what the noise removal gets, for finding faults
            save(source.outputs["Image"], "raw", "RGBA")
            save(source.outputs["Denoising Albedo"], "albedo", "RGBA")
            save(source.outputs["Denoising Normal"], "normal", "VECTOR")
            print("denoise node", [(i.name, getattr(i, "default_value", None)) for i in clean.inputs])
        save(source.outputs["Alpha"], "alpha", "FLOAT")
        save(source.outputs["Mist"], "mist", "FLOAT")
    return tree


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


def land():
    """The chosen snow (D): the shape of both photographed snows, half of each, and the material of Snow.blend."""
    with bpy.data.libraries.load(os.path.join(shared, "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white, plain = dst.materials[0], ground
    big = relief("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
    fine = relief("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)
    globals()["ground"] = lambda x, y: plain(x, y) + (.5 * big(x, y) + .5 * fine(x, y)) * step(24, 13, np.asarray(y, float))
    grid("near", -10.5, 10.5, 4.4, 12, .014, white)
    grid("middle", -20, 20, 11.7, 22, .04, white, .3)
    grid("far", -230, 230, 21, 260, .45, white, 1)
    globals()["ground"] = plain
    return white


def stalks():
    """Thin dry stalks that reach through the snow."""
    curve = bpy.data.curves.new("stalks", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", .0022, 1

    def line(points):
        s = curve.splines.new("POLY")
        s.points.add(len(points) - 1)
        for i, p in enumerate(points):
            s.points[i].co, s.points[i].radius = (*p, 1), 1 - .6 * i / len(points)

    for cx, cy, many in ((-1.9, 8.3, 5), (2.6, 9.6, 4), (4.6, 8.9, 3), (-4.6, 11.4, 5), (.9, 13.2, 3)):
        for _ in range(many):
            x, y = cx + rng.normal(0, .22), cy + rng.normal(0, .22)
            p, way = np.array([x, y, float(ground(x, y)) - .06]), rng.normal(0, .22, 2)
            points, high = [p], rng.uniform(.16, .42)
            for i in range(7):
                p = p + np.array([way[0] * (.3 + i * .16), way[1] * (.3 + i * .16), 1]) * high / 7
                points.append(p)
                if i > 2 and rng.random() < .6:
                    a = rng.uniform(0, 6.283)
                    line([p, p + np.array([math.cos(a) * .035, math.sin(a) * .035, .03]) * rng.uniform(.5, 1.2)])
            line(points)
    m = bpy.data.materials.new("stalk")
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.10, .075, .05, 1)
    curve.materials.append(m)
    add("stalks", curve)


def compare_ground(samples):
    """Four kinds of snow on the near ground, to cache/ground_<A-D>/. Only the lower part of the picture is rendered."""
    scene, white = bpy.context.scene, bpy.data.materials["snow_ground"]
    with bpy.data.libraries.load(os.path.join(shared, "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    big = relief("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
    fine = relief("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)
    bpy.data.objects.remove(bpy.data.objects["near"])
    plain = ground
    kinds = {"A": (None, white), "B": (big, white), "C": (fine, white), "D": (lambda x, y: .5 * big(x, y) + .5 * fine(x, y),
                                                                          dst.materials[0])}
    scene.cycles.samples = samples
    scene.render.use_border = True
    scene.render.border_min_x, scene.render.border_max_x = .2, .8
    scene.render.border_min_y, scene.render.border_max_y = 0, .33
    for name, (shape, material) in kinds.items():
        globals()["ground"] = plain if shape is None else lambda x, y: plain(x, y) + shape(x, y)
        parts = [grid("near", -10.5, 10.5, 4.4, 12, .014, material), grid("middle", -19, 19, 11.98, 21, .04, material)]
        folder = os.path.join(here, "cache", "ground_" + name)
        os.makedirs(folder, exist_ok=True)
        for depth in (False, True):
            scene.compositing_node_group = output(folder, depth)
            start = time.time()
            bpy.ops.render.render(write_still=False)
            print(f"ground {name}{' depth' if depth else ''}: {time.time() - start:.0f} s")
            if not depth:
                scene.cycles.samples = 1
        scene.cycles.samples = samples
        for o in parts:
            bpy.data.objects.remove(o)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    compare = "--compare-ground" in args

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    preset = option("--preset", "still")
    width, height, samples, larger = PRESETS[preset]
    # --near-only: a quick test with only the nearest trees, to its own folder.
    folder = os.path.join(here, "cache", "near" if "--near-only" in args else "final" if preset == "tv4k" else preset)
    os.makedirs(folder, exist_ok=True)
    begin = time.time()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene, layer = bpy.context.scene, bpy.context.scene.view_layers[0]
    if compare:
        white = snow_material()
        grid("near", -19, 19, 1.2, 21, .045, white)
        grid("far", -230, 230, 20.95, 260, .45, white)
    else:
        white = land()
        stalks()
    forest(not compare and "--near-only" not in args)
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
    # Many see-through needle cards lie behind each other.
    k.max_bounces, k.diffuse_bounces, k.transparent_max_bounces = 6, 4, 160
    k.sample_clamp_indirect = 4
    k.tile_size = 2048
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    layer.use_pass_mist = layer.use_pass_z = True
    k_layer = layer.cycles
    k_layer.denoising_store_passes = True
    layer.pass_alpha_threshold = .5
    print(f"scene built in {time.time() - begin:.0f} s")
    if compare:
        scene.render.resolution_x, scene.render.resolution_y = width, height
        compare_ground(int(option("--samples", 40)))
        return
    picture, depth = output(folder, False), output(folder, True)
    if "--parts" in args:
        scene.render.use_border = True
        scene.render.border_min_x, scene.render.border_max_x = 0, .14
        scene.render.border_min_y, scene.render.border_max_y = .3, .65
    for tree, w, h in ((picture, width, height), (depth, width * larger, height * larger)):
        scene.compositing_node_group = tree
        scene.render.resolution_x, scene.render.resolution_y = w, h
        if tree == depth:
            k.samples, k.filter_width = 1, .01
        start = time.time()
        bpy.ops.render.render(write_still=False)
        print(f"{tree.name}: {time.time() - start:.0f} s")


main()
