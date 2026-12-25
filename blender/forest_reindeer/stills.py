"""Stage 1B: both reindeer in the forest, three stills, as layers for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_reindeer/stills.py --lines           writes cache/still_mother.txt and still_calf.txt
    then for each animal: reindeer.exe model 0|1 hairs blender/forest_reindeer/cache/still_mother.rdr (or still_calf.rdr)
./tools/win/blender.ps1 blender/forest_reindeer/stills.py --folder stills_01 [--only 0|1|2] [--samples 128]
    then snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_reindeer/out/stills_01 layers=blender/forest_reindeer/cache/stills_01 119 379 659

The two animals are one layer. The layer has room for one distance only, so what stands in front of either of them is cut away
here, pixel by pixel, with the depth map of the finished forest. The drawing program is not changed, and the hare stays the same.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import path as way  # noqa: E402

hare = os.path.join(here, "..", "forest_hare", "forest.py")
text = open(hare, encoding="utf-8").read().rstrip()
one = {"__file__": hare, "__name__": "one"}
exec(compile(text[:-len("main()")], hare, "exec"), one)  # the hare's functions, without running it
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
W, H = 3840, 2160
LINE = way.route(way.PLANS["A"]["points"])  # one place for each centimetre
SINK = .085  # as deep as the prints: with less, the feet hover above them
# frame of the video, then for each animal: x on the path, metres farther away than the path, walk, head down
SCENES = [(120, (-4.3, 0, 1, 0), (-6.4, .35, 1, 0)),
          (380, (-1.2, 0, 0, 1), (-2.9, .6, 0, 0)),
          (660, (8.1, 0, 1, 0), (6.1, .35, 1, 0)),
          (75, (-7.7, 0, 1, 0), (-9.9, .35, 1, 0))]  # a test of hiding: the calf is half behind the big tree
SIZE, STRIDE = (1, .70), (1.18, 1.22)


def walked(x):
    """Metres along the path to this x. It drives the legs, so prints and feet agree."""
    return int(np.argmin(np.abs(LINE[:, 0] - x))) / 100


def at(s, farther, side=0.):
    """Place on the path after s metres, 'side' metres to the right of the animal (towards the camera), and its direction."""
    i = int(np.clip(round(s * 100), 5, len(LINE) - 6))
    d = LINE[i + 5] - LINE[i - 5]
    a = math.atan2(d[1], d[0])
    x, y = LINE[i]
    return x + side * math.sin(a), y + farther - side * math.cos(a), a


def prints(s, farther, walk, down, calf, rng):
    """Every print made so far: x, y, direction, length, width, depth."""
    size, out = SIZE[calf], []
    stride = STRIDE[calf] * size

    def mark(along, side, big=1.0):
        x, y, a = at(along, farther, side * size + rng.normal(0, .008))
        out.append((x, y, a + rng.normal(0, .07), .135 * size * big, .115 * size * big, .075 * size ** .5 * rng.uniform(.75, 1.2)))

    # The place where each foot lands, from the timing in gait() and pose() of reindeer.c: hind and front foot, near and far side
    for start, base, share, side in ((0, -.375, .70, .088), (.29, .265, .66, .080), (.5, -.375, .70, -.088), (.79, .265, .66, -.080)):
        k = math.floor(s / stride - start)
        while k * stride > 0 and (s - k * stride) < 16:
            mark((k + start) * stride + size * base + share * stride / 2 + rng.normal(0, .012), side)
            k -= 1
    if not walk:
        for along, side in ((-.45, .088), (-.30, -.088), (.265 + .085 + .15 * down, .080), (.265 - .085 - .15 * down, -.080)):
            mark(s + along * size, side)
    return out


def stand(height, number, calf):
    """Place, direction and tilt of an animal. The slope between the hind and front feet tilts it; each foot follows the ground in stage 2."""
    x, farther, _, _ = SCENES[number][1 + calf]
    size = SIZE[calf]
    px, py, a = at(walked(x), farther)
    reach = np.array([-.375, .265]) * size
    low = [float(np.mean(height(px + d * math.cos(a) + np.linspace(-.1, .1, 5), np.full(5, py + d * math.sin(a))))) for d in reach]
    tilt = math.atan2(low[1] - low[0], reach[1] - reach[0])
    return px, py, low[0] - reach[0] * math.tan(tilt) - SINK * size, a, tilt


def own(folder, height, eye):
    """The eating still with the program's own pictures of the animals, in the snow and at the mean brightness of the Blender ones."""
    raw_w, raw_h, wide, left, low = 1200, 900, 2.4, -1.2, -.1  # as in the commands in docs/REINDEER_LOG.md
    name = f"{SCENES[1][0]:04}.bin"
    with open(os.path.join(folder, name), "rb") as f:
        at_box, z = np.fromfile(f, np.int32, 4), np.fromfile(f, np.float32, 1)
        light = np.fromfile(f, np.float32, at_box[2] * at_box[3] * 4).reshape(at_box[3], at_box[2], 4)
        rest = f.read()
    new, fine = np.zeros_like(light), 4
    for calf, animal in ((1, "calf"), (0, "mother")):  # the farther one first
        raw = np.fromfile(os.path.join(here, "cache", f"own_{animal}.raw"), np.float32).reshape(raw_h, raw_w, 4)
        px, py, pz, _, tilt = stand(height, 1, calf)
        cx, cy = project(np.array([(px, py, pz)]), eye)[0]
        metre = forest["FOCAL"] * W / py
        ys, xs = np.mgrid[0:at_box[3] * fine, 0:at_box[2] * fine]
        dx, dy = (at_box[0] + (xs + .5) / fine - cx) / metre, -(at_box[1] + (ys + .5) / fine - cy) / metre
        x, y = dx * math.cos(tilt) + dy * math.sin(tilt), -dx * math.sin(tilt) + dy * math.cos(tilt)
        i, j = ((x - left) / wide * raw_w).astype(int), (raw_h - (y - low) / wide * raw_w).astype(int)
        inside = (i >= 0) & (i < raw_w) & (j >= 0) & (j < raw_h) & (y > SINK * SIZE[calf])
        a = np.where(inside[..., None], raw[j.clip(0, raw_h - 1), i.clip(0, raw_w - 1)], 0)
        a[..., :3] *= a[..., 3:]
        a = a.reshape(at_box[3], fine, at_box[2], fine, 4).mean((1, 3))
        new = a + new * (1 - a[..., 3:])
    tint = prepare["BLUE"] * np.ones(3)
    new[..., :3] *= tint
    new[..., :3] *= light[..., :3].sum() / light[..., 3].sum() * new[..., 3].sum() / new[..., :3].sum()
    target = folder + "_own"
    for d in (target, os.path.join(here, "out", os.path.basename(target))):
        os.makedirs(d, exist_ok=True)
    with open(os.path.join(target, name), "wb") as f:
        at_box.tofile(f)
        z.tofile(f)
        np.ascontiguousarray(new.astype(np.float32)).tofile(f)
        f.write(rest)
    print("saved", target)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    if "--lines" in args:
        for calf, name in enumerate(("mother", "calf")):
            with open(os.path.join(here, "cache", f"still_{name}.txt"), "w") as f:
                for scene in SCENES:
                    x, _, walk, down = scene[1 + calf]
                    f.write(f"{calf} {scene[0] / 30 + .4 * calf:.3f} {walked(x):.3f} {walk} {down}\n")
            with open(os.path.join(here, "cache", f"eat_{name}.txt"), "w") as f:
                x, _, walk, down = SCENES[1][1 + calf]
                f.write(f"{calf} {SCENES[1][0] / 30 + .4 * calf:.3f} {walked(x):.3f} {walk} {down}\n")
        print("lines written")
        return
    folder = os.path.join(here, "cache", option("--folder", "stills_01"))
    if "--own" in args:
        return own(folder, one["snow_height"](), float(plain(0, 0)) + forest["EYE"])
    from reindeer_model import Reindeer
    os.makedirs(folder, exist_ok=True)
    os.makedirs(os.path.join(here, "out", os.path.basename(folder)), exist_ok=True)
    begin, scene, samples = time.time(), bpy.context.scene, int(option("--samples", 128))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    height = one["snow_height"]()
    _, far = way.load()
    animals = [Reindeer(f"cache/still_{n}.rdr", n) for n in ("mother", "calf")]
    mine = [o for a in animals for o in a.objects]
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    forest["ground"] = height
    forest["grid"]("front", -12, 12, 8, 12.65, .04, white)
    untouched = forest["grid"]("untouched", -14, 14, 12.6, 18.5, .014, white)
    forest["grid"]("behind", -30, 30, 18.4, 45, .10, white, .3)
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
    bpy.context.view_layer.use_pass_z = True
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    print(f"scene built in {time.time() - begin:.0f} s", flush=True)

    for number in [int(option("--only", -1))] if "--only" in args else range(len(SCENES)):
        frame, rng = SCENES[number][0], np.random.default_rng(5)
        marks, points, middle = [], [], []
        for calf, animal in enumerate(animals):
            x, farther, walk, down = SCENES[number][1 + calf]
            s = walked(x)
            px, py, z, a, tilt = stand(height, number, calf)
            skin = animal.apply(number, Matrix.Translation((px, py, z)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Rotation(-tilt, 4, "X"))
            points.append(skin)
            middle.append(py)
            marks += prints(s, farther, walk, down, calf, rng)
            seen = project(skin, eye) / 2
            print(f"still {number} {'calf' if calf else 'mother'}: x {px:.1f}, distance {py:.1f}, slope {math.degrees(tilt):.0f} degrees, "
                  f"{np.ptp(seen[:, 0]):.0f} x {np.ptp(seen[:, 1]):.0f} px at 1920", flush=True)
        forest["ground"] = press(height, marks)
        printed = forest["grid"]("printed", -14, 14, 12.6, 18.5, .014, white)
        forest["ground"] = plain
        lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
        points = np.vstack(points)
        body_box = box(project(points, eye), 24)
        spots = np.array([(m[0], m[1], float(height(np.array(m[0]), np.array(m[1])))) for m in marks if abs(m[0]) < .8 * m[1]])
        around = np.array([(x, y, float(points[:, 2].min())) for x in (points[:, 0].min() - 1, points[:, 0].max() + 1)
                           for y in (points[:, 1].min() - .8, points[:, 1].max() + .8)])
        snow_box = box(np.vstack([project(spots, eye), project(around, eye)]), 30)

        untouched.hide_render = True
        for o in lands:
            o.is_holdout = True
        light, near = one["render"](f"animals_{number}", body_box, samples, folder)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"](f"after_{number}", snow_box, samples, folder)
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        printed.hide_render, untouched.hide_render = True, False
        before, depth = one["render"](f"before_{number}", snow_box, samples, folder)
        for o in mine:
            o.hide_render = False
        bpy.data.objects.remove(printed)

        # Cut away what a tree, stalk or drift hides, for each animal by its own distance
        x0, y0, w, h = body_box
        front = min(middle)
        mine_at = np.where((light[..., 3] > .02) & (near < 40), near, front)
        hidden = far[y0:y0 + h, x0:x0 + w] < mine_at - .30
        light = np.where(hidden[..., None], 0, light)
        cover = light[..., 3:]
        clear = np.exp(-np.maximum(mine_at - prepare["CLEAR"], 0) / prepare["HAZE"])[..., None]
        fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
        colour = light[..., :3] * prepare["BLUE"] * prepare["LIGHT"] * clear + fog * (1 - clear) * cover
        change = np.where((before[..., 3:] > .99) & (after[..., 3:] > .99), after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
        change = np.clip(change, .2, 1.5) - 1
        change = 1 + change * forest["step"](.008, .035, np.abs(change).mean(2))[..., None] * \
            np.exp(-np.maximum(np.minimum(depth, 100) - prepare["CLEAR"], 0) / prepare["HAZE"])[..., None]
        with open(os.path.join(folder, f"{frame:04}.bin"), "wb") as f:
            np.array(body_box, np.int32).tofile(f)
            np.array([front], np.float32).tofile(f)
            np.ascontiguousarray(np.concatenate([colour, cover], 2).astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        print(f"saved {frame:04}.bin, {hidden[near < 40].mean() * 100:.0f} % of the box is behind something, snow darkest "
              f"{change.min():.2f}, {time.time() - begin:.0f} s together", flush=True)


main()
