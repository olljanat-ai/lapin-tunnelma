"""Stage 1A: the bear alone, without the forest, in soft cloudy light.

./tools/win/blender.ps1 blender/forest_bear/studio.py --number 01 [--views side+front+face+walk+final] [--samples 48] [--hairs 360000]

Writes review/bear_NN_<view>.png, never overwritten. 'final' is its real size in the video, 'skin' the shape without hair.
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
from bear import Bear  # noqa: E402

# pose, target (x, y, z), direction to the camera, width of the picture in metres, size in pixels. It walks to the left, as in the video
VIEWS = {"side": ("stand", (0, -.25, .52), (1, 0, .07), 2.6, (1500, 960)),
         "front": ("stand", (0, -.30, .52), (1, -1.1, .12), 2.3, (1500, 1000)),
         "face": ("stand", (0, -.93, .80), (1, -.75, .05), .95, (1200, 960)),
         "walk": ("walk", (0, -.25, .52), (1, 0, .07), 2.6, (1500, 960)),
         "skin": ("stand", (0, -.25, .52), (1, 0, .07), 2.6, (1500, 960)),
         "final": ("walk", (0, -.25, .55), (1, 0, .07), 8.0, (640, 270))}


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    number, views = option("--number", None), option("--views", "side+front+face+walk+final").split("+")
    os.makedirs(os.path.join(here, "review"), exist_ok=True)
    names = {v: os.path.join(here, "review", f"bear_{number}_{v}.png") for v in views}
    if not number or any(os.path.exists(n) for n in names.values()):
        raise SystemExit("ERROR: give a --number that is not used yet")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    begin, scene = time.time(), bpy.context.scene
    bear = Bear(int(option("--hairs", 360000)))
    print(f"built in {time.time() - begin:.0f} s, {len(bear.h_points)} hairs, {len(bear.tri)} triangles")
    bpy.ops.mesh.primitive_plane_add(size=60)
    floor = bpy.context.object
    floor.data.materials.append(bear.surface("floor", (.62, .64, .68), .8))
    world = bpy.data.worlds.new("cloudy")
    scene.world = world
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs[0].default_value, back.inputs[1].default_value = (.80, .88, 1, 1), .55
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 1.3, math.radians(50), (math.radians(35), math.radians(25), 0)
    cam = scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    for o in (sun, cam):
        scene.collection.objects.link(o)
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.samples, k.use_denoising, k.seed = "GPU", int(option("--samples", 48)), True, 7
    k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces = 14, 4, 10, 14
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    for v in views:
        pose, target, way, wide, (w, h) = VIEWS[v]
        bear.stand() if pose == "stand" else bear.walk(26)
        skin = bear.update()
        floor.location.z = low = float(np.percentile(skin[:, 2], .3))
        skin = bear.update(floor=low)
        if v == views[0]:
            hair = bear.h_points  # only for the count
            print(f"skin {np.ptp(skin[:, 1]):.2f} m long, back at the hump {skin[np.abs(skin[:, 1] + .42) < .05, 2].max() - low:.2f} m, "
                  f"at the rump {skin[np.abs(skin[:, 1] - .20) < .05, 2].max() - low:.2f} m, {len(hair)} hairs")
        bear.hair.hide_render = bear.snow.hide_render = v == "skin"
        way, far = Vector(way).normalized(), 12.0
        cam.location, cam.rotation_euler = Vector(target) + Vector((0, 0, low)) + way * far, way.to_track_quat("Z", "Y").to_euler()
        cam.data.lens = cam.data.sensor_width * far / wide
        scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath = w, h, names[v]
        start = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"{v}: {time.time() - start:.0f} s")


main()
