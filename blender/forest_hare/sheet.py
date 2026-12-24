"""Stage 2: a quick sheet of small pictures of the movement, seen from the side, on a plain floor. About 45 s.

./tools/win/blender.ps1 blender/forest_hare/sheet.py --name hop --frames 60 63 66 ...
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import hare as animal  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
name = args[args.index("--name") + 1]
wanted = [int(f) for f in args[args.index("--frames") + 1:]]
target = os.path.join(here, "review", f"move_{name}.png")
if os.path.exists(target):
    raise SystemExit("ERROR: exists already: " + target)
W, H, ROW = 300, 240, 8
data = np.load(os.path.join(here, "cache", "motion.npz"))
frames = data["frames"].tolist()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
h = animal.Hare(40000)
h.hair.data.attributes["radius"].data.foreach_set("value", (h.h_radius * 2.2).astype(np.float32).ravel())
scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=60)
floor = bpy.context.object
floor.data.materials.append(h.surface("floor", (.22, .27, .36), .8))
world = bpy.data.worlds.new("day")
scene.world = world
next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.5, .6, .75, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 1.5, .5, (.6, .4, 0)
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(cam)
scene.camera, cam.data.lens = cam, 70
scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = 12, True, 6
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"
tiles = []
for f in wanted:
    i = frames.index(f)
    j = min(max(i, 3), len(frames) - 4)
    way = data["body"][j + 3] - data["body"][j - 3]
    a = math.atan2(way[1], way[0]) if np.hypot(*way[:2]) > .05 else 0
    h.apply(data["bones"][i])
    x, y, z = data["body"][i]
    floor.location.z = z - .0 if False else float(np.median(data["body"][max(0, i - 12):i + 13, 2]) - .02)
    look = Vector((x, y, floor.location.z + .22))
    side = Vector((math.sin(a), -math.cos(a), .12)).normalized()
    cam.location, cam.rotation_euler = look + side * 2.3, side.to_track_quat("Z", "Y").to_euler()
    scene.render.filepath = path = os.path.join(here, "out", "sheet.png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    p = np.empty(W * H * 4, np.float32)
    image.pixels.foreach_get(p)
    bpy.data.images.remove(image)
    tiles.append(p.reshape(H, W, 4)[::-1])
while len(tiles) % ROW:
    tiles.append(np.ones((H, W, 4), np.float32))
a = np.concatenate([np.concatenate(tiles[i:i + ROW], 1) for i in range(0, len(tiles), ROW)])[::-1]
out = bpy.data.images.new("sheet", a.shape[1], a.shape[0])
out.pixels.foreach_set(np.ascontiguousarray(a).ravel())
out.filepath_raw, out.file_format = target, "PNG"
out.save()
print("saved", target)
