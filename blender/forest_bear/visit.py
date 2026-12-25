"""Stages 2 and 3: the layers of the bear's whole visit in the forest, for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_bear/visit.py --folder visit_01 --ground           first: the empty snow and the tracks
./tools/win/blender.ps1 blender/forest_bear/visit.py --folder visit_01 [--frames 31 870] [--every 1] [--part 1] [--samples 64]

Needs cache/motion.npz (move.py). Writes cache/<folder>/tracks.bin and NNNN.bin (see forest_hare/forest.py). Frames that exist are skipped,
so a stopped render continues. Two parts can run at the same time after --ground.
"""
import math
import os
import sys
import time

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from bear import Bear  # noqa: E402


def functions(folder, name):
    """The functions of another script, without running its main()."""
    file = os.path.join(here, "..", folder, name)
    text = open(file, encoding="utf-8").read().rstrip()
    if not text.endswith("\nmain()"):
        raise SystemExit("ERROR: " + name + " has changed, check visit.py")
    space = {"__file__": file, "__name__": "one"}
    exec(compile(text[:-len("main()")], file, "exec"), space)
    return space


still, two = functions("forest_bear", "stills.py"), functions("forest_hare", "visit.py")
one, route, behind = still["one"], still["route"], still["behind"]
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
blur, smear, step = two["blur"], two["smear"], forest["step"]
W, H = 3840, 2160
FILL, GONE = 16.0, 28.9    # seconds: snow begins to fill the tracks, and the last trace is gone


def haze(d):
    return np.exp(-np.maximum(np.minimum(d, 100) - prepare["CLEAR"], 0) / prepare["HAZE"])


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    folder = os.path.join(here, "cache", option("--folder", "visit_01"))
    work = os.path.join(folder, f"work_{option('--part', 1)}")
    for d in (work, os.path.join(here, "out", os.path.basename(folder))):
        os.makedirs(d, exist_ok=True)
    motion = np.load(os.path.join(here, "cache", "motion.npz"))
    bones, body, prints = motion["bones"], motion["body"], motion["prints"]
    begin, scene, only_ground = time.time(), bpy.context.scene, "--ground" in args
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    height = one["snow_height"]()
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    forest["ground"] = height
    forest["grid"]("front", -12, 12, 8, 12.65, .04, white)
    untouched = forest["grid"]("untouched", -14, 14, 12.6, 18.5, .014, white)
    forest["grid"]("behind", -30, 30, 18.4, 45, .10, white, .3)
    if only_ground:
        forest["ground"] = press(height, [(p[0], p[1], p[2], still["LONG"][int(p[3])], still["WIDE"][int(p[3])], p[4]) for p in prints])
        printed = forest["grid"]("printed", -14, 14, 12.6, 18.5, .014, white)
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

    if only_ground:
        spots = np.array([(p[0], p[1], float(height(np.array(p[0]), np.array(p[1])))) for p in prints if abs(p[0]) < .83 * p[1]])
        place, out = box(project(spots, eye), 40), {}
        for o, other, name in ((printed, untouched, "printed"), (untouched, printed, "untouched")):
            o.hide_render, other.hide_render = False, True
            out[name] = one["render"](name, place, 160, work)
        after, (before, depth) = out["printed"][0], out["untouched"]
        change = np.clip(np.where(before[..., 3:] > .99, after[..., :3] / np.maximum(before[..., :3], 1e-3), 1), .2, 1.6)
        # Each pixel belongs to the print nearest to it on the ground
        far = np.minimum(depth, 100)
        gx = (np.arange(place[0], place[0] + place[2])[None] + .5 - W / 2) / (forest["FOCAL"] * W) * far
        best, when = np.full(far.shape, 1e9), np.zeros(far.shape)
        for p in prints:
            d = (gx - p[0]) ** 2 + (far - p[1]) ** 2
            when = np.where(d < best, max(p[5], 1.05), when)
            best = np.minimum(best, d)
        near = 1 - step(.17, .30, np.sqrt(best))
        change = 1 + (change - 1) * (near * haze(far))[..., None]
        change[near <= 0] = 1
        with open(os.path.join(folder, "tracks.bin"), "wb") as f:
            np.array(place, np.int32).tofile(f)
            np.array([FILL, GONE, max(prints[:, 5].min(), 1.05)], np.float32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth, when]).astype(np.float32)).tofile(f)
        print(f"tracks {place}, {len(prints)} prints, darkest {change.min():.2f}, lightest {change.max():.2f}, {time.time() - begin:.0f} s")
        return

    picture, forest_depth = route["way"].load()
    bear = Bear()
    mine = [bear.skin, bear.hair, bear.snow, bear.claws] + [o for o, _ in bear.eyes]
    lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
    a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (31, 870)
    wanted = [f for f in range(max(a, 31), min(b, 870) + 1, int(option("--every", 1))) if not os.path.exists(os.path.join(folder, f"{f:04}.bin"))]
    samples, start, spent = int(option("--samples", 64)), time.time(), np.zeros(3)
    fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
    print(f"scene built in {time.time() - begin:.0f} s, {len(wanted)} frames to render", flush=True)
    for done, frame in enumerate(wanted):
        i, t0 = frame - 1, time.time()
        skin = bear.apply(bones[i].astype(float))
        x, y, _ = body[i]
        p, q = project(body[i - 1], eye)[0], project(body[i + 1], eye)[0]
        way = (q - p) / 2 * .5                                     # movement in the picture in half a frame
        body_box = box(project(skin, eye), 30)
        low = float(skin[:, 2].min())
        around = np.array([(x + d, y + e, low) for d in (-1.5, 1.5) for e in (-.9, .9)])
        snow_box = box(np.vstack([project(around, eye), project(skin[skin[:, 2] < low + .3], eye)]), 16)
        if min(body_box[2], snow_box[2], body_box[3], snow_box[3]) < 12:
            continue
        spent[0] += time.time() - t0
        t0 = time.time()
        for o in lands:
            o.is_holdout = True
        light, near = one["render"]("bear", body_box, samples, work)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"]("after", snow_box, 64, work)
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        before, depth = one["render"]("before", snow_box, 64, work)  # the same noise as in 'after', so that it goes away in the division
        for o in mine:
            o.hide_render = False
        spent[1] += time.time() - t0
        t0 = time.time()
        x0, y0, w, h = body_box
        part = np.s_[y0:y0 + h, x0:x0 + w]
        mine_at = np.where((light[..., 3] > .02) & (near < 40), near, y)
        light = behind(light, forest_depth[part] < mine_at - .30, picture[part])
        cover, clear = light[..., 3:], haze(mine_at)[..., None]
        colour = light[..., :3] * prepare["BLUE"] * prepare["LIGHT"] * clear + fog * (1 - clear) * cover
        light = smear(np.dstack([colour, cover]), way, 0)
        change = np.where((before[..., 3:] > .99) & (after[..., 3:] > .99), after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
        change = blur(np.clip(change, .2, 1.4), 1.6) - 1
        change = change * step(.006, .03, np.abs(change).mean(2))[..., None]
        ey = np.minimum(np.arange(snow_box[3]), np.arange(snow_box[3])[::-1])[:, None]
        ex = np.minimum(np.arange(snow_box[2]), np.arange(snow_box[2])[::-1])[None]
        change = 1 + smear(change * (step(0, 24, np.minimum(ex, 4 * ey)) * haze(depth))[..., None], way, 0)
        target = os.path.join(folder, f"{frame:04}.bin")
        with open(target + ".part", "wb") as f:
            np.array(body_box, np.int32).tofile(f)
            np.array([y - 2], np.float32).tofile(f)                # 2 m too near on purpose, see stills.py
            np.ascontiguousarray(light.astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        os.replace(target + ".part", target)
        spent[2] += time.time() - t0
        each = (time.time() - start) / (done + 1)
        if done % 20 == 0 or done == len(wanted) - 1:
            print(f"PROGRESS frame {frame}: {done + 1} of {len(wanted)}, {each:.1f} s each, {each * (len(wanted) - done - 1) / 60:.0f} min left", flush=True)
    if wanted:
        print("seconds a frame: moving %.1f, rendering %.1f, layers %.1f" % tuple(spent / len(wanted)))
    print("finished")


main()
