"""Does the bear walk through a tree? Right after move.py, no layers needed.

./tools/win/blender.ps1 blender/forest_bear/check_trees.py

All that the camera sees 0.25-1.2 m above the snow, against the body as a line 1.1 m long. Half a body with fur is about 0.36 m.
Only the sides of the trees that the camera sees are known.
"""
import os

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
text = open(os.path.join(here, "path.py"), encoding="utf-8").read().rstrip()
space = {"__file__": os.path.join(here, "path.py"), "__name__": "path"}
exec(compile(text[:-len("main()")], "path.py", "exec"), space)
way, F = space["way"], space["F"]
motion = np.load(os.path.join(here, "cache", "motion.npz"))
body, (first, last) = motion["body"], motion["seen"]
depth = way.load()[1]
v, u = np.mgrid[0:way.H, 0:way.W]
near = (depth > 9) & (depth < 22)
Y = depth[near]
X, Z = (u[near] + .5 - way.W / 2) / F * Y, way.EYE + (way.H * way.forest["HORIZON"] - v[near] - .5) / F * Y
above = Z - way.ground(X, Y)
keep = (above > .25) & (above < 1.2)
tx, ty, high, best = X[keep], Y[keep], above[keep], []
for n in range(first, last + 1, 3):
    x, y = body[n - 1, :2]
    dx, dy = body[min(n + 5, 899), :2] - body[n - 7, :2]
    if np.hypot(dx, dy) > .1:
        turn = np.arctan2(dy, dx)
    along, side = (tx - x) * np.cos(turn) + (ty - y) * np.sin(turn), -(tx - x) * np.sin(turn) + (ty - y) * np.cos(turn)
    gap = np.hypot(np.maximum(np.abs(along) - .55, 0), side)
    i = gap.argmin()
    best.append((gap[i], n, x, y, tx[i], ty[i], high[i], (gap < .36).sum()))
print("nearest tree, branch or stalk to the middle line of the body:")
for g in sorted(best)[:12]:
    print("   %.2f m in frame %d, bear at %.1f %.1f, tree at %.1f %.1f, %.2f m high, %d pixels inside the body" % g)
