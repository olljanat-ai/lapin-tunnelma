"""Stage 0: sheets of the poses drawn by tools/render/reindeer.c, and their skeletons beside a photo. No rendering.

./tools/win/blender.ps1 blender/forest_reindeer/skeletons.py --number 01

Reads cache/walk_<mother|calf>.raw (1920x1440, x from -.92 m, y from -.06 m, 2.3 m wide) and cache/bones_<mother|calf>.txt.
The sheets hold a part of another person's photo: they stay in review/, outside Git.
"""
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
W, H, X0, Y0, WIDE, K = 1920, 1440, -.92, -.06, 2.3, 3
w, h = W // K, H // K
PAPER = np.array([.60, .60, .565], np.float32)


def poses(name):
    """All frames, made smaller, on plain paper. Values for the screen."""
    raw = np.memmap(os.path.join(here, "cache", f"walk_{name}.raw"), np.float32, "r").reshape(-1, H, W, 4)
    out = []
    for frame in raw:
        a = np.array(frame)
        a[..., :3] *= a[..., 3:]
        a = a.reshape(h, K, w, K, 4).mean((1, 3))
        out.append(np.clip(a[..., :3] + PAPER * (1 - a[..., 3:]), 0, 1) ** (1 / 2.2))
    return out


def skeleton(rows, back):
    """The outline of each part, and a line through its middle."""
    image = back.copy()
    x, y = np.meshgrid(X0 + (np.arange(w) + .5) * WIDE / w, Y0 + (h - np.arange(h) - .5) * WIDE / w)
    line = np.full((h, w), 9.)
    for kind, ax, ay, _, bx, by, _, ra, rb, _ in rows[:, 1:]:
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        far = np.hypot(x - ax - t * dx, y - ay - t * dy)
        edge = np.abs(far - (ra + (rb - ra) * t)) < .0025
        image[edge] = image[edge] * .4 + np.array([.1, .3, .8]) * .6
        line = np.minimum(line, far)
    image[line < .005] = (.85, .1, .05)
    return image


def photo():
    """The walking female, cut from the reference photo and put at the scale of the drawings (hump = 0.95 m)."""
    a = oiio.ImageBuf(os.path.join(here, "reference", "1652206_1770684426895_PdPFZ.jpg")).get_pixels(oiio.FLOAT)[..., :3]
    k = a.shape[1] / 2352                                # the places below were read at a width of 2352
    metre, foot, rump = 491 / .95 * k, 1290 * k, 998 * k  # the hump is 491 high; x = -.46 m is the rump in the model
    u = (rump + (X0 + .46 + (np.arange(w) + .5) * WIDE / w) * metre).astype(int)
    v = (foot - (Y0 + (h - np.arange(h) - .5) * WIDE / w) * metre).astype(int)
    return a[np.clip(v, 0, a.shape[0] - 1)][:, np.clip(u, 0, a.shape[1] - 1)]


def write(path, image):
    data = (np.clip(image, 0, 1) * 255 + .5).astype(np.uint8)
    out = oiio.ImageOutput.create(path)
    out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(np.ascontiguousarray(data))
    out.close()
    print("saved", path)


def main():
    number = sys.argv[sys.argv.index("--number") + 1]
    review = os.path.join(here, "review")
    names = [os.path.join(review, f"{kind}_{number}.png") for kind in ("poses", "skeletons_mother", "skeletons_calf")]
    if any(os.path.exists(n) for n in names):
        raise SystemExit("ERROR: this number is used already, choose a new one")
    real, both = photo(), {n: poses(n) for n in ("mother", "calf")}
    # Eight moments of a step, then standing and eating. First the mother, then the calf at the same scale.
    write(names[0], np.vstack([np.hstack(both[n][i:i + 5]) for n in both for i in (0, 5)]))
    for path, name in zip(names[1:], both):
        rows = np.loadtxt(os.path.join(here, "cache", f"bones_{name}.txt"))
        cells = [skeleton(rows[rows[:, 0] == i], .55 + .45 * p) for i, p in enumerate(both[name])]
        write(path, np.vstack([np.hstack([real, *cells[8:], cells[0]]), np.hstack(cells[1:5]), np.hstack([*cells[5:8], real])]))
        for i in (0, 8, 9):
            p = rows[(rows[:, 0] == i) & (rows[:, 1] == 0)]
            print(name, "pose", i, "top of the back", round(float(np.max(p[:, [3, 6]] + p[:, 8:10])), 2), "m, lowest point",
                  round(float(np.min(rows[rows[:, 0] == i][:, [3, 6]] - rows[rows[:, 0] == i][:, 8:10])), 3), "m")


main()
