"""Checks the finished frames of the visit by numbers.

./tools/win/blender.ps1 blender/forest_hare/check_visit.py <layers> <frames with the hare> <the same frames without it>

Frames 1-30 and 871-900 must be the same in both folders. Then, from the layers: jumps in the hare's size, light or place
and in the strength of its shadow, each compared with the average of the frame before and after it.
"""
import os
import sys

import numpy as np

layers, frames, plain = sys.argv[sys.argv.index("--") + 1:][:3]


def picture(folder, n):
    data = open(os.path.join(folder, f"{n:04}.ppm"), "rb").read()
    head, rest = data.split(b"\n", 1)
    w, h = map(int, head.split()[1:3])
    return np.frombuffer(rest, np.uint8).reshape(h, w, 3).astype(int)


bad = [n for n in [*range(1, 31), *range(871, 901)] if (picture(frames, n) != picture(plain, n)).any()]
missing = [n for n in range(1, 901) if not os.path.exists(os.path.join(frames, f"{n:04}.ppm"))]
print("SEAMS different frames of the 60:", bad or "none", "| missing frames:", missing or "none")

names = sorted(f for f in os.listdir(layers) if f.endswith(".bin") and f != "tracks.bin")
number = np.array([int(n[:4]) for n in names])
rows = []
for n in names:
    data = open(os.path.join(layers, n), "rb").read()
    x, y, w, h = np.frombuffer(data, np.int32, 4)
    light = np.frombuffer(data, np.float32, w * h * 4, 20).reshape(h, w, 4)
    at = 20 + w * h * 16
    _, _, sw, sh = np.frombuffer(data, np.int32, 4, at)
    snow = np.frombuffer(data, np.float32, sw * sh * 4, at + 16).reshape(sh, sw, 4)
    cover = light[..., 3]
    area = cover.sum()
    ys, xs = np.mgrid[:h, :w]
    shade = (1 - snow[..., :3].mean(2)).sum()
    edge = np.abs(np.concatenate([snow[0, :, :3], snow[-1, :, :3], snow[:, 0, :3], snow[:, -1, :3]]) - 1).max()
    if not np.isfinite(light).all() or not np.isfinite(snow).all():
        print("BROKEN VALUES in", n)
    rows.append((area, light[..., :3].sum() / max(area, 1) / 3, x + (cover * xs).sum() / max(area, 1),
                 y + (cover * ys).sum() / max(area, 1), shade, edge))
v = np.array(rows)
print("LAYERS", len(names), "from", number[0], "to", number[-1], "| gaps:", [int(a) for a in number[:-1][np.diff(number) > 1]] or "none")
print("shadow at the edge of its box, largest:", v[:, 5].max().round(4))
for i, (name, relative) in enumerate((("size", 1), ("light", 1), ("x (4K pixels)", 0), ("y (4K pixels)", 0), ("shadow", 1))):
    jump = np.abs(v[1:-1, i] - (v[:-2, i] + v[2:, i]) / 2) / (np.maximum(np.abs(v[1:-1, i]), 1e-6) if relative else 1)
    worst = np.argsort(-jump)[:6]
    print(f"{name}: range {v[:, i].min():.3f} to {v[:, i].max():.3f}, jump median {np.median(jump):.4f}, worst",
          ", ".join(f"{number[k + 1]}: {jump[k]:.3f}" for k in worst))
