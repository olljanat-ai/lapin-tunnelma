"""Stage 2: measures the feet of the included hop, and where the finished forest hides a hare. No rendering.

./tools/win/blender.ps1 blender/forest_hare/measure.py
"""
import os
import sys

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
import hare as animal  # noqa: E402

h = animal.Hare(3000)
print("HOP frame: lowest z and mean y (cm) of the feet FL FR BL BR, then the pelvis y z and chest z")
for f in range(1, 27):
    h.use("Rabbit_WalkSlow_F", f)
    p = h.update()
    row = []
    for leg in ("LegFL", "LegFR", "LegBL", "LegBR"):
        q = p[h.w[:, h.names.index(leg + "Ankle")] > .5]
        row.append(f"{q[:, 2].min() * 100:6.1f}{q[:, 1].mean() * 100:7.1f}")
    a, b = h.at("Pelvis") * animal.SIZE * 100, h.at("Chest") * animal.SIZE * 100
    print(f"{f:3}", " |".join(row), f" | {a.y:6.1f}{a.z:6.1f} {b.z:6.1f}")
h.sit()
p = h.update()
print("SIT", [(leg, (p[h.w[:, h.names.index(leg + "Ankle")] > .5].mean(0) * 100).round(1).tolist()) for leg in ("LegFL", "LegFR", "LegBL", "LegBR")])

raw = np.memmap(os.path.join(here, "..", "snowfall", "cache", "final", "scene.bin"), np.int32, "r")
w, t, dw, dh = raw[:4]
depth = np.memmap(os.path.join(here, "..", "snowfall", "cache", "final", "scene.bin"), np.float32, "r",
                  offset=16 + int(w) * int(t) * 12 + int(t) * 12, shape=(int(dh), int(dw)))
text = open(os.path.join(here, "..", "snowfall", "scene.py"), encoding="utf-8").read().rstrip()
space = {"__file__": os.path.join(here, "..", "snowfall", "scene.py"), "__name__": "snowfall"}
exec(compile(text[:-len("main()")], "scene.py", "exec"), space)
ground, F, eye = space["ground"], .62 * 3840, float(space["ground"](0, 0)) + 1.75
print("HIDDEN share (0-9) of a hare 50 cm wide and 35 cm high; rows y, columns x from 0 to 8 in steps of .4")
for y in np.arange(7.5, 20.1, .5):
    line = ""
    for x in np.arange(0, 8.1, .4):
        xs, zs = np.meshgrid(np.linspace(x - .25, x + .25, 9), np.linspace(.03, .35, 9))
        z = ground(xs, np.full_like(xs, y)) + zs
        c, r = 1920 + F * xs / y, 2160 * .64 - F * (z - eye) / y
        inside = c < 3839
        seen = depth[r.astype(int), np.minimum(c.astype(int), 3839)] > y - .25
        line += str(int(9.99 * (1 - (seen & inside).mean())))
    print(f"{y:5.1f} {line}")
