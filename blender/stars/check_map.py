"""Checks the star map: which way it is turned, how sharp it is, and where Orion stands in the sky. CPU only.

./tools/win/blender.ps1 blender/stars/check_map.py

Looks for five stars of Orion at their known coordinates, in the four possible ways to turn the map. Then draws the raw map
as seen from latitude 67.5 N towards the south: out/assets/map_view.png and map_orion.png.
"""
import math
import os

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(here, "assets", "starmap", "starmap_2020_16k.exr")
OUT = os.path.join(here, "out", "assets")
LATITUDE = math.radians(67.5)
SIDEREAL = 5.3 * 15  # degrees: 15 January at 22.00 Finnish time in western Lapland
FOCAL, HORIZON = .50, .667  # focal length as part of the width, row of the horizon as part of the height
# Right ascension and declination (J2000, degrees), magnitude
ORION = {"Betelgeuse": (88.793, 7.407, .5), "Rigel": (78.634, -8.202, .1), "Bellatrix": (81.283, 6.350, 1.6),
         "Saiph": (86.939, -9.670, 2.1), "Alnilam": (84.053, -1.202, 1.7)}


def write(path, picture):
    data = (np.clip(picture, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)
    out = oiio.ImageOutput.create(path)
    out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(np.ascontiguousarray(data))
    out.close()


def place(ra, dec, mirrored, flipped, w, h):
    x = (.5 + (1 if mirrored else -1) * ra / 360) % 1 * w
    y = (.5 + (1 if flipped else -1) * dec / 180) * h
    return x, y


os.makedirs(OUT, exist_ok=True)
sky = oiio.ImageBuf(MAP).get_pixels(oiio.FLOAT)[..., :3]
h, w = sky.shape[:2]
grey = sky @ np.array([.2126, .7152, .0722], np.float32)
print("MAP", w, h, "largest", float(grey.max()), "percentiles 50 90 99 99.9", np.percentile(grey[::4, ::4], (50, 90, 99, 99.9)))

best = None
for mirrored in (False, True):
    for flipped in (False, True):
        found = []
        for ra, dec, _ in ORION.values():
            x, y = (int(v) for v in place(ra, dec, mirrored, flipped, w, h))
            found.append(float(grey[y - 6:y + 7, x - 6:x + 7].max()))
        print("TURN mirrored", mirrored, "flipped", flipped, "peaks", np.round(found, 2))
        if best is None or min(found) > best[0]:
            best = (min(found), mirrored, flipped)
_, mirrored, flipped = best
print("USING mirrored", mirrored, "flipped", flipped)

for name, (ra, dec, magnitude) in ORION.items():
    x, y = place(ra, dec, mirrored, flipped, w, h)
    part = sky[int(y) - 12:int(y) + 13, int(x) - 12:int(x) + 13]
    g = part @ np.array([.2126, .7152, .0722], np.float32)
    j, i = np.unravel_index(g.argmax(), g.shape)
    hour = math.radians(SIDEREAL - ra)
    d = math.radians(dec)
    south = math.sin(LATITUDE) * math.cos(d) * math.cos(hour) - math.cos(LATITUDE) * math.sin(d)
    west = math.cos(d) * math.sin(hour)
    up = math.cos(LATITUDE) * math.cos(d) * math.cos(hour) + math.sin(LATITUDE) * math.sin(d)
    print(f"STAR {name}: mag {magnitude}, off by {i - 12 - x % 1 + .5:.1f} {j - 12 - y % 1 + .5:.1f} points, peak {g.max():.2f}, "
          f"wider than half {(g > g.max() / 2).sum()}, sum {g.sum():.1f}, colour {np.round(part.sum((0, 1)) / part.sum() * 3, 2)}, "
          f"altitude {math.degrees(math.asin(up)):.1f}, west of south {math.degrees(math.atan2(west, south)):.1f}, "
          f"in the picture {.5 + FOCAL * west / south:.3f} {HORIZON - FOCAL * 16 / 9 * up / south:.3f}")


def view(width, height, x0, x1, y0, y1):
    """The map through a level camera that looks south: west is on the right."""
    px, py = np.meshgrid(x0 + (np.arange(width) + .5) / width * (x1 - x0), y0 + (np.arange(height) + .5) / height * (y1 - y0))
    west, up, south = (px - .5) / FOCAL, (HORIZON - py) * 9 / 16 / FOCAL, np.ones_like(px)
    size = np.sqrt(west ** 2 + up ** 2 + 1)
    west, up, south = west / size, up / size, south / size
    dec = np.arcsin(up * math.sin(LATITUDE) - south * math.cos(LATITUDE))
    hour = np.arctan2(west, south * math.sin(LATITUDE) + up * math.cos(LATITUDE))
    x, y = place(SIDEREAL - np.degrees(hour), np.degrees(dec), mirrored, flipped, w, h)
    picture = sky[np.clip(y.astype(int), 0, h - 1), x.astype(int) % w]
    return np.where((up > 0)[..., None], picture, .02)


write(os.path.join(OUT, "map_view.png"), 1 - np.exp(-3 * view(1920, 1080, 0, 1, 0, 1)))
write(os.path.join(OUT, "map_orion.png"), 1 - np.exp(-3 * view(1280, 720, .3, .75, 0, .45)))
print("saved", OUT)
