"""How fast do the flames rise and the light flicker? Reads rendered 1280x720 frames of the fixed camera.

./tools/win/blender.ps1 blender/campfire/check_speed.py blender/campfire/out/preview_05 100 400
"""
import os
import sys

import bpy
import numpy as np

folder, first, last = sys.argv[sys.argv.index("--") + 1:][:3]
rows, light = [], []
for i in range(int(first), int(last) + 1):
    image = bpy.data.images.load(os.path.join(os.path.abspath(folder), f"{i:04d}.png"))
    w, h = image.size
    a = np.empty(w * h * image.channels, np.float32)
    image.pixels.foreach_get(a)
    bpy.data.images.remove(image)
    a = a.reshape(h, w, -1)  # row 0 is the lowest
    rows.append(a[230:470, 500:760, 0].clip(0.35).mean(1))  # red, above the logs: only flames are this bright
    light.append(float(a[30:150, 500:900, :3].mean()))  # snow in front of the fire
rows, light = np.array(rows), np.array(light)
rows = rows - rows.mean(0)

METRES = 4.3 * 36 / 40 / 1280  # one pixel at the distance of the fire
for low in (60, 100, 140):
    up = 24
    best = []
    for lag in range(0, 16):
        a, b = rows[:len(rows) - lag, low], rows[lag:, low + up]
        best.append(float((a * b).mean() / (a.std() * b.std() + 1e-9)))
    lag = int(np.argmax(best))
    # Finer than one frame: the top of a parabola through the three best values.
    if 0 < lag < 15:
        l, m, r = best[lag - 1:lag + 2]
        lag += 0.5 * (l - r) / (l - 2 * m + r)
    speed = up * METRES * 30 / lag if lag else float("inf")
    print(f"flames {low * METRES:.2f} m above the logs rise about {speed:.1f} m/s (match {max(best):.2f})")

print(f"light on the snow: average {light.mean():.4f}, varies {light.std() / light.mean() * 100:.1f} %, "
      f"change in a frame {np.abs(np.diff(light)).mean() / light.mean() * 100:.2f} %")
power = np.abs(np.fft.rfft((light - light.mean()) * np.hanning(len(light)))) ** 2
f = np.fft.rfftfreq(len(light), 1 / 30)
for a, b in ((0, 0.5), (0.5, 1), (1, 2), (2, 4), (4, 15)):
    print(f"  {a}-{b} times a second: {power[(f > a) & (f <= b)].sum() / power[1:].sum() * 100:.0f} %")
