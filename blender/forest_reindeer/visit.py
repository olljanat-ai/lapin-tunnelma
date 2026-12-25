"""Stages 2 and 3: the layers of the whole visit in the forest, for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_reindeer/visit.py --folder visit_01 --ground         first: the empty snow and the tracks
    (with --reuse visit_01 620 it also copies the frames up to 620 from an older folder)
./tools/win/blender.ps1 blender/forest_reindeer/visit.py --folder visit_01 [--frames 31 870] [--every 1] [--part 1] [--samples 64]

Needs cache/visit.npz (move.py), visit_mother.rdr and visit_calf.rdr (reindeer.exe, 320000 and 260000 hairs).
Writes cache/<folder>/tracks.bin and NNNN.bin (see forest_hare/forest.py). Frames that exist are skipped, so a stopped render continues.
Two parts can run at the same time after --ground. The layers fit both the 1280 and the 1920 pixel video.
"""
import math
import os
import shutil
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import path as way  # noqa: E402


def functions(name):
    file = os.path.join(here, "..", "forest_hare", name)
    text = open(file, encoding="utf-8").read().rstrip()
    space = {"__file__": file, "__name__": "one"}
    exec(compile(text[:-len("main()")], file, "exec"), space)  # the hare's functions, without running it
    return space


one = functions("forest.py")
two = functions("visit.py")
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
blur, smear, step = two["blur"], two["smear"], one["forest"]["step"]
W, H = 3840, 2160
FILL, GONE = 16.0, 28.9    # seconds: snow begins to fill the tracks, and the last trace is gone
SIZE = {"mother": 1., "calf": .70}


def prints(visit):
    """x, y, direction, length, width, depth and second of every print, and of what the hoof and the muzzle dig."""
    out = []
    for name, k in SIZE.items():
        rng = np.random.default_rng(5)
        for x, y, a, deep, t, _ in visit[name + "_prints"]:
            out.append((x, y, a + rng.normal(0, .07), .135 * k, .115 * k, deep * .85, max(t, 1.05)))
    dig, m = visit["dig"], visit["mother_place"]
    f = int((dig[1] + .3) * 30)
    x, y, _, a = m[f]
    fx, fy, _ = visit["mother_feet"][f][1]
    out.append((fx + .02 * math.cos(a), fy + .02 * math.sin(a), a, .29, .15, .055, dig[0] + .3))
    for t in (dig[2] + 1.0, dig[2] + 2.3):
        x, y, _, a = m[int(t * 30)]
        out.append((x + .80 * math.cos(a), y + .80 * math.sin(a), a + .2, .24, .16, .045, t))
    return np.array(out)


class Flying:
    """Small lumps of snow that the hoof throws back: three short bursts."""
    def __init__(self, visit, height, material):
        rng, self.lumps = np.random.default_rng(31), []
        ball = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
        faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
        for at in visit["dig"]:
            for _ in range(26):
                t = at + .42 * rng.uniform(.55, .85)
                f = int(t * 30)
                x, y, _, a = visit["mother_place"][f]
                fx, fy, _ = visit["mother_feet"][f][1]
                back, up, side = rng.uniform(.5, 2.1), rng.uniform(.5, 1.7), rng.normal(0, .35)
                v = np.array([-back * math.cos(a) + side * math.sin(a), -back * math.sin(a) - side * math.cos(a), up])
                p = np.array([fx, fy, float(height(np.array(fx), np.array(fy)))]) + rng.normal(0, .03, 3) * (1, 1, 0)
                self.lumps.append((t, p, v, .004 + .011 * rng.uniform() ** 2, ball * rng.uniform(.6, 1.3, (6, 3))))
        self.height = height
        self.mesh = bpy.data.meshes.new("flying")
        n = len(self.lumps)
        self.mesh.from_pydata([(0, 0, -50)] * (6 * n), [], [tuple(6 * i + j for j in f) for i in range(n) for f in faces])
        self.mesh.shade_smooth()
        self.mesh.materials.append(material)
        self.object = bpy.data.objects.new("flying", self.mesh)
        bpy.context.scene.collection.objects.link(self.object)

    def show(self, t):
        points = np.full((len(self.lumps), 6, 3), (0, 0, -50.))
        for i, (t0, p, v, r, shape) in enumerate(self.lumps):
            d = t - t0
            if 0 <= d < 1:
                q = p + v * d * (1 - .25 * d) - np.array([0, 0, 4.9 * d * d])
                if q[2] > float(self.height(np.array(q[0]), np.array(q[1]))) - .01:
                    points[i] = q + shape * r
        self.mesh.vertices.foreach_set("co", np.ascontiguousarray(points, np.float32).ravel())
        self.mesh.update()
        self.object.hide_render = not (points[:, 0, 2] > -40).any()


def haze(d):
    return np.exp(-np.maximum(np.minimum(d, 100) - prepare["CLEAR"], 0) / prepare["HAZE"])


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    folder = os.path.join(here, "cache", option("--folder", "visit_01"))
    work = os.path.join(folder, f"work_{option('--part', 1)}")
    for d in (work, os.path.join(here, "out", os.path.basename(folder)), os.path.join(here, "out", "plain")):  # for the finished frames
        os.makedirs(d, exist_ok=True)
    visit = np.load(os.path.join(here, "cache", "visit.npz"))
    begin, scene, only_ground = time.time(), bpy.context.scene, "--ground" in args
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    height = one["snow_height"]()
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    marks = prints(visit)
    forest["ground"] = height
    forest["grid"]("front", -12, 12, 8, 12.65, .04, white)
    untouched = forest["grid"]("untouched", -14, 14, 12.6, 18.5, .014, white)
    forest["grid"]("behind", -30, 30, 18.4, 45, .10, white, .3)
    if only_ground:
        forest["ground"] = press(height, [tuple(p[:6]) for p in marks])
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

    seen = np.array([(p[0], p[1], float(height(np.array(p[0]), np.array(p[1])))) for p in marks if abs(p[0]) < .83 * p[1]])
    if only_ground:
        if "--reuse" in args:                                      # frames up to N, where the plan has not changed (move.py tells it)
            i = args.index("--reuse")
            for f in range(31, int(args[i + 2]) + 1):
                target = os.path.join(folder, f"{f:04}.bin")
                if not os.path.exists(target):
                    shutil.copyfile(os.path.join(here, "cache", args[i + 1], f"{f:04}.bin"), target)
        place = box(project(seen, eye), 40)
        out = {}
        for o, other, name in ((printed, untouched, "printed"), (untouched, printed, "untouched")):
            o.hide_render, other.hide_render = False, True
            out[name] = one["render"](name, place, 160, work)
        after, (before, depth) = out["printed"][0], out["untouched"]
        change = np.clip(np.where(before[..., 3:] > .99, after[..., :3] / np.maximum(before[..., :3], 1e-3), 1), .2, 1.6)
        # Each pixel belongs to the print nearest to it on the ground
        xs = np.arange(place[0], place[0] + place[2])[None]
        far = np.minimum(depth, 100)
        gx = (xs + .5 - W / 2) / (forest["FOCAL"] * W) * far
        best, when = np.full(far.shape, 1e9), np.zeros(far.shape)
        for p in marks:
            d = (gx - p[0]) ** 2 + (far - p[1]) ** 2
            when = np.where(d < best, p[6], when)
            best = np.minimum(best, d)
        near = 1 - step(.13, .25, np.sqrt(best))
        change = 1 + (change - 1) * (near * haze(far))[..., None]
        change[near <= 0] = 1
        with open(os.path.join(folder, "tracks.bin"), "wb") as f:
            np.array(place, np.int32).tofile(f)
            np.array([FILL, GONE, marks[:, 6].min()], np.float32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth, when]).astype(np.float32)).tofile(f)
        print(f"tracks {place}, {len(marks)} prints, darkest {change.min():.2f}, lightest {change.max():.2f}, {time.time() - begin:.0f} s")
        return

    from reindeer_model import Reindeer
    _, forest_depth = way.load()
    animals = {n: Reindeer(f"cache/visit_{n}.rdr", n) for n in SIZE}
    flying = Flying(visit, height, white)
    mine = [o for a in animals.values() for o in a.objects] + [flying.object]
    lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
    a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (31, 870)
    wanted = [f for f in range(max(a, 31), min(b, 870) + 1, int(option("--every", 1))) if not os.path.exists(os.path.join(folder, f"{f:04}.bin"))]
    samples, start = int(option("--samples", 64)), time.time()
    print(f"scene built in {time.time() - begin:.0f} s, {len(wanted)} frames to render", flush=True)
    F, spent = forest["FOCAL"] * W, np.zeros(3)
    for done, frame in enumerate(wanted):
        i, t0 = frame - 1, time.time()
        points, around, ways = [], [], []
        for n, animal in animals.items():
            x, y, z, turn = visit[n + "_place"][i]
            skin = animal.apply(i, Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn + math.pi / 2, 4, "Z"))
            points.append(skin)
            under, k1 = z + .085 * SIZE[n], SIZE[n]
            around += [(x + d * k1, y + e * k1, under) for d in (-1.0, 1.3) for e in (-.8, .8)]
            p, q = project(visit[n + "_place"][i - 1][:3], eye)[0], project(visit[n + "_place"][i + 1][:3], eye)[0]
            ways.append((q - p) / 2 * .5)                          # movement in the picture in half a frame
        flying.show(i / 30)
        points = np.vstack(points)
        body_box = box(project(points, eye), 24)
        snow_box = box(np.vstack([project(np.array(around), eye), project(points[points[:, 2] < points[:, 2].min() + .3], eye)]), 16)
        if min(body_box[2], snow_box[2], body_box[3], snow_box[3]) < 12:
            continue
        spent[0] += time.time() - t0
        t0 = time.time()
        for o in lands:
            o.is_holdout = True
        light, near = one["render"]("animals", body_box, samples, work)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"]("after", snow_box, 64, work)
        hidden_before = flying.object.hide_render
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        before, depth = one["render"]("before", snow_box, 64, work)  # the same noise as in 'after', so that it goes away in the division
        for o in mine:
            o.hide_render = False
        flying.object.hide_render = hidden_before
        spent[1] += time.time() - t0
        t0 = time.time()
        m, q = visit["mother_place"][i], visit["calf_place"][i]
        between = ((m[0] - .66) / m[1] + (q[0] + .60) / q[1]) / 2 * F + W / 2  # left of this column is the calf, right of it its mother
        front = float(min(m[1], q[1]))
        x0, y0, w, h = body_box
        ahead = np.where((light[..., 3] > .02) & (near < 40), near, front)
        hidden = forest_depth[y0:y0 + h, x0:x0 + w] < ahead - .30
        light = np.where(hidden[..., None], 0, light)
        cover, clear = light[..., 3:], haze(ahead)[..., None]
        fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
        colour = light[..., :3] * prepare["BLUE"] * prepare["LIGHT"] * clear + fog * (1 - clear) * cover

        def moved(picture, left, soft, empty):
            """Each animal's own movement, on its own side of the picture."""
            side = np.clip((np.arange(left, left + picture.shape[1]) + .5 - between) / soft + .5, 0, 1)[None, :, None]
            return smear(picture * side, ways[0], empty) + smear(picture * (1 - side), ways[1], empty)

        light = moved(np.dstack([colour, cover]), x0, 1, 0)
        change = np.where((before[..., 3:] > .99) & (after[..., 3:] > .99), after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
        change = blur(np.clip(change, .2, 1.4), 1.6) - 1
        change = change * step(.006, .03, np.abs(change).mean(2))[..., None]
        ey = np.minimum(np.arange(snow_box[3]), np.arange(snow_box[3])[::-1])[:, None]
        ex = np.minimum(np.arange(snow_box[2]), np.arange(snow_box[2])[::-1])[None]
        change = 1 + moved(change * (step(0, 24, np.minimum(ex, 4 * ey)) * haze(depth))[..., None], snow_box[0], 8, 0)
        target = os.path.join(folder, f"{frame:04}.bin")
        with open(target + ".part", "wb") as f:
            np.array(body_box, np.int32).tofile(f)
            np.array([front], np.float32).tofile(f)
            np.ascontiguousarray(light.astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        os.replace(target + ".part", target)
        spent[2] += time.time() - t0
        each = (time.time() - start) / (done + 1)
        print(f"PROGRESS frame {frame}: {done + 1} of {len(wanted)}, {each:.1f} s each, {each * (len(wanted) - done - 1) / 60:.0f} min left", flush=True)
    if wanted:
        print("seconds a frame: moving %.1f, rendering %.1f, layers %.1f" % tuple(spent / len(wanted)))
    print("finished")


main()
