"""Stage 1A: test pictures of both reindeer in Blender, without the forest.

./tools/win/blender.ps1 blender/forest_reindeer/studio.py --number 01 [--views side+front+face+calf_face+eat+walk+final] [--samples 48]

Needs cache/look_mother.rdr and cache/look_calf.rdr, with three frames: standing, eating, walking.
"""
import math
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from reindeer_model import Reindeer, put, surface  # noqa: E402

# frame, target (x, y, z), direction to the camera, width of the picture in metres, size in pixels
VIEWS = {"side": (0, (0, .0, .70), (-1, 0, .07), 3.7, (1920, 1000)),
         "front": (0, (0, .15, .65), (-1, -1.1, .12), 3.2, (1920, 1080)),
         "face": (0, (0, -1.43, .78), (-1, -.35, .05), .85, (1100, 900)),
         "calf_face": (0, (0, .43, .57), (-1, -.35, .05), .60, (1100, 900)),
         "eat": (1, (0, .15, .60), (-1, -.15, .07), 3.7, (1920, 900)),
         "walk": (2, (0, .15, .70), (-1, 0, .07), 3.7, (1920, 1000)),
         "final": (0, (0, .15, .70), (-1, 0, .07), 7.55, (640, 270))}  # the real size in the video, at 14.4 m


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    number, views = option("--number", None), option("--views", "+".join(VIEWS)).split("+")
    names = {v: os.path.join(here, "review", f"studio_{number}_{v}.png") for v in views}
    if not number or any(os.path.exists(n) for n in names.values()):
        raise SystemExit("ERROR: give a --number that is not used yet")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    begin, scene = time.time(), bpy.context.scene
    both = [(Reindeer(f"cache/look_{n}.rdr", n), Matrix.Translation((0, y, 0))) for n, y in (("mother", -.60), ("calf", 1.05))]
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, .015))
    bpy.context.object.data.materials.append(surface("floor", .8, (.62, .64, .68)))
    world = bpy.data.worlds.new("cloudy")
    scene.world = world
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs[0].default_value, back.inputs[1].default_value = (.80, .88, 1, 1), .55
    sun = put("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 1.3, math.radians(50), (math.radians(35), math.radians(-25), 0)
    cam = scene.camera = put("camera", bpy.data.cameras.new("camera"))
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.samples, k.use_denoising, k.seed = "GPU", int(option("--samples", 48)), True, 7
    k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces = 14, 4, 10, 14
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    sizes = []
    for animal, place in both:  # standing, with the hair and without antlers: rump to nose, and the highest point of the back
        animal.apply(0, place)
        hair = animal.data.pose(0)[1].reshape(-1, 3)
        trunk = hair[(hair[:, 1] > -.45 * (1 if not sizes else .7)) & (hair[:, 1] < .2)]
        sizes.append((float(hair[:, 1].max() - hair[:, 1].min()), float(trunk[:, 2].max())))
    (a, b), (c, d) = sizes
    print(f"mother {a:.2f} m long, {b:.2f} m high; calf {c:.2f} and {d:.2f}: {c / a * 100:.0f} % of the length, {d / b * 100:.0f} % of the height")
    print(f"built in {time.time() - begin:.0f} s")
    for v in views:
        frame, target, way, wide, (w, h) = VIEWS[v]
        for animal, place in both:
            animal.apply(frame, place)
        way, far = Vector(way).normalized(), 9.0
        cam.location, cam.rotation_euler = Vector(target) + way * far, way.to_track_quat("Z", "Y").to_euler()
        cam.data.lens = cam.data.sensor_width * far / wide
        scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath = w, h, names[v]
        start = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"{v}: {time.time() - start:.0f} s")


main()
