"""Stage 1A: the hare alone on a plain grey-blue background, in soft daylight.

./tools/win/blender.ps1 blender/forest_hare/studio.py --number 01 [--hairs 260000] [--samples 64]

Writes review/hare_NN_<view>.png, never overwritten: side, half_front, head, and final (its real size in the video, and the
same picture 6 times larger).
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import hare as animal  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]


def option(name, default):
    return args[args.index(name) + 1] if name in args else default


number, begin = option("--number", "test"), time.time()
review = os.path.join(here, "review")
views = option("--views", "side,half_front,head,final").split(",")
for v in views:
    if os.path.exists(os.path.join(review, f"hare_{number}_{v}.png")):
        raise SystemExit(f"ERROR: number {number} is used already, choose a new one")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
h = animal.Hare(int(option("--hairs", 260000)))
print(f"hare built in {time.time() - begin:.0f} s, {len(h.h_points)} hairs, {len(h.tri)} triangles")
start = time.time()
h.sit()
skin = h.update()
floor = float(np.percentile(skin[:, 2], .3))
skin = h.update(floor=floor)
print(f"posed in {time.time() - start:.1f} s, size", np.ptp(skin, axis=0).round(3))

bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, floor))
bpy.context.object.data.materials.append(h.surface("floor", (.30, .35, .42), .8))
world = bpy.data.worlds.new("day")
scene.world = world
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (.75, .85, 1, 1), .55
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 1.5, math.radians(40), (math.radians(35), math.radians(25), 0)
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "CYCLES"
k = scene.cycles
k.samples, k.use_denoising, k.seed = int(option("--samples", 64)), True, 7
k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces = 14, 4, 10, 14
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"
middle = Vector((skin.min(0) + skin.max(0)) / 2)
head = Vector(skin[h.weight(h.w, "Head") > .9].mean(0))

for v in views:
    around, up, far, lens, size, target = {
        "side": (90, 6, 2.6, 105, (1200, 960), middle), "half_front": (35, 8, 2.6, 105, (1200, 960), middle),
        "head": (62, 6, 1.25, 105, (1200, 960), head + Vector((0, .02, .035))),
        "final": (90, 12, 8.25, 36 * .62, (1920, 1080), middle)}[v]
    a, u = math.radians(around), math.radians(up)
    way = Vector((math.sin(a) * math.cos(u), -math.cos(a) * math.cos(u), math.sin(u)))
    cam.location, cam.rotation_euler, cam.data.lens = target + way * far, way.to_track_quat("Z", "Y").to_euler(), lens
    r = scene.render
    r.resolution_x, r.resolution_y = size
    r.use_border = r.use_crop_to_border = v == "final"
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = .46, .54, .44, .56
    r.filepath = path = os.path.join(review, f"hare_{number}_{v}.png")
    start = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"{v}: {time.time() - start:.0f} s")
    if v == "final":
        image = bpy.data.images.load(path)
        w, t = image.size
        a = np.empty(w * t * 4, np.float32)
        image.pixels.foreach_get(a)
        big = a.reshape(t, w, 4).repeat(6, 0).repeat(6, 1)
        big[-t - 10:-10, 10:10 + w] = a.reshape(t, w, 4)  # the real size, in the corner
        out = bpy.data.images.new("big", w * 6, t * 6)
        out.pixels.foreach_set(big.ravel())
        out.filepath_raw, out.file_format = path, "PNG"
        out.save()
