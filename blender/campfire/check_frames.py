"""Check a folder of rendered frames: missing or black frames, the loop point, jumps and flicker.

./tools/win/blender.ps1 blender/campfire/check_frames.py blender/campfire/out/draft_01 201
Writes sheet.png (16 evenly spaced frames, then the last two and the first two) next to the folder.
"""
import os
import sys

import bpy
import numpy as np

folder, count = sys.argv[sys.argv.index("--") + 1:][:2]
folder, count = os.path.abspath(folder), int(count)


def load(i):
    path = os.path.join(folder, f"{i:04d}.png")
    if not os.path.exists(path):
        return None
    image = bpy.data.images.load(path)
    w, h = image.size
    data = np.empty(w * h * image.channels, dtype=np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    data = data.reshape(h, w, -1)[:, :, :3]
    step = max(1, w // 640)
    h, w = h // step * step, w // step * step
    return data[:h, :w].reshape(h // step, step, w // step, step, 3).mean((1, 3))


picked = [1 + round(k * count / 16) for k in range(16)] + [count - 1, count, 1, 2]
tiles, means, steps, still = {}, [], [], []
missing = []
first = before = None
for i in range(1, count + 1):
    a = load(i)
    if a is None:
        missing.append(i)
        continue
    if i in picked:
        tiles[i] = a
    means.append(float(a.mean()))
    if before is not None:
        change = np.abs(a - before)
        h, w = change.shape[:2]
        steps.append((float(change.mean()), i))
        # The forest and sky at the sides should hardly change: what is left there is noise.
        still.append(float(np.concatenate([change[h * 2 // 3:, : w // 5], change[h * 2 // 3:, -w // 5:]], 1).mean()))
    else:
        first = a
    before = a
print("missing", missing)
print(f"brightness {min(means):.4f} to {max(means):.4f}, average {np.mean(means):.4f}")
values = np.array([s for s, _ in steps])
print(f"step between neighbours: average {values.mean():.5f}, largest {values.max():.5f}")
print("largest steps end at frames", [(i, round(s, 5)) for s, i in sorted(steps, reverse=True)[:6]])
loop = float(np.abs(first - before).mean())
print(f"last to first: {loop:.5f}, {(values < loop).mean() * 100:.0f} % of ordinary steps are smaller")
print(f"noise in the forest corners: average {np.mean(still):.5f}, largest {max(still):.5f} (1/255 = 0.0039)")

if not missing:
    rows = [np.concatenate([tiles[i][::2, ::2] for i in picked[r:r + 4]], 1) for r in range(0, 20, 4)]
    sheet = np.concatenate(rows[::-1], 0)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    out.pixels.foreach_set(np.concatenate([sheet, np.ones((*sheet.shape[:2], 1))], 2).astype(np.float32).ravel())
    out.filepath_raw = folder + "_sheet.png"
    out.file_format = "PNG"
    out.save()
    print("sheet", out.filepath_raw)
