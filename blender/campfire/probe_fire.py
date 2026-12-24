"""Stage 1: where in its box does the fire burn? Also the size of the spruces and the world position of the grid.

./tools/win/blender.ps1 blender/campfire/probe_fire.py
Writes out/assets/fire_mean.png: mean from the front, from the right side, and the lowest layers from above.
"""
import glob
import os

import bpy
import numpy as np
import openvdb as vdb

here = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(here, "assets", "fire_vdb", "*.vdb")))
total = np.zeros((128, 128, 128), dtype=np.float32)
picked = files[::10]
for f in picked:
    g = vdb.read(f, "flames")
    data = np.zeros((128, 128, 128), dtype=np.float32)
    g.copyToArray(data)
    total += data / len(picked)
print("index 0 at", g.transform.indexToWorld((0, 0, 0)), "index 100 at", g.transform.indexToWorld((100, 100, 100)))
for low, high in ((0, 6), (6, 12), (12, 20), (20, 30), (30, 45), (45, 60), (60, 80), (80, 110)):
    layer = total[:, :, low:high].sum(axis=2)
    weight = layer.sum() + 1e-9
    x, y = np.arange(128), np.arange(128)
    cx, cy = (layer.sum(1) * x).sum() / weight, (layer.sum(0) * y).sum() / weight
    print(f"z {low}-{high}: amount {weight:.0f} middle x {cx:.0f} y {cy:.0f} spread x "
          f"{np.sqrt((layer.sum(1) * (x - cx) ** 2).sum() / weight):.1f} y {np.sqrt((layer.sum(0) * (y - cy) ** 2).sum() / weight):.1f}")


def view(a):
    a = np.clip(a / np.percentile(a, 99.7), 0, 1) ** 0.6
    a[::20, :] = np.maximum(a[::20, :], 0.15)
    a[:, ::20] = np.maximum(a[:, ::20], 0.15)
    a = a.repeat(4, 0).repeat(4, 1)
    a[:, -3:] = 1
    return a


sheet = np.concatenate([view(total.sum(axis=1).T.copy()), view(total.sum(axis=0).T.copy()),
                        view(total[:, :, :10].sum(axis=2).T.copy()), view(total[:, :, 10:25].sum(axis=2).T.copy())], axis=1)
image = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
image.pixels.foreach_set(np.stack([sheet, sheet, sheet, np.ones_like(sheet)], 2).astype(np.float32).ravel())
image.filepath_raw = os.path.join(here, "out", "assets", "fire_mean.png")
image.file_format = "PNG"
image.save()

with bpy.data.libraries.load(os.path.join(here, "..", "assets", "fir", "fir.blend"), link=False) as (src, dst):
    dst.objects = [o for o in src.objects if "LOD" in o]
for o in dst.objects:
    print(o.name, [round(v, 2) for v in o.dimensions], len(o.data.polygons) if o.type == "MESH" else "")
with bpy.data.libraries.load(os.path.join(here, "assets", "campfire_hafemann.blend"), link=False) as (src, dst):
    dst.objects = ["Logs", "Ground Pieces"]
for o in dst.objects:
    print(o.name, [u.name for u in o.data.uv_layers], [(n.name, n.type) for n in o.data.materials[0].node_tree.nodes])
m = bpy.data.materials.new("m")
print("volume settings", [k for k in dir(m.cycles) if "volume" in k], [k for k in dir(bpy.context.scene.cycles) if "volume" in k])
print("world volume", [k for k in dir(bpy.data.volumes.new("v").render) if not k.startswith("_")])
