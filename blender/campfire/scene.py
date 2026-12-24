"""Realistic winter campfire. Units are metres and the fire is at the origin; the camera looks along +Y.

./tools/win/blender.ps1 blender/campfire/scene.py --preset still --frames 1 --review
./tools/win/blender.ps1 blender/campfire/scene.py --preset mobile --frames 1-201 --out blender/campfire/out/preview

Frames are written as 0001.png and so on; frames that already exist are skipped.
--review writes to the next free review/fix_NN.png instead (still_NN.png are from before the snow was made again).
--close frames the fire tightly, for judging details. With --review it is an extra picture, fix_NN_close.png.
"""
import argparse
import glob
import math
import os
import random
import re
import sys
import time

import bpy
import numpy as np
import openvdb as vdb
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(here, "assets")
shared = os.path.join(os.path.dirname(here), "assets")  # Poly Haven files used by other scenes too
review = os.path.join(here, "review")

PRESETS = {  # engine, width, height, samples
    "still": ("CYCLES", 1280, 720, 128),
    "draft": ("CYCLES", 640, 360, 12),  # Eevee crashes Blender 5.3.1 when it starts to render this scene
    "mobile": ("CYCLES", 1280, 720, 64),
    "tv": ("CYCLES", 1920, 1080, 128),
}

p = argparse.ArgumentParser()
p.add_argument("--preset", choices=PRESETS, default="still")
p.add_argument("--frames", nargs="+", default=["1"], help="such as 1-10, or 1 40 90")
p.add_argument("--out", default=os.path.join(here, "out", "frames"))
p.add_argument("--review", action="store_true")
p.add_argument("--close", action="store_true")
p.add_argument("--light", nargs="+", choices=("fire", "night", "side"), default=["fire"],
               help="night and side show the snow without the fire: blue night only, or one low warm lamp as well. "
                    "Several make one picture each, only with --review")
p.add_argument("--samples", type=int, help="instead of the preset's own number")
p.add_argument("--part", type=float, nargs=4, metavar=("X0", "X1", "Y0", "Y1"), help="render only this part, 0-1, y from below")
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
frames = []
for part in args.frames:
    a, _, b = part.partition("-")
    frames += range(int(a), int(b or a) + 1)

sys.stdout.reconfigure(line_buffering=True)  # keep the messages if Blender crashes
started = time.time()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
TEXTURE_LIMIT = 2048  # keeps the scene well inside 6 GB


# --- Helpers --------------------------------------------------------------------------------------

class Nodes:
    def __init__(self, tree):
        self.tree = tree

    def add(self, kind, inputs=None, **settings):
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        for key, value in (inputs or {}).items():
            self.put(value, node.inputs[key])
        return node

    def put(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=0.0):
        return self.add("ShaderNodeMath", {0: a, 1: b}, operation=operation).outputs[0]

    def vec(self, operation, a, b=(0, 0, 0)):
        n = self.add("ShaderNodeVectorMath", {0: a, 1: b}, operation=operation)
        return n.outputs["Value" if operation in ("LENGTH", "DOT_PRODUCT") else "Vector"]

    def smooth(self, value, low, high):
        return self.add("ShaderNodeMapRange", {"Value": value, "From Min": low, "From Max": high},
                        interpolation_type="SMOOTHSTEP").outputs["Result"]

    def linear(self, value, low, high, to_low, to_high):
        return self.add("ShaderNodeMapRange", {"Value": value, "From Min": low, "From Max": high,
                                               "To Min": to_low, "To Max": to_high}).outputs["Result"]

    def inverse(self, value):
        return self.math("SUBTRACT", 1.0, value)

    def mix(self, factor, a, b):
        n = self.add("ShaderNodeMix", data_type="RGBA")
        for value, socket in ((factor, 0), (a, 6), (b, 7)):
            self.put(value, n.inputs[socket])
        return n.outputs[2]

    def noise(self, vector, scale, detail=4.0, rough=0.55):
        return self.add("ShaderNodeTexNoise", {"Vector": vector, "Scale": scale, "Detail": detail,
                                               "Roughness": rough}).outputs[0]

    def image(self, image, vector=None, color=False, box=0.0):
        if isinstance(image, str):
            image = bpy.data.images.load(image, check_existing=True)
        image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        n = self.add("ShaderNodeTexImage", {"Vector": vector} if vector else None, image=image)
        if box:
            n.projection, n.projection_blend = "BOX", box
        return n.outputs["Color"]

    def attribute(self, name):
        return self.add("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]

    def position(self):
        return self.add("ShaderNodeNewGeometry").outputs["Position"]

    def up(self):
        return self.add("ShaderNodeSeparateXYZ", {0: self.add("ShaderNodeNewGeometry").outputs["Normal"]}).outputs["Z"]


def new_material(name):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    n = Nodes(m.node_tree)
    return m, n, n.add("ShaderNodeOutputMaterial")


def link(obj):
    scene.collection.objects.link(obj)
    return obj


def append(path, names):
    """Append objects by name. Scripts inside the file are never run (--disable-autoexec)."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [x for x in names]
    for image in bpy.data.images:
        if max(image.size) > TEXTURE_LIMIT:
            image.scale(TEXTURE_LIMIT, TEXTURE_LIMIT)
    return dst.objects


def mesh_points(mesh):
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def bvh_of(objects):
    verts, faces = [], []
    for o in objects:
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        faces += [[base + i for i in f.vertices] for f in o.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


# --- Ground ---------------------------------------------------------------------------------------

def hashed(i, j, seed):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def field(x, y, seed, octaves=2):
    """Smooth noise from 0 to 1 for whole arrays, as in the snowfall scene."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    total, size, amount = 0, 0, 1.0
    for o in range(octaves):
        i, j = np.floor(x), np.floor(y)
        u, v = x - i, y - j
        u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
        a, b = hashed(i, j, seed + o), hashed(i + 1, j, seed + o)
        c, d = hashed(i, j + 1, seed + o), hashed(i + 1, j + 1, seed + o)
        total = total + amount * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v)
        size, amount = size + amount, amount * 0.5
        x, y = x * 2.03 + 17.1, y * 2.03 + 5.3
    return total / size - 0.5


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def melted(x, y):
    """0 on the bare ground by the fire, 1 on untouched snow. The heat has eaten an uneven edge, not a circle."""
    r = np.hypot(x, y) + 0.42 * field(x * 1.5, y * 1.5, 4) + 0.16 * field(x * 6, y * 6, 8) + 0.05 * field(x * 22, y * 22, 12)
    return step(0.70, 0.96, r)


STACK = (1.62, 0.75)  # the pile of spare firewood


def ground_height(x, y):
    """Bare ground and calm wide drifts. Works for one place or for whole arrays."""
    far = np.hypot(x, y)
    # Thin by the fire, where it has sunk, and thicker further out.
    snow = 0.045 + 0.06 * step(0.8, 1.9, far) + 0.17 * field(x / 2.2, y / 1.6, 1) * step(0.8, 2.0, far) * step(-2.0, -0.6, y) + 0.75 * field(x / 6.5, y / 5, 9) * np.minimum(far / 7, 1)
    snow = snow + 0.05 * np.exp(-(np.hypot(x - STACK[0], y - STACK[1]) / 0.85) ** 4)  # drifted against the firewood
    # Rises a little towards the camera, so that the fire lights it evenly instead of only grazing it.
    snow = snow + 0.16 * step(-0.9, -3.2, y) * step(6, 3, far)
    dirt = 0.022 * field(x * 9, y * 9, 5) + 0.012 * field(x * 34, y * 34, 6)
    k = melted(x, y)
    return dirt * (1 - k) + snow * k


def photo_relief(name, tile, points=512):
    """A photographed snow surface as a function of place, from -0.5 to 0.5, averaged down so that it is smooth."""
    picture = bpy.data.images.load(os.path.join(assets, name))
    picture.colorspace_settings.name = "Non-Color"
    size = picture.size[0]
    data = np.empty(size * size * picture.channels, dtype=np.float32)
    picture.pixels.foreach_get(data)
    k = size // points
    data = data.reshape(size, size, -1)[:, :, 0].reshape(points, k, points, k).mean((1, 3))
    bpy.data.images.remove(picture)
    low, high = np.percentile(data, (1, 99))
    data = np.clip((data - low) / (high - low), 0, 1) - 0.5

    def at(x, y, turn):
        c, s = math.cos(turn), math.sin(turn)
        u, v = (x * c - y * s) / tile * points, (x * s + y * c) / tile * points
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        fu, fv, i, j, i1, j1 = u - i, v - j, i % points, j % points, (i + 1) % points, (j + 1) % points
        return (data[j, i] * (1 - fu) + data[j, i1] * fu) * (1 - fv) + (data[j1, i] * (1 - fu) + data[j1, i1] * fu) * fv
    return at


def snow_detail(x, y):
    """Calm snow almost everywhere, soft lumps in a few places, and fine grain. Two turned copies hide the repetition."""
    lumps, grain = photo_relief("snow_02/textures/snow_02_disp_4k.png", 2.3), photo_relief("snow_010a/Snow010A_2K-JPG_Displacement.jpg", 0.9)
    which = step(-0.08, 0.08, field(x / 0.8, y / 0.8, 21))
    rough = step(0.07, 0.24, field(x / 1.5, y / 1.1, 31))
    big = lumps(x, y, 0.5) * which + lumps(x + 0.7, y - 0.4, 2.3) * (1 - which)
    small = grain(x, y, 1.1) * which + grain(x + 0.3, y + 0.5, 2.9) * (1 - which)
    return big * (0.003 + 0.015 * rough) + small * (0.0035 + 0.003 * rough) + footprints(x, y)


# Someone has walked between the spare firewood, the fire and the forest. Start, end, sideways bend, number of steps.
WALKS = [((1.75, -1.75), (0.98, -0.50), 0.12, 4), ((-1.05, 0.85), (-2.9, 6.2), -0.35, 10)]


def footprints(x, y):
    """Boot marks: sole and heel pressed down, a crumbled edge, and a little snow pushed up around them."""
    z, rng = np.zeros_like(x), random.Random(8)
    ragged = 0.30 * field(x * 14, y * 14, 51) + 0.16 * field(x * 45, y * 45, 55)
    for (ax, ay), (bx, by), bend, count in WALKS:
        heading = math.atan2(by - ay, bx - ax)
        c, s = math.cos(heading), math.sin(heading)
        for i in range(count):
            t = (i + rng.uniform(-0.12, 0.12)) / (count - 1)
            side = bend * math.sin(math.pi * t) + (0.10 if i % 2 else -0.10) + rng.uniform(-0.03, 0.03)
            px, py, turn = ax + (bx - ax) * t - s * side, ay + (by - ay) * t + c * side, heading + rng.uniform(-0.2, 0.2)
            near = np.nonzero((np.abs(x - px) < 0.35) & (np.abs(y - py) < 0.35))
            dx, dy = x[near] - px, y[near] - py
            along, across = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
            sole = np.hypot((along - 0.045) / 0.115, across / 0.056)
            heel = np.hypot((along + 0.095) / 0.060, across / 0.044)
            edge = np.minimum(sole, heel) + ragged[near]
            depth = rng.uniform(0.045, 0.065)
            z[near] += 0.014 * np.exp(-((edge - 1.45) / 0.28) ** 2) - depth * step(1.30, 0.80, edge)
    return z


def make_ground(cell=0.006):
    """Points 6 mm apart in everything near the camera, then further and further apart."""
    grow = np.cumsum(cell * 1.055 ** np.arange(1, 121))
    grow = grow[grow < 75]
    x = np.concatenate([-3.4 - grow[::-1], np.arange(-3.4, 3.4, cell), 3.4 + grow])
    y = np.concatenate([-2.7 - grow[::-1], np.arange(-2.7, 3.2, cell), 3.2 + grow])
    nx, ny = len(x), len(y)
    x, y = np.meshgrid(x, y)
    k = melted(x, y)
    z = ground_height(x, y) + snow_detail(x, y) * k * step(11, 5, np.hypot(x, y))
    i = np.arange(nx * ny, dtype=np.int32).reshape(ny, nx)
    quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    mesh = bpy.data.meshes.new("ground")
    mesh.vertices.add(nx * ny)
    mesh.vertices.foreach_set("co", np.stack([x, y, z], -1).astype(np.float32).ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set("vertex_index", quads.ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    mesh.attributes.new("snow", "FLOAT", "POINT").data.foreach_set("value", k.astype(np.float32).ravel())
    print("ground points", nx * ny)
    return link(bpy.data.objects.new("ground", mesh))


def snow_shader(n, pos, flat):
    """White snow with fine grain and a few glittering crystals. flat: the ground, dirty and icy at the melted edge."""
    color, rough = (0.85, 0.885, 0.94, 1), 0.8
    if flat:
        uneven = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 14, 6, 0.65), 0.5), 0.9)
        clean = n.smooth(n.math("ADD", n.attribute("snow"), uneven), 0.45, 1.0)
        color = n.mix(clean, (0.34, 0.32, 0.30, 1), color)
        rough = n.linear(clean, 0, 1, 0.35, 0.8)
        # Specks of soot and bark, fewer further out.
        away = n.vec("LENGTH", n.vec("MULTIPLY", pos, (1, 1, 0)))
        speck = n.math("GREATER_THAN", n.noise(pos, 130, 2, 0.5), n.linear(away, 0.8, 1.7, 0.69, 0.80))
        color = n.mix(n.math("MULTIPLY", speck, 0.75), color, (0.05, 0.04, 0.035, 1))
    grain = n.math("ADD", n.noise(pos, 120, 4, 0.7), n.math("MULTIPLY", n.noise(pos, 380, 2, 0.6), 0.5))
    normal = n.add("ShaderNodeBump", {"Height": grain, "Strength": 1.0, "Distance": 0.005}).outputs[0]
    body = n.add("ShaderNodeBsdfPrincipled", {
        "Base Color": color, "Roughness": rough, "Specular IOR Level": 0.25, "Subsurface Weight": 0.4,
        "Subsurface Radius": (0.5, 0.75, 1.0), "Subsurface Scale": 0.018, "Normal": normal}).outputs[0]
    crystal = n.add("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 330.0})
    tone = n.add("ShaderNodeSeparateColor", {0: crystal.outputs["Color"]}).outputs
    lit = n.math("MULTIPLY", n.math("GREATER_THAN", tone[0], 0.993), n.math("LESS_THAN", crystal.outputs["Distance"], 0.32))
    facet = n.vec("NORMALIZE", n.vec("ADD", n.add("ShaderNodeNewGeometry").outputs["Normal"],
                                     n.vec("SUBTRACT", crystal.outputs["Color"], (0.5, 0.5, 0.5))))
    glint = n.add("ShaderNodeBsdfAnisotropic", {"Color": (0.9, 0.95, 1, 1), "Roughness": 0.22, "Normal": facet}).outputs[0]
    return n.add("ShaderNodeMixShader", {0: n.math("MULTIPLY", lit, 0.35), 1: body, 2: glint}).outputs[0]


ground = make_ground()
m, n, out = new_material("ground")
pos = n.position()
snow_amount = n.attribute("snow")
height = n.noise(pos, 38, 8, 0.7)
grit = n.smooth(n.noise(pos, 170, 4, 0.7), 0.55, 0.68)
soil = n.mix(n.smooth(n.noise(pos, 9, 8, 0.65), 0.35, 0.7), (0.006, 0.004, 0.003, 1), (0.026, 0.018, 0.013, 1))
soil = n.mix(n.math("MULTIPLY", grit, 0.4), soil, (0.09, 0.08, 0.07, 1))
# Dry pale ash in the middle, dark wet soil by the snow.
radius = n.vec("LENGTH", n.vec("MULTIPLY", pos, (1, 1, 0)))
ash = n.math("MULTIPLY", n.inverse(n.smooth(radius, 0.20, 0.44)), n.smooth(n.noise(pos, 11, 8, 0.68), 0.38, 0.62))
soil = n.mix(n.math("MULTIPLY", ash, 0.85), soil, (0.19, 0.175, 0.165, 1))
wet = n.math("MULTIPLY", n.smooth(radius, 0.42, 0.62), n.smooth(n.noise(pos, 6, 5), 0.35, 0.6))
soil_shader = n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": soil, "Roughness": n.linear(wet, 0, 1, 0.95, 0.28),
    "Normal": n.add("ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.018}).outputs[0]}).outputs[0]
edge = n.math("ADD", snow_amount, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 28, 6, 0.6), 0.5), 0.55))
n.put(n.add("ShaderNodeMixShader", {0: n.smooth(edge, 0.24, 0.40), 1: soil_shader, 2: snow_shader(n, pos, True)}).outputs[0],
      out.inputs[0])
ground.data.materials.append(m)

m, n, out = new_material("snow")
n.put(snow_shader(n, n.position(), False), out.inputs[0])
snow_material = m


# --- Fire data ------------------------------------------------------------------------------------
# The files are 1/60 s apart, and one of the 201 steps in the loop is missing. Taking every second step
# runs through all of them in 201 frames at natural speed. The missing step is a blend of its neighbours.

LOOP = 201
VOXEL = 0.0088
FIRE_TURN = math.radians(180)  # turns a low side flame away from the camera
fire_files = sorted(glob.glob(os.path.join(assets, "fire_vdb", "*.vdb")))


def fire_file(frame, shift=0):
    step = (2 * (frame - 1) + shift) % LOOP
    if step < len(fire_files):
        return fire_files[step]
    path = os.path.join(here, "cache", "fire_missing_step.vdb")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        a, b = (vdb.read(fire_files[i], "flames") for i in (len(fire_files) - 1, 0))
        blend = a.deepCopy()
        blend.combine(b, lambda x, y: (x + y) / 2)
        vdb.write(path, [blend])
    return path


fire_scale = VOXEL / 12  # the files use 12 units for a voxel


def fire_place(x, y, z, turn, size):
    return (Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(fire_scale * size, 4)
            @ Matrix.Translation((60, 36, 0)))  # the middle of the flames, in the units of the file


# Two copies of the fire, half a loop apart and turned differently, make it fuller and hide the repetition.
FIRES = [(fire_place(0.0, 0.0, -0.045, FIRE_TURN, 1.08), 0),
         (fire_place(0.05, 0.05, -0.05, math.radians(75), 0.92), 100)]


def fire_layers(frame, fire_matrix, shift):
    """Position and strength of the light from low, middle and high flames."""
    g = vdb.read(fire_file(frame, shift), "flames")
    data = np.zeros((128, 128, 128), dtype=np.float32)
    g.copyToArray(data)
    data = np.clip(data, 0, 1.2) ** 1.5
    result = []
    for low, high in ((0, 26), (26, 44), (44, 128)):
        part = data[:, :, low:high]
        amount = float(part.sum())
        middle = [float((part.sum(axis=tuple(k for k in range(3) if k != axis)) * np.arange(part.shape[axis])).sum() / amount)
                  for axis in range(3)]
        middle[2] += low
        result.append((fire_matrix @ Vector(g.transform.indexToWorld(tuple(middle))), amount))
    return result


# --- Logs -----------------------------------------------------------------------------------------

def burnt_wood(name, color, normal, char_by_nature, grain=(1, 1, 1)):
    """A photographed log, charred and glowing where the fire is."""
    m, n, out = new_material(name)
    world = n.position()
    local = n.add("ShaderNodeTexCoord").outputs["Object"]
    base = n.image(color, color=True)
    wobble = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(world, 12, 6, 0.65), 0.5), 0.28)
    reach = n.math("ADD", n.vec("LENGTH", n.vec("MULTIPLY", n.vec("SUBTRACT", world, (0, 0, 0.12)), (1.0, 1.0, 0.75))), wobble)
    char = n.inverse(n.smooth(reach, 0.24, 0.38))
    scorch = n.inverse(n.smooth(reach, 0.28, 0.62))
    fine = n.noise(world, 170, 6, 0.7)
    if char_by_nature:
        base = n.mix(0.35, base, (0.008, 0.007, 0.006, 1))
    else:
        base = n.mix(0.62, base, (0.050, 0.032, 0.020, 1))  # old, weathered wood instead of fresh
        base = n.mix(n.math("MULTIPLY", scorch, 0.9), base, (0.022, 0.013, 0.008, 1))
        black = n.mix(n.smooth(fine, 0.45, 0.75), (0.007, 0.006, 0.006, 1), (0.045, 0.042, 0.040, 1))
        base = n.mix(char, base, black)
    # Charcoal splits into small blocks; the fire is seen in the gaps.
    warp = n.add("ShaderNodeTexNoise", {"Vector": local, "Scale": 22.0, "Detail": 4.0}).outputs["Color"]
    # Longer along the wood than across it, with small blocks in places, so that it does not look like dry mud.
    cells = n.vec("MULTIPLY", n.vec("ADD", local, n.vec("MULTIPLY", warp, (0.05, 0.05, 0.05))), grain)
    crack = n.add("ShaderNodeTexVoronoi", {"Vector": cells, "Scale": 62.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
    small = n.add("ShaderNodeTexVoronoi", {"Vector": cells, "Scale": 150.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
    crack = n.math("MINIMUM", crack, n.math("ADD", small, n.math("MULTIPLY", n.smooth(n.noise(local, 16, 3), 0.42, 0.58), 0.3)))
    open_crack = n.math("MULTIPLY", n.inverse(n.smooth(crack, 0.0, 0.13)), n.math("MULTIPLY", char, 0.4 if char_by_nature else 1.0))
    base = n.mix(open_crack, base, (0.002, 0.002, 0.002, 1))
    ash = n.math("MULTIPLY", n.inverse(n.smooth(reach, 0.10, 0.27)), n.smooth(n.noise(world, 30, 7, 0.72), 0.52, 0.66))
    base = n.mix(n.math("MULTIPLY", ash, 0.55), base, (0.27, 0.255, 0.245, 1))
    # Glow: in cracks and on undersides, only in the hottest patches.
    low = n.inverse(n.smooth(n.add("ShaderNodeSeparateXYZ", {0: world}).outputs["Z"], 0.05, 0.22))
    hot = n.inverse(n.smooth(reach, 0.10, 0.30))
    patch = n.smooth(n.noise(world, 14, 5, 0.65), 0.44, 0.66)
    under = n.inverse(n.smooth(n.up(), -0.7, 0.2))
    # Cracks glow only here and there, and mostly low down; an even net of them looks like lava.
    here_and_there = n.math("MULTIPLY", n.smooth(n.noise(world, 27, 4, 0.6), 0.48, 0.66), n.linear(low, 0, 1, 0.25, 1.0))
    in_crack = n.math("MULTIPLY", n.inverse(n.smooth(crack, 0.0, 0.045)), n.math("MULTIPLY", n.smooth(fine, 0.38, 0.66), here_and_there))
    face = n.math("MULTIPLY", n.math("MULTIPLY", under, low), n.smooth(fine, 0.40, 0.72))
    glow = n.math("MULTIPLY", n.math("MULTIPLY", hot, patch), n.math("ADD", n.math("MULTIPLY", in_crack, 0.8), n.math("MULTIPLY", face, 0.7)))
    glow_color = n.add("ShaderNodeBlackbody", {0: n.linear(glow, 0, 0.8, 1000, 1450)}).outputs[0]
    inputs = {"Base Color": base, "Roughness": 0.85, "Specular IOR Level": 0.2,
              "Emission Color": glow_color, "Emission Strength": n.math("MULTIPLY", glow, 5.0)}
    bump_height = n.math("SUBTRACT", n.math("MULTIPLY", fine, 0.25), open_crack)
    bump = {"Height": bump_height, "Strength": 0.8, "Distance": 0.005}
    if normal:
        bump["Normal"] = n.add("ShaderNodeNormalMap", {"Color": n.image(normal), "Strength": 1.0}).outputs[0]
    inputs["Normal"] = n.add("ShaderNodeBump", bump).outputs[0]
    n.put(n.add("ShaderNodeBsdfPrincipled", inputs).outputs[0], out.inputs[0])
    return m


pile, coal_source = append(os.path.join(assets, "campfire_hafemann.blend"), ["Logs", "Ground Pieces"])
wood_log, = append(os.path.join(assets, "Wood Log.blend"), ["Wood Log (Photoscanned)"])


def take(source, material, name):
    """A plain object with the downloaded mesh, without its modifiers, particles or parents."""
    mesh = source.data
    mesh.materials.clear()
    mesh.materials.append(material)
    mesh.shade_smooth()
    return mesh


image = bpy.data.images
pile_mesh = take(pile, burnt_wood("pile", image["Logs Color.jpg"], image["Logs Normal.jpg"], True), "pile")
wood_image = next(x for x in image if x.name.startswith("poly_0_MoY"))
wood_mesh = take(wood_log, burnt_wood("firewood", wood_image, None, False, (1, 0.45, 1)), "firewood")

logs = []
obj = link(bpy.data.objects.new("pile", pile_mesh))
obj.matrix_world = Matrix.Translation((0, 0, 0.0)) @ Matrix.Rotation(math.radians(8), 4, "Z") @ Matrix.Scale(1.32, 4) @ Matrix.Translation((0, 0, 0.05))
logs.append(obj)


ground_tree = BVHTree.FromObject(ground, bpy.context.evaluated_depsgraph_get())


def lay_log(mesh, axis, length, middle, heading, roll, tilts=(0,)):
    """Drop a log on what is below it. Of the given tilts, keep the one where both ends rest best."""
    co = mesh_points(mesh)
    centre = Vector(((co.max(0) + co.min(0)) / 2).tolist())
    scale = length / float(np.ptp(co, axis=0)[axis])
    to_x = {0: Matrix.Identity(4), 1: Matrix.Rotation(math.radians(-90), 4, "Z"), 2: Matrix.Rotation(math.radians(90), 4, "Y")}[axis]
    below = [bvh_of(logs), ground_tree]
    best = None
    for tilt in tilts:
        turn = (Matrix.Rotation(math.radians(heading), 4, "Z") @ Matrix.Rotation(math.radians(-tilt), 4, "Y")
                @ Matrix.Rotation(math.radians(roll), 4, "X") @ to_x @ Matrix.Scale(scale, 4) @ Matrix.Translation(-centre))
        start = Matrix.Translation((middle[0], middle[1], 1.2)) @ turn
        points = co[::3] @ np.array(start.to_3x3()).T + np.array(start.translation)
        along = Vector((math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0))
        gaps, sides = [], []
        for q in points:
            hits = [tree.ray_cast(Vector(q.tolist()), Vector((0, 0, -1)))[3] for tree in below]
            hits = [d for d in hits if d is not None]
            if hits:
                gaps.append(min(hits))
                sides.append((q[0] - middle[0]) * along.x + (q[1] - middle[1]) * along.y)
        gaps, sides = np.array(gaps), np.array(sides)
        drop = gaps.min()
        rest = (gaps[sides < -0.15 * length].min() - drop) + (gaps[sides > 0.15 * length].min() - drop)
        if best is None or rest < best[0]:
            best = (rest, Matrix.Translation((0, 0, -drop - 0.006)) @ start, tilt)
    print(f"log at {middle}: tilt {best[2]}, looser end {best[0] * 1000:.0f} mm above its support")
    obj = link(bpy.data.objects.new("log", mesh))
    obj.matrix_world = best[1]
    logs.append(obj)
    return obj


lean = range(-40, 41, 2)
lay_log(wood_mesh, 1, 0.50, (-0.30, -0.02), 12, 0, lean)
lay_log(wood_mesh, 1, 0.44, (0.30, -0.10), 160, 180, lean)


def dust_with_snow(material, low, high, amount):
    """Snow in the material itself, on what faces up, with an uneven edge."""
    n = Nodes(material.node_tree)
    out = next(x for x in material.node_tree.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
    old = out.inputs["Surface"].links[0].from_socket
    pos = n.position()
    rough = n.math("ADD", n.math("SUBTRACT", n.noise(pos, 11, 4, 0.6), 0.5), n.math("SUBTRACT", n.noise(pos, 70, 4, 0.7), 0.5))
    cover = n.math("MULTIPLY", n.smooth(n.math("ADD", n.up(), rough), low, high), amount)
    n.put(n.add("ShaderNodeMixShader", {0: cover, 1: old, 2: snow_shader(n, pos, False)}).outputs[0], out.inputs["Surface"])


# A scanned pile of firewood beside the fire. Its ground disc is hidden below the snow.
scan, = append(os.path.join(assets, "wood_pile.blend"), ["Pile of chopped wood"])
link(scan)
for modifier in scan.modifiers:
    if modifier.type == "MULTIRES":
        modifier.levels = min(modifier.total_levels, 2)
bpy.context.view_layer.update()
stack_mesh = bpy.data.meshes.new_from_object(scan.evaluated_get(bpy.context.evaluated_depsgraph_get()))
bpy.data.objects.remove(scan)
stack_mesh.shade_smooth()
co = mesh_points(stack_mesh)
print("firewood pile faces", len(stack_mesh.polygons), "size", np.ptp(co, axis=0), "lowest", np.percentile(co[:, 2], (0, 10, 25)))
dust_with_snow(stack_mesh.materials[0], 0.62, 0.95, 0.9)
stack = link(bpy.data.objects.new("firewood", stack_mesh))
middle = (co.max(0) + co.min(0)) / 2
STACK_SIZE = 1.45
stack.matrix_world = (Matrix.Translation((*STACK, ground_height(*STACK) - 0.11)) @ Matrix.Rotation(math.radians(-25), 4, "Z")
                      @ Matrix.Scale(STACK_SIZE, 4)
                      @ Matrix.Translation((-float(middle[0]), -float(middle[1]), -float(np.percentile(co[:, 2], 2)))))
spare = [stack]


# --- Embers and ash -------------------------------------------------------------------------------

def split_pieces(mesh, smallest):
    """The separate pieces of a mesh as their own meshes, centred, with their texture coordinates."""
    parent = list(range(len(mesh.vertices)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in mesh.edges:
        a, b = root(e.vertices[0]), root(e.vertices[1])
        if a != b:
            parent[a] = b
    groups = {}
    for f in mesh.polygons:
        groups.setdefault(root(f.vertices[0]), []).append(f)
    uv = mesh.uv_layers.active.data
    result = []
    for number in sorted(groups):
        faces = groups[number]
        used = sorted({i for f in faces for i in f.vertices})
        place = {v: k for k, v in enumerate(used)}
        co = np.array([mesh.vertices[i].co[:] for i in used])
        size = np.ptp(co, axis=0).max()
        if size < smallest:
            continue
        piece = bpy.data.meshes.new("coal")
        piece.from_pydata(((co - (co.max(0) + co.min(0)) / 2) / size).tolist(), [], [[place[i] for i in f.vertices] for f in faces])
        layer = piece.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", [c for f in faces for l in f.loop_indices for c in uv[l].uv])
        piece.shade_smooth()
        result.append(piece)
    return result


m, n, out = new_material("coal")
world = n.position()
radius = n.vec("LENGTH", n.vec("MULTIPLY", world, (0.9, 1.0, 0)))
heat = n.inverse(n.smooth(n.math("ADD", radius, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(world, 7, 3), 0.5), 0.35)), 0.12, 0.40))
one = n.add("ShaderNodeObjectInfo").outputs["Random"]
fine = n.noise(world, 95, 7, 0.7)
up = n.up()
low = n.inverse(n.smooth(up, -0.2, 0.85))
glow = n.math("MULTIPLY", heat, n.math("MULTIPLY", n.smooth(n.math("ADD", n.math("MULTIPLY", fine, 0.8), n.math("MULTIPLY", low, 0.4)), 0.42, 0.85),
                                       n.math("ADD", n.math("MULTIPLY", one, 0.9), 0.2)))
ash = n.math("MULTIPLY", n.smooth(up, 0.1, 0.8), n.smooth(n.noise(world, 42, 6, 0.7), 0.42, 0.62))
color = n.mix(0.5, n.image(image["Ground Pieces Color.jpg"], color=True), (0.010, 0.009, 0.008, 1))
color = n.mix(n.math("MULTIPLY", ash, 0.8), color, (0.30, 0.285, 0.27, 1))
normal = n.add("ShaderNodeNormalMap", {"Color": n.image(image["Ground Pieces Normal.jpg"])}).outputs[0]
n.put(n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": color, "Roughness": 0.88, "Specular IOR Level": 0.2,
    "Normal": n.add("ShaderNodeBump", {"Height": fine, "Strength": 0.8, "Distance": 0.004, "Normal": normal}).outputs[0],
    "Emission Color": n.add("ShaderNodeBlackbody", {0: n.linear(glow, 0, 0.9, 1000, 1500)}).outputs[0],
    "Emission Strength": n.math("MULTIPLY", n.math("POWER", glow, 1.6), 6.0)}).outputs[0], out.inputs[0])
coals = split_pieces(coal_source.data, 0.016)
for piece in coals:
    piece.materials.append(m)
rng = random.Random(11)
for i in range(2400):
    size = 0.007 + 0.050 * rng.random() ** 3.0
    angle, r = rng.uniform(0, 2 * math.pi), (0.58 - 4.0 * size) * rng.random() ** 0.62
    x, y = r * math.cos(angle) * 1.08, r * math.sin(angle)
    heap = 0.050 * max(0, 1 - (r / 0.40) ** 2)
    obj = link(bpy.data.objects.new(f"coal{i:04d}", rng.choice(coals)))
    obj.location = (x, y, ground_height(x, y) + heap * rng.uniform(0.3, 1) + size * 0.18)
    obj.rotation_euler = (rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(0, 6.28))
    obj.scale = (size, size, size * rng.uniform(0.9, 1.5))


# --- Stones ---------------------------------------------------------------------------------------

def granite(name, color, normal):
    """The photographed stone in a common grey, with soot on the side towards the fire."""
    m, n, out = new_material(name)
    pos = n.position()
    photo = n.image(color, color=True)
    grey = n.add("ShaderNodeHueSaturation", {"Saturation": 0.22, "Value": 0.62, "Color": photo}).outputs[0]
    grey = n.mix(0.25, grey, (0.13, 0.135, 0.14, 1))
    tint = n.linear(n.add("ShaderNodeObjectInfo").outputs["Random"], 0, 1, 0.75, 1.15)
    grey = n.vec("SCALE", grey)
    grey.node.inputs["Scale"].default_value = 1.0
    n.put(tint, grey.node.inputs["Scale"])
    flat = n.vec("MULTIPLY", pos, (1, 1, 0))
    facing = n.vec("DOT_PRODUCT", n.vec("NORMALIZE", flat), n.add("ShaderNodeNewGeometry").outputs["Normal"])
    rough = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 20, 6, 0.65), 0.5), 1.1)
    soot = n.math("MULTIPLY", n.inverse(n.smooth(n.math("ADD", facing, rough), -0.65, 0.25)), 0.88)
    base = n.mix(soot, grey, (0.012, 0.010, 0.009, 1))
    n.put(n.add("ShaderNodeBsdfPrincipled", {
        "Base Color": base, "Roughness": 0.8, "Specular IOR Level": 0.3,
        "Normal": n.add("ShaderNodeNormalMap", {"Color": n.image(normal), "Strength": 1.0}).outputs[0]}).outputs[0], out.inputs[0])
    return m


rocks = []
for file, name, color, normal in (("Photoscanned Rock 01", "Rock 01", "rock 01_color", "rock 01_normal"),
                                  ("Photoscanned Rock 02", "Little rock", "Little rock_d", "Little rock_n"),
                                  ("Photoscanned Rock 03", "Rock 03", "rock 03_d", "rock 03_n")):
    rock, = append(os.path.join(assets, file + ".blend"), [name])
    rocks.append(take(rock, granite(name, image[color], image[normal]), name))

# angle, radius, rock, width, turn, mirrored, tilt. Set by hand: a loose ring with uneven gaps.
STONES = [(-96, 0.63, 2, 0.27, 10, 0, 3), (-66, 0.65, 1, 0.24, -60, 1, -4), (-37, 0.62, 0, 0.25, 200, 0, 0),
          (-6, 0.66, 2, 0.32, 100, 1, 4), (24, 0.63, 1, 0.20, 130, 0, 0), (52, 0.66, 0, 0.30, 80, 1, -5),
          (86, 0.64, 2, 0.25, 215, 0, 0), (118, 0.65, 0, 0.23, 310, 0, 4), (150, 0.64, 1, 0.28, 30, 1, 0),
          (180, 0.67, 0, 0.32, 140, 0, -3), (211, 0.62, 2, 0.21, 300, 1, 0), (237, 0.66, 0, 0.19, 20, 1, 5)]
stones = []
for angle, r, kind, width, turn, mirrored, tilt in STONES:
    co = mesh_points(rocks[kind])
    size = np.ptp(co, axis=0)
    s = width / float(size[:2].max())
    x, y = r * math.cos(math.radians(angle)), r * math.sin(math.radians(angle))
    middle = (co.max(0) + co.min(0)) / 2
    base = Matrix.Translation((-float(middle[0]), -float(middle[1]), -float(co[:, 2].min())))
    obj = link(bpy.data.objects.new("stone", rocks[kind]))
    obj.matrix_world = (Matrix.Translation((x, y, ground_height(x * 0.85, y * 0.85) - 0.16 * float(size[2]) * s - 0.012))
                        @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Rotation(math.radians(tilt), 4, "X")
                        @ Matrix.Diagonal((-s if mirrored else s, s, s, 1)) @ base)
    stones.append(obj)


# --- Snow caps, made with Geometry Nodes ----------------------------------------------------------

def add_snow_caps(objects, name, inner, density=90000.0, thick=0.013, voxel=0.0045):
    """Snow on the upward faces that are further than `inner` metres from the fire."""
    verts, faces = [], []
    for o in objects:
        flip = o.matrix_world.determinant() < 0
        base = len(verts)
        verts += [(o.matrix_world @ v.co)[:] for v in o.data.vertices]
        faces += [[base + i for i in (reversed(f.vertices) if flip else f.vertices)] for f in o.data.polygons]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = link(bpy.data.objects.new(name, mesh))
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = Nodes(tree)
    pos = n.add("GeometryNodeInputPosition").outputs[0]
    up = n.add("ShaderNodeSeparateXYZ", {0: n.add("GeometryNodeInputNormal").outputs[0]}).outputs["Z"]
    far = n.vec("LENGTH", n.vec("MULTIPLY", pos, (1, 1, 0)))
    ragged = n.math("SUBTRACT", n.noise(pos, 7, 2, 0.5), 0.5)
    cover = n.math("MULTIPLY", n.smooth(n.math("ADD", up, n.math("MULTIPLY", ragged, 0.5)), 0.60, 0.86),
                   n.smooth(n.math("ADD", far, n.math("MULTIPLY", ragged, 0.22)), inner, inner + 0.05))
    points = n.add("GeometryNodeDistributePointsOnFaces", {
        "Mesh": n.add("GeometryNodeStoreNamedAttribute", {
            "Geometry": n.add("NodeGroupInput").outputs[0], "Name": "cover", "Value": cover}, data_type="FLOAT", domain="POINT").outputs[0],
        "Density": n.math("MULTIPLY", n.math("GREATER_THAN", cover, 0.12), density), "Seed": 3})
    # Thick in the middle and thin towards the edges.
    at_point = n.add("GeometryNodeInputNamedAttribute", {"Name": "cover"}, data_type="FLOAT").outputs[0]
    radius = n.math("MULTIPLY", n.linear(at_point, 0, 1, 0.35, 1.0),
                    n.linear(n.noise(pos, 9, 3), 0.3, 0.7, thick * 0.8, thick * 1.5))
    volume = n.add("GeometryNodePointsToVolume", {"Points": points.outputs["Points"], "Density": 1.0, "Radius": radius})
    volume.inputs["Resolution Mode"].default_value = "Size"
    volume.inputs["Voxel Size"].default_value = voxel
    surface = n.add("GeometryNodeVolumeToMesh", {"Volume": volume.outputs[0], "Threshold": 0.1})
    blur = n.add("GeometryNodeBlurAttribute", data_type="FLOAT_VECTOR")
    vector_in = next(s for s in blur.inputs if s.type == "VECTOR")
    n.put(n.add("GeometryNodeInputPosition").outputs[0], vector_in)
    blur.inputs["Iterations"].default_value = 5
    rounded = n.add("GeometryNodeSetPosition", {"Geometry": surface.outputs[0],
                                                "Position": next(s for s in blur.outputs if s.type == "VECTOR")})
    lumps = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 32, 3), 0.5), 0.014),
                   n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 120, 3), 0.5), 0.005))
    push = n.vec("SCALE", n.add("GeometryNodeInputNormal").outputs[0])
    n.put(n.math("MULTIPLY", lumps, thick / 0.014), push.node.inputs["Scale"])
    lumpy = n.add("GeometryNodeSetPosition", {"Geometry": rounded.outputs[0], "Offset": push})
    smooth = n.add("GeometryNodeSetShadeSmooth", {0: lumpy.outputs[0]})
    coated = n.add("GeometryNodeSetMaterial", {"Geometry": smooth.outputs[0], "Material": snow_material})
    n.put(coated.outputs[0], n.add("NodeGroupOutput").inputs[0])
    obj.modifiers.new("snow", "NODES").node_group = tree
    count = len(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    print(name, "faces", count)
    if not count:
        raise RuntimeError(f"No snow was made for {name}")


# No snow on the stones: this near the fire it has melted.
bpy.context.view_layer.update()
add_snow_caps(spare, "log_snow", 0.8, density=150000.0, thick=0.008, voxel=0.0035)


# --- Forest and sky -------------------------------------------------------------------------------

firs = [o.data for o in append(os.path.join(shared, "fir", "fir.blend"), [f"fir_sapling_medium_{c}_LOD0" for c in "abc"])]
for material in {x for mesh in firs for x in mesh.materials}:
    n = Nodes(material.node_tree)
    out = next(x for x in material.node_tree.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
    old = out.inputs["Surface"].links[0].from_socket
    rough = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(n.position(), 9, 4, 0.6), 0.5), 0.8)
    cover = n.math("MULTIPLY", n.smooth(n.math("ADD", n.up(), rough), 0.25, 0.75), 0.75)
    white = n.add("ShaderNodeBsdfPrincipled", {"Base Color": (0.70, 0.76, 0.85, 1), "Roughness": 0.8})
    n.put(n.add("ShaderNodeMixShader", {0: cover, 1: old, 2: white.outputs[0]}).outputs[0], out.inputs["Surface"])
rng = random.Random(23)
trees = []


def plant(x, y, scale):
    if any(math.hypot(x - a, y - b) < 1.5 * scale + 0.4 for a, b in trees):
        return
    trees.append((x, y))
    obj = link(bpy.data.objects.new("fir", rng.choice(firs)))
    obj.location = (x, y, ground_height(x, y) - 0.15)
    obj.rotation_euler = (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), rng.uniform(0, 6.28))
    obj.scale = (scale * 0.8, scale * 0.8, scale * rng.uniform(1.0, 1.25))


for _ in range(26):  # nearer trees frame the picture on both sides
    y = rng.uniform(8, 15)
    plant(rng.choice((-1, 1)) * rng.uniform(0.27, 0.62) * (y + 4.3), y, rng.uniform(0.40, 0.72))
for _ in range(170):  # the edge of the forest further away
    y = rng.uniform(20, 42)
    plant(rng.uniform(-0.6, 0.6) * (y + 5), y, rng.uniform(0.38, 0.72))

sky = scene.world or bpy.data.worlds.new("night")
scene.world = sky
sky.node_tree.nodes.clear()
n = Nodes(sky.node_tree)
rise = n.add("ShaderNodeSeparateXYZ", {0: n.add("ShaderNodeTexCoord").outputs["Generated"]}).outputs["Z"]
color = n.mix(n.smooth(rise, -0.02, 0.35), (0.050, 0.085, 0.165, 1), (0.014, 0.027, 0.075, 1))
n.put(n.add("ShaderNodeBackground", {"Color": color, "Strength": 0.17}).outputs[0], n.add("ShaderNodeOutputWorld").inputs[0])

moon = link(bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN")))
moon.data.energy = 0.045
moon.data.color = (0.45, 0.65, 1.0)
moon.data.angle = 0.03
moon.rotation_euler = (math.radians(-62), 0, math.radians(-40))  # from behind, on the right

m, n, out = new_material("star")
n.put(n.add("ShaderNodeEmission", {"Color": (0.75, 0.85, 1.0, 1), "Strength": n.linear(
    n.add("ShaderNodeObjectInfo").outputs["Random"], 0, 1, 0.5, 4.0)}).outputs[0], out.inputs[0])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
star = bpy.context.object.data
bpy.data.objects.remove(bpy.context.object)
star.materials.append(m)
rng = random.Random(5)
for i in range(110):
    side, rise = math.radians(rng.uniform(-28, 28)), math.radians(rng.uniform(3, 14))
    obj = link(bpy.data.objects.new(f"star{i:03d}", star))
    obj.location = Vector((math.sin(side) * math.cos(rise), math.cos(side) * math.cos(rise), math.sin(rise))) * 90
    obj.scale = [0.016 + 0.022 * rng.random() ** 3] * 3
    obj.visible_diffuse = obj.visible_glossy = obj.visible_shadow = False


# --- Flames ---------------------------------------------------------------------------------------

m, n, out = new_material("flames")
heat = n.attribute("flames")
color = n.add("ShaderNodeBlackbody", {0: n.linear(n.math("POWER", n.math("MINIMUM", heat, 1.2), 0.6), 0.1, 1.05, 1080, 1900)}).outputs[0]
body = n.math("POWER", n.smooth(heat, 0.04, 1.1), 1.25)
n.put(n.add("ShaderNodeEmission", {"Color": color, "Strength": n.math("MULTIPLY", body, 60.0)}).outputs[0], out.inputs["Volume"])
m.cycles.volume_interpolation = "CUBIC"
volumes = []
for matrix, shift in FIRES:
    volume = bpy.data.volumes.new("flames")
    volume.filepath = fire_file(frames[0], shift)
    volume.render.space = "WORLD"  # strength per metre, whatever the scale of the file
    volume.materials.append(m)
    flames = link(bpy.data.objects.new("flames", volume))
    flames.matrix_world = matrix
    # Hidden lamps give the light, because light from a volume is noisy. They follow the flames of each frame.
    flames.visible_diffuse = flames.visible_glossy = flames.visible_shadow = False
    volumes.append(volume)

lamps = []
for i, size in enumerate((0.12, 0.13, 0.12)):
    lamp = link(bpy.data.objects.new(f"firelight{i}", bpy.data.lights.new(f"firelight{i}", "POINT")))
    lamp.data.color = (1.0, 0.70, 0.49)  # clearly paler than the flames, or the snow looks like sand
    lamp.data.shadow_soft_size = size
    lamp.visible_camera = False
    lamps.append(lamp)
    if PRESETS[args.preset][0] != "CYCLES":
        continue
    # A lamp is a point but a fire is wide, so soften the light on things right next to it. Only Cycles can.
    if not lamp.data.node_tree:
        lamp.data.use_nodes = True
    n = Nodes(lamp.data.node_tree)
    falloff = n.add("ShaderNodeLightFalloff", {"Strength": 1.0, "Smooth": 0.45}).outputs["Quadratic"]
    n.put(falloff, next(x for x in lamp.data.node_tree.nodes if x.type == "EMISSION").inputs["Strength"])
LIGHT = 68.0# watts for an average fire
AVERAGE = 5300.0  # sum of fire_layers for an average frame


# --- Sparks: each rises along a wavy path, fades out, and repeats exactly with the fire -------------

m, n, out = new_material("spark")
n.put(n.add("ShaderNodeEmission", {"Color": (1.0, 0.27, 0.04, 1), "Strength": 9.0}).outputs[0], out.inputs[0])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
spark_mesh = bpy.context.object.data
bpy.data.objects.remove(bpy.context.object)
spark_mesh.materials.append(m)
rng = random.Random(31)
sparks = []
for i in range(26):
    obj = link(bpy.data.objects.new(f"spark{i:02d}", spark_mesh))
    obj.visible_diffuse = obj.visible_glossy = obj.visible_shadow = False
    sparks.append((obj, rng.uniform(0, LOOP), rng.uniform(35, 75), rng.uniform(0, 6.28), 0.17 * math.sqrt(rng.random()),
                   rng.uniform(0.4, 1.3), rng.uniform(0.0011, 0.0021), rng.uniform(0, 100)))


def spark_at(frame, spark):
    obj, born, life, angle, r, top, size, seed = spark
    age = ((frame - born) % LOOP) / life
    if age >= 1:
        return None
    x = r * math.cos(angle) + 0.45 * age * noise.noise(Vector((seed, age * 2.4, 0)))
    y = r * math.sin(angle) + 0.45 * age * noise.noise(Vector((seed, age * 2.4, 9)))
    return Vector((x, y, 0.12 + top * age ** 0.85)), size * min(1, age * 8) * (1 - age ** 3)


def move_sparks(frame):
    for spark in sparks:
        obj, now, before = spark[0], spark_at(frame, spark), spark_at(frame - 0.4, spark)
        obj.hide_render = now is None or before is None or now[1] < 1e-5
        if obj.hide_render:
            continue
        way = now[0] - before[0]  # a short streak, as a camera would see it
        obj.matrix_world = (Matrix.Translation((now[0] + before[0]) / 2) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()
                            @ Matrix.Diagonal((now[1], now[1], max(way.length / 2, now[1]), 1)))


def set_fire(frame):
    move_sparks(frame)
    for volume, (_, shift) in zip(volumes, FIRES):
        volume.filepath = fire_file(frame, shift)
    pairs = zip(*(fire_layers(frame, matrix, shift) for matrix, shift in FIRES))
    layers = [((a * wa + b * wb) / (wa + wb), (wa + wb) / 2) for (a, wa), (b, wb) in pairs]
    print("fire amounts", [round(a) for _, a in layers], "total", round(sum(a for _, a in layers)))
    # Real flames wrap around the logs. Lamps inside the pile would be shut in, so they sit in front and above.
    for lamp, (place, amount), shift, share in zip(lamps, layers, ((0, -0.26, 0.10), (0, -0.10, 0.20), (0, 0, 0.12)), (0.3, 1.1, 1.6)):
        lamp.location = place + Vector(shift)
        lamp.data.energy = LIGHT * share * amount / AVERAGE


# Low light from the side shows every fault in the snow.
side_lamp = link(bpy.data.objects.new("side", bpy.data.lights.new("side", "POINT")))
side_lamp.location, side_lamp.data.energy = (-2.6, -0.6, 0.45), 160
side_lamp.data.color, side_lamp.data.shadow_soft_size = (1.0, 0.70, 0.49), 0.12
side_lamp.hide_render = True


def set_light(light):
    """After set_fire, which decides which sparks are seen."""
    side_lamp.hide_render = light != "side"
    for obj in scene.objects:
        if obj.name.startswith(("flames", "firelight", "coal", "pile")) or obj in logs[:3]:
            obj.hide_render = light != "fire"
        elif obj.name.startswith("spark") and light != "fire":
            obj.hide_render = True


# --- Camera and render settings -------------------------------------------------------------------

camera = link(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
camera.location = (0.0, -4.3, 0.80)


def point_camera(close):
    aim = Vector((0.0, 0.0, 0.26 if close else 0.47))
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 100 if close else 40


camera.data.clip_end = 500
camera.data.dof.use_dof = True
camera.data.dof.focus_distance = 4.15
camera.data.dof.aperture_fstop = 8  # the grain of the nearest snow must stay visible
scene.camera = camera

engine, width, height, samples = PRESETS[args.preset]
samples = args.samples or samples
if engine == "CYCLES":
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device = "GPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_use_gpu = True
    c.denoising_prefilter = "ACCURATE"  # keeps the grain of the snow
    c.max_bounces = 5
    c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces = 3, 2, 1, 0
    c.transparent_max_bounces = 16
    c.sample_clamp_indirect = 4
    c.caustics_reflective = c.caustics_refractive = False
    c.volume_biased = True  # plain ray marching: smoother for flames that only emit
else:
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = next((e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in engines), "BLENDER_EEVEE")
    scene.eevee.taa_render_samples = samples
scene.render.use_persistent_data = engine == "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.render.resolution_percentage = 100
if args.part:
    r = scene.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = args.part
scene.render.fps = 30
scene.view_settings.view_transform = "Standard"  # AgX turns the edges of the flames pink
scene.render.image_settings.file_format = "PNG"
print(f"Scene built in {time.time() - started:.1f} s")

if args.review:
    os.makedirs(review, exist_ok=True)
    used = [int(x) for f in os.listdir(review) for x in re.findall(r"^fix_(\d+)", f)]
    number = max(used, default=0) + 1
    wanted = [(frame, light) for frame in frames for light in args.light]
    jobs = [(frame, os.path.join(review, f"fix_{number + i:02d}.png"), False, light) for i, (frame, light) in enumerate(wanted)]
    if args.close:
        jobs.append((frames[0], os.path.join(review, f"fix_{number:02d}_close.png"), True, args.light[0]))
else:
    folder = os.path.abspath(args.out)
    os.makedirs(folder, exist_ok=True)
    jobs = [(frame, os.path.join(folder, f"{frame:04d}.png"), args.close, args.light[0]) for frame in frames]
for frame, path, close, light in jobs:
    if os.path.exists(path):
        print("exists", path)
        continue
    set_fire(frame)
    set_light(light)
    point_camera(close)
    if args.review and close:
        scene.cycles.samples = samples // 2  # the close-up is only for judging details
        scene.render.resolution_percentage = 75
    scene.render.filepath = path
    start = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"Frame {frame}: {time.time() - start:.1f} s")
