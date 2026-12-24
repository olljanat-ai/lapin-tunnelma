"""Stages 2 and 3: renders the layers of the whole visit from cache/motion.npz, for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_hare/visit.py --folder visit_01 [--frames 60 300] [--samples 64]

Writes cache/<folder>/tracks.bin and NNNN.bin (described in forest.py and snowfall_hare.c). Frames that exist are skipped, so
a stopped render continues. The layers fit both the 1280 and the 1920 pixel video.
"""
import math
import os
import sys
import time

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import hare as animal  # noqa: E402

text = open(os.path.join(here, "forest.py"), encoding="utf-8").read().rstrip()
one = {"__file__": os.path.join(here, "forest.py"), "__name__": "one"}
exec(compile(text[:-len("main()")], "forest.py", "exec"), one)  # its functions, without running it
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
W, H, FPS = 3840, 2160, 30
FILL, GONE = 13.0, 27.7  # seconds: snow begins to fill the tracks, and the last trace is gone


def blur(a, size):
    """Softens a picture by a bell curve of 'size' pixels."""
    n = int(size * 3)
    k = np.exp(-(np.arange(-n, n + 1) / size) ** 2 / 2)
    k /= k.sum()
    for axis in (0, 1):
        padded = np.pad(a, [(n, n) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge")
        total = np.cumsum(np.zeros(1))  # keeps the type float64
        out = 0 * a + total[0]
        for i, v in enumerate(k):
            out = out + v * np.take(padded, np.arange(i, i + a.shape[axis]), axis)
        a = out
    return a


def smear(a, way, empty):
    """The movement during the half frame time that the shutter is open, as for the flakes."""
    steps = int(np.ceil(np.hypot(*way) / 1.5)) + 1
    if steps < 2:
        return a
    n = int(np.ceil(np.abs(way).max())) + 1
    padded = np.pad(a, ((n, n), (n, n), (0, 0)), constant_values=empty)
    out = np.zeros_like(a)
    for m in np.linspace(-.5, .5, steps):
        dx, dy = way[0] * m, way[1] * m
        ix, iy = math.floor(dx), math.floor(dy)
        fx, fy = dx - ix, dy - iy
        for jx, wx in ((ix, 1 - fx), (ix + 1, fx)):
            for jy, wy in ((iy, 1 - fy), (iy + 1, fy)):
                out += wx * wy * padded[n - jy:n - jy + a.shape[0], n - jx:n - jx + a.shape[1]]
    return out / steps


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    folder = os.path.join(here, "cache", option("--folder", "visit_01"))
    work = os.path.join(folder, f"work_{option('--part', 1)}")  # two parts can render at the same time, when tracks.bin exists
    os.makedirs(work, exist_ok=True)
    data = np.load(os.path.join(here, "cache", "motion.npz"))
    frames, bones, body, prints = data["frames"], data["bones"], data["body"], data["prints"]
    if "--frames" in args:
        a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3])
        wanted = [f for f in frames if a <= f <= b]
    else:
        wanted = list(frames)
    every = int(option("--every", 1))
    wanted = [f for f in wanted[::every] if not os.path.exists(os.path.join(folder, f"{f:04}.bin"))]
    begin, scene = time.time(), bpy.context.scene
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    h = animal.Hare()
    if h.names != data["names"].tolist():
        raise SystemExit("ERROR: the bones have changed, run move.py again")
    height = one["snow_height"]()
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    tracks_file = os.path.join(folder, "tracks.bin")
    grounds = {}
    marks = [tuple(p[:6]) for p in prints]
    for name, shape in (("printed", press(height, marks)), ("untouched", height)):
        if name == "printed" and os.path.exists(tracks_file):
            continue
        forest["ground"] = shape
        grounds[name] = [forest["grid"](name, -8, 8, 5.2, 10.6, .010, white), forest["grid"](name + "_far", -3, 9, 10.55, 17.5, .014, white, .05)]
    forest["ground"] = height
    forest["grid"]("behind", -30, 30, 17.4, 40, .10, white, .3)
    forest["ground"] = plain
    forest["light"]()
    eye = float(plain(0, 0)) + forest["EYE"]
    c = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(c)
    c.data.sensor_width, c.data.lens, c.data.clip_start, c.data.clip_end = 36, 36 * forest["FOCAL"], .3, 2000
    c.location, c.rotation_euler = (0, 0, eye), (math.pi / 2, 0, 0)
    c.data.shift_y = (forest["HORIZON"] - .5) * H / W
    scene.camera = c
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.seed, k.use_denoising, k.use_adaptive_sampling = "GPU", 7, True, False
    k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces, k.sample_clamp_indirect = 14, 4, 10, 14, 4
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    bpy.context.view_layer.use_pass_z = True
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    mine = [h.skin, h.hair, h.snow] + [o for o, _ in h.eyes]
    lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
    print(f"scene built in {time.time() - begin:.0f} s, {len(wanted)} frames to render", flush=True)

    def clear(y):
        return math.exp(-max(y - prepare["CLEAR"], 0) / prepare["HAZE"])

    if not os.path.exists(tracks_file):
        for o in mine:
            o.hide_render = True
        spots = np.array([(p[0], p[1], float(height(np.array(p[0]), np.array(p[1])))) for p in prints if abs(p[0]) < .83 * p[1]])
        place = box(project(spots, eye), 40)
        out = {}
        for name in ("printed", "untouched"):
            for other, objects in grounds.items():
                for o in objects:
                    o.hide_render = other != name
            out[name] = one["render"](name, place, 192, work)
        after, (before, depth) = out["printed"][0], out["untouched"]
        change = np.clip(np.where(before[..., 3:] > .99, after[..., :3] / np.maximum(before[..., :3], 1e-3), 1), .2, 1.6)
        # Each pixel belongs to the track nearest to it on the ground
        ys, xs = np.mgrid[place[1]:place[1] + place[3], place[0]:place[0] + place[2]]
        far = np.minimum(depth, 100)
        gx = (xs + .5 - W / 2) / (forest["FOCAL"] * W) * far
        best, when = np.full(far.shape, 1e9), np.zeros(far.shape)
        for p in prints:
            d = (gx - p[0]) ** 2 + (far - p[1]) ** 2
            when = np.where(d < best, p[6], when)
            best = np.minimum(best, d)
        near = 1 - forest["step"](.12, .24, np.sqrt(best))
        haze = np.exp(-np.maximum(far - prepare["CLEAR"], 0) / prepare["HAZE"])
        change = 1 + (change - 1) * (near * haze)[..., None]
        change[near <= 0] = 1
        with open(tracks_file, "wb") as f:
            np.array(place, np.int32).tofile(f)
            np.array([FILL, GONE, prints[:, 6].min()], np.float32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth, when]).astype(np.float32)).tofile(f)
        for o in mine:
            o.hide_render = False
        print("tracks", place, "darkest", change.min().round(2), "lightest", change.max().round(2), flush=True)
    for o in grounds.get("printed", []):
        o.hide_render = True
    for o in grounds["untouched"]:
        o.hide_render = False

    F, start = forest["FOCAL"] * W, time.time()
    index = {int(f): i for i, f in enumerate(frames)}
    nothing = np.zeros((0, 4), np.float32)
    for done, frame in enumerate(wanted):
        i = index[int(frame)]
        skin = h.apply(bones[i])
        x, y, z = body[i]
        # Movement in the picture in half a frame
        a, b = max(i - 1, 0), min(i + 1, len(frames) - 1)
        p, q = project(body[a], eye)[0], project(body[b], eye)[0]
        way = (q - p) / max(b - a, 1) * .5
        seen = project(skin, eye)
        hare_box = box(seen, 20 + int(np.abs(way).max()))
        under = float(height(np.array(x), np.array(y)))
        spread = np.array([(x + d, y + e, under) for d in (-.55, .85) for e in (-.5, .5)])
        snow_box = box(np.vstack([project(spread, eye), seen[skin[:, 2] < under + .1] if (skin[:, 2] < under + .1).any() else seen]), 12)
        if hare_box[2] < 6 or snow_box[2] < 6 or hare_box[3] < 6 or snow_box[3] < 6:
            continue
        for o in lands:
            o.is_holdout = True
        hare, _ = one["render"]("hare", hare_box, int(option("--samples", 64)), work)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"]("after", snow_box, 64, work)
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        before, depth = one["render"]("before", snow_box, 64, work)
        for o in mine:
            o.hide_render = False
        light = hare[..., :3] * prepare["BLUE"] * prepare["LIGHT"]
        fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
        light = light * clear(y) + fog * (1 - clear(y)) * hare[..., 3:]
        light = smear(np.dstack([light, hare[..., 3:]]), way, 0)
        change = np.where((before[..., 3:] > .99) & (after[..., 3:] > .99), after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
        change = blur(np.clip(change, .2, 1.4), 1.6) - 1
        # Small differences are noise of the two renders, which would flicker: they fade out, and so do the edges.
        change = change * forest["step"](.006, .03, np.abs(change).mean(2))[..., None]
        ey = np.minimum(np.arange(snow_box[3]), np.arange(snow_box[3])[::-1])[:, None]
        ex = np.minimum(np.arange(snow_box[2]), np.arange(snow_box[2])[::-1])[None]
        change = 1 + smear(change * (forest["step"](0, 24, np.minimum(ex, 4 * ey)) * clear(y))[..., None], way, 0)
        target = os.path.join(folder, f"{frame:04}.bin")
        with open(target + ".part", "wb") as f:
            np.array(hare_box, np.int32).tofile(f)
            np.array([y], np.float32).tofile(f)
            np.ascontiguousarray(light.astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        os.replace(target + ".part", target)
        each = (time.time() - start) / (done + 1)
        print(f"PROGRESS frame {frame}: {done + 1} of {len(wanted)}, {each:.1f} s each, {each * (len(wanted) - done - 1) / 60:.0f} min left", flush=True)
    print("finished")


main()
