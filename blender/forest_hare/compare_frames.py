"""Checks that two folders hold exactly the same .ppm frames, value by value.

./tools/win/blender.ps1 blender/forest_hare/compare_frames.py <folder> <folder>
"""
import os
import sys

import numpy as np

a, b = sys.argv[sys.argv.index("--") + 1:]
names = [sorted(f for f in os.listdir(d) if f.endswith(".ppm")) for d in (a, b)]
if names[0] != names[1] or not names[0]:
    raise SystemExit(f"ERROR: different or no files: {len(names[0])} and {len(names[1])}")


def read(path):
    data = open(path, "rb").read()
    head, rest = data.split(b"\n", 1)
    w, h = map(int, head.split()[1:3])
    return np.frombuffer(rest, np.uint8).reshape(h, w, 3).astype(int)


different = 0
for n in names[0]:
    p, q = read(os.path.join(a, n)), read(os.path.join(b, n))
    if p.shape != q.shape or (p != q).any():
        different += 1
        if different <= 12 or p.shape[1] == 1920:
            d = np.abs(p - q)
            print(n, p.shape, "values that differ", int((d > 0).sum()), "largest", d.max(), "over 1:", int((d > 1).sum()),
                  "mean signed", round(float((q - p).mean()), 6))
print("compared", len(names[0]), "frames, different:", different)
if different:
    raise SystemExit(1)
