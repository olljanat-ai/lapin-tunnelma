"""The night sky over the fells: real stars as sharp points, and a faint Milky Way. CPU only.

./tools/win/blender.ps1 blender/stars/sky.py extract          first, once: finds the stars in NASA's map, cache/stars.npz
./tools/win/blender.ps1 blender/stars/sky.py still 01         the sky alone, review/still_01.png and out/zoom/01_orion.png

The camera is level and looks south from latitude 67.5 N, so west is on the right. compose.py uses these functions.
"""
import math
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(here, "assets", "starmap", "starmap_2020_16k.exr")
FOUND = os.path.join(here, "cache", "stars.npz")
LATITUDE = math.radians(67.5)
SIDEREAL = 5.3 * 15  # degrees: 15 January at 22.00 Finnish time in western Lapland
FOCAL, HORIZON = .50, .667  # focal length as part of the width, row of the horizon as part of the height
FAINTEST = 6.0
# Right ascension, declination, magnitude: they tell how the light in the map relates to magnitudes.
KNOWN = {"Sirius": (101.287, -16.716, -1.46), "Rigel": (78.634, -8.202, .13), "Betelgeuse": (88.793, 7.407, .5),
         "Aldebaran": (68.980, 16.509, .86), "Bellatrix": (81.283, 6.350, 1.64), "Alnilam": (84.053, -1.202, 1.69),
         "Saiph": (86.939, -9.670, 2.07), "Mintaka": (83.002, -.299, 2.23), "Cursa": (76.962, -5.086, 2.79),
         "Pi3 Ori": (72.460, 6.961, 3.19), "Eta Ori": (81.119, -2.397, 3.36), "Tau Ori": (79.402, -6.844, 3.60),
         "Pi1 Ori": (73.724, 10.151, 4.65)}
GREY = np.array([.2126, .7152, .0722], np.float32)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def write(path, picture):
    """8 bits with a little noise, so that the smooth sky gets no bands. The picture is linear."""
    rng = np.random.default_rng(1)
    shown = np.clip(picture, 0, 1) ** (1 / 2.2) * 255
    shown = shown + (rng.random(shown.shape[:2]) + rng.random(shown.shape[:2]) - 1)[..., None] * .8
    data = np.clip(shown + .5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = oiio.ImageOutput.create(path)
    out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(np.ascontiguousarray(data))
    out.close()


def blur(a, sigma):
    r = int(3 * sigma) + 1
    k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        padded = np.pad(a, [(r, r) if i == axis else (0, 0) for i in range(a.ndim)], "edge")
        a = sum(k[i] * np.take(padded, np.arange(i, i + a.shape[axis]), axis) for i in range(2 * r + 1))
    return a.astype(np.float32)


def extract():
    full = oiio.ImageBuf(MAP).get_pixels(oiio.FLOAT)[..., :3]
    h, w = full.shape[:2]
    x0, y0 = int(w * .080) // 16 * 16, int(h * .25) // 16 * 16
    part = full[y0:y0 + 3200, x0:x0 + 6432].copy()
    del full
    grey = part @ GREY
    rows, columns = grey.shape[0] // 16, grey.shape[1] // 16
    blocks = part.reshape(rows, 16, columns, 16, 3).transpose(0, 2, 1, 3, 4).reshape(rows, columns, 256, 3)
    under = np.median(blocks, 2).astype(np.float32)  # what lies between the stars
    excess = np.maximum(grey - (under @ GREY).repeat(16, 0).repeat(16, 1), 0)
    soft = sum(np.roll(excess, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9
    top = np.ones(soft.shape, bool)
    for a in range(-2, 3):
        for b in range(-2, 3):
            if a or b:
                top &= soft >= np.roll(soft, (a, b), (0, 1))
    top[:12], top[-12:], top[:, :12], top[:, -12:] = False, False, False, False
    y, x = np.nonzero(top & (soft > .02))
    order = np.argsort(-soft[y, x], kind="stable")[:12000]
    y, x = y[order], x[order]
    stars, taken = [], np.zeros(grey.shape, bool)
    for j, i in zip(y, x):
        if taken[j, i]:
            continue
        r = 8 if soft[j, i] > .8 else 5 if soft[j, i] > .4 else 3
        box = np.s_[j - r:j + r + 1, i - r:i + r + 1]
        taken[box] = True
        light = excess[box]
        total = light.sum()
        a, b = np.mgrid[-r:r + 1, -r:r + 1]
        colour = (part[box] * light[..., None]).sum((0, 1))
        px, py = x0 + i + .5 + (light * b).sum() / total, y0 + j + .5 + (light * a).sum() / total
        stars.append(((.5 - px / w) * 360, (.5 - py / h) * 180, total, *(colour / (colour @ GREY))))
    stars = np.array(stars)
    sums, magnitudes = [], []
    for name, (ra, dec, magnitude) in KNOWN.items():
        near = np.hypot((stars[:, 0] - ra) * math.cos(math.radians(dec)), stars[:, 1] - dec)
        k = near.argmin()
        print(f"KNOWN {name}: mag {magnitude}, light {stars[k, 2]:.2f}, off by {near[k]:.3f} degrees")
        sums.append(stars[k, 2])
        magnitudes.append(magnitude)
    line = np.polyfit(np.log10(sums), magnitudes, 2)
    print("fit error", np.round(np.polyval(line, np.log10(sums)) - magnitudes, 2))
    # Below the faintest known star the light in the map is not cut off, so it follows the definition of a magnitude.
    log, least = np.log10(stars[:, 2]), np.log10(min(sums))
    mag = np.where(log > least, np.polyval(line, np.maximum(log, least)), np.polyval(line, least) - 2.5 * (log - least))
    for name, (ra, dec, magnitude) in KNOWN.items():  # the brightest get their true value
        k = np.hypot((stars[:, 0] - ra) * math.cos(math.radians(dec)), stars[:, 1] - dec).argmin()
        mag[k] = magnitude
    print("stars", len(stars), "brighter than 2 3 4 5 5.6 6:", [int((mag < m).sum()) for m in (2, 3, 4, 5, 5.6, 6)])
    os.makedirs(os.path.dirname(FOUND), exist_ok=True)
    np.savez(FOUND, ra=stars[:, 0], dec=stars[:, 1], mag=mag, colour=stars[:, 3:], milky=blur(under, 3.0),
             origin=(x0, y0), size=(w, h))


def star_list():
    """Stars in the picture: x and y as parts of the width and height, magnitude after the air has dimmed it, colour, height."""
    f = np.load(FOUND)
    hour, dec = np.radians(SIDEREAL - f["ra"]), np.radians(f["dec"])
    south = math.sin(LATITUDE) * np.cos(dec) * np.cos(hour) - math.cos(LATITUDE) * np.sin(dec)
    west = np.cos(dec) * np.sin(hour)
    up = math.cos(LATITUDE) * np.cos(dec) * np.cos(hour) + math.sin(LATITUDE) * np.sin(dec)
    seen = (south > .1) & (up > .005)
    x, y = .5 + FOCAL * west / np.maximum(south, .1), HORIZON - FOCAL * 16 / 9 * up / np.maximum(south, .1)
    height = np.degrees(np.arcsin(np.clip(up, -1, 1)))
    air = 1 / (np.maximum(up, 0) + .5057 * (np.maximum(height, 0) + 6.08) ** -1.6364)
    mag = f["mag"] + .13 * (air - 1)
    seen &= (x > -.01) & (x < 1.01) & (y > -.01) & (mag < FAINTEST)
    return x[seen], y[seen], mag[seen], f["colour"][seen], height[seen]


def background(width, height):
    px, py = np.meshgrid((np.arange(width) + .5) / width, (np.arange(height) + .5) / height)
    west, up, south = (px - .5) / FOCAL, (HORIZON - py) * 9 / 16 / FOCAL, np.ones_like(px)
    size = np.sqrt(west ** 2 + up ** 2 + 1)
    west, up, south = west / size, np.maximum(up, 0) / size, south / size
    # Moonlit air: deep blue, a little paler towards the horizon.
    low, middle, high = (np.array(c, np.float32) for c in ((.0125, .0280, .0670), (.0040, .0118, .0400), (.0017, .0060, .0240)))
    a = np.degrees(np.arcsin(up))[..., None]
    colour = low + (middle - low) * ss(-3, 15, a)
    colour = colour + (high - colour) * ss(8, 44, a)
    dec = np.degrees(np.arcsin(up * math.sin(LATITUDE) - south * math.cos(LATITUDE)))
    hour = np.degrees(np.arctan2(west, south * math.sin(LATITUDE) + up * math.cos(LATITUDE)))
    f = np.load(FOUND)
    milky, (x0, y0), (w, h) = f["milky"] @ GREY, f["origin"], f["size"]
    u = ((.5 - (SIDEREAL - hour) / 360) * w - x0) / 16 - .5
    v = ((.5 - dec / 180) * h - y0) / 16 - .5
    u, v = np.clip(u, 0, milky.shape[1] - 1.01), np.clip(v, 0, milky.shape[0] - 1.01)
    i, j = u.astype(int), v.astype(int)
    fu, fv = u - i, v - j
    m = ((milky[j, i] * (1 - fu) + milky[j, i + 1] * fu) * (1 - fv) + (milky[j + 1, i] * (1 - fu) + milky[j + 1, i + 1] * fu) * fv)
    m = np.maximum(m - np.percentile(m, 20), 0) / np.percentile(m, 99)
    glow = (m * ss(1, 16, a[..., 0]))[..., None] * np.array([.0100, .0135, .0195], np.float32)
    return (colour + glow).astype(np.float32)


def star_look(mag, colour):
    """Light, colour, and the parts of a star: size in points of a 1920 wide picture, and share of the light."""
    light = 2.9 * 10 ** (-.4 * .60 * mag)  # weaker contrast than in nature: a screen cannot show the full range
    parts = [(.62 + .13 * max(3.6 - mag, 0) ** .9, 1.0)]
    if mag < 1.8:
        parts.append((2.6 + .5 * (1.8 - mag), .030))  # a trace of glow around the brightest
    return light, 1 + (colour - 1) * .75, parts


def add_stars(picture):
    """Draws the stars as small round points."""
    height, width = picture.shape[:2]
    scale = width / 1920
    for x, y, mag, colour, _ in zip(*star_list()):
        light, colour, parts = star_look(mag, colour)
        for sigma, amount in parts:
            s = max(sigma * scale, .5)
            amount = amount * light * (sigma * scale / s) ** 2
            r = int(4 * s) + 1
            cx, cy = x * width - .5, y * height - .5
            i0, i1 = max(int(cx) - r, 0), min(int(cx) + r + 2, width)
            j0, j1 = max(int(cy) - r, 0), min(int(cy) + r + 2, height)
            if i0 >= i1 or j0 >= j1:
                continue
            spot = np.exp(-.5 * ((np.arange(i0, i1) - cx) / s) ** 2)[None] * np.exp(-.5 * ((np.arange(j0, j1) - cy) / s) ** 2)[:, None]
            picture[j0:j1, i0:i1] += (spot * amount)[..., None].astype(np.float32) * colour.astype(np.float32)
    return picture


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "extract":
        extract()
        return
    path = os.path.join(here, "review", f"still_{args[1]}.png")
    if os.path.exists(path):
        raise SystemExit("ERROR: " + path + " exists already, choose a new number")
    picture = add_stars(background(1920, 1080))
    print("stars drawn", len(star_list()[0]))
    write(path, picture)
    write(os.path.join(here, "out", "zoom", args[1] + "_orion.png"), picture[90:540, 660:1180].repeat(2, 0).repeat(2, 1))
    print("saved", path)


if __name__ == "__main__":
    main()
