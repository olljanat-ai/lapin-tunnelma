"""Puts raw pictures from tools/render/reindeer.c on one sheet. No rendering.

./tools/win/blender.ps1 blender/forest_reindeer/look.py --out look_01 WIDTHxHEIGHT SMALLER COLUMNS cache/a.raw cache/b.raw ...
"""
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--out") + 1:]
path = os.path.join(here, "review", args[0] + ".png")
if os.path.exists(path):
    raise SystemExit("ERROR: this name is used already, choose a new one")
(w, h), k, columns = (int(n) for n in args[1].split("x")), int(args[2]), int(args[3])
cells = []
for name in args[4:]:
    for a in np.fromfile(os.path.join(here, name), np.float32).reshape(-1, h, w, 4):
        a[..., :3] *= a[..., 3:]
        a = a.reshape(h // k, k, w // k, k, 4).mean((1, 3))
        cells.append(np.clip(a[..., :3] + .36 * (1 - a[..., 3:]), 0, 1) ** (1 / 2.2))
while len(cells) % columns:
    cells.append(np.ones_like(cells[0]))
sheet = np.vstack([np.hstack(cells[i:i + columns]) for i in range(0, len(cells), columns)])
data = np.ascontiguousarray((sheet * 255 + .5).astype(np.uint8))
out = oiio.ImageOutput.create(path)
out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
out.write_image(data)
out.close()
print("saved", path, data.shape)
