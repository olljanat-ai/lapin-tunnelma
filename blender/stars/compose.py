"""Joins the rendered landscape, the haze and the sky into a finished still. CPU only.

./tools/win/blender.ps1 blender/stars/compose.py --number NN [--preset still]

Writes review/still_NN.png (1280x720; 1920x1080 from the preset tv4k) and zoomed-in parts in out/zoom/.
"""
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import sky  # noqa: E402

MOON = np.array([.70, 1.02, 1.55], np.float32) * 1.2 # strength and colour of the moonlight on the snow
SKY = np.array([.30, .56, 1.15], np.float32) * .032   # and of the light from the sky, which fills the shadows
HAZE = 17000.0  # metres in which the view fades to 37 %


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


def shrink(a, times):
    h, w = a.shape[0] // times, a.shape[1] // times
    return a[:h * times, :w * times].reshape(h, times, w, times, -1).mean((1, 3))


def landscape(folder):
    """Light of the ground and the trees, already multiplied by how much they cover, and that cover."""
    parts = newest(folder, "picture_")
    light, alpha = layer(parts, "moon") * MOON + layer(parts, "sky") * SKY, layer(parts, "alpha")[..., None]
    depth = np.minimum(layer(newest(folder, "depth_"), "depth"), 1e6)
    near = depth.copy()  # edges where the map already shows open sky take the distance of the nearest thing beside them
    for _ in range(4):
        near = np.minimum.reduce([near] + [np.roll(near, way, axis) for axis in (0, 1) for way in (1, -1)])
    metres = np.minimum(np.where(depth > 9e5, near, depth), 60000)[..., None]
    seen = np.exp(-metres / HAZE).astype(np.float32)
    height, width = depth.shape
    fog = sky.background(64, height)[int(height * (sky.HORIZON - .02)), 32]
    return light * seen + fog * (1 - seen) * alpha, alpha


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    preset = args[args.index("--preset") + 1] if "--preset" in args else "still"
    number = args[args.index("--number") + 1]
    path = os.path.join(here, "review", f"still_{number}.png")
    if os.path.exists(path):
        raise SystemExit("ERROR: " + path + " exists already, choose a new number")
    land, alpha = landscape(os.path.join(here, "cache", "final" if preset == "tv4k" else preset))
    height, width = land.shape[:2]
    behind = sky.add_stars(sky.background(width // 2, height // 2))
    picture = shrink(land, 2) + behind * (1 - shrink(alpha, 2))
    sky.write(path, picture)
    large = land + behind.repeat(2, 0).repeat(2, 1) * (1 - alpha)
    for name, (x0, y0, x1, y1) in {"left": (0, .2, .4, .85), "right": (.6, .2, 1, .85), "far": (.28, .5, .72, .8),
                                   "ground": (.25, .7, .75, 1)}.items():
        sky.write(os.path.join(here, "out", "zoom", f"{number}_{name}.png"),
                  large[int(y0 * height):int(y1 * height), int(x0 * width):int(x1 * width)])
    # The saved sky, blurred a little and with much more contrast: shows bands and blocks that a TV might show.
    shown = oiio.ImageBuf(path).get_pixels(oiio.FLOAT)[:int(.62 * height / 2), ..., :3]
    even = sky.blur(np.minimum(shown, .35), 1.5)
    sky.write(os.path.join(here, "out", "zoom", f"{number}_bands.png"), np.clip((even - .02) * 2.6, 0, 1) ** 2.2)
    print("saved", path)


if __name__ == "__main__":
    main()
