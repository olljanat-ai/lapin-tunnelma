"""List the mesh objects and materials in a .blend file (its scripts are not run).

./tools/win/blender.ps1 blender/tools/list_blend.py blender/assets/stones/stones.blend
"""
import os
import sys

import bpy

path = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
with bpy.data.libraries.load(path, link=False) as (src, dst):
    dst.objects = src.objects
for o in dst.objects:
    if o and o.type == "MESH":
        print(o.name, "size", [round(v, 2) for v in o.dimensions], "at", [round(v, 2) for v in o.location],
              "faces", len(o.data.polygons), [m.name for m in o.data.materials if m],
              "modifiers", [m.type for m in o.modifiers])
    elif o:
        print(o.name, o.type)
for image in bpy.data.images:
    print("image", image.name, image.filepath, os.path.exists(bpy.path.abspath(image.filepath)))
