"""The fox or the lynx alone in soft light, without the forest: its look, and its movement as a sheet of small pictures.

./tools/win/blender.ps1 blender/forest_fox/look.py --animal fox --number 01 [--views side+front+face+back+skin]     standing still
./tools/win/blender.ps1 blender/forest_fox/look.py --animal fox --number 01 --sheet 120 420 6                      frames of the visit (move.py first)

Writes review/<look|sheet>_NN...png in the animal's own folder, never overwritten.
"""
import importlib
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]


def option(name, default):
    return args[args.index(name) + 1] if name in args else default


kind = option("--animal", "fox")
home = os.path.join(here, "..", "forest_" + kind)
sys.path[:0] = [here, home]
one = importlib.import_module(kind)
number, review = option("--number", "test"), os.path.join(home, "review")
os.makedirs(review, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
begin, scene, sheet = time.time(), bpy.context.scene, "--sheet" in args
animal = one.ANIMAL(90000 if sheet else int(option("--hairs", 280000)))
if sheet:
    animal.hair.data.attributes["radius"].data.foreach_set("value", (animal.h_radius * 1.9).astype(np.float32).ravel())
print(f"built in {time.time() - begin:.0f} s, {len(animal.p)} points, {len(animal.h_points)} hairs, {len(animal.names)} cones")
skin = animal.apply(animal.bones({}))
print(f"skin {np.ptp(skin[:, 1]):.2f} m long, {skin[:, 2].max():.2f} m high, lowest {skin[:, 2].min():.3f}")

world = bpy.data.worlds.new("cloudy")
scene.world = world
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (.80, .88, 1, 1), .55
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 1.4, math.radians(40), (math.radians(38), math.radians(-22), 0)
cam = scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
for o in (sun, cam):
    scene.collection.objects.link(o)
cam.data.type = "ORTHO"
scene.render.engine = "CYCLES"
k = scene.cycles
k.device, k.samples, k.use_denoising, k.seed = "GPU", int(option("--samples", 10 if sheet else 48)), True, 7
k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces = 14, 4, 10, 14
scene.render.use_persistent_data = True
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"


def draw(target, way, wide, w, h, name):
    way = Vector(way).normalized()
    cam.location, cam.rotation_euler = Vector(target) + way * 12, way.to_track_quat("Z", "Y").to_euler()
    cam.data.ortho_scale = wide
    scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath = w, h, name
    bpy.ops.render.render(write_still=True)


def join(names, columns, target):
    tiles = []
    for name in names:
        image = bpy.data.images.load(name)
        w, h = image.size
        p = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(p)
        tiles.append(p.reshape(h, w, 4)[::-1])
        bpy.data.images.remove(image)
        os.remove(name)
    while len(tiles) % columns:
        tiles.append(np.ones_like(tiles[0]))
    p = np.concatenate([np.concatenate(tiles[i:i + columns], 1) for i in range(0, len(tiles), columns)])[::-1]
    out = bpy.data.images.new("sheet", p.shape[1], p.shape[0])
    out.pixels.foreach_set(np.ascontiguousarray(p, np.float32).ravel())
    out.filepath_raw, out.file_format = target, "PNG"
    out.save()
    print("made", target)


target = os.path.join(review, f"{'sheet' if sheet else 'look'}_{number}.png")
if os.path.exists(target):
    raise SystemExit("ERROR: this number is used already, choose a new one")
size = np.ptp(skin[:, 1])
if not sheet:
    bpy.ops.mesh.primitive_plane_add(size=60)
    bpy.context.object.data.materials.append(animal.surface("floor", (.62, .64, .68), .8))
    head = Vector(np.array([*np.asarray(animal.eye)])[[1, 0, 2]] * (0, -1, 1))
    size = max(size, 1.62 * float(skin[:, 2].max()))
    mid = (0, float(skin[:, 1].min() + np.ptp(skin[:, 1]) / 2), float(skin[:, 2].max()) * .5)
    views = {"side": (mid, (-1, 0, .06), size * 1.12), "front": (mid, (-1, -1.2, .15), size * 1.0), "face": (head, (-1, -.8, .05), size * .30),
             "back": (mid, (-1, .9, .25), size * 1.0), "skin": (mid, (-1, 0, .06), size * 1.12)}
    made = []
    for v in option("--views", "side+front+face+back").split("+"):
        animal.hair.hide_render = animal.snow.hide_render = v == "skin"
        made.append(os.path.join(review, f"part_{number}_{v}.png"))
        draw(*views[v], 960, 640, made[-1])
    join(made, 2, target)
else:
    motion = np.load(os.path.join(home, "cache", "motion.npz"))
    bones, body = motion["bones"], motion["body"]
    a, b, every = (int(v) for v in args[args.index("--sheet") + 1:args.index("--sheet") + 4])
    critter = importlib.import_module("critter")
    text = open(os.path.join(here, "..", "forest_hare", "forest.py"), encoding="utf-8").read().rstrip()
    space = {"__file__": os.path.join(here, "..", "forest_hare", "forest.py"), "__name__": "one"}
    exec(compile(text[:-len("main()")], "forest.py", "exec"), space)
    height = space["snow_height"]()
    mine = body[a - 1:b]
    xs, ys = np.meshgrid(np.arange(mine[:, 0].min() - 2, mine[:, 0].max() + 2, .02), np.arange(mine[:, 1].min() - 1.2, mine[:, 1].max() + 1.6, .02))
    zs = space["press"](height, [tuple(p[:6]) for p in motion["prints"]])(xs, ys)
    h, w = xs.shape
    i = np.arange(h * w).reshape(h, w)
    snow = bpy.data.meshes.new("ground")
    snow.from_pydata(np.stack([xs, ys, zs], 2).reshape(-1, 3).tolist(), [], np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4).tolist())
    snow.shade_smooth()
    snow.materials.append(animal.surface("ground", (.62, .66, .72), .8))
    scene.collection.objects.link(bpy.data.objects.new("ground", snow))
    made = []
    for f in range(a, b + 1, every):
        animal.apply(bones[f - 1].astype(float))
        x, y, z = body[f - 1][:3]
        made.append(os.path.join(review, f"part_{number}_{f:04}.png"))
        draw((x + .02, y, z + .30 * size), (0, -1, .16), size * 1.35, 384, 288, made[-1])
    join(made, 5, target)
print(f"{time.time() - begin:.0f} s")
