"""Lists the downloaded zip files of an animal and unpacks them to cache/source/, a folder of its own. Nothing in them is run.

./tools/win/blender.ps1 blender/forest_hare/unpack.py [forest_bear]
A zip inside a zip is unpacked too, to a folder with its name.
"""
import glob
import os
import sys
import zipfile

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), args[0] if args else "forest_hare")
target = os.path.join(here, "cache", "source")
KINDS = {".blend", ".fbx", ".obj", ".mtl", ".glb", ".gltf", ".bin", ".abc", ".usd", ".usdc", ".usdz", ".dae", ".stl",
         ".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".exr", ".txt", ".zip"}

todo = [(path, target) for path in glob.glob(os.path.join(here, "assets", "**", "*.zip"), recursive=True)]
if not todo:
    raise SystemExit("ERROR: no zip file in " + os.path.join(here, "assets"))
while todo:
    source, folder = todo.pop()
    print("ZIP", os.path.relpath(source, here))
    with zipfile.ZipFile(source) as z:
        for i in z.infolist():
            kind = os.path.splitext(i.filename)[1].lower()
            path = os.path.abspath(os.path.join(folder, i.filename))
            safe = path.startswith(folder + os.sep) and kind in KINDS and i.file_size < 2e9
            print(f"{i.file_size:>12} {i.filename}{'' if safe or i.is_dir() else '   NOT UNPACKED'}")
            if safe and not os.path.exists(path):
                z.extract(i, folder)
            if safe and kind == ".zip":
                todo.append((path, path[:-4]))
