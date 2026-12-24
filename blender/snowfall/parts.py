"""Shows what the noise removal got and gave, for finding faults: raw, colour, direction, result. CPU only.

./tools/win/blender.ps1 blender/snowfall/scene.py --preset still --near-only --parts
./tools/win/blender.ps1 blender/snowfall/parts.py 01        picture out/zoom/parts_01.png
"""
import os
import sys

import bpy  # noqa: F401
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
file, parts, i = oiio.ImageInput.open(os.path.join(here, "cache", "near", "picture_.exr")), {}, 0
while file.seek_subimage(i, 0):
    spec = file.spec()
    data = file.read_image(i, 0, 0, spec.nchannels, "float")
    for c, name in enumerate(spec.channelnames):
        parts[name] = data[..., c]
    i += 1
print(sorted(parts))
h, w = parts["alpha.V"].shape
file = oiio.ImageInput.open(os.path.join(here, "cache", "near", "depth_.exr"))
part = (slice(int(h * .40), int(h * .40) + 300), slice(40, 340))
depth = file.read_image(0, 0, 0, file.spec().nchannels, "float").reshape(h, w, -1)[..., 0][part]
alpha, mist = parts["alpha.V"][part], parts["mist.V"][part]
solid = (alpha > .999) & (depth < 60)
error = mist[solid] * 400 - depth[solid]
print("alpha between .02 and .98:", round(float(((alpha > .02) & (alpha < .98)).mean()), 3),
      "| mist - depth in metres, percentiles 1 10 50 90 99:", np.round(np.percentile(error, (1, 10, 50, 90, 99)), 2),
      "| over 5 m wrong:", round(float((np.abs(error) > 5).mean()), 3))
shown = []
for name in ("raw", "albedo", "normal", "light"):
    keys = [k for k in parts if name in k.split(".")]
    a = np.stack([parts[next(k for k in keys if k.split(".")[-1] in pair)] for pair in ("RX", "GY", "BZ")], -1)
    h, w = a.shape[:2]
    a = a[int(h * .40):int(h * .40) + 300, 40:340]
    print(name, "range", a.min(), a.max(), "not a number", int((~np.isfinite(a)).sum()))
    a = np.abs(a) if name == "normal" else a * (.5 if name in ("raw", "light") else 1)
    shown.append(np.clip(a, 0, 1) ** (1 / 2.2))
if "layers" in sys.argv:  # coverage, distance from the mist, exact distance, result
    shown = [np.repeat(np.clip(a, 0, 1)[..., None], 3, -1) for a in (alpha, mist * 400 / 40, depth / 40)] + shown[3:]
picture = np.vstack([np.hstack(shown[:2]), np.hstack(shown[2:])]).repeat(2, 0).repeat(2, 1)
path = os.path.join(here, "out", "zoom", f"parts_{sys.argv[-1]}.png")
out = oiio.ImageOutput.create(path)
out.open(path, oiio.ImageSpec(picture.shape[1], picture.shape[0], 3, "uint8"))
out.write_image(np.ascontiguousarray((picture * 255).astype(np.uint8)))
out.close()
