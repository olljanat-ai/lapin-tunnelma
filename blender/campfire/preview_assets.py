"""Stage 0: plain pictures of the assets, and the separate pieces in each model.

./tools/win/blender.ps1 blender/campfire/preview_assets.py
Pictures go to blender/campfire/out/assets/.
"""
import glob
import math
import os

import bpy
import numpy as np
import openvdb as vdb
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(here, "assets")
folder = os.path.join(here, "out", "assets")
os.makedirs(folder, exist_ok=True)

files = sorted(glob.glob(os.path.join(assets, "fire_vdb", "*.vdb")))
for i in (0, 1, 2, 100, 198, 199):
    g = vdb.read(files[i], "flames")
    print("time", i, g["simulation_time"], "timestep", g["timestep"])

# Does the start continue from the end with one frame missing? Compare 199->0 with two-frame steps.
def box(i):
    data = np.zeros((128, 128, 192), dtype=np.float32)
    vdb.read(files[i], "flames").copyToArray(data)
    return data


for a, b in ((197, 199), (0, 2), (100, 102), (199, 0), (198, 0), (199, 1)):
    da, db = box(a), box(b)
    print(f"flames step {a}->{b}: {np.abs(da - db).sum() / np.abs(da).sum():.3f}")

# Flames seen from the front: a plain sum along the view, eight moments side by side.
sheet = np.concatenate([box(i).sum(axis=1).T for i in range(0, 200, 25)], axis=1)
sheet = np.clip(sheet / np.percentile(sheet, 99.7), 0, 1).repeat(2, 0).repeat(2, 1)
image = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
image.pixels.foreach_set(np.stack([sheet, sheet, sheet, np.ones_like(sheet)], 2).astype(np.float32).ravel())
image.filepath_raw = os.path.join(folder, "flames_raw.png")
image.file_format = "PNG"
image.save()

# --- Hafemann's model -----------------------------------------------------------------------------

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
wanted = ["Stones", "Logs", "Ground Pieces", "Ground"]
with bpy.data.libraries.load(os.path.join(assets, "campfire_hafemann.blend"), link=False) as (src, dst):
    dst.objects = [x for x in src.objects if x in wanted]
for o in dst.objects:
    o.modifiers.clear()
    o.parent = None
    scene.collection.objects.link(o)

for name in wanted[:3]:
    mesh = bpy.data.objects[name].data
    parent = np.arange(len(mesh.vertices))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in mesh.edges:
        a, b = root(e.vertices[0]), root(e.vertices[1])
        if a != b:
            parent[a] = b
    roots = np.array([root(i) for i in range(len(parent))])
    co = np.array([v.co[:] for v in mesh.vertices])
    parts = [co[roots == r] for r in np.unique(roots)]
    parts.sort(key=lambda p: -np.ptp(p, axis=0).max())
    print(name, "pieces:", len(parts))
    for part in parts[:24]:
        print("   size", np.ptp(part, axis=0).round(3), "middle", ((part.max(0) + part.min(0)) / 2).round(3), "points", len(part))

world = bpy.data.worlds.new("grey")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
for name, place, aim, lens in (("model_front", (0, -2.2, 0.55), (0, 0, 0.12), 60), ("model_top", (0, -0.9, 2.2), (0, 0, 0), 60),
                               ("logs_close", (0, -1.3, 0.35), (0, 0, 0.13), 85), ("logs_back", (0.9, 1.0, 0.4), (0, 0, 0.13), 85)):
    camera.location = place
    camera.data.lens = lens
    camera.rotation_euler = (Vector(aim) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(folder, name + ".png")
    bpy.ops.render.render(write_still=True)
