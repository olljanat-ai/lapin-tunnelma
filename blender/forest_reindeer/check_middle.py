"""Jumps from frame to frame while both animals are well in view, for each animal and for the antlers. After forest_hare/check_visit.py.

./tools/win/blender.ps1 blender/forest_reindeer/check_middle.py --folder visit_01 [--frames 165 690]
With --trees only the distance to the trees, right after move.py: no layers are needed.
"""
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import path as way  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
folder = os.path.join(here, "cache", args[args.index("--folder") + 1])
a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (165, 690)
visit = np.load(os.path.join(here, "cache", "visit.npz"))
F, rows = .62 * 3840, []

# Trees: all that the camera sees of them .25-1.3 m above the snow, against the body as a line with the length of the animal
depth = way.load()[1]
v, u = np.mgrid[0:way.H, 0:way.W]
near = (depth > 9) & (depth < 22)
Y = depth[near]
X, Z = (u[near] + .5 - way.W / 2) / F * Y, way.EYE + (way.H * way.forest["HORIZON"] - v[near] - .5) / F * Y
above = Z - way.ground(X, Y)
for name, k in (("mother", 1), ("calf", .7)):
    keep = (above > .25 * k) & (above < 1.3 * k)
    tx, ty, best = X[keep], Y[keep], []
    for n in range(31, 871, 3):
        x, y, _, turn = visit[name + "_place"][n - 1]
        dx, dy = tx - x, ty - y
        along, side = dx * np.cos(turn) + dy * np.sin(turn), -dx * np.sin(turn) + dy * np.cos(turn)
        gap = np.hypot(np.maximum(np.abs(along) - .75 * k, 0), side)
        i = gap.argmin()
        best.append((gap[i], n, x, y, tx[i], ty[i]))
    print(f"{name}: tree nearest to the middle line of the body (half a body is about {.22 * k:.2f} m):")
    for g in sorted(best)[:3]:
        print("   %.2f m in frame %d, animal at %.1f %.1f, tree at %.1f %.1f" % g)
if "--trees" in args:
    sys.exit()
for n in range(a, b + 1):
    data = open(os.path.join(folder, f"{n:04}.bin"), "rb").read()
    x, y, w, h = np.frombuffer(data, np.int32, 4)
    light = np.frombuffer(data, np.float32, w * h * 4, 20).reshape(h, w, 4)
    m, c = visit["mother_place"][n - 1], visit["calf_place"][n - 1]
    cut = int(np.clip(((m[0] - .66) / m[1] + (c[0] + .60) / c[1]) / 2 * F + 1920 - x, 0, w))
    row = []
    for part in (light[:, cut:], light[:, :cut]):
        cover = part[..., 3]
        row += [cover.sum(), part[..., :3].sum() / max(cover.sum(), 1) / 3]
    # The antlers: brownish, thin cover in the columns of the head, above the back
    # The window has soft edges and follows the animal, not the box of the layer, which moves in steps of 6 pixels
    us, vs = np.arange(x, x + w) + .5, np.arange(y, y + h) + .5
    left = (m[0] + .45) / m[1] * F + 1920
    low = 2160 * way.forest["HORIZON"] - F * (m[2] + .085 + 1.10 - way.EYE) / m[1]
    window = np.clip((us - left) / 12, 0, 1)[None] * np.clip((low - vs) / 12, 0, 1)[:, None]
    top = light[..., 3] * window
    row += [top.sum(), (np.sqrt(np.clip(light[..., 3] * (1 - light[..., 3]), 0, 1)) * window).sum()]
    rows.append(row)
v = np.array(rows)
for i, name in enumerate(("mother size", "mother light", "calf size", "calf light", "antlers cover", "antlers thin pixels")):
    # Against at least the usual size: the antler window is empty while the head is down
    jump = np.abs(v[1:-1, i] - (v[:-2, i] + v[2:, i]) / 2) / np.maximum(np.abs(v[1:-1, i]), np.median(v[:, i])) * 100
    worst = np.argsort(-jump)[:5]
    print(f"{name}: jump % median {np.median(jump):.2f}, worst", ", ".join(f"{a + 1 + k}: {jump[k]:.1f}" for k in worst))
