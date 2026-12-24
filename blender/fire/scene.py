"""Campfire in the snow, for fire_far.mp4. Run sim.py first.

./tools/win/blender.ps1 blender/fire/scene.py --cache still --frames 40 --samples 96 --scale 50
Frames go to blender/fire/out/<name>/0040.png. Frames that already exist are skipped.
"""
import argparse
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(os.path.dirname(here), "assets")
sys.path.insert(0, here)
import logs  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--cache", default="still")
p.add_argument("--frames", type=int, nargs="+", default=[40])
p.add_argument("--samples", type=int, default=96)
p.add_argument("--scale", type=int, default=50)
p.add_argument("--name", default="still")
p.add_argument("--flame", type=float, default=1.0)
p.add_argument("--exposure", type=float, default=0.0)
p.add_argument("--close", action="store_true")
p.add_argument("--view",default="Standard",choices=["AgX", "Standard", "Filmic"])
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
rng = random.Random(11)


# --- Small helpers for shader nodes ---------------------------------------------------------------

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

    def math(self, operation, a, b=0.0, clamp=False):
        n = self.add("ShaderNodeMath", {0: a, 1: b}, operation=operation, use_clamp=clamp)
        return n.outputs[0]

    def smooth(self, value, low, high):
        n = self.add("ShaderNodeMapRange", {"Value": value, "From Min": low, "From Max": high},
                     interpolation_type="SMOOTHSTEP")
        return n.outputs["Result"]

    def mix(self, factor, a, b):
        n = self.add("ShaderNodeMix", data_type="RGBA")
        self.put(factor, n.inputs[0])
        self.put(a, n.inputs[6])
        self.put(b, n.inputs[7])
        return n.outputs[2]

    def noise(self, vector, scale, detail=4.0, rough=0.55):
        n = self.add("ShaderNodeTexNoise", {"Vector": vector, "Scale": scale, "Detail": detail, "Roughness": rough})
        return n.outputs[0]

    def image(self, path, vector, color=False, blend=0.0):
        img = bpy.data.images.load(path, check_existing=True)
        if not color:
            img.colorspace_settings.name = "Non-Color"
        n = self.add("ShaderNodeTexImage", {"Vector": vector}, image=img)
        if blend:
            n.projection, n.projection_blend = "BOX", blend
        return n.outputs["Color"]

    def attribute(self, name):
        return self.add("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    n = Nodes(m.node_tree)
    return m, n, n.add("ShaderNodeOutputMaterial")


def link(obj):
    scene.collection.objects.link(obj)
    return obj


# --- Ground ---------------------------------------------------------------------------------------

def pit(x, y):
    """0 inside the melted fire pit, 1 on the untouched snow."""
    r = math.hypot(x, y * 1.08)
    r += 0.07 * noise.noise(Vector((x * 3.1, y * 3.1, 4))) + 0.025 * noise.noise(Vector((x * 11, y * 11, 8)))
    t = min(max((r - 0.60) / 0.17, 0), 1)
    return t * t * (3 - 2 * t)


def ground_height(x, y):
    far = math.hypot(x, y)
    snow = 0.085 + 0.055 * noise.noise(Vector((x * 0.9, y * 0.9, 1))) + 0.018 * noise.noise(Vector((x * 3.3, y * 3.3, 2)))
    snow += 0.0045 * noise.noise(Vector((x * 17, y * 17, 3)))
    snow += 0.20 * noise.noise(Vector((x * 0.25, y * 0.25, 9))) * min(far / 5, 1)
    dirt = 0.012 * noise.noise(Vector((x * 9, y * 9, 5))) + 0.007 * noise.noise(Vector((x * 34, y * 34, 6)))
    k = pit(x, y)
    return dirt * (1 - k) + snow * k


def grid(name, size, steps, power):
    """A square grid with its points packed close to the fire."""
    t = np.linspace(-1, 1, steps)
    line = np.sign(t) * np.abs(t) ** power * size
    verts = [(x, y, ground_height(x, y)) for y in line for x in line]
    faces = [(j * steps + i, j * steps + i + 1, (j + 1) * steps + i + 1, (j + 1) * steps + i)
             for j in range(steps - 1) for i in range(steps - 1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.shade_smooth()
    values = np.array([pit(v[0], v[1]) for v in verts], dtype=np.float32)
    mesh.attributes.new("snow", "FLOAT", "POINT").data.foreach_set("value", values)
    return link(bpy.data.objects.new(name, mesh))


ground = grid("ground", 16.0, 620, 2.6)
m, n, out = new_material("ground")
pos = n.add("ShaderNodeNewGeometry").outputs["Position"]
tex = os.path.join(assets, "textures")
snow_uv = n.add("ShaderNodeMapping", {"Vector": pos, "Scale": (0.9, 0.9, 0.9)}).outputs[0]
snow_bump = n.add("ShaderNodeBump", {"Height": n.image(os.path.join(tex, "snow_02_disp_2k.jpg"), snow_uv, blend=0.3),
                                    "Strength": 0.9, "Distance": 0.05}).outputs[0]
grain = n.add("ShaderNodeBump", {"Height": n.noise(pos, 420, 3), "Strength": 0.35, "Distance": 0.002,
                                 "Normal": snow_bump}).outputs[0]
snow = n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": (0.86, 0.89, 0.93, 1), "Roughness": 0.62, "Normal": grain,
    "Subsurface Weight": 0.35, "Subsurface Radius": (0.02, 0.026, 0.034), "Subsurface Scale": 1.0,
    "Specular IOR Level": 0.3})
soil_height = n.noise(pos, 38, 8, 0.7)
soil_bump = n.add("ShaderNodeBump", {"Height": soil_height, "Strength": 1.0, "Distance": 0.02}).outputs[0]
# Pale ash drifts over black soil, with charcoal crumbs and grit in both.
ash = n.smooth(n.noise(pos, 8, 9, 0.68), 0.44, 0.62)
soil_color = n.mix(ash, (0.016, 0.012, 0.010, 1), (0.20, 0.185, 0.17, 1))
soil_color = n.mix(n.smooth(n.noise(pos, 130, 4, 0.7), 0.52, 0.62), soil_color, (0.007, 0.006, 0.006, 1))
soil_color = n.mix(n.math("MULTIPLY", n.smooth(n.noise(pos, 210, 3), 0.62, 0.70), 0.6), soil_color, (0.30, 0.27, 0.24, 1))
soil = n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": soil_color, "Roughness": 0.95, "Normal": soil_bump, "Specular IOR Level": 0.15})
edge = n.smooth(n.math("ADD", n.attribute("snow"), n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 30, 5), 0.5), 0.5)),
                0.28, 0.45)
n.put(n.add("ShaderNodeMixShader", {0: edge, 1: soil.outputs[0], 2: snow.outputs[0]}).outputs[0], out.inputs[0])
ground.data.materials.append(m)


# --- Wood -----------------------------------------------------------------------------------------

m, n, out = new_material("wood")
world = n.add("ShaderNodeNewGeometry").outputs["Position"]
uv = n.add("ShaderNodeTexCoord").outputs["UV"]
local = n.add("ShaderNodeTexCoord").outputs["Object"]
bark_uv = n.add("ShaderNodeMapping", {"Vector": uv, "Scale": (3.4, 3.4, 1)}).outputs[0]
bark = n.attribute("bark")
bark_color = n.image(os.path.join(tex, "pine_bark_diff_2k.jpg"), bark_uv, color=True)
stretched = n.add("ShaderNodeMapping", {"Vector": local, "Scale": (2.5, 70, 70)}).outputs[0]
grain = n.noise(stretched, 1.6, 7, 0.65)
wood_color = n.mix(n.smooth(grain, 0.3, 0.7), (0.20, 0.105, 0.045, 1), (0.52, 0.33, 0.17, 1))
wood_color = n.mix(n.math("MULTIPLY", n.smooth(n.noise(local, 9, 5), 0.45, 0.7), 0.45), wood_color, (0.27, 0.15, 0.075, 1))
# Long drying cracks follow the grain on bare wood.
long_noise = n.noise(n.add("ShaderNodeMapping", {"Vector": local, "Scale": (1.6, 24, 24)}).outputs[0], 1.0, 3)
check = n.math("SUBTRACT", 1.0, n.smooth(n.math("ABSOLUTE", n.math("SUBTRACT", long_noise, 0.5)), 0.004, 0.022))
# Sawn ends: growth rings, darker heartwood, and cracks that run out from the middle.
endcut = n.smooth(n.attribute("endcut"), 0.4, 0.9)
across = n.add("ShaderNodeVectorMath", {0: local, 1: (0, 1, 1)}, operation="MULTIPLY").outputs[0]
from_pith = n.add("ShaderNodeVectorMath", {0: across}, operation="LENGTH").outputs["Value"]
wavy = n.math("ADD", from_pith, n.math("MULTIPLY", n.noise(across, 22, 3), 0.012))
rings = n.math("ADD", n.math("MULTIPLY", n.math("SINE", n.math("MULTIPLY", wavy, 1700.0)), 0.5), 0.5)
end_color = n.mix(n.smooth(rings, 0.35, 1.0), (0.50, 0.32, 0.165, 1), (0.33, 0.185, 0.085, 1))
end_color = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(wavy, 0.028, 0.046)), 0.45), end_color, (0.22, 0.10, 0.045, 1))
direction = n.add("ShaderNodeVectorMath", {0: across}, operation="NORMALIZE").outputs[0]
# Only a few cracks, a different set on each log, slightly crooked and fading out before the bark.
log_shift = n.add("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", n.add("ShaderNodeObjectInfo").outputs["Random"], 40.0)}).outputs[0]
crooked = n.add("ShaderNodeTexNoise", {"Vector": across, "Scale": 45.0, "Detail": 3.0}).outputs["Color"]
crooked = n.add("ShaderNodeVectorMath", {0: crooked, 1: (0.22, 0.22, 0.22)}, operation="MULTIPLY").outputs[0]
direction = n.add("ShaderNodeVectorMath", {0: direction, 1: crooked}, operation="ADD").outputs[0]
direction = n.add("ShaderNodeVectorMath", {0: direction, 1: log_shift}, operation="ADD").outputs[0]
spoke = n.math("ABSOLUTE", n.math("SUBTRACT", n.noise(direction, 1.15, 1), 0.5))
spoke = n.math("SUBTRACT", 1.0, n.smooth(spoke, 0.002, 0.012))
spoke = n.math("MULTIPLY", spoke, n.math("SUBTRACT", 1.0, n.smooth(n.math("ADD", from_pith, n.math("MULTIPLY", n.noise(direction, 4, 1), 0.03)), 0.045, 0.070)))
wood_color = n.mix(endcut, wood_color, end_color)
split_open = n.add("ShaderNodeMix", {0: endcut, 2: check, 3: spoke}, data_type="FLOAT").outputs[0]
split_open = n.math("MULTIPLY", split_open, n.math("SUBTRACT", 1.0, bark))
wood_color = n.mix(split_open, wood_color, (0.025, 0.014, 0.008, 1))
base = n.mix(bark, wood_color, bark_color)
# Charring grows towards the middle of the fire and has an uneven edge.
centre = n.add("ShaderNodeVectorMath", {0: world, 1: (0, 0, 0.17)}, operation="SUBTRACT").outputs[0]
centre = n.add("ShaderNodeVectorMath", {0: centre, 1: (1.0, 1.15, 0.85)}, operation="MULTIPLY").outputs[0]
distance = n.add("ShaderNodeVectorMath", {0: centre}, operation="LENGTH").outputs["Value"]
wobble = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(world, 13, 6, 0.65), 0.5), 0.26)
reach = n.math("ADD", distance, wobble)
char = n.math("SUBTRACT", 1.0, n.smooth(reach, 0.30, 0.42))
scorch = n.math("SUBTRACT", 1.0, n.smooth(reach, 0.32, 0.58))
base = n.mix(n.math("MULTIPLY", scorch, 0.85), base, (0.030, 0.017, 0.010, 1))
# Burnt wood cracks into blocks. The blocks are longer along the log than across it.
blocks = n.add("ShaderNodeMapping", {"Vector": local, "Scale": (30, 62, 62)}).outputs[0]
warp = n.add("ShaderNodeTexNoise", {"Vector": blocks, "Scale": 0.55, "Detail": 5.0}).outputs["Color"]
warp = n.add("ShaderNodeVectorMath", {0: warp, 1: (1.9, 1.9, 1.9)}, operation="MULTIPLY").outputs[0]
blocks = n.add("ShaderNodeVectorMath", {0: blocks, 1: warp}, operation="ADD").outputs[0]
# Large blocks with smaller ones in places, so that the pattern does not look repeated.
large = n.add("ShaderNodeTexVoronoi", {"Vector": blocks, "Scale": 0.75}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
small = n.add("ShaderNodeTexVoronoi", {"Vector": blocks, "Scale": 2.1}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
small = n.math("ADD", small, n.math("MULTIPLY", n.smooth(n.noise(local, 11, 3), 0.42, 0.58), 0.3))
crack = n.math("MINIMUM", large, small)
crack_open = n.smooth(crack, 0.0, 0.13)
fine = n.noise(world, 160, 6, 0.7)
base = n.mix(char, base, n.mix(n.smooth(fine, 0.45, 0.75), (0.010, 0.009, 0.008, 1), (0.060, 0.055, 0.052, 1)))
base = n.mix(n.math("MULTIPLY", char, n.math("SUBTRACT", 1.0, crack_open)), base, (0.002, 0.002, 0.002, 1))
# Grey ash sits on the most burnt upper faces.
up = n.add("ShaderNodeSeparateXYZ", {0: n.add("ShaderNodeNewGeometry").outputs["Normal"]}).outputs["Z"]
ash = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(reach, 0.12, 0.27)), n.smooth(n.noise(world, 34, 6, 0.7), 0.5, 0.66))
base = n.mix(n.math("MULTIPLY", ash, 0.7), base, (0.30, 0.28, 0.265, 1))
bark_height = n.math("MULTIPLY", n.image(os.path.join(tex, "pine_bark_disp_2k.jpg"), bark_uv), bark)
height = n.math("ADD", bark_height, n.math("MULTIPLY", grain, n.math("SUBTRACT", 1.0, bark)))
height = n.math("SUBTRACT", height, split_open)
char_height = n.math("ADD", crack_open, n.math("MULTIPLY", fine, 0.35))
height = n.add("ShaderNodeMix", {0: char, 2: height, 3: char_height}, data_type="FLOAT").outputs[0]
bump = n.add("ShaderNodeBump", {"Height": height, "Strength": 1.0, "Distance": 0.011}).outputs[0]
# Embers glow inside the cracks and on the undersides, in patches.
patch = n.smooth(n.noise(world, 12, 5, 0.65), 0.50, 0.70)
under = n.math("SUBTRACT", 1.0, n.smooth(up, -0.65, 0.35))
hot = n.math("SUBTRACT", 1.0, n.smooth(reach, 0.10, 0.31))
in_crack = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(crack, 0.0, 0.055)), n.smooth(fine, 0.35, 0.65))
glow = n.math("MULTIPLY", hot, n.math("ADD", n.math("MULTIPLY", in_crack, n.math("MULTIPLY", patch, 0.45)),
                                      n.math("MULTIPLY", n.math("MULTIPLY", under, patch), n.math("MULTIPLY", fine, 0.9))))
glow_color = n.mix(n.smooth(glow, 0.1, 0.8), (1.0, 0.055, 0.004, 1), (1.0, 0.25, 0.035, 1))
rough = n.add("ShaderNodeMix", {0: char, 2: 0.82, 3: 0.85}, data_type="FLOAT").outputs[0]
wood = n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": base, "Roughness": rough, "Normal": bump, "Specular IOR Level": 0.15,
    "Emission Color": glow_color, "Emission Strength": n.math("MULTIPLY", glow, 9.0)})
n.put(wood.outputs[0], out.inputs[0])
relief = bpy.data.images.load(os.path.join(tex, "pine_bark_disp_2k.jpg"), check_existing=True)
pixels = np.empty(len(relief.pixels), dtype=np.float32)
relief.pixels.foreach_get(pixels)
pixels = pixels.reshape(relief.size[1], relief.size[0], -1)[::2, ::2, 0]
low, high = np.percentile(pixels, (2, 98))
for obj in logs.add_logs(rings=520, around=300, bark_relief=np.clip((pixels - low) / (high - low), 0, 1)):
    obj.data.materials.append(m)


# --- Coal bed -------------------------------------------------------------------------------------

def coal_mesh(seed):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
    obj = bpy.context.object
    shift = Vector((seed * 3.7, seed * 1.3, seed * 7.1))
    for v in obj.data.vertices:
        # Charcoal breaks along flat faces, so round the point towards a random box.
        q = v.co.copy()
        big = max(abs(q.x), abs(q.y), abs(q.z))
        q = q.lerp(q / big, 0.62)
        q *= 1 + 0.30 * noise.noise(q * 1.1 + shift) + 0.10 * noise.noise(q * 4 + shift) + 0.035 * noise.noise(q * 13 + shift)
        v.co = Vector((q.x, q.y * 0.72, q.z * 0.6))
    obj.data.shade_smooth()
    mesh = obj.data
    bpy.data.objects.remove(obj)
    return mesh


m, n, out = new_material("coal")
world = n.add("ShaderNodeNewGeometry").outputs["Position"]
flat = n.add("ShaderNodeVectorMath", {0: world, 1: (0.85, 1.0, 0.0)}, operation="MULTIPLY").outputs[0]
radius = n.add("ShaderNodeVectorMath", {0: flat}, operation="LENGTH").outputs["Value"]
heat = n.math("SUBTRACT", 1.0, n.smooth(n.math("ADD", radius, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(world, 7, 3), 0.5), 0.35)), 0.12, 0.42))
one = n.add("ShaderNodeObjectInfo").outputs["Random"]
fine = n.noise(world, 95, 7, 0.7)
up = n.add("ShaderNodeSeparateXYZ", {0: n.add("ShaderNodeNewGeometry").outputs["Normal"]}).outputs["Z"]
low = n.math("SUBTRACT", 1.0, n.smooth(up, -0.2, 0.85))
glow = n.math("MULTIPLY", heat, n.math("MULTIPLY", n.smooth(n.math("ADD", n.math("MULTIPLY", fine, 0.8), n.math("MULTIPLY", low, 0.40)), 0.42, 0.85),
                                       n.math("ADD", n.math("MULTIPLY", one, 0.9), 0.25)))
ash = n.math("MULTIPLY", n.smooth(up, 0.1, 0.8), n.smooth(n.noise(world, 42, 6, 0.7), 0.42, 0.62))
color = n.mix(ash, (0.010, 0.009, 0.008, 1), (0.33, 0.31, 0.29, 1))
bump = n.add("ShaderNodeBump", {"Height": fine, "Strength": 0.9, "Distance": 0.006}).outputs[0]
coal = n.add("ShaderNodeBsdfPrincipled", {
    "Base Color": color, "Roughness": 0.85, "Normal": bump,
    "Emission Color": n.mix(n.smooth(glow, 0.15, 0.9), (1.0, 0.045, 0.001, 1), (1.0, 0.20, 0.008, 1)),
    "Emission Strength": n.math("MULTIPLY", n.math("POWER", glow, 1.6), 6.5)})
n.put(coal.outputs[0], out.inputs[0])
coals = [coal_mesh(s) for s in range(8)]
for mesh in coals:
    mesh.materials.append(m)
for i in range(2600):
    # Many crumbs, some middling pieces and a few big ones. The crumbs spread the furthest.
    size = 0.0035 + 0.027 * rng.random() ** 3.2
    angle, r = rng.uniform(0, 2 * math.pi), (0.56 - 5.0 * size) * rng.random() ** 0.62
    x, y = r * math.cos(angle) * 1.12, r * math.sin(angle)
    pile = 0.060 * max(0, 1 - (r / 0.42) ** 2)
    obj = link(bpy.data.objects.new(f"coal{i:04d}", rng.choice(coals)))  # unique names: finding a free one is slow
    obj.location = (x, y, ground_height(x, y) + pile * rng.uniform(0.35, 1) + size * 0.4)
    obj.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
    obj.scale = (size * rng.uniform(0.8, 1.7), size, size * rng.uniform(0.7, 1.1))


# --- Snow that lies on top of things --------------------------------------------------------------

def snow_on_top(material, low, high, keep_from_fire=0.0, soot=False):
    """Cover the upward faces of a downloaded material with snow, and blacken the faces towards the fire."""
    tree = material.node_tree
    n = Nodes(tree)
    out = next(x for x in tree.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
    old = out.inputs["Surface"].links[0].from_socket
    geometry = n.add("ShaderNodeNewGeometry")
    up = n.add("ShaderNodeSeparateXYZ", {0: geometry.outputs["Normal"]}).outputs["Z"]
    rough = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(geometry.outputs["Position"], 22, 6, 0.65), 0.5), 0.7)
    cover = n.smooth(n.math("ADD", up, rough), low, high)
    if keep_from_fire:
        flat = n.add("ShaderNodeVectorMath", {0: geometry.outputs["Position"], 1: (1, 1, 0)}, operation="MULTIPLY").outputs[0]
        r = n.add("ShaderNodeVectorMath", {0: flat}, operation="LENGTH").outputs["Value"]
        cover = n.math("MULTIPLY", cover, n.smooth(r, keep_from_fire, keep_from_fire + 0.07))
    if soot:
        outward = n.add("ShaderNodeVectorMath", {0: flat}, operation="NORMALIZE").outputs[0]
        facing = n.add("ShaderNodeVectorMath", {0: outward, 1: geometry.outputs["Normal"]}, operation="DOT_PRODUCT").outputs["Value"]
        inner = n.math("SUBTRACT", 1.0, n.smooth(n.math("ADD", facing, n.math("MULTIPLY", rough, 1.6)), -0.55, 0.35))
        inner = n.math("MULTIPLY", inner, 0.93)
        black = n.add("ShaderNodeBsdfPrincipled", {"Base Color": (0.012, 0.010, 0.009, 1), "Roughness": 0.9})
        old = n.add("ShaderNodeMixShader", {0: inner, 1: old, 2: black.outputs[0]}).outputs[0]
    white = n.add("ShaderNodeBsdfPrincipled", {"Base Color": (0.84, 0.88, 0.93, 1), "Roughness": 0.7})
    n.put(n.add("ShaderNodeMixShader", {0: cover, 1: old, 2: white.outputs[0]}).outputs[0], out.inputs["Surface"])


def load_meshes(path, names):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [x for x in src.objects if x in names]
    return [o.data for o in dst.objects]


# --- Stones around the pit ------------------------------------------------------------------------

stones = load_meshes(os.path.join(assets, "stones", "stones.blend"),
                     [f"namaqualand_stones_01_{c}_LOD0" for c in "abcde"])
snow_on_top(stones[0].materials[0], 0.55, 0.78, keep_from_fire=0.63, soot=True)
rng = random.Random(23)  # its own seed, so that changing the coals does not move the stones
count = 16
for i in range(count):
    angle = 2 * math.pi * (i + rng.uniform(-0.22, 0.22)) / count
    r = 0.64 + rng.uniform(-0.03, 0.04)
    x, y = r * math.cos(angle) * 1.06, r * math.sin(angle)
    mesh = stones[i % 5]
    size = np.array([v.co[:] for v in mesh.vertices])
    extent = float((size.max(0) - size.min(0))[:2].max())
    s = rng.uniform(0.20, 0.29) / extent
    obj = link(bpy.data.objects.new("stone", mesh))
    middle = Vector(((size.max(0) + size.min(0)) / 2).tolist())
    turn = Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.3, 0.3), 4, "X")
    obj.matrix_world = Matrix.Translation((x, y, 0.075 + rng.uniform(-0.012, 0.015))) @ turn @ Matrix.Scale(s, 4) @ Matrix.Translation(-middle)


# --- Forest ---------------------------------------------------------------------------------------

firs = load_meshes(os.path.join(assets, "fir", "fir.blend"), [f"fir_sapling_medium_{c}_LOD0" for c in "abc"])
for material in {mat for mesh in firs for mat in mesh.materials}:
    snow_on_top(material, 0.25, 0.75)
placed = []
tries = 0
while len(placed) < 46 and tries < 4000:
    tries += 1
    y = rng.uniform(4.2, 15.5)
    x = rng.uniform(-1, 1) * (2.6 + y * 0.72)
    # Leave a gap behind the fire so that the flames stand against the dark.
    if abs(x) < 1.7 and y < 8.5:
        continue
    if any(math.hypot(x - a, y - b) < 1.35 for a, b in placed):
        continue
    placed.append((x, y))
    obj = link(bpy.data.objects.new("fir", rng.choice(firs)))
    s = rng.uniform(0.55, 1.05)
    obj.location = (x, y, ground_height(x, y) - 0.12)
    obj.rotation_euler = (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), rng.uniform(0, 6.28))
    obj.scale = (s, s, s * rng.uniform(1.0, 1.25))


# --- Flames ---------------------------------------------------------------------------------------

volume = bpy.data.volumes.new("flames")
flames = link(bpy.data.objects.new("flames", volume))
flames.location = (-0.65, -0.65, 0.01)  # the simulation's origin is the corner of its domain
cache = os.path.join(here, "cache", args.cache, "data")
volume.filepath = os.path.join(cache, f"fluid_data_{args.frames[0]:04d}.vdb")
volume.grids.load()
print("grids", [(g.name, g.data_type) for g in volume.grids], "matrix", [round(v, 4) for v in volume.grids[0].matrix_object[0]])

m, n, out = new_material("flames")
flame = n.attribute("flame")
body = n.smooth(flame, 0.12, 0.85)
ramp = n.add("ShaderNodeValToRGB", {0: flame})
stops = ramp.color_ramp.elements
stops[0].position, stops[0].color = 0.0, (1.0, 0.055, 0.001, 1)
stops[1].position, stops[1].color = 1.0, (1.0, 0.34, 0.025, 1)
middle = stops.new(0.38)
middle.color = (1.0, 0.165, 0.006, 1)
strength = n.math("MULTIPLY", n.math("POWER", body, 1.7), 18.0 * args.flame)
fire = n.add("ShaderNodeEmission", {"Color": ramp.outputs[0], "Strength": strength})
smoke = n.add("ShaderNodeVolumePrincipled", {
    "Color": (0.35, 0.33, 0.32, 1), "Density": n.math("MULTIPLY", n.attribute("density"), 0.35), "Density Attribute": ""})
n.put(n.add("ShaderNodeAddShader", {0: fire.outputs[0], 1: smoke.outputs[0]}).outputs[0], out.inputs["Volume"])
volume.materials.append(m)


# --- Sparks: each rises along a wavy path and repeats exactly over the 900-frame loop ---------------

m, n, out = new_material("spark")
n.put(n.add("ShaderNodeEmission", {"Color": (1.0, 0.23, 0.03, 1), "Strength": 60.0}).outputs[0], out.inputs[0])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
spark_mesh = bpy.context.object.data
bpy.data.objects.remove(bpy.context.object)
spark_mesh.materials.append(m)
sparks = []
for i in range(150):
    obj = link(bpy.data.objects.new("spark", spark_mesh))
    sparks.append((obj, rng.uniform(0, 900), rng.uniform(35, 85), rng.uniform(0, 6.28), 0.16 * math.sqrt(rng.random()),
                   rng.uniform(0.5, 1.9), rng.uniform(0.0009, 0.0022), rng.uniform(0, 100)))


def spark_at(frame, spark):
    obj, born, life, angle, r, top, size, seed = spark
    age = ((frame - born) % 900) / life
    if age >= 1:
        return None
    z = 0.12 + top * age ** 0.85
    drift = 0.30 * age
    x = r * math.cos(angle) + drift * noise.noise(Vector((seed, age * 2.4, 0))) * 1.6
    y = r * math.sin(angle) + drift * noise.noise(Vector((seed, age * 2.4, 9))) * 1.6
    return Vector((x, y, z)), size * (1 - age ** 3)


def move_sparks(frame):
    for spark in sparks:
        obj, now, before = spark[0], spark_at(frame, spark), spark_at(frame - 0.45, spark)
        obj.hide_render = now is None or before is None
        if obj.hide_render:
            continue
        way = now[0] - before[0]
        stretch = max(way.length / 2, now[1])
        obj.matrix_world = (Matrix.Translation((now[0] + before[0]) / 2) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()
                            @ Matrix.Diagonal((now[1], now[1], stretch, 1)))


# --- Light, camera and render settings ------------------------------------------------------------

world_data = bpy.data.worlds.new("night")
scene.world = world_data
world_data.use_nodes = True
background = world_data.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.055, 0.10, 0.22, 1)
background.inputs["Strength"].default_value = 0.09
moon = link(bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN")))
moon.data.energy = 0.10
moon.data.color = (0.50, 0.68, 1.0)
moon.data.angle = 0.03
moon.rotation_euler = (math.radians(48), 0, math.radians(38))

# The flames are kept dim enough to show their shape, so a hidden lamp adds the light they would give.
lamp = link(bpy.data.objects.new("firelight", bpy.data.lights.new("firelight", "POINT")))
lamp.location = (0.0, -0.02, 0.78)
lamp.data.energy = 42
lamp.data.color = (1.0, 0.40, 0.11)
lamp.data.shadow_soft_size = 0.14
lamp.visible_camera = False

# The embers and the low flames in front light the near side of the logs.
ember_light = link(bpy.data.objects.new("emberlight", bpy.data.lights.new("emberlight", "POINT")))
ember_light.location = (0.05, -0.62, 0.34)
ember_light.data.energy = 2.6
ember_light.data.color = (1.0, 0.36, 0.10)
ember_light.data.shadow_soft_size = 0.18
ember_light.visible_camera = False

camera = link(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
camera.location = (0.0, -3.05, 0.92)
camera.rotation_euler = (Vector((0.0, 0.0, 0.43)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 52
if args.close:  # for judging the firewood
    camera.data.lens = 108
    camera.rotation_euler = (Vector((0.0, 0.0, 0.23)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.dof.use_dof = True
camera.data.dof.focus_distance = 2.95
camera.data.dof.aperture_fstop = 2.0
scene.camera = camera

scene.render.engine = "CYCLES"
c = scene.cycles
c.samples = args.samples
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.02
c.use_denoising = True
c.denoiser = "OPENIMAGEDENOISE"  # cleaner than OptiX where flames pass in front of logs
c.denoising_use_gpu = True
c.denoising_prefilter = "ACCURATE"
c.max_bounces = 6
c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces = 3, 2, 2, 0
c.transparent_max_bounces = 16
c.sample_clamp_indirect = 6
c.caustics_reflective = c.caustics_refractive = False
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.resolution_percentage = args.scale
scene.view_settings.view_transform = args.view
if args.view == "AgX":
    scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = args.exposure
scene.render.image_settings.file_format = "PNG"
folder = os.path.join(here, "out", args.name)
os.makedirs(folder, exist_ok=True)
for frame in args.frames:
    path = os.path.join(folder, f"{frame:04d}.png")
    if os.path.exists(path):
        print("exists", path)
        continue
    volume.filepath = os.path.join(cache, f"fluid_data_{frame:04d}.vdb")
    move_sparks(frame)
    scene.render.filepath = path
    start = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"Frame {frame}: {time.time() - start:.1f} s")
