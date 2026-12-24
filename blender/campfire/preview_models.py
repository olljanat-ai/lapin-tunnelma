"""Stage 1: sizes and one plain picture (three sides) of each downloaded log and stone.

./tools/win/blender.ps1 blender/campfire/preview_models.py
"""
import glob
import math
import os

import bpy
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
folder = os.path.join(here, "out", "assets")
os.makedirs(folder, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
world = scene.world or bpy.data.worlds.new("w")
scene.world = world
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 3.6
camera.location = (0, -6, 2.2)
camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
for o in (sun, camera):
    scene.collection.objects.link(o)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1200, 420

for path in sorted(glob.glob(os.path.join(here, "assets", "*.blend"))):
    if "hafemann" in path:
        continue
    print("\n===", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.0f} MB")
    images = set(bpy.data.images)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        print("texts", list(src.texts))
        dst.objects = src.objects
    shown = []
    for o in dst.objects:
        print(o.name, o.type, "size", [round(v, 3) for v in o.dimensions], "scale", [round(v, 3) for v in o.scale],
              "parent", o.parent and o.parent.name, "modifiers", [m.type for m in o.modifiers])
        if o.type == "MESH":
            print("   faces", len(o.data.polygons), "materials", [m.name for m in o.data.materials if m])
            for m in o.data.materials:
                if m:
                    print("   nodes", [n.type for n in m.node_tree.nodes])
            corners = [Vector(c) for c in o.bound_box]
            middle = sum(corners, Vector()) / 8
            size = max(max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3))
            if not shown:
                for k in range(3):
                    p = bpy.data.objects.new("p", o.data)
                    p.matrix_world = (Matrix.Translation(((k - 1) * 1.2, 0, 0)) @ Matrix.Rotation(k * 2.1, 4, "Z")
                                      @ Matrix.Scale(1 / size, 4) @ Matrix.Translation(-middle))
                    scene.collection.objects.link(p)
                    shown.append(p)
    for image in set(bpy.data.images) - images:
        print("image", image.name, tuple(image.size), "packed" if image.packed_file else image.filepath)
        if max(image.size) > 2048:
            image.scale(2048, 2048)
    scene.render.filepath = os.path.join(folder, os.path.basename(path)[:-6].replace(" ", "_") + ".png")
    bpy.ops.render.render(write_still=True)
    for p in shown:
        bpy.data.objects.remove(p)
