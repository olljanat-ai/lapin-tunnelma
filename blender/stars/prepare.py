"""Saves the finished picture in parts for tools/render/stars.c, which adds the movement. CPU only.

./tools/win/blender.ps1 blender/stars/prepare.py --preset still

Writes cache/<preset>/scene.bin at half the size of the render: int32 width, height, number of stars; then float32: landscape
(RGB, already multiplied by its cover), cover, distance in metres, sky without stars (RGB); then for each star x, y (parts of
the width and height), degrees above the horizon, light, colour (RGB), size, size of the glow, share of the glow.
"""
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import compose  # noqa: E402
import sky  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
preset = args[args.index("--preset") + 1] if "--preset" in args else "still"
folder = os.path.join(here, "cache", "final" if preset == "tv4k" else preset)
land, alpha = compose.landscape(folder)
depth = np.minimum(compose.layer(compose.newest(folder, "depth_"), "depth"), 60000)[..., None]
land, alpha, depth = (compose.shrink(a, 2).astype(np.float32) for a in (land, alpha, depth))
height, width = land.shape[:2]
stars = []
for x, y, mag, colour, up in zip(*sky.star_list()):
    light, colour, parts = sky.star_look(mag, colour)
    glow = parts[1] if len(parts) > 1 else (0, 0)
    stars.append((x, y, up, light, *colour, parts[0][0], *glow))
path = os.path.join(folder, "scene.bin")
with open(path, "wb") as f:
    np.array([width, height, len(stars)], np.int32).tofile(f)
    for a in (land, alpha, depth, sky.background(width, height), np.array(stars, np.float32)):
        np.ascontiguousarray(a, np.float32).tofile(f)
print("saved", path, width, height, "stars", len(stars))
