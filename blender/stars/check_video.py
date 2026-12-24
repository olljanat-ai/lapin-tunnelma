"""Checks the frames of tools/render/stars.c: missing frames, loop point, flicker, and how much each part moves. CPU only.

./tools/win/blender.ps1 blender/stars/check_video.py preview 300 01

Writes out/zoom/video_NN_change.png (how much each point changes during the loop, 12 times stronger) and
video_NN_frames.png (the valley and the snow in front in six evenly spaced frames).
"""
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import sky  # noqa: E402

folder, count, number = sys.argv[sys.argv.index("--") + 1:][:3]
folder, count = os.path.join(here, "out", folder), int(count)


def load(i):
    with open(os.path.join(folder, f"{i:04d}.ppm"), "rb") as f:
        w, h = (int(v) for v in f.readline().split()[1:3])
        return np.frombuffer(f.read(), np.uint8).reshape(h, w, 3)


missing = [i for i in range(1, count + 1) if not os.path.exists(os.path.join(folder, f"{i:04d}.ppm"))]
print("missing", missing)
if missing:
    raise SystemExit(1)
first = before = load(1)
h, w = first.shape[:2]
x, y, mag, _, up = sky.star_list()
low, high = first.copy(), first.copy()
places = [(int(b * h), int(a * w)) for a, b in zip(x, y)]
inside = [k for k, (j, i) in enumerate(places) if 2 <= j < h - 2 and 2 <= i < w - 2]
steps, means, lights, tiles = [], [], [], []
parts = {"sky": np.s_[:int(.6 * h)], "valley": np.s_[int(.66 * h):int(.77 * h)], "snow": np.s_[int(.84 * h):]}
moves = {k: [] for k in parts}
for n in range(1, count + 1):
    a = load(n)
    if n > 1:
        change = np.abs(a.astype(np.int16) - before)
        steps.append(change.mean())
        for k, part in parts.items():
            moves[k].append(change[part].mean())
    means.append(a.mean())
    low, high = np.minimum(low, a), np.maximum(high, a)
    lights.append([a[places[k][0] - 1:places[k][0] + 2, places[k][1] - 1:places[k][1] + 2].sum() for k in inside])
    if (n - 1) % (count // 6) == 0 and len(tiles) < 6:
        tiles.append(np.concatenate([a[int(.62 * h):int(.80 * h)], a[int(.84 * h):]], 0))
    before = a
loop = np.abs(first.astype(np.int16) - before)
print(f"brightness {min(means):.3f} to {max(means):.3f} of 255")
print(f"step: average {np.mean(steps):.4f}, largest {max(steps):.4f}, last to first {loop.mean():.4f}")
for k, part in parts.items():
    print(f"  {k}: average {np.mean(moves[k]):.4f}, largest {max(moves[k]):.4f}, last to first {loop[part].mean():.4f}, "
          f"changes most by {(high[part].astype(int) - low[part]).max()}")
lights = np.array(lights, float)
swing = (lights.max(0) - lights.min(0)) / lights.mean(0)
quick = np.abs(np.diff(lights, axis=0)).max(0) / lights.mean(0)
for a, b in ((0, 8), (8, 16), (16, 25), (25, 45)):
    k = [n for n, s in enumerate(inside) if a <= up[s] < b]
    print(f"stars {a}-{b} degrees high: {len(k)}, change in the loop {swing[k].mean():.3f}, biggest in one frame {quick[k].max():.3f}")
sky.write(os.path.join(here, "out", "zoom", f"video_{number}_change.png"), np.clip((high.astype(float) - low) / 255 * 12, 0, 1) ** 2.2)
sky.write(os.path.join(here, "out", "zoom", f"video_{number}_frames.png"),
          (np.concatenate([np.concatenate(tiles[r:r + 2], 1) for r in (0, 2, 4)], 0) / 255.) ** 2.2)
