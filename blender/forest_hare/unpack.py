"""Lists the downloaded zip and unpacks it to cache/source/, a folder of its own. Nothing in it is run.

./tools/win/blender.ps1 blender/forest_hare/unpack.py
"""
import os
import zipfile

here = os.path.dirname(os.path.abspath(__file__))
target = os.path.join(here, "cache", "source")
KINDS = {".blend", ".fbx", ".obj", ".mtl", ".glb", ".gltf", ".bin", ".abc", ".usd", ".usdc", ".usdz", ".dae", ".stl",
         ".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".exr", ".txt"}

with zipfile.ZipFile(os.path.join(here, "assets", "hare", "source", "source.zip")) as z:
    for i in z.infolist():
        kind = os.path.splitext(i.filename)[1].lower()
        path = os.path.abspath(os.path.join(target, i.filename))
        safe = path.startswith(target + os.sep) and kind in KINDS and i.file_size < 2e9
        print(f"{i.file_size:>12} {i.filename}{'' if safe or i.is_dir() else '   NOT UNPACKED'}")
        if safe and not os.path.exists(path):
            z.extract(i, target)
