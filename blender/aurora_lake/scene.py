"""Frozen lake with spruces and a cabin. Renders only the still landscape; the sky is added by combine.py.

./tools/win/blender.ps1 blender/aurora_lake/trees.py build              first, once
./tools/win/blender.ps1 blender/aurora_lake/scene.py --preset still     views A and B to cache/still/

View A: the camera, with a transparent sky. View B: the same camera mirrored below the ice, for the reflection.
Each file holds the light of the aurora (left, middle, right), the night and the cabin separately, already cleaned
of noise, with distance (mist) and, in A, two maps of the ice.
Units are metres. The camera stands at x = 0, y = 0 and looks along +y. The ice is at z = 0.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(here, "assets")
PRESETS = {"still": (1280, 720, 96), "tv": (1920, 1080, 128), "tv4k": (3840, 2160, 160)}
EYE = 4.2           # height of the camera above the ice
FOCAL = 1150 / 1920  # as in the old video: focal length and horizon row, as parts of the picture width
HORIZON = 655 / 1080
GROUPS = ("left", "middle", "right", "night", "cabin")
CABIN = (26.0, 91.0)
rng = np.random.default_rng(20261224)


# --- Land -------------------------------------------------------------------------------------------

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
        size += amount
        amount *= .5
        x, y = x * 2.03 + 17.1, y * 2.03 + 5.3
    return total / size


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def near_shore(x):
    side = np.where(x < 0, step(4.0, 19.0, -x) * 34, step(8.5, 20.0, x) * 32)
    return 12.6 - .06 * x + side + 3.4 * (noise(x * .21, 0 * x, 3) - .5) + 1.2 * (noise(x * .9, 0 * x, 4) - .5)


def far_shore(x):
    small = noise(x / 9, 0 * x, 12) - .5
    point = np.exp(-((x - CABIN[0] - 2) / 27) ** 2)  # the cabin stands on a point, 10 m behind the shoreline
    return (186 + 34 * (noise(x / 55, 0 * x, 11) - .5) + 9 * small) * (1 - point) + (CABIN[1] - 10.5 + 3 * small) * point


def land(x, y):
    """Height of the snow. Below zero there is lake."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    a = near_shore(x) - y
    drift = noise(x * .22 + y * .05, y * .5, 21, 3) - .5
    a = a + 1.6 * (noise(x * .45, y * .45, 23, 3) - .5)
    near = np.where(a > 0, 1.05 * (1 - np.exp(-(np.maximum(a, 0) / 4.2) ** 1.4)) + 1.1 * drift * step(0, 5, a) + .02 * a, a * .06)
    b = y - far_shore(x)
    far = np.where(b > 0, 1.0 * (1 - np.exp(-b / 5)) + b * .030 + np.maximum(b - 130, 0) * .045
                   + 1.3 * (noise(x / 16, y / 16, 31) - .5) * step(0, 14, b), b * .3)
    # Level place for the cabin.
    d = np.hypot(x - CABIN[0], y - CABIN[1])
    far = np.where(b > 0, far + (1.0 - far) * step(11, 5, d), far)
    return np.where(y < 62, near, far)


def grid(name, x0, x1, y0, y1, cell, height, material, lowest=-.04):
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    z = height(x, y)
    i = np.arange(nx * ny).reshape(ny, nx)
    quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    corners = z.ravel()[quads]
    # Squares that reach above the ice always stay, or a steep shoreline gets black holes.
    quads = quads[(corners > lowest).all(1) | (corners > 0).any(1)]
    used, quads = np.unique(quads, return_inverse=True)
    points = np.stack([x, y, z], -1).reshape(-1, 3)[used].astype(np.float32)
    quads = quads.reshape(-1, 4).astype(np.int32)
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


def add(name, data, matrix=None):
    o = bpy.data.objects.new(name, data)
    if matrix is not None:
        o.matrix_world = matrix
    bpy.context.scene.collection.objects.link(o)
    return o


# --- Materials --------------------------------------------------------------------------------------

class Nodes:
    """Short way to write shader nodes."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.nodes, self.links = self.material.node_tree.nodes, self.material.node_tree.links
        self.nodes.clear()
        self.position = self.new("ShaderNodeNewGeometry").outputs["Position"]

    def new(self, kind, *inputs, **settings):
        n = self.nodes.new(kind)
        for k, v in settings.items():
            setattr(n, k, v)
        for i, v in enumerate(inputs):
            self.put(n.inputs[i], v)
        return n

    def put(self, socket, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.links.new(v, socket)
        elif isinstance(v, (tuple, list)) and socket.type == "RGBA" and len(v) == 3:
            socket.default_value = (*v, 1)
        else:
            socket.default_value = v

    def math(self, operation, a, b=None, c=None):
        return self.new("ShaderNodeMath", a, b, c, operation=operation).outputs[0]

    def scaled(self, vector, scale):
        return self.new("ShaderNodeVectorMath", vector, scale, operation="MULTIPLY").outputs[0]

    def noise(self, vector, scale=1.0, detail=4.0, distortion=0.0):
        n = self.new("ShaderNodeTexNoise")
        self.put(n.inputs["Vector"], vector)
        for k, v in (("Scale", scale), ("Detail", detail), ("Distortion", distortion)):
            n.inputs[k].default_value = v
        return n.outputs[0]

    def range(self, value, a, b, to0=0.0, to1=1.0):
        n = self.new("ShaderNodeMapRange", value, a, b, to0, to1)
        n.interpolation_type = "SMOOTHSTEP"
        return n.outputs[0]

    def mix(self, amount, a, b):
        return self.new("ShaderNodeMixRGB", amount, a, b).outputs[0]

    def image(self, path, vector, colour=False, box=False):
        n = self.new("ShaderNodeTexImage", vector)
        n.image = bpy.data.images.load(os.path.join(assets, path), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        if box:
            n.projection, n.projection_blend = "BOX", .3
        return n.outputs[0]

    def bump(self, height, distance, normal=None, strength=1.0):
        n = self.new("ShaderNodeBump")
        for k, v in (("Strength", strength), ("Distance", distance), ("Height", height), ("Normal", normal)):
            self.put(n.inputs[k], v)
        return n.outputs[0]

    def aov(self, name, colour):
        n = self.new("ShaderNodeOutputAOV", colour)
        n.aov_name = name

    def finish(self, shader):
        self.new("ShaderNodeOutputMaterial", shader)
        return self.material


def snow_ground():
    s = Nodes("snow_ground")
    p = s.position
    big = s.image("snow_02/textures/snow_02_disp_4k.png", s.scaled(p, (1 / 2.6,) * 3))
    fine = s.image("snow_010a/Snow010A_2K-JPG_Displacement.jpg", s.scaled(p, (1 / 1.1,) * 3))
    wind = s.noise(s.scaled(p, (.5, 1.7, 1)), 1.0, 5.0, .4)
    normal = s.bump(wind, .24)
    normal = s.bump(big, .035, normal)
    normal = s.bump(fine, .012, normal)
    shader = s.new("ShaderNodeBsdfDiffuse", (.80, .83, .87), .3, normal)
    return s.finish(shader.outputs[0])


def ice():
    """The ice without its mirror image: that is added later, with the two maps written here."""
    s = Nodes("ice")
    p = s.position
    # Snow blown into long patches across the view, more of it towards the shores.
    warp = s.noise(s.scaled(p, (.05, .05, 1)), 1.0, 3.0)
    # The wind blew at an angle towards the camera, so the patches do not lie as flat stripes.
    windy = s.new("ShaderNodeVectorRotate", p, (0, 0, 0), (0, 0, 1), 1.05).outputs[0]
    patches = s.noise(s.scaled(windy, (.13, .05, 1)), 1.0, 7.0, .9)
    streaks = s.noise(s.scaled(windy, (1.3, .28, 1)), 1.0, 5.0, .3)
    value = s.math("ADD", s.math("ADD", s.math("MULTIPLY", patches, .72), s.math("MULTIPLY", streaks, .16)),
                   s.math("MULTIPLY", warp, .24))
    # The wind has kept the ice in front of the camera mostly clear.
    apart = s.new("ShaderNodeVectorMath", s.scaled(p, (1 / 17, 1 / 15, 0)), (0.0, 1.6, 0), operation="DISTANCE").outputs["Value"]
    value = s.math("SUBTRACT", value, s.range(apart, 1.25, .2, 0.0, .075))
    snow = s.range(value, .540, .612)
    dust = s.math("MULTIPLY", s.range(value, .44, .58), .30)
    snow = s.math("MAXIMUM", snow, dust)
    # Fine detail of the photographed ice in two sizes and directions, so that its plates do not repeat.
    turned = s.new("ShaderNodeVectorRotate", p, (0, 0, 0), (0, 0, 1), .9).outputs[0]
    a = s.image("ice_003/Ice003_4K-JPG_Color.jpg", s.scaled(p, (1 / 5.3,) * 3), True)
    b = s.image("ice_003/Ice003_4K-JPG_Color.jpg", s.scaled(turned, (1 / 13.7,) * 3), True)
    detail = s.mix(s.range(s.noise(s.scaled(p, (.12, .12, 1))), .4, .6), a, b)
    detail = s.mix(.25, detail, (.02, .035, .042))
    detail = s.new("ShaderNodeMixRGB", 1.0, detail, (.9, .9, .9), blend_type="MULTIPLY").outputs[0]
    ha = s.image("ice_003/Ice003_4K-JPG_Displacement.jpg", s.scaled(p, (1 / 5.3,) * 3))
    swell = s.noise(s.scaled(p, (.25, .25, 1)), 1.0, 2.0)
    icy = s.bump(swell, .05)
    icy = s.bump(ha, .004, icy)
    grain = s.image("snow_02/textures/snow_02_disp_4k.png", s.scaled(p, (1 / 2.2,) * 3))
    snowy = s.bump(grain, .03, s.bump(value, .8))
    normal = s.new("ShaderNodeMix", data_type="VECTOR")
    s.put(normal.inputs["Factor"], snow)
    vectors = [i for i in normal.inputs if i.type == "VECTOR"]
    s.put(vectors[-2], icy)
    s.put(vectors[-1], snowy)
    normal = next(o for o in normal.outputs if o.type == "VECTOR")
    colour = s.mix(snow, detail, (.78, .81, .85))
    rough = s.range(s.noise(s.scaled(p, (.2, .5, 1)), 1.0, 5.0), .35, .7, .15, .8)
    s.aov("ice", s.new("ShaderNodeCombineColor", 1.0, snow, rough).outputs[0])
    half = s.new("ShaderNodeVectorMath", icy, (.5, .5, .5), (.5, .5, .5), operation="MULTIPLY_ADD").outputs[0]
    s.aov("bend", half)
    return s.finish(s.new("ShaderNodeBsdfDiffuse", colour, 0.0, normal).outputs[0])


def crack_material():
    s = Nodes("crack")
    broken = s.range(s.noise(s.scaled(s.position, (1.1, 1.1, 1)), 1.0, 5.0), .22, .42)
    s.aov("ice", s.new("ShaderNodeCombineColor", 1.0, .75, .8).outputs[0])
    s.aov("bend", (.5, .5, 1.0))
    line = s.new("ShaderNodeBsdfDiffuse", (.70, .78, .82), 0.0)
    clear = s.new("ShaderNodeBsdfTransparent")
    return s.finish(s.new("ShaderNodeMixShader", broken, clear.outputs[0], line.outputs[0]).outputs[0])


def cracks():
    """A few long pale lines. Their width is real, so they become thinner with distance."""
    points, faces = [], []

    def line(x, y, way, length, width, branches):
        travelled, before = 0, None
        while travelled < length:
            part = rng.uniform(.5, 1.6)
            way += rng.normal(0, .13)
            if rng.random() < .06:
                way += rng.choice([-1, 1]) * rng.uniform(.3, .7)
            w = width * 1.5 * rng.uniform(.5, 1.2) * min(1, (length - travelled) / 6 + .15)
            side = (-math.sin(way) * w / 2, math.cos(way) * w / 2)
            points.extend([(x + side[0], y + side[1], .004), (x - side[0], y - side[1], .004)])
            now = len(points) - 2
            if before is not None:
                faces.append((before, now, now + 1, before + 1))
            before = now
            if branches and rng.random() < .05:
                line(x, y, way + rng.choice([-1, 1]) * rng.uniform(.5, 1.1), length * rng.uniform(.15, .35), width * .5, 0)
            x, y, travelled = x + math.cos(way) * part, y + math.sin(way) * part, travelled + part

    for start in ((-7, 14, 1.15, 75, .055), (9, 17, 2.3, 60, .05), (-22, 44, .25, 90, .07), (4, 26, .75, 55, .04),
                  (30, 60, 2.9, 80, .08), (-45, 85, .1, 120, .10), (1, 15, 1.75, 45, .035)):
        line(*start, 1)
    me = bpy.data.meshes.new("cracks")
    me.from_pydata(points, [], faces)
    me.materials.append(crack_material())
    return add("cracks", me)


# --- Trees ------------------------------------------------------------------------------------------

def trees():
    models = {}
    for name in ("T1", "T2", "T3", "T4", "T5", "T6", "Y1", "Y2"):
        with bpy.data.libraries.load(os.path.join(here, "cache", "trees", name + ".blend"), link=False) as (src, dst):
            dst.objects = src.objects
        models[name] = [o.data for o in dst.objects]

    def plant(name, x, y, high, wide, turn, lean=(0, 0), sink=.8):
        z = float(land(x, y)) - (sink if name[0] == "T" else .15) * high
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(lean[0], 4, "X") @ Matrix.Rotation(lean[1], 4, "Y") @ \
            Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((wide * high, wide * high, high, 1))
        for me in models[name]:
            add(name, me, m)

    # The large ones that frame the picture.
    for t in (("T4", -18.6, 19.5, .84, 1.0, 1.0), ("T1", -18.0, 25.0, .84, .95, .4), ("T5", -18.3, 32.0, .80, .95, 2.2),
              ("Y1", -11.2, 23.5, .92, .85, 1.3), ("Y2", -14.2, 27.5, .85, .85, 4.0), ("T3", -27.5, 38.0, .86, .9, 3.0),
              ("T6", 19.8, 20.5, .86, .95, 5.0), ("T4", 20.6, 27.0, .82, .92, 3.6), ("T2", 18.6, 32.5, .84, .9, .8),
              ("Y2", 14.4, 21.5, .95, .85, 2.0), ("T3", 27.5, 37.5, .90, .9, 1.7), ("Y1", 15.4, 29.5, .80, .8, .2)):
        plant(*t, lean=(rng.normal(0, .012), rng.normal(0, .015)))

    # The forest on the far shore, and a thinner one behind it that goes into the mist.
    count = 0
    for front, back, cell, limit in ((2.5, 60, 4.3, 185), (60, 150, 6.8, 270), (150, 420, 12.5, 560)):
        for gx in np.arange(-limit, limit, cell):
            for gb in np.arange(front, back, cell):
                x = gx + rng.uniform(-.55, .55) * cell
                b = gb + rng.uniform(-.55, .55) * cell
                y = float(far_shore(x)) + b
                if abs(x) > y * .92 + 14 or b < 2:
                    continue
                clump = float(noise(x / 21, y / 21, 41, 2))
                if rng.random() > step(.34, .60, clump) * .97:
                    continue
                dx, dy = x - CABIN[0], y - CABIN[1]
                if abs(dx) < 6.5 and dy < 6.5 or abs(dx) < 9 and dy < -1:
                    continue
                tall = float(noise(x / 34, y / 34, 51, 2))
                young = .46 - .55 * tall + (.22 if b < 9 else 0)
                if rng.random() < young:
                    name, high = rng.choice(["Y1", "Y2"]), rng.uniform(.8, 1.15)
                else:
                    name = rng.choice(["T1", "T2", "T3", "T4", "T5", "T6"], p=[.2, .13, .15, .18, .2, .14])
                    high = np.clip(.40 + .85 * tall + rng.normal(0, .11), .52, 1.08)
                lean = rng.normal(0, .02, 2) if rng.random() > .05 else rng.normal(0, .09, 2)
                plant(name, x, y, high, rng.uniform(.8, 1), rng.uniform(0, 6.283), lean, rng.uniform(.5, 1.6))
                count += 1
    print("trees on the far shore", count)


def stones():
    """A few stones at the water's edge, with snow on their upper sides. The files are shared with the campfire."""
    shared = os.path.join(here, "..", "campfire", "assets")
    for number, x, y, size, turn in ((1, -7.6, 17.6, 1.25, .4), (2, -6.3, 15.6, .55, 2.0), (3, 10.6, 17.4, .95, 1.1),
                                     (1, 11.9, 19.4, .60, 3.9), (2, -10.4, 25.2, 1.0, 5.0)):
        path = os.path.join(shared, f"Photoscanned Rock 0{number}.blend")
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = src.objects
        o = next(o for o in dst.objects if o and o.type == "MESH")
        for m in o.data.materials:
            nodes, links = m.node_tree.nodes, m.node_tree.links
            out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            stone = out.inputs["Surface"].links[0].from_socket
            up = nodes.new("ShaderNodeSeparateXYZ")
            links.new(nodes.new("ShaderNodeNewGeometry").outputs["Normal"], up.inputs[0])
            noisy = nodes.new("ShaderNodeTexNoise")
            noisy.inputs["Scale"].default_value = 6
            total = nodes.new("ShaderNodeMath")
            links.new(up.outputs["Z"], total.inputs[0])
            links.new(noisy.outputs[0], total.inputs[1])
            cover = nodes.new("ShaderNodeMapRange")
            cover.inputs[1].default_value, cover.inputs[2].default_value = .85, 1.0
            links.new(total.outputs[0], cover.inputs[0])
            white = nodes.new("ShaderNodeBsdfDiffuse")
            white.inputs[0].default_value = (.80, .83, .87, 1)
            mix = nodes.new("ShaderNodeMixShader")
            links.new(cover.outputs[0], mix.inputs[0])
            links.new(stone, mix.inputs[1])
            links.new(white.outputs[0], mix.inputs[2])
            links.new(mix.outputs[0], out.inputs["Surface"])
        corners = [Vector(c) for c in o.bound_box]
        low = Vector([min(c[i] for c in corners) for i in range(3)])
        high = Vector([max(c[i] for c in corners) for i in range(3)])
        scale = size / max(high - low)
        ground = max(float(land(x, y)), 0)
        add("stone", o.data, Matrix.Translation((x, y, ground - .3 * (high - low).z * scale)) @ Matrix.Rotation(turn, 4, "Z")
            @ Matrix.Scale(scale, 4) @ Matrix.Translation((-(low.x + high.x) / 2, -(low.y + high.y) / 2, -low.z)))
        print("stone", number, "size in the file", [round(v, 2) for v in high - low], "ground", round(ground, 2))


# --- Cabin ------------------------------------------------------------------------------------------

def plain(name, colour, roughness=.8):
    s = Nodes(name)
    return s.finish(s.new("ShaderNodeBsdfDiffuse", colour, roughness).outputs[0])


def window_glow(seed):
    """Uneven warm light with a lamp, a curtain and darker furniture, as seen through old glass."""
    s = Nodes("window")
    uv = s.new("ShaderNodeTexCoord").outputs["Generated"]
    parts = s.new("ShaderNodeSeparateXYZ", uv)
    x, z = parts.outputs["X"], parts.outputs["Z"]
    lamp_x, lamp_z = (.68, .66) if seed else (.22, .58)
    d = s.math("SQRT", s.math("ADD", s.math("POWER", s.math("SUBTRACT", x, lamp_x), 2.0),
                              s.math("POWER", s.math("SUBTRACT", z, lamp_z), 2.0)))
    glow = s.math("ADD", .30, s.math("MULTIPLY", s.range(d, .75, .02), 1.5))
    curtain = s.math("MULTIPLY", s.range(x, .16, .26, .45, 1.0), s.range(x, .84, .74, .45, 1.0))
    table = s.range(s.math("ADD", z, s.math("MULTIPLY", s.noise(uv, 5.0, 2.0), .22)), .26, .36, .22, 1.0)
    cloudy = s.range(s.noise(uv, 3.0, 3.0), .25, .75, .7, 1.15)
    strength = s.math("MULTIPLY", s.math("MULTIPLY", glow, curtain), s.math("MULTIPLY", table, cloudy))
    colour = s.mix(s.range(glow, .3, 1.7), (1.0, .36, .075), (1.0, .56, .20))
    return s.finish(s.new("ShaderNodeEmission", colour, s.math("MULTIPLY", strength, 9.0)).outputs[0])


def box(name, size, matrix, material):
    x, y, z = (v / 2 for v in size)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(material)
    return add(name, me, matrix)


def cabin():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(assets, "cabin", "GLB", "Mid", "SM_Cabin_Assembled_Realistic_Mid.glb"))
    parts = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.context.view_layer.update()
    place = Matrix.Translation((CABIN[0], CABIN[1], .62)) @ Matrix.Rotation(math.radians(180 - 24), 4, "Z") @ \
        Matrix.Scale(1.12, 4)
    logs = next(o for o in parts if o.name.endswith("__Cabin"))
    inverse = logs.matrix_world.inverted()
    frame = plain("window_frame", (.10, .07, .045))
    for k, x in enumerate((-1.0, 1.0)):
        # Find the wall behind the window from outside; the outermost log decides the depth.
        depth = 0
        for z in (1.2, 1.5, 1.8):
            hit, point, _, _ = logs.ray_cast(inverse @ Vector((x, 9, z)), inverse.to_3x3() @ Vector((0, -1, 0)))
            if hit:
                depth = max(depth, (logs.matrix_world @ point).y)
        print("cabin wall at", round(depth, 2))
        at = place @ Matrix.Translation((x, depth, 1.52))
        w, h, t = .92, .98, .10
        pane = box("pane", (w, .02, h), at @ Matrix.Translation((0, .03, 0)), window_glow(k))
        pane.lightgroup = "cabin"
        # The light that falls from the window on the snow in front.
        glow = bpy.data.objects.new("glow", bpy.data.lights.new("glow", "AREA"))
        glow.data.energy, glow.data.color, glow.data.size = 170, (1, .47, .15), .8
        glow.matrix_world = at @ Matrix.Translation((0, .25, 0)) @ Matrix.Rotation(math.radians(68), 4, "X")
        glow.visible_camera = False
        glow.lightgroup = "cabin"
        bpy.context.scene.collection.objects.link(glow)
        for sx in (-1, 1):
            box("frame", (t, .16, h + 2 * t), at @ Matrix.Translation((sx * (w + t) / 2, .06, 0)), frame)
        for sz in (-1, 1):
            box("frame", (w, .16, t), at @ Matrix.Translation((0, .06, sz * (h + t) / 2)), frame)
        box("bar", (.045, .05, h), at @ Matrix.Translation((0, .06, 0)), frame)
        box("bar", (w, .05, .04), at @ Matrix.Translation((0, .06, .1)), frame)
        box("sill_snow", (w + .2, .2, .09), at @ Matrix.Translation((0, .09, -h / 2 - .03)), bpy.data.materials["snow_ground"])
    for o in parts:
        o.matrix_world = place @ o.matrix_world
        if o.name.endswith("_Roof") or o.name.endswith("_Drift"):
            # The snow of the pack is too even: more points, and soft uneven thickness.
            sub = o.modifiers.new("sub", "SUBSURF")
            sub.subdivision_type, sub.render_levels, sub.levels = "SIMPLE", 3, 3
            clouds = bpy.data.textures.new("clouds", "CLOUDS")
            clouds.noise_scale = .9
            bend = o.modifiers.new("bend", "DISPLACE")
            bend.texture, bend.strength, bend.mid_level, bend.texture_coords = clouds, .22, .4, "GLOBAL"
    lamp = bpy.data.objects.new("room", bpy.data.lights.new("room", "POINT"))
    lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = 60, (1, .5, .16), .15
    lamp.location = place @ Vector((0, 0, 1.7))
    lamp.lightgroup = "cabin"
    bpy.context.scene.collection.objects.link(lamp)


# --- Fell, light, camera ----------------------------------------------------------------------------

def fell():
    s = Nodes("fell")
    height = s.new("ShaderNodeSeparateXYZ", s.position).outputs["Z"]
    trees_ = s.range(s.math("ADD", height, s.math("MULTIPLY", s.noise(s.scaled(s.position, (.006,) * 3), 1.0, 6.0), 190.0)),
                     300.0, 430.0)
    colour = s.mix(trees_, (.055, .065, .07), (.70, .74, .80))
    m = s.finish(s.new("ShaderNodeBsdfDiffuse", colour, 0.0).outputs[0])

    def height_(x, y):
        a = 430 * np.exp(-((x + 620) / 820) ** 2 - ((y - 3100) / 700) ** 2)
        b = 235 * np.exp(-((x - 900) / 1100) ** 2 - ((y - 3500) / 700) ** 2)
        return np.maximum(a, b) + .35 * np.minimum(a, b) + 75 * (noise(x / 420, y / 420, 61, 5) - .5) + 4

    grid("fell", -3400, 3400, 1500, 4300, 26, height_, m, -99)


def lights():
    scene = bpy.context.scene
    layer = scene.view_layers[0]
    for g in GROUPS:
        layer.lightgroups.add(name=g)
    for name, side, up, energy in (("left", -78, 34, 1.2), ("middle", 0, 66, 1.0), ("right", 78, 34, 1.2)):
        a, e = math.radians(side), math.radians(up)
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        o.data.energy, o.data.angle = energy, math.radians(26)
        o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
                                  ).to_track_quat("Z", "Y").to_euler()
        o.lightgroup = name
        scene.collection.objects.link(o)
    world = bpy.data.worlds.new("night")
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (1, 1, 1, 1)
    world.lightgroup = "night"
    world.mist_settings.start, world.mist_settings.depth = 0, 4000
    world.mist_settings.falloff = "LINEAR"
    scene.world = world


def camera():
    c = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    c.data.sensor_width, c.data.lens = 36, 36 * FOCAL
    c.data.clip_start, c.data.clip_end = .3, 9000
    bpy.context.scene.collection.objects.link(c)
    bpy.context.scene.camera = c
    return c


def aim(c, view):
    """Level camera with a shifted picture: trunks stay upright, and view B is an exact mirror image of A."""
    sign = 1 if view == "A" else -1
    c.location = (0, 0, EYE * sign)
    c.rotation_euler = (math.pi / 2, 0, 0)
    c.data.shift_y = sign * (HORIZON - .5) * 1080 / 1920


def outputs(folder):
    """Every kind of light is cleaned of noise separately and all are written to one EXR file."""
    scene, layer = bpy.context.scene, bpy.context.scene.view_layers[0]
    layer.use_pass_mist = True
    layer.cycles.denoising_store_passes = True
    for name in ("ice", "bend"):
        a = layer.aovs.add()
        a.name, a.type = name, "COLOR"
    tree = bpy.data.node_groups.new("outputs", "CompositorNodeTree")
    scene.compositing_node_group = tree
    source = tree.nodes.new("CompositorNodeRLayers")
    source.scene = scene
    names = [s.name for s in source.outputs if s.enabled]
    print("passes", names)
    file = tree.nodes.new("CompositorNodeOutputFile")
    file.directory = folder
    file.format.media_type = "MULTI_LAYER_IMAGE"
    file.format.file_format = "OPEN_EXR_MULTILAYER"
    file.format.color_depth = "32"
    file.format.exr_codec = "ZIP"

    def save(socket, name, kind):
        file.file_output_items.new(kind, name)
        tree.links.new(socket, file.inputs[name])

    for g in GROUPS:
        clean = tree.nodes.new("CompositorNodeDenoise")
        tree.links.new(source.outputs["Combined_" + g], clean.inputs["Image"])
        tree.links.new(source.outputs["Denoising Albedo"], clean.inputs["Albedo"])
        tree.links.new(source.outputs["Denoising Normal"], clean.inputs["Normal"])
        save(clean.outputs[0], g, "RGBA")
    save(source.outputs["Alpha"], "alpha", "FLOAT")
    save(source.outputs["Mist"], "mist", "FLOAT")
    save(source.outputs["ice"], "ice", "RGBA")
    save(source.outputs["bend"], "bend", "RGBA")
    return file


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    preset = option("--preset", "still")
    width, height, samples = PRESETS[preset]
    samples = int(option("--samples", samples))
    folder = os.path.join(here, "cache", "final" if preset == "tv4k" else preset)
    os.makedirs(folder, exist_ok=True)
    begin = time.time()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene = bpy.context.scene
    white = snow_ground()
    near = grid("near_shore", -52, 52, 2, 52, .085, land, white)
    grid("far_shore", -620, 620, 64, 700, .9, land, white, -.7)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    lake = bpy.context.object
    lake.scale = (1600, 1600, 1)
    lake.data.materials.append(ice())
    lines = cracks()
    fell()
    trees()
    stones()
    cabin()
    lights()
    c = camera()
    print("near shore", len(near.data.polygons), "faces; scene built in", round(time.time() - begin), "s")

    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.seed = 7
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces = 6, 3
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.sample_clamp_indirect = 4
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    file = outputs(folder)
    for view in option("--view", "AB"):
        aim(c, view)
        lake.hide_render = lines.hide_render = view == "B"
        file.file_name = view + "_"
        start = time.time()
        bpy.ops.render.render(write_still=False)
        print(f"VIEW {view}: {time.time() - start:.0f} s")


main()
