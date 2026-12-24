"""Adds the sky and the haze to the rendered landscape and saves it for the C program. CPU only.

./tools/win/blender.ps1 blender/snowfall/prepare.py --preset still [--number 01]

Writes cache/<preset>/scene.bin: four int32 (width, height, width and height of the depth map), then float32 values:
the picture (linear RGB), the light of the flakes on each row (RGB), and the depth map in metres (1e6 = sky).
With --number also a picture without snowfall, review/still_NN.png, and zoomed-in parts in out/zoom/.
"""
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
HORIZON = .64
CLEAR, HAZE = 14.0, 62.0  # metres without haze, and the distance in which the view fades to 37 %
BLUE = np.array([.84, .97, 1.16], np.float32)  # colour of the light on the snow: blue shade, as in the photos
LIGHT = .33           # strength of the rendered light against the sky


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def read(path):
    file, parts, i = oiio.ImageInput.open(path), {}, 0
    if not file:
        raise SystemExit("ERROR: cannot read " + path)
    while file.seek_subimage(i, 0):
        spec = file.spec()
        data = file.read_image(i, 0, 0, spec.nchannels, "float")
        for c, name in enumerate(spec.channelnames):
            parts[name] = data[..., c]
        i += 1
    file.close()
    return parts


def layer(parts, name):
    found = {k.split(".")[-1]: v for k, v in parts.items() if name in k.split(".")}
    return next(iter(found.values())) if len(found) == 1 else np.stack([found[c] for c in "RGB"], -1)


def newest(folder, start):
    files = [os.path.join(folder, f) for f in os.listdir(folder) if f.startswith(start) and f.endswith(".exr")]
    if not files:
        raise SystemExit(f"ERROR: no {start} file in {folder}: run scene.py")
    return read(max(files, key=os.path.getmtime))


def sky(height):
    """Deep blue above, violet and a faint pink low behind the forest. Linear colours for each row."""
    up = np.clip((HORIZON - (np.arange(height) + .5) / height) / HORIZON, 0, 1)[:, None]
    low, violet, blue, top = (np.array(c, np.float32) for c in ((.185, .138, .245), (.108, .114, .255), (.039, .078, .235),
                                                                (.017, .044, .165)))
    c = low + (violet - low) * ss(.10, .34, up)
    c = c + (blue - c) * ss(.24, .66, up)
    return (c + (top - c) * ss(.55, 1.05, up)).astype(np.float32)


def tone(picture):
    """The same curve as in snowfall_real.c."""
    picture = np.clip(1 - np.exp(-1.55 * np.maximum(picture, 0)), 0, 1) ** (1 / 2.2)
    bright = picture @ np.array([.2126, .7152, .0722], np.float32)
    curve = bright + .8 * bright * (1 - bright) * (bright - .33)
    return np.clip(picture * (curve / np.maximum(bright, 1e-4))[..., None], 0, 1)


def write(path, picture):
    data = (np.clip(picture, 0, 1) * 255 + .5).astype(np.uint8)
    out = oiio.ImageOutput.create(path)
    out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(np.ascontiguousarray(data))
    out.close()


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    preset, number = option("--preset", "still"), option("--number", None)
    folder = os.path.join(here, "cache", "final" if preset == "tv4k" else preset)
    parts = newest(folder, "picture_")
    light, alpha = layer(parts, "light") * BLUE, layer(parts, "alpha")[..., None]
    depth = np.minimum(layer(newest(folder, "depth_"), "depth"), 1e6).astype(np.float32)
    height, width = light.shape[:2]
    rows = sky(height)[:, None]
    behind = np.broadcast_to(rows, light.shape)
    # Haze takes the colour of the sky low on the horizon, a little bluer and darker near the ground.
    fog = sky(height)[int(height * (HORIZON - .13))] * np.array([.86, .98, 1.02], np.float32)
    # Distance from the exact depth map. Blender's mist layer is random among needles and sprinkled them with dots.
    # Edge pixels where the map already shows open sky take the distance of the nearest thing beside them.
    metres = depth.copy()
    for _ in range(4):
        near = metres.copy()
        for axis in (0, 1):
            for way in (1, -1):
                near = np.minimum(near, np.roll(metres, way, axis))
        metres = np.where(depth > 9e5, near, depth)
    # Middle value of 3 x 3 pixels: single far pixels in the gaps between twigs would show as pale dots.
    around = [np.roll(metres, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    metres = np.minimum(np.median(np.stack(around), 0), 400)[..., None].astype(np.float32)
    seen = np.exp(-np.maximum(metres - CLEAR, 0) / HAZE)
    picture = light * LIGHT * seen + fog * (1 - seen) * alpha + behind * (1 - alpha)
    picture = np.maximum(picture, 0).astype(np.float32)
    # Light of the flakes in front of the open sky: pale and soft, a little lighter than the sky (the user's choice).
    # In front of the forest the C program uses its own colour, FLAKE, which is also the lighter part of this mix.
    flakes = (sky(height) * .6 + np.array([.150, .180, .285]) * .4).astype(np.float32)
    with open(os.path.join(folder, "scene.bin"), "wb") as f:
        np.array([width, height, depth.shape[1], depth.shape[0]], np.int32).tofile(f)
        for a in (picture, flakes, depth):
            np.ascontiguousarray(a).tofile(f)
    print("size", width, height, "depth map", depth.shape[::-1], "nearest", round(float(depth.min()), 2),
          "light", np.round(light[alpha[..., 0] > .9].mean(0), 3))
    if number:
        path = os.path.join(here, "review", f"still_{number}.png")
        if os.path.exists(path):
            raise SystemExit("ERROR: " + path + " exists already, choose a new number")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        zoom = os.path.join(here, "out", "zoom")
        os.makedirs(zoom, exist_ok=True)
        shown = tone(picture)
        write(path, shown)
        for name, (x0, y0, x1, y1) in {"left": (0, .25, .3, .8), "right": (.7, .25, 1, .8), "edge": (.3, .35, .7, .75),
                                       "ground": (.25, .68, .75, 1)}.items():
            part = shown[int(y0 * height):int(y1 * height), int(x0 * width):int(x1 * width)]
            times = max(1, 1280 // part.shape[1])
            write(os.path.join(zoom, f"{number}_{name}.png"), part.repeat(times, 0).repeat(times, 1))
        print("saved", path)


main()
