"""The layers of the fox's or the lynx's visit in the forest, for tools/render/snowfall_hare.c. Also makes the stills.

./tools/win/blender.ps1 blender/forest_fox/visit.py --animal fox --folder visit_01 --ground        first: the empty snow and the tracks
./tools/win/blender.ps1 blender/forest_fox/visit.py --animal fox --folder visit_01 [--frames 31 870] [--every 1] [--only 90 280] [--part 1] [--samples 64]

Needs cache/motion.npz (move.py). Writes cache/<folder>/tracks.bin and NNNN.bin (see forest_hare/forest.py) in the animal's own folder.
Frames that exist are skipped, so a stopped render continues. Parts with different frames can run at the same time after --ground.
"""
import importlib
import math
import os
import sys
import time

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]


def option(name, default):
    return args[args.index(name) + 1] if name in args else default


kind = option("--animal", "fox")
home = os.path.join(here, "..", "forest_" + kind)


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
one, behind, load = still["one"], still["behind"], still["route"]["way"].load
sys.path[:0] = [here, home]
animal_file = importlib.import_module(kind)
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
blur, smear, step = two["blur"], two["smear"], forest["step"]
W, H = 3840, 2160


def haze(d):
    return np.exp(-np.maximum(np.minimum(d, 100) - prepare["CLEAR"], 0) / prepare["HAZE"])


class Flying:
    """Small lumps of snow thrown up. Each burst: second, x, y, direction, how many, how hard."""
    def __init__(self, bursts, height, material):
        rng, self.lumps, self.height = np.random.default_rng(31), [], height
        ball = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
        faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
        for at, x, y, a, many, hard in bursts:
            for _ in range(int(many)):
                turn = rng.uniform(0, 2 * math.pi)
                out = hard * rng.uniform(.2, 1.) * .8
                v = np.array([out * math.cos(turn) - .35 * hard * math.cos(a), out * math.sin(turn) - .35 * hard * math.sin(a), hard * rng.uniform(.5, 1.35)])
                p = np.array([x, y, float(height(np.array(x), np.array(y)))]) + rng.normal(0, .05, 3) * (1, 1, 0)
                self.lumps.append((at + rng.uniform(0, .07), p, v, .003 + .012 * rng.uniform() ** 2.2, ball * rng.uniform(.6, 1.3, (6, 3))))
        n = len(self.lumps)
        self.mesh = bpy.data.meshes.new("flying")
        self.mesh.from_pydata([(0, 0, -50)] * (6 * n), [], [tuple(6 * i + j for j in f) for i in range(n) for f in faces])
        self.mesh.shade_smooth()
        self.mesh.materials.append(material)
        self.object = bpy.data.objects.new("flying", self.mesh)
        bpy.context.scene.collection.objects.link(self.object)

    def show(self, t):
        """Moves the lumps, and returns the places of those in the air."""
        points, up = np.full((len(self.lumps), 6, 3), (0, 0, -50.)), []
        for i, (t0, p, v, r, shape) in enumerate(self.lumps):
            d = t - t0
            if 0 <= d < 1.2:
                q = p + v * d * (1 - .25 * d) - np.array([0, 0, 4.9 * d * d])
                if q[2] > float(self.height(np.array(q[0]), np.array(q[1]))) - .01:
                    points[i] = q + shape * r
                    up.append(q)
        if len(self.lumps):
            self.mesh.vertices.foreach_set("co", np.ascontiguousarray(points, np.float32).ravel())
            self.mesh.update()
        self.object.hide_render = not up
        return np.array(up).reshape(-1, 3)


def main():
    folder = os.path.join(home, "cache", option("--folder", "visit_01"))
    work = os.path.join(folder, f"work_{option('--part', 1)}")
    for d in (work, os.path.join(home, "out", os.path.basename(folder))):
        os.makedirs(d, exist_ok=True)
    motion = np.load(os.path.join(home, "cache", "motion.npz"))
    bones, body, prints = motion["bones"], motion["body"], motion["prints"]
    begin, scene, only_ground = time.time(), bpy.context.scene, "--ground" in args
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    height = one["snow_height"]()
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    grounds = {}
    for name, shape in ((("printed", press(height, [tuple(p[:6]) for p in prints])),) if only_ground else ()) + (("untouched", height),):
        forest["ground"] = shape
        grounds[name] = [forest["grid"](f"{name}_{i}", *piece, white, .05 if i else 0) for i, piece in enumerate(animal_file.FINE)]
    forest["ground"] = height
    forest["grid"]("behind", -30, 30, animal_file.FINE[-1][3] - .1, 45, .10, white, .3)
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
        for name in ("printed", "untouched"):
            for other, objects in grounds.items():
                for o in objects:
                    o.hide_render = other != name
            out[name] = one["render"](name, place, 160, work)
        after, (before, depth) = out["printed"][0], out["untouched"]
        change = np.clip(np.where(before[..., 3:] > .99, after[..., :3] / np.maximum(before[..., :3], 1e-3), 1), .2, 1.6)
        far = np.minimum(depth, 100)                               # each pixel belongs to the print nearest to it on the ground
        gx = (np.arange(place[0], place[0] + place[2])[None] + .5 - W / 2) / (forest["FOCAL"] * W) * far
        best, when = np.full(far.shape, 1e9), np.zeros(far.shape)
        for p in prints:
            d = ((gx - p[0]) ** 2 + (far - p[1]) ** 2) / (max(p[3], .09) / .09) ** 2
            when = np.where(d < best, p[6], when)
            best = np.minimum(best, d)
        near = 1 - step(.11, .22, np.sqrt(best))
        change = 1 + (change - 1) * (near * haze(far))[..., None]
        change[near <= 0] = 1
        with open(os.path.join(folder, "tracks.bin"), "wb") as f:
            np.array(place, np.int32).tofile(f)
            np.array([animal_file.FILL, animal_file.GONE, prints[:, 6].min()], np.float32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth, when]).astype(np.float32)).tofile(f)
        print(f"tracks {place}, {len(prints)} prints, darkest {change.min():.2f}, lightest {change.max():.2f}, {time.time() - begin:.0f} s")
        return

    picture, forest_depth = load()
    animal = animal_file.ANIMAL(int(option("--hairs", 280000)))
    flying = Flying(motion["bursts"], height, white)
    mine = animal.objects + [flying.object]
    lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
    a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (31, 870)
    wanted = range(max(a, 31), min(b, 870) + 1, int(option("--every", 1)))
    if "--only" in args:
        wanted = [int(v) for v in args[args.index("--only") + 1:] if v.isdigit()]
    wanted = [f for f in wanted if not os.path.exists(os.path.join(folder, f"{f:04}.bin"))]
    samples, start, spent, drawn = int(option("--samples", 64)), time.time(), np.zeros(3), 0
    fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
    print(f"scene built in {time.time() - begin:.0f} s, {len(wanted)} frames to look at", flush=True)
    for frame in wanted:
        i, t0 = frame - 1, time.time()
        x, y, z, _ = body[i]
        if abs(x) > .81 * y + 1.6:                                 # outside the picture
            continue
        skin = animal.apply(bones[i].astype(float))
        lumps = flying.show(i / 30)
        points = np.vstack([skin, lumps])
        ends = [bones[j].reshape(-1, 3, 4)[0] @ (*animal.p.mean(0), 1) for j in (i - 1, i + 1)]
        p, q = (project(np.array(e, float), eye)[0] for e in ends)
        way = (q - p) / 2 * .5                                     # movement in the picture in half a frame
        body_box = box(project(points, eye), 26)
        low = float(height(np.array(x), np.array(y)))
        long = animal_file.ANIMAL.SHADOW if hasattr(animal_file.ANIMAL, "SHADOW") else (1.0, .75)
        around = np.array([(x + d, y + e, low) for d in (-long[0], long[0]) for e in (-long[1], long[1])])
        near_snow = skin[skin[:, 2] < low + .12]
        snow_box = box(project(np.vstack([around, near_snow]), eye), 16)
        if min(body_box[2], snow_box[2], body_box[3], snow_box[3]) < 12:
            continue
        spent[0] += time.time() - t0
        t0 = time.time()
        for o in lands:
            o.is_holdout = True
        light, near = one["render"]("animal", body_box, samples, work)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"]("after", snow_box, 64, work)
        hidden = flying.object.hide_render
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        before, depth = one["render"]("before", snow_box, 64, work)  # the same noise as in 'after', so that it goes away in the division
        for o in mine:
            o.hide_render = False
        flying.object.hide_render = hidden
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
        change = 1 + smear(change * (step(0, 24, np.minimum(ex, 4 * ey)) * haze(depth))[..., None], way * (1, 0), 0)
        target = os.path.join(folder, f"{frame:04}.bin")
        with open(target + ".part", "wb") as f:
            np.array(body_box, np.int32).tofile(f)
            np.array([y - 2], np.float32).tofile(f)                # 2 m too near on purpose, see forest_bear/stills.py
            np.ascontiguousarray(light.astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        os.replace(target + ".part", target)
        spent[2] += time.time() - t0
        drawn += 1
        if drawn % 20 == 1:
            print(f"PROGRESS frame {frame}: {drawn} drawn, {(time.time() - start) / drawn:.1f} s each", flush=True)
    if drawn:
        print(f"{drawn} frames, seconds a frame: moving %.1f, rendering %.1f, layers %.1f" % tuple(spent / drawn))
    print("finished")


main()
