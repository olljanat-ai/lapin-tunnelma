"""List the materials in a .blend file with their nodes and images, and save small copies of the images.

./tools/win/blender.ps1 blender/tools/list_material.py blender/campfire/assets/burn_wood.blend blender/campfire/out/assets
"""
import os
import sys

import bpy

path, folder = [os.path.abspath(a) for a in sys.argv[sys.argv.index("--") + 1:][:2]]
os.makedirs(folder, exist_ok=True)
with bpy.data.libraries.load(path, link=False) as (src, dst):
    print("texts", list(src.texts))
    dst.materials = src.materials


def show(tree, indent):
    for n in tree.nodes:
        print(indent, n.type, n.name, getattr(getattr(n, "image", None), "name", ""),
              [(i.name, i.links[0].from_node.name if i.is_linked else getattr(i, "default_value", None) if i.type == "VALUE" else "-")
               for i in n.inputs if i.is_linked or i.type == "VALUE"][:14])
        if n.type == "GROUP" and n.node_tree:
            show(n.node_tree, indent + "    ")


for m in dst.materials:
    print("\n===", m.name)
    show(m.node_tree, "  ")
for image in bpy.data.images:
    print("image", image.name, tuple(image.size), "packed" if image.packed_file else image.filepath)
    if image.size[0]:
        small = image.copy()
        small.scale(512, 512)
        name = "".join(c if c.isalnum() else "_" for c in image.name)
        small.filepath_raw, small.file_format = os.path.join(folder, f"material_{name}.png"), "PNG"
        small.save()
