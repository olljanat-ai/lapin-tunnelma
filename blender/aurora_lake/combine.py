"""Puts the pictures together: moving sky, still landscape and the reflection in the ice. CPU only, no compiler needed.

One still:
  ./tools/win/blender.ps1 blender/aurora_lake/combine.py --number 08 [--frame 300] [--preset still]
A video, as numbered PNG frames in out/<name>/. Frames that exist are skipped, so a stopped run can continue.
  ./tools/win/blender.ps1 blender/aurora_lake/combine.py --video preview_01 --seconds 10 --workers 6

Every movement completes whole cycles in the length of the video. In a video shorter than 30 seconds the waves sway
back and forth instead of travelling, with the same highest speed, so that the aurora never looks hurried.
"""
import math
import os
import subprocess
import sys
import time

import bpy  # noqa: F401  (this runs inside Blender, which brings numpy and OpenImageIO)
import numpy as np
import OpenImageIO as oiio

here = os.path.dirname(os.path.abspath(__file__))
FPS, FULL = 30, 30.0
FOCAL, HORIZON = 1150 / 1920, 655 / 1080
GROUPS = ("left", "middle", "right", "night", "cabin")
TAU = 2 * math.pi
# Strength of each part of the picture.
AURORA, SNOWLIGHT, NIGHT, CABIN, EXPOSURE = 1.30, 4.8, (.0040, .0070, .0165), .12, 1.7
# How much of the aurora's own colour its light on the snow has: 1 all, 0 none. The rest is NEUTRAL, a cool white.
TINT, NEUTRAL = .34, (.70, .98, 1.50)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hashed(i, j, k):
    h = (np.asarray(i, np.int64) * 374761393 + np.asarray(j, np.int64) * 668265263 + np.int64(k) * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def ns(x, y, seed):
    """Smooth noise along x at one value of y."""
    i = np.floor(x).astype(np.int32)
    u = x - i
    u = u * u * (3 - 2 * u)
    low = int(i.min())
    cells = np.arange(low, int(i.max()) + 2)
    j = math.floor(y)
    v = y - j
    v = v * v * (3 - 2 * v)
    row = (hashed(cells, j, seed) * (1 - v) + hashed(cells, j + 1, seed) * v).astype(np.float32)
    i -= low
    return row[i] * (1 - u) + row[i + 1] * u


class Clock:
    """Where the movement is at time t (0-1) in a video of the given length."""

    def __init__(self, t, seconds):
        self.speed = min(seconds / FULL, 1)
        self.t, self.travels = t, seconds >= FULL
        a = TAU * (t if self.travels else 1 / 3)
        b = TAU * t
        # A circle through the noise: large in the full video, smaller in a short one, so the speed is the same.
        self.c, self.s = (math.cos(a), math.sin(a)) if self.travels else \
            (math.cos(a) + self.speed * (math.cos(b) - 1), math.sin(a) + self.speed * math.sin(b))

    def phase(self, sign, shift=0.0):
        if self.travels:
            return sign * TAU * self.t
        return sign * TAU / 3 + self.speed * (math.sin(TAU * self.t + shift) - math.sin(shift))


def curtains(x, k, clock):
    """Depth, brightness, height and softness of the lower edge, and length of the rays along curtain k."""
    p, c, s = k * 2.1, clock.c, clock.s
    go, back = clock.phase(1, p), clock.phase(-1, p + 1.9)
    fold = (.85, .8, .7)[k]
    # The main curtain comes closer towards the right, so it sweeps up across the sky.
    z = (4.9, 6.6, 8.4)[k] + (-.70, .22, 0)[k] * x + fold * (
        .95 * np.sin(.55 * x + p + go) + .50 * np.sin(1.35 * x + 1.7 * p + back)
        + .20 * np.sin(2.9 * x + .6 + p + go) + .07 * np.sin(6.1 * x + p + back))
    # Whole folds fade in and out at half the speed of the rays, or the picture seems to pulse. The circle is made
    # smaller around the place of the accepted still (frame 300 of 900).
    ec, es = (c0 + .45 * (v - c0) for v, c0 in ((c, math.cos(TAU / 3)), (s, math.sin(TAU / 3))))
    env = ns(x * .42 + p * 3 + .5 * ec, p + .5 * es, 5)
    ray = ns(x * 5.5 + p * 9 + 1.1 * c, 1.1 * s + p, 6)
    fine = ns(x * 21 + p + 1.6 * s, 1.6 * c + p, 7)
    thread = ns(x * 58 + p + 1.2 * c, 1.2 * s + p, 8)
    bright = ss(.36, .68, env) * (.30 + .70 * ray ** 1.5 + .55 * fine ** 1.6 + .30 * thread ** 2) * (1.75, .42, .22)[k]
    edge = (1.0, 1.35, 1.6)[k] + .05 * np.sin(1.9 * x + p + go) + .10 * (ray - .5) + .05 * (fine - .5)
    # Short rays: a ribbon with dark sky above and below it, not a wall behind hills.
    # Strong folds end quite sharply and weak ones fade out, so the lower edge is not one line, like a ridge.
    soft = .17 + .22 * (1 - ss(.40, .72, env))
    return z, bright, edge, soft, .09 + .34 * ray ** 1.3 * (.45 + env) + .08 * fine


def blur(a, radius, axis):
    """Soft blur along one axis: three box blurs. The edge values continue outside."""
    r = max(int(round(radius)), 0)
    if r == 0:
        return a
    a = np.moveaxis(a, axis, 0)
    for _ in range(3):
        b = np.concatenate([np.repeat(a[:1], r + 1, 0), a, np.repeat(a[-1:], r, 0)]).astype(np.float64)
        c = np.cumsum(b, 0)
        a = ((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)).astype(np.float32)
    return np.moveaxis(a, 0, axis)


def bigger(a, times, rows, width):
    """Smooth enlargement of a small blurred picture."""
    for axis, size in ((0, rows), (1, width)):
        q = np.clip((np.arange(size) + .5) / times - .5, 0, a.shape[axis] - 1)
        i = np.minimum(q.astype(int), a.shape[axis] - 2)
        f = (q - i).astype(np.float32).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
        a = np.take(a, i, axis) * (1 - f) + np.take(a, i + 1, axis) * f
    return a


def read(path):
    """All layers of a file, by name."""
    file = oiio.ImageInput.open(path)
    if not file:
        raise SystemExit("ERROR: cannot read " + path + " " + oiio.geterror())
    parts, i = {}, 0
    while file.seek_subimage(i, 0):
        spec = file.spec()
        data = file.read_image(i, 0, 0, spec.nchannels, "float")
        for c, name in enumerate(spec.channelnames):
            parts[name] = data[..., c]
        i += 1
    file.close()
    return parts


def layer(parts, name):
    found = {}
    for key, v in parts.items():
        pieces = key.split(".")
        if name in pieces:
            found[pieces[-1]] = v
    if len(found) == 1:
        return next(iter(found.values()))
    return np.stack([found[c] for c in ("R", "G", "B")], -1)


def find(folder, view):
    files = [f for f in os.listdir(folder) if f.startswith(view + "_") and f.endswith(".exr")]
    if not files:
        raise SystemExit(f"ERROR: view {view} is missing in {folder}: run scene.py")
    return read(os.path.join(folder, max(files, key=lambda f: os.path.getmtime(os.path.join(folder, f)))))


def smaller(parts, times):
    """Exact area average, in linear light: each new pixel is the mean of a block of old ones."""
    if times == 1:
        return parts
    return {k: v.reshape(v.shape[0] // times, times, v.shape[1] // times, times).mean((1, 3)) for k, v in parts.items()}


def write(path, picture):
    data = (np.clip(picture, 0, 1) * 255 + .5).astype(np.uint8)
    # Written under another name first: a frame with the right name is always complete.
    part = path[:-4] + ".part.png"
    out = oiio.ImageOutput.create(part)
    out.open(part, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(np.ascontiguousarray(data))
    out.close()
    os.replace(part, path)


class Picture:
    """Everything that does not move is worked out once here."""

    def __init__(self, folder, shrink=1):
        a, b = (smaller(find(folder, view), shrink) for view in "AB")
        self.height, self.width = height, width = layer(a, "alpha").shape
        self.f, self.horizon = FOCAL * width, HORIZON * height
        self.above = int(height * .25)  # rows of sky above the picture, for the reflection
        self.rows = int(self.horizon) + self.above + 1
        self.slope = np.maximum((self.horizon + self.above - np.arange(self.rows) - .5) / self.f, 1e-4
                                )[:, None].astype(np.float32)
        h = 1 - np.clip(self.slope * self.f / self.horizon, 0, 1)
        self.base = np.stack([.0030 + .0075 * h ** 2, .0055 + .0165 * h ** 2, .0140 + .0290 * h ** 2], -1).astype(np.float32)
        self.stars = self.draw_stars()

        rows = np.arange(height)
        self.top = max(int(self.horizon) - int(height * .09), 0)  # the reflection needs only the rows below this
        self.a = self.prepare(a)
        self.b = [v[::-1][self.top:] if v.ndim == 3 else v[:, ::-1][:, self.top:] for v in self.prepare(b)]
        self.up = np.clip((2 * self.horizon - rows - 1 + self.above).astype(int), 0, self.rows - 1)[self.top:]
        self.sky_rows = np.clip(rows + self.above, 0, self.rows - 1)

        ice, bend = layer(a, "ice")[self.top:], layer(a, "bend")[self.top:]
        there = ice[..., 0]
        snowy, rough = (ice[..., i] / np.maximum(there, 1e-3) for i in (1, 2))
        tilt = (bend[..., :2] / np.maximum(there, 1e-3)[..., None] - .5) * 2 * (there > .5)[..., None]
        size, part = height / 720, height - self.top
        low = rows[self.top:]
        below = np.maximum(low - self.horizon, 0)[:, None] / (height - self.horizon)
        amount = np.clip((.18 + .95 * rough) * (.35 + 1.0 * below ** .6), 0, 1) * 3
        y, x = np.mgrid[0:part, 0:width]
        self.xs = np.clip(x + tilt[..., 0] * 150 * size, 0, width - 1).astype(int)
        self.ys = np.clip(y + tilt[..., 1] * 420 * size, self.horizon - self.top, part - 1).astype(int)
        self.blurs = [(v * size, v * size * .28) for v in (1.5, 5, 14, 34)]
        self.weights = [np.clip(1 - np.abs(amount - i), 0, 1)[..., None].astype(np.float32) for i in range(4)]
        fall = np.maximum(low + .5 - self.horizon, .5)[:, None] / self.f
        cos = fall / np.sqrt(1 + fall ** 2)
        shine = (.07 + .93 * (1 - cos) ** 5) * (1 - .35 * rough) * (1 - .93 * np.clip(snowy, 0, 1)) * there
        self.shine = shine[..., None].astype(np.float32)
        y, x = np.mgrid[0:height, 0:width]
        u, v = (x + .5) / width - .5, (y + .5) / height - .5
        self.exposure = (EXPOSURE * (1 - .45 * (u * u + v * v)))[..., None].astype(np.float32)

    def prepare(self, parts):
        """Lights with the thin mist already in them, the share of mist, and what covers the sky."""
        metres = layer(parts, "mist") * 4000
        clear = np.exp(-np.maximum(metres - 60, 0) / 4800) * (1 - .48 * ss(120, 420, metres))
        alpha = layer(parts, "alpha")
        lights = np.stack([np.maximum(layer(parts, g), 0) * clear[..., None] for g in GROUPS]).astype(np.float32)
        return lights, ((1 - clear) * alpha)[..., None].astype(np.float32), alpha[..., None].astype(np.float32)

    def draw_stars(self):
        """Stars in six groups, which twinkle at different times."""
        rng = np.random.default_rng(77)
        stars = np.zeros((6, self.rows, self.width, 3), np.float32)
        scale = self.width / 1920
        for n in range(5200):
            x, y = rng.uniform(0, self.width), rng.uniform(0, self.rows)
            # As in the real sky, each step fainter has many more stars: a few are bright and most are barely seen.
            m = min(.045 * (1 - rng.random()) ** -.75, 2.6)
            r, warm = (.50 + .22 * min(m, 1.6)) * max(scale, .55), rng.normal(0, .13)
            i, j, wide = int(x), int(y), int(3 * max(scale, 1))
            yy, xx = np.mgrid[max(j - wide, 0):min(j + wide + 1, self.rows), max(i - wide, 0):min(i + wide + 1, self.width)]
            # Small pictures dim the stars that cannot be drawn small enough. The size of the picture does not matter otherwise.
            dim = min(1, (.75 * max(scale, 1) / r) ** 2)
            spot = m * dim * np.exp(-((xx + .5 - x) ** 2 + (yy + .5 - y) ** 2) / r ** 2)
            stars[n % 6, yy, xx] += spot[..., None] * np.array([.94 + warm, .97, 1.06 - warm])
        # The air near the horizon hides the faint ones.
        return stars * ss(.02, .42, self.slope)[..., None]

    def sky(self, t, seconds):
        clock, width, rows = Clock(t, seconds), self.width, self.rows
        depth = np.geomspace(1.7, 9.6, 520).astype(np.float32)
        thick = np.gradient(depth)
        x = ((np.arange(width) + .5 - width / 2) / self.f).astype(np.float32)[:, None] * depth
        wide = .030 + .006 * depth
        out = np.zeros((rows, width, 3), np.float32)
        for k in range(3):
            z, bright, edge, soft, length = curtains(x, k, clock)
            near = np.exp(-((depth - z) / wide) ** 2) * bright * thick / wide
            cols, steps = np.nonzero(near > 2e-3)
            for start in range(0, len(cols), 6000):
                c, d = cols[start:start + 6000], steps[start:start + 6000]
                u = self.slope * depth[d] - edge[c, d]
                ray = near[c, d] * ss(-soft[c, d], .13, u) * np.exp(-np.maximum(u, 0) / length[c, d])
                high, low = ss(.30, 1.5, u), ss(.09, 0, u)
                first = np.flatnonzero(np.r_[True, c[1:] != c[:-1]])
                for channel, (one, up, down) in enumerate(((.10, .62, .03), (1, -.74, -.04), (.36, .52, .03))):
                    out[:, c[first], channel] += np.add.reduceat(ray * (one + up * high + down * low), first, 1)
        out *= .30 * AURORA
        # A soft glow around the curtains, as thin air and the eye spread the light. Worked out at a quarter of the size.
        q = 4
        small = np.pad(out, ((0, -rows % q), (0, -width % q), (0, 0)), "edge")
        small = small.reshape(small.shape[0] // q, q, small.shape[1] // q, q, 3).mean((1, 3))
        glow = bigger(blur(blur(small, .030 * width / q, 0), .030 * width / q, 1), q, rows, width)
        # Wide light in the air, also below the curtains: without it the dark sky there looks like a mountain.
        air = bigger(blur(blur(small, .075 * width / q, 0), .11 * width / q, 1), q, rows, width)
        aurora = out * .85 + glow * .55 + air * .30
        twinkle = [1 + .22 * math.sin(TAU * (n % 3 + max(round(seconds / 6), 1)) * t + n * 1.7) for n in range(6)]
        stars = np.tensordot(np.array(twinkle, np.float32), self.stars, 1) * np.exp(-3.2 * aurora.sum(-1))[..., None]
        return self.base + aurora + stars, aurora

    def draw(self, t, seconds, seed):
        full, aurora = self.sky(t, seconds)
        # Colour of the light from each third of the sky, a little paler than the aurora itself.
        third, every = self.width // 3, aurora.mean((0, 1))
        colours = []
        for i in range(3):
            c = .92 * aurora[:, i * third:(i + 1) * third].mean((0, 1)) + .08 * every
            # The snow follows the changes of the aurora softly, as the eye does. The numbers are from the accepted still.
            c = c * math.sqrt((.0124, .0240, .0095)[i] / max(c.mean(), 1e-5))
            colours.append((TINT * c + (1 - TINT) * c.mean() * np.array(NEUTRAL)) * SNOWLIGHT)
        colours += [np.array(NIGHT) + .06 * every, np.full(3, CABIN)]
        colours = np.array(colours, np.float32)
        low = (np.array([.0085, .0190, .0290]) + .16 * every).astype(np.float32)

        def lit(view):
            lights, mist, alpha = view
            return sum(l * c for l, c in zip(lights, colours)) + low * mist, alpha

        # What the ice mirrors: the mirrored landscape in front of the mirrored sky.
        mirror, alpha = lit(self.b)
        mirror = mirror + full[self.up] * (1 - alpha)
        soft = np.zeros_like(mirror)
        for (tall, wide), weight in zip(self.blurs, self.weights):
            soft += blur(blur(mirror, tall, 0), wide, 1)[self.ys, self.xs] * weight
        picture, alpha = lit(self.a)
        picture[self.top:] = picture[self.top:] * (1 - self.shine * .6) + soft * self.shine
        picture += full[self.sky_rows] * (1 - alpha)

        picture = np.clip(1 - np.exp(-picture * self.exposure), 0, 1) ** (1 / 2.2)
        # Gentle contrast around the tone of the snow: shadows deeper, lit snow and aurora clearer.
        bright = picture @ np.array([.2126, .7152, .0722], np.float32)
        curve = bright + .9 * bright * (1 - bright) * (bright - .27)
        picture = np.clip(picture * (curve / np.maximum(bright, 1e-4))[..., None], 0, 1)
        grain = np.random.default_rng(seed).random((self.height, self.width, 1), np.float32) - .5
        return picture + grain * 1.3 / 255, colours


def zooms(picture, number):
    height, width = picture.shape[:2]
    zoom = os.path.join(here, "out", "zoom")
    os.makedirs(zoom, exist_ok=True)
    for name, (x0, y0, x1, y1) in {"left": (0, .1, .33, .85), "right": (.72, .1, 1, .85), "cabin": (.54, .42, .82, .75),
                                   "forest": (.24, .42, .60, .70), "ice": (.2, .62, .8, 1)}.items():
        part = picture[int(y0 * height):int(y1 * height), int(x0 * width):int(x1 * width)]
        times = max(1, int(1280 / part.shape[1]))
        write(os.path.join(zoom, f"{number}_{name}.png"), part.repeat(times, 0).repeat(times, 1))


def memory():
    """Peak memory of this copy, and the free and total memory of the computer: how many copies fit? Windows only."""
    if os.name != "nt":
        return "memory unknown"
    import ctypes
    size = ctypes.c_size_t

    class Used(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [(n, size) for n in (
            "peak", "now", "a", "b", "c", "d", "pagefile", "peak_pagefile")]

    class All(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in (
            "total", "free", "a", "b", "c", "d", "e")]

    used, every = Used(), All()
    used.cb, every.length = ctypes.sizeof(used), ctypes.sizeof(every)
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.K32GetProcessMemoryInfo(ctypes.c_void_p(kernel.GetCurrentProcess()), ctypes.byref(used), used.cb)
    kernel.GlobalMemoryStatusEx(ctypes.byref(every))
    return f"memory: this copy {used.peak / 2 ** 30:.1f} GB at most, computer {every.free / 2 ** 30:.1f} of {every.total / 2 ** 30:.1f} GB free"


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    preset, video = option("--preset", "still"), option("--video", None)
    # 'tv' (1920x1080) uses the final 3840x2160 landscape, scaled down.
    folder = os.path.join(here, "cache", "final" if preset in ("tv", "tv4k") else preset)
    shrink = 2 if preset == "tv" else 1
    begin = time.time()
    if not video:
        number, frame = option("--number", "test"), int(option("--frame", 300))
        path = os.path.join(here, "review", option("--name", f"still_{number}") + ".png")
        if os.path.exists(path):
            raise SystemExit("ERROR: " + path + " exists already, choose a new number")
        picture, colours = Picture(folder, shrink).draw(frame / (FULL * FPS), FULL, frame)
        write(path, picture)
        zooms(picture, option("--name", number))
        print("light colours", dict(zip(GROUPS, np.round(colours, 4).tolist())))
        print(f"saved {path}, {time.time() - begin:.0f} s")
        return
    if "--workers" in args:
        # Start several copies of this program at the same time, each with its share of the frames.
        at, many = args.index("--workers"), int(option("--workers", 6))
        rest = args[:at] + args[at + 2:]
        runs = [subprocess.Popen([bpy.app.binary_path, "--background", "--factory-startup", "--disable-autoexec",
                                  "--offline-mode", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--",
                                  *rest, "--part", str(n), str(many)]) for n in range(many)]
        failed = [n for n, r in enumerate(runs) if r.wait()]
        print(f"{many} copies, {time.time() - begin:.0f} s, failed: {failed}")
        if failed:
            raise SystemExit("ERROR: some copies failed; run the same command again to continue")
        return
    seconds = float(option("--seconds", 30))
    count = round(seconds * FPS)
    part, parts = (int(v) for v in args[args.index("--part") + 1:][:2]) if "--part" in args else (0, 1)
    limit = int(option("--limit", count))
    out = os.path.join(here, "out", video)
    os.makedirs(out, exist_ok=True)
    todo = [n for n in range(part, count, parts) if not os.path.exists(os.path.join(out, f"{n + 1:04d}.png"))][:limit]
    scene = Picture(folder, shrink)
    print(f"{os.cpu_count()} CPU threads, {len(todo)} frames to do, ready in {time.time() - begin:.1f} s")
    begin = time.time()
    for n in todo:
        write(os.path.join(out, f"{n + 1:04d}.png"), scene.draw(n / count, seconds, n)[0])
    print(f"part {part}: {len(todo)} frames, {(time.time() - begin) / max(len(todo), 1):.2f} s a frame, {memory()}")


if __name__ == "__main__":
    main()
